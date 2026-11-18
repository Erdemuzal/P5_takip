"""
filtre_deneyi.py - Ön işleme filtrelerinin takip başarısına etkisini ölçer
==========================================================================

Amaç:
    GT'si bulunan her videoyu, her ön işleme filtresiyle (bkz. on_isleme.py)
    CSRT ve KCF ile takip etmek ve sonuçları "yok" (filtresiz) ile
    karşılaştırmak.

    Filtrenin etkisini ayırmak için Kalman / yeniden tespit KAPALIDIR.
    Başlangıç kutusu deney_calistir.py ile aynı kuraldan (GT'deki ilk dolu
    kare) alınır; metrikler dogrulama.py ile hesaplanır.

    Filtreler geometriyi değiştirmediği için ground-truth aynen kullanılır.

Ölçülen süreler:
    fps_islem       : filtre + takip adımının saniyedeki kare sayısı
    filtre_ms_kare  : yalnızca filtrenin kare başına süresi (ms, videonun
                      kendi çözünürlüğünde)
    Ayrıca her filtre sabit 640x480 bir karede tek başına ölçülür
    (filtre_sure_olcumu.csv); böylece çözünürlük farkı karıştırılmaz.

Çıktılar (ciktilar/filtre_deneyi/):
    takip/<video>_<TRACKER>_<filtre>.csv     her koşunun takip tablosu
    filtre_sonuclari.csv                     her video x tracker x filtre için metrikler
    filtre_ozeti.csv                         filtre x tracker x senaryo ortalamaları
                                             (senaryo = "Tümü" satırları: tüm videolar)
    filtre_sure_olcumu.csv                   640x480 karede filtre süreleri
    grafikler/iou_CSRT.png, iou_KCF.png      senaryolara göre filtre başına IoU
    grafikler/iou_farki_CSRT.png, ...KCF.png filtresize göre IoU farkı
    grafikler/hiz_maliyeti.png               filtrelerin işlem süresi maliyeti

Çalıştırma:
    python filtre_deneyi.py
    python filtre_deneyi.py --devam          (çıktısı olan koşularda takibi tekrarlama;
                                              metrikleri kayıtlı CSV'den yeniden hesapla)
    python filtre_deneyi.py --filtre S5      (yalnızca adı S5 içeren videolar)

Not: Bu betik işlem hızını da ölçer; çalışırken başka ağır iş çalıştırmayın.
"""

import argparse
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import deney_calistir
import dogrulama
import on_isleme
import rapor
import veri_seti_listesi
from takip_oturumu import videoyu_isle

CIKTI_KLASORU = os.path.join("ciktilar", "filtre_deneyi")
TAKIP_KLASORU = os.path.join(CIKTI_KLASORU, "takip")
GRAFIK_KLASORU = os.path.join(CIKTI_KLASORU, "grafikler")
SONUC_YOLU = os.path.join(CIKTI_KLASORU, "filtre_sonuclari.csv")

TRACKERLAR = ["CSRT", "KCF"]

# Grafiklerde her filtrenin rengi
RENKLER = {"yok": "gray", "gauss": "tab:blue", "medyan": "tab:cyan",
           "bilateral": "tab:green", "keskinlestirme": "tab:red", "clahe": "tab:orange"}

# Süre ölçümünde her filtrenin kaç kez tekrarlanacağı
SURE_TEKRARI = 200


