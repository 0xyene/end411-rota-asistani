# -*- coding: utf-8 -*-
"""ADIM 5: Yerleşim politikaları ve tasarım deneyi.

Akış şemasındaki çıktı: "Tasarım önerisi" (en uygun yerleşim ve rota yöntemi).

Dört yerleşim dosyası (Random, Class-Based, Dedicated, Hybrid) her raf gözünde
hangi ürünün durduğunu verir. Bir dalgayı başka bir yerleşimle toplamak için her
ürünü, o yerleşimde ürünü tutan ve I/O'ya en yakın 1-2. kat gözüne bağlarız.
"""
import time

import numpy as np
import pandas as pd

YERLESIMLER = {
    "orijinal": "Mevcut (WMS kayıtları)",
    "random": "Random (rastgele)",
    "class_based": "Class-Based (ABC sınıfı)",
    "dedicated": "Dedicated (sabit göz)",
    "hybrid": "Hybrid (karma)",
}
_DOSYA = {"random": "Random_Storage.csv", "class_based": "Class_Based_Storage.csv",
          "dedicated": "Dedicated_Storage.csv", "hybrid": "Hybrid_Storage.csv"}


def yerlesim_oku(veri_dizini, ad):
    """Yerleşim dosyasını uzun tabloya çevirir: [konum, urun, beden].

    Random dosyası virgülle, diğerleri noktalı virgülle ayrılmış. Her hücre 'ürün;beden'.
    """
    if ad == "random":
        df = pd.read_csv(veri_dizini / _DOSYA[ad], sep=",", dtype=str).rename(columns={"originalLocation": "konum"})
    else:
        df = pd.read_csv(veri_dizini / _DOSYA[ad], sep=";", encoding="utf-8-sig", dtype=str).rename(columns={"Location": "konum"})
        df = df.drop(columns=[c for c in df.columns if c in ("ABCCOD", "XYZCOD")])
    uzun = df.melt(id_vars=["konum"], value_name="hucre").dropna(subset=["hucre"])
    parca = uzun["hucre"].str.split(";", expand=True)
    uzun["urun"] = parca[0].str.strip()
    uzun["beden"] = pd.to_numeric(parca[1], errors="coerce")
    return uzun[["konum", "urun", "beden"]].reset_index(drop=True)


def mm_to_us(mm):
    """Milimetre (Mondopoint) bedeni yaklaşık ABD erkek bedenine çevirir: US ≈ 3 × ayak boyu (inç) − 22."""
    return round((3 * mm / 25.4 - 22) * 2) / 2


def en_yakin_goz_tablosu(yerlesim, depo, io):
    """Yerleşimdeki her (ürün, beden) için 1-2. kat gözlerinin I/O'ya yürüme mesafesi tablosu.

    Bir SKU birden çok gözdeyse toplayıcı I/O'ya en yakın gözden alır ('en yakın stok' kuralı).
    """
    raf = depo.raf[depo.raf["kat"].isin([1, 2])][["konum", "erisim"]]
    t = yerlesim.merge(raf, on="konum")
    dist = depo.mesafeler_kaynaktan(io)
    t["io_mesafe"] = [dist[e] for e in t["erisim"]]
    t = t.sort_values(["io_mesafe", "konum"]).drop_duplicates(["urun", "beden"]).reset_index(drop=True)
    return {u: g for u, g in t.groupby("urun")}          # ürün -> o ürünün beden/göz tablosu


def goz_sec(tablo, urun, beden):
    """(ürün, beden) için göz seçer. Beden bu yerleşimde yoksa aynı ürünün en yakın bedeni kullanılır.
    Dönüş: (konum, tam_eslesme)"""
    aday = tablo.get(urun)
    if aday is None:
        return None, False
    fark = (aday["beden"] - beden).abs()
    en = aday.assign(fark=fark).sort_values(["fark", "io_mesafe"]).iloc[0]
    return en["konum"], bool(en["fark"] == 0)


