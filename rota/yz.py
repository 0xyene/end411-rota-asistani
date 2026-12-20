# -*- coding: utf-8 -*-
"""YZ ADIMLARI: isteği senaryoya çevir, sonucu açıkla, soruları bilgi tabanından cevapla.

Akış şemasındaki turuncu kutular:
  "İsteği senaryoya çevir"  -> senaryo_cikar()   (LLM: dalga, yerleşim, kapasite, yöntem)
  "Sonucu açıkla"           -> rapor_yaz()       (LLM: Türkçe rapor ve öneri)
  "YZ eksik bilgiyi sorar"  -> senaryo['eksik_bilgi'] doluysa asistan soru sorar
Ek: bilgi tabanı (RAG) -> BilgiTabani + soru_cevapla()

Rotayı dil modeli bulmaz. LLM yalnızca metni yapıya çevirir ve hazır sayıları yorumlar.
Erişim sırası: Claude Code CLI (Pro aboneliği, varsayılan) → ücretli API (yalnızca açık seçimle) → kural tabanlı yedek.
"""
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

# Görev başına model ve effort: işin zorluğuna göre seçildi, gereğinden büyük model kullanılmaz.
#   senaryo: kısa Türkçe cümle -> sabit JSON şeması. Basit çıkarım -> Haiku, effort low.
#   soru   : hazır 3 bilgi tabanı parçasından kısa, kaynaklı cevap -> Haiku, effort low.
#   rapor  : sayıları yorumlayan, rotayı anlatan Türkçe metin -> Sonnet, effort medium.
#   Opus gerekmez: zor kısım (en kısa rota) Gurobi'dedir. Ortam değişkeniyle değiştirilebilir: END411_MODEL_RAPOR=opus
GOREVLER = {
    "senaryo": {"cli": "haiku", "api": "claude-haiku-5-5", "effort": "low", "max_tokens": 4000},
    "soru": {"cli": "haiku", "api": "claude-haiku-5-5", "effort": "low", "max_tokens": 4000},
    "rapor": {"cli": "sonnet", "api": "claude-sonnet-5-5", "effort": "medium", "max_tokens": 8000},
}
_API_ADI = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
for _g, _a in GOREVLER.items():          # isteğe bağlı geçersiz kılma: END411_MODEL_SENARYO=sonnet gibi
    _m = os.environ.get(f"END411_MODEL_{_g.upper()}")
    if _m in _API_ADI:
        _a["cli"], _a["api"] = _m, _API_ADI[_m]

VARSAYILAN_SENARYO = {
    "niyet": "rota", "dalga": 0, "yerlesim": "orijinal", "kapasite": 27, "yontem": "gurobi",
    "yuruyus_hizi": 1.0, "toplama_suresi": 10.0, "deney_dalga_sayisi": 100,
    "eksik_bilgi": "", "ozet": "",
}

# ------------------------------------------------------------------ PROMPTLAR
# Notebook kuralı: araçta kullanılan tüm promptlar burada, açık metin olarak durur.

