# -*- coding: utf-8 -*-
"""Teslim notebook'unu üretir: Grup11_Rota_Asistani.ipynb

Kod hücreleri rota/ modüllerinden alınır (tek kaynak). Notebook'ta modüller sırayla tanımlanır;
paket içi 'from .x import y' satırları çıkarılır, çünkü notebook'ta tüm adlar aynı ad alanındadır.
Çalıştırma:  .venv/bin/python build_notebook.py   (ardından notebook nbclient ile çalıştırılıp çıktıları kaydedilir)
"""
import ast
import re
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

KOK = Path(__file__).parent
MD, KOD = new_markdown_cell, new_code_cell


def modul_hucreleri(dosya, baslik):
    """Modülü üst düzey tanımlara böler: her fonksiyon/sınıf ayrı hücre, önünde kısa açıklama."""
    kaynak = (KOK / "rota" / dosya).read_text(encoding="utf-8")
    kaynak = re.sub(r"^[ \t]*from \.[\w.]* import \([^)]*\)\n", "", kaynak, flags=re.M)
    kaynak = re.sub(r"^[ \t]*from \.[\w.]* import [^\n]*\n", "", kaynak, flags=re.M)
    agac = ast.parse(kaynak)
    satirlar = kaynak.splitlines()
    modul_doc = ast.get_docstring(agac) or ""
    hucreler = [MD(f"### Kod: `rota/{dosya}` — {baslik}\n\n" + modul_doc.replace("\n", "  \n"))]
    govde = agac.body
    if govde and isinstance(govde[0], ast.Expr) and isinstance(getattr(govde[0], "value", None), ast.Constant):
        govde = govde[1:]          # modül docstring'i markdown'a taşındı
    parca, parca_bas = [], None

    def bitir():
        if parca:
            hucreler.append(KOD("\n".join(parca).strip("\n")))

    onceki_son = govde[0].lineno - 1 if govde else 0
    # Başlangıçtaki import/sabit bloğu tek hücre; her def/class kendi hücresi
    blok = []
    for dugum in govde:
        bas = dugum.lineno - 1
        if hasattr(dugum, "decorator_list") and dugum.decorator_list:
            bas = dugum.decorator_list[0].lineno - 1
        metin = "\n".join(satirlar[onceki_son:dugum.end_lineno])
        onceki_son = dugum.end_lineno
        if isinstance(dugum, (ast.FunctionDef, ast.ClassDef)):
            if blok:
                hucreler.append(KOD("\n".join(blok).strip("\n")))
                blok = []
            ilk = (ast.get_docstring(dugum) or "").split("\n")[0]
            tur = "Sınıf" if isinstance(dugum, ast.ClassDef) else "Fonksiyon"
            hucreler.append(MD(f"**{tur} `{dugum.name}`** — {ilk}"))
            hucreler.append(KOD(metin.strip("\n")))
        else:
            blok.append(metin)
    if blok:
        hucreler.append(KOD("\n".join(blok).strip("\n")))
    return hucreler


