# -*- coding: utf-8 -*-
"""Prompt dosyasını üretir: rapor/Grup11_END411_Promptlar.pdf
Bölüm A: geliştirmede Claude'a verilen promptlar ve alınan yanıtların özeti (kronolojik).
Bölüm B: aracın çalışırken Claude'a gönderdiği sistem promptları (rota/yz.py) ve gerçek bir örnek çağrı.
Çalıştırma: .venv/bin/python rapor/promptlar_uret.py"""
import html
import json
import os
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
os.environ.setdefault("END411_LLM", "yedek")
from rota.yz import GOREVLER, RAPOR_SISTEM, SENARYO_SEMASI, SENARYO_SISTEM, SORU_SISTEM  # noqa: E402

from rapor_uret import bas  # noqa: E402

e = html.escape

KAYIT = [
    ("Başlangıç: akış şemasını uygulama",
     "Ara teslimde onaylanan akış şemasını ve beklenen çıktıları ekte gönderiyorum. Bu şemayı Python ile uygulayalım. Ninova duyurusundaki kuralları "
     "aşağıya yapıştırdım: tüm araçlar Python ile yazılacak, tüm promptlar notebook'ta olacak, her satırın ne yaptığı ekipçe bilinecek. "
     "İş bitince açıklamalarını da hazırla. Çalışan bir demo istiyoruz; gerekirse RAG gibi bir bileşen ekleyebiliriz.",
     "Claude ara teslim PDF'ini okudu ve akışı dört banda ayırdı: veri toplama, ön işleme, optimizasyon, değerlendirme. Her kutu için bir Python modülü "
     "önerdi: veri.py, depo.py, rotalar.py, yerlesim.py, yz.py, cikti.py, asistan.py. Notebook'un kodu bu modüllerden üretmesini, demonun da aynı "
     "modülleri kullanmasını önerdi; böylece notebook ile demo arasında fark oluşmaz. Gurobi'nin ücretsiz pip lisansının (2000 değişken) bir dalga için yeterli olduğunu hesapladı."),
    ("Ham veriyi inceleme",
     "Mendeley'den indirdiğimiz 11 dosyayı pandas ile aç. Ayırıcıları, sütunları, satır sayılarını ve aykırı değerleri listele. Sayıları ham veriden say.",
     "Yanıt: dosyalar noktalı virgülle ayrılmış ve alanlarda fazladan boşluk var. Customer_Order'da 41.549 beden değeri 16'dan büyük: 35–125 arası "
     "değerler ondalığı düşmüş (105 = 10,5), 200 ve üstü değerler milimetre (yalnızca PY5UPB ürünü). Picking_Wave'de her satır 1 adet; 9.707 dalga, "
     "en çok 30 adet. 23.609 satır planda koordinatı olmayan konumlara bağlı (RC-01 tek başına 22.979 satır). Support_Points dosyası tek satıra yazılmış."),
    ("Depo geometrisi",
     "Storage_Location'daki x, y değerlerini koridor harfi ve kolon numarasıyla karşılaştır. Koridorlar hangi eksende, raf yüzleri nerede, ara koridorlar nerede?",
     "Yanıt: toplama koridorları yatay. Aynı harfin tek ve çift kolonları koridorun iki yanındaki raf yüzleri (ör. B: y=32 ve y=90, orta çizgi y=61). "
     "LC/CC/RC yol noktaları koridor orta çizgilerinin üç dikey ara koridorla kesişimleri (x=66, 403, 686). Sağ blok y=631'den başlıyor. "
     "Her gözün erişim noktası (gözün x'i, koridor orta çizgisi) olarak tanımlandı."),
    ("Ölçek",
     "README birimi metre diyor ama değerler 0–1440. Makaledeki raf boyu (3,66 m) ile veride ardışık kolonlar arası x farkını kullanarak ölçek öner.",
     "Yanıt: ardışık kolonlar arası fark 50 birim. 1 birim = 3,66 / 50 = 0,0732 m. Depo yaklaşık 55 m × 110 m çıkar. Claude bu değerin varsayım "
     "olduğunu, rapor ve notebook'ta açıkça yazılmasını önerdi."),
    ("I/O noktası",
     "I/O noktasının yeri veride yok. Dedicated yerleşim ürünleri talebe göre I/O'ya en yakın gözlere koyuyor. Bunu kullanarak I/O'yu veriden çıkar.",
     "Yanıt: 44 yol noktasının her biri aday sayıldı. Dedicated dosyasındaki sıra ile adaydan yürüme mesafesi arasında Spearman korelasyonu hesaplandı. "
     "En yüksek değer CC-09 (403, 751), ρ = 0,89. Ara teslimdeki 'ön koridorun ortası' varsayımı bu sonuçla değiştirildi."),
    ("Koridor grafı ve mesafe matrisi",
     "NetworkX ile koridor grafını kur; rafların içinden geçiş olmasın. Dijkstra ile mesafe matrisi hesapla. Grafın bağlı olduğunu test et.",
     "Yanıt: Depo sınıfı yazıldı. Graf 500 düğüm ve 524 kenar, bağlı. Rafı olmayan koridor çizgileri de yürünebilir kenar olarak eklendi. "
     "Mesafeler önbellekte tutuluyor; bir dalganın matrisi milisaniyede kuruluyor."),
    ("Gurobi TSP modeli ve doğrulama",
     "gurobipy ile simetrik TSP yaz; alt turları lazy constraint (DFJ) ile kes; 2-opt turunu başlangıç çözümü ver. Sonucu küçük örneklerde kaba kuvvetle doğrula.",
     "Yanıt: gurobi_tsp() yazıldı. Geri çağırma fonksiyonu her tam sayılı çözümde bağlı bileşenleri bulup ihlal edilen kısıtı ekliyor. 40 rastgele "
     "örnekte (en çok 8 durak) tüm permütasyonları deneyen kaba kuvvetle aynı mesafe bulundu. Dalga 43175: 215,2 m, MIP gap 0."),
    ("Kapasite ve CVRP",
     "Adet 27'yi aşarsa birden fazla tur gerekir. MTZ yük kısıtlı yönlü CVRP yaz; tur sayısı karar değişkeni olsun; kapasiteyi aşan noktayı parçala. Kaba kuvvetle doğrula.",
     "Yanıt: gurobi_cvrp() yazıldı. 36 küçük örnekte kaba kuvvetle (permütasyon + Prins bölmesi) aynı sonuç. Her turun kapasiteye uyduğu ve her "
     "durağın bir kez ziyaret edildiği ayrıca denetlendi. Gurobi yoksa ya da lisans sınırı aşılırsa en yakın komşu + 2-opt + bölme devreye giriyor."),
    ("Referans rotalar",
     "Karşılaştırma için kayıtlı WMS sırası ve S-shape rotalarını aynı grafta hesapla. Araba dolunca I/O'ya dönülsün.",
     "Yanıt: wms_rotasi() ve s_shape_rotasi() yazıldı. Tüm temiz dalgalarda (7.322) çalıştırıldı: Gurobi WMS sırasından ortalama %10,9, S-shape'ten "
     "%10,9 kısa. Claude, WMS sırasının dalgaların %28'inde zaten optimal olduğunu fark etti ve bunun raporda açıkça yazılmasını önerdi."),
    ("Yerleşim politikaları",
     "Dört yerleşim dosyasını oku ve dalgaları her yerleşimle yeniden konumlandır. İlk denemede Class-Based %85 iyileşme verdi; bu gerçekçi değil. Nedenini bul ve düzelt.",
     "Yanıt: yerleşim dosyalarında her ürün ortalama 45 gözde duruyor; yalnızca ürün koduyla eşleştirince en yakın göz hep I/O'nun yanına düşüyor. "
     "Eşleşme ürün + beden düzeyine çekildi; beden yoksa en yakın beden kullanılıyor. Adil karşılaştırma için yalnızca her ürünü dört yerleşimde de "
     "bulunan 5.284 dalga kullanıldı. 500 dalgalık sonuç: en iyi bileşim Hybrid + Gurobi (132,0 m), bugünkü uygulama 205,7 m."),
    ("LLM adımları",
     "İki LLM adımı yaz: Türkçe isteği JSON senaryoya çeviren adım ve sayıları Türkçe rapora çeviren adım. LLM sayı uydurmasın; rapordaki her sayıyı "
     "kontrol et. LLM'e ulaşılamazsa kural tabanlı yedek çalışsın.",
     "Yanıt: SENARYO_SISTEM ve RAPOR_SISTEM promptları, JSON şeması (structured output) ve sayi_kontrol() yazıldı. Sayı kontrolü uydurma bir sayıyı "
     "(999) testte yakaladı. İlk gerçek çalıştırmada Claude'un kendi hesapladığı bir farkı (32,8 m) da yakaladı; bunun üzerine farklar özet verisine hazır eklendi."),
    ("Abonelik ve model seçimi",
     "Ücretli API yerine Claude Pro aboneliğimizi kullanalım (Claude Code komut satırı). Model seçimini görevin zorluğuna göre yap; gereksiz büyük model kullanma.",
     "Yanıt: LLM sınıfı varsayılan olarak 'claude -p' komutunu kullanacak şekilde değiştirildi; alt sürece API anahtarı geçmiyor. Görev tablosu: "
     "senaryo ve bilgi sorusu Haiku (effort low), rapor Sonnet (effort medium). Opus gerekmiyor, çünkü zor iş Gurobi'de. Gerçek çağrıyla doğrulandı: "
     "Haiku 3,9 s'de senaryoyu doğru çıkardı."),
    ("Bilgi tabanı (RAG)",
     "Açıklamalar veri setine ve yöntemlere dayansın. bilgi/ klasöründeki notları parçala, BM25 ile ara, en ilgili 3 parçayı LLM'e ver; cevap kaynağı göstersin.",
     "Yanıt: beş not dosyası yazıldı (veri seti, yerleşim politikaları, rota yöntemleri, varsayımlar, KPI). BilgiTabani sınıfı bunları başlıklara göre "
     "parçalıyor ve BM25 ile arıyor. Rapor ve bilgi soruları kaynak adını [dosya § başlık] biçiminde gösteriyor."),
    ("Demo, notebook ve rapor",
     "Aynı modülleri kullanan Türkçe bir Streamlit demosu yaz. Notebook'u modüllerden üret ve çalıştır. Hocanın biçim kurallarına göre bilimsel raporu yaz.",
     "Yanıt: app.py (sohbet, harita, tablo, CSV/PDF liste, tasarım ve bilgi sekmeleri), build_notebook.py (156 hücre, çıktılarla), rapor_uret.py "
     "(sayılar sonuç dosyalarından okunur, şekil ve tablolar numaralı, içindekiler sayfa numaralı). Bağımsız inceleme ajanları kodu, sayıları ve demoyu denetledi; "
     "bulunan hatalar düzeltildi (ör. 3. kattaki adetin onaydan sonra rotada kalması, kapasite 0'da sonsuz döngü)."),
]


