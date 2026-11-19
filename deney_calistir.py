"""
deney_calistir.py - Tüm videolar üzerinde deneyleri çalıştırır
==============================================================

Amaç:
    videolar/ klasöründeki, ground-truth'u (GT) bulunan her videoyu dört
    yöntemle takip etmek ve sonuçları GT ile karşılaştırmak:
        CSRT, CSRT+Kalman, KCF, KCF+Kalman

    Tekrarlanabilirlik için başlangıç kutusu (ROI) elle seçilmez; GT'deki
    ilk dolu kareden alınır.

Çıktılar (ciktilar/ klasörüne):
    deney/<video>_<TRACKER>[_kalman].csv          takip tablosu
    deney/<video>_<TRACKER>[_kalman]_olaylar.csv  olay listesi
    deney/<video>_<TRACKER>[_kalman].mp4          işlenmiş video (--video-kaydet ile)
    degerlendirme_sonuclari.csv                   her video ve yöntem için metrikler
    senaryo_ozeti.csv                             senaryo bazında ortalamalar
    kaynak_ozeti.csv                              kaynak türüne göre ortalamalar
                                                  (sentetik / OTB / kendi çekimim)
    grafikler/karsilastirma_*.png                 yöntem karşılaştırma grafikleri
    grafikler/basari_egrisi.png, hassasiyet_egrisi.png
    ornek_kareler/S1_basarili.png, S1_basarisiz.png ...   hata analizi için örnekler

Çalıştırma:
    python deney_calistir.py
    python deney_calistir.py --video-kaydet        (işlenmiş videoları da kaydet)
    python deney_calistir.py --filtre S3           (yalnızca adı S3 içeren videolar)
    python deney_calistir.py --devam               (yalnızca eksik deneyleri çalıştır)
    python deney_calistir.py --sadece-ornekler     (yalnızca örnek kareleri yeniden üret)

Kaldığı yerden devam (--devam):
    Takip CSV'si ciktilar/deney/ altında bulunan ve sonucu önceki
    degerlendirme_sonuclari.csv dosyasında kayıtlı olan deneylerde takip
    yeniden çalıştırılmaz. Metrikler kayıtlı takip CSV'sinden YENİDEN
    hesaplanır (böylece dogrulama.py'ye eklenen yeni metrikler eski koşulara da
    uygulanır); işlem hızı yeniden ölçülemeyeceği için önceki değer kullanılır.
    Özet tablolar, grafikler ve örnek kareler yine tüm deneylerden üretilir.
"""

import argparse
import os
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import dogrulama
import rapor
import veri_seti_listesi
from takip_oturumu import videoyu_isle

CIKTI_KLASORU = "ciktilar"
DENEY_KLASORU = os.path.join(CIKTI_KLASORU, "deney")
GRAFIK_KLASORU = os.path.join(CIKTI_KLASORU, "grafikler")
ORNEK_KLASORU = os.path.join(CIKTI_KLASORU, "ornek_kareler")

# Denenecek yöntemler: (etiket, tracker adı, Kalman açık mı?)
YONTEMLER = [
    ("CSRT", "CSRT", False),
    ("CSRT+Kalman", "CSRT", True),
    ("KCF", "KCF", False),
    ("KCF+Kalman", "KCF", True),
]

# Grafiklerde her yöntemin rengi
RENKLER = {"CSRT": "tab:blue", "CSRT+Kalman": "tab:cyan",
           "KCF": "tab:orange", "KCF+Kalman": "gold"}


def ilk_gt_kutusu(gt_yolu):
    """GT dosyasındaki ilk dolu satırı bulur.

    Çıktı:
        tuple: (frame_no, (x, y, w, h)) veya dolu satır yoksa (None, None).
    """
    gt = pd.read_csv(gt_yolu)
    dolu = gt.dropna(subset=["x"])
    if len(dolu) == 0:
        return None, None
    ilk = dolu.iloc[0]
    return int(ilk["frame"]), (int(ilk["x"]), int(ilk["y"]), int(ilk["w"]), int(ilk["h"]))


