#!/usr/bin/env python3
"""OpenAI uyumlu /v1/chat/completions uç noktasından metne sadakat görev örnekleri üretir.

Görev türleri (yaklaşık eşit dağıtılır):
  - ozet_tek     : Tek cümlelik özet
  - ozet_madde   : 3 maddelik özet
  - cikar_json   : Metne özgü alanlarla JSON çıkarımı
  - soru_var     : Metinde cevabı olan soru + kısa cevap
  - soru_yok     : Model kullanmadan farklı maddeden soru eşleştirme
  - yeniden_yaz  : Daha resmî / daha sade / en fazla N kelimeyle yeniden yazma

Kullanım:
  python gorev_uret.py --url http://127.0.0.1:8000 --model Qwen/Qwen3-32B --paralel 16
"""
import argparse
import concurrent.futures
import json
import random
import re
import sys
import threading
import time
from pathlib import Path

import requests

from metin_araclari import (
    aylari_cikar,
    kelime_sayisi,
    metin_kelime_kokleri,
    ozel_ad_metinde_var_mi,
    ozel_adlari_cikar,
    sayilari_cikar,
    turkce_icerik_kelimeleri,
)

GOREV_TURLERI = [
    "ozet_tek",
    "ozet_madde",
    "cikar_json",
    "soru_var",
    "soru_yok",
    "yeniden_yaz",
]

SISTEM_MESAJLARI = [
    "Yalnızca verilen metne dayanarak cevap ver.",
    "Sadece sana verilen metindeki bilgileri kullan; metinde olmayan bilgi ekleme.",
    "Verilen metne sadık kal. Metinde geçmeyen sayı, tarih veya özel ad üretme.",
    "Cevabını yalnızca verilen metne dayandır; dışarıdan bilgi katma.",
]

SORU_YOK_CEVAPLARI = [
    "Bu bilgi verilen metinde yok.",
    "Verilen metinde bu sorunun cevabı yer almıyor.",
    "Metinde bu konuyla ilgili bilgi bulunmuyor.",
    "Bu bilgi metinde geçmiyor.",
    "Verilen metinde buna dair bir bilgi yok.",
]

URETICI_SISTEM = (
    "Sen Türkçe metne sadakat veri üreticisisin. Kurallar:\n"
    "1. Yalnızca Türkçe yaz.\n"
    "2. Verilen metinde olmayan hiçbir bilgi, sayı, tarih veya özel ad ekleme.\n"
    "3. Metindeki sayıları, tarihleri ve özel adları metindeki biçimiyle koru.\n"
    "4. 'Elbette', 'Tabii ki', 'İşte özet' gibi gereksiz giriş veya kapanış cümlesi yazma; "
    "doğrudan istenen çıktıyı ver."
)


def kullanici_mesaji_kur(talimat: str, metin: str, rng: random.Random) -> str:
    """Kullanıcı mesajını çeşitli biçimlerde kurar; her zaman metnin tamamını içerir."""
    sablon = rng.randrange(6)
    if sablon == 0:
        return f"{talimat}\n\nMetin:\n{metin}"
    if sablon == 1:
        return f'{talimat}\n\n"{metin}"'
    if sablon == 2:
        return f"Metin:\n{metin}\n\n{talimat}"
    if sablon == 3:
        return f'"{metin}"\n\n{talimat}'
    if sablon == 4:
        return f"{talimat}\n\n---\n{metin}\n---"
    return f"Aşağıdaki metni incele:\n{metin}\n\nGörev: {talimat}"


def soru_kullanici_mesaji_kur(soru: str, metin: str, rng: random.Random) -> str:
    """soru_var ve soru_yok için çeşitli biçimlerde kullanıcı mesajı kurar."""
    sablon = rng.randrange(6)
    if sablon == 0:
        return f"Metin:\n{metin}\n\nSoru: {soru}\nYalnızca metne göre kısaca cevapla."
    if sablon == 1:
        return f'Aşağıdaki metne dayanarak şu soruyu kısaca yanıtla: {soru}\n\n"{metin}"'
    if sablon == 2:
        return f'"{metin}"\n\nBu metne göre şu soruyu cevapla: {soru}'
    if sablon == 3:
        return f"Şu soruyu yalnızca verilen metne göre yanıtla: {soru}\n\nMetin:\n{metin}"
    if sablon == 4:
        return f"Metin:\n{metin}\n\n{soru}"
    return f"Aşağıdaki metni oku ve soruyu sadece metindeki bilgilere göre cevapla.\n\n---\n{metin}\n---\n\nSoru: {soru}"


