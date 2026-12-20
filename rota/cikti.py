# -*- coding: utf-8 -*-
"""ADIM 6: KPI hesapla ve çıktıları sun.

Akış şemasındaki kutular ve çıktılar:
  "KPI hesapla"            -> karsilastirma_tablosu(), sonuc_ozeti()
  "Sıralı toplama listesi" -> toplama_listesi(), liste_pdf()
  "Rota haritası"          -> rota_haritasi()
  "Karşılaştırma tablosu"  -> karsilastirma_tablosu()
"""
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Rectangle

from .depo import METRE

YONTEM_ADI = {"gurobi": "Gurobi (optimal)", "2opt": "En yakın komşu + 2-opt", "nn": "En yakın komşu",
              "wms": "WMS sırası (mevcut)", "sshape": "S-shape"}
TUR_RENKLERI = ["#d9480f", "#1c7ed6", "#2f9e44", "#9c36b5", "#e8590c", "#0c8599"]


def yontem_etiketi(anahtar, r):
    """Tablo ve rapor etiketi çözüm durumundan üretilir: 'optimal' yalnızca kanıtlıysa yazılır."""
    if anahtar != "gurobi":
        return YONTEM_ADI.get(anahtar, r["yontem"])
    if r["durum"] == "optimal":
        return "Gurobi (optimal)"
    if r["durum"] == "zaman sınırı":
        return f"Gurobi (zaman sınırı, gap %{(r['gap'] or 0) * 100:.1f})"
    return f"{r['yontem']} (yedek yöntem)"


def sure_dk(mesafe_m, adet, hiz=1.0, toplama_sn=10.0):
    """Tahmini süre (dakika) = yürüme süresi + toplama süresi."""
    return (mesafe_m / hiz + adet * toplama_sn) / 60.0


def iyilesme(referans, yeni):
    """İyileşme (%) = (Referans − Yeni) / Referans × 100. Referans 0 ise (boş rota) 0 döner."""
    return 0.0 if not referans else (referans - yeni) / referans * 100.0


def karsilastirma_tablosu(R, P, hiz=1.0, toplama_sn=10.0):
    """Her yöntem için mesafe, süre, tur sayısı, çözüm süresi, durum, MIP gap ve iyileşme oranları."""
    wms, ss = R["wms"]["mesafe"], R["sshape"]["mesafe"]
    satir = []
    for anahtar, r in R.items():
        satir.append({
            "Yöntem": yontem_etiketi(anahtar, r),
            "Mesafe (m)": round(r["mesafe"], 1),
            "Süre (dk)": round(sure_dk(r["mesafe"], P["toplam_adet"], hiz, toplama_sn), 1),
            "Tur": len(r["turlar"]),
            "Çözüm süresi (s)": round(r["cozum_suresi"], 3),
            "Durum": r["durum"],
            "MIP gap": None if r["gap"] is None else round(r["gap"], 4),
            "WMS'e göre iyileşme (%)": round(iyilesme(wms, r["mesafe"]), 1),
            "S-shape'e göre iyileşme (%)": round(iyilesme(ss, r["mesafe"]), 1),
        })
    return pd.DataFrame(satir)


def _yol_kumulatif(P, tur, ara, depo):
    """Her durağa varışta yürünen mesafe. ara verilirse (S-shape) gerçek yürünen ara noktalar izlenir."""
    if ara is None:
        varis, onceki, k = [], 0, 0.0
        for i in tur:
            k += P["D"][onceki, i]
            varis.append(k)
            onceki = i
        return varis, k + P["D"][onceki, 0]
    varis, k, j = [], 0.0, 0
    for a, b in zip(ara[:-1], ara[1:]):
        k += depo.mesafe(a, b)
        while j < len(tur) and P["duraklar"][tur[j]]["nokta"] == b:
            varis.append(k)
            j += 1
    return varis, k