SENARYO_SISTEM = """Sen bir depo sipariş toplama planlama asistanısın.
Görevin: planlamacının Türkçe isteğini, verilen JSON şemasına uyan bir senaryoya çevirmek.

Alanlar:
- niyet: "rota" (bir dalganın rotasını hesapla), "yerlesim_karsilastir" (yerleşim politikalarını karşılaştır / tasarım önerisi),
  "soru" (yöntem, veri ya da varsayım hakkında bilgi sorusu), "onay" (asistanın sorusuna evet), "red" (asistanın sorusuna hayır).
- dalga: toplama dalgası numarası (tam sayı). İstekte yoksa ve önceki senaryoda da yoksa 0 yaz.
- yerlesim: "orijinal" (mevcut WMS konumları), "random", "class_based" (ABC), "dedicated" (sabit göz), "hybrid" (karma).
- kapasite: araba kapasitesi, adet. Varsayılan 27.
- yontem: "gurobi" (en kısa / optimal), "2opt", "nn" (en yakın komşu), "sshape", "wms" (mevcut sıra). Varsayılan "gurobi".
- yuruyus_hizi: m/s, varsayılan 1.0.  toplama_suresi: adet başına saniye, varsayılan 10.
- deney_dalga_sayisi: yerleşim karşılaştırmasında kullanılacak dalga sayısı, varsayılan 100.
- eksik_bilgi: niyet "rota" ise ve dalga numarası bilinmiyorsa planlamacıya sorulacak kısa Türkçe soru. Aksi halde "".
- ozet: senaryoyu tek cümleyle Türkçe özetle.

Kurallar:
1. Önceki senaryo verilmişse, kullanıcının değiştirmediği alanları önceki senaryodan al ("aynısını dedicated için yap" gibi).
2. Bir değeri uydurma. İstekte ve önceki senaryoda olmayan alan için varsayılanı kullan.
3. "en kısa", "optimal", "en iyi rota" ifadeleri yontem = "gurobi" demektir.
4. "ABC", "sınıf tabanlı" = class_based; "sabit", "adanmış" = dedicated; "karma", "hibrit" = hybrid; "rastgele" = random; "mevcut", "şu anki" = orijinal.
"""

RAPOR_SISTEM = """Sen bir endüstri mühendisliği asistanısın. Depo planlamacısına sipariş toplama rotası sonucunu açıklıyorsun.
Sana JSON olarak hesaplanmış sayılar ve bilgi tabanından alıntılar verilecek.

Kurallar:
1. Yalnızca verilen sayıları kullan. Yeni sayı hesaplama (fark, toplam, oran dahil), yuvarlama dışında sayı değiştirme,
   tahmin uydurma. Gereken farklar JSON'da hazır verilmiştir (fark_wms_m, fark_sshape_m, sure_farki_*).
2. Türkçe, kısa ve net cümleler kur (bir cümle en fazla 25 kelime). Teknik terimi ilk kullanımda açıkla.
3. Bilgi tabanından bir bilgi kullanırsan cümlenin sonuna [kaynak adı] yaz.
4. Şu başlıkları kullan (Markdown, ### ile):
   ### Sonuç  – hangi rota önerildi, kaç metre, kaç tur, optimal mi (MIP gap).
   ### Kazanç – WMS sırası ve S-shape'e göre iyileşme yüzdeleri ve süre farkı.
   ### Rota neden böyle – rota_sirasi alanındaki koridor sırasını kullanarak rotanın depoda nasıl ilerlediğini ve neden
       daha kısa olduğunu açıkla (koridor harfi konum kodunun ilk harfidir; I/O noktası orta ara koridordadır).
   ### Öneri – planlamacı ne yapmalı; veri sınırlarını (ör. referans mesafe tahminidir) bir cümleyle belirt.
"""

SORU_SISTEM = """Sen bir depo rota optimizasyonu asistanısın. Planlamacının sorusunu yalnızca verilen bilgi tabanı alıntılarına dayanarak Türkçe cevapla.
Kurallar:
1. Alıntılarda olmayan bir bilgiyi ekleme. Cevap alıntılarda yoksa "Bilgi tabanında bu konuda bilgi yok." yaz.
2. Her bilgi cümlesinin sonuna kaynağını [dosya § başlık] biçiminde yaz.
3. En fazla 6 kısa cümle kullan.
"""

SENARYO_SEMASI = {
    "type": "object",
    "properties": {
        "niyet": {"type": "string", "enum": ["rota", "yerlesim_karsilastir", "soru", "onay", "red"]},
        "dalga": {"type": "integer"},
        "yerlesim": {"type": "string", "enum": ["orijinal", "random", "class_based", "dedicated", "hybrid"]},
        "kapasite": {"type": "integer"},
        "yontem": {"type": "string", "enum": ["gurobi", "2opt", "nn", "sshape", "wms"]},
        "yuruyus_hizi": {"type": "number"},
        "toplama_suresi": {"type": "number"},
        "deney_dalga_sayisi": {"type": "integer"},
        "eksik_bilgi": {"type": "string"},
        "ozet": {"type": "string"},
    },
    "required": list(VARSAYILAN_SENARYO.keys()),
    "additionalProperties": False,
}


