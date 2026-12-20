# -*- coding: utf-8 -*-
"""Rapordaki şekilleri ve tabloları üretir (rapor/sekiller/, rapor/tablolar.json).
LLM çağrısı yapmaz. Çalıştırma: END411_LLM=yedek .venv/bin/python rapor/sekiller.py"""
import json
import os
import sys
from pathlib import Path

os.environ["END411_LLM"] = "yedek"
KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
os.chdir(KOK)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from rota.asistan import Asistan
from rota.cikti import YONTEM_ADI, karsilastirma_tablosu, rota_haritasi
from rota.depo import METRE, erisim_noktalari
from rota.rotalar import problem_kur, tum_yontemler
from rota.yerlesim import YERLESIMLER

CIKTI = KOK / "rapor" / "sekiller"
CIKTI.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
a = Asistan()
T = {}

# Şekil 2: depo planı, koridor grafı, I/O ve yol noktaları
fig, ax = plt.subplots(figsize=(6.2, 9.5))
raf = a.depo.raf[a.depo.raf["kat"].isin([1, 2])]
ax.scatter(raf["x"], raf["y"], s=6, marker="s", color="#adb5bd", label="1-2. kat raf gözü")
for u, v in a.depo.G.edges():
    ax.plot([u[0], v[0]], [u[1], v[1]], color="#1c7ed6", lw=0.6, alpha=0.6)
yol = a.depo.yol
ax.scatter(yol["x"], yol["y"], s=14, color="#1F2328", zorder=3, label="Yol noktası (LC/CC/RC)")
ax.plot(*a.io, marker="*", color="#d9480f", ms=18, zorder=4, label="I/O (CC-09, veriden)")
for etiket, x in (("LC", 66), ("CC", 403), ("RC", 686)):
    ax.text(x, 1500, etiket, ha="center", fontsize=9, fontweight="bold")
ax.plot([90, 90 + 10 / METRE], [-70, -70], color="black", lw=2)
ax.text(90 + 5 / METRE, -60, "10 m", ha="center", fontsize=8)
ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
for k in ax.spines.values():
    k.set_visible(False)
