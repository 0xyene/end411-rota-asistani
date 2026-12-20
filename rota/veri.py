# -*- coding: utf-8 -*-
"""ADIM 1-2: Verileri oku, eşleştir, doğrula ve temizle.

Akış şemasındaki kutular:
  "Verileri oku ve eşleştir"   -> veri_yukle()
  "Veriyi doğrula ve temizle"  -> beden_duzelt(), konum_ayristir()
  "Tutarlı mı?"                -> dalga_dogrula()
"""
import re
from pathlib import Path

import pandas as pd

# Veri klasörü: notebook ya da uygulama hangi klasörden çalışırsa çalışsın bulunur.
VERI_DIZINI = Path(__file__).resolve().parent.parent / "data" if "__file__" in globals() else Path("data")

# Konum kodu kalıbı: H-06-13 = H koridoru, 06. kolon, 1. kat, 3. göz.
KONUM_KALIBI = re.compile(r"^([A-R])-(\d{2})-(\d)(\d)$")

# Elle toplama yapılan katlar (3. ve 4. kat forkliftle ikmal ediliyor).
TOPLAMA_KATLARI = (1, 2)


def _csv_oku(dosya, ayirici=";"):
    """CSV'yi okur; sütun adlarındaki ve metin alanlarındaki fazla boşlukları siler."""
    df = pd.read_csv(VERI_DIZINI / dosya, sep=ayirici, encoding="utf-8-sig")
    df.columns = [str(c).strip() for c in df.columns]
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype).startswith("str"):
            df[c] = df[c].astype(str).str.strip()
    return df


def beden_duzelt(seri):
    """Beden sütununu düzeltir.

    - 35..125 arası değerler ondalığı düşmüş değerlerdir: 105 -> 10.5.
    - 200 ve üstü değerler milimetre (Mondopoint) cinsindendir; ABD bedenine
      çevrilmez, 'mm' olarak işaretlenir.
    Dönüş: (düzeltilmiş beden, birim) ikilisi.
    """
    beden = seri.astype(float).copy()
    birim = pd.Series("US", index=seri.index)
    ondalik = (beden >= 35) & (beden <= 125)
    beden[ondalik] = beden[ondalik] / 10
    mm = beden >= 200
    birim[mm] = "mm"
    return beden, birim


def konum_ayristir(kodlar):
    """Konum kodlarını koridor, kolon, kat ve göz sütunlarına ayırır.

    Kalıba uymayan kodlar (RC-01, C-024, EX-01, ZN-COR gibi) raf gözü değildir;
    'gecerli' sütunu False olur.
    """
    parca = kodlar.str.extract(KONUM_KALIBI)
    parca.columns = ["koridor", "kolon", "kat", "goz"]
    parca["gecerli"] = parca["koridor"].notna()
    parca["kat"] = pd.to_numeric(parca["kat"], errors="coerce")
    return parca


