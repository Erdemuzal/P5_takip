"""
parametre_taramasi.py - Gauss sigma ve CLAHE kırpma sınırı için küçük tarama
============================================================================

Amaç:
    Filtre deneyindeki (filtre_deneyi.py) sonuçların tek bir parametre
    değerine bağlı olmadığını görmek için iki filtrenin parametresini
    değiştirmek:
        Gauss sigma          : 0.5, 1.0, 2.0   (çekirdek boyutu sigma'dan türetilir:
                                                3x3, 5x5, 9x9; bkz. on_isleme.gauss_cekirdek_boyutu)
        CLAHE kırpma sınırı  : 1.0, 2.0, 4.0

    Kurallar filtre_deneyi.py ile aynıdır: GT'si olan tüm videolar, CSRT ve KCF,
    Kalman kapalı, başlangıç kutusu GT'deki ilk dolu kare, metrikler dogrulama.py.
    sigma = 1.0 ve kırpma = 2.0, filtre deneyindeki "gauss" ve "clahe" ile aynı
    ayardır (tutarlılık denetimi olarak yeniden çalıştırılır).

Çıktılar (ciktilar/parametre_taramasi/):
    takip/<video>_<TRACKER>_<filtre>_<parametre>.csv
    tarama_sonuclari.csv      her video x tracker x ayar için metrikler
    tarama_ozeti.csv          ayar x tracker x senaryo ortalamaları ("Tümü" dahil)
    grafikler/iou_parametre.png      parametreye göre ortalama IoU (tracker başına)
    grafikler/iou_parametre_senaryo.png  aynı grafik senaryolara ayrılmış

Çalıştırma:
    python parametre_taramasi.py
    python parametre_taramasi.py --devam     (takip CSV'si olan koşuları tekrarlama)
    python parametre_taramasi.py --filtre S5 (yalnızca adı S5 içeren videolar)

Not: İşlem hızı da ölçülür; çalışırken başka ağır iş çalıştırmayın.
"""

import argparse
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import deney_calistir
import dogrulama
import rapor
import veri_seti_listesi
from takip_oturumu import videoyu_isle

CIKTI_KLASORU = os.path.join("ciktilar", "parametre_taramasi")
TAKIP_KLASORU = os.path.join(CIKTI_KLASORU, "takip")
GRAFIK_KLASORU = os.path.join(CIKTI_KLASORU, "grafikler")
SONUC_YOLU = os.path.join(CIKTI_KLASORU, "tarama_sonuclari.csv")

# Filtresiz (yok) karşılaştırma değerleri filtre deneyinden okunur
FILTRE_OZETI_YOLU = os.path.join("ciktilar", "filtre_deneyi", "filtre_ozeti.csv")

TRACKERLAR = ["CSRT", "KCF"]

# (filtre adı, parametrenin adı, denenecek değerler)
TARAMA = [
    ("gauss", "sigma", [0.5, 1.0, 2.0]),
    ("clahe", "kırpma sınırı (clipLimit)", [1.0, 2.0, 4.0]),
]

METRIKLER = ["ortalama_iou", "basari_orani", "hassasiyet", "track_loss_yuzdesi",
             "yanlis_takip_sayisi", "kayma_yuzdesi", "fps_islem", "filtre_ms_kare"]


def takip_yolu_olustur(video_adi, tracker_adi, filtre, parametre):
    """Bir koşunun takip CSV'sinin yolunu üretir."""
    govde = os.path.splitext(video_adi)[0]
    return os.path.join(TAKIP_KLASORU, f"{govde}_{tracker_adi}_{filtre}_{parametre}.csv")


def sonuc_satiri(video_adi, tracker_adi, filtre, parametre, takip_yolu, fps_islem, filtre_ms_kare):
    """Kayıtlı takip CSV'sinden sonuç satırını üretir."""
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    metrikler = dogrulama.degerlendir(takip_yolu, gt_yolu, fps_islem=fps_islem)
    return {
        "video": video_adi,
        "senaryo": veri_seti_listesi.senaryo_bul(video_adi),
        "tracker": tracker_adi,
        "filtre": filtre,
        "parametre": parametre,
        **metrikler,
        "filtre_ms_kare": round(filtre_ms_kare, 3),
        "takip_csv": takip_yolu,
    }