def toplama_listesi(P, rota, satirlar, depo):
    """Toplayıcı için sıralı liste: tur, sıra, göz, ürün, beden, adet, o ana kadar yürünen mesafe.

    Kapasiteyi aşan bir nokta birden çok tura bölünmüşse her tur yalnızca kendi payını (durağın adedi kadar) alır.
    """
    s = satirlar.copy()
    s["erisim"] = s["konum"].map(depo.konum_erisim)
    kuyruk = {}                                   # erişim noktası -> toplanacak adetlerin sıralı listesi
    for _, r in s.sort_values("sira").iterrows():
        kuyruk.setdefault(r["erisim"], []).extend([(r["konum"], r["urun"], r["beden"])] * int(r["adet"]))
    satir, sira_no = [], 0
    ara_listesi = rota.get("ara_noktalar")
    for t_no, tur in enumerate(rota["turlar"], start=1):
        varis, donus = _yol_kumulatif(P, tur, ara_listesi[t_no - 1] if ara_listesi else None, depo)
        for i, k in zip(tur, varis):
            d = P["duraklar"][i]
            alinan, kuyruk[d["nokta"]] = kuyruk[d["nokta"]][:d["adet"]], kuyruk[d["nokta"]][d["adet"]:]
            for (konum, urun, beden), adet in pd.Series(alinan).value_counts(sort=False).items():
                sira_no += 1
                satir.append({"Tur": t_no, "Sıra": sira_no, "Göz": konum, "Ürün": urun,
                              "Beden": beden, "Adet": int(adet), "Yürüme (m)": round(k, 1)})
        satir.append({"Tur": t_no, "Sıra": "", "Göz": "I/O (dönüş)", "Ürün": "", "Beden": "", "Adet": "",
                      "Yürüme (m)": round(donus, 1)})
    liste = pd.DataFrame(satir)
    toplam = sum(int(x) for x in liste["Adet"] if x != "")
    assert toplam == P["toplam_adet"], f"listede {toplam} adet var, dalgada {P['toplam_adet']}"
    for c in ("Sıra", "Beden", "Adet"):        # dönüş satırı boş metin içerdiği için sütunları metin yap
        liste[c] = liste[c].astype(str)
    return liste


def _font_yolu():
    return str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf")


def liste_pdf(liste, dosya, baslik):
    """Sıralı toplama listesini Türkçe karakterli PDF'e yazar (reportlab + DejaVuSans)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    pdfmetrics.registerFont(TTFont("DejaVu", _font_yolu()))
    stil = getSampleStyleSheet()
    for k in ("Title", "Normal"):
        stil[k].fontName = "DejaVu"
    veri = [list(liste.columns)] + liste.astype(str).values.tolist()
    tablo = Table(veri, repeatRows=1)
    tablo.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#222222")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f3f3")]),
    ]))
    doc = SimpleDocTemplate(dosya if hasattr(dosya, "write") else str(dosya), pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    doc.build([Paragraph(baslik, stil["Title"]), Spacer(1, 8), tablo])
    return dosya


def rota_haritasi(depo, P, rota, baslik="", ax=None, s_shape_ara=None):
    """Depo planı üzerine turu çizer. Gri: 1-2. kat raf gözleri. Renkli çizgi: koridor ağı üzerindeki yürüme."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(7, 11))
    else:
        fig = ax.figure
    raf = depo.raf[depo.raf["kat"].isin([1, 2])]
    for (x, y) in set(zip(raf["x"], raf["y"])):
        ax.add_patch(Rectangle((x - 8, y - 8), 16, 16, facecolor="#dee2e6", edgecolor="none", zorder=1))
    for u, v in depo.G.edges():
        ax.plot([u[0], v[0]], [u[1], v[1]], color="#f1f3f5", lw=1, zorder=0)
    for _, r in depo.yol.iterrows():
        ax.plot(r.x, r.y, "s", color="#adb5bd", ms=3, zorder=2)
    io = P["duraklar"][0]["nokta"]
    for t_no, tur in enumerate(rota["turlar"]):
        renk = TUR_RENKLERI[t_no % len(TUR_RENKLERI)]
        if s_shape_ara is not None:
            ara = s_shape_ara[t_no]
        else:
            ara = [io] + [P["duraklar"][i]["nokta"] for i in tur] + [io]
        xs, ys = [], []
        for a, b in zip(ara[:-1], ara[1:]):
            yol = depo.en_kisa_yol(a, b)
            xs += [p[0] for p in yol]
            ys += [p[1] for p in yol]
        kayma = (t_no - (len(rota["turlar"]) - 1) / 2) * 6     # turlar üst üste binmesin
        ax.plot([x + kayma for x in xs], [y + kayma for y in ys], color=renk, lw=2.2, alpha=0.9, zorder=3,
                label=f"Tur {t_no + 1}" if len(rota["turlar"]) > 1 else None)
        for k, i in enumerate(tur, start=1):
            x, y = P["duraklar"][i]["nokta"]
            ax.plot(x, y, "o", color=renk, ms=12, zorder=4, mec="white", mew=1)
            ax.text(x, y, str(k), color="white", ha="center", va="center", fontsize=7, zorder=5, fontweight="bold")
    ax.plot(*io, marker="*", color="black", ms=16, zorder=6)
    ax.annotate("I/O", io, xytext=(10, -14), textcoords="offset points", fontsize=9, fontweight="bold")
    ax.set_xlim(30, 720)
    ax.set_ylim(-60, 1500)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for k in ax.spines.values():
        k.set_visible(False)
    ax.set_title(f"{baslik}\n{rota['mesafe']:.1f} m · {len(rota['turlar'])} tur", fontsize=10)
    if len(rota["turlar"]) > 1:
        ax.legend(loc="lower right", fontsize=9, frameon=False)
    # Ölçek çubuğu: 10 m
    ax.plot([40, 40 + 10 / METRE], [-45, -45], color="black", lw=2)
    ax.text(40 + 5 / METRE, -38, "10 m", ha="center", fontsize=7)
    return fig


