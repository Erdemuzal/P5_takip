"""
kcf_esik_deneyi.py - KCF'nin kayıp eşiğinin (detect_thresh) etkisini ölçer
==========================================================================

Neden gerekli:
    Ana deneylerde KCF, kolay videolarda bile sık sık "kayıp" bildirdi.
    İnceleme sonucunda bunun bir hata değil, OpenCV KCF'nin varsayılan
    ayarından kaynaklandığı görüldü: filtre yanıtının tepe değeri
    detect_thresh = 0.5 eşiğinin altına düşünce izleyici başarısız sonucunu
    döndürür ve çoğu zaman bir daha toparlanamaz.

    Bu betik aynı videoları KCF ile üç farklı eşikte çalıştırır:
        0.5  (OpenCV varsayılanı - ana deneylerde kullanılan)
        0.3  (daha hoşgörülü)
        0.0  (izleyici hiçbir zaman "kayıp" demez)

    Böylece "kayıp bildirme" ile "yanlış yeri takip etme" arasındaki
    ödünleşim gösterilir. Eşik 0 iken track-loss hep %0'dır, ama hedef
    görünmezken bile takip sürdüğü için yanlış takip artar.

Kalman ve sıçrama denetimi bu deneyde kullanılmaz (yalın KCF ölçülür).
Değerlendirme kuralları dogrulama.py ile aynıdır.

Çıktılar:
    ciktilar/kcf_esik_deneyi.csv          her video ve eşik için metrikler
    ciktilar/kcf_esik_ozeti.csv           eşiğe göre ortalamalar
    ciktilar/grafikler/kcf_esik_deneyi.png

Çalıştırma (önce videolar hazır olmalı):
    python kcf_esik_deneyi.py
    python kcf_esik_deneyi.py --devam   (takip CSV'si olan koşularda takibi
                                         tekrarlama; metrikleri yeniden hesapla)
"""

import argparse
import os
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import analiz
import deney_calistir
import dogrulama
import rapor
import tracker
import veri_seti_listesi
import video_giris

ESIKLER = [0.5, 0.3, 0.0]
CIKTI_KLASORU = "ciktilar"
GECICI_KLASOR = os.path.join(CIKTI_KLASORU, "kcf_esik")


def kcf_olustur(esik):
    """Verilen kayıp eşiğiyle bir KCF izleyicisi oluşturur."""
    parametreler = cv2.TrackerKCF_Params()
    parametreler.detect_thresh = esik
    return cv2.TrackerKCF_create(parametreler)


def videoyu_takip_et(video_adi, esik):
    """Videoyu yalın KCF ile takip eder; takip CSV'sinin yolunu döndürür."""
    video_yolu = os.path.join(veri_seti_listesi.VIDEO_KLASORU, video_adi)
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    baslangic, bbox = deney_calistir.ilk_gt_kutusu(gt_yolu)
    fps = video_giris.video_bilgisi_oku(video_yolu)["fps"]

    cap = cv2.VideoCapture(video_yolu)
    for _ in range(baslangic):
        cap.read()
    _, kare = cap.read()

    kcf = kcf_olustur(esik)
    tracker.tracker_baslat(kcf, kare, bbox)
    kayitlar = [analiz.kayit_olustur(baslangic, fps, bbox, None)]

    frame_no = baslangic
    while True:
        okundu, kare = cap.read()
        if not okundu:
            break
        frame_no += 1
        basarili, kutu = tracker.tracker_guncelle(kcf, kare)
        kayitlar.append(analiz.kayit_olustur(frame_no, fps, kutu if basarili else None,
                                             kayitlar[-1]))
    cap.release()

    govde = os.path.splitext(video_adi)[0]
    yol = os.path.join(GECICI_KLASOR, f"{govde}_KCF_esik{esik}.csv")
    rapor.csv_kaydet(kayitlar, yol)
    return yol


def esik_grafigi(ozet, yol):
    """Eşiğe göre ortalama IoU, track-loss, yanlış takip ve kayma yüzdesini çizer."""
    fig, eksenler = plt.subplots(1, 4, figsize=(16, 4))
    etiketler = [str(esik) for esik in ozet["esik"]]
    cizimler = [
        ("ortalama_iou", "Ortalama IoU", "tab:blue"),
        ("track_loss_yuzdesi", "Track-loss yüzdesi (%)", "tab:red"),
        ("yanlis_takip_sayisi", "Yanlış takip (kare, video başına)", "tab:orange"),
        ("kayma_yuzdesi", "Kayma yüzdesi (%)", "tab:purple"),
    ]
    for ax, (sutun, baslik, renk) in zip(eksenler, cizimler):
        ax.bar(etiketler, ozet[sutun], color=renk)
        ax.set_title(baslik)
        ax.set_xlabel("KCF detect_thresh")
        ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("KCF kayıp eşiğinin etkisi (tüm videolar, Kalman kapalı)")
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="KCF kayıp eşiği deneyi")
    ayristirici.add_argument("--devam", action="store_true",
                             help="Takip CSV'si olan koşularda takibi tekrarlama")
    args = ayristirici.parse_args()

    satirlar = []
    for video_adi in veri_seti_listesi.video_listesi():
        gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
        if not os.path.exists(gt_yolu) or deney_calistir.ilk_gt_kutusu(gt_yolu)[1] is None:
            continue

        for esik in ESIKLER:
            govde = os.path.splitext(video_adi)[0]
            takip_yolu = os.path.join(GECICI_KLASOR, f"{govde}_KCF_esik{esik}.csv")
            if not (args.devam and os.path.exists(takip_yolu)):
                takip_yolu = videoyu_takip_et(video_adi, esik)
            metrikler = dogrulama.degerlendir(takip_yolu, gt_yolu)
            satirlar.append({"video": video_adi,
                             "senaryo": veri_seti_listesi.senaryo_bul(video_adi),
                             "esik": esik, **metrikler})
            print(f"{video_adi:22s} eşik={esik:.1f}  IoU={metrikler['ortalama_iou']:.3f}  "
                  f"kayıp=%{metrikler['track_loss_yuzdesi']:5.1f}  "
                  f"yanlış={metrikler['yanlis_takip_sayisi']}  kayma=%{metrikler['kayma_yuzdesi']:.1f}")

    sonuclar = pd.DataFrame(satirlar).drop(columns=["fps_islem"])
    sonuclar.to_csv(os.path.join(CIKTI_KLASORU, "kcf_esik_deneyi.csv"), index=False, encoding="utf-8")

    sutunlar = ["ortalama_iou", "basari_orani", "hassasiyet", "track_loss_yuzdesi",
                "yanlis_takip_sayisi", "kayma_yuzdesi"]
    ozet = sonuclar.groupby("esik", sort=False)[sutunlar].mean().round(3).reset_index()
    ozet.to_csv(os.path.join(CIKTI_KLASORU, "kcf_esik_ozeti.csv"), index=False, encoding="utf-8")

    os.makedirs(deney_calistir.GRAFIK_KLASORU, exist_ok=True)
    esik_grafigi(ozet, os.path.join(deney_calistir.GRAFIK_KLASORU, "kcf_esik_deneyi.png"))

    print("\nEŞİĞE GÖRE ORTALAMALAR")
    print(ozet.to_string(index=False))


if __name__ == "__main__":
    main()