def ornek_cagri():
    """Notebook'taki gerçek Claude çıktısından bir istek → JSON örneği."""
    import nbformat
    nb = nbformat.read(KOK / "Grup11_Rota_Asistani.ipynb", 4)
    for c in nb.cells:
        for o in c.get("outputs", []) if c.cell_type == "code" else []:
            t = o.get("text", "") if o.get("output_type") == "stream" else ""
            if "» 43175 no'lu" in t and "[llm]" in t:
                return t.strip()
    return ""


CSS = """@page { size: A4; margin: 20mm 18mm; @bottom-center { content: counter(page); font: 9pt Arial; color:#666; } }
body { font-family: 'Helvetica Neue', Arial; font-size: 10pt; line-height: 1.45; color:#111; }
h1 { font-size: 16pt; margin: 0 0 4pt; } h2 { font-size: 12.5pt; margin: 16pt 0 6pt; } .alt { color:#555; margin-bottom: 12pt; }
.kayit { border: 0.6pt solid #ccc; border-radius: 4pt; margin: 0 0 9pt; break-inside: avoid; }
.kayit .bas { background:#f3f1ec; padding: 4pt 8pt; font-weight: 600; font-size: 9.5pt; }
.p, .y { padding: 5pt 8pt; } .p { border-bottom: 0.6pt dashed #ccc; } .etiket { font-weight: 700; color:#d9480f; margin-right: 4pt; }
.y .etiket { color:#1c7ed6; }
pre { white-space: pre-wrap; font-family: Menlo, monospace; font-size: 8pt; background:#f7f7f7; border: 0.5pt solid #ddd; padding: 6pt; }
table { border-collapse: collapse; font-size: 9pt; } td, th { border: 0.5pt solid #bbb; padding: 3pt 6pt; }"""


