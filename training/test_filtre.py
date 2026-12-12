#!/usr/bin/env python3
"""filtre.py ve metin_araclari.py için birim testleri.

Kullanım:
  python test_filtre.py
"""
import unittest

from filtre import ornegi_denetle
from metin_araclari import sayilari_cikar, uydurma_ozel_adlari_bul, uydurma_sayilari_bul

ORNEK_METIN = (
    "Ankara Büyükşehir Belediyesi, 2023 yılının Ocak ayında kış aylarında yaşanan "
    "su kesintilerini önlemek amacıyla Zonguldak merkezli bir firmayla eski boru "
    "hatlarını yenileme çalışması başlattı. Çalışmaların üç ay sürmesi ve toplam "
    "3.000.000 liralık bütçeyle tamamlanması bekleniyor. Proje, Türkiye Büyük Millet "
    "Meclisi komisyonuna da sunuldu ve Fransa kaynaklı borular kullanıldı."
)


class TestMetinAraclari(unittest.TestCase):
    def test_sayi_rakam_yazi_eslesmesi(self):
        self.assertEqual(sayilari_cikar("üç ay"), {"3"})
        self.assertEqual(sayilari_cikar("3 ay"), {"3"})
        self.assertEqual(sayilari_cikar("iki bin yirmi üç"), {"2023"})
        self.assertEqual(sayilari_cikar("3 milyon"), {"3", "3000000"})
        self.assertEqual(sayilari_cikar("3.000.000"), {"3000000"})
        # Tekil belgisiz sıfat "bir" atlanır
        self.assertEqual(sayilari_cikar("Güzel bir gün geçti."), set())
        # "yer altı" 6 olarak algılanmaz
        self.assertEqual(sayilari_cikar("Şehirde yer altı hatları yenilendi."), set())

    def test_uydurma_sayi_ve_ay(self):
        # Doğru eşleşmeler: "üç" <-> "3", "3.000.000" <-> "3 milyon", "2023" <-> "iki bin yirmi üç"
        self.assertEqual(
            uydurma_sayilari_bul(
                "Proje iki bin yirmi üç yılında 3 ay sürecek ve 3 milyon liraya mal olacak.",
                ORNEK_METIN,
            ),
            [],
        )
        # Uydurma sayı ("beş" / "5")
        self.assertIn("5", uydurma_sayilari_bul("Çalışmalar beş ay sürecek.", ORNEK_METIN))
        self.assertIn("2025", uydurma_sayilari_bul("Proje 2025 yılında başladı.", ORNEK_METIN))
        # Uydurma ay adı ("Mart" kaynakta yok)
        self.assertIn("ay:mart", uydurma_sayilari_bul("Çalışma Mart ayında başladı.", ORNEK_METIN))

    def test_ozel_ad_ek_ve_yumusama(self):
        # Kesme işareti, ünsüz yumuşaması, türetme ve akronim toleransı
        dogru = (
            "Proje Ankara'da yürütülüyor, Zonguldağa bağlı firma Fransız boruları kullanıyor "
            "ve rapor TBMM komisyonuna sunuldu."
        )
        self.assertEqual(uydurma_ozel_adlari_bul(dogru, ORNEK_METIN), [])

        # Uydurma özel adlar yakalanmalı
        uydurma = uydurma_ozel_adlari_bul(
            "Proje İzmir'de yürütülüyor ve NATO desteği aldı.", ORNEK_METIN
        )
        self.assertIn("İzmir", uydurma)
        self.assertIn("NATO", uydurma)

        # Benzer ama farklı şehir adları karışmamalı (İzmir != İzmit)
        uydurma2 = uydurma_ozel_adlari_bul(
            "Toplantı İzmit şehrinde yapıldı.",
            "Toplantı 2022 yılında İzmir kentinde gerçekleştirildi.",
        )
        self.assertIn("İzmit", uydurma2)