def tek_kosu(video_adi, tracker_adi, filtre, parametre):
    """Bir videoyu bir tracker ve bir filtre ayarıyla takip edip değerlendirir."""
    video_yolu = os.path.join(veri_seti_listesi.VIDEO_KLASORU, video_adi)
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    baslangic, bbox = deney_calistir.ilk_gt_kutusu(gt_yolu)

    oturum, _ = videoyu_isle(video_yolu, bbox, tracker_adi=tracker_adi, kalman_acik=False,
                             baslangic_karesi=baslangic, on_isleme_filtresi=filtre,
                             on_isleme_parametresi=parametre)

    takip_yolu = takip_yolu_olustur(video_adi, tracker_adi, filtre, parametre)
    rapor.csv_kaydet(oturum.kayitlar, takip_yolu)
    return sonuc_satiri(video_adi, tracker_adi, filtre, parametre, takip_yolu,
                        oturum.islem_fps(), oturum.filtre_ms_kare())


def onceki_sonuclari_oku():
    """Önceki tarama_sonuclari.csv'yi {(video, tracker, filtre, parametre): satır} olarak okur."""
    if not os.path.exists(SONUC_YOLU):
        return {}
    onceki = pd.read_csv(SONUC_YOLU)
    return {(satir["video"], satir["tracker"], satir["filtre"], float(satir["parametre"])): satir.to_dict()
            for _, satir in onceki.iterrows()}


def ozet_tablosu(sonuclar):
    """Ayar x tracker x senaryo ortalamalarını ("Tümü" dahil) hesaplar."""
    anahtar = ["filtre", "parametre", "tracker"]
    senaryolu = sonuclar.groupby(anahtar + ["senaryo"], sort=False)[METRIKLER].mean().reset_index()
    tumu = sonuclar.groupby(anahtar, sort=False)[METRIKLER].mean().reset_index()
    tumu["senaryo"] = "Tümü"
    return pd.concat([senaryolu, tumu], ignore_index=True).round(4)


def filtresiz_degerler():
    """Filtre deneyindeki "yok" satırlarını {(tracker, senaryo): IoU} olarak okur (yoksa boş)."""
    if not os.path.exists(FILTRE_OZETI_YOLU):
        return {}
    ozet = pd.read_csv(FILTRE_OZETI_YOLU)
    yok = ozet[ozet["filtre"] == "yok"]
    return {(satir["tracker"], satir["senaryo"]): satir["ortalama_iou"] for _, satir in yok.iterrows()}


