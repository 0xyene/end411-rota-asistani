# -*- coding: utf-8 -*-
"""Bilimsel proje raporunu üretir: rapor/Grup11_END411_Rapor.pdf
Sayılar rapor/tablolar.json'dan (sekiller.py) ve notebook çıktılarından okunur; metne elle sayı yazılmaz.
İçindekiler sayfa numaraları iki geçişte bulunur (önce PDF basılır, başlıkların sayfası okunur, sonra yeniden basılır).
Çalıştırma: .venv/bin/python rapor/rapor_uret.py"""
import base64
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

import nbformat

KOK = Path(__file__).resolve().parent.parent
R = KOK / "rapor"
T = json.loads((R / "tablolar.json").read_text(encoding="utf-8"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
e = html.escape


def sayi(x, ond=1):
    """Türkçe sayı biçimi: 1.234,5"""
    if isinstance(x, (int,)) or (isinstance(x, float) and x.is_integer() and ond == 0):
        return f"{int(x):,}".replace(",", ".")
    s = f"{x:,.{ond}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def resim(ad):
    veri = base64.b64encode((R / "sekiller" / ad).read_bytes()).decode()
    return f"data:image/png;base64,{veri}"


def akis_resmi():
    return "data:image/png;base64," + base64.b64encode((KOK / "sema" / "akis_semasi_guncel.png").read_bytes()).decode()


# ------------------------------------------------------------ notebook'tan gerçek Claude raporu
def claude_raporu():
    nb = nbformat.read(KOK / "Grup11_Rota_Asistani.ipynb", 4)
    for c in nb.cells:
        if c.cell_type != "code":
            continue
        for o in c.get("outputs", []):
            md = o.get("data", {}).get("text/markdown", "") if o.get("output_type") == "display_data" else ""
            if "### Rota neden böyle" in md:
                return md
    return ""


def md_to_html(md):
    out, liste = [], False
    for satir in md.splitlines():
        satir = satir.strip()
        if not satir:
            if liste:
                out.append("</ul>"); liste = False
            continue
        if satir.startswith("### "):
            out.append(f"<p class='alt'><b>{e(satir[4:])}</b></p>")
        elif satir.startswith("- "):
            if not liste:
                out.append("<ul>"); liste = True
            out.append(f"<li>{e(satir[2:])}</li>")
        else:
            out.append(f"<p>{e(satir)}</p>")
    if liste:
        out.append("</ul>")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", "\n".join(out))


def tablo(baslik_no, baslik, sutunlar, satirlar, sag=()):
    th = "".join(f"<th{' class=r' if i in sag else ''}>{e(c)}</th>" for i, c in enumerate(sutunlar))
    tr = "".join("<tr>" + "".join(f"<td{' class=r' if i in sag else ''}>{v}</td>" for i, v in enumerate(s)) + "</tr>" for s in satirlar)
    return f"<p class='tbas'><b>Tablo {baslik_no}.</b> {e(baslik)}</p><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def sekil(no, src, baslik, genislik="100%"):
    return f"<figure><img src='{src}' style='width:{genislik}'><figcaption><b>Şekil {no}.</b> {e(baslik)}</figcaption></figure>"


V, TU = T["veri"], T["tum"]
Y = TU["yontem"]

BOLUMLER = [("1", "Projenin amacı ve kapsamı"), ("1.1", "Problem tanımı"), ("1.2", "Geliştirilen aracın amacı"),
            ("1.3", "Varsayımlar"), ("2", "Kısa literatür taraması"), ("3", "Veriler"), ("4", "Metot"),
            ("4.1", "Veri hazırlama ve doğrulama"), ("4.2", "Koridor grafı ve I/O noktası"),
            ("4.3", "Matematiksel modeller"), ("4.4", "Sezgiseller ve referans rotalar"),
            ("4.5", "Yapay zekânın kullanıldığı adımlar"), ("4.6", "Yerleşim politikası deneyi"),
            ("4.7", "Doğrulama"), ("5", "Akış şeması"), ("6", "Çıktılar ve bulgular"),
            ("6.1", "Tek dalga örneği"), ("6.2", "Çoklu tur örneği"), ("6.3", "Tüm dalgalarda sonuç"),
            ("6.4", "Tasarım önerisi"), ("6.5", "Asistanın ürettiği rapor ve demo"), ("6.6", "Değerlendirme ve sınırlar"),
            ("7", "Sonuç"), ("", "Kaynaklar")]


def baslik(no, ad):
    seviye = "h3" if "." in no else "h2"
    kimlik = "b" + (no.replace(".", "_") or "kaynak")
    return f"<{seviye} id='{kimlik}'>{(no + ' ') if no else ''}{e(ad)}</{seviye}>"


def dogrulama_sayilari():
    """Notebook'taki kaba kuvvet testinin çıktısını okur: (TSP örnek, TSP uyuşmazlık, CVRP örnek, CVRP uyuşmazlık)."""
    nb = nbformat.read(KOK / "Grup11_Rota_Asistani.ipynb", 4)
    for c in nb.cells:
        for o in c.get("outputs", []) if c.cell_type == "code" else []:
            t = o.get("text", "") if o.get("output_type") == "stream" else ""
            m = re.search(r"TSP: (\d+) örnek.*?uyuşmazlık = (\d+).*?CVRP: (\d+) örnek.*?uyuşmazlık = (\d+)", t)
            if m:
                return tuple(int(x) for x in m.groups())
    raise RuntimeError("Notebook'ta doğrulama çıktısı bulunamadı")


def sayi_kontrol_sonucu():
    """Notebook'taki Claude raporu için sayı kontrolü çıktısını okur ('yok' ya da sayı listesi)."""
    nb = nbformat.read(KOK / "Grup11_Rota_Asistani.ipynb", 4)
    for c in nb.cells:
        for o in c.get("outputs", []) if c.cell_type == "code" else []:
            t = o.get("text", "") if o.get("output_type") == "stream" else ""
            m = re.search(r"Sayı kontrolü — doğrulanamayan sayılar: (.+)", t)
            if m:
                return m.group(1).strip()
    return "?"


def govde():
    h = []
    dv = dogrulama_sayilari()
    # ---------------- 1
    h.append(baslik("1", "Projenin amacı ve kapsamı"))
    h.append(baslik("1.1", "Problem tanımı"))
    h.append("""<p>Bir depoda toplayıcı, siparişteki ürünleri raflardan alır. Bu işe sipariş toplama denir.
    Elle sipariş toplama, depo işlemlerinin en çok işçilik isteyen bölümüdür. Toplayıcının zamanının büyük bölümü gözler arasında yürümekle geçer (de Koster vd., 2007).
    Bu nedenle daha kısa bir toplama rotası, işçilik süresini doğrudan azaltır.</p>
    <p>Bu projede gerçek bir depo verisi kullanıyoruz. Depo, Kanada'daki bir ayakkabı üreticisine aittir (de Assis, 2024).
    Toplayıcı, bir <i>toplama dalgasındaki</i> ürünleri bir arabayla toplar. Araba en çok 27 adet alır.
    Problem iki sorudan oluşur. Birinci soru: toplayıcı gözleri hangi sırayla ziyaret ederse toplam yürüme en kısa olur?
    İkinci soru: dalga arabaya sığmazsa, dalgayı kaç tura ve nasıl bölmeliyiz?</p>""")
    h.append(baslik("1.2", "Geliştirilen aracın amacı"))
    h.append("""<p>Bu projede depo planlamacısı için bir yapay zekâ (YZ) asistanı geliştirdik. Planlamacı isteğini Türkçe yazar.
    Örnek istek: "43175 no'lu dalgayı en kısa rotayla topla". Asistan isteği bir senaryoya çevirir. Sonra veriyi denetler ve en kısa rotayı hesaplar.
    Asistan bu rotayı iki referans rotayla karşılaştırır: depodaki mevcut sıra ve S-shape yöntemi. Son olarak sonucu Türkçe açıklar.
    Şekil 1 (Bölüm 5) aracın akış şemasını gösterir.</p>
    <p>Aracın dört çıktısı vardır: sıralı toplama listesi (CSV ve PDF), rota haritası, karşılaştırma tablosu ve tasarım önerisi.
    Tasarım önerisi için araç dört yerleşim politikasını aynı dalgalarla dener. Sonra bu depo için en iyi yerleşimi ve rota yöntemini önerir.</p>
    <p>Rotayı dil modeli bulmaz. Rotayı Gurobi ile kurulan bir karma tam sayılı doğrusal program (MILP) bulur.
    Gurobi, bulduğu rotanın en kısa rota olduğunu da kanıtlar. Dil modeli yalnızca iki iş yapar: serbest metni yapıya çevirir ve hesaplanan sayıları açıklar.</p>""")
    h.append(baslik("1.3", "Varsayımlar"))
    h.append("""<ul>
    <li><b>Ölçek:</b> Veri setinin README dosyası koordinatların metre olduğunu yazar. Bu ölçekle depo yaklaşık 600 m × 1.440 m olur ve z değeri kat numarasıdır.
    Bu yüzden ölçeği raf boyundan hesapladık. Ardışık iki kolon arası x farkı 50 birimdir. Raf boyu 3,66 m'dir (de Assis vd., 2025). Bu nedenle 1 birim = 0,0732 m.</li>
    <li><b>I/O noktası:</b> Veri seti, giriş/çıkış (I/O) noktasının yerini vermez. Bu noktayı Dedicated yerleşim dosyasından çıkardık (Bölüm 4.2).</li>
    <li><b>Toplama katları:</b> Toplayıcı yalnızca 1. ve 2. katlardan elle toplar. Forklift 3. ve 4. katları ikmal eder (de Assis vd., 2025).</li>
    <li><b>Kapasite:</b> Veri setinde ürün ağırlığı yoktur. Bu yüzden araba kapasitesini adet olarak tanımladık. Varsayılan kapasite 27 adettir.</li>
    <li><b>Süre:</b> Tahmini süre = yürüme mesafesi / yürüme hızı + adet × adet başına toplama süresi. Varsayılan değerler 1,0 m/s ve 10 s'dir.</li>
    <li><b>Referans mesafe:</b> Veri setinde gerçek yürüme izi yoktur. Bu yüzden WMS referans mesafesini kayıtlı toplama sırasından aynı grafta hesapladık.</li>
    <li>Toplayıcı bir koridorda iki yöne de yürüyebilir. Model tıkanıklığı ve dikey hareketi içermez.</li></ul>""")

    # ---------------- 2
    h.append(baslik("2", "Kısa literatür taraması"))
    h.append("""<p><b>Toplama rotası.</b> de Koster vd. (2007) sipariş toplama kararlarını dört gruba ayırır: yerleşim, bölgeleme, gruplama ve rota.
    Ratliff ve Rosenthal (1983), tek bloklu dikdörtgen bir depoda en kısa rotayı dinamik programlama ile bulur.
    Depoda birden çok ara koridor varsa problem zorlaşır. Roodbergen ve de Koster (2001) bu durum için sezgiselleri ve optimal yöntemi karşılaştırır.</p>
    <p><b>Basit rota kuralları.</b> Depolar sık olarak basit kurallar kullanır: S-shape, return, midpoint ve largest gap.
    Hall (1993) bu kuralların beklenen yürüme mesafesini yaklaşık olarak hesaplar. Petersen (1997) bu kuralları benzetimle karşılaştırır.
    Bu çalışmada optimal rota kurallardan daha kısadır. Petersen ve Aase (2004) yerleşim politikası ile rotanın birlikte değerlendirilmesini önerir.
    Bu çalışmaya göre sınıf tabanlı yerleşim yürüme mesafesini azaltır.</p>
    <p><b>Kesin modeller ve sezgiseller.</b> Bir dalganın rotası bir gezgin satıcı problemidir (TSP). Dantzig, Fulkerson ve Johnson (1954) alt tur eleme kısıtlarını (DFJ) tanımlar.
    Miller, Tucker ve Zemlin (1960) daha küçük bir model önerir (MTZ). Araba kapasitesi eklenirse problem kapasiteli araç rotalama problemi (CVRP) olur (Toth ve Vigo, 2014).
    Büyük örnekler için iki sezgisel yaygındır: 2-opt yerel araması (Croes, 1958) ve bir dev turu turlara bölen "split" yöntemi (Prins, 2004).
    Koridor ağındaki en kısa yolu Dijkstra (1959) algoritması bulur.</p>
    <p><b>Veri seti.</b> de Assis vd. (2024) aynı depo için genetik algoritma ile rota optimizasyonu yapar.
    Veri seti makalesi (de Assis vd., 2025) depo yerleşimini, dosyaları ve dört yerleşim politikasını açıklar.</p>
    <p><b>YZ asistanları.</b> Büyük dil modelleri (LLM) doğal dildeki bir isteği yapılandırılmış girdiye çevirebilir. Ancak bir LLM sayı uydurabilir.
    Erişimle güçlendirilmiş üretim (RAG), modelin cevabını dış bir bilgi kaynağına bağlar (Lewis vd., 2020).
    Bu projede RAG yaklaşımını küçük bir bilgi tabanı ve BM25 araması (Robertson ve Zaragoza, 2009) ile uyguladık.</p>""")

    # ---------------- 3
    h.append(baslik("3", "Veriler"))
    h.append("""<p>Ana veri kaynağı açık bir veri setidir (de Assis, 2024, CC BY 4.0). Veri seti, gerçek bir deponun depo yönetim sistemi (WMS) kayıtlarından gelir.
    Kayıtlar Ocak–Ekim 2023 dönemini kapsar. Kayıtlar anonimdir. Veri gerçektir. Yalnızca dört yerleşim dosyası sentetik senaryodur.
    Tablo 1 dosyaları ve araçtaki kullanımlarını verir. Tablodaki sayıları ham veriden saydık.</p>""")
    h.append(tablo(1, "Veri dosyaları ve araçtaki kullanımı",
        ["Veri türü", "Dosya", "İçerik", "Kullanım"],
        [["Sipariş ve dalga kayıtları", "Customer_Order.csv<br>Picking_Wave.csv",
          f"{sayi(V['siparis_satiri'])} sipariş satırı ({sayi(V['siparis'])} sipariş, {sayi(V['musteri'])} müşteri); "
          f"{sayi(V['toplama_satiri'])} toplama satırı, her satır 1 adet ({sayi(V['dalga'])} dalga, {V['operator']} operatör)",
          "Ziyaret edilecek gözler; mevcut toplama sırası"],
         ["Depo geometrisi", "Storage_Location.csv<br>Support_Points_Navigation.csv",
          f"{sayi(V['raf_gozu'])} raf gözü (x, y, z); 3 ara koridor üzerinde 44 yol noktası", "Koridor grafı"],
         ["Ürün ve stok yerleşimi", "Product.csv<br>4 × *_Storage.csv",
          f"{V['urun']} ürün ve ABC sınıfı (44 A, 70 B, 94 C); Random, Class-Based, Dedicated, Hybrid", "Yerleşim deneyi"],
         ["Operasyon parametreleri", "Kullanıcı / varsayım", "Kapasite 27 adet, 1,0 m/s, 10 s/adet", "Kapasite kısıtı, süre"]]))
    h.append("<p>Ham veride modelden önce düzeltilmesi gereken sorunlar vardır. Tablo 2 bu sorunları ve çözümleri verir.</p>")
    h.append(tablo(2, "Ham veride bulunan sorunlar ve çözümleri",
        ["Sorun", "Etki", "Çözüm"],
        [["Noktalı virgül ayırıcı, alanlarda fazladan boşluk", "Tüm dosyalar", "Araç okurken boşlukları siler"],
         ["Konum kodu tek alanda (ör. H-06-13)", "Tüm konumlar", "Araç kodu koridor, kolon, kat ve göz olarak ayırır"],
         ["Ondalığı düşmüş beden (105 = 10,5)", f"{sayi(V['beden_ondalik_siparis'])} sipariş satırı", "Araç 35–125 arası değerleri 10'a böler"],
         ["Milimetre cinsinden beden (200 ve üstü)", f"{sayi(V['beden_mm_siparis'])} sipariş satırı, {sayi(V['beden_mm_dalga'])} toplama satırı",
          "Araç bu değerleri 'mm' olarak işaretler"],
         ["Raf gözü olmayan konum kodu (RC-01, C-102, EX-01, ZN-COR)", f"{sayi(V['gecersiz_konum_satiri'])} toplama satırı",
          "Koordinat yoktur. Asistan kullanıcıya sorar ve onay alırsa bu satırları rotadan çıkarır"],
         ["Yol noktası dosyası tek satırda", "44 nokta", "Araç dosyayı düzenli ifadeyle ayırır"],
         ["3. ve 4. kattaki gözler", "Forklift bölgesi", "Araç bu gözleri toplama ağına almaz"]]))
    h.append(f"""<p>Tüm satırları temiz olan {sayi(T['temiz_dalga'])} dalga vardır. Toplu deneylerde bu dalgaları kullandık.
    Temiz bir dalgada ortalama {sayi(TU['durak_ort'])}, en çok {TU['durak_max']} erişim noktası (durak) vardır.
    {TU['cvrp']} temiz dalga 27 adedi aşar. Bu dalgalar çoklu tur gerektirir.</p>""")

    # ---------------- 4
    h.append(baslik("4", "Metot"))
    h.append("""<p>Aracı Python ile yazdık. Kullandığımız kütüphaneler: pandas (veri), NetworkX (graf; Hagberg vd., 2008), gurobipy (MILP; Gurobi Optimization, 2026),
    matplotlib ve reportlab (çıktılar), Streamlit (demo arayüzü). Kodun tamamı ve çıktıları notebook dosyasındadır.</p>""")
    h.append(baslik("4.1", "Veri hazırlama ve doğrulama"))
    h.append("""<p>Araç dosyaları okur, temizler ve birbirine bağlar. Her dalga satırına raf gözünün koordinatını ekler.
    Her istekte araç "Tutarlı mı?" kararını verir. Bu karar üç soruya bakar: dalga var mı, her satırın planda bir gözü var mı, göz 1. veya 2. katta mı?
    Bir tutarsızlık varsa asistan kullanıcıya sorar. Kullanıcı onay verirse asistan sorunlu satırları rotadan çıkarır.</p>""")
    h.append(baslik("4.2", "Koridor grafı ve I/O noktası"))
    io = T["io"]
    h.append(f"""<p>Depo yapısını veriden çıkardık. Toplama koridorları yataydır. Üç dikey ara koridor vardır: sol (x=66), orta (x=403) ve sağ (x=686).
    Toplayıcı her raf gözünü, gözün baktığı koridorun orta çizgisindeki bir noktadan toplar. Bu noktaya <i>erişim noktası</i> diyoruz.
    NetworkX grafının kenarları yalnızca koridorlar boyuncadır. Toplayıcı rafların içinden geçemez (Şekil 2).
    Graf 500 düğüm ve 524 kenardan oluşur ve bağlıdır. İki nokta arasındaki mesafe, Dijkstra algoritmasının bulduğu en kısa yürüme yoludur.</p>
    <p>Veri seti I/O noktasının yerini vermez. Dedicated yerleşim, en çok talep gören ürünü I/O noktasına en yakın göze koyar.
    Bu yüzden 44 yol noktasının her birini I/O adayı olarak test ettik. Her aday için iki dizi arasındaki Spearman korelasyonunu hesapladık:
    dosyadaki sıra ve adaydan yürüme mesafesi (Tablo 3). En yüksek değer {io[0]['etiket']} noktasındadır (ρ = {sayi(io[0]['spearman'], 2)}).
    Ara teslimde I/O noktası bir varsayımdı. Final sürümde bu nokta veriye dayanır.</p>""")
    h.append(tablo(3, "I/O noktası tahmini: en yüksek korelasyonlu beş aday",
        ["Aday", "Koordinat", "Spearman ρ"], [[r["etiket"], r["nokta"], sayi(r["spearman"], 3)] for r in io], sag=(2,)))
    h.append(sekil(2, resim("sekil2_depo_grafi.png"), "Depo planı, koridor grafı (mavi), yol noktaları ve veriden çıkarılan I/O noktası", "46%"))
    h.append(baslik("4.3", "Matematiksel modeller"))
    h.append("""<p><b>Tek tur (TSP).</b> Toplam adet kapasiteyi aşmazsa toplayıcı dalgayı tek turda toplar. Düğüm 0 I/O noktasıdır. Diğer düğümler erişim noktalarıdır.
    Model simetriktir:</p>
    <p class='denklem'>min Σ<sub>i&lt;j</sub> d<sub>ij</sub> x<sub>ij</sub> &nbsp; öyle ki<br>
    Σ<sub>j&lt;i</sub> x<sub>ji</sub> + Σ<sub>j&gt;i</sub> x<sub>ij</sub> = 2 &nbsp; (her i ∈ V)<br>
    Σ<sub>i,j∈S, i&lt;j</sub> x<sub>ij</sub> ≤ |S| − 1 &nbsp; (her S ⊂ V, 2 ≤ |S| ≤ |V| − 1)<br>
    x<sub>ij</sub> ∈ {0,1} &nbsp; (i &lt; j)</p>
    <p>V, I/O noktası ve erişim noktalarından oluşan düğüm kümesidir. x<sub>ij</sub> yalnızca i &lt; j için tanımlıdır.
    x<sub>ij</sub> = 1 ise toplayıcı i ile j arasında doğrudan yürür. S = V için kısıt yazılmaz, çünkü tam tur |V| kenar kullanır. Alt tur kısıtlarının (DFJ) sayısı üstel olarak artar. Bu yüzden model bu kısıtları başta içermez.
    Gurobi bir tam sayılı çözüm bulunca bir geri çağırma fonksiyonu alt turları arar. Fonksiyon, ihlal edilen kısıtı o an modele ekler (lazy constraint).
    Model, 2-opt turunu başlangıç çözümü olarak alır.
    Gurobi, optimallik açığı (MIP gap) %0,01'in altına inince çözümü optimal kabul eder. Tüm çalıştırmalarda en büyük açık 3·10<sup>−8</sup> oldu.</p>
    <p><b>Çoklu tur (CVRP).</b> Toplam adet kapasiteyi aşarsa araç yönlü bir model kullanır. K tur sayısıdır. q<sub>i</sub>, i noktasındaki adettir.
    u<sub>i</sub>, i noktasından sonra arabadaki yüktür:</p>
    <p class='denklem'>min Σ d<sub>ij</sub> x<sub>ij</sub> &nbsp; öyle ki &nbsp; her i≥1 için bir giriş ve bir çıkış, &nbsp; Σ<sub>j</sub> x<sub>0j</sub> = Σ<sub>j</sub> x<sub>j0</sub> = K, &nbsp;
    K ≥ ⌈Σq / Q⌉,<br>u<sub>j</sub> ≥ u<sub>i</sub> + q<sub>j</sub> − Q(1 − x<sub>ij</sub>) &nbsp; (i, j ≥ 1, i ≠ j), &nbsp; q<sub>i</sub> ≤ u<sub>i</sub> ≤ Q &nbsp; (i ≥ 1)</p>
    <p>MTZ yük kısıtı iki iş yapar: kapasiteyi korur ve I/O noktasına uğramayan döngüleri engeller. Bir noktadaki adet kapasiteyi aşarsa araç noktayı parçalara böler.
    Her parça kapasiteyi aşmaz. Gurobi bir çözüm bulamazsa ya da ücretsiz lisansın boyut sınırı aşılırsa araç bir sezgisele geçer.</p>""")
    h.append(baslik("4.4", "Sezgiseller ve referans rotalar"))
    h.append("""<ul><li><b>En yakın komşu:</b> Her adımda en yakın ziyaret edilmemiş noktaya gider.</li>
    <li><b>2-opt:</b> Turdaki iki kenarı söker ve ters bağlar. Tur kısalırsa değişikliği tutar. Çoklu turda araç dev turu Prins (2004) yöntemiyle turlara böler.</li>
    <li><b>WMS sırası (mevcut uygulama):</b> Picking_Wave dosyasındaki satır sırasıdır. Araba dolunca toplayıcı I/O noktasına döner.</li>
    <li><b>S-shape:</b> Toplayıcı, toplama olan her koridoru baştan sona yürür. Önce sol bloğu alttan üste, sonra sağ bloğu üstten alta gezer.
    Bloğun son koridorunda geri dönmek daha kısaysa geri döner.</li></ul>
    <p>Araç tüm yöntemleri aynı koridor grafında hesaplar. Bu yüzden karşılaştırma adildir.</p>""")
    h.append(baslik("4.5", "Yapay zekânın kullanıldığı adımlar"))
    h.append("""<p>Akışta YZ üç adımda çalışır (Tablo 4). Her adımın modelini işin zorluğuna göre seçtik. En zor iş (en kısa rota) Gurobi'dedir.
    Bu yüzden en büyük dil modeline gerek yoktur. Araç Claude'a Claude Code komut satırı (<code>claude -p</code>) ile erişir (Anthropic, 2026).
    Ücretli API isteğe bağlı bir seçenektir. Araç Claude'a erişemezse kural tabanlı yedek fonksiyonlar aynı adımları yapar. Rota hesabı değişmez.</p>""")
    h.append(tablo(4, "YZ adımları, kullanılan model ve güvenlik önlemleri",
        ["Adım (akış şeması)", "Model / effort", "Girdi → çıktı", "Güvenlik önlemi"],
        [["İsteği senaryoya çevir", "Claude Haiku / low", "Türkçe istek (+ önceki senaryo) → JSON senaryo",
          "Cevap bir JSON şemasına uymak zorundadır. Dalga numarası yoksa asistan soru sorar"],
         ["Sonucu açıkla", "Claude Sonnet / medium", "Hesaplanan sayılar + 3 bilgi parçası → Türkçe rapor",
          "Araç rapordaki sayıları hesaplanan sayılarla karşılaştırır (sayı kontrolü)"],
         ["Bilgi sorusu (RAG)", "Claude Haiku / low", "Soru + BM25 ile seçilen 3 parça → kaynaklı cevap",
          "Model yalnızca verilen parçaları kullanır ve kaynak adını yazar"]]))
    h.append("""<p>Bilgi tabanı beş kısa nottan oluşur: veri seti, yerleşim politikaları, rota yöntemleri, varsayımlar ve KPI tanımları.
    Araç notları başlıklara göre parçalara böler ve BM25 puanıyla arar.
    Sayı kontrolü, rapordaki her sayıyı yazıldığı basamağa yuvarlar ve hesaplanan değerlerle karşılaştırır. Eşleşmeyen bir sayı varsa arayüz bir uyarı gösterir.</p>""")
    h.append(baslik("4.6", "Yerleşim politikası deneyi"))
    h.append(f"""<p>Dört yerleşim dosyası, her raf gözünde hangi ürünün durduğunu verir. Araç bir dalgayı başka bir yerleşimle toplamak için her ürün + bedeni bir göze bağlar.
    Bu göz, ürünü tutan ve I/O noktasına en yakın 1. veya 2. kat gözüdür ("en yakın stok" kuralı). Beden yerleşimde yoksa araç aynı ürünün en yakın bedenini kullanır.
    Adil bir karşılaştırma için yalnızca bir koşulu sağlayan dalgaları kullandık: dalgadaki her ürün dört yerleşimin hepsinde bulunmalıdır.
    Bu koşulla her yerleşimde aynı adet toplanır. Koşulu sağlayan dalgalardan {T['yerlesim_dalga']} tanesini rastgele seçtik (tohum 11).
    Araç bu dalgaları beş yerleşim ve dört yöntemle çözdü.</p>
    <p>İlk denemede ürünleri yalnızca ürün koduyla eşleştirdik. Bu denemede Class-Based yerleşim yaklaşık %85 kazanç gösterdi. Bu sonuç gerçekçi değildi.
    Nedeni şudur: Random ve Class-Based yerleşimde bir ürün medyan 45 gözde, Hybrid yerleşimde medyan 104 gözde durur.
    Bu yüzden en yakın göz her zaman I/O noktasının yanındaydı. Eşleşmeyi ürün + beden düzeyine çektik. Bu değişiklik yanlılığı giderdi.</p>""")
    h.append(baslik("4.7", "Doğrulama"))
    h.append(f"""<p>Gurobi'nin bulduğu rotanın en kısa rota olduğunu bağımsız bir yöntemle test ettik. Bu yöntem, küçük örneklerde tüm olası sıraları dener (kaba kuvvet).
    Notebook'taki test {dv[0]} TSP örneği (en çok 8 durak) ve {dv[2]} CVRP örneği kullanır. Gurobi tüm örneklerde kaba kuvvetle aynı mesafeyi buldu
    (TSP uyuşmazlığı: {dv[1]}, CVRP uyuşmazlığı: {dv[3]}). Test, her çözümde iki koşulu da denetler: her tur kapasiteye uyar ve her durak tam bir kez ziyaret edilir.
    Ayrıca bağımsız bir inceleme kodu, sayıları ve demoyu denetledi. İnceleme ek kaba kuvvet testleri de çalıştırdı. Bulunan hataları düzelttik.</p>""")

    # ---------------- 5
    h.append(baslik("5", "Akış şeması"))
    h.append("""<p>Şekil 1 aracın güncel akış şemasını gösterir. Ara teslimdeki yapı aynıdır: dört bant ve tüm karar noktaları korunur. Dört kutu değişti:</p>
    <ol><li>Senaryo adımı Claude Haiku ve bir JSON şeması kullanır.</li>
    <li>Koridor ağı adımı, veriden çıkarılan I/O noktasını kullanır.</li>
    <li>Açıklama adımı Claude Sonnet, bilgi tabanı (RAG) ve sayı kontrolü kullanır.</li>
    <li>Karşılaştırma tablosu 2-opt sonucunu, tasarım önerisi bulunan sonucu gösterir.</li></ol>
    <p>Kesikli turuncu oklar YZ geri bildirimidir. Veri tutarsızsa asistan eksik bilgiyi sorar. Planlamacı yeni bir senaryo isterse asistan önceki senaryodan devam eder.</p>""")
    h.append(sekil(1, akis_resmi(), "Aracın güncel akış şeması"))

    # ---------------- 6
    h.append(baslik("6", "Çıktılar ve bulgular"))
    h.append(baslik("6.1", "Tek dalga örneği"))
    d = T["dalga43175"]; dz = T["dalga43175_ozet"]
    h.append(f"""<p>Dalga 43175'te {dz['adet']} adet ve {dz['durak']} durak vardır. Bir tur yeterlidir. Tablo 5 beş yöntemi karşılaştırır. Şekil 3 üç rotayı gösterir.
    Gurobi rotası optimaldir (MIP gap 0). Bu dalgada WMS sırası optimuma çok yakındır. S-shape rotası açıkça daha uzundur.</p>""")
    h.append(tablo(5, "Dalga 43175 için yöntemlerin karşılaştırması",
        ["Yöntem", "Mesafe (m)", "Süre (dk)", "Tur", "Durum", "WMS'e göre (%)", "S-shape'e göre (%)"],
        [[r["Yöntem"], sayi(r["Mesafe (m)"]), sayi(r["Süre (dk)"]), r["Tur"], r["Durum"], sayi(r["WMS'e göre iyileşme (%)"]),
          sayi(r["S-shape'e göre iyileşme (%)"])] for r in d], sag=(1, 2, 3, 5, 6)))
    h.append(sekil(3, resim("sekil3_dalga43175.png"), "Dalga 43175: Gurobi, WMS sırası ve S-shape rotaları (numara: ziyaret sırası, yıldız: I/O noktası)"))
    h.append(baslik("6.2", "Çoklu tur örneği"))
    c = T["cvrp33746"]
    h.append(f"""<p>Dalga 33746'da {c['adet']} adet ve {c['durak']} durak vardır. Kapasiteyi 15 adet aldık. Gurobi CVRP modeli dalgayı {c['gurobi'][1]} tura böler.
    Toplam mesafe {sayi(c['gurobi'][0])} m'dir ve çözüm optimaldir. WMS sırası araba dolunca I/O noktasına döner. Bu sıra {c['wms'][1]} turda {sayi(c['wms'][0])} m yürür (Şekil 4).
    Optimal çözüm daha çok tur kullanır. Ancak her tur birbirine yakın gözleri toplar. Bu yüzden toplam mesafe daha kısadır.</p>""")
    h.append(sekil(4, resim("sekil4_cvrp33746.png"), "Dalga 33746, kapasite 15: Gurobi CVRP rotası ve WMS sırası", "85%"))
    h.append(baslik("6.3", "Tüm dalgalarda sonuç"))
    h.append(f"""<p>Araç, mevcut yerleşimdeki {sayi(TU['dalga'])} temiz dalganın hepsini beş yöntemle çözdü (Tablo 6). Gurobi dalgaların %{sayi(TU['optimal_oran']*100,0)}'ünü optimal çözdü.
    Ortalama çözüm süresi {sayi(TU['ort_ms'])} ms, en uzun süre {sayi(TU['max_s'],1)} s'dir. Bu yüzden bu veri boyutunda sezgisele gerek yoktur.</p>""")
    h.append(tablo(6, f"Tüm temiz dalgalarda yöntemlerin performansı ({sayi(TU['dalga'])} dalga, mevcut yerleşim)",
        ["Yöntem", "Ortalama (m)", "Medyan (m)", "Toplam (km)", "Optimuma göre fark (%)"],
        [[k, sayi(v["ort"]), sayi(v["medyan"]), sayi(v["toplam_km"], 0), sayi(v["fark_opt"], 2)] for k, v in Y.items()], sag=(1, 2, 3, 4)))
    h.append(f"""<p>Gurobi rotası WMS sırasından ortalama %{sayi(TU['iy_wms_ort'])} (medyan %{sayi(TU['iy_wms_med'])}) kısadır. S-shape rotasından ortalama %{sayi(TU['iy_ss_ort'])} kısadır.
    Temiz dalgalarda toplam yürüme {sayi(Y['WMS sırası (mevcut)']['toplam_km'],0)} km'den {sayi(Y['Gurobi (optimal)']['toplam_km'],0)} km'ye iner (%{sayi(TU['toplam_azalma'])} azalma).
    1 m/s yürüme hızında bu fark yaklaşık {sayi(TU['saat'],0)} saattir.</p>
    <p>Kazanç dalgadan dalgaya çok değişir (Şekil 5). Dalgaların %{sayi(TU['wms_optimal_oran'],0)}'inde WMS sırası zaten optimaldir.
    Dalgaların %{sayi(TU['iy_wms_10_ustu'],0)}'inde kazanç %10'dan büyüktür. En büyük kazanç %{sayi(TU['iy_wms_max'])}'dur.
    Bu sonuç, WMS listesinin rastgele olmadığını gösterir. Liste büyük olasılıkla konuma göre sıralıdır. Kazanç en çok uzun ve dağınık dalgalarda ortaya çıkar.
    2-opt sezgiseli optimumdan ortalama %{sayi(Y['En yakın komşu + 2-opt']['fark_opt'],2)}, en yakın komşu sezgiseli %{sayi(Y['En yakın komşu']['fark_opt'],2)} uzaktır.</p>""")
    h.append(sekil(5, resim("sekil5_iyilesme_dagilimi.png"), "Gurobi rotasının WMS sırasına (sol) ve S-shape rotasına (sağ) göre iyileşme dağılımı"))
    h.append(baslik("6.4", "Tasarım önerisi"))
    yer = T["yerlesim"]; es = T["yerlesim_eslesme"]
    oran = round(T["hybrid_vs_bugun"] / max(1e-9, (1 - yer['Mevcut (WMS kayıtları)']['Gurobi (optimal)'] / yer['Mevcut (WMS kayıtları)']['WMS sırası (mevcut)']) * 100), 1)
    h.append(f"""<p>Tablo 7, {T['yerlesim_dalga']} dalgada her yerleşim ve yöntem için ortalama mesafeyi verir. Gurobi çözümlerinin hepsi optimaldir.
    En kısa ortalama rotayı <b>Hybrid yerleşim + Gurobi rotası</b> verir: dalga başına {sayi(yer['Hybrid (karma)']['Gurobi (optimal)'])} m.
    Bugünkü uygulama (mevcut yerleşim + WMS sırası) dalga başına {sayi(yer['Mevcut (WMS kayıtları)']['WMS sırası (mevcut)'])} m yürür. Azalma %{sayi(T['hybrid_vs_bugun'])}'dir.</p>
    <p>Yalnızca rotayı optimize etmek de kazanç sağlar: mevcut yerleşimde Gurobi rotası {sayi(yer['Mevcut (WMS kayıtları)']['Gurobi (optimal)'])} m'dir.
    Yerleşimi de değiştirmek bu kazancı yaklaşık {sayi(oran)} katına çıkarır. Class-Based yerleşim ikinci sıradadır.
    Random ve Dedicated yerleşim bu depoda mevcut yerleşimden daha kötüdür (Şekil 6).</p>""")
    h.append(tablo(7, f"Yerleşim politikası ve rota yöntemine göre dalga başına ortalama mesafe (m, {T['yerlesim_dalga']} dalga)",
        ["Yerleşim", "Gurobi", "2-opt", "S-shape", "WMS sırası", "Tam beden eşleşmesi (%)"],
        [[k, sayi(v["Gurobi (optimal)"]), sayi(v["En yakın komşu + 2-opt"]), sayi(v["S-shape"]), sayi(v["WMS sırası (mevcut)"]), sayi(es[k])]
         for k, v in yer.items()], sag=(1, 2, 3, 4, 5)))
    h.append(sekil(6, resim("sekil6_yerlesim.png"), "Yerleşim politikasına göre dalga başına yürüme mesafesi (Gurobi rotası, 500 dalga)", "88%"))
    h.append(baslik("6.5", "Asistanın ürettiği rapor ve demo"))
    cr = claude_raporu()
    h.append("""<p>Asistan her rota sonucu için Türkçe bir rapor yazar. Aşağıdaki metin, Claude Sonnet'in dalga 43175 için yazdığı raporun iki bölümüdür:
    "Kazanç" ve "Rota neden böyle". Metni notebook çalışırken Claude üretti; metni değiştirmedik.</p>""")
    sk = sayi_kontrol_sonucu()
    h.append("<p>Sayı kontrolü bu raporda eşleşmeyen sayı bulmadı.</p>" if sk == "yok" else
             f"<p>Sayı kontrolü bu raporda şu sayıları eşleşmeyen sayı olarak işaretledi: {e(sk)}.</p>")
    if cr:
        parca = cr[cr.find("### Kazanç"):cr.find("### Öneri")] if "### Öneri" in cr else cr
        h.append(f"<div class='alinti'>{md_to_html(parca)}</div>")
    if (R / "sekiller" / "sekil7_demo.png").exists():
        h.append("""<p>Aynı akış bir Streamlit arayüzünde canlı demo olarak da çalışır (Şekil 7). Planlamacı sohbet kutusuna bir istek yazar.
        Harita, karşılaştırma tablosu, rapor ve toplama listesi aynı ekranda görünür. Toplama listesi CSV veya PDF olarak indirilebilir.</p>""")
        h.append(sekil(7, resim("sekil7_demo.png"), "Canlı demo arayüzü (Streamlit, Claude Code CLI modu)", "92%"))
    h.append(baslik("6.6", "Değerlendirme ve sınırlar"))
    h.append(f"""<ul><li>Gurobi bu boyuttaki dalgaları milisaniyeler içinde optimal çözer. Bu yüzden araç gerçek zamanlı kullanıma uygundur.</li>
    <li>Mevcut WMS sırası iyi bir başlangıç noktasıdır. Rota optimizasyonunun ortalama kazancı %{sayi(TU['iy_wms_ort'])}'dur.
    En büyük kazanç, yerleşim ve rota birlikte tasarlanınca ortaya çıkar.</li>
    <li><b>Referans mesafe bir tahmindir.</b> Veri setinde gerçek yürüme izi yoktur.</li>
    <li><b>Yerleşim deneyi "en yakın stok" kuralını kullanır.</b> Bir ürün-bedenin çok kopyası olan yerleşimler bu kuraldan daha çok yararlanır.
    Bir ürün-beden Hybrid'de medyan 8, Class-Based'de 3, Dedicated'da 1 gözdedir. Dedicated yerleşimin kötü sonucunun bir nedeni budur.</li>
    <li>Yerleşim dosyalarındaki bedenler sentetiktir. Random yerleşimde satırların yaklaşık %{sayi(100 - es['Random (rastgele)'],0)}'unda tam beden yoktur. Bu satırlarda araç en yakın bedeni kullanır.</li>
    <li>I/O noktasını ve ölçeği veriden çıkardık. Veri seti bu iki değeri açıkça vermez.</li></ul>""")
    # ---------------- 7
    h.append(baslik("7", "Sonuç"))
    h.append(f"""<p>Bu projede gerçek depo verisiyle çalışan bir sipariş toplama rota asistanı geliştirdik. Asistan Türkçe isteği anlar ve veriyi denetler.
    Eksik bilgi varsa soru sorar. En kısa rotayı Gurobi ile bulur ve sonucu kaynaklı bir raporla açıklar.
    Bu projede YZ optimizasyonun yerini almaz. YZ, optimizasyon modelinin arayüzüdür.</p>
    <p>{sayi(TU['dalga'])} temiz dalgada optimal rota, mevcut sıraya göre toplam yürümeyi %{sayi(TU['toplam_azalma'])} azaltır.
    Yerleşim deneyi bu depo için bir öneri verir: Hybrid yerleşim ve optimal rota birlikte kullanılmalıdır. Bu bileşim, bugünkü uygulamaya göre dalga başına yürümeyi %{sayi(T['hybrid_vs_bugun'])} azaltır.
    Sonraki çalışmada iki konu eklenebilir: sipariş gruplama (batching) ve gerçek yürüme izleriyle doğrulama.</p>""")
    # ---------------- kaynaklar
    h.append(baslik("", "Kaynaklar"))
    kaynak = [
        "Croes, G. A. (1958). A method for solving traveling-salesman problems. <i>Operations Research</i>, 6(6), 791–812.",
        "Dantzig, G., Fulkerson, R., &amp; Johnson, S. (1954). Solution of a large-scale traveling-salesman problem. <i>Journal of the Operations Research Society of America</i>, 2(4), 393–410.",
        "de Assis, R. F. (2024). <i>Order Picking Dataset from a Warehouse of a Footwear Manufacturing Company</i> (v1) [Veri seti]. Mendeley Data. https://doi.org/10.17632/pf2w725pw3.1",
        "de Assis, R. F., de Paula Ferreira, W., Faria, A., Santa-Eulalia, L. A., Ouhimmou, M., &amp; Gharbi, A. (2024). Optimising warehouse order picking: Real case application in the shoe manufacturing industry. <i>IEEE Access</i>, 12, 170868–170888. https://doi.org/10.1109/ACCESS.2024.3497592",
        "de Assis, R. F. vd. (2025). Order picking dataset from a warehouse of a footwear manufacturing company. <i>Data in Brief</i>, 61, 111837. https://doi.org/10.1016/j.dib.2025.111837",
        "de Koster, R., Le-Duc, T., &amp; Roodbergen, K. J. (2007). Design and control of warehouse order picking: A literature review. <i>European Journal of Operational Research</i>, 182(2), 481–501.",
        "Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. <i>Numerische Mathematik</i>, 1, 269–271.",
        "Gurobi Optimization, LLC. (2026). <i>Gurobi Optimizer Reference Manual</i>. https://www.gurobi.com",
        "Hagberg, A. A., Schult, D. A., &amp; Swart, P. J. (2008). Exploring network structure, dynamics, and function using NetworkX. <i>Proceedings of the 7th Python in Science Conference</i>, 11–15.",
        "Hall, R. W. (1993). Distance approximations for routing manual pickers in a warehouse. <i>IIE Transactions</i>, 25(4), 76–87.",
        "Lewis, P., Perez, E., Piktus, A., vd. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. <i>Advances in Neural Information Processing Systems</i>, 33, 9459–9474.",
        "Miller, C. E., Tucker, A. W., &amp; Zemlin, R. A. (1960). Integer programming formulation of traveling salesman problems. <i>Journal of the ACM</i>, 7(4), 326–329.",
        "Petersen, C. G. (1997). An evaluation of order picking routeing policies. <i>International Journal of Operations &amp; Production Management</i>, 17(11), 1098–1111.",
        "Petersen, C. G., &amp; Aase, G. (2004). A comparison of picking, storage, and routing policies in manual order picking. <i>International Journal of Production Economics</i>, 92(1), 11–19.",
        "Prins, C. (2004). A simple and effective evolutionary algorithm for the vehicle routing problem. <i>Computers &amp; Operations Research</i>, 31(12), 1985–2002.",
        "Ratliff, H. D., &amp; Rosenthal, A. S. (1983). Order-picking in a rectangular warehouse: A solvable case of the traveling salesman problem. <i>Operations Research</i>, 31(3), 507–521.",
        "Robertson, S., &amp; Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and beyond. <i>Foundations and Trends in Information Retrieval</i>, 3(4), 333–389.",
        "Roodbergen, K. J., &amp; de Koster, R. (2001). Routing methods for warehouses with multiple cross aisles. <i>International Journal of Production Research</i>, 39(9), 1865–1883.",
        "Toth, P., &amp; Vigo, D. (Ed.). (2014). <i>Vehicle Routing: Problems, Methods, and Applications</i> (2. baskı). SIAM.",
        "Anthropic. (2026). <i>Claude API ve Claude Code belgeleri</i>. https://docs.claude.com",
    ]
    h.append("<ol class='kaynak'>" + "".join(f"<li>{k}</li>" for k in kaynak) + "</ol>")
    return "\n".join(h)


CSS = """
@page { size: A4; margin: 22mm 20mm 20mm 22mm; @bottom-center { content: counter(page); font: 9pt 'Helvetica Neue', Arial; color:#666; } }
@page :first { @bottom-center { content: none; } }
body { font-family: 'Times New Roman', Times, serif; font-size: 11.5pt; line-height: 1.45; color: #111; text-align: justify; }
h2 { font-family: 'Helvetica Neue', Arial; font-size: 14pt; margin: 18pt 0 6pt; break-after: avoid; }
h3 { font-family: 'Helvetica Neue', Arial; font-size: 11.5pt; margin: 12pt 0 4pt; break-after: avoid; }
p { margin: 0 0 6pt; } ul, ol { margin: 0 0 6pt 0; padding-left: 18pt; } li { margin-bottom: 2pt; }
table { border-collapse: collapse; width: 100%; font-family: 'Helvetica Neue', Arial; font-size: 8.6pt; margin: 2pt 0 10pt; break-inside: avoid; text-align: left; }
th { background: #222; color: #fff; padding: 4pt 5pt; font-weight: 600; } td { border-bottom: 0.5pt solid #bbb; padding: 3.5pt 5pt; vertical-align: top; }
td.r, th.r { text-align: right; }
.tbas { font-family: 'Helvetica Neue', Arial; font-size: 9.5pt; margin: 8pt 0 3pt; break-after: avoid; text-align: left; }
figure { margin: 8pt 0 12pt; text-align: center; break-inside: avoid; } figure img { max-width: 100%; }
figcaption { font-family: 'Helvetica Neue', Arial; font-size: 9.5pt; margin-top: 4pt; }
.denklem { text-align: center; font-size: 11pt; margin: 6pt 0 8pt; }
.alinti { border-left: 3pt solid #d9480f; background: #faf7f2; padding: 6pt 10pt; margin: 4pt 0 10pt; font-size: 10.5pt; }
.alinti p.alt { margin-top: 4pt; } .kaynak li { margin-bottom: 4pt; text-align: left; }
code { font-size: 9.5pt; }
.kapak { height: 247mm; display: flex; flex-direction: column; text-align: center; font-family: 'Helvetica Neue', Arial; break-after: page; }
.kapak .ust { font-size: 12.5pt; line-height: 1.6; font-weight: 600; margin-top: 10mm; }
.kapak .baslik { font-size: 21pt; font-weight: 700; margin: 30mm 10mm 6mm; line-height: 1.25; }
.kapak .alt { font-size: 12.5pt; color: #333; }
.kapak table { width: 70%; margin: 18mm auto 0; font-size: 11pt; } .kapak td { border: none; padding: 2.5pt 6pt; }
.kapak .hoca { margin-top: auto; font-size: 11pt; line-height: 1.7; }
.icindekiler { break-after: page; font-family: 'Helvetica Neue', Arial; }
.icindekiler div { display: flex; font-size: 10.5pt; margin: 3pt 0; } .icindekiler div.alt { padding-left: 14pt; font-size: 10pt; }
.icindekiler span.nokta { flex: 1; border-bottom: 1pt dotted #999; margin: 0 4pt 4pt; }
"""

UYELER = [("Arda Yalçın", "070230006"), ("Ali Altın", "070210014"), ("Recep Emin Söğüt", "070230802"),
          ("Kerem Işıktekiner", "070210062"), ("Alperen Su", "070210022")]


def belge(sayfalar=None):
    kapak = f"""<div class='kapak'><div class='ust'>İSTANBUL TEKNİK ÜNİVERSİTESİ<br>İŞLETME FAKÜLTESİ<br>ENDÜSTRİ MÜHENDİSLİĞİ BÖLÜMÜ</div>
    <div class='alt' style='margin-top:14mm'>END 411 Bütünleşik Üretim Sistemleri<br>2026–2027 Güz Dönemi · Proje Final Raporu</div>
    <div class='baslik'>Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı</div>
    <div class='alt'><b>Grup 11</b></div>
    <table>{''.join(f'<tr><td style="text-align:right">{a}</td><td style="text-align:left;font-family:Menlo,monospace">{n}</td></tr>' for a, n in UYELER)}</table>
    <div class='hoca'>Ders sorumlusu: Prof. Dr. Şule Itır Satoğlu<br>Asistan: Arş. Gör. Dr. Abdullah Zübeyr Şekerci<br>21 Aralık 2026</div></div>"""
    satir = []
    for no, ad in BOLUMLER:
        kimlik = "b" + (no.replace(".", "_") or "kaynak")
        s = (sayfalar or {}).get(kimlik, "")
        satir.append(f"<div class='{'alt' if '.' in no else ''}'><span>{(no + ' ') if no else ''}{e(ad)}</span><span class='nokta'></span><span>{s}</span></div>")
    icindekiler = "<div class='icindekiler'><h2>İçindekiler</h2>" + "".join(satir) + "</div>"
    return f"<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>Grup 11 · END 411 Proje Raporu</title><style>{CSS}</style></head><body>{kapak}{icindekiler}{govde()}</body></html>"


def bas(html_metin, pdf):
    with tempfile.TemporaryDirectory() as ud:
        kaynak = Path(ud) / "rapor.html"
        kaynak.write_text(html_metin, encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={ud}/profil", "--no-pdf-header-footer",
                        "--virtual-time-budget=10000", f"--print-to-pdf={pdf}", kaynak.as_uri()],
                       check=True, capture_output=True, timeout=120)


def sayfa_bul(pdf):
    from pypdf import PdfReader
    sayfalar = {}
    metinler = [p.extract_text() or "" for p in PdfReader(str(pdf)).pages]
    for no, ad in BOLUMLER:
        kimlik = "b" + (no.replace(".", "_") or "kaynak")
        aranan = re.sub(r"\s+", " ", f"{no} {ad}".strip())
        for i, m in enumerate(metinler[2:], start=3):      # kapak ve içindekiler hariç
            if aranan in re.sub(r"\s+", " ", m):
                sayfalar[kimlik] = i
                break
    return sayfalar


if __name__ == "__main__":
    cikti = R / "Grup11_END411_Rapor.pdf"
    bas(belge(), cikti)
    s = sayfa_bul(cikti)
    eksik = [no for no, _ in BOLUMLER if "b" + (no.replace(".", "_") or "kaynak") not in s]
    bas(belge(s), cikti)
    (R / "rapor.html").write_text(belge(s), encoding="utf-8")
    from pypdf import PdfReader
    print(cikti.name, "sayfa:", len(PdfReader(str(cikti)).pages), "| içindekiler bulunamayan:", eksik)
