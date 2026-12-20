# -*- coding: utf-8 -*-
"""ADIM 4: Rotayı optimize et ve referans rotaları hesapla.

Akış şemasındaki kutular:
  "Adet > 27?"                 -> problem_kur() içinde kapasite kontrolü
  "Tek tur (TSP)"              -> gurobi_tsp()
  "Çoklu tur (CVRP)"           -> gurobi_cvrp()
  "Rotayı optimize et"         -> rota_coz()  (Gurobi MILP; büyük örnekte 2-opt)
  "Referans rotalarla karşılaştır" -> wms_rotasi(), s_shape_rotasi()

Gösterim: durak 0 = I/O noktası (depo). Duraklar 1..n = erişim noktaları.
Bir "tur" I/O'dan çıkıp I/O'ya dönen durak listesidir: [3, 1, 4].
"""
import math
import time

import numpy as np

try:
    import gurobipy as gp
    from gurobipy import GRB
    GUROBI_VAR = True
except ImportError:          # Gurobi kurulu değilse sezgiseller çalışır
    GUROBI_VAR = False


# ---------------------------------------------------------------- problem
def problem_kur(depo, io, noktalar, kapasite):
    """Durak listesi ve mesafe matrisini hazırlar.

    noktalar: erisim_noktalari() tablosu (erisim, adet, konumlar, ilk_sira)
    Bir noktadaki adet arabayı aşarsa (adet > kapasite) nokta, kapasiteyi aşmayan
    parçalara bölünür (aynı yerde birden fazla durak).
    """
    if kapasite < 1:
        raise ValueError("Araba kapasitesi en az 1 adet olmalı")
    duraklar = [{"nokta": io, "adet": 0, "konumlar": "I/O", "ilk_sira": -1}]
    for _, r in noktalar.iterrows():
        kalan = int(r["adet"])
        while kalan > 0:
            parca = min(kalan, kapasite)
            duraklar.append({"nokta": r["erisim"], "adet": parca, "konumlar": r["konumlar"], "ilk_sira": r["ilk_sira"]})
            kalan -= parca
    D = depo.mesafe_matrisi([d["nokta"] for d in duraklar])
    toplam = sum(d["adet"] for d in duraklar)
    return {"duraklar": duraklar, "D": D, "kapasite": kapasite, "toplam_adet": toplam,
            "tur_alt_siniri": max(1, math.ceil(toplam / kapasite)) if toplam else 0,
            "cvrp": toplam > kapasite}


def tur_mesafesi(tur, D):
    if not tur:
        return 0.0
    yol = [0] + list(tur) + [0]
    return float(sum(D[a, b] for a, b in zip(yol[:-1], yol[1:])))


def toplam_mesafe(turlar, D):
    return float(sum(tur_mesafesi(t, D) for t in turlar))


def kapasiteye_bol(sira, P):
    """Bir ziyaret sırasını araba dolunca I/O'ya dönülecek şekilde turlara böler."""
    turlar, tur, yuk = [], [], 0
    for i in sira:
        q = P["duraklar"][i]["adet"]
        if tur and yuk + q > P["kapasite"]:
            turlar.append(tur)
            tur, yuk = [], 0
        tur.append(i)
        yuk += q
    if tur:
        turlar.append(tur)
    return turlar


# ---------------------------------------------------------------- sezgiseller
def en_yakin_komsu(P, duraklar=None):
    """En yakın komşu: her adımda en yakın ziyaret edilmemiş durağa git."""
    D = P["D"]
    kalan = set(duraklar if duraklar is not None else range(1, len(P["duraklar"])))
    sira, simdi = [], 0
    while kalan:
        sonraki = min(kalan, key=lambda j: (D[simdi, j], j))
        sira.append(sonraki)
        kalan.remove(sonraki)
        simdi = sonraki
    return sira


