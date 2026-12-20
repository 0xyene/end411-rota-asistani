# -*- coding: utf-8 -*-
"""ADIM 3: Koridor ağını kur ve mesafe matrisini hesapla.

Akış şemasındaki kutular:
  "Toplama noktalarını çıkar" -> erisim_noktasi()
  "Koridor ağını kur"         -> Depo.__init__()  (NetworkX, raf içinden geçiş yok)
  "Mesafe matrisi"            -> Depo.mesafe()    (Dijkstra, yürünebilir yol)

Depo geometrisi (veriden çıkardık):
  - Toplama koridorları yataydır (x yönünde). Her koridorun iki yanında raf yüzü vardır.
  - Üç dikey ara koridor vardır: sol x=66 (LC), orta x=403 (CC), sağ x=686 (RC).
  - Sol blok rafları x=86..368, sağ blok rafları x=434..666 arasındadır.
  - Koridor orta çizgileri yol noktalarının y değerleridir (LC/CC: -29..1471, RC: 631..1471).
Birim: veri birimi. 1 kolon = 50 birim = 3,66 m raf boyu -> 1 birim = 0,0732 m.
"""
import re

import networkx as nx
import numpy as np
import pandas as pd

RAF_BOYU_M = 3.66          # makaledeki raf (kolon) boyu
KOLON_ADIMI = 50           # veride ardışık kolonlar arası x farkı
METRE = RAF_BOYU_M / KOLON_ADIMI   # 1 veri birimi kaç metre
X_SOL, X_ORTA, X_SAG = 66.0, 403.0, 686.0


def yol_noktalari_oku(dosya):
    """Support_Points_Navigation.csv -> etiket, x, y tablosu (44 nokta)."""
    metin = open(dosya, encoding="utf-8-sig").read()
    bul = re.findall(r"\(([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)\);([A-Z]{2}-\d{2})", metin)
    return pd.DataFrame([(e, float(x), float(y)) for x, y, z, e in bul], columns=["etiket", "x", "y"])