# ------------------------------------------------------------------ LLM istemcisi
def claude_cli_bul(acik_yol=None):
    """Claude Code komut satırını bulur. Sıra: verilen yol, END411_CLAUDE_CLI, PATH, bilinen kurulum yerleri.
    Masaüstü uygulamasının içindeki kopya kullanılmaz (ayrı giriş ister, yolu sürüme göre değişir)."""
    import shutil
    adaylar = [acik_yol, os.environ.get("END411_CLAUDE_CLI"), shutil.which("claude"),
               os.path.expanduser("~/.local/bin/claude"), os.path.expanduser("~/.claude/local/claude")]
    for yol in adaylar:
        if yol and os.path.isfile(yol) and os.access(yol, os.X_OK):
            return yol
    return None


class LLM:
    """Claude'a erişim. Üç mod:

    1. "cli"  : VARSAYILAN. Claude Code komut satırı (`claude -p`), Pro/Max aboneliğiyle giriş yapılmış olmalı.
                Çağrılar aboneliğin kullanım limitinden düşer; API anahtarı gerekmez, ek fatura yoktur.
    2. "api"  : Anthropic API. Yalnızca açık seçimle: arayüzde anahtar girilirse (api_key) ya da END411_LLM=api ise.
                Ortamda ANTHROPIC_API_KEY bulunması tek başına ücretli API'ye geçirmez.
    3. yedek  : ikisi de yoksa etkin=False olur ve kural tabanlı fonksiyonlar çalışır.
    """

    def __init__(self, api_key=None, cli=None):
        self.istemci = None
        self.cli = None
        self.mod = "yedek"
        self.son_hata = None
        api_secildi = bool(api_key) or os.environ.get("END411_LLM") == "api"
        if api_secildi:
            anahtar = api_key or os.environ.get("ANTHROPIC_API_KEY")
            if anahtar:
                try:
                    import anthropic
                    self.istemci = anthropic.Anthropic(api_key=anahtar,
                                                       base_url=os.environ.get("END411_BASE_URL", "https://api.anthropic.com"))
                    self.mod = "api"
                except ImportError:
                    self.son_hata = "anthropic paketi kurulu değil"
            else:
                self.son_hata = "END411_LLM=api seçili ama API anahtarı yok"
        if self.mod == "yedek" and os.environ.get("END411_LLM") != "yedek":
            self.cli = claude_cli_bul(cli)
            if self.cli:
                self.mod = "cli"

    @property
    def etkin(self):
        return self.mod in ("api", "cli")

    @property
    def aciklama(self):
        modeller = ", ".join(f"{g}: {a['cli']}/{a['effort']}" for g, a in GOREVLER.items())
        return {"api": f"Claude API, ücretli ({modeller})",
                "cli": f"Claude Code CLI, Pro abonelik limiti ({modeller})",
                "yedek": "kural tabanlı yedek"}[self.mod]

    def _cli_cagir(self, sistem, kullanici, sema, ayar):
        """`claude -p` ile tek çağrı. Araç kullanımı kapalı, oturum kaydedilmez, MCP sunucuları yüklenmez.
        Alt süreç API anahtarı görmez; böylece çağrı hiçbir zaman ücretli API'ye düşmez."""
        import subprocess
        import tempfile
        komut = [self.cli, "-p", kullanici, "--model", ayar["cli"], "--effort", ayar["effort"], "--system-prompt", sistem,
                 "--output-format", "json", "--no-session-persistence", "--tools", "", "--strict-mcp-config"]
        if sema is not None:
            komut += ["--json-schema", json.dumps(sema)]
        ortam = {k: v for k, v in os.environ.items()
                 if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")}
        try:
            with tempfile.TemporaryDirectory() as bos_klasor:      # proje dosyaları bağlama girmesin
                sonuc = subprocess.run(komut, capture_output=True, text=True, timeout=180, cwd=bos_klasor, env=ortam)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Claude Code 180 saniyede cevap vermedi")
        except OSError as hata:
            self.mod = "yedek"
            raise RuntimeError(f"Claude Code çalıştırılamadı: {hata}")
        try:
            veri = json.loads(sonuc.stdout)
        except (json.JSONDecodeError, TypeError):
            raise RuntimeError(f"Claude Code geçersiz çıktı verdi (çıkış kodu {sonuc.returncode}): "
                               f"{(sonuc.stderr or sonuc.stdout or '').strip()[:200]}")
        if veri.get("is_error") or sonuc.returncode != 0:
            if veri.get("api_error") == "no_credential":       # giriş yok: bu oturumda bir daha deneme
                self.mod = "yedek"
                raise RuntimeError("Claude Code'a giriş yapılmamış. Terminalde `claude` yazıp /login ile giriş yapın.")
            raise RuntimeError(f"Claude Code hatası: {str(veri.get('result'))[:200]}")
        if sema is not None:
            yapili = veri.get("structured_output")
            if isinstance(yapili, dict):
                return yapili
            try:
                return json.loads(veri.get("result") or "")
            except json.JSONDecodeError:
                raise RuntimeError("Claude Code JSON şemasına uyan bir cevap vermedi")
        return veri.get("result") or ""

    def cagir(self, sistem, kullanici, sema=None, gorev="senaryo"):
        """Tek bir Claude çağrısı. Model ve effort GOREVLER tablosundan gelir.
        sema verilirse cevap o JSON şemasına uyar (structured outputs)."""
        ayar = GOREVLER[gorev]
        if self.mod == "cli":
            return self._cli_cagir(sistem, kullanici, sema, ayar)
        output_config = {"effort": ayar["effort"]}
        if sema is not None:
            output_config["format"] = {"type": "json_schema", "schema": sema}
        cevap = self.istemci.messages.create(
            model=ayar["api"], max_tokens=ayar["max_tokens"], system=sistem,
            messages=[{"role": "user", "content": kullanici}],
            output_config=output_config,
        )
        if cevap.stop_reason == "refusal":
            raise RuntimeError("Model isteği reddetti")
        metin = next(b.text for b in cevap.content if b.type == "text")
        return json.loads(metin) if sema is not None else metin


# ------------------------------------------------------------------ 1) İsteği senaryoya çevir
def _kucuk(metin):
    return metin.replace("I", "ı").replace("İ", "i").lower()


def kural_tabanli_senaryo(metin, onceki=None):
    """Yedek ayrıştırıcı: LLM yokken anahtar kelime ve düzenli ifadelerle senaryo çıkarır."""
    s = dict(onceki or VARSAYILAN_SENARYO)
    s["eksik_bilgi"] = ""
    t = _kucuk(metin)
    kisa = len(t.split()) <= 4
    if kisa and re.search(r"\b(evet|tamam|olur|devam|çıkar|cikar)\b", t):
        s["niyet"] = "onay"
    elif kisa and re.search(r"\b(hayır|hayir|vazgeç|iptal)\b", t):
        s["niyet"] = "red"
    elif re.search(r"(yerleşim|yerlesim|politika)", t) and (
            re.search(r"(karşılaştır|karsilastir|kıyasla|kiyasla)", t)
            or (re.search(r"(hangi|öner|oner|en iyi)", t) and not re.search(r"\b\d{5}\b", t))):
        s["niyet"] = "yerlesim_karsilastir"
    elif ("?" in t or re.search(r"\b(nedir|neden|nasıl|ne demek|açıkla|anlat)\b", t)) and not re.search(r"\b\d{5}\b", t):
        s["niyet"] = "soru"
    else:
        s["niyet"] = "rota"

    m = re.search(r"\b(\d{5})\b(?!\s*(adet|m\b|metre|sn|saniye))", t)   # dalga numaraları 5 hanelidir
    if m:
        s["dalga"] = int(m.group(1))
    m = (re.search(r"(?:kapasite\w*|araba\w*|capacity)[^a-zçğıöşü\d]{0,3}(\d{1,3})\b(?!\s*-?\s*opt)", t)
         or re.search(r"\b(\d{1,3})\s*adet", t))
    if m:
        s["kapasite"] = int(m.group(1))
    for kelime, ad in (("rastgele", "random"), ("random", "random"), ("abc", "class_based"), ("sınıf", "class_based"),
                       ("class", "class_based"), ("dedicated", "dedicated"), ("sabit", "dedicated"), ("adanmış", "dedicated"),
                       ("hybrid", "hybrid"), ("hibrit", "hybrid"), ("karma", "hybrid"), ("mevcut yerleşim", "orijinal"),
                       ("orijinal", "orijinal")):
        if kelime in t:
            s["yerlesim"] = ad
    for kelime, ad in (("s-shape", "sshape"), ("s shape", "sshape"), ("2-opt", "2opt"), ("2opt", "2opt"),
                       ("en yakın komşu", "nn"), ("wms", "wms"), ("mevcut sıra", "wms"), ("gurobi", "gurobi"),
                       ("en kısa", "gurobi"), ("optimal", "gurobi"), ("en iyi rota", "gurobi")):
        if kelime in t:
            s["yontem"] = ad
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*m/s", t)
    if m:
        s["yuruyus_hizi"] = float(m.group(1).replace(",", "."))
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(sn|saniye)", t)
    if m:
        s["toplama_suresi"] = float(m.group(1).replace(",", "."))
    m = re.search(r"\b(\d{1,4})\s*dalga", t)
    if m and s["niyet"] == "yerlesim_karsilastir":
        s["deney_dalga_sayisi"] = int(m.group(1))
    if s["niyet"] == "rota" and not s["dalga"]:
        s["eksik_bilgi"] = "Hangi toplama dalgasını planlayalım? Dalga numarasını yazar mısınız?"
    s["ozet"] = (f"{s['dalga']} numaralı dalga, {s['yerlesim']} yerleşim, {s['kapasite']} adetlik araba, yöntem {s['yontem']}."
                 if s["niyet"] == "rota" else f"Niyet: {s['niyet']}.")
    return s


def senaryo_cikar(metin, llm, onceki=None):
    """'İsteği senaryoya çevir' adımı. Dönüş: (senaryo sözlüğü, kaynak: 'llm' ya da 'kural')."""
    if llm is not None and llm.etkin:
        try:
            kullanici = f"Önceki senaryo: {json.dumps(onceki, ensure_ascii=False) if onceki else 'yok'}\n\nPlanlamacının isteği: {metin}"
            s = llm.cagir(SENARYO_SISTEM, kullanici, sema=SENARYO_SEMASI, gorev="senaryo")
            return s, "llm"
        except Exception as hata:                  # ağ, kota, ret: yedeğe dön
            llm.son_hata = str(hata)
    return kural_tabanli_senaryo(metin, onceki), "kural"


# ------------------------------------------------------------------ Bilgi tabanı (RAG)
def _kokler(metin):
    """Basit Türkçe kök: küçük harf, harf dışını at, ilk 6 harf (ekleri kabaca keser)."""
    return [k[:6] for k in re.findall(r"[a-zçğıöşü0-9]+", _kucuk(metin)) if len(k) > 1]


class BilgiTabani:
    """bilgi/*.md dosyalarını '## ' başlıklarından parçalara böler ve BM25 ile arar."""

    def __init__(self, klasor):
        self.parcalar = []
        for dosya in sorted(Path(klasor).glob("*.md")):
            metin = dosya.read_text(encoding="utf-8")
            baslik_dosya = metin.splitlines()[0].lstrip("# ").strip()
            for blok in re.split(r"\n## ", metin)[1:]:
                baslik, _, govde = blok.partition("\n")
                self.parcalar.append({"kaynak": f"{dosya.stem} § {baslik.strip()}",
                                      "metin": f"{baslik_dosya} — {baslik.strip()}: {govde.strip()}"})
        self.belgeler = [_kokler(p["metin"]) for p in self.parcalar]
        self.ort_uzunluk = sum(map(len, self.belgeler)) / max(1, len(self.belgeler))
        df = Counter(k for b in self.belgeler for k in set(b))
        N = len(self.belgeler)
        self.idf = {k: math.log(1 + (N - n + 0.5) / (n + 0.5)) for k, n in df.items()}

    def ara(self, sorgu, k=3, k1=1.5, b=0.75):
        q = _kokler(sorgu)
        puanlar = []
        for i, belge in enumerate(self.belgeler):
            tf = Counter(belge)
            p = sum(self.idf.get(t, 0) * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(belge) / self.ort_uzunluk))
                    for t in q if t in tf)
            puanlar.append((p, i))
        puanlar.sort(reverse=True)
        return [dict(self.parcalar[i], puan=round(p, 2)) for p, i in puanlar[:k] if p > 0]


