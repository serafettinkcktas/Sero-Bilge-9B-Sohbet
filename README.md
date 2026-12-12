# Sero-Bilge-9B-Sohbet • v0.1 Experimental

[Built with Bilge — Bilge ile geliştirilmiştir](https://bilge.gov.tr/license). Derived from Bilge-9B, developed by TÜBİTAK BİLGEM. Independent work, not an official release. No affiliation or endorsement implied.

[Model package](https://huggingface.co/Serafettin/Sero-Bilge-9B-Sohbet) · [Data sources and changes](CHANGES.md) · [License](LICENSE)

Türkçe sohbet için iki aşamalı LoRA deneyinin eğitim betikleri, istem biçimi, uyumluluk yaması ve seçili ölçüm araçları. Burada ağırlık, erişim anahtarı, üçüncü taraf eğitim metni veya kullanıcı sohbet geçmişi yoktur. Deney tam bit düzeyinde tekrarlanamaz: sohbet veri revizyonları başlangıçta sabitlenmedi, sentetik üretim ve kayan nokta sonuçları değişebilir. Kod ve testler yapay zekâ ajanlarının yardımıyla hazırlanmıştır.

## Hazır çalıştırma

[Kurulum ve donanım seçimi](launcher/KULLANIM.md) · [Paketler (yayımlandığında)](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases)

Arşivi çıkarın. Windows'ta `Baslat.bat`, Linux'ta `bash baslat.sh`. Enter ile Q5_K_M seçilir. Başlatıcı yalnız seçilen GGUF'u indirir ve SHA-256 doğrulamasından sonra tarayıcıyı açar. Özel depo aşamasında yetkili kullanıcı dosyayı `gguf/` altına elle yerleştirmelidir.

## Eğitim

Python 3.13, PyTorch, Transformers, Accelerate, PEFT, Datasets, Requests ve SentencePiece kullanır. Taban erişimini kendi hesabınızla önceden sağlayın. Çalışma alanı `/content` olan GPU ortamı içindir. Gizli anahtarları koda yazmayın. Komutlar büyük model indirir ve eğitim GPU zamanı kullanır.

```bash
cd training
python egit.py --n 0 --epochs 1 --kimlik_tekrar 3 --kimlik_dosya kimlik_v1.jsonl --save_steps 150 --eval_steps 200 --cikti /content/tam --base_karsilastir
# İkinci aşama için önce aşağıda belirtilen ek veriyi hazırlayın.
python egit.py --n 2000 --epochs 1 --lr 5e-5 --adapter_baslat /content/tam/adapter --kimlik_tekrar 3 --kimlik_dosya kimlik_v2.jsonl --ek_veri sadakat_egitim.jsonl --save_steps 1000 --eval_steps 50 --cikti /content/devam
```

`paragraf_sec.py` Türkçe Vikipedi paragraflarını seçer. `gorev_uret.py` yerel OpenAI uyumlu bir uç nokta gerektirir; deneyde Qwen/Qwen3-32B-AWQ kullanıldı. Komut seçenekleri için `--help`. `filtre.py` kural tabanlıdır, anlamsal doğruluğu garanti etmez. Paylaşılan sürümde tek basamaklı yanıtların yanlış reddedilmesi düzeltildi. Eğitim verisiyle test verisini birleştirmeyin.

## Ölçüm

```bash
(cd training && python -m unittest test_filtre)
python evaluation/puanla.py /path/to/predictions.jsonl
python evaluation/mmlu.py /path/to/TurkishMMLU /path/to/predictions-mmlu.jsonl
# Yeni bir yerel birleşik modelle tekrar üretmek için son komuta --model /path/to/model ekleyin.
```

`test.jsonl` yalnız değerlendirme içindir. Modele sadece `messages` alanını verin. Her çıktı satırında `id`, `text`, `finish_reason`, `model` olmalı. Örneklem 100 kalıbın beşer varyantıdır. Eksiksiz puanlama için tüm 500 benzersiz kimliği kullanın. Greedy, 384 yeni token, tekrar cezası 1.0. Kod görevlerinde üretilen kodu çalıştırmayın.

`evaluation/manifest.json` AYueksel/TurkishMMLU veri revizyonunu ve dokuz dosyanın özetini belirtir. `mmlu.py` aynı sabit istemi ve ilk maksimum şık kuralını kullanır. Yeni üretim tekli ve birleşik modelledir; eski ölçüm 16’lık gruplarda, ayrı adaptörle yapıldı. Eşit BF16 değerleri ve şablon etkisi yüzünden sonuçları resmî sıralamayla karşılaştırmayın. Kısmi XCOPA ve Belebele kaynak notları: `evaluation/KAYNAK.md`.

| Ayrı adaptör | 900 soru | 500 katı kontrol | 240 alt görev |
|---|---:|---:|---:|
| Base | 209 | 3 | 37 |
| İlk | 251 | 100 | 193 |
| Devam | 250 | 105 | 193 |

## llama.cpp

`compat/bilge.patch` applies to ggml-org/llama.cpp `7bc939427c7bb76d770e90d944790db5bc3eabfd`. See `compat/LLAMA-LICENSE`. Model weights and model changes are governed by the Bilge Community License, not an Apache-only model license. Dataset terms are separate. This repository does not grant new rights to third-party material.