def veri_yukle():
    """Tüm dosyaları okur, temizler ve birbirine bağlar.

    Dönüş: sözlük
      dalga   : Picking_Wave satırları (her satır 1 adet) + konum bilgisi
      siparis : Customer_Order satırları
      urun    : Product (ABC sınıfı)
      raf     : Storage_Location (x, y, z) + konum parçaları
      ozet    : temizlik sırasında sayılan değerler
    """
    raf = pd.read_csv(VERI_DIZINI / "Storage_Location.csv")
    raf = raf.rename(columns={"originalLocation": "konum"})
    raf = pd.concat([raf, konum_ayristir(raf["konum"])], axis=1)

    dalga = _csv_oku("Picking_Wave.csv")
    dalga = dalga.rename(columns={
        "waveNumber": "dalga", "reference": "urun", "Size (US)": "beden_ham",
        "quantityToPick (units)": "adet", "locations": "konum", "operator": "operator",
    })
    dalga["dalga"] = dalga["dalga"].astype(int)
    dalga["adet"] = dalga["adet"].astype(int)
    dalga["sira"] = dalga.groupby("dalga").cumcount()  # WMS listesindeki sıra
    dalga["beden"], dalga["beden_birim"] = beden_duzelt(dalga["beden_ham"])
    dalga = pd.concat([dalga, konum_ayristir(dalga["konum"])], axis=1)
    dalga = dalga.merge(raf[["konum", "x", "y"]], on="konum", how="left")
    dalga["planda_var"] = dalga["x"].notna()

    siparis = _csv_oku("Customer_Order.csv")
    siparis = siparis.rename(columns={
        "codCustomer": "musteri", "orderNumber": "siparis", "orderToCollect": "toplama_sirasi",
        "Reference": "urun", "Size (US)": "beden_ham", "quantity (units)": "adet",
        "creationDate": "tarih", "waveNumber": "dalga", "operator": "operator",
    })
    siparis["beden"], siparis["beden_birim"] = beden_duzelt(siparis["beden_ham"])

    urun = _csv_oku("Product.csv").rename(columns={"Reference": "urun", "ABCCOD": "abc", "Sector": "sektor"})

    ozet = {
        "siparis_satiri": len(siparis),
        "siparis": siparis["siparis"].nunique(),
        "musteri": siparis["musteri"].nunique(),
        "toplama_satiri": len(dalga),
        "dalga": dalga["dalga"].nunique(),
        "operator": dalga["operator"].nunique(),
        "raf_gozu": len(raf),
        "urun": len(urun),
        "beden_duzeltilen_siparis": int((siparis["beden_ham"].astype(float) > 16).sum()),
        "beden_duzeltilen_dalga": int((dalga["beden_ham"].astype(float) > 16).sum()),
        "beden_ondalik_siparis": int(siparis["beden_ham"].astype(float).between(35, 125).sum()),
        "beden_mm_siparis": int((siparis["beden_ham"].astype(float) >= 200).sum()),
        "beden_ondalik_dalga": int(dalga["beden_ham"].astype(float).between(35, 125).sum()),
        "beden_mm_dalga": int((dalga["beden_ham"].astype(float) >= 200).sum()),
        "gecersiz_konum_satiri": int((~dalga["gecerli"]).sum()),
        "planda_olmayan_satir": int((~dalga["planda_var"]).sum()),
    }
    return {"dalga": dalga, "siparis": siparis, "urun": urun, "raf": raf, "ozet": ozet}


def dalga_dogrula(veri, dalga_no):
    """Akış şemasındaki 'Tutarlı mı?' kararı.

    Dalga var mı, satırlar planda bulunan bir raf gözüne mi bağlı, kat 1-2 mi?
    Dönüş: sözlük (tutarli, satirlar, sorunlar listesi, sorunlu satır sayısı).
    """
    d = veri["dalga"]
    satir = d[d["dalga"] == dalga_no].sort_values("sira")
    if satir.empty:
        return {"tutarli": False, "satirlar": satir, "sorunlar": [f"{dalga_no} numaralı dalga veride yok."],
                "sorunlu_adet": 0, "tur": "dalga_yok"}
    sorunlar = []
    sorunlu = satir[~satir["planda_var"]]
    if len(sorunlu):
        kodlar = ", ".join(f"{k} ({n} adet)" for k, n in sorunlu["konum"].value_counts().items())
        sorunlar.append(f"{len(sorunlu)} adet, depo planında olmayan konumda: {kodlar}.")
    ust_kat = satir[satir["planda_var"] & ~satir["kat"].isin(TOPLAMA_KATLARI)]
    if len(ust_kat):
        sorunlar.append(f"{len(ust_kat)} adet 3. veya 4. katta (forklift bölgesi).")
    return {"tutarli": not sorunlar, "satirlar": satir, "sorunlar": sorunlar,
            "sorunlu_adet": len(sorunlu) + len(ust_kat), "tur": "eksik_konum" if sorunlar else "tamam"}


def temiz_dalgalar(veri):
    """Tüm satırları planda ve 1-2. katta olan dalga numaralarını döndürür."""
    d = veri["dalga"]
    iyi = d["planda_var"] & d["kat"].isin(TOPLAMA_KATLARI)
    oran = iyi.groupby(d["dalga"]).mean()
    return sorted(oran[oran == 1].index.tolist())
