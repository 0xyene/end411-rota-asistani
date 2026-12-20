# -*- coding: utf-8 -*-
"""Akış şemasının tamamı: Başla -> istek -> senaryo -> veri -> doğrula -> rota -> KPI -> açıkla -> çıktılar -> yeni senaryo?

Asistan.istek(metin) planlamacının her mesajını alır ve bir Yanit sözlüğü döndürür:
  tur = "soru"     : asistan eksik bilgiyi soruyor (akıştaki "Hayır, YZ eksik bilgiyi sorar" oku)
  tur = "sonuc"    : rota hesaplandı; tablo, harita, liste, rapor hazır
  tur = "tasarim"  : yerleşim politikaları karşılaştırıldı; tasarım önerisi hazır
  tur = "bilgi"    : bilgi tabanından cevap (RAG)
Bir sonraki istek önceki senaryoyu temel alır (akıştaki "Evet, YZ yeni senaryoyu kurar" oku).
"""
import random
from pathlib import Path

import pandas as pd

from .cikti import karsilastirma_tablosu, rota_haritasi, sonuc_ozeti, toplama_listesi
from .depo import Depo, erisim_noktalari, yol_noktalari_oku
from .rotalar import problem_kur, tum_yontemler
from .veri import VERI_DIZINI, dalga_dogrula, temiz_dalgalar, veri_yukle
from .yerlesim import (YERLESIMLER, dalgayi_yerlesime_tasi, en_yakin_goz_tablosu, ortak_dalgalar,
                       tasarim_deneyi, tasarim_ozeti, yerlesim_oku)
from .yz import LLM, BilgiTabani, rapor_yaz, senaryo_cikar, soru_cevapla

BILGI_DIZINI = VERI_DIZINI.parent / "bilgi"