ax.legend(loc="lower right", fontsize=8, frameon=False)
fig.savefig(CIKTI / "sekil2_depo_grafi.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# Şekil 3: dalga 43175, üç rota
s = a.dalga_satirlari(43175)
P = problem_kur(a.depo, a.io, erisim_noktalari(a.depo, s), 27)
R = tum_yontemler(P, a.depo)
fig, eks = plt.subplots(1, 3, figsize=(13, 7.5))
for ax, y in zip(eks, ["gurobi", "wms", "sshape"]):
    rota_haritasi(a.depo, P, R[y], baslik=YONTEM_ADI[y], ax=ax, s_shape_ara=R[y].get("ara_noktalar"))
fig.tight_layout(); fig.savefig(CIKTI / "sekil3_dalga43175.png", dpi=150, bbox_inches="tight"); plt.close(fig)
T["dalga43175"] = karsilastirma_tablosu(R, P).drop(columns=["MIP gap"]).to_dict("records")
T["dalga43175_ozet"] = {"adet": P["toplam_adet"], "durak": len(P["duraklar"]) - 1}

# Şekil 4: CVRP örneği
s = a.dalga_satirlari(33746)
P2 = problem_kur(a.depo, a.io, erisim_noktalari(a.depo, s), 15)
R2 = tum_yontemler(P2, a.depo)
fig, eks = plt.subplots(1, 2, figsize=(9, 7.5))
for ax, y in zip(eks, ["gurobi", "wms"]):
    rota_haritasi(a.depo, P2, R2[y], baslik=YONTEM_ADI[y] + " · kapasite 15", ax=ax)
fig.tight_layout(); fig.savefig(CIKTI / "sekil4_cvrp33746.png", dpi=150, bbox_inches="tight"); plt.close(fig)
T["cvrp33746"] = {"adet": P2["toplam_adet"], "durak": len(P2["duraklar"]) - 1,
                  **{k: (round(r["mesafe"], 1), len(r["turlar"]), r["durum"]) for k, r in R2.items()}}

# Şekil 5 + Tablo: tüm dalgalar
tum = pd.read_csv("sonuclar/mevcut_tum_dalgalar.csv")
p = tum.pivot(index="dalga", columns="yontem", values="mesafe_m")
iy_wms = (p["wms"] - p["gurobi"]) / p["wms"] * 100
iy_ss = (p["sshape"] - p["gurobi"]) / p["sshape"] * 100
fig, eks = plt.subplots(1, 2, figsize=(11, 3.6))
eks[0].hist(iy_wms, bins=60, color="#d9480f"); eks[0].set_xlabel("WMS sırasına göre iyileşme (%)"); eks[0].set_ylabel("Dalga sayısı")
eks[1].hist(iy_ss, bins=60, color="#1c7ed6"); eks[1].set_xlabel("S-shape'e göre iyileşme (%)")
fig.tight_layout(); fig.savefig(CIKTI / "sekil5_iyilesme_dagilimi.png", dpi=170, bbox_inches="tight"); plt.close(fig)
g = tum[tum.yontem == "gurobi"]
T["tum"] = {
    "dalga": int(len(p)), "cvrp": int(g.cvrp.sum()), "optimal_oran": float((g.durum == "optimal").mean()),
    "ort_ms": round(g.cozum_suresi_s.mean() * 1000, 1), "max_s": round(g.cozum_suresi_s.max(), 2),
    "durak_ort": round(g.durak.mean(), 1), "durak_max": int(g.durak.max()),
    "yontem": {YONTEM_ADI[k]: {"ort": round(p[k].mean(), 1), "medyan": round(p[k].median(), 1), "toplam_km": round(p[k].sum() / 1000, 0),
                               "fark_opt": round(((p[k] - p["gurobi"]) / p["gurobi"] * 100).mean(), 2)}
               for k in ["gurobi", "2opt", "nn", "sshape", "wms"]},
    "iy_wms_ort": round(iy_wms.mean(), 1), "iy_wms_med": round(iy_wms.median(), 1),
    "wms_optimal_oran": round((iy_wms < 0.05).mean() * 100, 0), "iy_wms_10_ustu": round((iy_wms > 10).mean() * 100, 0),
    "iy_wms_max": round(iy_wms.max(), 1), "iy_ss_ort": round(iy_ss.mean(), 1), "iy_ss_med": round(iy_ss.median(), 1),
    "toplam_azalma": round((1 - p["gurobi"].sum() / p["wms"].sum()) * 100, 1),
    "saat": round((p["wms"].sum() - p["gurobi"].sum()) / 3600, 0),
}

# Şekil 6 + Tablo: yerleşim deneyi
d = pd.read_csv("sonuclar/tasarim_deneyi_500.csv")
gd = d[d.yontem == "gurobi"].pivot(index="dalga", columns="yerlesim", values="mesafe_m")[list(YERLESIMLER)]
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.boxplot([gd[c] for c in gd.columns], tick_labels=[YERLESIMLER[c].split(" (")[0] for c in gd.columns], showfliers=False)
ax.set_ylabel("Dalga başına yürüme (m)")
fig.tight_layout(); fig.savefig(CIKTI / "sekil6_yerlesim.png", dpi=170, bbox_inches="tight"); plt.close(fig)
pv = d.pivot_table(index="yerlesim", columns="yontem", values="mesafe_m").reindex(list(YERLESIMLER))
T["yerlesim"] = {YERLESIMLER[i]: {YONTEM_ADI[c]: round(pv.loc[i, c], 1) for c in ["gurobi", "2opt", "sshape", "wms"]} for i in pv.index}
T["yerlesim_eslesme"] = {YERLESIMLER[k]: round(v * 100, 1) for k, v in d.groupby("yerlesim").tam_beden_orani.mean().items()}
T["yerlesim_dalga"] = int(d.dalga.nunique())
T["yerlesim_optimal"] = float((d[d.yontem == "gurobi"].durum == "optimal").mean())
T["hybrid_vs_bugun"] = round((1 - pv.loc["hybrid", "gurobi"] / pv.loc["orijinal", "wms"]) * 100, 1)
T["hybrid_vs_orij_gurobi"] = round((1 - pv.loc["hybrid", "gurobi"] / pv.loc["orijinal", "gurobi"]) * 100, 1)
T["class_vs_bugun"] = round((1 - pv.loc["class_based", "gurobi"] / pv.loc["orijinal", "wms"]) * 100, 1)
T["io"] = a.io_tablosu.head(5).assign(nokta=lambda x: x.nokta.astype(str), spearman=lambda x: x.spearman.round(3)).to_dict("records")
T["veri"] = a.veri["ozet"]
T["temiz_dalga"] = len(a.temiz)
(KOK / "rapor" / "tablolar.json").write_text(json.dumps(T, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
print(json.dumps(T, ensure_ascii=False, default=float)[:3000])