def dalgayi_yerlesime_tasi(satirlar, goz_tablosu, raf):
    """Dalga satırlarının konumunu seçilen yerleşime göre değiştirir (ürün + beden eşleşmesi)."""
    s = satirlar.copy()
    s["konum_wms"] = s["konum"]
    beden_us = [mm_to_us(b) if birim == "mm" else b for b, birim in zip(s["beden"], s["beden_birim"])]
    secim = [goz_sec(goz_tablosu, u, b) for u, b in zip(s["urun"], beden_us)]
    s["konum"] = [k for k, _ in secim]
    s["tam_beden_eslesmesi"] = [e for _, e in secim]
    s = s.drop(columns=["x", "y"], errors="ignore").merge(raf[["konum", "x", "y", "kat"]].rename(columns={"kat": "kat_y"}),
                                                          on="konum", how="left")
    s["kat"] = s["kat_y"]
    s["planda_var"] = s["x"].notna()
    return s.drop(columns=["kat_y"]).sort_values("sira").reset_index(drop=True)


def tasarim_deneyi(asistan, dalgalar, kapasite=27, yontemler=("gurobi", "2opt", "sshape", "wms"),
                   yerlesimler=tuple(YERLESIMLER), ilerleme=None):
    """Aynı dalgaları her yerleşim ve yöntemle çözer.

    Dönüş: uzun tablo [dalga, yerlesim, yontem, mesafe_m, tur, cozum_suresi_s, durum]
    """
    from .depo import erisim_noktalari
    from .rotalar import problem_kur, rota_coz, sezgisel_coz, wms_rotasi, s_shape_rotasi
    satirlar = []
    for k, w in enumerate(dalgalar):
        for yer in yerlesimler:
            s = asistan.dalga_satirlari(w, yer)
            s = s[s["planda_var"]]
            P = problem_kur(asistan.depo, asistan.io, erisim_noktalari(asistan.depo, s), kapasite)
            for y in yontemler:
                if y == "gurobi":
                    r = rota_coz(P, zaman_siniri=20)
                elif y == "2opt":
                    r = sezgisel_coz(P)
                elif y == "nn":
                    r = sezgisel_coz(P, iyilestir=False)
                elif y == "wms":
                    r = wms_rotasi(P)
                else:
                    r = s_shape_rotasi(P, asistan.depo)
                eslesme = s["tam_beden_eslesmesi"].mean() if "tam_beden_eslesmesi" in s else 1.0
                satirlar.append((w, yer, y, r["mesafe"], len(r["turlar"]), r["cozum_suresi"], r["durum"], r["gap"],
                                 P["toplam_adet"], eslesme))
        if ilerleme:
            ilerleme(k + 1, len(dalgalar))
    return pd.DataFrame(satirlar, columns=["dalga", "yerlesim", "yontem", "mesafe_m", "tur", "cozum_suresi_s", "durum", "mip_gap", "adet",
                                           "tam_beden_orani"])


def ortak_dalgalar(asistan):
    """Adil karşılaştırma için: tüm satırları temiz VE her ürünü dört yerleşimin hepsinde 1-2. katta bulunan dalgalar.
    Böylece her yerleşimde aynı dalga aynı adetle toplanır."""
    urunler = None
    for yer in _DOSYA:
        asistan.dalga_satirlari(asistan.temiz[0], yer)          # yerleşim tablosunu önbelleğe yükler
        mevcut = set(asistan._urun_goz[yer].keys())
        urunler = mevcut if urunler is None else urunler & mevcut
    d = asistan.veri["dalga"]
    d = d[d["dalga"].isin(set(asistan.temiz))]
    tamam = d.groupby("dalga")["urun"].apply(lambda u: set(u) <= urunler)
    return sorted(tamam[tamam].index.tolist())


def tasarim_ozeti(deney):
    """Yerleşim x yöntem ortalama mesafe tablosu ve en iyi bileşim.
    Eşitlikte Gurobi seçilir (optimal olduğu kanıtlı yöntem)."""
    pivot = deney.pivot_table(index="yerlesim", columns="yontem", values="mesafe_m", aggfunc="mean")
    pivot = pivot.reindex([y for y in YERLESIMLER if y in pivot.index])
    tercih = {"gurobi": 0, "2opt": 1, "nn": 2, "sshape": 3, "wms": 4}
    adaylar = [((round(v, 6), tercih.get(yon, 9)), (yer, yon)) for (yer, yon), v in pivot.stack().items()]
    en_iyi = min(adaylar)[1]
    return pivot, en_iyi