GELISTIRME_PROMPTLARI = [
    ("Kapsam ve veri seti seçimi",
     "END 411 projesi için 'Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı' konusunu seçtik. Gerçek depo verisi "
     "içeren, açık lisanslı bir veri seti öner. Dosyaların ne içerdiğini, rota modeline hangi girdileri verebileceğini ve "
     "sınırlarını tablo halinde çıkar.",
     "Footwear veri seti (de Assis, 2024) seçildi; KIT benchmark yedek kaynak olarak not edildi."),
    ("Ham veriyi inceleme",
     "Mendeley'den indirdiğimiz 11 dosyayı pandas ile aç. Her dosyanın ayırıcısını, sütunlarını, satır sayısını ve aykırı "
     "değerlerini listele. Sayıları ham veriden say, makaleden alma.",
     "Noktalı virgül ayırıcı, fazladan boşluklar, 41.549 aykırı beden değeri ve tek satıra yazılmış yol noktası dosyası bulundu."),
    ("Konum kodu ve depo geometrisi",
     "Storage_Location.csv'deki x, y değerlerini koridor harfi ve kolon numarasıyla karşılaştır. Koridorlar hangi eksende, "
     "raf yüzleri hangi y değerlerinde, ara koridorlar nerede? Support_Points dosyasındaki LC/CC/RC noktalarıyla eşleştir.",
     "Koridorlar yatay; LC/CC/RC noktaları koridor orta çizgileri. Sağ blok y=631'den başlıyor."),
    ("Ölçek",
     "Koordinat birimi README'de metre yazıyor ama değerler 0–1440. Makaledeki raf boyu 3,66 m ve veride ardışık kolonlar "
     "arası x farkı üzerinden bir ölçek öner. Varsayımı açıkça yaz.",
     "1 birim = 3,66/50 = 0,0732 m kabul edildi."),
    ("I/O noktası",
     "I/O noktasının yeri veride yok. Dedicated yerleşim ürünleri talep sırasına göre I/O'ya en yakın gözlere koyuyor. "
     "Bu bilgiyi kullanarak I/O noktasını veriden çıkaran bir yöntem yaz ve 44 yol noktasını aday olarak test et.",
     "Spearman korelasyonu en yüksek nokta CC-09 (403, 751), ρ = 0,89. Ara teslimdeki 'ön koridorun ortası' varsayımı bu sonuçla değiştirildi."),
    ("Koridor grafı ve mesafe matrisi",
     "NetworkX ile koridor grafı kur. Düğümler: göz erişim noktaları ve 44 yol noktası. Kenarlar yalnızca koridorlar boyunca; "
     "raf içinden geçiş olmasın. Dijkstra ile en kısa yol mesafe matrisi hesapla. Grafın bağlı olduğunu test et.",
     "500 düğüm, 524 kenar, bağlı graf."),
    ("Gurobi TSP modeli",
     "gurobipy ile simetrik TSP modeli yaz. x_ij ikili, derece = 2, alt turları lazy constraint (DFJ) ile kes. 2-opt çözümünü "
     "başlangıç çözümü olarak ver. Modeli 8 duraklı örneklerde tüm permütasyonları deneyen kaba kuvvetle doğrula.",
     "40 rastgele örnekte kaba kuvvetle aynı sonuç."),
    ("Kapasite ve CVRP",
     "Dalgadaki adet araba kapasitesini aşarsa (27) birden fazla tur gerekir. Yönlü CVRP modelini MTZ yük kısıtlarıyla yaz; "
     "tur sayısı karar değişkeni olsun. Tek bir noktadaki adet kapasiteyi aşarsa noktayı parçala. Kaba kuvvetle doğrula.",
     "36 küçük örnekte kaba kuvvetle (permütasyon + en iyi bölme) aynı sonuç."),
    ("Referans rotalar",
     "Karşılaştırma için iki referans rota yaz: (1) Picking_Wave dosyasındaki kayıtlı WMS sırası, (2) S-shape. İkisi de aynı "
     "koridor grafında hesaplansın ve araba dolunca I/O'ya dönsün.",
     "WMS sırası dalgaların %28'inde zaten optimal çıktı; bu bulgu rapora eklendi."),
    ("Yerleşim politikaları",
     "Dört yerleşim dosyasını oku ve bir dalgayı her yerleşimle yeniden konumlandır. İlk denemede ürünü yalnızca referans "
     "koduyla eşleştirdik ve Class-Based %85 iyileşme verdi; bu sonuç bize gerçekçi gelmedi. Nedenini bul ve düzelt.",
     "Neden: her ürün ortalama 45 gözde. Eşleşme ürün + beden düzeyine çekildi; karşılaştırma yalnızca beş yerleşimin hepsinde tam eşlenen dalgalarla yapıldı."),
    ("LLM adımları",
     "Anthropic API ile iki LLM adımı yaz: (1) planlamacının Türkçe isteğini JSON şemasına uyan senaryoya çeviren adım, "
     "(2) hesaplanan sayıları Türkçe rapora çeviren adım. LLM yeni sayı uydurmasın; rapordaki her sayıyı sonuçlarla "
     "karşılaştıran bir kontrol ekle. API anahtarı yoksa kural tabanlı yedek çalışsın.",
     "Structured outputs (JSON şeması) + sayı kontrolü + yedek mod."),
    ("Bilgi tabanı (RAG)",
     "Asistanın açıklamaları veri setine ve yöntemlere dayansın. bilgi/ klasöründeki Markdown notlarını parçalara böl, BM25 "
     "ile ara ve en ilgili 3 parçayı LLM'e kaynak olarak ver. Cevap kaynak adını göstersin.",
     "5 dosya, 25 parça; Bilgi tabanı sekmesi ve rapor kaynakları."),
    ("Demo uygulaması",
     "Aynı modülleri kullanan bir Streamlit uygulaması yaz: sohbet kutusu, örnek istekler, harita, karşılaştırma tablosu, "
     "sıralı toplama listesi (CSV/PDF indir), YZ raporu, tasarım önerisi sekmesi. Arayüz Türkçe olsun.",
     "app.py; sözlü sunumda canlı demo olarak kullanılacak."),
]