def iki_opt(sira, D):
    """2-opt: iki kenarı söküp ters bağlamak turu kısaltıyorsa uygula; iyileşme kalmayana dek."""
    yol = [0] + list(sira) + [0]
    iyilesti = True
    while iyilesti:
        iyilesti = False
        for i in range(1, len(yol) - 2):
            for j in range(i + 1, len(yol) - 1):
                a, b, c, d = yol[i - 1], yol[i], yol[j], yol[j + 1]
                if D[a, c] + D[b, d] < D[a, b] + D[c, d] - 1e-9:
                    yol[i:j + 1] = reversed(yol[i:j + 1])
                    iyilesti = True
    return yol[1:-1]


def bol_en_iyi(sira, P):
    """Prins 'split': dev turu kapasiteye uyan turlara en kısa toplam mesafeyle böler (dinamik programlama)."""
    D, Q = P["D"], P["kapasite"]
    n = len(sira)
    maliyet = [0.0] + [math.inf] * n
    onceki = [0] * (n + 1)
    for i in range(n):
        yuk, ic_yol = 0, 0.0          # ic_yol: sira[i] .. sira[j] arası yürüme
        for j in range(i, n):
            yuk += P["duraklar"][sira[j]]["adet"]
            if yuk > Q:
                break
            if j > i:
                ic_yol += D[sira[j - 1], sira[j]]
            uzunluk_tur = D[0, sira[i]] + ic_yol + D[sira[j], 0]
            if maliyet[i] + uzunluk_tur < maliyet[j + 1]:
                maliyet[j + 1] = maliyet[i] + uzunluk_tur
                onceki[j + 1] = i
    turlar, j = [], n
    while j > 0:
        i = onceki[j]
        turlar.append(sira[i:j])
        j = i
    return turlar[::-1]


def sezgisel_coz(P, iyilestir=True):
    """En yakın komşu (+ 2-opt). Çoklu turda: dev tur -> en iyi bölme -> her tura 2-opt."""
    t0 = time.perf_counter()
    sira = en_yakin_komsu(P)
    if iyilestir:
        sira = iki_opt(sira, P["D"])
    if P["cvrp"]:
        turlar = bol_en_iyi(sira, P)
        if iyilestir:
            turlar = [iki_opt(t, P["D"]) for t in turlar]
    else:
        turlar = [sira] if sira else []
    return {"yontem": "En yakın komşu + 2-opt" if iyilestir else "En yakın komşu",
            "turlar": turlar, "mesafe": toplam_mesafe(turlar, P["D"]),
            "cozum_suresi": time.perf_counter() - t0, "durum": "sezgisel", "gap": None}


