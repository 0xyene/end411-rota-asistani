"""
Akış şeması üreticisi (sürüm 2: sade teknik çizim)
Tek kaynaktan iki çıktı:
  spec.json     -> Figma'ya aktarım (aynı koordinatlar)
  onizleme.html -> tarayıcı önizlemesi
Tuval 1600 x 1131 (A3 yatay oranı). Satır kırılımları elle verilir,
böylece Figma ve önizleme aynı görünür.
"""
import json, html, pathlib

HERE = pathlib.Path(__file__).parent
W, H = 1600, 1131

C = {"bg": "#FCFBF8", "ink": "#1F2328", "ink2": "#5C6168", "ink3": "#8A8F96",
     "rule": "#DAD7D0", "accent": "#D9480F", "white": "#FFFFFF", "cell": "#C9C4BA"}

nodes, edges, texts, rules = [], [], [], []

def node(id, kind, x, y, w, h, lines, **k):
    nodes.append(dict(id=id, kind=kind, x=x, y=y, w=w, h=h, lines=lines, **k))

def edge(pts, kind="flow", head=True):
    edges.append(dict(pts=pts, kind=kind, head=head))

def text(x, y, w, lines, align="left", id=None):
    texts.append(dict(id=id, x=x, y=y, w=w, lines=lines, align=align))

def mid(y, h): return y - h / 2

# ------------------------------------------------------------ başlık
text(56, 30, 1100, [["eyebrow", "END 411 Bütünleşik Üretim Sistemleri  —  Proje final teslimi (güncel akış şeması)"]], id="Üst satır")
text(56, 50, 1150, [["h1", "Depolarda Sipariş Toplama Rota Optimizasyonu YZ Asistanı - Akış Şeması"]], id="Başlık")
text(1244, 58, 300, [["grp", "Grup 11"]], align="right", id="Grup")
rules.append((56, 128, 1544, 128, "ink"))

# ------------------------------------------------------------ bantlar
BANDS = [("1", ["Veri toplama"], 128, 408), ("2", ["Ön işleme ve", "modelleme"], 408, 546),
         ("3", ["Optimizasyon"], 546, 748), ("4", ["Değerlendirme", "ve çıktı"], 748, 996)]
for num, name, y0, y1 in BANDS:
    if y0 != 128:
        rules.append((56, y0, 1544, y0, "rule"))
    text(56, y0 + 16, 100, [["bandn", num]] + [["band", n] for n in name], id=f"Bant {num}")
rules.append((56, 996, 1544, 996, "ink"))

y1, y2, y3, y4 = 344, 477, 647, 830
y3u, y3l = 593, 701
TURN_R, TURN_L, LOOP_X = 1518, 198, 170

# ------------------------------------------------------------ toplanan veri (dokümanlar)
DW, DG, DX0, DY, DH = 306, 26, 236, 148, 104
docs = [
    ("V1", "multidoc", ["Sipariş ve dalga kayıtları"], ["Customer_Order.csv", "Picking_Wave.csv"], "32.634 sipariş, 9.707 dalga, 22 operatör"),
    ("V2", "multidoc", ["Depo geometrisi"], ["Storage_Location.csv", "Support_Points_Navigation.csv"], "2.292 raf gözü (x, y, z), 44 yol noktası"),
    ("V3", "multidoc", ["Ürün ve stok yerleşimi"], ["Product.csv", "4 yerleşim dosyası (*_Storage.csv)"], "208 ürün (ABC), 4 yerleşim politikası"),
    ("V4", "manual", ["Operasyon parametreleri"], ["kullanıcıdan veya varsayım"], "27 adet, 1 m/s, adet başına 10 s"),
]
P2X, P2W = 1012, 330
bus_y = 282
for i, (id, kind, title, files, stat) in enumerate(docs):
    x = DX0 + i * (DW + DG)
    lines = [["t", title[0]]] + [["mono", f] for f in files] + [["s", stat]]
    node(id, kind, x, DY, DW, DH, lines, align="left")
    edge([(x + DW / 2, DY + DH - (4 if kind == "multidoc" else 0)), (x + DW / 2, bus_y)], head=False)
edge([(DX0 + DW / 2, bus_y), (DX0 + 3 * (DW + DG) + DW / 2, bus_y)], head=False)
edge([(P2X + P2W / 2, bus_y), (P2X + P2W / 2, mid(y1, 64))])