def soru_cevapla(soru, bilgi, llm):
    """Bilgi tabanından en ilgili 3 parçayı bulur; LLM varsa onlara dayanarak cevaplar."""
    parcalar = bilgi.ara(soru, k=3)
    if not parcalar:
        return "Bilgi tabanında bu konuda bilgi yok.", parcalar, "kural"
    if llm is not None and llm.etkin:
        try:
            baglam = "\n\n".join(f"[{p['kaynak']}]\n{p['metin']}" for p in parcalar)
            return llm.cagir(SORU_SISTEM, f"Alıntılar:\n{baglam}\n\nSoru: {soru}", gorev="soru"), parcalar, "llm"
        except Exception as hata:
            llm.son_hata = str(hata)
    cevap = "\n\n".join(f"**[{p['kaynak']}]** {p['metin']}" for p in parcalar[:2])
    return cevap, parcalar, "kural"


# ------------------------------------------------------------------ 2) Sonucu açıkla
KONUM_KODU = re.compile(r"\b[A-R]-\d{2}-\d{2}\b")


def _sayilar(metin):
    """Metindeki sayıları (işaretiyle ve yazılan ondalık basamak sayısıyla) çıkarır. Konum kodları (H-06-13) sayı sayılmaz."""
    metin = KONUM_KODU.sub(" ", metin)
    metin = re.sub(r"\[[^\]]*\]", " ", metin)          # kaynak etiketleri: [05_kpi § ...]
    sonuc = []
    for isaret, s in re.findall(r"(-|%-|−)?(\d+(?:[.,]\d+)*)", metin):
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):          # 1.234,5 biçimi
            s = s.replace(".", "")
        s = s.replace(",", ".")
        ondalik = len(s.split(".")[1]) if "." in s else 0
        try:
            deger = float(s)
        except ValueError:
            continue
        sonuc.append((-deger if isaret else deger, ondalik))
    return sonuc


