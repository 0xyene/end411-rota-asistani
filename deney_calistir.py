# -*- coding: utf-8 -*-
"""Rapor ve sunum için toplu deneyler. Çıktılar sonuclar/ klasörüne yazılır.

1) Mevcut yerleşim, tüm temiz dalgalar: Gurobi vs 2-opt vs en yakın komşu vs WMS sırası vs S-shape
2) Tasarım deneyi: 500 rastgele dalga (tohum 11) x 5 yerleşim x 4 yöntem
Çalıştırma:  .venv/bin/python deney_calistir.py
"""
import random
import sys
import time

import pandas as pd

from rota.asistan import Asistan
from rota.depo import erisim_noktalari
from rota.rotalar import problem_kur, tum_yontemler
from rota.yerlesim import tasarim_deneyi

a = Asistan()
t0 = time.time()

# 1) Mevcut yerleşim, tüm temiz dalgalar
satir = []
a_temiz = [] if "--yalniz-tasarim" in sys.argv else a.temiz   # --yalniz-tasarim: 1. deneyi atla
for k, w in enumerate(a_temiz):
    s = a.dalga_satirlari(w)
    P = problem_kur(a.depo, a.io, erisim_noktalari(a.depo, s), 27)
    R = tum_yontemler(P, a.depo, zaman_siniri=20)
    for y, r in R.items():
        satir.append((w, y, r["mesafe"], len(r["turlar"]), r["cozum_suresi"], r["durum"], r["gap"],
                      P["toplam_adet"], len(P["duraklar"]) - 1, P["cvrp"]))
    if k % 500 == 0:
        print(f"[1] {k}/{len(a.temiz)}  {time.time() - t0:.0f}s", flush=True)
if satir:
    pd.DataFrame(satir, columns=["dalga", "yontem", "mesafe_m", "tur", "cozum_suresi_s", "durum", "mip_gap",
                                 "adet", "durak", "cvrp"]).to_csv("sonuclar/mevcut_tum_dalgalar.csv", index=False)
print("[1] bitti", f"{time.time() - t0:.0f}s", flush=True)

# 2) Tasarım deneyi
from rota.yerlesim import ortak_dalgalar
ortak = ortak_dalgalar(a)
print(f"[2] adil karşılaştırma için uygun dalga: {len(ortak)} / {len(a.temiz)} temiz dalga", flush=True)
dalgalar = random.Random(11).sample(ortak, 500)
deney = tasarim_deneyi(a, dalgalar, kapasite=27,
                       ilerleme=lambda i, n: print(f"[2] {i}/{n}", flush=True) if i % 100 == 0 else None)
deney.to_csv("sonuclar/tasarim_deneyi_500.csv", index=False)
print("[2] bitti", f"{time.time() - t0:.0f}s", flush=True)