def iou_parametre_grafigi(ozet, yol):
    """Her filtre için parametreye göre tüm videoların ortalama IoU'sunu çizer.

    Kesikli yatay çizgiler aynı tracker'ın filtresiz (yok) değeridir.
    """
    tumu = ozet[ozet["senaryo"] == "Tümü"]
    temel = filtresiz_degerler()
    renkler = {"CSRT": "tab:blue", "KCF": "tab:orange"}

    fig, eksenler = plt.subplots(1, len(TARAMA), figsize=(12, 4.5))
    for ax, (filtre, parametre_adi, degerler) in zip(eksenler, TARAMA):
        for tracker_adi in TRACKERLAR:
            secim = tumu[(tumu["filtre"] == filtre) & (tumu["tracker"] == tracker_adi)]
            secim = secim.sort_values("parametre")
            ax.plot(secim["parametre"], secim["ortalama_iou"], "o-", linewidth=2,
                    color=renkler[tracker_adi], label=tracker_adi)
            if (tracker_adi, "Tümü") in temel:
                ax.axhline(temel[(tracker_adi, "Tümü")], color=renkler[tracker_adi],
                           linestyle="--", linewidth=1, label=f"{tracker_adi} filtresiz")
        ax.set_xticks(degerler)
        ax.set_xlabel(parametre_adi)
        ax.set_ylabel("Ortalama IoU (25 video)")
        ax.set_title(f"{filtre}: parametreye göre ortalama IoU")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def iou_parametre_senaryo_grafigi(ozet, yol):
    """Aynı grafiği senaryolara ayırarak çizer (satır: filtre, sütun: tracker)."""
    senaryolar = sorted(s for s in ozet["senaryo"].unique() if s != "Tümü")
    fig, eksenler = plt.subplots(len(TARAMA), len(TRACKERLAR), figsize=(12, 8), sharey=True)
    for satir_no, (filtre, parametre_adi, degerler) in enumerate(TARAMA):
        for sutun_no, tracker_adi in enumerate(TRACKERLAR):
            ax = eksenler[satir_no, sutun_no]
            for senaryo in senaryolar:
                secim = ozet[(ozet["filtre"] == filtre) & (ozet["tracker"] == tracker_adi)
                             & (ozet["senaryo"] == senaryo)].sort_values("parametre")
                ax.plot(secim["parametre"], secim["ortalama_iou"], "o-",
                        label=senaryo.split(" - ")[0])
            ax.set_xticks(degerler)
            ax.set_xlabel(parametre_adi)
            ax.set_title(f"{tracker_adi} - {filtre}", fontsize=10)
            ax.grid(True, alpha=0.3)
            if sutun_no == 0:
                ax.set_ylabel("Ortalama IoU")
    eksenler[0, 0].legend(fontsize=8)
    fig.suptitle("Senaryolara göre parametre etkisi")
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="Gauss sigma ve CLAHE kırpma sınırı taraması")
    ayristirici.add_argument("--devam", action="store_true",
                             help="Takip CSV'si olan koşularda takibi tekrarlama")
    ayristirici.add_argument("--filtre", default="",
                             help="Yalnızca adı bu metni içeren videoları çalıştır")
    args = ayristirici.parse_args()

    for klasor in (TAKIP_KLASORU, GRAFIK_KLASORU):
        os.makedirs(klasor, exist_ok=True)

    onceki = onceki_sonuclari_oku() if args.devam else {}
    satirlar = []

    for video_adi in veri_seti_listesi.video_listesi():
        if args.filtre not in video_adi:
            continue
        gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
        if not os.path.exists(gt_yolu) or deney_calistir.ilk_gt_kutusu(gt_yolu)[1] is None:
            continue

        for tracker_adi in TRACKERLAR:
            for filtre, _, degerler in TARAMA:
                for parametre in degerler:
                    eski = onceki.get((video_adi, tracker_adi, filtre, parametre))
                    if eski is not None and os.path.exists(eski["takip_csv"]):
                        satirlar.append(sonuc_satiri(video_adi, tracker_adi, filtre, parametre,
                                                     eski["takip_csv"], eski["fps_islem"],
                                                     eski["filtre_ms_kare"]))
                        print(f"{video_adi:22s} {tracker_adi:4s} {filtre:6s} {parametre:4.1f} "
                              "(kayıtlı takipten yeniden hesaplandı)")
                        continue

                    satir = tek_kosu(video_adi, tracker_adi, filtre, parametre)
                    satirlar.append(satir)
                    print(f"{video_adi:22s} {tracker_adi:4s} {filtre:6s} {parametre:4.1f} "
                          f"IoU={satir['ortalama_iou']:.3f}  kayıp=%{satir['track_loss_yuzdesi']:5.1f}  "
                          f"kayma=%{satir['kayma_yuzdesi']:4.1f}  {satir['fps_islem']:6.1f} kare/s")
                    # Her koşudan sonra kaydet: yarıda kalırsa --devam ile sürdürülebilir
                    pd.DataFrame(satirlar).to_csv(SONUC_YOLU, index=False, encoding="utf-8")

    if not satirlar:
        print("Değerlendirilecek video bulunamadı.")
        return

    sonuclar = pd.DataFrame(satirlar)
    sonuclar.to_csv(SONUC_YOLU, index=False, encoding="utf-8")

    ozet = ozet_tablosu(sonuclar)
    ozet.to_csv(os.path.join(CIKTI_KLASORU, "tarama_ozeti.csv"), index=False, encoding="utf-8")

    iou_parametre_grafigi(ozet, os.path.join(GRAFIK_KLASORU, "iou_parametre.png"))
    iou_parametre_senaryo_grafigi(ozet, os.path.join(GRAFIK_KLASORU, "iou_parametre_senaryo.png"))

    tumu = ozet[ozet["senaryo"] == "Tümü"]
    print("\nTÜM VİDEOLAR - AYAR x TRACKER")
    print(tumu[["filtre", "parametre", "tracker", "ortalama_iou", "basari_orani",
                "track_loss_yuzdesi", "kayma_yuzdesi", "fps_islem", "filtre_ms_kare"]].to_string(index=False))
    print(f"\nÇıktılar: {CIKTI_KLASORU}/")


if __name__ == "__main__":
    main()
