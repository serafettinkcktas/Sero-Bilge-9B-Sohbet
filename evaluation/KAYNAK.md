# Kaynak, sürüm ve lisans • 12 Aralık 2026

Cetvel görev referansı: KUIS-AI/Cetvel `6119c517e06cce23aaeac103ce3504c9380655e3`. `tasks/xcopa/default_tr.yaml` (default_et üzerinden test ve etiket), `tasks/belebele_tr/belebele_tr.yaml` (tur_Latn, test). Yalnızca görev tanımları incelendi; depodaki kod çalıştırılmadı. Veri izinleri Cetvel kod lisansından alınmadı.[1][8][9]

- XCOPA — Ponti ve diğerleri (2020), COPA: Roemmele, Bejan ve Gordon (2011). `cambridgeltl/xcopa` HF `042f78955ba48e6404616762fa6e05e839c3907a`, tr/test, CC BY 4.0. Kaynak GitHub `e2e9d7f105a758ee869cd13e0fe251ef93a29840` altındaki insan çevirileri; ek diller yalnızca yön/etiket tutarlılığı için. Türkçe seçki aynı lisansla, değişiklik: seçim ve Türkçe soru/şık biçimi.[5][10][14]
- Belebele — Bandarkar ve diğerleri (2024), Facebook/Meta, FLORES pasajları; `facebook/belebele` HF `c8e56b6fb6e58e7000e648ffb8828375ac7c059b`, tur_Latn/test, CC BY-SA 4.0. Satırda özgün `link` ve `question_number` korundu. Seçki ve biçim uyarlaması CC BY-SA 4.0; paylaşımda atıf, kaynak, değişiklik ve aynı lisans korunmalı.[4][11]
- TurkBench: HF kuruluşunun açık veri listesi sorguda boştu; ekip test verisinin paylaşılmadığını açıkladı. Örnek ekranlarından soru derlenmedi, model gönderilmedi.[6][12]

## Ham veri edinimi

`ham/` altında doğrulanmış kopyalar bulunur. Gerekirse boş bir kopyada yalnız veri dosyalarını şu şekilde al; ardından `sha256sum -c girdi.sha256` çalıştır. Ağ erişimi hazırlama ve puanlama için gerekmez.

```sh
mkdir -p ham
for l in tr it zh et; do
  curl -fsSL "https://raw.githubusercontent.com/cambridgeltl/xcopa/e2e9d7f105a758ee869cd13e0fe251ef93a29840/data/$l/test.$l.jsonl" -o "ham/test.$l.jsonl"
done
curl -fsSL https://huggingface.co/datasets/cambridgeltl/xcopa/resolve/042f78955ba48e6404616762fa6e05e839c3907a/tr/test-00000-of-00001.parquet -o ham/tr.parquet
curl -fsSL https://huggingface.co/datasets/facebook/belebele/resolve/c8e56b6fb6e58e7000e648ffb8828375ac7c059b/data/tur_Latn.jsonl -o ham/tur_Latn.jsonl
```

## Sources

[1] https://github.com/KUIS-AI/Cetvel
[4] https://huggingface.co/datasets/facebook/belebele
[5] https://huggingface.co/datasets/cambridgeltl/xcopa
[6] https://huggingface.co/api/datasets?author=TurkBench
[8] https://github.com/KUIS-AI/Cetvel/tree/6119c517e06cce23aaeac103ce3504c9380655e3/tasks/xcopa
[9] https://github.com/KUIS-AI/Cetvel/tree/6119c517e06cce23aaeac103ce3504c9380655e3/tasks/belebele_tr
[10] https://creativecommons.org/licenses/by/4.0
[11] https://creativecommons.org/licenses/by-sa/4.0
[12] https://huggingface.co/spaces/TurkBench/TurkBench/discussions/6
[14] https://github.com/cambridgeltl/xcopa/tree/e2e9d7f105a758ee869cd13e0fe251ef93a29840/data