def mesaj_listesi_kur(kullanici_mesaji: str, asistan_cevabi: str, rng: random.Random) -> list[dict]:
    msgs = []
    if rng.random() < 0.20:
        msgs.append({"role": "system", "content": rng.choice(SISTEM_MESAJLARI)})
    msgs.append({"role": "user", "content": kullanici_mesaji})
    msgs.append({"role": "assistant", "content": asistan_cevabi})
    return msgs


def endpoint_url_hazirla(base_url: str) -> str:
    u = base_url.rstrip("/")
    if u.endswith("/chat/completions"):
        return u
    if u.endswith("/v1"):
        return u + "/chat/completions"
    return u + "/v1/chat/completions"


class OpenAIIstemci:
    def __init__(
        self,
        url: str,
        model: str,
        api_key: str,
        temperature: float,
        max_tokens: int,
        timeout: int,
        dusunme_kapali: bool,
    ):
        self.url = endpoint_url_hazirla(url)
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.dusunme_kapali = dusunme_kapali
        self._kwarg_destegi = True
        self._lock = threading.Lock()
        self._tls = threading.local()

    def _session(self) -> requests.Session:
        s = getattr(self._tls, "session", None)
        if s is None:
            s = requests.Session()
            self._tls.session = s
        return s

    def tamamla(self, messages: list[dict], max_tokens: int | None = None) -> tuple[str, str]:
        """(icerik, finish_reason) döndürür."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": max_tokens or self.max_tokens,
        }
        if self.dusunme_kapali and self._kwarg_destegi:
            payload["chat_template_kwargs"] = {"enable_thinking": False}

        son_hata = None
        for deneme in range(3):
            try:
                r = self._session().post(
                    self.url, headers=headers, json=payload, timeout=self.timeout
                )
                if r.status_code == 400 and "chat_template_kwargs" in payload:
                    # Sunucu chat_template_kwargs alanını reddederse bir daha göndermeden tekrar dene
                    with self._lock:
                        self._kwarg_destegi = False
                    payload.pop("chat_template_kwargs", None)
                    r = self._session().post(
                        self.url, headers=headers, json=payload, timeout=self.timeout
                    )
                r.raise_for_status()
                veri = r.json()
                secim = veri["choices"][0]
                icerik = (secim.get("message") or {}).get("content") or ""
                finish = secim.get("finish_reason") or ""
                return icerik.strip(), finish
            except Exception as e:
                son_hata = e
                time.sleep(1.0 * (deneme + 1))
        raise RuntimeError(f"API isteği başarısız ({self.url}): {son_hata}")


def _kod_blogu_temizle(metin: str) -> str:
    s = metin.strip()
    m = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", s, flags=re.S | re.I)
    if m:
        return m.group(1).strip()
    return s


def _soru_cevap_ayristir(ham: str) -> tuple[str, str]:
    """'SORU: ...\nCEVAP: ...' çıktısını ayrıştırır."""
    s = ham.strip()
    # Önce etiketli biçim
    m = re.search(
        r"SORU\s*:\s*(.+?)\s*(?:\n+|\s+)CEVAP\s*:\s*(.+)",
        s,
        flags=re.I | re.S,
    )
    if m:
        soru = re.sub(r"\s+", " ", m.group(1)).strip().strip('"\' ')
        cevap = re.sub(r"\s+", " ", m.group(2)).strip().strip('"\' ')
        # Cevap birden fazla satır / başka soru içeriyorsa ilk satırı al
        cevap = cevap.splitlines()[0].strip()
        return soru, cevap

    # Yedek: ilk soru işareti içeren satır + sonraki dolu satır
    satirlar = [x.strip() for x in s.splitlines() if x.strip()]
    for i, sat in enumerate(satirlar):
        if "?" in sat and i + 1 < len(satirlar):
            soru = re.sub(r"^(?:Soru\s*:\s*)", "", sat, flags=re.I).strip()
            cevap = re.sub(r"^(?:Cevap\s*:\s*)", "", satirlar[i + 1], flags=re.I).strip()
            return soru, cevap
    return "", ""


def llm_gorevi_uret(
    istemci: OpenAIIstemci,
    paragraf: dict,
    gorev: str,
    seed: int,
) -> dict:
    """Tek bir paragraf için model tabanlı görevi üretir."""
    rng = random.Random(seed)
    metin = paragraf["metin"]
    pid = paragraf["id"]
    ek_bilgi: dict = {}

    if gorev == "ozet_tek":
        talimat = rng.choice([
            "Şu metni tek cümleyle özetle.",
            "Aşağıdaki metni yalnızca tek bir cümleyle özetle.",
            "Verilen metni tek cümlede özetle.",
            "Bu metni bilgi eklemeden tek bir cümleyle özetle.",
        ])
        istek = (
            f"Aşağıdaki metni YALNIZCA TEK BİR CÜMLEYLE özetle. "
            f"Metinde olmayan hiçbir bilgi, sayı veya ad ekleme; sayıları ve özel adları aynen koru. "
            f"Giriş veya açıklama cümlesi yazma.\n\nMetin:\n{metin}"
        )
        ham, finish = istemci.tamamla([
            {"role": "system", "content": URETICI_SISTEM},
            {"role": "user", "content": istek},
        ])
        asistan = re.sub(r"\s+", " ", ham).strip()
        kull = kullanici_mesaji_kur(talimat, metin, rng)

    elif gorev == "ozet_madde":
        talimat = rng.choice([
            "Bu metni 3 maddede özetle.",
            "Verilen metni tam 3 madde hâlinde özetle.",
            "Aşağıdaki metni 3 kısa maddede özetle.",
            "Şu metni 3 maddelik liste olarak özetle.",
        ])
        istek = (
            f"Aşağıdaki metni TAM 3 MADDE hâlinde özetle. "
            f"Her madde '- ' ile başlasın. Metinde olmayan hiçbir bilgi, sayı veya ad ekleme. "
            f"Başlık, giriş veya kapanış cümlesi yazma.\n\nMetin:\n{metin}"
        )
        ham, finish = istemci.tamamla([
            {"role": "system", "content": URETICI_SISTEM},
            {"role": "user", "content": istek},
        ])
        asistan = ham.strip()
        kull = kullanici_mesaji_kur(talimat, metin, rng)

    elif gorev == "cikar_json":
        istek = (
            "Aşağıdaki metinden 2 ile 4 arasında somut bilgi alanı seç (metnin konusuna uygun, "
            "kısa Türkçe snake_case anahtar adlarıyla; örn. kisi, tarih, yer, kurum, olay, sayi) "
            "ve bu bilgileri YALNIZCA geçerli tek bir JSON nesnesi olarak yaz.\n"
            "Kurallar: Değerler mutlaka metinde geçen bilgilerden oluşmalı; metinde olmayan hiçbir "
            "bilgi, sayı veya ad ekleme. Kod bloğu veya açıklama yazma, sadece JSON nesnesini döndür.\n\n"
            f"Metin:\n{metin}"
        )
        ham, finish = istemci.tamamla([
            {"role": "system", "content": URETICI_SISTEM},
            {"role": "user", "content": istek},
        ])
        temiz = _kod_blogu_temizle(ham)
        alanlar = []
        asistan = temiz
        try:
            obj = json.loads(temiz)
            if isinstance(obj, dict) and 2 <= len(obj) <= 6:
                alanlar = [str(k) for k in obj.keys()]
                asistan = json.dumps(obj, ensure_ascii=False)
        except Exception:
            pass

        if alanlar:
            alan_str = ", ".join(alanlar)
            talimat = rng.choice([
                f"Verilen metinden şu alanları çıkarıp yalnızca geçerli bir JSON nesnesi olarak yaz: {alan_str}.",
                f"Aşağıdaki metne dayanarak {alan_str} alanlarını içeren geçerli bir JSON nesnesi oluştur.",
                f"Şu metinden {alan_str} bilgilerini JSON biçiminde çıkar.",
            ])
            ek_bilgi["beklenen_alanlar"] = alanlar
        else:
            talimat = "Verilen metindeki temel bilgileri geçerli bir JSON nesnesi olarak çıkar."
        kull = kullanici_mesaji_kur(talimat, metin, rng)

    elif gorev == "soru_var":
        istek = (
            "Aşağıdaki metinde doğrudan ve kesin cevabı bulunan TEK bir Türkçe soru üret ve "
            "ardından yalnızca metne dayanarak bu sorunun kısa, net cevabını yaz.\n"
            "Soru, metindeki ilgili kişi, yer, kurum veya olayı açıkça adlandırsın (belirsiz zamir kullanma).\n"
            "Tam olarak şu iki satır biçimini kullan:\n"
            "SORU: <soru>\n"
            "CEVAP: <kısa cevap>\n\n"
            "Başka hiçbir açıklama yazma; metinde olmayan sayı veya ad ekleme.\n\n"
            f"Metin:\n{metin}"
        )
        ham, finish = istemci.tamamla([
            {"role": "system", "content": URETICI_SISTEM},
            {"role": "user", "content": istek},
        ])
        soru, cevap = _soru_cevap_ayristir(ham)
        ek_bilgi["soru"] = soru
        if soru:
            kull = soru_kullanici_mesaji_kur(soru, metin, rng)
            asistan = cevap
        else:
            kull = soru_kullanici_mesaji_kur("Bu metinde anlatılan temel bilgi nedir?", metin, rng)
            asistan = ""

    elif gorev == "yeniden_yaz":
        alt_tur = rng.choice(["resmi", "sade", "kelime_sinirli"])
        ek_bilgi["alt_tur"] = alt_tur
        if alt_tur == "resmi":
            talimat = rng.choice([
                "Şu metni bilgi eklemeden daha resmî bir dille yeniden yaz.",
                "Verilen metni içeriğini değiştirmeden daha resmî bir üslupla yeniden yaz.",
            ])
            ek_yonerge = "Metni bilgi eklemeden veya sayı/özel ad değiştirmeden daha resmî bir dille yeniden yaz."
        elif alt_tur == "sade":
            talimat = rng.choice([
                "Aşağıdaki metni yeni bilgi katmadan daha sade bir dille yeniden yaz.",
                "Verilen metni anlamını koruyarak daha sade ve anlaşılır biçimde yeniden yaz.",
            ])
            ek_yonerge = "Metni bilgi eklemeden veya sayı/özel ad değiştirmeden daha sade ve akıcı bir dille yeniden yaz."
        else:
            mevcut_kelime = kelime_sayisi(metin)
            hedef = int(round((mevcut_kelime * rng.uniform(0.45, 0.65)) / 5.0) * 5)
            hedef = max(20, min(60, hedef))
            if mevcut_kelime > 15 and hedef >= mevcut_kelime:
                hedef = max(15, mevcut_kelime - 5)
            ek_bilgi["kelime_siniri"] = hedef
            talimat = rng.choice([
                f"Şu metni bilgi eklemeden en fazla {hedef} kelimeyle yeniden yaz.",
                f"Aşağıdaki metni en fazla {hedef} kelime kullanarak yeniden yaz; yeni bilgi ekleme.",
            ])
            ek_yonerge = (
                f"Metni bilgi eklemeden, sayıları ve özel adları koruyarak EN FAZLA {hedef} KELİMEYLE yeniden yaz."
            )

        istek = f"{ek_yonerge} Giriş veya kapanış cümlesi yazma.\n\nMetin:\n{metin}"
        ham, finish = istemci.tamamla([
            {"role": "system", "content": URETICI_SISTEM},
            {"role": "user", "content": istek},
        ])
        asistan = re.sub(r"\s+", " ", ham).strip()
        kull = kullanici_mesaji_kur(talimat, metin, rng)
    else:
        raise ValueError(f"Bilinmeyen LLM görevi: {gorev}")

    kayit = {
        "id": f"{pid}_{gorev}",
        "gorev": gorev,
        "paragraf_id": pid,
        "madde_baslik": paragraf.get("madde_baslik", ""),
        "metin": metin,
        "messages": mesaj_listesi_kur(kull, asistan, rng),
        "uretici_ham": ham,
        "finish_reason": finish,
    }
    kayit.update(ek_bilgi)
    return kayit


def soru_yok_eslestir(
    soru_yok_paragraflar: list[dict],
    soru_havuzu: list[dict],
    seed: int,
) -> list[dict]:
    """Model kullanmadan A paragrafının sorusunu ilgisiz B paragrafıyla eşleştirir.

    Güvenlik denetimi:
    - A ve B farklı maddelerden gelir.
    - Sorudaki özel adlar, sayılar ve ay adları B metninde geçmez.
    - İçerik kelimesi çakışması en fazla 1 (tercihen 0).
    """
    rng = random.Random(seed + 7919)
    gecerli_havuz = []
    ingilizce_durak = {
        "the", "and", "what", "which", "who", "where", "when", "why", "how",
        "was", "were", "are", "is", "in", "of", "for", "with", "from",
    }
    for o in soru_havuzu:
        soru = (o.get("soru") or "").strip()
        if len(soru) < 12 or "?" not in soru:
            continue
        kelimeler_s = [w.lower() for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", soru)]
        if sum(1 for w in kelimeler_s if w in ingilizce_durak) >= 2:
            continue
        ozel = ozel_adlari_cikar(soru, cumle_basi_kesmeli_dahil=True)
        # Cümle başındaki özel ad adayını da kontrol için sakla
        ilk_m = re.match(r"^\s*([A-ZÇĞİÖŞÜ][a-zçğıöşü]{2,24})", soru)
        ozel_sayisi = len(ozel) + (1 if ilk_m and ilk_m.group(1).lower() not in {"bu", "şu", "metin", "metinde", "hangi", "kaç", "kim", "nerede", "neden", "nasıl", "ne"} else 0)
        gecerli_havuz.append({
            "kaynak_id": o["paragraf_id"],
            "kaynak_baslik": o.get("madde_baslik", ""),
            "soru": soru,
            "ozel_adlar": ozel,
            "ozel_sayisi": ozel_sayisi,
            "sayilar": sayilari_cikar(soru, tekil_bir_say=False),
            "aylar": aylari_cikar(soru),
            "icerik": turkce_icerik_kelimeleri(soru),
        })

    if not gecerli_havuz:
        print("[gorev_uret] UYARI: soru_yok için kullanılabilir soru_var sorusu bulunamadı!", file=sys.stderr, flush=True)
        return []

    kullanim_sayisi = {i: 0 for i in range(len(gecerli_havuz))}
    sonuclar = []

    for idx, p_b in enumerate(soru_yok_paragraflar):
        metin_b = p_b["metin"]
        baslik_b = p_b.get("madde_baslik", "")
        pid_b = p_b["id"]

        b_kelimeler, b_akronimler = metin_kelime_kokleri(metin_b)
        b_sayilar = sayilari_cikar(metin_b, tekil_bir_say=True)
        b_aylar = aylari_cikar(metin_b)
        b_icerik = turkce_icerik_kelimeleri(metin_b)

        # Az kullanılmış ve özel ad içeren soruları öncele
        aday_indeksler = list(range(len(gecerli_havuz)))
        rng.shuffle(aday_indeksler)
        aday_indeksler.sort(key=lambda k: (kullanim_sayisi[k], 0 if gecerli_havuz[k]["ozel_sayisi"] > 0 else 1))

        secilen_idx = None
        for maks_ortak_kelime in (0, 1):
            for k in aday_indeksler:
                q = gecerli_havuz[k]
                if q["kaynak_id"] == pid_b or q["kaynak_baslik"] == baslik_b:
                    continue
                # Sorudaki hiçbir sayı/ay B metninde geçmesin
                if q["sayilar"] & b_sayilar:
                    continue
                if q["aylar"] & b_aylar:
                    continue
                # Sorudaki hiçbir özel ad B metninde geçmesin
                if any(ozel_ad_metinde_var_mi(ad, b_kelimeler, b_akronimler) for ad in q["ozel_adlar"]):
                    continue
                # Ayrıca sorudaki ilk kelime büyük harfli özel ad olabilir (cümle başı da olsa kontrol et)
                ilk_m = re.match(r"^\s*([A-ZÇĞİÖŞÜ][a-zçğıöşü]{2,24})", q["soru"])
                if ilk_m:
                    ilk_k = ilk_m.group(1)
                    if ozel_ad_metinde_var_mi(ilk_k, b_kelimeler, b_akronimler):
                        continue
                # İçerik kelimesi çakışması denetimi
                if len(q["icerik"] & b_icerik) > maks_ortak_kelime:
                    continue
                secilen_idx = k
                break
            if secilen_idx is not None:
                break

        if secilen_idx is None:
            continue

        kullanim_sayisi[secilen_idx] += 1
        q = gecerli_havuz[secilen_idx]
        yerel_rng = random.Random(seed + 100000 + idx)
        kull = soru_kullanici_mesaji_kur(q["soru"], metin_b, yerel_rng)
        cevap = yerel_rng.choice(SORU_YOK_CEVAPLARI)

        sonuclar.append({
            "id": f"{pid_b}_soru_yok",
            "gorev": "soru_yok",
            "paragraf_id": pid_b,
            "madde_baslik": baslik_b,
            "metin": metin_b,
            "soru": q["soru"],
            "kaynak_soru_paragraf_id": q["kaynak_id"],
            "messages": mesaj_listesi_kur(kull, cevap, yerel_rng),
            "uretici_ham": f"[kural_tabanli] kaynak_paragraf={q['kaynak_id']}",
            "finish_reason": "stop",
        })

    return sonuclar


def bolumu_isle(
    girdi_yol: Path,
    cikti_yol: Path,
    istemci: OpenAIIstemci,
    paralel: int,
    limit: int,
    seed: int,
    devam: bool,
) -> dict:
    t0 = time.time()
    paragraflar = [json.loads(l) for l in girdi_yol.open(encoding="utf-8") if l.strip()]
    if limit > 0:
        paragraflar = paragraflar[:limit]

    mevcut_kayitlar: dict[str, dict] = {}
    if devam and cikti_yol.exists():
        for l in cikti_yol.open(encoding="utf-8"):
            if l.strip():
                o = json.loads(l)
                mevcut_kayitlar[o["paragraf_id"]] = o

    # Dengeli görev dağılımı (her 6 paragrafta 6 görev türünden 1'er tane, karıştırılmış)
    rng = random.Random(seed)
    atamalar: list[tuple[dict, str, int]] = []
    gorev_sirasi: list[str] = []
    while len(gorev_sirasi) < len(paragraflar):
        blok = list(GOREV_TURLERI)
        rng.shuffle(blok)
        gorev_sirasi.extend(blok)

    llm_isler = []
    soru_yok_paragraflar = []
    for i, (p, g) in enumerate(zip(paragraflar, gorev_sirasi)):
        if p["id"] in mevcut_kayitlar:
            continue
        if g == "soru_yok":
            soru_yok_paragraflar.append(p)
        else:
            llm_isler.append((p, g, seed + i * 31 + 7))

    uretilenler: list[dict] = list(mevcut_kayitlar.values())
    hatalar = 0
    tamam = 0
    toplam_llm = len(llm_isler)

    print(
        f"[gorev_uret] {girdi_yol.name} -> {cikti_yol.name}: "
        f"toplam={len(paragraflar)}, mevcut={len(mevcut_kayitlar)}, "
        f"llm={toplam_llm}, soru_yok={len(soru_yok_paragraflar)}, paralel={paralel}",
        flush=True,
    )

    if llm_isler:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, paralel)) as ex:
            fut_map = {
                ex.submit(llm_gorevi_uret, istemci, p, g, s): (p, g)
                for p, g, s in llm_isler
            }
            for fut in concurrent.futures.as_completed(fut_map):
                p, g = fut_map[fut]
                tamam += 1
                try:
                    kayit = fut.result()
                    uretilenler.append(kayit)
                except Exception as e:
                    hatalar += 1
                    print(f"  [HATA] {p['id']} ({g}): {e}", file=sys.stderr, flush=True)
                if tamam % 25 == 0 or tamam == toplam_llm:
                    print(
                        f"  [{time.time()-t0:5.1f}s] llm={tamam}/{toplam_llm}, hata={hatalar}",
                        flush=True,
                    )

    # soru_yok örneklerini aynı bölümdeki soru_var havuzundan model kullanmadan kur
    soru_var_havuzu = [o for o in uretilenler if o.get("gorev") == "soru_var"]
    if soru_yok_paragraflar:
        soru_yok_sonuc = soru_yok_eslestir(soru_yok_paragraflar, soru_var_havuzu, seed)
        uretilenler.extend(soru_yok_sonuc)
        print(
            f"  [soru_yok] hedef={len(soru_yok_paragraflar)}, kurulan={len(soru_yok_sonuc)}, "
            f"havuz={len(soru_var_havuzu)}",
            flush=True,
        )

    # Paragraf sırasına göre düzenli yaz
    sira = {p["id"]: i for i, p in enumerate(paragraflar)}
    uretilenler.sort(key=lambda o: sira.get(o["paragraf_id"], 10**9))

    cikti_yol.parent.mkdir(parents=True, exist_ok=True)
    with cikti_yol.open("w", encoding="utf-8") as f:
        for o in uretilenler:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    dagilim: dict[str, int] = {}
    for o in uretilenler:
        dagilim[o["gorev"]] = dagilim.get(o["gorev"], 0) + 1

    ozet = {
        "girdi": str(girdi_yol),
        "cikti": str(cikti_yol),
        "toplam_yazilan": len(uretilenler),
        "hata": hatalar,
        "dagilim": dagilim,
        "sure_sn": round(time.time() - t0, 1),
    }
    print(f"[gorev_uret] BİTTİ: {json.dumps(ozet, ensure_ascii=False)}", flush=True)
    return ozet


def main():
    ap = argparse.ArgumentParser(description="Metne sadakat görev örnekleri üretir.")
    ap.add_argument("--url", default="http://127.0.0.1:8000", help="OpenAI uyumlu sunucu URL'si")
    ap.add_argument("--model", default="Qwen/Qwen3-32B", help="Üretici model adı")
    ap.add_argument("--api_key", default="EMPTY", help="İsteğe bağlı API anahtarı")
    ap.add_argument("--paralel", type=int, default=8, help="Eşzamanlı istek sayısı")
    ap.add_argument("--temperature", type=float, default=0.3, help="Örnekleme sıcaklığı")
    ap.add_argument("--max_tokens", type=int, default=512, help="En fazla üretim tokenı")
    ap.add_argument("--timeout", type=int, default=120, help="İstek zaman aşımı (sn)")
    ap.add_argument(
        "--dusunme_acik",
        action="store_true",
        help="Varsayılan olarak düşünme kapalıdır (enable_thinking=False); bunu verirseniz kapatma bayrağı gönderilmez",
    )
    ap.add_argument("--egitim_girdi", default="paragraf_egitim.jsonl")
    ap.add_argument("--test_girdi", default="paragraf_test.jsonl")
    ap.add_argument("--egitim_cikti", default="ham_egitim.jsonl")
    ap.add_argument("--test_cikti", default="ham_test.jsonl")
    ap.add_argument("--limit_egitim", type=int, default=0, help="0 = tüm eğitim paragrafları")
    ap.add_argument("--limit_test", type=int, default=0, help="0 = tüm test paragrafları; -1 = testi atla")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--devam", action="store_true", help="Var olan çıktı dosyasındaki paragrafları atla")
    args = ap.parse_args()

    istemci = OpenAIIstemci(
        url=args.url,
        model=args.model,
        api_key=args.api_key,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        dusunme_kapali=not args.dusunme_acik,
    )

    egitim_g = Path(args.egitim_girdi)
    if egitim_g.exists() and args.limit_egitim >= 0:
        bolumu_isle(
            egitim_g,
            Path(args.egitim_cikti),
            istemci,
            args.paralel,
            args.limit_egitim,
            args.seed,
            args.devam,
        )

    test_g = Path(args.test_girdi)
    if test_g.exists() and args.limit_test >= 0:
        bolumu_isle(
            test_g,
            Path(args.test_cikti),
            istemci,
            args.paralel,
            args.limit_test,
            args.seed + 99991,
            args.devam,
        )


if __name__ == "__main__":
    main()