def tek_deney(video_adi, etiket, tracker_adi, kalman_acik, video_kaydet):
    """Bir videoyu bir yöntemle takip eder, çıktıları kaydeder ve değerlendirir.

    Çıktı:
        tuple: (sonuc, kareler)
            - sonuc (dict): değerlendirme_sonuclari.csv'ye yazılacak satır
            - kareler (DataFrame): kare kare karşılaştırma (eğriler ve örnekler için)
    """
    video_yolu = os.path.join(veri_seti_listesi.VIDEO_KLASORU, video_adi)
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    baslangic_karesi, bbox = ilk_gt_kutusu(gt_yolu)

    # Çıktı dosya adları: S1_normal_01_CSRT.csv, S1_normal_01_CSRT_kalman.csv ...
    govde = os.path.splitext(video_adi)[0]
    on_ek = os.path.join(DENEY_KLASORU, f"{govde}_{tracker_adi}")
    if kalman_acik:
        on_ek += "_kalman"

    oturum, _ = videoyu_isle(
        video_yolu, bbox, tracker_adi=tracker_adi, kalman_acik=kalman_acik,
        baslangic_karesi=baslangic_karesi,
        islenmis_video_yolu=(on_ek + ".mp4") if video_kaydet else None)

    rapor.csv_kaydet(oturum.kayitlar, on_ek + ".csv")
    rapor.olaylari_kaydet(oturum.tum_olaylar(), on_ek + "_olaylar.csv")

    return sonuc_satiri(video_adi, etiket, tracker_adi, kalman_acik, on_ek + ".csv",
                        oturum.islem_fps())


def sonuc_satiri(video_adi, etiket, tracker_adi, kalman_acik, takip_csv, fps_islem):
    """Kayıtlı takip ve olay CSV'lerinden sonuç satırını ve kare karşılaştırmasını üretir.

    Hem yeni koşularda hem de --devam ile eski koşuların metriklerini yeniden
    hesaplarken kullanılır.

    Çıktı:
        tuple: (sonuc, kareler)
    """
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    metrikler = dogrulama.degerlendir(takip_csv, gt_yolu, fps_islem=fps_islem)
    kareler = dogrulama.kare_karsilastir(takip_csv, gt_yolu)
    olaylar = pd.read_csv(takip_csv[:-len(".csv")] + "_olaylar.csv")

    sonuc = {
        "video": video_adi,
        "senaryo": veri_seti_listesi.senaryo_bul(video_adi),
        "kaynak": veri_seti_listesi.kaynak_turu(video_adi),
        "yontem": etiket,
        "tracker": tracker_adi,
        "kalman": "açık" if kalman_acik else "kapalı",
        **metrikler,
        "kayip_olay_sayisi": int((olaylar["olay"] == "kayıp").sum()),
        "yeniden_tespit_sayisi": int((olaylar["olay"] == "yeniden tespit").sum()),
        "takip_csv": takip_csv,
    }
    return sonuc, kareler


# ---------------------------------------------------------------------------
# Özet tablolar ve grafikler
# ---------------------------------------------------------------------------

OZET_SUTUNLARI = ["ortalama_iou", "ortalama_merkez_hatasi", "basari_orani", "hassasiyet",
                  "track_loss_yuzdesi", "yanlis_takip_sayisi", "kayma_yuzdesi", "fps_islem"]


def senaryo_ozeti(sonuclar):
    """Sonuçların senaryo ve yöntem bazında ortalamasını alır."""
    ozet = sonuclar.groupby(["senaryo", "yontem"], sort=False)[OZET_SUTUNLARI].mean().round(3)
    ozet["video_sayisi"] = sonuclar.groupby(["senaryo", "yontem"], sort=False)["video"].count()
    return ozet.reset_index()


def kaynak_ozeti(sonuclar):
    """Sonuçların kaynak türü (sentetik / OTB / kendi çekimim) ve yöntem bazında ortalaması."""
    ozet = sonuclar.groupby(["kaynak", "yontem"], sort=False)[OZET_SUTUNLARI].mean().round(3)
    ozet["video_sayisi"] = sonuclar.groupby(["kaynak", "yontem"], sort=False)["video"].count()
    return ozet.reset_index()


