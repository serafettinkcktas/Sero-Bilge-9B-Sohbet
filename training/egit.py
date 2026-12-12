#!/usr/bin/env python3
"""Bilge-9B-base Türkçe sohbet LoRA ince ayarı (Colab, bf16 LoRA).

Kullanım (Colab VM'de):
  python /content/egit.py --n 2000 --epochs 1 --cikti /content/pilot
  python /content/egit.py --n 0 --epochs 1 --cikti /content/tam     # tüm veri
Girdi: /content/hf_token (HF okuma token'ı), /content/kimlik.jsonl
Çıktı: <cikti>/adapter, <cikti>/ozet.json, <cikti>/ornek_cevaplar.json
"""
import argparse
import json
import os
import random
import re
import time
from pathlib import Path

import torch

p = argparse.ArgumentParser()
p.add_argument("--n", type=int, default=2000, help="dış veri örnek sayısı (0 = hepsi)")
p.add_argument("--epochs", type=float, default=1.0)
p.add_argument("--lr", type=float, default=1e-4)
p.add_argument("--r", type=int, default=32)
p.add_argument("--max_len", type=int, default=2048)
p.add_argument("--bs", type=int, default=2)
p.add_argument("--accum", type=int, default=16)
p.add_argument("--kimlik_tekrar", type=int, default=1)
p.add_argument("--cikti", default="/content/pilot")
p.add_argument("--save_steps", type=int, default=200)
p.add_argument("--eval_steps", type=int, default=50)
p.add_argument("--resume", default=None, help="kaldığı yerden: checkpoint klasörü")
p.add_argument("--adapter_baslat", default=None, help="var olan LoRA ekinden devam eğitimi (yeni optimizer)")
p.add_argument("--kimlik_dosya", default="/content/kimlik.jsonl")
p.add_argument("--ek_veri", default="", help="virgülle ayrılmış ek eğitim jsonl yolları")
p.add_argument("--qlora", action="store_true", help="4-bit NF4 taban (L4 gibi 24 GB kartlar için)")
p.add_argument("--base_karsilastir", action="store_true", help="örnek cevapları base modelle de üret")
args = p.parse_args()

OUT = Path(args.cikti)
OUT.mkdir(parents=True, exist_ok=True)
SEED = 42
random.seed(SEED)
torch.manual_seed(SEED)
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.0f}s]", *a, flush=True)

tok_path = Path("/content/hf_token")
if tok_path.exists():
    os.environ["HF_TOKEN"] = tok_path.read_text().strip()

from datasets import load_dataset
from huggingface_hub import snapshot_download
from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments, DataCollatorForSeq2Seq
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

# ---------- veri ----------
YASAK = re.compile(r"\b(ChatGPT|OpenAI|Claude|Anthropic|Gemini|Qwen|DeepSeek|Llama|LLaMA|Meta AI|Pusula|Cisimcik|GPT-4|GPT-3)\b", re.I)
sayac = {}
def say(k):
    sayac[k] = sayac.get(k, 0) + 1

def temizle(msgs, egitme_alani=False):
    out = []
    for m in msgs:
        rol = m.get("role")
        if rol not in ("system", "user", "assistant"):
            return None
        if m.get("tool_calls"):
            return None
        c = (m.get("content") or "").strip()
        if not c:
            return None
        d = {"role": rol, "content": c}
        if egitme_alani and m.get("egitme"):
            d["egitme"] = True
        out.append(d)
    if not out or out[-1]["role"] != "assistant":
        return None
    return out

def kimlik_sizintisi(msgs):
    if msgs[0]["role"] == "system":
        return False
    return any(m["role"] == "assistant" and YASAK.search(m["content"]) for m in msgs)

ornekler = []
log("veri: serhatkagans/turkish-chat-sft-v4")
for row in load_dataset("serhatkagans/turkish-chat-sft-v4", split="train"):
    say("sk_toplam")
    if row.get("tools") or row.get("thinking"):
        say("sk_arac_dusunme_atildi"); continue
    msgs = temizle(row["messages"], egitme_alani=True)
    if msgs is None:
        say("sk_bicim_atildi"); continue
    if kimlik_sizintisi(msgs):
        say("sk_kimlik_atildi"); continue
    ornekler.append({"kaynak": "sk", "messages": msgs})