def notebook():
    h = []
    h.append(MD("""# Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı
**END 411 Bütünleşik Üretim Sistemleri — Final teslimi · Grup 11**

Arda Yalçın (070230006) · Ali Altın (070210014) · Recep Emin Söğüt (070230802) · Kerem Işıktekiner (070210062) · Alperen Su (070210022)

Bu notebook, ara teslimdeki akış şemasının Python uygulamasıdır. Her bölüm şemadaki bir kutuya karşılık gelir.
Kodun tamamı `rota/` modüllerindedir; notebook bu modülleri hücre hücre gösterir ve çalıştırır.
Aynı modülleri kullanan canlı demo: `streamlit run app.py`.

![Akış şeması](varliklar/akis_semasi.png)

| Bölüm | Şemadaki kutu | Kod |
|---|---|---|
| 1 | Veri toplama: sipariş, dalga, geometri, yerleşim, parametreler | `veri.py` |
| 2 | İsteği senaryoya çevir (YZ) | `yz.py` |
| 3 | Verileri oku ve eşleştir · Veriyi doğrula ve temizle · Tutarlı mı? | `veri.py` |
| 4 | Toplama noktalarını çıkar · Koridor ağını kur · Mesafe matrisi | `depo.py` |
| 5 | Adet > 27? · Tek tur (TSP) / Çoklu tur (CVRP) · Rotayı optimize et | `rotalar.py` |
| 6 | Referans rotalarla karşılaştır · KPI hesapla | `rotalar.py`, `cikti.py` |
| 7 | Sonucu açıkla (YZ) | `yz.py` |
| 8 | Çıktıları sun: liste, harita, tablo | `cikti.py` |
| 9 | Yeni senaryo? (asistan döngüsü) | `asistan.py` |
| 10 | Tasarım önerisi | `yerlesim.py` |
| Ek A | Geliştirmede kullanılan promptlar | — |
| Ek B | Araçta kullanılan promptlar | `yz.py` |
"""))
    h.append(MD("""## 0. Kurulum
Notebook proje klasöründe çalışır: `data/` (veri seti) ve `bilgi/` (bilgi tabanı) bu dosyanın yanında olmalıdır.
Gerekli paketler: `pip install -r requirements.txt`. Gurobi'nin `pip` sürümü sınırlı ücretsiz lisansla gelir
(en çok 2000 değişken ve 2000 kısıt); bir dalga en fazla 25 göz içerdiği için bu sınır yeterlidir.
LLM adımları Claude ile çalışır. Varsayılan: bilgisayarda Pro hesabıyla giriş yapılmış Claude Code komut satırı (`claude -p`);
çağrılar aboneliğin limitinden düşer, API anahtarı gerekmez. Ücretli API yalnızca açık seçimle (`END411_LLM=api`) kullanılır.
İkisi de yoksa aynı adımları kural tabanlı yedek fonksiyonlar yapar."""))
    h.append(KOD("""import os, time, random, json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from IPython.display import display, Markdown
pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
print("Çalışma klasörü:", Path.cwd())
from rota.yz import LLM as _LLM
print("LLM modu:", _LLM().aciklama)"""))

    # 1 + 3: veri
    h.append(MD("""## 1. Veri toplama ve 3. Verileri oku, eşleştir, doğrula
Dört veri grubu kullanılır: sipariş ve dalga kayıtları, depo geometrisi, ürün ve stok yerleşimi, operasyon parametreleri.
Ham veride bulduğumuz sorunlar ve çözümler:
* Dosyalar noktalı virgülle ayrılmış, alanlarda fazladan boşluk var → okurken boşluklar silinir.
* Konum kodu `H-06-13` = H koridoru, 6. kolon, 1. kat, 3. göz → düzenli ifadeyle ayrıştırılır.
* Beden sütununda ondalığı düşmüş değerler var (105 = 10,5) → 35–125 arası değerler 10'a bölünür. 200 ve üstü değerler milimetredir.
* Bazı toplama satırları raf gözü olmayan kodlara bağlı (RC-01, C-102, EX-01, ZN-COR) → koordinatı yok; asistan kullanıcıya sorar.
* Elle toplama yalnızca 1. ve 2. katta → 3. ve 4. kat toplama ağına girmez."""))
    h += modul_hucreleri("veri.py", "veri okuma, temizlik ve doğrulama")
    h.append(MD("**Çalıştır:** veriyi yükle ve temizlik özetini göster."))
    h.append(KOD("""veri = veri_yukle()
ozet = pd.Series(veri["ozet"], name="değer")
display(ozet.to_frame())
temiz = temiz_dalgalar(veri)
print(f"Tüm satırları planda ve 1-2. katta olan dalga: {len(temiz):,} / {veri['ozet']['dalga']:,}")"""))
    h.append(KOD("""# Örnek: bir dalganın ham satırları (WMS listesindeki sırayla) ve 'Tutarlı mı?' kararı
kontrol = dalga_dogrula(veri, 43175)
print("Tutarlı mı?", kontrol["tutarli"])
display(kontrol["satirlar"][["sira", "urun", "beden_ham", "beden", "konum", "koridor", "kolon", "kat", "goz", "x", "y"]].head(12))
sorunlu = veri["dalga"].loc[~veri["dalga"]["planda_var"], "dalga"].iloc[0]
k2 = dalga_dogrula(veri, sorunlu)
print(f"Dalga {sorunlu} tutarlı mı?", k2["tutarli"], "→", k2["sorunlar"])"""))

    # 4: depo
    h.append(MD("""## 4. Toplama noktaları, koridor ağı ve mesafe matrisi
Veriden çıkardığımız depo yapısı: toplama koridorları yataydır; üç dikey ara koridor vardır (sol x=66, orta x=403, sağ x=686).
Her raf gözü, baktığı koridorun orta çizgisindeki bir **erişim noktasından** toplanır. Graf yalnızca koridorlar boyunca kenar içerir;
rafların içinden geçiş yoktur. Mesafe, kuş uçuşu değil, Dijkstra ile bulunan en kısa yürüme yoludur.

**Ölçek:** ardışık kolonlar arası x farkı 50 birimdir; makaledeki raf boyu 3,66 m'dir. Bu nedenle 1 birim = 0,0732 m.

**I/O noktası:** veride yazmıyor. Dedicated yerleşim, ürünleri talep sırasına göre I/O'ya en yakın gözlere koyar.
44 yol noktasının her birini aday sayıp, dosyadaki sıra ile adaydan yürüme mesafesi arasındaki Spearman korelasyonuna bakıyoruz."""))
    h += modul_hucreleri("depo.py", "koridor grafı, mesafe, I/O tahmini")
    h.append(KOD("""import networkx as nx
depo = Depo(veri["raf"], yol_noktalari_oku(VERI_DIZINI / "Support_Points_Navigation.csv"))
print(f"Graf: {depo.G.number_of_nodes()} düğüm, {depo.G.number_of_edges()} kenar, bağlı mı? {nx.is_connected(depo.G)}")
dedicated = pd.read_csv(VERI_DIZINI / "Dedicated_Storage.csv", sep=";", encoding="utf-8-sig")
io, io_tablosu = depo.io_tahmin(dedicated)
print("Tahmin edilen I/O noktası:", io)
display(io_tablosu.head(6))"""))
    h.append(KOD("""# Toplama noktalarını çıkar ve mesafe matrisini kur (dalga 43175)
noktalar = erisim_noktalari(depo, kontrol["satirlar"])
display(noktalar)
D = depo.mesafe_matrisi([io] + list(noktalar["erisim"]))
print("Mesafe matrisi (m), ilk 5x5:")
display(pd.DataFrame(D).round(1).iloc[:5, :5])
# Kuş uçuşu ile karşılaştırma: kuş uçuşu gerçek yürümeyi olduğundan kısa gösterir
a, b = noktalar["erisim"].iloc[1], noktalar["erisim"].iloc[2]
print(f"{a} → {b}: yürüme {depo.mesafe(a, b):.1f} m, kuş uçuşu {depo.kus_ucusu(a, b):.1f} m")"""))

    # 5-6: rotalar
    h.append(MD("""## 5. Optimizasyon: TSP / CVRP (Gurobi) ve sezgiseller
**Adet > 27?** Toplam adet araba kapasitesini aşmıyorsa tek tur yeterlidir (TSP). Aşıyorsa dalga birden fazla tura bölünür (CVRP).

*TSP modeli:* $x_{ij}\\in\\{0,1\\}$ ($i<j$), $\\min \\sum_{i<j} d_{ij}x_{ij}$, derece kısıtı $\\sum_{j<i} x_{ji} + \\sum_{j>i} x_{ij} = 2$ (her $i \\in V$), alt tur kısıtı
$\\sum_{i,j\\in S,\\, i<j} x_{ij} \\le |S|-1$ ($S \\subset V$, $2 \\le |S| \\le |V|-1$) çözüm sırasında gerektikçe eklenir (lazy constraint). $S = V$ için kısıt yazılmaz, çünkü tam tur $|V|$ kenar kullanır.

*CVRP modeli:* yönlü $x_{ij}$, tur sayısı $K$ tam sayı, MTZ yük kısıtı $u_j \\ge u_i + q_j - Q(1-x_{ij})$ ($i,j \\ge 1$, $i \\ne j$), $q_i \\le u_i \\le Q$ ($i \\ge 1$; düğüm 0 I/O noktasıdır, yükü yoktur).

Gurobi çözüm bulamazsa ya da lisans sınırı aşılırsa en yakın komşu + 2-opt devreye girer.
**Referans rotalar:** kayıtlı WMS sırası ve S-shape. İkisi de aynı koridor grafında hesaplanır."""))
    h += modul_hucreleri("rotalar.py", "TSP, CVRP, 2-opt, WMS sırası, S-shape")
    h.append(KOD("""P = problem_kur(depo, io, noktalar, kapasite=27)
print(f"Toplam adet {P['toplam_adet']} → {'CVRP (çoklu tur)' if P['cvrp'] else 'TSP (tek tur)'}")
R = tum_yontemler(P, depo)
for k, r in R.items():
    print(f"{r['yontem']:28s} {r['mesafe']:7.1f} m  tur={len(r['turlar'])}  durum={r['durum']}  sıra={r['turlar']}")"""))
    h.append(MD("""**Doğrulama:** Gurobi'nin bulduğu rota gerçekten en kısa mı? Küçük örneklerde (en çok 7–8 durak) tüm olası sıralamaları
deneyen kaba kuvvet ile karşılaştırıyoruz. TSP için tüm permütasyonlar, CVRP için tüm permütasyonlar + en iyi bölme."""))
    h.append(KOD("""import itertools
rng = random.Random(1)
def uygun_mu(P_, r_):
    \"\"\"Her tur kapasiteye uyuyor mu, her durak tam bir kez ziyaret ediliyor mu?\"\"\"
    for t in r_["turlar"]:
        assert sum(P_["duraklar"][i]["adet"] for i in t) <= P_["kapasite"]
    assert sorted(i for t in r_["turlar"] for i in t) == list(range(1, len(P_["duraklar"])))
n_tsp = hata_tsp = n_cvrp = hata_cvrp = 0
for w in rng.sample(temiz, 40):
    pts = erisim_noktalari(depo, dalga_dogrula(veri, w)["satirlar"]).head(8)
    P1 = problem_kur(depo, io, pts, 27)
    if len(P1["duraklar"]) > 3:
        n_tsp += 1
        kaba = min(tur_mesafesi(list(p), P1["D"]) for p in itertools.permutations(range(1, len(P1["duraklar"]))))
        r1 = rota_coz(P1); uygun_mu(P1, r1)
        hata_tsp += abs(kaba - r1["mesafe"]) > 1e-6
    P2 = problem_kur(depo, io, pts.head(6), rng.choice([3, 5, 8]))
    if P2["cvrp"] and len(P2["duraklar"]) <= 9:
        n_cvrp += 1
        kaba2 = min(toplam_mesafe(bol_en_iyi(list(p), P2), P2["D"]) for p in itertools.permutations(range(1, len(P2["duraklar"]))))
        r2 = rota_coz(P2); uygun_mu(P2, r2)
        hata_cvrp += abs(kaba2 - r2["mesafe"]) > 1e-6
print(f"TSP: {n_tsp} örnek (en çok 8 durak), uyuşmazlık = {hata_tsp}   |   CVRP: {n_cvrp} örnek (en çok 8 durak parçası), uyuşmazlık = {hata_cvrp}")
print("Her çözümde kapasite ve 'her durak bir kez' kontrolü geçti.")"""))
    h += modul_hucreleri("cikti.py", "KPI, tablo, harita, liste, PDF")
    h.append(KOD("""tablo = karsilastirma_tablosu(R, P)
display(tablo)
fig, eksen = plt.subplots(1, 3, figsize=(15, 8))
for ax, y in zip(eksen, ["gurobi", "wms", "sshape"]):
    rota_haritasi(depo, P, R[y], baslik=f"Dalga 43175 · {YONTEM_ADI[y]}", ax=ax, s_shape_ara=R[y].get("ara_noktalar"))
plt.tight_layout(); plt.show()"""))
    h.append(KOD("""liste = toplama_listesi(P, R["gurobi"], kontrol["satirlar"], depo)
display(liste)
Path("ciktilar").mkdir(exist_ok=True)
liste.to_csv("ciktilar/toplama_listesi_43175.csv", index=False, encoding="utf-8-sig")
liste_pdf(liste, "ciktilar/toplama_listesi_43175.pdf", "Sıralı toplama listesi · Dalga 43175 · Gurobi (optimal)")
print("Kaydedildi: ciktilar/toplama_listesi_43175.csv ve .pdf")"""))
    h.append(KOD("""# Çoklu tur (CVRP) örneği: 28 adetlik dalga, 15 adetlik araba
satir_cvrp = dalga_dogrula(veri, 33746)["satirlar"]
P_c = problem_kur(depo, io, erisim_noktalari(depo, satir_cvrp), kapasite=15)
R_c = tum_yontemler(P_c, depo)
display(karsilastirma_tablosu(R_c, P_c))
rota_haritasi(depo, P_c, R_c["gurobi"], baslik="Dalga 33746 · Gurobi (CVRP), kapasite 15"); plt.show()"""))

    # 2 + 7: YZ
    h.append(MD("""## 2 ve 7. YZ adımları: isteği senaryoya çevir, sonucu açıkla, bilgi tabanı (RAG)
Dil modeli rotayı **bulmaz**. İki işi vardır: (1) planlamacının serbest metnini JSON şemasına uyan bir senaryoya çevirmek,
(2) hesaplanmış sayıları Türkçe bir rapora çevirmek. Rapordaki her sayı `sayi_kontrol` ile hesaplanan sonuçlarla karşılaştırılır;
eşleşmeyen sayı uyarı olarak gösterilir. Her adım işin zorluğuna uygun model kullanır (`GOREVLER`): senaryo ve soru için Haiku (effort low),
rapor için Sonnet (effort medium). Opus gerekmez, çünkü zor iş Gurobi'dedir. Açıklamalar `bilgi/` klasöründeki notlardan BM25 ile seçilen parçalara dayanır.
API anahtarı yoksa `kural_tabanli_senaryo` ve `sablon_rapor` aynı çıktıyı üretir."""))
    h += modul_hucreleri("yz.py", "LLM promptları, senaryo, rapor, RAG")
    h.append(KOD("""llm = LLM()     # varsayılan: Claude Code CLI (Pro aboneliği); yoksa yedek
bilgi = BilgiTabani("bilgi")
print(f"LLM modu: {llm.aciklama} · Bilgi tabanı: {len(bilgi.parcalar)} parça")
display(pd.DataFrame(GOREVLER).T.rename(columns={"cli": "model (CLI)", "api": "model (API)"}))
for istek in ["43175 no'lu dalgayı en kısa rotayla topla",
              "aynı dalgayı ABC yerleşimiyle ve 20 adetlik arabayla dene",
              "S-shape yöntemi nedir?",
              "yerleşim politikalarını 50 dalga ile karşılaştır, hangisi en iyi?"]:
    s, kaynak = senaryo_cikar(istek, llm)
    print(f"\\n» {istek}\\n  [{kaynak}] {json.dumps(s, ensure_ascii=False)}")"""))
    h.append(KOD("""senaryo, _ = senaryo_cikar("43175 no'lu dalgayı en kısa rotayla topla", llm)
oz = sonuc_ozeti(senaryo, R, P, tablo, "gurobi")
rapor, kaynaklar, rapor_kaynagi, supheli = rapor_yaz(oz, bilgi, llm)
display(Markdown(rapor))
print("Rapor kaynağı:", rapor_kaynagi, "| Kullanılan bilgi tabanı parçaları:", [k["kaynak"] for k in kaynaklar])
print("Sayı kontrolü — doğrulanamayan sayılar:", supheli or "yok")
# Sayı kontrolünün çalıştığını göster: uydurma bir sayı içeren metin
print("Test: ", sayi_kontrol("Rota 215,2 m, WMS 216,8 m, kazanç 999 m.", oz))"""))
    h.append(KOD("""cevap, parcalar, k = soru_cevapla("I/O noktası nasıl bulundu?", bilgi, llm)
display(Markdown(cevap))"""))

    # yerleşim kodu, asistan döngüsünde kullanıldığı için önce tanımlanır (deney bölüm 10'da)
    h.append(MD("""## Yerleşim politikaları kodu
Asistan bir dalgayı farklı bir yerleşimle de çözebilir (ör. "aynısını Hybrid yerleşimle yap"). Bu yüzden yerleşim kodu
asistandan önce tanımlanır. Tasarım deneyi ve sonuçları Bölüm 10'dadır."""))
    h += modul_hucreleri("yerlesim.py", "yerleşim politikaları ve tasarım deneyi")

    # 9 asistan
    h.append(MD("""## 9. Asistan döngüsü: Başla → istek → ... → Yeni senaryo?
`Asistan` sınıfı tüm akışı birleştirir. Eksik ya da tutarsız bilgi varsa soru sorar (şemadaki "Hayır, YZ eksik bilgiyi sorar" oku).
Sonraki istek önceki senaryoyu temel alır (şemadaki "Evet, YZ yeni senaryoyu kurar" oku)."""))
    h += modul_hucreleri("asistan.py", "akışın tamamı")
    h.append(KOD("""asistan = Asistan()
sohbet = ["rota çıkar",                                   # dalga yok → asistan sorar
          f"{sorunlu} dalgasını planla",                  # planda olmayan konum → asistan sorar
          "evet",                                         # planlamacı onaylar → çözüm
          "aynısını Hybrid yerleşimle yap",               # yeni senaryo, önceki senaryodan devam
          "araba kapasitesi 10 adet olsun"]               # yeni senaryo: kapasite değişti → CVRP
for mesaj in sohbet:
    y = asistan.istek(mesaj)
    print(f"PLANLAMACI: {mesaj}\\nASİSTAN [{y['tur']}]: {y['mesaj']}\\n")"""))
    h.append(KOD("""display(y["tablo"])
asistan.harita(y); plt.show()"""))

    # 10 tasarım
    h.append(MD("""## 10. Tasarım önerisi: hangi yerleşim ve hangi rota yöntemi?
Aynı dalgalar beş yerleşimle (mevcut + Random, Class-Based, Dedicated, Hybrid) ve dört yöntemle çözülür.
Bir yerleşimde aynı ürün + beden birden çok gözdeyse toplayıcı I/O'ya en yakın gözden alır. Beden yoksa aynı ürünün en yakın bedeni kullanılır.
Adil karşılaştırma için yalnızca her ürünü dört yerleşimin hepsinde 1-2. katta bulunan dalgalar kullanılır.
Tam deney `deney_calistir.py` ile 500 dalgada çalıştırıldı (tohum 11); sonuç `sonuclar/` klasöründedir. Aşağıda önce küçük bir canlı deney, sonra kayıtlı sonuç var."""))
    h.append(KOD("""t0 = time.time()
y_kucuk = asistan.tasarim({"kapasite": 27, "deney_dalga_sayisi": 20})
print(f"Canlı deney ({time.time() - t0:.1f} s): {y_kucuk['mesaj']}")
deney = pd.read_csv("sonuclar/tasarim_deneyi_500.csv")
y_tam = asistan.tasarim({"kapasite": 27}, onceden=deney)
display(Markdown("**500 dalga:** " + y_tam["mesaj"]))
display(y_tam["pivot"].rename(index=YERLESIMLER, columns=YONTEM_ADI).round(1))
print("Gurobi durumları:", deney[deney.yontem == "gurobi"]["durum"].value_counts().to_dict(),
      "| en büyük MIP gap:", deney["mip_gap"].max())
print("Tam beden eşleşme oranı:", deney.groupby("yerlesim")["tam_beden_orani"].mean().round(3).to_dict())"""))
    h.append(KOD("""g = deney[deney.yontem == "gurobi"].pivot(index="dalga", columns="yerlesim", values="mesafe_m")[list(YERLESIMLER)]
fig, ax = plt.subplots(figsize=(9, 4))
ax.boxplot([g[c] for c in g.columns], tick_labels=[YERLESIMLER[c].split(" (")[0] for c in g.columns], showfliers=False)
ax.set_ylabel("Dalga başına yürüme (m), Gurobi rotası"); ax.set_title("Yerleşim politikalarına göre rota uzunluğu (500 dalga)")
plt.show()"""))

    # toplu sonuç
    h.append(MD("""## Toplu sonuç: tüm temiz dalgalar, mevcut yerleşim
`deney_calistir.py` mevcut yerleşimdeki tüm temiz dalgaları beş yöntemle çözdü. Bu tablo raporun ana sonucudur."""))
    h.append(KOD("""tum = pd.read_csv("sonuclar/mevcut_tum_dalgalar.csv")
p = tum.pivot(index="dalga", columns="yontem", values="mesafe_m")
ozet_tablo = pd.DataFrame({
    "Ortalama (m)": p.mean(), "Medyan (m)": p.median(), "Toplam (km)": p.sum() / 1000,
    "Optimuma göre fark (%)": (p.sub(p["gurobi"], axis=0).div(p["gurobi"], axis=0) * 100).mean(),
}).rename(index=YONTEM_ADI).round(2)
display(ozet_tablo)
iy_wms = (p["wms"] - p["gurobi"]) / p["wms"] * 100
iy_ss = (p["sshape"] - p["gurobi"]) / p["sshape"] * 100
print(f"Dalga sayısı: {len(p):,} · CVRP gereken dalga: {int(tum[tum.yontem=='gurobi'].cvrp.sum())}")
print(f"Gurobi optimal çözülen: {(tum[tum.yontem=='gurobi'].durum=='optimal').mean():.1%} · ortalama çözüm süresi {tum[tum.yontem=='gurobi'].cozum_suresi_s.mean()*1000:.1f} ms")
print(f"WMS sırasına göre iyileşme: ortalama %{iy_wms.mean():.1f}, medyan %{iy_wms.median():.1f}; WMS sırası zaten optimal: %{(iy_wms < 0.05).mean()*100:.0f} dalga")
print(f"S-shape'e göre iyileşme: ortalama %{iy_ss.mean():.1f}")
print(f"Toplam yürüme: WMS {p['wms'].sum()/1000:,.0f} km → Gurobi {p['gurobi'].sum()/1000:,.0f} km (%{(1 - p['gurobi'].sum()/p['wms'].sum())*100:.1f} az)")
fig, ax = plt.subplots(figsize=(9, 3.5))
ax.hist(iy_wms, bins=60, color="#d9480f"); ax.set_xlabel("WMS sırasına göre iyileşme (%)"); ax.set_ylabel("dalga sayısı")
plt.show()"""))

    h.append(MD("""## Sınırlar ve varsayımlar
* **Referans mesafe tahminidir.** WMS sırası Picking_Wave dosyasındaki satır sırasıdır; gerçek yürüme izi veride yoktur.
* **I/O noktası** veriden çıkarıldı (CC-09, ρ = 0,89); veri setinde açıkça yazmıyor.
* **Ölçek** raf boyuna (3,66 m) dayanır; koordinat birimi veride yazmıyor.
* **Yerleşim deneyi** "en yakın stok" kuralını kullanır. Aynı SKU'nun daha çok kopyası olan yerleşimler (Hybrid: medyan 8 göz, Class-Based: 3, Dedicated: 1) bu kuraldan daha çok yararlanır.
  Yerleşim dosyalarındaki bedenler sentetiktir (4–16); beden yoksa en yakın beden kullanılır (Random'da satırların %9'u).
* **Kapasite** adet olarak tanımlıdır; ürün ağırlığı veride yoktur.
* Toplayıcı koridorda her iki yöne yürüyebilir; tıkanıklık ve dikey hareket modellenmez."""))

    # Ek A
    ek = ["## Ek A. Geliştirmede kullanılan promptlar",
          "Ders kuralı gereği aracı geliştirirken YZ aracına (Claude) verdiğimiz promptlar aşağıdadır. "
          "Her promptun altında sonucu ve aldığımız kararı yazdık.", ""]
    for i, (baslik, prompt, sonuc) in enumerate(GELISTIRME_PROMPTLARI, start=1):
        ek += [f"**A{i}. {baslik}**", "", f"> {prompt}", "", f"*Sonuç:* {sonuc}", ""]
    h.append(MD("\n".join(ek)))
    h.append(MD("## Ek B. Araçta kullanılan promptlar\nAşağıdaki promptlar asistan her çalıştığında LLM'e gönderilir (`rota/yz.py`)."))
    h.append(KOD("""for ad, metin in [("SENARYO_SISTEM", SENARYO_SISTEM), ("RAPOR_SISTEM", RAPOR_SISTEM), ("SORU_SISTEM", SORU_SISTEM)]:
    print(f"===== {ad} =====\\n{metin}")
print("===== SENARYO_SEMASI (JSON) =====")
print(json.dumps(SENARYO_SEMASI, ensure_ascii=False, indent=1))"""))
    h.append(MD("""## Kaynaklar
* de Assis, R. F. (2024). *Order Picking Dataset from a Warehouse of a Footwear Manufacturing Company* (v1). Mendeley Data. https://doi.org/10.17632/pf2w725pw3.1 (CC BY 4.0)
* de Assis, R. F. vd. (2025). Order picking dataset from a warehouse of a footwear manufacturing company. *Data in Brief*, 61, 111837. https://doi.org/10.1016/j.dib.2025.111837
* Gurobi Optimization (2026). *Gurobi Optimizer Reference Manual*. · Hagberg, Schult, Swart (2008). NetworkX. · Anthropic (2026). Claude API."""))
    nb = new_notebook(cells=h)
    nb.metadata["kernelspec"] = {"name": "end411-rota", "display_name": "END411 Rota (venv)", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    return nb


if __name__ == "__main__":
    nb = notebook()
    hedef = KOK / "Grup11_Rota_Asistani.ipynb"
    nbformat.write(nb, hedef)
    print(f"{hedef.name}: {len(nb.cells)} hücre")
    if "--calistir" in sys.argv:
        from nbclient import NotebookClient
        NotebookClient(nb, timeout=900, kernel_name="end411-rota", resources={"metadata": {"path": str(KOK)}}).execute()
        nbformat.write(nb, hedef)
        print("Çalıştırıldı ve çıktılarla kaydedildi.")
