#!/usr/bin/env python3
"""Metne sadakat hattı için ortak Türkçe metin, sayı/tarih ve özel ad araçları."""
import re
from typing import Iterable

KISALTMALAR = {
    "dr", "prof", "doç", "yrd", "av", "alb", "gen", "org", "tğm", "yzb", "bnb",
    "vb", "vs", "vd", "bkz", "çev", "ed", "haz", "der", "akt", "yay", "s", "ss",
    "yy", "y", "mö", "ms", "m.ö", "m.s", "st", "hz", "mah", "cad", "sok", "no",
    "apt", "kat", "tel", "km", "cm", "mm", "kg", "gr", "lt", "ml", "tl", "kr",
    "inc", "ltd", "co", "corp", "mr", "mrs", "ms", "jr", "sr", "vol", "fig",
    "ş", "a.ş", "t.c", "t.b.m.m", "a.b.d", "s.s.c.b", "b.m", "y.y",
}

AYLAR = {
    "ocak", "şubat", "mart", "nisan", "mayıs", "haziran",
    "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık",
}

GUNLER = {
    "pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar",
}

AYLAR_GUNLER = AYLAR | GUNLER

# Türkçe sayı kelimeleri
BIRLER = {
    "sıfır": 0, "bir": 1, "iki": 2, "üç": 3, "dört": 4, "dörd": 4,
    "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
}
ONLAR = {
    "on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50,
    "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
}
CARPANLAR = {
    "yüz": 100,
    "bin": 1000,
    "milyon": 1_000_000,
    "milyar": 1_000_000_000,
    "trilyon": 1_000_000_000_000,
}
SIRA_SAYILARI = {
    "birinci": 1, "ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5,
    "altıncı": 6, "yedinci": 7, "sekizinci": 8, "dokuzuncu": 9, "onuncu": 10,
    "yirminci": 20, "otuzuncu": 30, "kırkıncı": 40, "ellinci": 50,
    "altmışıncı": 60, "yetmişinci": 70, "sekseninci": 80, "doksanıncı": 90,
    "yüzüncü": 100,
}

# "altı" kelimesinin sayı (6) değil yön/konum olarak kullanıldığı yaygın tamlamalar
ALTI_YER_ONCESI = {
    "yer", "su", "deniz", "göz", "el", "koltuk", "ayak", "toprak", "buz",
    "deri", "çene", "kaş", "dil", "tırnak", "taban", "döşeme", "merdiven",
    "köprü", "masa", "yatak", "çatı", "kayıt", "baskı", "kontrol", "denetim",
    "koruma", "güvence", "teminat", "garanti", "imza",
}

KISA_KOK_EKLERI = (
    "lı", "li", "lu", "lü", "ca", "ce", "ça", "çe", "lar", "ler",
    "da", "de", "ta", "te", "dan", "den", "tan", "ten",
    "ın", "in", "un", "ün", "nın", "nin", "nun", "nün",
    "ya", "ye", "yı", "yi", "yu", "yü", "sız", "siz", "suz", "süz",
    "lık", "lik", "luk", "lük", "a", "e", "ı", "i", "u", "ü",
)

ROMEN_RE = re.compile(r"^[IVXLCDM]+$")
KESME_RE = re.compile(r"['’]")


def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def tr_upper(s: str) -> str:
    return s.replace("i", "İ").replace("ı", "I").upper()


def cumlelere_bol(metin: str) -> list[str]:
    """Türkçe kısaltma, sıra sayısı ve baş harf noktalarını koruyarak cümlelere böler."""
    metin = re.sub(r"\s+", " ", metin).strip()
    if not metin:
        return []

    korunmus = metin
    korunmus = re.sub(r"(\d)\.(\d)", r"\1<NOKTA>\2", korunmus)
    korunmus = re.sub(r"(\b\d{1,3})\.(?=\s+[a-zçğıöşüA-ZÇĞİÖŞÜ])", r"\1<NOKTA>", korunmus)
    korunmus = re.sub(r"\b([A-ZÇĞİÖŞÜ])\.(?=\s+[A-ZÇĞİÖŞÜ])", r"\1<NOKTA>", korunmus)
    korunmus = re.sub(
        r"\b(?:[A-ZÇĞİÖŞÜa-zçğıöşü]\.){2,}",
        lambda m: m.group(0).replace(".", "<NOKTA>"),
        korunmus,
    )

    def kisaltma_degis(m: re.Match) -> str:
        if tr_lower(m.group(1)) in KISALTMALAR:
            return m.group(1) + "<NOKTA>"
        return m.group(0)

    korunmus = re.sub(r"\b([A-Za-zÇĞİÖŞÜçğıöşü]{1,5})\.(?=\s)", kisaltma_degis, korunmus)
    parcalar = re.split(r"(?<=[.!?])[\"'»)”]*\s+(?=[A-ZÇĞİÖŞÜ\"'«(“\d])", korunmus)
    return [p.replace("<NOKTA>", ".").strip() for p in parcalar if p.replace("<NOKTA>", ".").strip()]


