# -*- coding: utf-8 -*-
"""Canlı demo: Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı (Grup 11).

Çalıştırma:  .venv/bin/streamlit run app.py
Claude bağlantısı: varsayılan olarak Claude Code CLI (`claude -p`, Pro aboneliği). Ücretli API yalnızca kenar çubuğuna
anahtar girilirse kullanılır. İkisi de yoksa asistan kural tabanlı yedek modla çalışır.
"""
import io as _io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from rota.asistan import Asistan
from rota.cikti import YONTEM_ADI, liste_pdf
from rota.yerlesim import YERLESIMLER
from rota.yz import LLM

st.set_page_config(page_title="Rota Asistanı · Grup 11", page_icon="🗺️", layout="wide")
KOK = Path(__file__).parent
ORNEKLER = [
    "43175 no'lu dalgayı en kısa rotayla topla",
    "Aynı dalgayı Class-Based yerleşimle dene",
    "Araba kapasitesi 10 adet olsun",
    "43160 dalgasını planla",
    "Yerleşim politikalarını 30 dalga ile karşılaştır, hangisi en iyi?",
    "S-shape yöntemi nedir?",
]


# ------------------------------------------------------------------ durum
@st.cache_resource(show_spinner="Veri yükleniyor, koridor ağı kuruluyor (yalnızca ilk açılışta)...")
def ortak_asistan():
    """Veri, koridor grafı, I/O noktası ve bilgi tabanı sunucuda bir kez kurulur; tüm ziyaretçiler paylaşır."""
    return Asistan()


if "asistan" not in st.session_state:
    import copy
    a_ortak = ortak_asistan()
    a_yeni = copy.copy(a_ortak)          # ağır parçalar paylaşılır, sohbet durumu her ziyaretçiye ayrı
    a_yeni.senaryo, a_yeni.bekleyen, a_yeni.gecmis = None, None, []
    st.session_state.asistan = a_yeni
    st.session_state.mesajlar = []      # (rol, içerik sözlüğü)
a: Asistan = st.session_state.asistan


# ------------------------------------------------------------------ kenar çubuğu
with st.sidebar:
    st.header("Ayarlar")
    if a.llm.etkin:
        st.success(f"YZ modu: {a.llm.aciklama}")
    else:
        st.info("YZ modu: kural tabanlı yedek. Bu sunucuda Claude bağlı değil. Senaryo ve rapor adımlarını "
                "kural tabanlı fonksiyonlar yapar; rota hesabı (Gurobi) aynıdır.")
        with st.expander("Yerel kurulumda Claude'u bağlamak için"):
            st.markdown("Terminalde:\n\n```bash\ncurl -fsSL https://claude.ai/install.sh | bash\n```\n"
                        "Sonra `claude` yaz, `/login` ile Pro hesabınla giriş yap ve uygulamayı yeniden başlat.")
    with st.expander("Ücretli API anahtarı kullan (isteğe bağlı)"):
        anahtar = st.text_input("Anthropic API anahtarı", type="password",
                                help="Girilirse API modu seçilir ve çağrılar Console hesabına faturalanır.")
        if anahtar and a.llm.mod != "api":
            a.llm = LLM(anahtar)
            st.rerun()
    if a.llm.son_hata:
        st.warning(f"Son LLM hatası, yedek mod kullanıldı: {a.llm.son_hata[:160]}")
    st.divider()
    st.subheader("Geçerli senaryo")
    st.json(a.senaryo or {"durum": "henüz senaryo yok"}, expanded=False)
    st.caption(f"I/O noktası: {a.io} (veriden çıkarıldı) · Temiz dalga: {len(a.temiz):,}")
    if st.button("Senaryoyu sıfırla"):
        a.senaryo, a.bekleyen = None, None
        st.session_state.mesajlar = []
        st.rerun()


st.title("Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı")
st.caption("END 411 · Grup 11 · Veri: de Assis (2024), Mendeley Data, CC BY 4.0")
sek_asistan, sek_tasarim, sek_veri, sek_bilgi = st.tabs(["💬 Asistan", "🏗️ Tasarım önerisi", "🧹 Veri ve doğrulama", "📚 Bilgi tabanı"])