class Depo:
    """Depo grafı: düğümler (x, y) koordinatıdır, kenar ağırlığı metre cinsindendir."""

    def __init__(self, raf, yol_noktalari):
        self.raf = raf.copy()
        self.yol = yol_noktalari
        self.y_sol = sorted(self.yol.loc[self.yol.etiket.str.startswith("LC"), "y"])
        self.y_sag = sorted(self.yol.loc[self.yol.etiket.str.startswith("RC"), "y"])
        # Her raf gözü için koridordaki erişim noktası
        self.raf["blok"] = np.where(self.raf["x"] < X_ORTA, "sol", "sag")
        self.raf["koridor_y"] = [self._koridor_y(b, y) for b, y in zip(self.raf["blok"], self.raf["y"])]
        self.raf["erisim"] = list(zip(self.raf["x"].astype(float), self.raf["koridor_y"]))
        self.konum_erisim = dict(zip(self.raf["konum"], self.raf["erisim"]))
        self.G = self._graf_kur()
        self._mesafe_onbellek = {}

    def _koridor_y(self, blok, y):
        """Raf yüzünün baktığı koridorun orta çizgisi: aynı bloktaki en yakın koridor."""
        adaylar = self.y_sol if blok == "sol" else self.y_sag
        return float(min(adaylar, key=lambda c: abs(c - y)))

    def _graf_kur(self):
        G = nx.Graph()
        kat12 = self.raf[self.raf["kat"].isin([1, 2])]
        # 1) Toplama koridorları: her (blok, koridor_y) çizgisi boyunca noktaları x'e göre sırala.
        #    Rafı olmayan koridor çizgileri de yürünebilir; onları da iki ucuyla ekleriz.
        cizgiler = [("sol", y) for y in self.y_sol] + [("sag", y) for y in self.y_sag]
        for blok, ky in cizgiler:
            grup = kat12[(kat12["blok"] == blok) & (kat12["koridor_y"] == ky)]
            uclar = (X_SOL, X_ORTA) if blok == "sol" else (X_ORTA, X_SAG)
            xs = sorted(set(grup["x"].astype(float)) | set(uclar))
            for a, b in zip(xs[:-1], xs[1:]):
                G.add_edge((a, ky), (b, ky), weight=(b - a) * METRE, tur="koridor")
        # 2) Ara koridorlar: sol, orta ve sağ dikey çizgiler
        for etiket_on, x in (("LC", X_SOL), ("CC", X_ORTA), ("RC", X_SAG)):
            ys = sorted(self.yol.loc[self.yol.etiket.str.startswith(etiket_on), "y"])
            for a, b in zip(ys[:-1], ys[1:]):
                G.add_edge((x, a), (x, b), weight=(b - a) * METRE, tur="ara")
        # Yol noktalarının etiketlerini düğümlere yaz
        for _, r in self.yol.iterrows():
            G.add_node((r.x, r.y))
            G.nodes[(r.x, r.y)]["etiket"] = r.etiket
        return G

    # ----- Mesafe -----
    def mesafeler_kaynaktan(self, kaynak):
        """Bir noktadan tüm düğümlere en kısa yürüme mesafesi (Dijkstra), önbellekli."""
        if kaynak not in self._mesafe_onbellek:
            self._mesafe_onbellek[kaynak] = nx.single_source_dijkstra_path_length(self.G, kaynak, weight="weight")
        return self._mesafe_onbellek[kaynak]

    def mesafe(self, a, b):
        return 0.0 if a == b else self.mesafeler_kaynaktan(a)[b]

    def mesafe_matrisi(self, noktalar):
        """Verilen noktalar arasında n x n en kısa yol mesafe matrisi (metre)."""
        n = len(noktalar)
        D = np.zeros((n, n))
        for i, a in enumerate(noktalar):
            dist = self.mesafeler_kaynaktan(a)
            for j, b in enumerate(noktalar):
                D[i, j] = 0.0 if i == j else dist[b]
        return D

    def en_kisa_yol(self, a, b):
        """İki nokta arasındaki en kısa yolun düğüm listesi (harita çizimi için)."""
        return nx.shortest_path(self.G, a, b, weight="weight")

    def kus_ucusu(self, a, b):
        return float(np.hypot(a[0] - b[0], a[1] - b[1]) * METRE)

    # ----- I/O noktası -----
    def io_tahmin(self, dedicated):
        """I/O noktasını Dedicated yerleşiminden çıkarır.

        Dedicated dosyasında ürünler talep sırasına göre I/O'ya en yakın gözlere
        yerleştirilmiş. Her yol noktasını aday sayarız ve 'dosyadaki sıra' ile
        'adaydan yürüme mesafesi' arasındaki Spearman korelasyonu en yüksek olan
        adayı I/O kabul ederiz.
        Dönüş: (en iyi nokta, aday tablosu)
        """
        d = dedicated.merge(self.raf[["konum", "kat", "erisim"]], left_on="Location", right_on="konum")
        d = d[d["kat"].isin([1, 2])].reset_index(drop=True)
        sira = pd.Series(np.arange(len(d)))
        satirlar = []
        for _, r in self.yol.iterrows():
            nokta = (r.x, r.y)
            dist = self.mesafeler_kaynaktan(nokta)
            m = pd.Series([dist[e] for e in d["erisim"]])
            satirlar.append((r.etiket, nokta, sira.rank().corr(m.rank())))
        tablo = pd.DataFrame(satirlar, columns=["etiket", "nokta", "spearman"]).sort_values("spearman", ascending=False)
        return tablo.iloc[0]["nokta"], tablo.reset_index(drop=True)


def erisim_noktalari(depo, satirlar):
    """'Toplama noktalarını çıkar': dalga satırlarını erişim noktası başına adet olarak toplar.

    Aynı x'teki gözler (göz 1/2/3, kat 1/2) aynı erişim noktasını paylaşır.
    Dönüş: tablo [erisim, adet, konumlar, ilk_sira]  (ilk_sira = WMS listesindeki ilk görünüş)
    """
    s = satirlar.copy()
    s["erisim"] = s["konum"].map(depo.konum_erisim)
    s = s[s["erisim"].notna()]
    tablo = (s.groupby("erisim", sort=False)
               .agg(adet=("adet", "sum"), konumlar=("konum", lambda k: ", ".join(sorted(set(k)))),
                    ilk_sira=("sira", "min"))
               .reset_index().sort_values("ilk_sira").reset_index(drop=True))
    return tablo