# ---------------------------------------------------------------- Gurobi
def gurobi_tsp(P, zaman_siniri=30.0):
    """Tek tur (TSP), simetrik model, alt turlar 'tembel kısıt' (lazy constraint) ile engellenir.

    x[i,j] = 1  <=> toplayıcı i ile j arasında doğrudan yürür (i<j).
    Amaç: min Σ_{i<j} d_ij x_ij.  Derece: Σ_{j≠i} x[min(i,j),max(i,j)] = 2.
    Alt tur: Σ_{i,j∈S, i<j} x_ij ≤ |S|-1, S ⊂ V, 2 ≤ |S| ≤ n-1 (S = V için yazılmaz).
    """
    D = P["D"]
    n = len(P["duraklar"])
    t0 = time.perf_counter()
    if n <= 2:   # 0 veya 1 durak: git-dön
        turlar = [[1]] if n == 2 else []
        return {"yontem": "Gurobi (TSP)", "turlar": turlar, "mesafe": toplam_mesafe(turlar, D),
                "cozum_suresi": 0.0, "durum": "optimal", "gap": 0.0}
    if n == 3:   # 2 durak: tek olası tur
        turlar = [[1, 2]]
        return {"yontem": "Gurobi (TSP)", "turlar": turlar, "mesafe": toplam_mesafe(turlar, D),
                "cozum_suresi": 0.0, "durum": "optimal", "gap": 0.0}

    m = gp.Model("tsp")
    m.Params.OutputFlag = 0
    m.Params.TimeLimit = zaman_siniri
    m.Params.LazyConstraints = 1
    kenarlar = [(i, j) for i in range(n) for j in range(i + 1, n)]
    x = m.addVars(kenarlar, vtype=GRB.BINARY, name="x")
    m.setObjective(gp.quicksum(D[i, j] * x[i, j] for i, j in kenarlar), GRB.MINIMIZE)
    for k in range(n):
        m.addConstr(gp.quicksum(x[min(k, j), max(k, j)] for j in range(n) if j != k) == 2, name=f"derece_{k}")

    def alt_tur_bul(secili):
        """Seçili kenarlardan bağlı bileşenleri bulur."""
        komsu = {i: [] for i in range(n)}
        for i, j in secili:
            komsu[i].append(j)
            komsu[j].append(i)
        gorulen, bilesenler = set(), []
        for s in range(n):
            if s in gorulen:
                continue
            yigin, bilesen = [s], []
            while yigin:
                u = yigin.pop()
                if u in gorulen:
                    continue
                gorulen.add(u)
                bilesen.append(u)
                yigin.extend(komsu[u])
            bilesenler.append(bilesen)
        return bilesenler

    def geri_cagir(model, nerede):
        if nerede == GRB.Callback.MIPSOL:
            deger = model.cbGetSolution(x)
            secili = [k for k, v in deger.items() if v > 0.5]
            for S in alt_tur_bul(secili):
                if len(S) < n:
                    model.cbLazy(gp.quicksum(x[min(i, j), max(i, j)] for i in S for j in S if i < j) <= len(S) - 1)

    # Başlangıç çözümü: 2-opt turu (çözücüye iyi bir üst sınır verir)
    bas = sezgisel_coz(P)["turlar"][0]
    yol = [0] + bas + [0]
    bas_kenar = {(min(a, b), max(a, b)) for a, b in zip(yol[:-1], yol[1:])}
    for k in kenarlar:
        x[k].Start = 1.0 if k in bas_kenar else 0.0

    m.optimize(geri_cagir)
    if m.SolCount == 0:
        return None
    secili = [k for k in kenarlar if x[k].X > 0.5]
    komsu = {i: [] for i in range(n)}
    for i, j in secili:
        komsu[i].append(j)
        komsu[j].append(i)
    tur, onceki, simdi = [], 0, komsu[0][0]
    while simdi != 0:
        tur.append(simdi)
        sonraki = komsu[simdi][0] if komsu[simdi][0] != onceki else komsu[simdi][1]
        onceki, simdi = simdi, sonraki
    turlar = [tur]
    return {"yontem": "Gurobi (TSP)", "turlar": turlar, "mesafe": toplam_mesafe(turlar, D),
            "cozum_suresi": time.perf_counter() - t0,
            "durum": "optimal" if m.Status == GRB.OPTIMAL else "zaman sınırı",
            "gap": float(m.MIPGap)}