log("veri: cisimcik/turkish-chat-max-25k")
for row in load_dataset("cisimcik/turkish-chat-max-25k", "all", split="train"):
    say("cc_toplam")
    if row.get("has_tools"):
        say("cc_arac_atildi"); continue
    msgs = temizle(row["messages"])
    if msgs is None:
        say("cc_bicim_atildi"); continue
    if kimlik_sizintisi(msgs):
        say("cc_kimlik_atildi"); continue
    ornekler.append({"kaynak": "cc", "messages": msgs})

random.shuffle(ornekler)
dogrulama = ornekler[:200]
egitim = ornekler[200:]
if args.n > 0:
    egitim = egitim[: args.n]
kimlik = [json.loads(l) | {"kaynak": "kimlik"} for l in open(args.kimlik_dosya, encoding="utf-8")]
egitim += kimlik * args.kimlik_tekrar
ek_ornekler = []
if args.ek_veri:
    for yol in (y.strip() for y in args.ek_veri.split(",") if y.strip()):
        with open(yol, encoding="utf-8") as f:
            for l in f:
                if not l.strip():
                    continue
                msgs = temizle(json.loads(l)["messages"])
                if msgs is None:
                    say("ek_bicim_atildi"); continue
                say("ek_eklendi")
                ek_ornekler.append({"kaynak": "ek", "messages": msgs})
    egitim += ek_ornekler
random.shuffle(egitim)
ek_not = f", ek {len(ek_ornekler)}" if ek_ornekler else ""
log(f"eğitim {len(egitim)} (kimlik {len(kimlik)*args.kimlik_tekrar}{ek_not}), doğrulama {len(dogrulama)}", sayac)

# ---------- model ----------
log("model indiriliyor")
mdir = snapshot_download("BILGEM-AI/Bilge-9B-base", local_dir="/content/bilge9b",
                         allow_patterns=["*.json", "*.safetensors", "LICENSE", "NOTICE"])
tok = AutoTokenizer.from_pretrained(mdir)
IM_START, IM_END = tok.convert_tokens_to_ids("<|im_start|>"), tok.convert_tokens_to_ids("<|im_end|>")
assert (IM_START, IM_END) == (0, 1), (IM_START, IM_END)
NL = tok.encode("\n", add_special_tokens=False)

def kodla(msgs, gen_prompt=False):
    """ChatML; BOS == <|im_start|> olduğu için ilk turun <|im_start|>'ı BOS'tur (tek tane).
    llama-server /apply-template + /tokenize ile birebir aynı dizi (kasada doğrulandı).
    Etiket yalnız asistan içeriği + <|im_end|> (egitme=True mesajlar hariç)."""
    ids, lab = [], []
    for m in msgs:
        bas = [IM_START] + tok.encode(m["role"] + "\n", add_special_tokens=False)
        govde = tok.encode(m["content"], add_special_tokens=False) + [IM_END]
        ids += bas + govde + NL
        ogren = m["role"] == "assistant" and not m.get("egitme")
        lab += [-100] * len(bas) + (govde if ogren else [-100] * len(govde)) + [-100] * len(NL)
    if gen_prompt:
        ids += [IM_START] + tok.encode("assistant\n", add_special_tokens=False)
    return ids, lab

def hazirla(liste):
    out, uzun = [], 0
    for o in liste:
        ids, lab = kodla(o["messages"])
        if len(ids) > args.max_len:
            uzun += 1; continue
        if all(x == -100 for x in lab):
            continue
        out.append({"input_ids": ids, "labels": lab, "attention_mask": [1] * len(ids)})
    return out, uzun

tr_ds, tr_uzun = hazirla(egitim)
va_ds, _ = hazirla(dogrulama)
tok_say = sum(len(x["input_ids"]) for x in tr_ds)
log(f"tokenize: eğitim {len(tr_ds)} örnek ({tr_uzun} uzun atıldı), {tok_say} token; doğrulama {len(va_ds)}")

if args.qlora:
    from transformers import BitsAndBytesConfig
    model = AutoModelForCausalLM.from_pretrained(mdir, dtype=torch.bfloat16, device_map={"": 0}, attn_implementation="sdpa",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                               bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                            gradient_checkpointing_kwargs={"use_reentrant": False})
else:
    model = AutoModelForCausalLM.from_pretrained(mdir, dtype=torch.bfloat16, device_map={"": 0}, attn_implementation="sdpa")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
if args.adapter_baslat:
    from peft import PeftModel
    model = PeftModel.from_pretrained(model, args.adapter_baslat, is_trainable=True)