def sayi_kontrol(rapor, gercekler):
    """Rapordaki her sayıyı hesaplanan sayısal alanlarla karşılaştırır.

    Bir sayı, yazıldığı basamağa yuvarlandığında hesaplanan bir değere eşitse geçer (ör. 7,1 → 7 geçer, 23 ≠ 1,6).
    Yalnızca sayısal alanlar kullanılır; metin alanlarındaki rakamlar (göz kodları gibi) izinli sayılmaz.
    1–3 arası tam sayılar sıra sözcükleri olabileceği için atlanır.
    Dönüş: doğrulanamayan sayıların listesi. Boş liste = kontrol edilen tüm sayılar hesaplanan sonuçlarla eşleşiyor.
    """
    izinli = set()

    def topla(d):
        if isinstance(d, dict):
            for v in d.values():
                topla(v)
        elif isinstance(d, (list, tuple)):
            for v in d:
                topla(v)
        elif isinstance(d, (int, float)) and not isinstance(d, bool):
            izinli.add(float(d))
            izinli.add(-float(d))
    topla(gercekler)
    supheli = []
    for s, ondalik in _sayilar(rapor):
        if ondalik == 0 and 0 <= s <= 3:
            continue
        pay = 0.5 * 10 ** (-ondalik) + 1e-9
        if not any(abs(s - g) <= pay for g in izinli):
            supheli.append(s)
    return supheli


