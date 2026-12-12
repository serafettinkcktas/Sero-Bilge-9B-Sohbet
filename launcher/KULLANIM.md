# Sero-Bilge-9B-Sohbet • Türkçe yerel sohbet

**Bilge ile geliştirilmiştir — Built with Bilge** · https://bilge.gov.tr/license

Derived from Bilge-9B, developed by TÜBİTAK BİLGEM. Bağımsız deneysel çalışma; resmî TÜBİTAK sürümü değildir. Önce LICENSE, NOTICE, TRADEMARK.md ve CHANGES.md dosyalarını okuyun. Model hesap, kod, bilgi ve yapılandırılmış çıktılarda hata yapabilir.

## İlk açılış

1. Bilgisayarınıza uygun **tek** x86-64 arşivini yazılabilir bir klasöre çıkarın. Windows için güncel Visual C++ x64 çalışma zamanı, Linux için Ubuntu 24.04 veya uyumlu sistem ve modern AVX2 CPU önerilir. Python, Git ve derleyici gerekmez.
   - Windows-Vulkan / Linux-Vulkan: Intel Arc, AMD veya NVIDIA; güncel Vulkan sürücüsü ve Vulkan yükleyicisi gerekir.
   - Windows-CUDA: RTX 30 ve daha yeni NVIDIA kartları için CUDA 12.4 (sm_86 + PTX); uyumlu sürücü gerekir. NVIDIA çalışma zamanı bileşenleri kendi lisanslarına tabidir. Sorun yaşarsanız Vulkan deneyin.
   - Windows-CPU / Linux-CPU: GPU sürücüsü gerekmez. Windows-CPU için AVX2 destekli x64 işlemci kullanın. İlk denemede 1 (Q4_K_M) seçin. Model sistem belleğinde çalışır.
2. Windows: **Baslat.bat** dosyasına çift tıklayın. Linux: arşivi çıkardığınız dizinde terminal açıp `bash baslat.sh` çalıştırın. Tanımadığınız paketi çalıştırmayın. Arşiv özetlerini SHA256SUMS ile kontrol edin.
3. 1 = Q4_K_M (5,53 GB), 2 veya Enter = Q5_K_M (6,44 GB), 3 = Q8_0 (9,60 GB). Rakamlar dosya boyutlarıdır. Bellek için ayrıca bağlam ve hesaplama alanı gerekir. Bellek sınırlıysa 1 ile başlayın.
4. Başlatıcı seçilen dosyayı Hugging Face'ten indirir, SHA-256 kontrolü yapar ve sunucu hazır olduğunda tarayıcıyı açar. Aynı dosya sonraki açılışlarda çevrimdışı kullanılabilir. Tarayıcı açılmazsa terminaldeki **Hazır** adresine gidin. Durdurmak için terminalde Ctrl+C kullanın; yalnızca sekmeyi kapatmak yetmez.

## Sorun giderme

- İndirme kesilirse aynı seçimi tekrar yapın. `.part` dosyasından devam edilir. SHA-256 hatasında belirtilen bozuk dosyayı başka bir konuma taşıyıp yeniden deneyin.
- **Elle indirme (isteğe bağlı):** Başlatıcı hesap bilgisi istemez. Otomatik indirme çalışmazsa https://huggingface.co/Serafettin/Sero-Bilge-9B-Sohbet/tree/72430e83524a65918da471870361dfb48e5f72bf/gguf adresinden seçtiğiniz dosyayı indirin ve adını değiştirmeden başlatıcının yanındaki `gguf` klasörüne koyun. Birleştirilmiş GGUF için ayrıca LoRA indirmeyin.
- Otomatik tarayıcı açılışını kapatmak için `SERO_NO_BROWSER=1`; GPU katmanlarını kapatmak için `SERO_CPU=1`. Vulkan paketinin sürücü bağımlılığı devam eder.
- Yerel API: ekranda görünen adrese `/v1/chat/completions` ekleyin. Yalnızca 127.0.0.1; 8181 doluysa farklı boş port seçilir. Bağlam 4096, tek oturum, sıcaklık 0, tekrar cezası 1.0. Aynı klasörde eşzamanlı indirme başlatmayın.
- Motor: ggml-org/llama.cpp 7bc939427c7bb76d770e90d944790db5bc3eabfd + `compat/bilge.patch`. Kod: https://github.com/serafettinkcktas/Sero-Bilge-9B-Sohbet