# ------------------------------------------------------------------ yanıt çizimi
def sonuc_goster(y, k):
    o = y["ozet"]
    c = st.columns(5)
    c[0].metric("Optimize mesafe", f"{o['secilen_mesafe_m']} m")
    c[1].metric("WMS sırası", f"{o['wms_mesafe_m']} m", f"%{o['iyilesme_wms_yuzde']} kısa", delta_color="normal")
    c[2].metric("S-shape", f"{o['sshape_mesafe_m']} m", f"%{o['iyilesme_sshape_yuzde']} kısa", delta_color="normal")
    c[3].metric("Tahmini süre", f"{o['secilen_sure_dk']} dk")
    c[4].metric("Tur / adet", f"{o['tur_sayisi']} / {o['toplam_adet']}")
    sol, sag = st.columns([1, 1.25])
    with sol:
        yontemler = list(y["R"].keys())
        secim = st.radio("Haritada gösterilecek rota", yontemler, horizontal=True, key=f"harita_{k}",
                         index=yontemler.index(y["senaryo"]["yontem"]), format_func=lambda s: YONTEM_ADI[s])
        fig = a.harita(y, secim)
        fig.set_size_inches(5.2, 8.2)
        st.pyplot(fig, width="stretch")
        plt.close(fig)
    with sag:
        st.markdown("**Karşılaştırma tablosu**")
        st.dataframe(y["tablo"], hide_index=True, width="stretch")
        st.markdown("**YZ raporu** " + ("(Claude)" if y["rapor_kaynagi"] == "llm" else "(şablon)"))
        st.markdown(y["rapor"])
        if y["supheli_sayilar"]:
            st.warning(f"Sayı kontrolü: rapordaki şu sayılar hesaplanan sonuçlarda yok: {y['supheli_sayilar']}")
        else:
            st.caption("✅ Sayı kontrolü: rapordaki kontrol edilen sayılar hesaplanan sonuçlarla eşleşiyor.")
        with st.expander("Raporun dayandığı bilgi tabanı parçaları"):
            for p in y["rapor_kaynaklari"]:
                st.markdown(f"**{p['kaynak']}** (puan {p['puan']}): {p['metin']}")
    st.markdown("**Sıralı toplama listesi**")
    st.dataframe(y["liste"], hide_index=True, width="stretch", height=260)
    b1, b2, _ = st.columns([1, 1, 3])
    b1.download_button("CSV indir", y["liste"].to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"toplama_listesi_{y['senaryo']['dalga']}.csv", key=f"csv_{k}")
    if "pdf" not in y:            # PDF bir kez, bellekte üretilir
        tampon = _io.BytesIO()
        liste_pdf(y["liste"], tampon, f"Sıralı toplama listesi · Dalga {y['senaryo']['dalga']} · "
                                      f"{o['secilen_yontem']} · {o['secilen_mesafe_m']} m")
        y["pdf"] = tampon.getvalue()
    b2.download_button("PDF indir", y["pdf"], file_name=f"toplama_listesi_{y['senaryo']['dalga']}.pdf", key=f"pdf_{k}")


def tasarim_goster(y, k):
    pv = y["pivot"].rename(index=YERLESIMLER, columns=YONTEM_ADI).round(1)
    st.dataframe(pv, width="stretch")
    fig, ax = plt.subplots(figsize=(7, 3.2))
    g = y["pivot"].get("gurobi")
    if g is not None:
        renk = ["#d9480f" if i == y["en_iyi"][0] else "#adb5bd" for i in g.index]
        ax.barh([YERLESIMLER[i] for i in g.index], g.values, color=renk)
        for i, v in enumerate(g.values):
            ax.text(v + 2, i, f"{v:.0f} m", va="center", fontsize=8)
        ax.set_xlabel("Dalga başına ortalama yürüme (m), Gurobi rotası")
        ax.invert_yaxis()
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        st.pyplot(fig, width="stretch")
    plt.close(fig)


def yanit_goster(y, k):
    st.markdown(y["mesaj"])
    if "senaryo" in y:
        with st.expander(f"YZ'nin çıkardığı senaryo ({'Claude' if y['senaryo_kaynagi'] == 'llm' else 'kural tabanlı'})"):
            st.json(y["senaryo"])
    if y["tur"] == "sonuc":
        sonuc_goster(y, k)
    elif y["tur"] == "tasarim":
        tasarim_goster(y, k)
    elif y["tur"] == "bilgi":
        with st.expander("Kaynak parçalar"):
            for p in y.get("kaynaklar", []):
                st.markdown(f"**{p['kaynak']}** (puan {p['puan']})")


# ------------------------------------------------------------------ Asistan sekmesi
with sek_asistan:
    st.markdown("Planlamacı isteğini doğal dille yazın. Asistan isteği senaryoya çevirir, veriyi doğrular, "
                "rotayı Gurobi ile çözer, referans rotalarla karşılaştırır ve sonucu açıklar.")
    kol = st.columns(3)
    tiklanan = None
    for i, ornek in enumerate(ORNEKLER):
        if kol[i % 3].button(ornek, key=f"ornek_{i}", width="stretch"):
            tiklanan = ornek
    for k, (rol, icerik) in enumerate(st.session_state.mesajlar):
        with st.chat_message("user" if rol == "planlamaci" else "assistant"):
            if rol == "planlamaci":
                st.markdown(icerik)
            else:
                yanit_goster(icerik, k)
    girdi = st.chat_input("Örn: 43175 no'lu dalgayı en kısa rotayla topla") or tiklanan
    if girdi:
        st.session_state.mesajlar.append(("planlamaci", girdi))
        with st.spinner("Asistan çalışıyor: senaryo → doğrulama → Gurobi → rapor"):
            try:
                y = a.istek(girdi)
            except Exception as hata:            # demo çökmesin; hata sohbette görünsün
                y = {"tur": "soru", "mesaj": f"Bu isteği işlerken bir hata oluştu: {type(hata).__name__}: {hata}. "
                                             "İsteği farklı yazarak tekrar dener misiniz?"}
        st.session_state.mesajlar.append(("asistan", y))
        st.rerun()