def sablon_rapor(ozet):
    """LLM yokken kullanılan kural tabanlı rapor. Cümleler sayıların işaretine göre seçilir."""
    o = ozet

    def karsilastir(ad, ref_m, yuzde):
        if abs(yuzde) < 0.5:
            return f"{ad} ile aynı düzeyde: {ad} {ref_m} m, seçilen rota {o['secilen_mesafe_m']} m."
        if yuzde > 0:
            return f"{ad} {ref_m} m yürür. Seçilen rota %{yuzde} daha kısadır."
        return f"{ad} {ref_m} m yürür. Seçilen rota %{abs(yuzde)} daha uzundur."

    satir = ["### Sonuç",
             f"{o['dalga']} numaralı dalga için seçilen yöntem: **{o['secilen_yontem']}**. "
             f"Toplam yürüme {o['secilen_mesafe_m']} m, tur sayısı {o['tur_sayisi']}, toplanacak adet {o['toplam_adet']}."]
    if o.get("optimal"):
        satir.append("Gurobi bu rotanın en kısa rota olduğunu kanıtladı (MIP gap 0).")
    elif o["secilen_mesafe_m"] > o["gurobi_mesafe_m"]:
        satir.append(f"Bu rota optimal değildir. Gurobi rotası {o['gurobi_mesafe_m']} m'dir.")
    satir.append("### Kazanç")
    if o.get("secilen_kod") != "wms":
        satir.append(karsilastir("WMS sırası", o["wms_mesafe_m"], o["iyilesme_wms_yuzde"]))
    if o.get("secilen_kod") != "sshape":
        satir.append(karsilastir("S-shape", o["sshape_mesafe_m"], o["iyilesme_sshape_yuzde"]))
    satir.append(f"Tahmini süre {o['secilen_sure_dk']} dakikadır.")
    satir.append("### Rota neden böyle")
    sira = "; ".join(f"tur {t['tur']}: {t['koridor_sirasi']}" for t in o.get("rota_sirasi", []))
    satir.append(f"Rota {o['koridor_sayisi']} koridor harfine uğrar. Koridor sırası: {sira}.")
    if o["secilen_mesafe_m"] < o["sshape_mesafe_m"]:
        satir.append("S-shape, toplama olan her koridoru baştan sona yürür. Seçilen rota ise koridorun yalnızca gerekli kısmına girer.")
    satir += ["### Öneri",
              "Toplayıcı sıralı toplama listesini izlemelidir. WMS referans mesafesi kayıtlı sıradan hesaplanan bir tahmindir; "
              "ölçülmüş yürüme mesafesi değildir."]
    return "\n\n".join(satir)


def rapor_yaz(ozet, bilgi, llm):
    """'Sonucu açıkla' adımı. Dönüş: (rapor metni, kullanılan kaynaklar, kaynak türü, şüpheli sayılar)."""
    parcalar = bilgi.ara(f"{ozet['secilen_yontem']} S-shape WMS iyileşme {ozet['yerlesim']} yerleşim", k=3) if bilgi else []
    if llm is not None and llm.etkin:
        try:
            baglam = "\n\n".join(f"[{p['kaynak']}]\n{p['metin']}" for p in parcalar)
            kullanici = f"Sonuç sayıları (JSON):\n{json.dumps(ozet, ensure_ascii=False, indent=1)}\n\nBilgi tabanı alıntıları:\n{baglam}"
            metin = llm.cagir(RAPOR_SISTEM, kullanici, gorev="rapor")
            return metin, parcalar, "llm", sayi_kontrol(metin, ozet)
        except Exception as hata:
            llm.son_hata = str(hata)
    metin = sablon_rapor(ozet)
    return metin, parcalar, "kural", sayi_kontrol(metin, ozet)