# ------------------------------------------------------------ satır 1 (soldan sağa)
node("Başla", "terminal", 224, mid(y1, 40), 96, 40, [["tw", "Başla"]])
node("A1", "io", 360, mid(y1, 64), 290, 64, [["t", "Planlamacının isteği"], ["si", "“43175 no'lu dalgayı en kısa rotayla topla”"]])
node("A2", "ai", 690, mid(y1, 64), 270, 64, [["tw", "İsteği senaryoya çevir"], ["sw", "Claude Haiku → JSON senaryo şeması"]])
node("A3", "process", P2X, mid(y1, 64), P2W, 64, [["t", "Verileri oku ve eşleştir"], ["s", "pandas: dalga, sipariş, ürün, raf gözü"]])
edge([(320, y1), (368, y1)])
edge([(642, y1), (690, y1)])
edge([(960, y1), (P2X, y1)])
edge([(P2X + P2W, y1), (TURN_R, y1), (TURN_R, y2), (1490, y2)])

# ------------------------------------------------------------ satır 2 (sağdan sola)
node("B1", "process", 1196, mid(y2, 72), 294, 72, [["t", "Veriyi doğrula ve temizle"], ["s", "konum kodu ayrıştırma, beden ve"], ["s", "birim düzeltme, kat filtresi"]])
node("B2", "decision", 1024, mid(y2, 86), 132, 86, [["t", "Tutarlı mı?"]])
node("B3", "process", 740, mid(y2, 64), 244, 64, [["t", "Toplama noktalarını çıkar"], ["s", "erişim noktası; ort. 10, en çok 24"]])
node("B4", "process", 452, mid(y2, 64), 248, 64, [["t", "Koridor ağını kur"], ["s", "NetworkX; I/O veriden: CC-09"]])
node("B5", "process", 224, mid(y2, 64), 188, 64, [["t", "Mesafe matrisi"], ["s", "Dijkstra, yürünebilir yol"]])
edge([(1196, y2), (1156, y2)])
edge([(1024, y2), (984, y2)])
edge([(740, y2), (700, y2)])
edge([(452, y2), (412, y2)])
edge([(224, y2), (TURN_L, y2), (TURN_L, y3), (224, y3)])
edge([(1090, mid(y2, 86)), (1090, y1 + 32)], kind="ai")

# ------------------------------------------------------------ satır 3 (soldan sağa)
node("C1", "decision", 224, mid(y3, 92), 142, 92, [["t", "Adet > 27?"], ["s", "araba kapasitesi"]])
node("C2a", "process", 430, mid(y3u, 52), 222, 52, [["t", "Çoklu tur (CVRP)"]])
node("C2b", "process", 430, mid(y3l, 52), 222, 52, [["t", "Tek tur (TSP)"]])
node("C3", "process", 728, mid(y3, 64), 290, 64, [["t", "Rotayı optimize et"], ["s", "Gurobi MILP (gap 0); yedek: 2-opt"]])
node("C4", "process", 1066, mid(y3, 64), 290, 64, [["t", "Referans rotalarla karşılaştır"], ["s", "kayıtlı WMS sırası, S-shape"]])
edge([(295, mid(y3, 92)), (295, y3u), (430, y3u)])
edge([(295, y3 + 46), (295, y3l), (430, y3l)])
edge([(652, y3u), (690, y3u), (690, y3), (728, y3)])
edge([(652, y3l), (690, y3l), (690, y3)], head=False)
edge([(1018, y3), (1066, y3)])
edge([(1356, y3), (TURN_R, y3), (TURN_R, y4), (1490, y4)])

# ------------------------------------------------------------ satır 4 (sağdan sola)
node("D1", "process", 1226, mid(y4, 64), 264, 64, [["t", "KPI hesapla"], ["s", "mesafe, süre, % iyileşme"]])
node("D2", "ai", 926, mid(y4, 64), 256, 64, [["tw", "Sonucu açıkla"], ["sw", "Claude Sonnet + RAG, sayı kontrolü"]])
node("D3", "io", 626, mid(y4, 64), 256, 64, [["t", "Çıktıları sun"]])
node("D4", "decision", 438, mid(y4, 88), 142, 88, [["t", "Yeni senaryo?"]])
node("Bitir", "terminal", 224, mid(y4, 40), 96, 40, [["tw", "Bitir"]])
edge([(1226, y4), (1182, y4)])
edge([(926, y4), (874, y4)])
edge([(634, y4), (580, y4)])
edge([(438, y4), (320, y4)])
edge([(509, mid(y4, 88)), (509, 768), (LOOP_X, 768), (LOOP_X, 424), (825, 424), (825, y1 + 32)], kind="ai")

# çıktılar
OW, OG, OX0, OY, OH = 290, 28, 254, 904, 74
outs = [("Ç1", "Sıralı toplama listesi", "toplayıcı için, CSV veya PDF"),
        ("Ç2", "Rota haritası", "depo planı üzerinde çizilmiş tur"),
        ("Ç3", "Karşılaştırma tablosu", "Gurobi, 2-opt, WMS sırası, S-shape"),
        ("Ç4", "Tasarım önerisi", "Hybrid yerleşim + Gurobi rotası")]