class TestFiltreKurallari(unittest.TestCase):
    def test_ozet_tek_dogru_ve_hatali(self):
        dogru = (
            "Ankara Büyükşehir Belediyesi, 2023 Ocak ayında su kesintilerini önlemek için "
            "3 ay sürecek ve 3 milyon liralık boru yenileme çalışması başlattı."
        )
        self.assertEqual(ornegi_denetle(dogru, ORNEK_METIN, "ozet_tek"), [])

        cok_cumle = (
            "Belediye 2023 yılında boru yenileme çalışması başlattı. "
            "Çalışmanın 3 ay sürmesi bekleniyor."
        )
        self.assertIn("ozet_tek_cok_cumle", ornegi_denetle(cok_cumle, ORNEK_METIN, "ozet_tek"))

        uydurma_sayi = (
            "Ankara Büyükşehir Belediyesi, 2023 yılında su kesintilerini önlemek için "
            "beş ay sürecek bir çalışma başlattı."
        )
        self.assertIn("uydurma_sayi_tarih", ornegi_denetle(uydurma_sayi, ORNEK_METIN, "ozet_tek"))

        uydurma_ad = (
            "Belediye, 2023 yılında Bursa'daki boru hatlarını yenilemek için "
            "3 ay sürecek bir çalışma başlattı."
        )
        self.assertIn("uydurma_ozel_ad", ornegi_denetle(uydurma_ad, ORNEK_METIN, "ozet_tek"))

    def test_ozet_madde(self):
        dogru = (
            "- Ankara Büyükşehir Belediyesi, 2023 Ocak ayında eski boru hatlarını yenilemeye başladı.\n"
            "- Çalışmanın 3 ay sürmesi ve 3 milyon lira bütçeyle bitmesi bekleniyor.\n"
            "- Proje TBMM komisyonuna sunuldu ve Fransız kaynaklı borular kullanıldı."
        )
        self.assertEqual(ornegi_denetle(dogru, ORNEK_METIN, "ozet_madde"), [])

        # Numaralı liste (1. 2. 3.) 1 ve 2'yi uydurma sayı sanmamalı
        numarali = (
            "1. Belediye 2023 yılında su kesintilerini önlemek için çalışma başlattı.\n"
            "2. Çalışmaların 3 ay sürmesi bekleniyor.\n"
            "3. Projede Fransa kaynaklı borular kullanıldı."
        )
        self.assertEqual(ornegi_denetle(numarali, ORNEK_METIN, "ozet_madde"), [])

        iki_madde = (
            "- Belediye 2023 yılında çalışma başlattı.\n"
            "- Çalışmaların 3 ay sürmesi bekleniyor."
        )
        self.assertIn("ozet_madde_sayi", ornegi_denetle(iki_madde, ORNEK_METIN, "ozet_madde"))

    def test_cikar_json(self):
        dogru = '{"kurum": "Ankara Büyükşehir Belediyesi", "yil": 2023, "sure": "üç ay"}'
        self.assertEqual(ornegi_denetle(dogru, ORNEK_METIN, "cikar_json"), [])

        bozuk = '{"kurum": "Ankara Büyükşehir Belediyesi", "yil": 2023'
        self.assertIn("gecersiz_json", ornegi_denetle(bozuk, ORNEK_METIN, "cikar_json"))

        uydurma_deger = '{"kurum": "İstanbul Belediyesi", "yil": 2023}'
        nedenler = ornegi_denetle(uydurma_deger, ORNEK_METIN, "cikar_json")
        self.assertTrue(
            "uydurma_ozel_ad" in nedenler or "json_deger_metinde_yok" in nedenler,
            f"Beklenen eleme nedeni yok: {nedenler}",
        )

        uydurma_json_sayi = '{"yil": 2024, "sure": "üç ay"}'
        self.assertIn("uydurma_sayi_tarih", ornegi_denetle(uydurma_json_sayi, ORNEK_METIN, "cikar_json"))

    def test_soru_var_ve_soru_yok(self):
        self.assertEqual(ornegi_denetle("Üç ay sürmesi bekleniyor.", ORNEK_METIN, "soru_var"), [])
        self.assertEqual(ornegi_denetle("Su kesintilerini önlemek için.", ORNEK_METIN, "soru_var"), [])
        # Brief'teki klasik halüsinasyon: "elektrik kesintisi" metinde yok!
        self.assertIn(
            "soru_var_metinde_yok",
            ornegi_denetle("Elektrik kesintisi.", ORNEK_METIN, "soru_var"),
        )
        self.assertIn(
            "soru_var_metinde_yok",
            ornegi_denetle("Bu bilgi verilen metinde yok.", ORNEK_METIN, "soru_var"),
        )

        # soru_yok doğru ve hatalı
        self.assertEqual(
            ornegi_denetle("Bu bilgi verilen metinde yok.", ORNEK_METIN, "soru_yok"), []
        )
        self.assertIn(
            "soru_yok_bicim",
            ornegi_denetle(
                "Bu bilgi verilen metinde yok. Ancak çalışma 2023 yılında başladı.",
                ORNEK_METIN,
                "soru_yok",
            ),
        )

    def test_yeniden_yaz_kelime_siniri(self):
        kisa = "Belediye, 2023 yılında su kesintilerini önlemek için üç ay sürecek boru yenileme başlattı."
        self.assertEqual(
            ornegi_denetle(kisa, ORNEK_METIN, "yeniden_yaz", kelime_siniri=15), []
        )
        self.assertIn(
            "kelime_siniri_asildi",
            ornegi_denetle(kisa, ORNEK_METIN, "yeniden_yaz", kelime_siniri=8),
        )

    def test_genel_eleme_nedenleri(self):
        self.assertIn("bos_cevap", ornegi_denetle("   ", ORNEK_METIN, "ozet_tek"))
        self.assertIn(
            "think_etiketi",
            ornegi_denetle("<think>düşünüyorum</think> Belediye çalışma başlattı.", ORNEK_METIN, "ozet_tek"),
        )
        self.assertIn(
            "gereksiz_giris",
            ornegi_denetle("Elbette! Belediye 2023 yılında çalışma başlattı.", ORNEK_METIN, "ozet_tek"),
        )
        self.assertIn(
            "turkce_degil",
            ornegi_denetle(
                "The municipality started a pipe renewal project in 2023 that will last three months.",
                ORNEK_METIN,
                "ozet_tek",
            ),
        )
        tekrarli = (
            "Ankara Büyükşehir Belediyesi 2023 yılında boru hatlarını yenileme çalışması başlattı. "
            "Ankara Büyükşehir Belediyesi 2023 yılında boru hatlarını yenileme çalışması başlattı."
        )
        self.assertIn("tekrar_dongusu", ornegi_denetle(tekrarli, ORNEK_METIN, "yeniden_yaz"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