def gurobi_cvrp(P, zaman_siniri=30.0):
    """Çoklu tur (CVRP), yönlü model, kapasite ve alt turlar MTZ yük kısıtıyla engellenir.

    x[i,j] = 1  <=> i'den j'ye doğrudan geçilir.  K = tur sayısı (tam sayı).
    u_j ≥ u_i + q_j − Q(1 − x_ij)   (arabadaki yük; alt turları da keser)
    q_i ≤ u_i ≤ Q
    """
    D, Q = P["D"], P["kapasite"]
    n = len(P["duraklar"])
    q = [d["adet"] for d in P["duraklar"]]
    t0 = time.perf_counter()
    m = gp.Model("cvrp")
    m.Params.OutputFlag = 0
    m.Params.TimeLimit = zaman_siniri
    yaylar = [(i, j) for i in range(n) for j in range(n) if i != j]
    x = m.addVars(yaylar, vtype=GRB.BINARY, name="x")
    u = m.addVars(range(1, n), lb=0, ub=Q, name="u")
    K = m.addVar(vtype=GRB.INTEGER, lb=P["tur_alt_siniri"], ub=n - 1, name="K")
    m.setObjective(gp.quicksum(D[i, j] * x[i, j] for i, j in yaylar), GRB.MINIMIZE)
    for i in range(1, n):
        m.addConstr(gp.quicksum(x[i, j] for j in range(n) if j != i) == 1)
        m.addConstr(gp.quicksum(x[j, i] for j in range(n) if j != i) == 1)
        m.addConstr(u[i] >= q[i])
    m.addConstr(gp.quicksum(x[0, j] for j in range(1, n)) == K)
    m.addConstr(gp.quicksum(x[j, 0] for j in range(1, n)) == K)
    for i in range(1, n):
        for j in range(1, n):
            if i != j:
                m.addConstr(u[j] >= u[i] + q[j] - Q * (1 - x[i, j]))
    # Başlangıç çözümü: sezgisel turlar
    bas = sezgisel_coz(P)["turlar"]
    bas_yay = set()
    for t in bas:
        yol = [0] + t + [0]
        bas_yay |= set(zip(yol[:-1], yol[1:]))
    for k in yaylar:
        x[k].Start = 1.0 if k in bas_yay else 0.0
    K.Start = len(bas)
    m.optimize()
    if m.SolCount == 0:
        return None
    sonraki = {}
    for i, j in yaylar:
        if x[i, j].X > 0.5:
            sonraki.setdefault(i, []).append(j)
    turlar = []
    for bas_d in sonraki.get(0, []):
        tur, simdi = [], bas_d
        while simdi != 0:
            tur.append(simdi)
            simdi = sonraki[simdi][0]
        turlar.append(tur)
    return {"yontem": "Gurobi (CVRP)", "turlar": turlar, "mesafe": toplam_mesafe(turlar, D),
            "cozum_suresi": time.perf_counter() - t0,
            "durum": "optimal" if m.Status == GRB.OPTIMAL else "zaman sınırı",
            "gap": float(m.MIPGap)}


def rota_coz(P, zaman_siniri=30.0):
    """'Rotayı optimize et': Gurobi MILP; Gurobi yoksa, model lisans sınırını aşarsa
    ya da süre içinde çözüm bulamazsa en yakın komşu + 2-opt devreye girer."""
    if len(P["duraklar"]) <= 1:
        return {"yontem": "Boş dalga", "turlar": [], "mesafe": 0.0, "cozum_suresi": 0.0, "durum": "optimal", "gap": 0.0}
    if GUROBI_VAR:
        try:
            sonuc = gurobi_cvrp(P, zaman_siniri) if P["cvrp"] else gurobi_tsp(P, zaman_siniri)
            if sonuc is not None:
                return sonuc
        except gp.GurobiError as hata:    # ör. ücretsiz lisansın 2000 değişken sınırı
            yedek = sezgisel_coz(P)
            yedek["durum"] = f"Gurobi hatası ({hata.errno}), 2-opt kullanıldı"
            return yedek
    yedek = sezgisel_coz(P)
    yedek["durum"] = ("Gurobi süre içinde çözüm bulamadı, 2-opt kullanıldı" if GUROBI_VAR
                      else "Gurobi yok, 2-opt kullanıldı")
    return yedek


# ---------------------------------------------------------------- referans rotalar
def wms_rotasi(P):
    """Kayıtlı WMS sırası: duraklar Picking_Wave dosyasındaki ilk görünüş sırasıyla ziyaret edilir.
    Araba dolarsa I/O'ya dönülür."""
    sira = sorted(range(1, len(P["duraklar"])), key=lambda i: (P["duraklar"][i]["ilk_sira"], i))
    turlar = kapasiteye_bol(sira, P)
    return {"yontem": "WMS sırası (mevcut)", "turlar": turlar, "mesafe": toplam_mesafe(turlar, P["D"]),
            "cozum_suresi": 0.0, "durum": "referans", "gap": None}