class Asistan:
    def __init__(self, api_key=None, io=None):
        self.veri = veri_yukle()
        self.depo = Depo(self.veri["raf"], yol_noktalari_oku(VERI_DIZINI / "Support_Points_Navigation.csv"))
        if io is None:   # I/O noktası veriden çıkarılır (bkz. Depo.io_tahmin)
            ded = pd.read_csv(VERI_DIZINI / "Dedicated_Storage.csv", sep=";", encoding="utf-8-sig")
            io, self.io_tablosu = self.depo.io_tahmin(ded)
        self.io = io
        self.temiz = temiz_dalgalar(self.veri)
        self.llm = LLM(api_key)
        self.bilgi = BilgiTabani(BILGI_DIZINI)
        self._urun_goz = {}          # yerleşim -> ürün başına seçilen göz (önbellek)
        self.senaryo = None          # son geçerli senaryo
        self.bekleyen = None         # onay bekleyen senaryo
        self.gecmis = []             # (rol, metin) konuşma kaydı

    # ---------------------------------------------------------- veri yardımcıları
    def dalga_satirlari(self, dalga, yerlesim="orijinal"):
        satir = self.veri["dalga"][self.veri["dalga"]["dalga"] == dalga].sort_values("sira")
        if yerlesim == "orijinal":
            return satir
        if yerlesim not in self._urun_goz:
            self._urun_goz[yerlesim] = en_yakin_goz_tablosu(yerlesim_oku(VERI_DIZINI, yerlesim), self.depo, self.io)
        return dalgayi_yerlesime_tasi(satir, self._urun_goz[yerlesim], self.depo.raf)

    def ornek_dalgalar(self, n=3, tohum=11):
        return random.Random(tohum).sample(self.temiz, n)

    # ---------------------------------------------------------- ana giriş
    def istek(self, metin):
        self.gecmis.append(("planlamaci", metin))
        senaryo, kaynak = senaryo_cikar(metin, self.llm, onceki=self.bekleyen or self.senaryo)
        yanit = self._yonlendir(senaryo, kaynak, metin)
        yanit["senaryo"], yanit["senaryo_kaynagi"] = senaryo, kaynak
        self.gecmis.append(("asistan", yanit.get("mesaj", "")))
        return yanit

    def _yonlendir(self, senaryo, kaynak, metin):
        niyet = senaryo["niyet"]
        if niyet not in ("onay", "red"):
            self.bekleyen = None          # yanıtlanmayan soru düşer; eski dalga sonradan çalışmaz
        if niyet == "onay" and self.bekleyen:
            s, self.bekleyen = self.bekleyen, None
            return self.calistir(s, eksikleri_cikar=True)
        if niyet in ("onay", "red") and not self.bekleyen:
            return {"tur": "soru", "mesaj": "Şu an onay bekleyen bir soru yok. Hangi dalgayı planlayalım?"}
        if niyet == "red" and self.bekleyen:
            self.bekleyen = None
            oneriler = ", ".join(map(str, self.ornek_dalgalar()))
            return {"tur": "soru", "mesaj": f"Tamam, bu dalgayı bıraktım. Tüm kayıtları temiz bir dalga deneyebiliriz: {oneriler}."}
        if niyet == "soru":
            cevap, parcalar, k = soru_cevapla(metin, self.bilgi, self.llm)
            return {"tur": "bilgi", "mesaj": cevap, "kaynaklar": parcalar, "cevap_kaynagi": k}
        if niyet == "yerlesim_karsilastir":
            return self.tasarim(senaryo)
        # niyet == "rota"
        if not 0.1 <= float(senaryo.get("yuruyus_hizi") or 0) <= 5:
            return {"tur": "soru", "mesaj": f"Yürüme hızı {senaryo.get('yuruyus_hizi')} m/s olamaz. "
                                            "0,1 ile 5 m/s arasında bir değer yazar mısınız? (varsayılan 1,0)"}
        if not 0 <= float(senaryo.get("toplama_suresi") or 0) <= 600:
            return {"tur": "soru", "mesaj": "Adet başına toplama süresi 0 ile 600 saniye arasında olmalı. (varsayılan 10)"}
        if not 1 <= int(senaryo.get("kapasite") or 0) <= 500:
            return {"tur": "soru", "mesaj": f"Araba kapasitesi {senaryo.get('kapasite')} adet olamaz. "
                                            "1 ile 500 arasında bir değer yazar mısınız? (varsayılan 27)"}
        if not senaryo.get("dalga"):
            oneriler = ", ".join(map(str, self.ornek_dalgalar()))
            soru = senaryo.get("eksik_bilgi") or "Hangi toplama dalgasını planlayalım?"
            return {"tur": "soru", "mesaj": f"{soru} Örnek dalgalar: {oneriler}."}
        return self.calistir(senaryo)

    # ---------------------------------------------------------- rota senaryosu
    def calistir(self, senaryo, eksikleri_cikar=False):
        """Doğrula -> toplama noktaları -> problem -> çöz -> KPI -> açıkla."""
        satirlar = self.dalga_satirlari(senaryo["dalga"], senaryo["yerlesim"])
        if senaryo["yerlesim"] == "orijinal":
            kontrol = dalga_dogrula(self.veri, senaryo["dalga"])
        else:
            sorunlu = satirlar[~satirlar["planda_var"]]
            kontrol = {"tutarli": sorunlu.empty and not satirlar.empty, "sorunlu_adet": len(sorunlu),
                       "tur": "dalga_yok" if satirlar.empty else ("eksik_konum" if len(sorunlu) else "tamam"),
                       "sorunlar": ([f"{senaryo['dalga']} numaralı dalga veride yok."] if satirlar.empty else
                                    [f"{len(sorunlu)} adetin ürünü bu yerleşimde 1-2. katta yok."] if len(sorunlu) else [])}
        # "Tutarlı mı?" kararı
        if kontrol["tur"] == "dalga_yok":
            oneriler = ", ".join(map(str, self.ornek_dalgalar()))
            return {"tur": "soru", "mesaj": f"{senaryo['dalga']} numaralı dalgayı veride bulamadım. Şu dalgalardan birini deneyebilirsiniz: {oneriler}."}
        if not kontrol["tutarli"] and not eksikleri_cikar:
            self.bekleyen = senaryo
            kalan = len(satirlar) - kontrol["sorunlu_adet"]
            return {"tur": "soru", "kontrol": kontrol,
                    "mesaj": " ".join(kontrol["sorunlar"]) +
                    f" Bu adetler elle toplama ağında değil (raf gözü olmayan alan ya da forklift katı). "
                    f"Bunları rotadan çıkarıp kalan {kalan} adetle devam edeyim mi? (evet / hayır)"}
        satirlar = satirlar[satirlar["planda_var"] & satirlar["kat"].isin([1, 2])]   # 3-4. kat forklift bölgesi
        if satirlar.empty:
            self.bekleyen = None
            oneriler = ", ".join(map(str, self.ornek_dalgalar()))
            return {"tur": "soru", "mesaj": f"{senaryo['dalga']} numaralı dalgada elle toplanabilir adet kalmadı. "
                                            f"Tüm kayıtları temiz bir dalga deneyebiliriz: {oneriler}."}
        noktalar = erisim_noktalari(self.depo, satirlar)
        P = problem_kur(self.depo, self.io, noktalar, senaryo["kapasite"])
        R = tum_yontemler(P, self.depo)
        tablo = karsilastirma_tablosu(R, P, senaryo["yuruyus_hizi"], senaryo["toplama_suresi"])
        secilen = senaryo["yontem"]
        ozet = sonuc_ozeti(senaryo, R, P, tablo, secilen)
        rapor, kaynaklar, rapor_kaynagi, supheli = rapor_yaz(ozet, self.bilgi, self.llm)
        liste = toplama_listesi(P, R[secilen], satirlar, self.depo)
        self.senaryo = dict(senaryo, niyet="rota", eksik_bilgi="")
        mesaj = (f"{senaryo['dalga']} numaralı dalga · {YERLESIMLER[senaryo['yerlesim']]} yerleşim · kapasite {senaryo['kapasite']}: "
                 f"{P['toplam_adet']} adet, {ozet['durak_sayisi']} durak. "
                 f"{ozet['secilen_yontem']} rotası {ozet['secilen_mesafe_m']} m ({ozet['tur_sayisi']} tur).")
        if kontrol["sorunlu_adet"]:
            mesaj += f" {kontrol['sorunlu_adet']} adet rotadan çıkarıldı."
        return {"tur": "sonuc", "mesaj": mesaj, "P": P, "R": R, "tablo": tablo, "ozet": ozet, "liste": liste,
                "rapor": rapor, "rapor_kaynagi": rapor_kaynagi, "rapor_kaynaklari": kaynaklar,
                "supheli_sayilar": supheli, "satirlar": satirlar, "kontrol": kontrol}

    def harita(self, yanit, yontem=None, ax=None):
        """Sonuç yanıtındaki bir yöntemin rotasını çizer."""
        yontem = yontem or yanit["senaryo"]["yontem"]
        r = yanit["R"][yontem]
        from .cikti import YONTEM_ADI
        return rota_haritasi(self.depo, yanit["P"], r, baslik=f"Dalga {yanit['senaryo']['dalga']} · {YONTEM_ADI[yontem]}",
                             ax=ax, s_shape_ara=r.get("ara_noktalar"))

    # ---------------------------------------------------------- tasarım önerisi
    def tasarim(self, senaryo, onceden=None, ilerleme=None):
        """Dört yerleşim + mevcut yerleşim, aynı dalgalarla. Dönüş: pivot tablo ve öneri."""
        if onceden is not None:
            deney = onceden
        else:
            if not hasattr(self, "_ortak"):
                self._ortak = ortak_dalgalar(self)
            n = max(5, min(int(senaryo.get("deney_dalga_sayisi") or 100), 200, len(self._ortak)))   # arayüz donmasın
            dalgalar = random.Random(11).sample(self._ortak, n)
            deney = tasarim_deneyi(self, dalgalar, kapasite=senaryo["kapasite"], ilerleme=ilerleme)
        pivot, (en_yer, en_yontem) = tasarim_ozeti(deney)
        mevcut = pivot.loc["orijinal", "wms"] if "orijinal" in pivot.index and "wms" in pivot.columns else None
        en = pivot.loc[en_yer, en_yontem]
        from .cikti import YONTEM_ADI, iyilesme
        mesaj = (f"{deney['dalga'].nunique()} dalgada en kısa ortalama rota: **{YERLESIMLER[en_yer]}** yerleşim + "
                 f"**{YONTEM_ADI[en_yontem]}**, dalga başına {en:.1f} m.")
        if mevcut:
            mesaj += f" Bugünkü uygulama (mevcut yerleşim + WMS sırası) {mevcut:.1f} m; azalma %{iyilesme(mevcut, en):.1f}."
        self.senaryo = dict(senaryo, niyet="rota") if senaryo.get("dalga") else self.senaryo
        return {"tur": "tasarim", "mesaj": mesaj, "deney": deney, "pivot": pivot, "en_iyi": (en_yer, en_yontem)}