def karsilastirma_grafigi(ozet, metrik, y_etiketi, baslik, yol):
    """Senaryolara göre yöntemleri karşılaştıran sütun grafiği çizer."""
    senaryolar = list(ozet["senaryo"].unique())
    # Eksen etiketlerinde yer kazanmak için yalnızca senaryo kodunu göster (S1, S2 ...)
    kisa_adlar = [senaryo.split(" - ")[0] for senaryo in senaryolar]
    konumlar = np.arange(len(senaryolar))
    sutun_genisligi = 0.2

    fig, ax = plt.subplots(figsize=(9, 4.8))
    for sira, (etiket, _, _) in enumerate(YONTEMLER):
        degerler = []
        for senaryo in senaryolar:
            secim = ozet[(ozet["senaryo"] == senaryo) & (ozet["yontem"] == etiket)]
            degerler.append(float(secim[metrik].iloc[0]) if len(secim) > 0 else 0.0)
        ax.bar(konumlar + (sira - 1.5) * sutun_genisligi, degerler, sutun_genisligi,
               label=etiket, color=RENKLER[etiket])

    ax.set_xticks(konumlar)
    ax.set_xticklabels(kisa_adlar)
    ax.set_xlabel("Senaryo")
    ax.set_ylabel(y_etiketi)
    ax.set_title(baslik)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def egrileri_ciz(tum_kareler):
    """Tüm videolar üzerinden yöntemlerin başarı ve hassasiyet eğrilerini çizer.

    Girdi:
        tum_kareler (list[dict]): her deney için {"yontem", "kareler", ...}
    """
    iou_gruplari = {etiket: [] for etiket, _, _ in YONTEMLER}
    hata_gruplari = {etiket: [] for etiket, _, _ in YONTEMLER}

    for deney in tum_kareler:
        kareler = deney["kareler"]
        gt_li = kareler[kareler["durum"].isin(dogrulama.GT_DOLU_DURUMLARI)]
        iou_gruplari[deney["yontem"]].extend(gt_li["iou"].tolist())
        # Kayıp karelerde merkez hatası yoktur; sonsuz sayılır (her eşikte başarısız)
        hatalar = gt_li["merkez_hatasi"].astype(float).fillna(float("inf"))
        hata_gruplari[deney["yontem"]].extend(hatalar.tolist())

    dogrulama.basari_grafigi(iou_gruplari, os.path.join(GRAFIK_KLASORU, "basari_egrisi.png"),
                             "Başarı eğrisi (tüm videolar)")
    dogrulama.hassasiyet_grafigi(hata_gruplari, os.path.join(GRAFIK_KLASORU, "hassasiyet_egrisi.png"),
                                 "Hassasiyet eğrisi (tüm videolar)")


# ---------------------------------------------------------------------------
# Hata analizi için örnek kareler
# ---------------------------------------------------------------------------