def _s_shape_sirasi(P, depo, duraklar):
    """S-shape: toplama yapılacak her koridor baştan sona yürünür.

    Sol blok koridorları alttan üste, sonra sağ blok koridorları üstten alta gezilir.
    Her koridora o an bulunulan yere yakın uçtan girilir, öbür uçtan çıkılır.
    Bloğun son koridorunda, geri dönmek daha kısaysa en uzak duraktan geri dönülür.
    Dönüş: (durak sırası, yürünen ara noktalar listesi)
    """
    from collections import defaultdict
    koridor = defaultdict(list)
    for i in duraklar:
        x, y = P["duraklar"][i]["nokta"]
        blok = "sol" if x < 403 else "sag"
        koridor[(blok, y)].append(i)
    sirali = sorted([k for k in koridor if k[0] == "sol"], key=lambda k: k[1]) + \
             sorted([k for k in koridor if k[0] == "sag"], key=lambda k: -k[1])
    io = P["duraklar"][0]["nokta"]
    simdi, sira, ara = io, [], [io]
    for n_k, (blok, y) in enumerate(sirali):
        uc_a, uc_b = ((66.0, y), (403.0, y)) if blok == "sol" else ((403.0, y), (686.0, y))
        giris, cikis = (uc_a, uc_b) if depo.mesafe(simdi, uc_a) <= depo.mesafe(simdi, uc_b) else (uc_b, uc_a)
        isaret = 1 if cikis[0] > giris[0] else -1
        grup = sorted(koridor[(blok, y)], key=lambda i: isaret * P["duraklar"][i]["nokta"][0])
        son_blok_koridoru = (n_k == len(sirali) - 1) or (sirali[n_k + 1][0] != blok)
        hedef = sirali[n_k + 1] if n_k < len(sirali) - 1 else None
        hedef_nokta = io if hedef is None else ((66.0, hedef[1]) if hedef[0] == "sol" else (686.0, hedef[1]))
        tam = depo.mesafe(giris, cikis) + depo.mesafe(cikis, hedef_nokta)
        uzak = P["duraklar"][grup[-1]]["nokta"]
        don = 2 * depo.mesafe(giris, uzak) + depo.mesafe(giris, hedef_nokta)
        sira.extend(grup)
        if son_blok_koridoru and don < tam:      # geri dönüş
            ara += [giris] + [P["duraklar"][i]["nokta"] for i in grup] + [giris]
            simdi = giris
        else:                                     # tam geçiş
            ara += [giris] + [P["duraklar"][i]["nokta"] for i in grup] + [cikis]
            simdi = cikis
    ara.append(io)
    return sira, ara


def s_shape_rotasi(P, depo):
    """S-shape referans rotası; araba dolarsa sıra turlara bölünür ve her tur ayrıca S-shape ile yürünür."""
    sira, _ = _s_shape_sirasi(P, depo, list(range(1, len(P["duraklar"]))))
    turlar_bolum = kapasiteye_bol(sira, P)
    mesafe, ara_listesi, turlar = 0.0, [], []
    for t in turlar_bolum:
        sira_t, ara = _s_shape_sirasi(P, depo, t)      # turun gerçekten yürünen sırası
        mesafe += sum(depo.mesafe(a, b) for a, b in zip(ara[:-1], ara[1:]))
        ara_listesi.append(ara)
        turlar.append(sira_t)
    return {"yontem": "S-shape", "turlar": turlar, "mesafe": float(mesafe), "ara_noktalar": ara_listesi,
            "cozum_suresi": 0.0, "durum": "referans", "gap": None}


def tum_yontemler(P, depo, zaman_siniri=30.0):
    """Karşılaştırma tablosu için dört yöntemi birlikte çalıştırır."""
    return {
        "gurobi": rota_coz(P, zaman_siniri),
        "2opt": sezgisel_coz(P, iyilestir=True),
        "nn": sezgisel_coz(P, iyilestir=False),
        "wms": wms_rotasi(P),
        "sshape": s_shape_rotasi(P, depo),
    }