obus = 886
edge([(754, y4 + 32), (754, obus)], head=False)
edge([(OX0 + OW / 2, obus), (OX0 + 3 * (OW + OG) + OW / 2, obus)], head=False)
for i, (id, t, s) in enumerate(outs):
    x = OX0 + i * (OW + OG)
    node(id, "doc", x, OY, OW, OH, [["t", t], ["s", s]], align="left")
    edge([(x + OW / 2, obus), (x + OW / 2, OY)])

# kenar etiketleri
labels = [
    (990, y2 - 20, "Evet", "ink"), (1100, 404, "Hayır, YZ eksik bilgiyi sorar", "accent"),
    (303, y3u - 20, "Evet", "ink"), (303, y3l + 6, "Hayır", "ink"),
    (414, y4 - 20, "Hayır", "ink"), (180, 750, "Evet, YZ yeni senaryoyu kurar", "accent"),
]
for x, y, t, col in labels:
    text(x, y, 300, [["lab" if col == "ink" else "laba", t]])

# ------------------------------------------------------------ alt şerit
text(56, 1012, 200, [["foot", "Semboller"]], id="Lejant başlık")
LEG = [("terminal", "Başla / bitir"), ("process", "İşlem"), ("ai", "YZ adımı (Claude)"), ("decision", "Karar"),
       ("io", "Girdi / çıktı"), ("multidoc", "Veri dosyası"), ("manual", "Elle girilen veri"), ("loop", "YZ geri bildirimi")]
legend = []
for i, (k, lab) in enumerate(LEG):
    col, row = i % 4, i // 4
    legend.append(dict(kind=k, x=56 + col * 168, y=1042 + row * 40, label=lab))

MEMBERS = [("Arda Yalçın", "070230006"), ("Ali Altın", "070210014"), ("Recep Emin Söğüt", "070230802"),
           ("Kerem Işıktekiner", "070210062"), ("Alperen Su", "070210022")]
text(820, 1012, 300, [["foot", "Grup üyeleri"]], id="Grup üyeleri başlık")
for i, (name, no) in enumerate(MEMBERS):
    text(820 + i * 145, 1042, 140, [["name", name], ["num", no]], id=f"Üye — {name}")
text(820, 1094, 724, [["src", "Veri seti: de Assis (2024), Mendeley Data, doi:10.17632/pf2w725pw3.1, CC BY 4.0"]], id="Kaynak")

STYLE = {  # font, size, weight, lineHeight, color
    "h1": ("IBM Plex Sans", 30, 600, 38, "ink"), "lead": ("IBM Plex Sans", 17, 400, 24, "ink"),
    "eyebrow": ("IBM Plex Sans", 13, 600, 18, "accent"), "grp": ("IBM Plex Sans", 22, 600, 28, "ink"),
    "name": ("IBM Plex Sans", 13.5, 500, 18, "ink"), "num": ("IBM Plex Mono", 12, 400, 17, "ink2"),
    "src": ("IBM Plex Sans", 11.5, 400, 16, "ink3"),
    "meta": ("IBM Plex Sans", 13, 400, 20, "ink2"),
    "bandn": ("IBM Plex Sans", 13, 600, 18, "accent"), "band": ("IBM Plex Sans", 13, 600, 18, "ink"),
    "t": ("IBM Plex Sans", 15, 600, 20, "ink"), "tw": ("IBM Plex Sans", 15, 600, 20, "white"),
    "s": ("IBM Plex Sans", 12.5, 400, 17, "ink2"), "si": ("IBM Plex Sans", 12.5, 400, 17, "ink2"),
    "sw": ("IBM Plex Sans", 12.5, 400, 17, "white"),
    "mono": ("IBM Plex Mono", 11.5, 400, 16, "ink2"),
    "lab": ("IBM Plex Sans", 12, 500, 16, "ink2"), "laba": ("IBM Plex Sans", 12, 500, 16, "accent"),
    "foot": ("IBM Plex Sans", 13, 600, 18, "ink"),
}

spec = dict(canvas=dict(w=W, h=H), colors=C, style=STYLE, nodes=nodes, edges=edges, texts=texts,
            rules=rules, legend=legend)