def belge():
    h = [f"<h1>Grup 11 · END 411 · Prompt ve Yanıt Dosyası</h1><div class='alt'>Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı · 21 Aralık 2026</div>",
         "<p>Aracı geliştirirken yapay zekâ aracı olarak <b>Claude</b> (Claude Code, Anthropic) kullandık. Geliştirme uzun bir sohbet oturumunda ilerledi. "
         "Bölüm A, bu oturumdaki promptlarımızı kronolojik sırayla ve Claude'un yanıtlarının özetini verir; yanıtlar okunabilirlik için kısaltılmış ve düzenlenmiştir. "
         "Bölüm B, aracın kendisinin çalışırken Claude'a gönderdiği promptları ve gerçek bir çağrı örneğini verir.</p>",
         "<h2>Bölüm A. Geliştirme promptları ve yanıtlar</h2>"]
    for i, (baslik, prompt, yanit) in enumerate(KAYIT, start=1):
        h.append(f"<div class='kayit'><div class='bas'>A{i}. {e(baslik)}</div>"
                 f"<div class='p'><span class='etiket'>Prompt:</span>{e(prompt)}</div>"
                 f"<div class='y'><span class='etiket'>Yanıt (özet):</span>{e(yanit)}</div></div>")
    h.append("<h2>Bölüm B. Aracın kullandığı promptlar (rota/yz.py)</h2>")
    h.append("<p>Model ve effort her adım için görev tablosundan gelir:</p><table><tr><th>Adım</th><th>Model</th><th>Effort</th></tr>" +
             "".join(f"<tr><td>{g}</td><td>{a['cli']} ({a['api']})</td><td>{a['effort']}</td></tr>" for g, a in GOREVLER.items()) + "</table>")
    for ad, metin in (("B1. Senaryo promptu (SENARYO_SISTEM)", SENARYO_SISTEM), ("B2. Rapor promptu (RAPOR_SISTEM)", RAPOR_SISTEM),
                      ("B3. Bilgi sorusu promptu (SORU_SISTEM)", SORU_SISTEM)):
        h.append(f"<h2>{ad}</h2><pre>{e(metin)}</pre>")
    h.append(f"<h2>B4. Senaryo JSON şeması</h2><pre>{e(json.dumps(SENARYO_SEMASI, ensure_ascii=False, indent=1))}</pre>")
    ornek = ornek_cagri()
    if ornek:
        h.append(f"<h2>B5. Gerçek çağrı örneği (notebook çıktısı, Claude Haiku)</h2><pre>{e(ornek[:1600])}</pre>")
    return f"<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>Grup 11 · Promptlar</title><style>{CSS}</style></head><body>{''.join(h)}</body></html>"


if __name__ == "__main__":
    cikti = KOK / "rapor" / "Grup11_END411_Promptlar.pdf"
    bas(belge(), cikti)
    from pypdf import PdfReader
    print(cikti.name, "sayfa:", len(PdfReader(str(cikti)).pages))