def tek_kosu(video_adi, tracker_adi, filtre):
    """Bir videoyu bir tracker ve bir filtreyle takip edip değerlendirir.

    Çıktı:
        dict: filtre_sonuclari.csv'ye yazılacak satır.
    """
    video_yolu = os.path.join(veri_seti_listesi.VIDEO_KLASORU, video_adi)
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    baslangic, bbox = deney_calistir.ilk_gt_kutusu(gt_yolu)

    oturum, _ = videoyu_isle(video_yolu, bbox, tracker_adi=tracker_adi, kalman_acik=False,
                             baslangic_karesi=baslangic, on_isleme_filtresi=filtre)

    govde = os.path.splitext(video_adi)[0]
    takip_yolu = os.path.join(TAKIP_KLASORU, f"{govde}_{tracker_adi}_{filtre}.csv")
    rapor.csv_kaydet(oturum.kayitlar, takip_yolu)

    return sonuc_satiri(video_adi, tracker_adi, filtre, takip_yolu,
                        oturum.islem_fps(), oturum.filtre_ms_kare())


def sonuc_satiri(video_adi, tracker_adi, filtre, takip_yolu, fps_islem, filtre_ms_kare):
    """Kayıtlı takip CSV'sinden sonuç satırını üretir (yeni koşu veya --devam)."""
    gt_yolu = veri_seti_listesi.gt_yolu_bul(video_adi)
    metrikler = dogrulama.degerlendir(takip_yolu, gt_yolu, fps_islem=fps_islem)
    return {
        "video": video_adi,
        "senaryo": veri_seti_listesi.senaryo_bul(video_adi),
        "tracker": tracker_adi,
        "filtre": filtre,
        **metrikler,
        "filtre_ms_kare": round(filtre_ms_kare, 3),
        "takip_csv": takip_yolu,
    }


def onceki_sonuclari_oku():
    """Önceki filtre_sonuclari.csv'yi {(video, tracker, filtre): satır} olarak okur."""
    if not os.path.exists(SONUC_YOLU):
        return {}
    onceki = pd.read_csv(SONUC_YOLU)
    return {(satir["video"], satir["tracker"], satir["filtre"]): satir.to_dict()
            for _, satir in onceki.iterrows()}


# ---------------------------------------------------------------------------
# Özet tablo ve grafikler
# ---------------------------------------------------------------------------

METRIKLER = ["ortalama_iou", "basari_orani", "hassasiyet", "track_loss_yuzdesi",
             "yanlis_takip_sayisi", "kayma_yuzdesi", "fps_islem", "filtre_ms_kare"]


def ozet_tablosu(sonuclar):
    """Filtre x tracker x senaryo ortalamalarını ve filtresize göre IoU farkını hesaplar."""
    senaryolu = sonuclar.groupby(["filtre", "tracker", "senaryo"], sort=False)[METRIKLER].mean()
    tumu = sonuclar.groupby(["filtre", "tracker"], sort=False)[METRIKLER].mean()
    tumu["senaryo"] = "Tümü"
    ozet = pd.concat([senaryolu.reset_index(), tumu.reset_index()], ignore_index=True)

    # Aynı tracker ve senaryoda "yok" filtresine göre fark (pozitif = filtre iyileştirdi)
    temel = ozet[ozet["filtre"] == "yok"].set_index(["tracker", "senaryo"])
    for metrik in ["ortalama_iou", "track_loss_yuzdesi", "kayma_yuzdesi"]:
        ozet[metrik + "_farki"] = [
            satir[metrik] - temel.loc[(satir["tracker"], satir["senaryo"]), metrik]
            for _, satir in ozet.iterrows()
        ]
    return ozet.round(4)


def senaryo_sirasi(ozet):
    """Grafiklerde kullanılacak senaryo sırası: S1..S5, en sonda Tümü."""
    senaryolar = sorted(s for s in ozet["senaryo"].unique() if s != "Tümü")
    return senaryolar + ["Tümü"]


