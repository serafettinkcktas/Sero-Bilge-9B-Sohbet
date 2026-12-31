# Sero-Bilge-9B-Sohbet

Bilge ile kendi bilgisayarında Türkçe sohbet edebilirsin. Hesap açmana veya kod yazmana gerek yok. İlk indirmeden sonra aynı modeli internetsiz de kullanabilirsin.

[Built with Bilge — Bilge ile geliştirilmiştir](https://bilge.gov.tr/license) · TÜBİTAK BİLGEM’in Bilge-9B modeli üzerine kurulmuş bağımsız, deneysel bir çalışmadır. Resmî TÜBİTAK sürümü değildir.

**Araç sürümü ne durumda?** Bilge’nin Türkçe istekler için uygun aracı seçmesini test ediyoruz. Örneğin “Bu klasördeki dosyaları listele” dediğinde Bilge aracı seçer, bağlı uygulama dosyaları listeler. Araç sürümü henüz indirilemiyor. Aşağıdaki hazır paketler yalnızca sohbet içindir.

## 1. Hangi sürümü indireyim?

Bilge’yi **ekran kartınla (GPU)** veya **işlemcinle (CPU)** çalıştırabilirsin. Bilgisayarına uygun **tek bir paket** indir. Ekran kartını bilmiyorsan CPU’yu seç.

| Bilgisayarım | Windows | Linux |
|---|---|---|
| NVIDIA GeForce RTX 30 serisi veya daha yeni | [CUDA indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Windows-CUDA.zip) | [Vulkan indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Linux-Vulkan.zip) |
| AMD Radeon, Intel Arc veya diğer Vulkan destekli NVIDIA kartları | [Vulkan indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Windows-Vulkan.zip) | [Vulkan indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Linux-Vulkan.zip) |
| Ayrı ekran kartım yok veya emin değilim | [CPU indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Windows-CPU.zip) | [CPU indir](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/download/v0.1.0-rc.1/Sero-Bilge-Linux-CPU.zip) |

**Örnek:** Windows ve RTX 3060 kullanıyorsan **CUDA indir**. Linux ve Intel Arc kullanıyorsan **Vulkan indir**. Ekran kartı sürümünü seçtiysen ayrıca CPU paketine ihtiyacın yok.

**Windows’ta ekran kartımın adını nasıl bulurum?** `Ctrl + Shift + Esc` tuşlarına birlikte bas. **Performans** bölümünde **GPU**’ya tıkla. İki GPU varsa ikisine de bak.

![Bilge’nin tarayıcıda açık sohbet ekranı](docs/gorseller/sohbet.png)

İndirdiğin `.zip` dosyası başlangıç paketidir. Bilge’nin kendisi 3. adımda inecek. GitHub’daki yeşil **Code** düğmesine basmana gerek yok.

- **Başlamadan önce:** İnternet bağlantın olsun. En küçük model 5,53 GB. Bilgisayarında bundan biraz daha fazla boş yer bırak. Dosya boyutu ile çalışırken gereken bellek (RAM) farklıdır.
- **Hangi bilgisayar?** Bu bağlantılar modern, 64 bit Intel veya AMD işlemcili (AVX2) bilgisayarlar içindir. CUDA ve Vulkan için uyumlu bir ekran kartı ve güncel sürücü gerekir. Telefon ve Mac için hazır paket yok.

## 2. ZIP dosyasını aç ve Bilge’yi başlat

**Windows**

1. **İndirilenler** klasörünü aç. İndirdiğin `Sero-Bilge-Windows-` ile başlayan ZIP dosyasına sağ tıkla.
2. **Tümünü ayıkla** → **Ayıkla** seçeneğine tıkla. Dosyayı doğrudan ZIP’in içinden çalıştırma.
3. Çıkardığın klasörü aç. İçeride aynı isimli bir klasör daha varsa ona gir. **`Baslat.bat`** dosyasına çift tıkla. Windows dosya uzantılarını gizliyorsa adı **Baslat** görünebilir.

**Linux**

ZIP’i çıkar. `baslat.sh` dosyasının bulunduğu klasöre gir. Boş bir yere sağ tıkla, **Terminalde Aç** seçeneğini seç. Şunu yazıp **Enter** tuşuna bas:

```bash
bash baslat.sh
```

## 3. 1 yaz ve Enter’a bas

Açılan pencerede **`Seçim [2]:`** yazısını bul. Klavyeden **1** yaz, sonra **Enter**’a bas. Böylece en küçük modeli indirirsin. Hiçbir şey yazmadan Enter’a basarsan daha büyük olan ikinci model iner.

![Seçim menüsü örneği: 1 ile 5,53 GB boyutundaki Q4_K_M seçilir](docs/gorseller/secim.png)

İndirme bitince program dosyayı kontrol eder. **Bu pencereyi açık bırak.** Bilge hazır olunca sohbet sayfası tarayıcında açılır.

## 4. İlk mesajını gönder

**Type a message...** yazan kutuya tıkla, aşağıdaki soruyu yaz ve **Enter**’a bas. Yanıtın gelmesi özellikle işlemciyle çalışırken biraz sürebilir.

> Gökkuşağı nasıl oluşur? İki kısa cümleyle anlat.

![Göndermeden önce örnek sorunun yazıldığı mesaj kutusu](docs/gorseller/mesaj.png)

**Kapatmak için** ilk açılan pencereye dön ve **Ctrl + C** tuşlarına birlikte bas. Yalnızca tarayıcı sekmesini kapatmak Bilge’yi durdurmaz.

**Yarın tekrar konuşmak için** aynı klasörden Bilge’yi başlat ve yine **1** yazıp Enter’a bas. Dosyayı taşımadıysan tekrar indirmez.

> Bilge bazen yanlış cevap verebilir. Önemli bilgileri başka bir kaynaktan da kontrol et. Şifrelerini veya adresini sohbete yazma.

## Bir şey ters giderse

- **Ekran kartıyla açılmadı.** Windows’ta CUDA çalışmazsa Vulkan’ı dene. Vulkan da açılmazsa CPU paketini seç.
- **Sohbet sayfası açılmadı.** İlk pencerede `Hazır:` yazısının yanındaki adresi kopyala. Tarayıcının adres çubuğuna yapıştırıp Enter’a bas.
- **İndirme yarıda kaldı.** Bilge’yi aynı klasörden yeniden başlat ve aynı numarayı seç. İndirme kaldığı yerden devam eder.
- **Bellek yetmedi.** Diğer uygulamaları kapatıp **1** ile tekrar dene.
- **Windows güvenlik uyarısı gösterdi.** Uyarıyı atlama. Dosyanın bu projenin [sürüm sayfasından](https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet/releases/tag/v0.1.0-rc.1) geldiğini bir yetişkinle kontrol et.

[Donanım, elle indirme ve hata çözümleri](launcher/KULLANIM.md) · [Hugging Face model dosyaları](https://huggingface.co/Serafettin/Sero-Bilge-9B-Sohbet)

## Proje ve lisans

[Built with Bilge — Bilge ile geliştirilmiştir](https://bilge.gov.tr/license). Derived from Bilge-9B, developed by TÜBİTAK BİLGEM. Independent work, not an official release. No affiliation or endorsement implied.

[Veri kaynakları ve değişiklikler](CHANGES.md) · [Lisans](LICENSE) · [Bildirim](NOTICE) · [Marka kuralları](TRADEMARK.md)

<details>
<summary><strong>Geliştiriciler için: eğitim, ölçüm ve llama.cpp</strong></summary>

Türkçe sohbet için iki aşamalı LoRA deneyinin eğitim betikleri, istem biçimi, uyumluluk yaması ve seçili ölçüm araçları. Burada ağırlık, erişim anahtarı, üçüncü taraf eğitim metni veya kullanıcı sohbet geçmişi yoktur. Deney tam bit düzeyinde tekrarlanamaz: sohbet veri revizyonları başlangıçta sabitlenmedi, sentetik üretim ve kayan nokta sonuçları değişebilir. Kod ve testler yapay zekâ ajanlarının yardımıyla hazırlanmıştır.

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

</details>