def ornek_kare_kaydet(deney, frame_no, yol, aciklama):
    """Bir karenin üzerine GT (yeşil) ve takip (kırmızı) kutularını çizip kaydeder."""
    video_yolu = os.path.join(veri_seti_listesi.VIDEO_KLASORU, deney["video"])
    cap = cv2.VideoCapture(video_yolu)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
    okundu, kare = cap.read()
    cap.release()
    if not okundu:
        return

    gt = pd.read_csv(veri_seti_listesi.gt_yolu_bul(deney["video"]))
    takip = pd.read_csv(deney["takip_csv"])
    gt_satiri = gt[gt["frame"] == frame_no].iloc[0]
    takip_satiri = takip[takip["frame"] == frame_no].iloc[0]

    if not pd.isna(gt_satiri["x"]):
        x, y, w, h = [int(gt_satiri[ad]) for ad in ("x", "y", "w", "h")]
        cv2.rectangle(kare, (x, y), (x + w, y + h), rapor.YESIL, 2)
    if takip_satiri["status"] == "OK":
        x, y, w, h = [int(takip_satiri[ad]) for ad in ("x", "y", "w", "h")]
        cv2.rectangle(kare, (x, y), (x + w, y + h), rapor.KIRMIZI, 2)

    # Küçük videolarda yazı kareye sığsın diye kareyi büyüt
    if kare.shape[1] < 480:
        oran = 480 / kare.shape[1]
        kare = cv2.resize(kare, None, fx=oran, fy=oran, interpolation=cv2.INTER_LINEAR)

    rapor.yazilari_ciz(kare, [
        (f"{os.path.splitext(deney['video'])[0]} | {deney['yontem']} | kare {frame_no}",
         (255, 255, 255)),
        (aciklama, rapor.SARI),
        ("Yeşil: ground-truth   Kırmızı: takip", (255, 255, 255)),
    ], boyut=14)

    os.makedirs(ORNEK_KLASORU, exist_ok=True)
    cv2.imwrite(yol, kare)


def ornek_kareleri_sec(tum_kareler):
    """Her senaryo için bir başarılı ve bir başarısız örnek kare kaydeder.

    Örnekler Kalman'sız yöntemlerden seçilir (önce CSRT, sonra KCF). Videolar
    şu öncelikle denenir: önce kendi çekimlerimiz, sonra OTB, en son sentetik.
    Başarılı örnek : IoU >= 0.6 olan karelerden videonun ortasına en yakın olanı.
    Başarısız örnek: hata türü önceliğine göre seçilir; önce tüm aday
                     videolarda (kaynak önceliği sırasıyla) aranır, bulunamazsa
                     bir sonraki türe geçilir:
                       1) yanlış takip : GT boş ama takip "OK" (hedef kadraj
                                         dışındayken takip sürüyor)
                       2) kayma        : GT var, takip "OK" ama IoU < 0.2
                       3) kayıp        : GT var ama takip "LOST"
                     Seçilen türün o videodaki ilk karesi kullanılır.
    """
    harita = veri_seti_listesi.kaynak_haritasini_oku()
    oncelik = {"kendi çekimim": 0, "OTB": 1, "sentetik": 2}

    def kaynak_onceligi(deney):
        return oncelik.get(veri_seti_listesi.kaynak_turu(deney["video"], harita), 1)

    for kod in sorted(veri_seti_listesi.SENARYO_ACIKLAMALARI):
        adaylar = [deney for deney in tum_kareler
                   if deney["video"].upper().startswith(kod) and "Kalman" not in deney["yontem"]]
        # sorted() aynı öncelikteki videoların sırasını korur
        adaylar = sorted(adaylar, key=kaynak_onceligi)

        # --- Başarılı örnek ---
        for deney in adaylar:
            kareler = deney["kareler"]
            iyi = kareler[kareler["iou"] >= 0.6]
            if len(iyi) == 0:
                continue
            orta = kareler["frame"].median()
            secilen = iyi.iloc[(iyi["frame"] - orta).abs().argmin()]
            ornek_kare_kaydet(deney, int(secilen["frame"]),
                              os.path.join(ORNEK_KLASORU, f"{kod}_basarili.png"),
                              f"Başarılı takip: IoU = {secilen['iou']:.2f}")
            break

        # --- Başarısız örnek ---
        secim = basarisiz_kare_bul(adaylar)
        if secim is not None:
            deney, secilen = secim
            if secilen["durum"] == "yanlis_takip":
                aciklama = "Başarısız: hedef görünmüyor ama takip sürüyor (yanlış takip)"
            elif secilen["durum"] == "kayma":
                aciklama = f"Başarısız: kutu hedeften kaymış, IoU = {secilen['iou']:.2f}"
            else:
                aciklama = "Başarısız: hedef görünüyor ama takip kaybedildi (LOST)"
            ornek_kare_kaydet(deney, int(secilen["frame"]),
                              os.path.join(ORNEK_KLASORU, f"{kod}_basarisiz.png"), aciklama)