(HERE / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")

# ============================================================ SVG önizleme
e = html.escape
out = []

def col(k): return C[k]

def tspan_block(x, y, w, lines, align="left", valign_box=None):
    """lines -> <text> elemanları. valign_box=(top,h) verilirse dikeyde ortalar."""
    total = sum(STYLE[s][3] for s, _ in lines)
    if valign_box:
        top, hh = valign_box
        cy = top + (hh - total) / 2
    else:
        cy = y
    res = []
    anchor = {"left": "start", "center": "middle", "right": "end"}[align]
    tx = {"left": x, "center": x + w / 2, "right": x + w}[align]
    for s, t in lines:
        f, sz, wt, lh, c = STYLE[s]
        base = cy + lh / 2 + sz * 0.36
        italic = ' font-style="italic"' if s == "si" else ""
        res.append(f'<text x="{tx}" y="{base:.1f}" text-anchor="{anchor}" font-family="{f}" font-size="{sz}" '
                   f'font-weight="{wt}" fill="{col(c)}"{italic}>{e(t)}</text>')
        cy += lh
    return res

def shape(kind, x, y, w, h):
    sw = 1.5
    if kind == "process":
        return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>']
    if kind == "ai":
        return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{C["accent"]}"/>']
    if kind == "terminal":
        return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" fill="{C["ink"]}"/>']
    if kind == "decision":
        cx, cy = x + w / 2, y + h / 2
        return [f'<polygon points="{cx},{y} {x+w},{cy} {cx},{y+h} {x},{cy}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>']
    if kind == "io":
        k = 14
        return [f'<polygon points="{x+k},{y} {x+w},{y} {x+w-k},{y+h} {x},{y+h}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>']
    if kind == "manual":
        k = min(14, h * 0.35)
        return [f'<polygon points="{x},{y+k} {x+w},{y} {x+w},{y+h} {x},{y+h}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>']
    if kind in ("doc", "multidoc"):
        def dpath(x, y, w, h):
            a = min(10, h / 4)
            return (f"M{x},{y} L{x+w},{y} L{x+w},{y+h-a} C{x+0.6*w},{y+h-3*a} {x+0.4*w},{y+h+a} {x},{y+h-a} Z")
        r = []
        if kind == "multidoc":
            r.append(f'<path d="{dpath(x+6, y-6, w, h)}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>')
        r.append(f'<path d="{dpath(x, y, w, h)}" fill="#fff" stroke="{C["ink"]}" stroke-width="{sw}"/>')
        return r
    if kind == "loop":
        return [f'<line x1="{x}" y1="{y+h/2}" x2="{x+w}" y2="{y+h/2}" stroke="{C["accent"]}" stroke-width="1.5" stroke-dasharray="6 4"/>']
    return []

out.append(f'<rect width="{W}" height="{H}" fill="{C["bg"]}"/>')
out.append(f'<defs><marker id="a" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">'
           f'<path d="M0,1 L10,5 L0,9 z" fill="{C["ink"]}"/></marker>'
           f'<marker id="aa" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">'
           f'<path d="M0,1 L10,5 L0,9 z" fill="{C["accent"]}"/></marker></defs>')
for x1, y1_, x2, y2_, c in rules:
    out.append(f'<line x1="{x1}" y1="{y1_}" x2="{x2}" y2="{y2_}" stroke="{col(c)}" stroke-width="{1.5 if c=="ink" else 1}"/>')
for ed in edges:
    d = "M" + " L".join(f"{x},{y}" for x, y in ed["pts"])
    if ed["kind"] == "ai":
        out.append(f'<path d="{d}" fill="none" stroke="{C["accent"]}" stroke-width="1.5" stroke-dasharray="6 4" marker-end="url(#aa)"/>')
    else:
        mk = 'marker-end="url(#a)"' if ed["head"] else ""
        out.append(f'<path d="{d}" fill="none" stroke="{C["ink"]}" stroke-width="1.5" {mk}/>')
for n in nodes:
    out += shape(n["kind"], n["x"], n["y"], n["w"], n["h"])
    pad = 16 if n["kind"] in ("doc", "multidoc", "manual") else 0
    if n.get("align") == "left":
        top = n["y"] + (18 if n["kind"] == "manual" else 10)
        out += tspan_block(n["x"] + pad, top, n["w"] - 2 * pad, n["lines"], "left")
    else:
        out += tspan_block(n["x"], 0, n["w"], n["lines"], "center", valign_box=(n["y"], n["h"]))
for t in texts:
    out += tspan_block(t["x"], t["y"], t["w"], t["lines"], t["align"])
for L in legend:
    x, y = L["x"], L["y"]
    out += shape(L["kind"], x, y, 40, 24) if L["kind"] != "decision" else shape("decision", x + 4, y - 2, 32, 28)
    out += tspan_block(x + 52, y + 4, 110, [["s", L["label"]]])
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(out)}</svg>'
doc = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Akış Şeması</title>
<style>@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&display=swap');
html,body{{margin:0;background:#999}} svg{{display:block}}</style></head><body>{svg}</body></html>"""
(HERE / "onizleme.html").write_text(doc, encoding="utf-8")
print("nodes", len(nodes), "edges", len(edges), "texts", len(texts))
