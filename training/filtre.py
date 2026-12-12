#!/usr/bin/env python3
"""Metne sadakat ham örneklerini otomatik kurallarla eler ve eğitim/test setlerini üretir.

Kullanım:
  python filtre.py --egitim_girdi ham_egitim.jsonl --test_girdi ham_test.jsonl --cikti_dizin .
"""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from metin_araclari import (
    cumlelere_bol,
    kelime_sayisi,
    maddeleri_cikar,
    metin_kelime_kokleri,
    metinde_yok_cevabi_mi,
    ozel_ad_metinde_var_mi,
    ozel_adlari_cikar,
    sayilari_cikar,
    tr_lower,
    turkce_icerik_kelimeleri,
    uydurma_ozel_adlari_bul,
    uydurma_sayilari_bul,
)

THINK_RE = re.compile(r"</?think>|<\|thought\|>|<thought>", re.I)

GEREKSIZ_GIRIS_RE = re.compile(
    r"^\s*(?:"
    r"elbette|tabii(?:\s+ki)?|kesinlikle|memnuniyetle|harika|tamam|anladım|buyurun|"
    r"rica\s+ederim|işte\s+(?:metnin|istenen|özet|cevap|json|yeniden|3\s+maddelik)|"
    r"aşağıda(?:ki)?\s+(?:özet|cevap|json|maddeler|metin)|"
    r"verilen\s+metnin\s+(?:özeti|tek\s+cümlelik\s+özeti)|"
    r"metnin\s+(?:özeti|tek\s+cümlelik\s+özeti)\s*:|"
    r"(?:özet|cevap|yanıt)\s*:"
    r")(?:\s*[,!:.\-—]\s*|\s+)",
    re.I,
)

LATIN_DISI_HARF = re.compile(
    r"[\u0370-\u03FF\u0400-\u052F\u0590-\u06FF\u0900-\u097F\u3000-\u9FFF\uAC00-\uD7AF]"
)

INGILIZCE_DURAK = {
    "the", "and", "that", "this", "with", "from", "have", "has", "were", "was",
    "are", "which", "their", "there", "about", "into", "between", "through",
    "summary", "according", "based", "following", "provided", "text", "answer",
    "sentence", "however", "because", "although", "therefore",
}

TURKCE_ISARET_KELIME = {
    "ve", "bir", "bu", "ile", "için", "olan", "olarak", "daha", "çok", "sonra",
    "önce", "ise", "gibi", "kadar", "tarafından", "üzerinde", "metinde", "bilgi",
    "yok", "bulunmuyor", "almıyor", "geçmiyor", "yılında", "tarihinde", "etti",
    "oldu", "edildi", "yapıldı", "vardır", "bulunur", "bulunmaktadır",
}
TURKCE_OZEL_HARF_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")