# ------------------------------------------------------------------ Tasarım sekmesi
with sek_tasarim:
    st.markdown("Aynı dalgalar beş yerleşimle (mevcut + dört politika) ve dört rota yöntemiyle çözülür. "
                "En kısa ortalama rotayı veren yerleşim ve yöntem bu depo için önerilir.")
    dosya = KOK / "sonuclar" / "tasarim_deneyi_500.csv"
    if dosya.exists():
        deney = pd.read_csv(dosya)
        y = a.tasarim({"kapasite": 27}, onceden=deney)
        st.success(y["mesaj"])
        tasarim_goster(y, "hazir")
        oran = deney.groupby("yerlesim")["tam_beden_orani"].mean().rename(index=YERLESIMLER)
        st.caption("Tam beden eşleşme oranı (beden yerleşimde yoksa aynı ürünün en yakın bedeni kullanılır): " +
                   ", ".join(f"{k} %{v * 100:.0f}" for k, v in oran.items()))
    n = st.slider("Yeni deney için dalga sayısı", 10, 200, 30, step=10)
    if st.button("Deneyi çalıştır"):
        bar = st.progress(0.0)
        y = a.tasarim({"kapasite": 27, "deney_dalga_sayisi": n}, ilerleme=lambda i, t: bar.progress(i / t))
        st.success(y["mesaj"])
        tasarim_goster(y, "yeni")


# ------------------------------------------------------------------ Veri sekmesi
with sek_veri:
    oz = a.veri["ozet"]
    c = st.columns(4)
    c[0].metric("Sipariş", f"{oz['siparis']:,}")
    c[1].metric("Toplama satırı (adet)", f"{oz['toplama_satiri']:,}")
    c[2].metric("Dalga", f"{oz['dalga']:,}")
    c[3].metric("Raf gözü", f"{oz['raf_gozu']:,}")
    st.markdown("**Temizlik ve doğrulama**")
    st.table(pd.DataFrame([
        ("Beden düzeltilen sipariş satırı (105 → 10,5)", oz["beden_duzeltilen_siparis"]),
        ("Beden düzeltilen toplama satırı", oz["beden_duzeltilen_dalga"]),
        ("Raf gözü olmayan konum kodu (RC-01, C-102...)", oz["gecersiz_konum_satiri"]),
        ("Planda koordinatı olmayan satır (toplam)", oz["planda_olmayan_satir"]),
        ("Tüm satırları temiz dalga", len(a.temiz)),
    ], columns=["Kontrol", "Sayı"]))
    st.markdown("**I/O noktası tahmini** (Dedicated yerleşimdeki sıra ile yürüme mesafesi arasındaki Spearman korelasyonu)")
    st.dataframe(a.io_tablosu.head(6), hide_index=True)
    tum = KOK / "sonuclar" / "mevcut_tum_dalgalar.csv"
    if tum.exists():
        d = pd.read_csv(tum)
        st.markdown(f"**Tüm temiz dalgalarda sonuç** ({d['dalga'].nunique():,} dalga, mevcut yerleşim)")
        ozet = d.groupby("yontem")["mesafe_m"].agg(["mean", "median", "sum"]).rename(index=YONTEM_ADI).round(1)
        ozet.columns = ["Ortalama (m)", "Medyan (m)", "Toplam (m)"]
        st.dataframe(ozet, width="stretch")


# ------------------------------------------------------------------ Bilgi sekmesi
with sek_bilgi:
    st.markdown("Asistanın açıklamalarında kullandığı bilgi tabanı (RAG). Soru sorun; en ilgili parçalar BM25 ile bulunur.")
    with st.form("bilgi_formu"):
        soru = st.text_input("Soru", placeholder="Örn: Dedicated yerleşim nedir?")
        sor = st.form_submit_button("Sor")
    if sor and soru:                 # Claude yalnızca düğmeye basılınca çağrılır; cevap oturumda saklanır
        from rota.yz import soru_cevapla
        st.session_state.bilgi_cevap = (soru, *soru_cevapla(soru, a.bilgi, a.llm))
    if "bilgi_cevap" in st.session_state:
        soru_, cevap, parcalar, kaynak = st.session_state.bilgi_cevap
        st.markdown(f"**Soru:** {soru_}")
        st.markdown(cevap)
        st.caption(f"Cevap kaynağı: {'Claude + bilgi tabanı' if kaynak == 'llm' else 'bilgi tabanı (doğrudan alıntı)'}")