# Başarısız örnek seçiminde hata türlerinin önceliği (en önemlisi başta)
BASARISIZ_ONCELIGI = ["yanlis_takip", "kayma", "kayip"]


def basarisiz_kare_bul(adaylar):
    """Aday deneyler arasında hata türü önceliğine göre bir başarısız kare bulur.

    Girdi:
        adaylar (list[dict]): kaynak önceliğine göre sıralanmış deneyler
            (her biri "kareler" tablosunu içerir).

    Çıktı:
        tuple | None: (deney, kare_satiri) veya hiç hata yoksa None.
    """
    for durum in BASARISIZ_ONCELIGI:
        for deney in adaylar:
            kareler = deney["kareler"]
            bulunan = kareler[kareler["durum"] == durum]
            if len(bulunan) > 0:
                return deney, bulunan.iloc[0]
    return None


def ornekleri_yeniden_uret():
    """Yalnızca örnek kareleri, kayıtlı sonuçlardan yeniden üretir.

    Takip yeniden çalıştırılmaz ve metrik tabloları değiştirilmez;
    degerlendirme_sonuclari.csv ve kayıtlı takip CSV'leri okunur.
    """
    sonuclar = pd.read_csv(os.path.join(CIKTI_KLASORU, "degerlendirme_sonuclari.csv"))
    tum_kareler = []
    for _, satir in sonuclar.iterrows():
        gt_yolu = veri_seti_listesi.gt_yolu_bul(satir["video"])
        tum_kareler.append({"video": satir["video"], "yontem": satir["yontem"],
                            "kareler": dogrulama.kare_karsilastir(satir["takip_csv"], gt_yolu),
                            "takip_csv": satir["takip_csv"]})
    os.makedirs(ORNEK_KLASORU, exist_ok=True)
    ornek_kareleri_sec(tum_kareler)
    print(f"Örnek kareler yeniden üretildi: {ORNEK_KLASORU}/")


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def onceki_sonuclari_oku():
    """Önceki degerlendirme_sonuclari.csv dosyasını {(video, yontem): satır} olarak okur.

    Dosya yoksa boş sözlük döner (tüm deneyler çalıştırılır).
    """
    yol = os.path.join(CIKTI_KLASORU, "degerlendirme_sonuclari.csv")
    if not os.path.exists(yol):
        return {}
    onceki = pd.read_csv(yol)
    return {(satir["video"], satir["yontem"]): satir.to_dict() for _, satir in onceki.iterrows()}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="Tüm videolarda takip deneylerini çalıştırır")
    ayristirici.add_argument("--video-kaydet", action="store_true",
                             help="İşlenmiş videoları da kaydet (daha yavaş)")
    ayristirici.add_argument("--filtre", default="",
                             help="Yalnızca adı bu metni içeren videoları çalıştır")
    ayristirici.add_argument("--sadece-ornekler", action="store_true",
                             help="Takip yapmadan yalnızca örnek kareleri yeniden üret")
    ayristirici.add_argument("--devam", action="store_true",
                             help="Çıktısı zaten bulunan deneyleri atla, yalnızca eksikleri çalıştır")
    args = ayristirici.parse_args()

    if args.sadece_ornekler:
        ornekleri_yeniden_uret()
        return

    onceki_sonuclar = onceki_sonuclari_oku() if args.devam else {}

    for klasor in (DENEY_KLASORU, GRAFIK_KLASORU, ORNEK_KLASORU):
        os.makedirs(klasor, exist_ok=True)

    sonuc_listesi = []
    tum_kareler = []

    for video_adi in veri_seti_listesi.video_listesi():
        if args.filtre not in video_adi:
            continue

        gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
        if not os.path.exists(gt_yolu) or ilk_gt_kutusu(gt_yolu)[1] is None:
            print(f"ATLANDI (GT yok): {video_adi}")
            continue

        for etiket, tracker_adi, kalman_acik in YONTEMLER:
            onceki = onceki_sonuclar.get((video_adi, etiket))
            if onceki is not None and os.path.exists(onceki["takip_csv"]):
                # Takip daha önce yapılmış: yeniden çalıştırma, metrikleri kayıtlı
                # CSV'den yeniden hesapla (işlem hızı önceki ölçümden)
                sonuc, kareler = sonuc_satiri(video_adi, etiket, tracker_adi, kalman_acik,
                                              onceki["takip_csv"], onceki["fps_islem"])
                print(f"{video_adi:22s} {etiket:12s} (kayıtlı takipten yeniden hesaplandı)")
                sonuc_listesi.append(sonuc)
                tum_kareler.append({"video": video_adi, "yontem": etiket,
                                    "kareler": kareler, "takip_csv": sonuc["takip_csv"]})
                continue

            sonuc, kareler = tek_deney(video_adi, etiket, tracker_adi, kalman_acik,
                                       args.video_kaydet)
            sonuc_listesi.append(sonuc)
            tum_kareler.append({"video": video_adi, "yontem": etiket,
                                "kareler": kareler, "takip_csv": sonuc["takip_csv"]})
            print(f"{video_adi:22s} {etiket:12s} IoU={sonuc['ortalama_iou']:.3f}  "
                  f"başarı={sonuc['basari_orani']:.2f}  kayıp=%{sonuc['track_loss_yuzdesi']:5.1f}  "
                  f"yanlış={sonuc['yanlis_takip_sayisi']:3d}  {sonuc['fps_islem']:.0f} kare/s")

    if not sonuc_listesi:
        print("Değerlendirilecek video bulunamadı (videolar/ ve ground_truth/ klasörlerini kontrol edin).")
        return

    # 1) Video bazında sonuç tablosu
    sonuclar = pd.DataFrame(sonuc_listesi)
    sonuclar.to_csv(os.path.join(CIKTI_KLASORU, "degerlendirme_sonuclari.csv"),
                    index=False, encoding="utf-8")

    # 2) Senaryo bazında özet tablo
    ozet = senaryo_ozeti(sonuclar)
    ozet.to_csv(os.path.join(CIKTI_KLASORU, "senaryo_ozeti.csv"), index=False, encoding="utf-8")
    kaynak_ozeti(sonuclar).to_csv(os.path.join(CIKTI_KLASORU, "kaynak_ozeti.csv"),
                                  index=False, encoding="utf-8")

    # 3) Karşılaştırma grafikleri
    grafikler = [
        ("ortalama_iou", "Ortalama IoU", "Senaryolara göre ortalama IoU"),
        ("basari_orani", "Başarı oranı (IoU ≥ 0.5)", "Senaryolara göre başarı oranı"),
        ("hassasiyet", "Hassasiyet (merkez hatası ≤ 20 px)", "Senaryolara göre hassasiyet"),
        ("track_loss_yuzdesi", "Track-loss yüzdesi (%)", "Senaryolara göre track-loss yüzdesi"),
        ("kayma_yuzdesi", "Kayma yüzdesi (%) - OK ama IoU < 0.2",
         "Senaryolara göre kayma (sessiz başarısızlık) yüzdesi"),
        ("fps_islem", "İşlem hızı (kare/saniye)", "Senaryolara göre işlem hızı"),
    ]
    for metrik, y_etiketi, baslik in grafikler:
        karsilastirma_grafigi(ozet, metrik, y_etiketi, baslik,
                              os.path.join(GRAFIK_KLASORU, f"karsilastirma_{metrik}.png"))

    # 4) Başarı ve hassasiyet eğrileri
    egrileri_ciz(tum_kareler)

    # 5) Hata analizi için örnek kareler
    ornek_kareleri_sec(tum_kareler)

    print("\nSENARYO ÖZETİ")
    print(ozet.to_string(index=False))
    print(f"\nSonuçlar: {CIKTI_KLASORU}/degerlendirme_sonuclari.csv, senaryo_ozeti.csv, "
          "grafikler/, ornek_kareler/")


if __name__ == "__main__":
    main()