def turkce_mi(cevap: str, kaynak_metin: str, gorev: str) -> bool:
    """Cevabın Türkçe olup olmadığını denetler."""
    if LATIN_DISI_HARF.search(cevap):
        return False

    kaynak_kelimeler = {tr_lower(w) for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", kaynak_metin)}
    cevap_kelimeler = [tr_lower(w) for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", cevap)]
    if not cevap_kelimeler:
        # Sayısal kısa cevap olabilir (örn: "1923" veya JSON sayı)
        return bool(re.search(r"\d", cevap))

    # Kaynakta geçmeyen İngilizce işlev kelimeleri
    yabanci_durak = [w for w in cevap_kelimeler if w in INGILIZCE_DURAK and w not in kaynak_kelimeler]
    if len(yabanci_durak) >= 2:
        return False
    if len(cevap_kelimeler) <= 5 and len(yabanci_durak) >= 1 and not TURKCE_OZEL_HARF_RE.search(cevap):
        return False

    # Uzun, JSON olmayan metinlerde Türkçe karakter veya temel Türkçe kelime sinyali bekle
    if gorev != "cikar_json" and len(cevap) >= 80:
        tr_harf = bool(TURKCE_OZEL_HARF_RE.search(cevap))
        tr_kelime = any(w in TURKCE_ISARET_KELIME for w in cevap_kelimeler)
        if not tr_harf and not tr_kelime:
            return False
    return True


def _icerik_kelimesi_metinde_var_mi(kelime: str, kaynak_kelimeler: set[str], kaynak_lower: str) -> bool:
    if kelime in kaynak_kelimeler or kelime in kaynak_lower:
        return True
    # Türkçe ek farkları için en az 4 harfli kök/önek eşleşmesi
    for k in kaynak_kelimeler:
        kisa, uzun = (kelime, k) if len(kelime) <= len(k) else (k, kelime)
        if len(kisa) >= 4 and uzun.startswith(kisa):
            return True
        if len(kisa) >= 5:
            ortak = 0
            for c1, c2 in zip(kisa, uzun):
                if c1 == c2:
                    ortak += 1
                else:
                    break
            if ortak >= 5 and ortak >= int(len(kisa) * 0.7):
                return True
    return False


def _json_degerlerini_duzlestir(obj) -> list[str]:
    degerler: list[str] = []
    if isinstance(obj, dict):
        for v in obj.values():
            degerler.extend(_json_degerlerini_duzlestir(v))
    elif isinstance(obj, list):
        for item in obj:
            degerler.extend(_json_degerlerini_duzlestir(item))
    elif obj is None:
        degerler.append("__NULL__")
    elif isinstance(obj, bool):
        degerler.append("__BOOL__")
    else:
        degerler.append(str(obj).strip())
    return degerler


def _cikar_json_denetle(cevap: str, kaynak_metin: str) -> list[str]:
    nedenler: list[str] = []
    try:
        obj = json.loads(cevap)
    except Exception:
        return ["gecersiz_json"]

    if not isinstance(obj, dict) or len(obj) == 0:
        return ["gecersiz_json"]

    degerler = _json_degerlerini_duzlestir(obj)
    if not degerler or any(d in ("", "__NULL__") for d in degerler):
        return ["json_deger_metinde_yok"]

    kaynak_kelimeler, kaynak_akronimler = metin_kelime_kokleri(kaynak_metin)
    kaynak_lower = tr_lower(kaynak_metin)

    for d in degerler:
        if d == "__BOOL__":
            continue
        # Değerdeki sayılar kaynakta olmalı
        if uydurma_sayilari_bul(d, kaynak_metin, gorev="cikar_json"):
            nedenler.append("uydurma_sayi_tarih")
            continue

        # Değerin kendisi doğrudan alt dizge olarak geçiyorsa tamam
        d_low = tr_lower(d)
        if len(d_low) >= 2 and d_low in kaynak_lower:
            continue

        # Büyük harfli özel adlar (JSON değerinde ilk kelime dahil) kaynakta olmalı
        for m in re.finditer(r"[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,24}(?:['’][a-zçğıöşü]+)?", d):
            ad = m.group(0)
            if not ozel_ad_metinde_var_mi(ad, kaynak_kelimeler, kaynak_akronimler):
                # Belki yaygın isim/cins adın ilk harfi büyük yazılmış (örn: "Cüce gezegen")
                ad_low = tr_lower(ad)
                if not _icerik_kelimesi_metinde_var_mi(ad_low, kaynak_kelimeler, kaynak_lower):
                    nedenler.append("uydurma_ozel_ad")
                    break

        # Değerdeki içerik kelimeleri veya sayılar metinde desteklenmeli
        d_sayilar = sayilari_cikar(d, tekil_bir_say=True)
        d_icerik = turkce_icerik_kelimeleri(d)
        if d_icerik:
            eslesen = sum(
                1 for k in d_icerik
                if _icerik_kelimesi_metinde_var_mi(k, kaynak_kelimeler, kaynak_lower)
            )
            if eslesen == 0 and not d_sayilar:
                nedenler.append("json_deger_metinde_yok")
            elif len(d_icerik) >= 2 and eslesen / len(d_icerik) < 0.5:
                nedenler.append("json_deger_metinde_yok")
        elif not d_sayilar:
            # Çok kısa metin (ör. "su", "ev")
            if d_low not in kaynak_lower:
                nedenler.append("json_deger_metinde_yok")

    return list(dict.fromkeys(nedenler))


def _soru_var_denetle(cevap: str, kaynak_metin: str) -> list[str]:
    if metinde_yok_cevabi_mi(cevap):
        return ["soru_var_metinde_yok"]

    kaynak_kelimeler, kaynak_akronimler = metin_kelime_kokleri(kaynak_metin)
    kaynak_lower = tr_lower(kaynak_metin)
    kaynak_sayilar = sayilari_cikar(kaynak_metin, tekil_bir_say=True)

    cevap_sayilar = sayilari_cikar(cevap, tekil_bir_say=False)
    eslesen_sayi = bool(cevap_sayilar and cevap_sayilar <= kaynak_sayilar)

    icerik = turkce_icerik_kelimeleri(cevap)
    if not icerik:
        # Yalnız sayıdan veya çok kısa kelimeden oluşan cevap (örn: "1923.", "5", "Su.")
        if eslesen_sayi:
            return []
        temiz_c = tr_lower(re.sub(r"[^\wçğıöşüÇĞİÖŞÜ\s]", "", cevap)).strip()
        if temiz_c and temiz_c in kaynak_lower:
            return []
        return ["soru_var_metinde_yok"]

    eslesen = sum(
        1 for k in icerik
        if _icerik_kelimesi_metinde_var_mi(k, kaynak_kelimeler, kaynak_lower)
    )
    oran = eslesen / len(icerik)

    if eslesen == 0 and not eslesen_sayi:
        return ["soru_var_metinde_yok"]
    # Sayı eşleşmesi varsa (örn: "1923 yılında kuruldu") daha düşük kelime örtüşmesi yeterli
    esik = 0.35 if eslesen_sayi else 0.55
    if not (eslesen_sayi and len(icerik) <= 2) and oran < esik:
        return ["soru_var_metinde_yok"]
    return []


def _kelime_siniri_bul(kayit: dict, kullanici_mesaji: str) -> int | None:
    ks = kayit.get("kelime_siniri")
    if isinstance(ks, int) and ks > 0:
        return ks
    m = re.search(r"en\s+fazla\s+(\d+)\s+kelime", kullanici_mesaji, re.I)
    if m:
        return int(m.group(1))
    return None


def tekrar_dongusu_var_mi(cevap: str) -> bool:
    """Modelin aynı ifadeyi/cümleyi art arda tekrar etme döngüsünü yakalar."""
    kelimeler = [tr_lower(w) for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+", cevap)]
    if len(kelimeler) < 16:
        return False
    # 8 kelimelik aynı öbek 2+ kez geçiyorsa (veya 5 kelimelik öbek 3+ kez)
    for pencere, esik in ((8, 2), (5, 3)):
        sayac: Counter = Counter()
        for i in range(len(kelimeler) - pencere + 1):
            gram = tuple(kelimeler[i : i + pencere])
            sayac[gram] += 1
            if sayac[gram] >= esik:
                return True
    return False


def ornegi_denetle(
    cevap: str,
    kaynak_metin: str,
    gorev: str,
    kullanici_mesaji: str = "",
    kelime_siniri: int | None = None,
) -> list[str]:
    """Bir (cevap, kaynak_metin, gorev) örneğini tüm sadakat ve biçim kurallarına göre denetler.
    Dönüş: tetiklenen eleme nedenlerinin listesi (boş liste = GEÇTİ).
    """
    nedenler: list[str] = []
    c = (cevap or "").strip()

    if len(c) < 2 and not (gorev == "soru_var" and c.isdecimal()):
        return ["bos_cevap"]

    if THINK_RE.search(c):
        nedenler.append("think_etiketi")

    if GEREKSIZ_GIRIS_RE.search(c):
        nedenler.append("gereksiz_giris")

    if not turkce_mi(c, kaynak_metin, gorev):
        nedenler.append("turkce_degil")

    if gorev != "cikar_json" and tekrar_dongusu_var_mi(c):
        nedenler.append("tekrar_dongusu")

    # Görev türüne göre özel ve sadakat kontrolleri
    if gorev == "cikar_json":
        nedenler.extend(_cikar_json_denetle(c, kaynak_metin))
    else:
        # Sayı / tarih sadakati
        if uydurma_sayilari_bul(c, kaynak_metin, gorev=gorev):
            nedenler.append("uydurma_sayi_tarih")

        # Özel ad sadakati
        if uydurma_ozel_adlari_bul(c, kaynak_metin):
            nedenler.append("uydurma_ozel_ad")

        if gorev == "ozet_tek":
            satirlar = [s.strip() for s in c.splitlines() if s.strip()]
            if len(satirlar) != 1 or len(cumlelere_bol(c)) != 1:
                nedenler.append("ozet_tek_cok_cumle")

        elif gorev == "ozet_madde":
            satirlar = [s.strip() for s in c.splitlines() if s.strip()]
            maddeler = maddeleri_cikar(c)
            if len(maddeler) != 3 or len(satirlar) != 3:
                nedenler.append("ozet_madde_sayi")

        elif gorev == "soru_var":
            nedenler.extend(_soru_var_denetle(c, kaynak_metin))

        elif gorev == "soru_yok":
            if not metinde_yok_cevabi_mi(c) or len(cumlelere_bol(c)) != 1:
                nedenler.append("soru_yok_bicim")

        elif gorev == "yeniden_yaz":
            sinir = kelime_siniri
            if sinir is None and kullanici_mesaji:
                m = re.search(r"en\s+fazla\s+(\d+)\s+kelime", kullanici_mesaji, re.I)
                if m:
                    sinir = int(m.group(1))
            if sinir is not None and kelime_sayisi(c) > sinir:
                nedenler.append("kelime_siniri_asildi")

    # Tekrarsız sıralı liste
    return list(dict.fromkeys(nedenler))


def kayit_denetle(kayit: dict) -> list[str]:
    """ham_*.jsonl satırını denetler."""
    msgs = kayit.get("messages") or []
    if not msgs or msgs[-1].get("role") != "assistant":
        return ["bos_cevap"]
    cevap = msgs[-1].get("content") or ""
    kull = ""
    for m in msgs:
        if m.get("role") == "user":
            kull = m.get("content") or ""
            break
    metin = kayit.get("metin") or kull
    gorev = kayit.get("gorev") or ""
    ks = _kelime_siniri_bul(kayit, kull)
    nedenler = ornegi_denetle(cevap, metin, gorev, kullanici_mesaji=kull, kelime_siniri=ks)
    if kayit.get("finish_reason") == "length":
        nedenler.append("kesilmis_cevap")
    soru = (kayit.get("soru") or "").strip()
    if gorev in ("soru_var", "soru_yok") and soru and not turkce_mi(soru, metin, "soru_var"):
        nedenler.append("turkce_degil")
    return list(dict.fromkeys(nedenler))


def bolumu_filtrele(girdi_yol: Path) -> tuple[list[dict], dict, dict[str, list[dict]]]:
    satirlar = [json.loads(l) for l in girdi_yol.open(encoding="utf-8") if l.strip()]
    gecenler = []
    neden_sayac: Counter = Counter()
    birincil_neden_sayac: Counter = Counter()
    gorev_toplam: Counter = Counter()
    gorev_gecen: Counter = Counter()
    elenen_ornekler: dict[str, list[dict]] = defaultdict(list)

    for o in satirlar:
        g = o.get("gorev", "bilinmiyor")
        gorev_toplam[g] += 1
        nedenler = kayit_denetle(o)
        if not nedenler:
            gecenler.append(o)
            gorev_gecen[g] += 1
        else:
            birincil_neden_sayac[nedenler[0]] += 1
            for n in nedenler:
                neden_sayac[n] += 1
                if len(elenen_ornekler[n]) < 3:
                    msgs = o.get("messages") or []
                    cevap = msgs[-1].get("content", "") if msgs else ""
                    elenen_ornekler[n].append({
                        "id": o.get("id", ""),
                        "gorev": g,
                        "nedenler": nedenler,
                        "metin": o.get("metin", ""),
                        "cevap": cevap,
                    })

    toplam = len(satirlar)
    gecen = len(gecenler)
    ist = {
        "girdi": str(girdi_yol),
        "toplam": toplam,
        "gecen": gecen,
        "elenen": toplam - gecen,
        "gecis_orani": round(gecen / toplam, 4) if toplam else 0.0,
        "gorev_bazli": {
            g: {
                "toplam": gorev_toplam[g],
                "gecen": gorev_gecen[g],
                "oran": round(gorev_gecen[g] / gorev_toplam[g], 4) if gorev_toplam[g] else 0.0,
            }
            for g in sorted(gorev_toplam)
        },
        "eleme_nedenleri_tum": dict(neden_sayac.most_common()),
        "eleme_nedenleri_birincil": dict(birincil_neden_sayac.most_common()),
    }
    return gecenler, ist, elenen_ornekler


def elenen_md_yaz(yol: Path, tum_elenenler: dict[str, list[dict]], istatistik: dict) -> None:
    satirlar = [
        "# Elenen Örnekler (Nedene Göre En Çok 3 Örnek)",
        "",
        "## Özet",
    ]
    for bolum, bilgi in istatistik.items():
        satirlar.append(
            f"- **{bolum}:** {bilgi['gecen']}/{bilgi['toplam']} geçti "
            f"(%{bilgi['gecis_orani']*100:.1f}), {bilgi['elenen']} elendi."
        )
    satirlar.append("")

    if not tum_elenenler:
        satirlar.append("_Elenen örnek bulunmadı._\n")
    else:
        for neden in sorted(tum_elenenler):
            satirlar.append(f"## Neden: `{neden}`")
            satirlar.append("")
            for i, o in enumerate(tum_elenenler[neden][:3], 1):
                metin_kisa = o["metin"].replace("\n", " ")
                if len(metin_kisa) > 350:
                    metin_kisa = metin_kisa[:350] + "..."
                cevap_goster = o["cevap"].replace("\n", "\\n")
                satirlar.append(f"### {i}. `{o['id']}` (görev: `{o['gorev']}`, nedenler: `{', '.join(o['nedenler'])}`)")
                satirlar.append(f"- **Kaynak metin:** {metin_kisa}")
                satirlar.append(f"- **Elenen cevap:** `{cevap_goster}`")
                satirlar.append("")

    yol.write_text("\n".join(satirlar), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Ham metne sadakat örneklerini filtreler.")
    ap.add_argument("--egitim_girdi", default="ham_egitim.jsonl")
    ap.add_argument("--test_girdi", default="ham_test.jsonl")
    ap.add_argument("--egitim_cikti", default="sadakat_egitim.jsonl")
    ap.add_argument("--test_cikti", default="sadakat_test.jsonl")
    ap.add_argument("--istatistik_cikti", default="filtre_istatistik.json")
    ap.add_argument("--elenen_md", default="elenen_ornekler.md")
    args = ap.parse_args()

    istatistik = {}
    birlesik_elenen: dict[str, list[dict]] = defaultdict(list)

    egitim_g = Path(args.egitim_girdi)
    if egitim_g.exists():
        gecen_e, ist_e, el_e = bolumu_filtrele(egitim_g)
        istatistik["egitim"] = ist_e
        for neden, lst in el_e.items():
            for item in lst:
                if len(birlesik_elenen[neden]) < 3:
                    birlesik_elenen[neden].append(item)

        out_e = Path(args.egitim_cikti)
        out_e.parent.mkdir(parents=True, exist_ok=True)
        with out_e.open("w", encoding="utf-8") as f:
            for o in gecen_e:
                # egit.py'nin okuyacağı biçim: yalnızca {"messages": [...]}
                f.write(json.dumps({"messages": o["messages"]}, ensure_ascii=False) + "\n")
        print(
            f"[filtre] egitim: {ist_e['gecen']}/{ist_e['toplam']} geçti "
            f"(%{ist_e['gecis_orani']*100:.1f}) -> {out_e}",
            flush=True,
        )

    test_g = Path(args.test_girdi)
    if test_g.exists():
        gecen_t, ist_t, el_t = bolumu_filtrele(test_g)
        istatistik["test"] = ist_t
        for neden, lst in el_t.items():
            for item in lst:
                if len(birlesik_elenen[neden]) < 3:
                    birlesik_elenen[neden].append(item)

        out_t = Path(args.test_cikti)
        out_t.parent.mkdir(parents=True, exist_ok=True)
        with out_t.open("w", encoding="utf-8") as f:
            for o in gecen_t:
                cevap = o["messages"][-1]["content"]
                test_satir = {
                    "id": o["id"],
                    "gorev": o["gorev"],
                    "paragraf_id": o["paragraf_id"],
                    "madde_baslik": o.get("madde_baslik", ""),
                    "metin": o.get("metin", ""),
                    "beklenen_cevap": cevap,
                    "messages": o["messages"],
                }
                for ek in ("alt_tur", "kelime_siniri", "beklenen_alanlar", "soru"):
                    if ek in o:
                        test_satir[ek] = o[ek]
                f.write(json.dumps(test_satir, ensure_ascii=False) + "\n")
        print(
            f"[filtre] test:   {ist_t['gecen']}/{ist_t['toplam']} geçti "
            f"(%{ist_t['gecis_orani']*100:.1f}) -> {out_t}",
            flush=True,
        )

    ist_yol = Path(args.istatistik_cikti)
    ist_yol.write_text(json.dumps(istatistik, ensure_ascii=False, indent=2), encoding="utf-8")
    elenen_md_yaz(Path(args.elenen_md), birlesik_elenen, istatistik)
    print(f"[filtre] istatistik -> {ist_yol}, elenen örnekler -> {args.elenen_md}", flush=True)


if __name__ == "__main__":
    main()