def gruplu_sutun_grafigi(ozet, tracker_adi, metrik, y_etiketi, baslik, yol):
    """Senaryolara göre her filtre için bir sütun çizer (bir tracker için)."""
    secim = ozet[ozet["tracker"] == tracker_adi]
    senaryolar = senaryo_sirasi(secim)
    kisa_adlar = [s.split(" - ")[0] for s in senaryolar]
    filtreler = [f for f in on_isleme.FILTRELER if f in set(secim["filtre"])]
    konumlar = np.arange(len(senaryolar))
    genislik = 0.8 / len(filtreler)

    fig, ax = plt.subplots(figsize=(11, 4.8))
    for sira, filtre in enumerate(filtreler):
        degerler = []
        for senaryo in senaryolar:
            satir = secim[(secim["filtre"] == filtre) & (secim["senaryo"] == senaryo)]
            degerler.append(float(satir[metrik].iloc[0]) if len(satir) > 0 else 0.0)
        ax.bar(konumlar + (sira - (len(filtreler) - 1) / 2) * genislik, degerler, genislik,
               label=filtre, color=RENKLER[filtre])

    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(konumlar)
    ax.set_xticklabels(kisa_adlar)
    ax.set_xlabel("Senaryo")
    ax.set_ylabel(y_etiketi)
    ax.set_title(baslik)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(ncol=3, fontsize=9)
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def hiz_maliyeti_grafigi(ozet, sure_olcumu, yol):
    """Solda: 640x480 karede filtre süresi. Sağda: tracker başına işlem hızı."""
    fig, (ax_sure, ax_fps) = plt.subplots(1, 2, figsize=(12, 4.5))
    filtreler = list(sure_olcumu["filtre"])

    ax_sure.bar(filtreler, sure_olcumu["ms_kare_640x480"],
                color=[RENKLER[f] for f in filtreler])
    ax_sure.set_ylabel("Süre (ms / kare)")
    ax_sure.set_title("Filtrenin kendi süresi (640x480 kare)")
    ax_sure.tick_params(axis="x", rotation=30)
    ax_sure.grid(True, axis="y", alpha=0.3)

    tumu = ozet[ozet["senaryo"] == "Tümü"]
    konumlar = np.arange(len(filtreler))
    for sira, tracker_adi in enumerate(TRACKERLAR):
        degerler = [float(tumu[(tumu["filtre"] == f) & (tumu["tracker"] == tracker_adi)]["fps_islem"].iloc[0])
                    for f in filtreler]
        ax_fps.bar(konumlar + (sira - 0.5) * 0.4, degerler, 0.4, label=tracker_adi)
    ax_fps.set_xticks(konumlar)
    ax_fps.set_xticklabels(filtreler, rotation=30)
    ax_fps.set_yscale("log")   # KCF ile CSRT arasında büyük fark var
    ax_fps.set_ylabel("İşlem hızı (kare/s, log ölçek)")
    ax_fps.set_title("Filtre + takip işlem hızı (tüm videolar)")
    ax_fps.grid(True, axis="y", alpha=0.3)
    ax_fps.legend()

    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def filtre_surelerini_olc():
    """Her filtreyi sabit 640x480 bir karede tek başına ölçer (ms / kare).

    Kare, gerçek bir videonun ilk karesinden (varsa) alınır ve 640x480'e
    ölçeklenir; yoksa rastgele dokulu bir kare kullanılır.
    """
    videolar = veri_seti_listesi.video_listesi()
    kare = None
    if videolar:
        import cv2
        cap = cv2.VideoCapture(os.path.join(veri_seti_listesi.VIDEO_KLASORU, videolar[0]))
        okundu, ilk = cap.read()
        cap.release()
        if okundu:
            kare = cv2.resize(ilk, (640, 480))
    if kare is None:
        kare = np.random.default_rng(0).integers(0, 256, (480, 640, 3), dtype=np.uint8)

    satirlar = []
    for filtre in on_isleme.FILTRELER:
        on_isleme.on_isle(kare, filtre)   # ısınma (ilk çağrı daha yavaş olabilir)
        baslangic = time.perf_counter()
        for _ in range(SURE_TEKRARI):
            on_isleme.on_isle(kare, filtre)
        ms = 1000 * (time.perf_counter() - baslangic) / SURE_TEKRARI
        satirlar.append({"filtre": filtre, "ms_kare_640x480": round(ms, 3)})
    return pd.DataFrame(satirlar)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="Ön işleme filtresi deneyi")
    ayristirici.add_argument("--devam", action="store_true",
                             help="Çıktısı zaten bulunan koşuları atla")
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
            print(f"ATLANDI (GT yok): {video_adi}")
            continue

        for tracker_adi in TRACKERLAR:
            for filtre in on_isleme.FILTRELER:
                eski = onceki.get((video_adi, tracker_adi, filtre))
                if eski is not None and os.path.exists(eski["takip_csv"]):
                    # Takibi tekrarlama; metrikleri kayıtlı CSV'den yeniden hesapla
                    satirlar.append(sonuc_satiri(video_adi, tracker_adi, filtre, eski["takip_csv"],
                                                 eski["fps_islem"], eski["filtre_ms_kare"]))
                    print(f"{video_adi:22s} {tracker_adi:4s} {filtre:15s} (kayıtlı takipten yeniden hesaplandı)")
                    continue

                satir = tek_kosu(video_adi, tracker_adi, filtre)
                satirlar.append(satir)
                print(f"{video_adi:22s} {tracker_adi:4s} {filtre:15s} "
                      f"IoU={satir['ortalama_iou']:.3f}  kayıp=%{satir['track_loss_yuzdesi']:5.1f}  "
                      f"{satir['fps_islem']:6.1f} kare/s  filtre {satir['filtre_ms_kare']:.2f} ms")

                # Her koşudan sonra kaydet: yarıda kalırsa --devam ile sürdürülebilir
                pd.DataFrame(satirlar).to_csv(SONUC_YOLU, index=False, encoding="utf-8")

    if not satirlar:
        print("Değerlendirilecek video bulunamadı.")
        return

    sonuclar = pd.DataFrame(satirlar)
    sonuclar.to_csv(SONUC_YOLU, index=False, encoding="utf-8")

    ozet = ozet_tablosu(sonuclar)
    ozet.to_csv(os.path.join(CIKTI_KLASORU, "filtre_ozeti.csv"), index=False, encoding="utf-8")

    sure_olcumu = filtre_surelerini_olc()
    sure_olcumu.to_csv(os.path.join(CIKTI_KLASORU, "filtre_sure_olcumu.csv"),
                       index=False, encoding="utf-8")

    for tracker_adi in TRACKERLAR:
        gruplu_sutun_grafigi(ozet, tracker_adi, "ortalama_iou", "Ortalama IoU",
                             f"{tracker_adi}: ön işleme filtresine göre ortalama IoU",
                             os.path.join(GRAFIK_KLASORU, f"iou_{tracker_adi}.png"))
        gruplu_sutun_grafigi(ozet, tracker_adi, "ortalama_iou_farki",
                             "IoU farkı (filtre - yok)",
                             f"{tracker_adi}: filtresize göre IoU değişimi (pozitif = iyileşme)",
                             os.path.join(GRAFIK_KLASORU, f"iou_farki_{tracker_adi}.png"))
    hiz_maliyeti_grafigi(ozet, sure_olcumu, os.path.join(GRAFIK_KLASORU, "hiz_maliyeti.png"))

    tumu = ozet[ozet["senaryo"] == "Tümü"]
    print("\nTÜM VİDEOLAR - FİLTRE x TRACKER")
    print(tumu[["filtre", "tracker", "ortalama_iou", "ortalama_iou_farki", "basari_orani",
                "track_loss_yuzdesi", "kayma_yuzdesi", "fps_islem", "filtre_ms_kare"]].to_string(index=False))
    print("\nFİLTRE SÜRESİ (640x480)")
    print(sure_olcumu.to_string(index=False))
    print(f"\nÇıktılar: {CIKTI_KLASORU}/")


if __name__ == "__main__":
    main()
