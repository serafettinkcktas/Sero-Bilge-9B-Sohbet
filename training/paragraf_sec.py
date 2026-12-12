#!/usr/bin/env python3
"""Türkçe Vikipedi'den (wikimedia/wikipedia 20231101.tr, CC BY-SA 4.0)
metne sadakat eğitim ve test seti için yüksek kaliteli paragraflar seçer.

Kullanım:
  python paragraf_sec.py --egitim_n 4000 --test_n 200 --cikti_dizin .
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from pathlib import Path

from datasets import load_dataset

# Kısaltmalar: cümle sonu olarak sayılmayacak noktalı ifadeler
KISALTMALAR = {
    "dr", "prof", "doç", "yrd", "av", "alb", "gen", "org", "tğm", "yzb", "bnb",
    "vb", "vs", "vd", "bkz", "çev", "ed", "haz", "der", "akt", "yay", "s", "ss",
    "yy", "y", "mö", "ms", "m.ö", "m.s", "st", "hz", "mah", "cad", "sok", "no",
    "apt", "kat", "tel", "km", "cm", "mm", "kg", "gr", "lt", "ml", "tl", "kr",
    "inc", "ltd", "co", "corp", "mr", "mrs", "ms", "jr", "sr", "vol", "fig",
    "ş", "a.ş", "t.c", "t.b.m.m", "a.b.d", "s.s.c.b", "b.m", "y.y",
}

AYLAR_GUNLER = {
    "ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos",
    "eylül", "ekim", "kasım", "aralık", "pazartesi", "salı", "çarşamba",
    "perşembe", "cuma", "cumartesi", "pazar",
}

KESME_BOLUMLERI = {
    "kaynakça", "kaynaklar", "ayrıca bakınız", "dış bağlantılar", "notlar",
    "referanslar", "dipnotlar", "bibliyografya", "galeri", "ileri okuma",
    "okuma listesi", "ilgili maddeler", "bakınız", "ek okumalar",
}

ANLAM_AYRIMI_BELIRTI = (
    "anlam ayrımı",
    "şu anlamlara gelebilir",
    "aşağıdaki anlamlara gelebilir",
    "şunları ifade edebilir",
    "şu kişilere atıfta bulunabilir",
    "şu yerlere atıfta bulunabilir",
)

YASAK_PARCA = re.compile(
    r"(\[\[|\]\]|\{\{|\}\}|==|\||http://|https://|www\.|<ref|</|ISBN|ISSN|"
    r"doi:|Kategori:|Dosya:|Resim:|Şablon:|taslak|kaynak belirtilmeli|"
    r"→|←|•|\t)",
    re.I,
)

# Yalnız Latin (Türkçe + yaygın Avrupa harfleri), rakamlar ve standart noktalama/boşluk
# Arapça, Kiril, Çince, Yunanca vb. alfabe yoğunluğunu elemek için
LATIN_DISI_HARF = re.compile(
    r"[\u0370-\u03FF\u0400-\u052F\u0590-\u06FF\u0900-\u097F\u3000-\u9FFF\uAC00-\uD7AF]"
)

CUMLE_SONU_RE = re.compile(r"([.!?]+)(?=\s+|$)")
SAYI_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
OZEL_AD_RE = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,24})(?:['’][a-zçğıöşü]+)?\b")
KESMELI_OZEL_AD_RE = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,24})['’][a-zçğıöşü]+\b")
ROMEN_RE = re.compile(r"^[IVXLCDM]+$")
LISTE_BASI_RE = re.compile(r"^\s*(?:[-*–—•#]|\d+[.)]|\([a-z0-9]\)|\d{3,4}\s*[-–—])\s+")
SKOR_TABLO_RE = re.compile(r"(?:\b\d+\s*[-–]\s*\d+\b.*){3,}")
TAKVIM_BASLIK_RE = re.compile(
    r"^(?:\d{1,2}\s+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)|"
    r"(?:m\.?ö\.?\s*)?\d{1,4}(?:'[a-zçğıöşü]+)?)$",
    re.I,
)


def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def cumlelere_bol(metin: str) -> list[str]:
    """Türkçe kısaltma, sıra sayısı ve baş harf noktalarını koruyarak cümlelere böler."""
    # Noktaları koruma maskelemesi
    korunmus = metin

    # Ondalık/binlik sayı noktaları: 3.14, 1.000
    korunmus = re.sub(r"(\d)\.(\d)", r"\1<NOKTA>\2", korunmus)
    # Sıra sayıları ve yüzyıl/tarih: "19. yüzyıl", "2. Dünya", "15.000"
    korunmus = re.sub(r"(\b\d{1,3})\.(?=\s+[a-zçğıöşüA-ZÇĞİÖŞÜ])", r"\1<NOKTA>", korunmus)
    # Tek harfli kısaltmalar / baş harfler: "M. Kemal", "J. R. R. Tolkien", "T. C."
    korunmus = re.sub(r"\b([A-ZÇĞİÖŞÜ])\.(?=\s+[A-ZÇĞİÖŞÜ])", r"\1<NOKTA>", korunmus)
    # Çok parçalı kısaltmalar: M.Ö., T.C., A.Ş., A.B.D.
    korunmus = re.sub(r"\b(?:[A-ZÇĞİÖŞÜa-zçğıöşü]\.){2,}", lambda m: m.group(0).replace(".", "<NOKTA>"), korunmus)

    # Bilinen kısaltmalar
    def kisaltma_degis(m: re.Match) -> str:
        kelime = tr_lower(m.group(1))
        if kelime in KISALTMALAR:
            return m.group(1) + "<NOKTA>"
        return m.group(0)

    korunmus = re.sub(r"\b([A-Za-zÇĞİÖŞÜçğıöşü]{1,5})\.(?=\s)", kisaltma_degis, korunmus)

    parcalar = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ\"'«(“\d])", korunmus)
    cumleler = []
    for p in parcalar:
        c = p.replace("<NOKTA>", ".").strip()
        if c:
            cumleler.append(c)
    return cumleler


def ozel_adlari_bul(cumleler: list[str]) -> set[str]:
    """Paragraftaki farklı özel adların normalize köklerini döndürür."""
    adlar = set()
    for cumle in cumleler:
        # Cümle başındaki kesmeli özel adları al (örn: "Türkiye'de ...", "İstanbul'un ...")
        ilk_kelime_es = re.match(r"^\s*[\"'«(“]*([A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,24})(?:['’][a-zçğıöşü]+)?", cumle)
        ilk_bitis = ilk_kelime_es.end() if ilk_kelime_es else 0

        for m in KESMELI_OZEL_AD_RE.finditer(cumle):
            kok = tr_lower(m.group(1))
            if kok not in AYLAR_GUNLER and not ROMEN_RE.match(m.group(1)):
                adlar.add(kok[:6])

        # Cümle başı dışındaki büyük harfle başlayan kelimeler
        govde = cumle[ilk_bitis:]
        for m in OZEL_AD_RE.finditer(govde):
            kelime = m.group(1)
            if ROMEN_RE.match(kelime):
                continue
            kok = tr_lower(kelime)
            if kok in AYLAR_GUNLER or len(kok) < 2:
                continue
            # Öncesinde tırnak/iki nokta/nokta varsa cümle içi alıntı başı olabilir ama yine de çoğunlukla özel ad
            adlar.add(kok[:6])
    return adlar


def madde_uygun_mu(baslik: str, metin: str) -> bool:
    b_low = tr_lower(baslik).strip()
    if "(anlam ayrımı)" in b_low or b_low.endswith("listesi") or b_low.startswith("liste:"):
        return False
    if TAKVIM_BASLIK_RE.match(b_low):
        return False
    ilk_parca = tr_lower(metin[:400])
    if any(bel in ilk_parca for bel in ANLAM_AYRIMI_BELIRTI):
        return False
    return True


def paragraf_temizle(paragraf: str) -> str:
    p = re.sub(r"[\u200b\u200c\u200d\ufeff\xad]", "", paragraf)
    return re.sub(r"\s+", " ", p).strip()


def paragraf_temiz_ve_uygun_mu(paragraf: str, min_kar: int, max_kar: int) -> bool:
    p = paragraf_temizle(paragraf)
    n = len(p)
    if n < min_kar or n > max_kar:
        return False
    if LISTE_BASI_RE.match(p):
        return False
    if YASAK_PARCA.search(p):
        return False
    if LATIN_DISI_HARF.search(p):
        return False
    if SKOR_TABLO_RE.search(p):
        return False
    # Satır/paragraf düzgün bitmeli
    if not re.search(r"[.!?][\"'»)”]?$", p):
        return False
    # Parantez veya noktalama yoğunluğu aşırı olmamalı (tablo/formül/liste artığı)
    parantez_ici = sum(len(x) for x in re.findall(r"\([^)]*\)", p))
    if parantez_ici / n > 0.25:
        return False
    # Virgül/noktalı virgül yoğunluğu (uzun listeler)
    if p.count(";") >= 4 or p.count(",") > n / 25:
        return False
    # İki nokta ile biten veya çok fazla iki nokta içeren satırları ele
    if p.endswith(":") or p.count(":") >= 3:
        return False
    # Rakam oranı çok yüksek olmasın (istatistik tablosu dökümü)
    rakam_say = sum(ch.isdigit() for ch in p)
    if rakam_say / n > 0.18:
        return False

    # En az bir sayı/tarih içersin
    if not SAYI_RE.search(p):
        return False

    # 2–6 cümle
    cumleler = cumlelere_bol(p)
    if not (2 <= len(cumleler) <= 6):
        return False
    # Çok kısa artık cümle olmasın (en az 15 karakter)
    if any(len(c) < 15 for c in cumleler):
        return False

    # En az iki farklı özel ad
    ozel_adlar = ozel_adlari_bul(cumleler)
    if len(ozel_adlar) < 2:
        return False

    return True


def maddeden_paragraflari_cikar(metin: str, min_kar: int, max_kar: int, en_cok: int) -> list[str]:
    """Bir Vikipedi maddesinden kaynakça vb. bölümlere gelmeden uygun paragrafları seçer."""
    adaylar = []
    # Wikipedia 20231101.tr metinleri paragrafları \n\n veya tek \n ile ayırır;
    # bölüm başlıkları tek satırlık kısa satırlar olur.
    satirlar = metin.splitlines()
    tampon = []

    def tamponu_isle():
        if not tampon:
            return
        blok = " ".join(tampon).strip()
        tampon.clear()
        if paragraf_temiz_ve_uygun_mu(blok, min_kar, max_kar):
            adaylar.append(paragraf_temizle(blok))

    for satir in satirlar:
        s = satir.strip()
        if not s:
            tamponu_isle()
            continue
        s_low = tr_lower(s).strip(":.= ")
        if s_low in KESME_BOLUMLERI:
            tamponu_isle()
            break
        # Tek satırlık başlık benzeri satır (noktalama ile bitmeyen kısa satır)
        if len(s) < 70 and not re.search(r"[.!?:;\"')]$", s):
            tamponu_isle()
            continue
        # Wikipedia dump'ta her paragraf genelde kendi satırında olur;
        # tamponda zaten noktalama ile biten satır varsa ayrı paragraf olarak işle
        if tampon and re.search(r"[.!?][\"'»)”]?$", tampon[-1]):
            tamponu_isle()
        tampon.append(s)

    tamponu_isle()
    if len(adaylar) <= en_cok:
        return adaylar
    # İlk paragraf (giriş) + rastgele başka bir paragraf ya da en_cok adet
    return adaylar[:en_cok]


def main():
    ap = argparse.ArgumentParser(description="Türkçe Vikipedi'den sadakat paragrafları seçer.")
    ap.add_argument("--egitim_n", type=int, default=4000, help="Hedef eğitim paragraf sayısı")
    ap.add_argument("--test_n", type=int, default=200, help="Hedef test paragraf sayısı")
    ap.add_argument("--madde_basina_en_cok", type=int, default=2, help="Aynı maddeden en çok paragraf")
    ap.add_argument("--min_kar", type=int, default=250, help="En az karakter")
    ap.add_argument("--max_kar", type=int, default=900, help="En çok karakter")
    ap.add_argument("--shuffle_buffer", type=int, default=4000, help="Streaming karıştırma tamponu")
    ap.add_argument("--seed", type=int, default=42, help="Rastgelelik tohumu")
    ap.add_argument("--cikti_dizin", default=".", help="Çıktı klasörü")
    args = ap.parse_args()

    out_dir = Path(args.cikti_dizin)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    t0 = time.time()
    print(
        f"[paragraf_sec] wikimedia/wikipedia (20231101.tr) streaming başlıyor: "
        f"egitim={args.egitim_n}, test={args.test_n}, seed={args.seed}",
        flush=True,
    )

    ds = load_dataset("wikimedia/wikipedia", "20231101.tr", split="train", streaming=True)
    if args.shuffle_buffer > 0:
        ds = ds.shuffle(seed=args.seed, buffer_size=args.shuffle_buffer)

    egitim = []
    test = []
    egitim_maddeleri = set()
    test_maddeleri = set()
    gorulen_metinler = set()
    incelenen_madde = 0
    uygun_madde = 0

    # Test oranını madde bazında belirle (hedef test / toplam * 1.15 biraz güvenli pay)
    test_olasilik = (args.test_n / max(1, args.egitim_n + args.test_n)) * 1.2

    for row in ds:
        if len(egitim) >= args.egitim_n and len(test) >= args.test_n:
            break

        incelenen_madde += 1
        baslik = (row.get("title") or "").strip()
        url = (row.get("url") or "").strip()
        metin = row.get("text") or ""

        if not baslik or not metin:
            continue
        if baslik in egitim_maddeleri or baslik in test_maddeleri:
            continue
        if not madde_uygun_mu(baslik, metin):
            continue

        secilenler = maddeden_paragraflari_cikar(
            metin, args.min_kar, args.max_kar, args.madde_basina_en_cok
        )
        # Yinelenen metinleri at
        temiz_secilen = []
        for p in secilenler:
            h = hashlib.md5(p.encode("utf-8")).hexdigest()
            if h not in gorulen_metinler:
                gorulen_metinler.add(h)
                temiz_secilen.append(p)
        if not temiz_secilen:
            continue

        uygun_madde += 1

        # Bu maddeyi ya tamamen teste ya tamamen eğitime ata (madde sızıntısı sıfır)
        hedef_test = False
        if len(test) < args.test_n and len(egitim) < args.egitim_n:
            hedef_test = rng.random() < test_olasilik
        elif len(test) < args.test_n:
            hedef_test = True
        else:
            hedef_test = False

        if hedef_test:
            kalan = args.test_n - len(test)
            al = temiz_secilen[:kalan]
            test_maddeleri.add(baslik)
            for p in al:
                test.append({
                    "id": f"trwiki_test_{len(test)+1:04d}",
                    "madde_baslik": baslik,
                    "url": url,
                    "metin": p,
                })
        else:
            kalan = args.egitim_n - len(egitim)
            al = temiz_secilen[:kalan]
            egitim_maddeleri.add(baslik)
            for p in al:
                egitim.append({
                    "id": f"trwiki_egitim_{len(egitim)+1:05d}",
                    "madde_baslik": baslik,
                    "url": url,
                    "metin": p,
                })

        if incelenen_madde % 1000 == 0:
            print(
                f"  [{time.time()-t0:5.1f}s] incelenen={incelenen_madde}, "
                f"egitim={len(egitim)}/{args.egitim_n} ({len(egitim_maddeleri)} madde), "
                f"test={len(test)}/{args.test_n} ({len(test_maddeleri)} madde)",
                flush=True,
            )

    # Madde ayrıklığı doğrulaması
    kesisim = egitim_maddeleri & test_maddeleri
    assert not kesisim, f"Eğitim ve test maddeleri kesişiyor: {len(kesisim)}"

    egitim_yol = out_dir / "paragraf_egitim.jsonl"
    test_yol = out_dir / "paragraf_test.jsonl"

    with egitim_yol.open("w", encoding="utf-8") as f:
        for o in egitim:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    with test_yol.open("w", encoding="utf-8") as f:
        for o in test:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    sure = time.time() - t0
    ozet = {
        "sure_sn": round(sure, 1),
        "incelenen_madde": incelenen_madde,
        "uygun_madde": uygun_madde,
        "egitim_paragraf": len(egitim),
        "egitim_farkli_madde": len(egitim_maddeleri),
        "test_paragraf": len(test),
        "test_farkli_madde": len(test_maddeleri),
        "madde_kesisimi": len(kesisim),
        "egitim_ort_karakter": round(sum(len(x["metin"]) for x in egitim) / max(1, len(egitim)), 1),
        "test_ort_karakter": round(sum(len(x["metin"]) for x in test) / max(1, len(test)), 1),
    }
    print(f"[paragraf_sec] TAMAMLANDI ({sure:.1f}s): {json.dumps(ozet, ensure_ascii=False)}", flush=True)
    # Streaming pyarrow arka plan iş parçacıklarının kapanışta SIGABRT üretmesini önle
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