def _sayisal_deger_coz(ham: str) -> float | None:
    """Rakam dizisini sayısal değere çevirir (Türkçe binlik nokta / ondalık virgül uyumlu)."""
    s = ham.strip()
    if not s:
        return None
    # Türkçe binlik ayracı: 1.200 veya 1.200.000
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        return float(int(s.replace(".", "")))
    # Türkçe binlik + ondalık virgül: 1.200,5
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", s):
        return float(s.replace(".", "").replace(",", "."))
    # Virgüllü ondalık: 3,14
    if re.fullmatch(r"\d+,\d+", s):
        # 1,000 gibi İngilizce binlik olasıysa: 3 hane varsa her ikisini de düşünmeye gerek kalmadan
        # normal ondalık olarak parse et
        return float(s.replace(",", "."))
    # Noktalı ondalık: 3.14
    if re.fullmatch(r"\d+\.\d+", s):
        return float(s)
    if re.fullmatch(r"\d+", s):
        return float(int(s))
    return None


def _format_sayi(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.6f}".rstrip("0").rstrip(".")


def sayilari_cikar(metin: str, tekil_bir_say: bool = False) -> set[str]:
    """Metindeki tüm sayısal değerleri (rakamla veya Türkçe yazıyla) kanonik biçimde çıkarır.

    - 'üç' ve '3' -> '3'
    - 'iki bin yirmi üç' ve '2023' -> '2023'
    - '3 milyon' ve '3.000.000' -> '3000000'
    - tekil_bir_say=False iken tek başına 'bir' belgisiz sıfat sayılarak atlanır
      (ancak 'yirmi bir', 'bir milyon' gibi bileşik sayılarda sayılır).
    """
    sonuc: set[str] = set()
    if not metin:
        return sonuc

    # Tokenize: sayılar (binlik/ondalık) veya kelimeler
    # Tireli yıl/sayı aralıklarını (1914-1918) ayrı token yapmak için tireyi boşlukla değiştir
    temiz = re.sub(r"(?<=\d)[-–—/](?=\d)", " ", metin)
    # Kesme eklerini ayır: 1923'te -> 1923 , üç'üncü -> üç
    temiz = re.sub(r"(\d+)['’][a-zçğıöşü]+", r"\1", temiz, flags=re.I)

    token_re = re.compile(
        r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[A-Za-zÇĞİÖŞÜçğıöşü]+(?:['’][A-Za-zÇĞİÖŞÜçğıöşü]+)?"
    )
    ham_tokenlar = token_re.findall(temiz)
    # Kesme sonrası ekleri temizle (yalnız sayı kelimesi eşleştirme için)
    tokenlar = [tr_lower(KESME_RE.split(t)[0]) for t in ham_tokenlar]

    n = len(tokenlar)
    i = 0
    while i < n:
        tok = tokenlar[i]
        onceki = tokenlar[i - 1] if i > 0 else ""

        # 1) Rakamla başlayan ifade (ardında "bin/milyon/milyar/buçuk" gelebilir)
        val = _sayisal_deger_coz(tok)
        if val is not None:
            sonuc.add(_format_sayi(val))
            # "3 buçuk" -> 3.5, "3,5 milyon" -> 3500000
            j = i + 1
            cur = val
            if j < n and tokenlar[j] == "buçuk":
                cur += 0.5
                sonuc.add(_format_sayi(cur))
                j += 1
            if j < n and tokenlar[j] in CARPANLAR and tokenlar[j] != "yüz":
                sonuc.add(_format_sayi(cur * CARPANLAR[tokenlar[j]]))
                j += 1
            i = j
            continue

        # 2) Sıra sayısı kelimesi ("üçüncü", "yirminci" vb.)
        if tok in SIRA_SAYILARI:
            sonuc.add(_format_sayi(float(SIRA_SAYILARI[tok])))
            i += 1
            continue

        # 3) Yazıyla yazılmış sayı öbeği
        if tok in BIRLER or tok in ONLAR or tok in CARPANLAR:
            # "altı" yön/konum tamlaması istisnası (yer altı, su altı vb.)
            if tok == "altı" and onceki in ALTI_YER_ONCESI:
                i += 1
                continue

            # Öbeği topla
            obek = []
            j = i
            while j < n:
                t = tokenlar[j]
                if t in BIRLER or t in ONLAR or t in CARPANLAR or t == "buçuk":
                    if t == "altı" and j > 0 and tokenlar[j - 1] in ALTI_YER_ONCESI and not obek:
                        break
                    obek.append(t)
                    j += 1
                else:
                    break

            # Tek başına "bir" (belgisiz sıfat) ve tekil_bir_say=False -> atla
            if obek == ["bir"] and not tekil_bir_say:
                i = j
                continue
            # Tek başına "yüz" ("yüz ifadesi", "yüzünü" vb. - kesmeli/eksiz yalın "yüz" belirsiz olabilir;
            # ama "yüzde" zaten token="yüzde" olduğundan buraya girmez; "yüz yıl" hariç yalın "yüz"ü koru)
            if obek == ["yüz"]:
                # Sonraki kelime "yıl/kişi/metre/km/lira/dolar/bin" vb. veya sayı değilse "face" olabilir.
                # Yine de "yüz" -> 100 eklemeden önce çok belirgin "face" bağlamı yoksa ekle.
                sonraki = tokenlar[j] if j < n else ""
                if sonraki in {"ifadesi", "hatları", "şekli", "bakımı", "kremi", "maskesi"}:
                    i = j
                    continue

            deger = _turkce_obek_to_sayi(obek)
            if deger is not None:
                sonuc.add(_format_sayi(deger))
            i = j
            continue

        i += 1

    return sonuc


def _turkce_obek_to_sayi(obek: list[str]) -> float | None:
    """Türkçe sayı kelimesi öbeğini sayısal değere çevirir (örn: ['iki', 'bin', 'yirmi', 'üç'] -> 2023)."""
    if not obek:
        return None
    toplam = 0.0
    gecici = 0.0
    herhangi = False

    for w in obek:
        if w in BIRLER:
            gecici += BIRLER[w]
            herhangi = True
        elif w in ONLAR:
            gecici += ONLAR[w]
            herhangi = True
        elif w == "buçuk":
            gecici += 0.5
            herhangi = True
        elif w == "yüz":
            gecici = (gecici if gecici > 0 else 1.0) * 100.0
            herhangi = True
        elif w in ("bin", "milyon", "milyar", "trilyon"):
            carpan = float(CARPANLAR[w])
            toplam += (gecici if gecici > 0 else 1.0) * carpan
            gecici = 0.0
            herhangi = True

    if not herhangi:
        return None
    return toplam + gecici


def aylari_cikar(metin: str) -> set[str]:
    """Metinde geçen Türkçe ay adlarını döndürür."""
    kelimeler = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", metin)
    bulunan = set()
    for k in kelimeler:
        kl = tr_lower(k)
        # Kesme işaretsiz ekli ay adı da olabilir ama tam kelime veya ay+ek (Ocak'ta -> 'Ocak')
        if kl in AYLAR:
            bulunan.add(kl)
    return bulunan


def _yumusama_norm(s: str) -> str:
    """Türkçe ünsüz yumuşaması farklarını (p/b, ç/c, t/d, k/ğ) giderir."""
    return (
        s.replace("ğ", "k")
        .replace("b", "p")
        .replace("c", "ç")
        .replace("d", "t")
    )


def metin_kelime_kokleri(metin: str) -> tuple[set[str], set[str]]:
    """Kaynak metindeki tüm kelimeleri (küçük harfli, kesme-ek temizli) ve büyük harf baş harf kısaltmalarını döndürür."""
    kelimeler: set[str] = set()
    for m in re.finditer(r"[A-Za-zÇĞİÖŞÜçğıöşü]+(?:['’][A-Za-zÇĞİÖŞÜçğıöşü]+)?", metin):
        ham = m.group(0)
        kok = tr_lower(KESME_RE.split(ham)[0])
        if len(kok) >= 2:
            kelimeler.add(kok)

    # Ardışık büyük harfli kelimelerden akronim çıkarımı (örn: "Türkiye Büyük Millet Meclisi" -> "tbmm")
    akronimler: set[str] = set()
    buyuk_diziler = re.findall(r"(?:\b[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]+\b(?:\s+|$)){2,7}", metin)
    for dizi in buyuk_diziler:
        parcalar = [p for p in dizi.split() if p]
        for bas in range(len(parcalar)):
            for bit in range(bas + 2, min(len(parcalar), bas + 7) + 1):
                akr = "".join(tr_lower(p[0]) for p in parcalar[bas:bit])
                akronimler.add(akr)

    return kelimeler, akronimler


def ozel_adlari_cikar(metin: str, cumle_basi_kesmeli_dahil: bool = True) -> list[str]:
    """Cevaptaki özel ad adaylarını (cümle başı hariç büyük harfli kelimeler + kesmeli özel adlar) çıkarır.
    Dönüş: (orijinal gösterim) listesi (tekrarsız, sıralı).
    """
    adaylar: list[str] = []
    gorulen: set[str] = set()

    # Satırları ayrı ayrı işle (madde işaretli özetlerde her madde başı yeni cümle sayılır)
    for satir in metin.splitlines():
        s = satir.strip()
        if not s:
            continue
        # Madde işareti / numara önekini kaldır
        s = re.sub(r"^(?:[-*•–—]|\d+[.)])\s+", "", s).strip()
        # "Anahtar: Değer" biçimindeki başlıkları temizle
        cumleler = cumlelere_bol(s)
        for cumle in cumleler:
            # Cümle içindeki iki nokta veya tırnak açılışından sonraki ilk kelimeyi izlemek için
            tokenlar = list(re.finditer(
                r"[A-Za-zÇĞİÖŞÜçğıöşü]+(?:['’][A-Za-zÇĞİÖŞÜçğıöşü]+)?", cumle
            ))
            for idx, m in enumerate(tokenlar):
                ham = m.group(0)
                kok_orij = KESME_RE.split(ham)[0]
                if len(kok_orij) < 2:
                    continue
                if not kok_orij[0].isupper():
                    continue
                if ROMEN_RE.match(kok_orij):
                    continue
                kok_low = tr_lower(kok_orij)
                if kok_low in AYLAR_GUNLER:
                    continue

                kesmeli = bool(KESME_RE.search(ham))
                # Cümle başı kontrolü
                if idx == 0:
                    if not (cumle_basi_kesmeli_dahil and kesmeli):
                        continue
                else:
                    # Önceki metinde hemen önünde iki nokta veya açılış tırnağı varsa
                    aralik = cumle[tokenlar[idx - 1].end(): m.start()]
                    if any(ch in aralik for ch in (":", "«", "“", '"')) and not kesmeli:
                        # Tırnak/iki nokta sonrası yeni cümle/alıntı başı olabilir;
                        # ancak tümü büyük harf kısaltma (TBMM) ise yine özel ad say
                        if not kok_orij.isupper():
                            continue

                if kok_low not in gorulen:
                    gorulen.add(kok_low)
                    adaylar.append(kok_orij)
    return adaylar


def ozel_ad_metinde_var_mi(ad: str, kaynak_kelimeler: set[str], kaynak_akronimler: set[str]) -> bool:
    """Bir özel adın kaynak metinde geçip geçmediğini Türkçe ek ve ses değişimlerine duyarlı biçimde denetler."""
    kok = tr_lower(KESME_RE.split(ad)[0])
    if kok in kaynak_kelimeler:
        return True
    if ad.isupper() and 2 <= len(kok) <= 7 and kok in kaynak_akronimler:
        return True

    kok_n = _yumusama_norm(kok)
    for k in kaynak_kelimeler:
        if k == kok:
            return True
        kn = _yumusama_norm(k)
        if kn == kok_n:
            return True

        kisa, uzun = (kok_n, kn) if len(kok_n) <= len(kn) else (kn, kok_n)
        lk = len(kisa)
        if lk == 3:
            # Kısa köklerde (örn: "Çin" -> "Çinli", "Van" -> "Van'da") yalnızca bilinen Türkçe eklerle başlasın
            if uzun.startswith(kisa):
                kalan = uzun[3:]
                if any(kalan.startswith(_yumusama_norm(ek)) for ek in KISA_KOK_EKLERI):
                    return True
        elif lk >= 4:
            if uzun.startswith(kisa):
                return True
            # En az 5 harflik ortak önek (Fransa <-> Fransız, İngiltere <-> İngiliz, İspanya <-> İspanyol)
            if lk >= 5:
                ortak = 0
                for c1, c2 in zip(kisa, uzun):
                    if c1 == c2:
                        ortak += 1
                    else:
                        break
                if ortak >= 5 and ortak >= int(lk * 0.7):
                    return True
    return False


def uydurma_sayilari_bul(
    cevap: str, kaynak_metin: str, gorev: str = ""
) -> list[str]:
    """Cevapta olup kaynak metinde geçmeyen sayıları döndürür."""
    cevap_temiz = cevap
    if gorev == "ozet_madde":
        # Madde numaralandırmalarını (1. / 2. / 3.) olgusal sayı sayma
        cevap_temiz = re.sub(r"(?m)^\s*[1-9][.)]\s+", "- ", cevap_temiz)

    kaynak_sayilar = sayilari_cikar(kaynak_metin, tekil_bir_say=True)
    cevap_sayilar = sayilari_cikar(cevap_temiz, tekil_bir_say=False)

    # Ayrıca kaynakta geçmeyen ay adlarını da tarih hatası olarak yakala
    uydurmalar = sorted(cevap_sayilar - kaynak_sayilar)
    kaynak_aylar = aylari_cikar(kaynak_metin)
    cevap_aylar = aylari_cikar(cevap_temiz)
    for ay in sorted(cevap_aylar - kaynak_aylar):
        uydurmalar.append(f"ay:{ay}")
    return uydurmalar


def uydurma_ozel_adlari_bul(cevap: str, kaynak_metin: str) -> list[str]:
    """Cevapta olup kaynak metinde geçmeyen özel adları döndürür."""
    kaynak_kelimeler, kaynak_akronimler = metin_kelime_kokleri(kaynak_metin)
    adaylar = ozel_adlari_cikar(cevap, cumle_basi_kesmeli_dahil=True)
    return [
        ad for ad in adaylar
        if not ozel_ad_metinde_var_mi(ad, kaynak_kelimeler, kaynak_akronimler)
    ]


def kelime_sayisi(metin: str) -> int:
    return len(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+(?:['’-][A-Za-zÇĞİÖŞÜçğıöşü0-9]+)*", metin))


def maddeleri_cikar(cevap: str) -> list[str]:
    """Madde işaretli/numaralı özet satırlarını çıkarır."""
    maddeler = []
    for satir in cevap.splitlines():
        s = satir.strip()
        if not s:
            continue
        if re.match(r"^(?:[-*•–—]|\d+[.)])\s+\S", s):
            maddeler.append(re.sub(r"^(?:[-*•–—]|\d+[.)])\s+", "", s).strip())
    return maddeler


def turkce_icerik_kelimeleri(metin: str) -> set[str]:
    """Durak kelimeler hariç içerik kelimelerini (küçük harfli, min 3 karakter) çıkarır."""
    duraklar = {
        "bir", "ve", "ile", "için", "olan", "olarak", "daha", "çok", "gibi",
        "kadar", "sonra", "önce", "ise", "ama", "fakat", "ancak", "veya", "ya",
        "hem", "tüm", "bütün", "bazı", "her", "hiç", "bu", "şu", "onu", "ona",
        "bunu", "şunu", "buna", "şuna", "tarafından", "üzerinde", "hakkında",
        "göre", "karşı", "diğer", "aynı", "yeni", "büyük", "küçük", "var", "yok",
        "olan", "olduğu", "edilen", "yapılan", "verilen", "metinde", "metne",
        "sorunun", "cevabı", "bilgi", "yer", "almıyor", "bulunmuyor", "geçmiyor",
        "nedir", "kimdir", "nerede", "ne", "kim", "kaç", "hangi", "nasıl", "neden",
        "niçin", "zaman", "dir", "dır", "dur", "dür", "tir", "tır", "tur", "tür",
        "evet", "hayır",
    }
    kelimeler = set()
    for m in re.finditer(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+", metin):
        k = tr_lower(m.group(0))
        if len(k) >= 3 and k not in duraklar:
            kelimeler.add(k)
    return kelimeler


def metinde_yok_cevabi_mi(cevap: str) -> bool:
    """Cevabın 'metinde bu bilgi yok' anlamında kısa ve doğrudan bir ret cevabı olup olmadığını denetler."""
    c = tr_lower(cevap.strip())
    if not c or len(c) > 200:
        return False
    kaliplar = (
        r"metinde.{0,45}(yok|yer almıyor|bulunmuyor|geçmiyor|belirtilmiyor|verilmiyor|yer verilmiyor)",
        r"(bu bilgi|sorunun cevabı|buna dair|bu konuda|bu konuyla ilgili).{0,45}(yok|yer almıyor|bulunmuyor|geçmiyor|belirtilmiyor|verilmiyor)",
        r"verilen metinden.{0,35}(çıkarılamaz|anlaşılamaz|bilinemez|öğrenilemez)",
    )
    return any(re.search(k, c) for k in kaliplar)