def sonuc_ozeti(senaryo, R, P, tablo, secilen="gurobi"):
    """LLM'e ve şablon rapora giden sayılar. Rapor yalnızca bu sayıları kullanabilir."""
    r = R[secilen]
    hiz, tsn = senaryo["yuruyus_hizi"], senaryo["toplama_suresi"]
    koridorlar = {P["duraklar"][i]["konumlar"][0] for t in r["turlar"] for i in t}   # koridor harfleri
    return {
        "dalga": senaryo["dalga"], "yerlesim": senaryo["yerlesim"], "kapasite": senaryo["kapasite"],
        "toplam_adet": P["toplam_adet"], "durak_sayisi": len({d["nokta"] for d in P["duraklar"][1:]}),
        "koridor_sayisi": len(koridorlar),
        "secilen_yontem": yontem_etiketi(secilen, r), "secilen_kod": secilen, "secilen_mesafe_m": round(r["mesafe"], 1),
        "secilen_sure_dk": round(sure_dk(r["mesafe"], P["toplam_adet"], hiz, tsn), 1),
        "tur_sayisi": len(r["turlar"]), "durum": r["durum"],
        "optimal": r["durum"] == "optimal", "mip_gap": None if r["gap"] is None else round(r["gap"], 4),
        "mip_gap_yuzde": None if r["gap"] is None else round(r["gap"] * 100, 2),
        "gurobi_mesafe_m": round(R["gurobi"]["mesafe"], 1),
        "cozum_suresi_s": round(r["cozum_suresi"], 3),
        "wms_mesafe_m": round(R["wms"]["mesafe"], 1),
        "wms_sure_dk": round(sure_dk(R["wms"]["mesafe"], P["toplam_adet"], hiz, tsn), 1),
        "sshape_mesafe_m": round(R["sshape"]["mesafe"], 1),
        "iki_opt_mesafe_m": round(R["2opt"]["mesafe"], 1),
        "iyilesme_wms_yuzde": round(iyilesme(R["wms"]["mesafe"], r["mesafe"]), 1),
        "iyilesme_sshape_yuzde": round(iyilesme(R["sshape"]["mesafe"], r["mesafe"]), 1),
        "sure_farki_wms_dk": round(sure_dk(R["wms"]["mesafe"], P["toplam_adet"], hiz, tsn) - sure_dk(r["mesafe"], P["toplam_adet"], hiz, tsn), 1),
        "yuruyus_hizi_m_s": hiz, "toplama_suresi_sn": tsn,
        "fark_wms_m": round(R["wms"]["mesafe"] - r["mesafe"], 1),
        "fark_sshape_m": round(R["sshape"]["mesafe"] - r["mesafe"], 1),
        "sure_farki_sshape_dk": round(sure_dk(R["sshape"]["mesafe"], P["toplam_adet"], hiz, tsn) - sure_dk(r["mesafe"], P["toplam_adet"], hiz, tsn), 1),
        # Rotanın sırası: her tur için ziyaret edilen gözler ve koridor harfleri (rapor "rota neden böyle"yi buradan anlatır)
        "rota_sirasi": [
            {"tur": t_no, "gozler": [P["duraklar"][i]["konumlar"] for i in tur],
             "koridor_sirasi": " → ".join(dict.fromkeys(P["duraklar"][i]["konumlar"][0] for i in tur))}
            for t_no, tur in enumerate(r["turlar"], start=1)],
        "karsilastirma": tablo[["Yöntem", "Mesafe (m)", "Süre (dk)", "Tur"]].to_dict("records"),
    }