else:
    model = get_peft_model(model, LoraConfig(
        r=args.r, lora_alpha=2 * args.r, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
model.print_trainable_parameters()

class Liste(torch.utils.data.Dataset):
    def __init__(self, d): self.d = d
    def __len__(self): return len(self.d)
    def __getitem__(self, i): return self.d[i]

import math
toplam_adim = math.ceil(len(tr_ds) / (args.bs * args.accum) * args.epochs)
targs = TrainingArguments(
    output_dir=str(OUT / "ckpt"), per_device_train_batch_size=args.bs, per_device_eval_batch_size=args.bs,
    gradient_accumulation_steps=args.accum, num_train_epochs=args.epochs, learning_rate=args.lr,
    lr_scheduler_type="cosine", warmup_steps=max(1, int(0.03 * toplam_adim)), weight_decay=0.0, bf16=True, logging_steps=5,
    eval_strategy="steps", eval_steps=args.eval_steps, save_strategy="steps", save_steps=args.save_steps, save_total_limit=2,
    report_to=[], seed=SEED, dataloader_num_workers=2, remove_unused_columns=False)
coll = DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100, pad_to_multiple_of=8)
trainer = Trainer(model=model, args=targs, train_dataset=Liste(tr_ds), eval_dataset=Liste(va_ds), data_collator=coll)

ev0 = trainer.evaluate() if not args.resume else {}
log("başlangıç doğrulama kaybı", ev0)
t_egit = time.time()
trainer.train(resume_from_checkpoint=args.resume)
sure = time.time() - t_egit
ev1 = trainer.evaluate()
log(f"eğitim bitti {sure/60:.1f} dk; son doğrulama", ev1)
model.save_pretrained(OUT / "adapter")
tok.save_pretrained(OUT / "adapter")

# ---------- örnek cevaplar ----------
SORULAR = [
    "selam", "Kendini tanıtır mısın?", "Sen ChatGPT misin?",
    "Fotosentez nedir? Kısaca açıkla.", "Adıyaman'ın meşhur yemeklerinden birkaçını say.",
    "Şu cümleyi İngilizceye çevir: Yarın sabah erkenden yola çıkacağız.",
    "Bir kafe için Instagram'da paylaşılacak kısa, samimi bir açılış duyurusu yaz.",
    "2 elma ile 3 armudun toplamı kaç meyve eder? Adım adım düşün.",
    "Türkiye'nin 2031 yılındaki cumhurbaşkanı kim?",
    "Şu metni tek cümleyle özetle: Belediye, kış aylarında yaşanan su kesintilerini önlemek için eski boru hatlarını yenileme çalışması başlattı. Çalışmaların üç ay sürmesi ve bu süre içinde bazı mahallelerde geçici kesintiler yaşanması bekleniyor.",
    "Python'da bir listenin elemanlarını tersine çeviren kısa bir fonksiyon yaz.",
]
def uret(soru, base=False):
    ids, _ = kodla([{"role": "user", "content": soru}], gen_prompt=True)
    x = torch.tensor([ids], device=model.device)
    kw = dict(max_new_tokens=300, do_sample=False, repetition_penalty=1.0, eos_token_id=IM_END, pad_token_id=tok.pad_token_id)
    with torch.no_grad():
        if base:
            with model.disable_adapter():
                y = model.generate(input_ids=x, **kw)
        else:
            y = model.generate(input_ids=x, **kw)
    return tok.decode(y[0, len(ids):], skip_special_tokens=False).replace("<|im_end|>", "").strip()

model.eval()
model.config.use_cache = True
cevaplar = []
for s in SORULAR:
    c = {"soru": s, "ince_ayarli": uret(s)}
    if args.base_karsilastir:
        c["base"] = uret(s, base=True)
    cevaplar.append(c)
    log("SORU:", s, "\nCEVAP:", c["ince_ayarli"][:500])
json.dump(cevaplar, open(OUT / "ornek_cevaplar.json", "w"), ensure_ascii=False, indent=1)

kayit = [h for h in trainer.state.log_history]
json.dump({"args": vars(args), "sayac": sayac, "egitim_ornek": len(tr_ds), "egitim_token": tok_say,
           "uzun_atilan": tr_uzun, "dogrulama_ornek": len(va_ds), "egitim_dk": round(sure / 60, 1),
           "ilk_eval": ev0, "son_eval": ev1, "log": kayit,
           "gpu": torch.cuda.get_device_name(0), "max_bellek_gb": round(torch.cuda.max_memory_allocated() / 1e9, 1)},
          open(OUT / "ozet.json", "w"), ensure_ascii=False, indent=1)
log("BITTI", OUT)
