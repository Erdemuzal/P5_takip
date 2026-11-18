"""
filtre_gorselleri.py - Ön işleme filtreleri için rapor görselleri üretir
========================================================================

Üretilen görseller (ciktilar/filtre_gorselleri/):

    (a) + (b)  <filtre>_ornekler.png
        Üç örnek kare için filtreden önce / sonra görüntü ve gri tonlamalı
        karenin 2B Fourier genlik spektrumu (log ölçek):
            - normal bir OTB karesi       (S1_normal_04, OTB "David2")
            - karanlık bir S5 karesi       (S5_kamera_03, OTB "CarDark")
            - gürültülü sentetik S5 karesi (S5_kamera_02: karanlık + gürültü)
        Spektrumda merkez düşük frekansları, kenarlar yüksek frekansları
        gösterir. Önce / sonra spektrumları aynı renk ölçeğiyle çizilir;
        böylece alçak geçiren filtrelerde kenarların karardığı, yüksek
        frekans vurgusunda ise aydınlandığı görülür.

    tum_filtreler_<ornek>.png
        Bir örnek karenin tüm filtrelerle yan yana karşılaştırması.

    spektrum_orani.png
        Her filtre için, radyal ortalaması alınmış spektrumun
        |F(sonra)| / |F(önce)| oranı. Oran < 1 olan frekanslar bastırılmış,
        > 1 olanlar güçlendirilmiştir. Bu, filtrenin o görüntüdeki
        "deneysel" frekans yanıtıdır (medyan ve bilateral gibi doğrusal
        olmayan filtrelerin sabit bir frekans yanıtı yoktur; bu grafik onlar
        için yalnızca o görüntüye özgü bir gözlemdir).

    (c) cekirdekler.png
        Gauss (5x5, sigma = 1.0) ve keskinleştirme (unsharp mask, k = 1.0)
        çekirdeklerinin sayısal değerleri ve frekans yanıtlarının 1B kesiti
        (fy = 0 doğrultusu).

Çalıştırma (videolar hazır olmalı):
    python filtre_gorselleri.py
"""

import os
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import on_isleme

CIKTI_KLASORU = os.path.join("ciktilar", "filtre_gorselleri")

# (dosya adı eki, başlık, video, kare numarası)
ORNEKLER = [
    ("normal", "Normal OTB karesi (S1_normal_04 / David2)", "videolar/S1_normal_04.mp4", 100),
    ("karanlik", "Karanlık S5 karesi (S5_kamera_03 / CarDark)", "videolar/S5_kamera_03.mp4", 60),
    ("gurultulu", "Gürültülü sentetik S5 karesi (S5_kamera_02)", "videolar/S5_kamera_02.mp4", 220),
]


def kare_oku(video_yolu, kare_no):
    """Videodan istenen kareyi okur."""
    cap = cv2.VideoCapture(video_yolu)
    cap.set(cv2.CAP_PROP_POS_FRAMES, kare_no)
    okundu, kare = cap.read()
    cap.release()
    if not okundu:
        raise IOError(f"Kare okunamadı: {video_yolu} [{kare_no}]")
    return kare


def log_spektrum(kare):
    """Gri tonlamalı karenin merkezlenmiş log genlik spektrumunu döndürür.

    Adımlar: gri tonlama -> 2B FFT -> fftshift (sıfır frekans merkeze) ->
    log(1 + |F|). Log, çok büyük dinamik aralığı görünür kılmak içindir.
    """
    gri = cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY).astype(np.float32)
    spektrum = np.fft.fftshift(np.fft.fft2(gri))
    return np.log1p(np.abs(spektrum))


def radyal_ortalama(genlik):
    """2B genlik spektrumunun merkeze uzaklığa göre ortalamasını alır.

    Çıktı:
        (frekanslar, ortalamalar): frekans 0 .. 0.5 (devir / piksel).
    """
    yukseklik, genislik = genlik.shape
    y, x = np.indices(genlik.shape)
    # Her pikselin normalize frekansı (devir/piksel); en kısa eksene göre
    fy = (y - yukseklik // 2) / yukseklik
    fx = (x - genislik // 2) / genislik
    yaricap = np.sqrt(fx ** 2 + fy ** 2)

    kutular = np.linspace(0, 0.5, 51)
    indeks = np.digitize(yaricap.ravel(), kutular)
    degerler = genlik.ravel()
    ortalamalar = np.array([degerler[indeks == i].mean() if np.any(indeks == i) else np.nan
                            for i in range(1, len(kutular))])
    merkezler = (kutular[:-1] + kutular[1:]) / 2
    return merkezler, ortalamalar


def rgb(kare):
    """matplotlib için BGR -> RGB."""
    return cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)


# ---------------------------------------------------------------------------
# (a) + (b): filtre başına önce / sonra ve spektrum
# ---------------------------------------------------------------------------

def filtre_ornekleri(filtre, kareler):
    """Bir filtre için 3 örnek x [önce, sonra, spektrum önce, spektrum sonra] çizer."""
    fig, eksenler = plt.subplots(len(kareler), 4, figsize=(15, 3.6 * len(kareler)))

    for satir, (ek, baslik, kare) in enumerate(kareler):
        sonra = on_isleme.on_isle(kare, filtre)
        spektrum_once = log_spektrum(kare)
        spektrum_sonra = log_spektrum(sonra)
        # Aynı renk ölçeği: farkın görünmesi için önceki spektrumun aralığı kullanılır
        alt, ust = np.percentile(spektrum_once, [1, 99.9])

        eksenler[satir, 0].imshow(rgb(kare))
        eksenler[satir, 0].set_title(f"{baslik}\nönce", fontsize=9)
        eksenler[satir, 1].imshow(rgb(sonra))
        eksenler[satir, 1].set_title(f"sonra: {filtre}", fontsize=9)
        eksenler[satir, 2].imshow(spektrum_once, cmap="magma", vmin=alt, vmax=ust)
        eksenler[satir, 2].set_title("log |F| önce (merkez = düşük frekans)", fontsize=9)
        eksenler[satir, 3].imshow(spektrum_sonra, cmap="magma", vmin=alt, vmax=ust)
        eksenler[satir, 3].set_title("log |F| sonra (aynı renk ölçeği)", fontsize=9)
        for ax in eksenler[satir]:
            ax.axis("off")

    fig.suptitle(f"Ön işleme filtresi: {on_isleme.FILTRE_ACIKLAMALARI[filtre]}", fontsize=13)
    fig.tight_layout()
    fig.savefig(os.path.join(CIKTI_KLASORU, f"{filtre}_ornekler.png"), dpi=110)
    plt.close(fig)


def tum_filtreler(ek, baslik, kare):
    """Bir örnek kareyi tüm filtrelerle yan yana gösterir (2 x 3 ızgara)."""
    fig, eksenler = plt.subplots(2, 3, figsize=(13, 7.5))
    for ax, filtre in zip(eksenler.ravel(), on_isleme.FILTRELER):
        ax.imshow(rgb(on_isleme.on_isle(kare, filtre)))
        ax.set_title(on_isleme.FILTRE_ACIKLAMALARI[filtre], fontsize=9)
        ax.axis("off")
    fig.suptitle(baslik, fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(CIKTI_KLASORU, f"tum_filtreler_{ek}.png"), dpi=110)
    plt.close(fig)


def spektrum_orani_grafigi(kareler):
    """Her örnek kare için, filtre başına radyal spektrum oranını çizer."""
    fig, eksenler = plt.subplots(1, len(kareler), figsize=(5.2 * len(kareler), 4.3), sharey=True)

    for ax, (ek, baslik, kare) in zip(eksenler, kareler):
        gri_once = cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY).astype(np.float32)
        frekans, once = radyal_ortalama(np.abs(np.fft.fftshift(np.fft.fft2(gri_once))))
        for filtre in on_isleme.FILTRELER[1:]:
            sonra_kare = on_isleme.on_isle(kare, filtre)
            gri_sonra = cv2.cvtColor(sonra_kare, cv2.COLOR_BGR2GRAY).astype(np.float32)
            _, sonra = radyal_ortalama(np.abs(np.fft.fftshift(np.fft.fft2(gri_sonra))))
            ax.plot(frekans, sonra / once, linewidth=1.8, label=filtre)
        ax.axhline(1.0, color="gray", linestyle="--", linewidth=1)
        ax.set_yscale("log")
        ax.set_xlabel("Uzamsal frekans (devir / piksel)")
        ax.set_title(baslik, fontsize=9)
        ax.grid(True, alpha=0.3)
    eksenler[0].set_ylabel("|F(sonra)| / |F(önce)|  (log)")
    eksenler[0].legend(fontsize=8)
    fig.suptitle("Filtrelerin deneysel frekans yanıtı (radyal ortalama; < 1: bastırma, > 1: vurgu)",
                 fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(CIKTI_KLASORU, "spektrum_orani.png"), dpi=120)
    plt.close(fig)


# ---------------------------------------------------------------------------
# (c) Gauss ve unsharp mask çekirdekleri ve frekans yanıtları
# ---------------------------------------------------------------------------

def gauss_cekirdegi():
    """cv2.GaussianBlur'un kullandığı 5x5 çekirdek (iki 1B çekirdeğin dış çarpımı)."""
    tek_boyut = cv2.getGaussianKernel(on_isleme.GAUSS_CEKIRDEK[0], on_isleme.GAUSS_SIGMA)
    return tek_boyut @ tek_boyut.T


def unsharp_cekirdegi():
    """Unsharp mask çekirdeği: (1 + k) * delta - k * G.

    kare + k * (kare - G*kare) = ((1 + k) * delta - k * G) * kare
    (* evrişim, delta birim dürtü: merkezi 1, diğerleri 0)
    """
    gauss = gauss_cekirdegi()
    delta = np.zeros_like(gauss)
    delta[gauss.shape[0] // 2, gauss.shape[1] // 2] = 1.0
    k = on_isleme.KESKINLESTIRME_K
    return (1 + k) * delta - k * gauss


def frekans_kesiti(cekirdek, boyut=256):
    """Çekirdeğin 2B frekans yanıtının fy = 0 doğrultusundaki kesitini döndürür.

    Çekirdek sıfırlarla boyut x boyut'a doldurulup FFT alınır.
    Çıktı: (frekanslar 0..0.5 devir/piksel, |H|)
    """
    dolu = np.zeros((boyut, boyut))
    dolu[:cekirdek.shape[0], :cekirdek.shape[1]] = cekirdek
    yanit = np.abs(np.fft.fft2(dolu))
    frekanslar = np.fft.fftfreq(boyut)[: boyut // 2 + 1]
    frekanslar[-1] = 0.5
    return frekanslar, yanit[0, : boyut // 2 + 1]


def cekirdek_grafigi():
    """Çekirdek değerlerini ve frekans yanıtlarını tek bir görselde çizer."""
    gauss = gauss_cekirdegi()
    unsharp = unsharp_cekirdegi()

    fig = plt.figure(figsize=(15, 4.8))
    eksen_g = fig.add_subplot(1, 3, 1)
    eksen_u = fig.add_subplot(1, 3, 2)
    eksen_f = fig.add_subplot(1, 3, 3)

    for ax, cekirdek, baslik, cmap in [
        (eksen_g, gauss, f"Gauss çekirdeği 5x5, sigma = {on_isleme.GAUSS_SIGMA}", "Blues"),
        (eksen_u, unsharp, f"Unsharp mask çekirdeği, k = {on_isleme.KESKINLESTIRME_K}", "RdBu_r"),
    ]:
        sinir = np.abs(cekirdek).max()
        ax.imshow(cekirdek, cmap=cmap, vmin=-sinir if cekirdek.min() < 0 else 0, vmax=sinir)
        for (i, j), deger in np.ndenumerate(cekirdek):
            ax.text(j, i, f"{deger:.3f}", ha="center", va="center", fontsize=8)
        ax.set_title(baslik, fontsize=10)
        ax.set_xticks([])
        ax.set_yticks([])

    frekans, h_gauss = frekans_kesiti(gauss)
    _, h_unsharp = frekans_kesiti(unsharp)
    eksen_f.plot(frekans, h_gauss, linewidth=2, label="Gauss (alçak geçiren)")
    eksen_f.plot(frekans, h_unsharp, linewidth=2, label="Unsharp mask (yüksek frekans vurgusu)")
    eksen_f.axhline(1.0, color="gray", linestyle="--", linewidth=1, label="Filtresiz (|H| = 1)")
    eksen_f.set_xlabel("Uzamsal frekans fx (devir / piksel), fy = 0")
    eksen_f.set_ylabel("|H(fx, 0)|")
    eksen_f.set_title("Frekans yanıtı (1B kesit)", fontsize=10)
    eksen_f.grid(True, alpha=0.3)
    eksen_f.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(os.path.join(CIKTI_KLASORU, "cekirdekler.png"), dpi=120)
    plt.close(fig)

    # Raporda kullanmak için sayısal değerleri de yazdır
    print("Gauss çekirdeği (5x5, sigma=1.0):")
    print(np.array2string(gauss, precision=4, suppress_small=True))
    print(f"Gauss |H| en yüksek frekansta (0.5 devir/piksel): {h_gauss[-1]:.4f}")
    print(f"Unsharp |H| en yüksek frekansta (0.5 devir/piksel): {h_unsharp[-1]:.4f}")
    yari = frekans[np.argmin(np.abs(h_gauss - 0.5))]
    print(f"Gauss |H| = 0.5 olduğu frekans (yarı genlik): ~{yari:.3f} devir/piksel")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    os.makedirs(CIKTI_KLASORU, exist_ok=True)
    kareler = [(ek, baslik, kare_oku(video, kare_no)) for ek, baslik, video, kare_no in ORNEKLER]

    for filtre in on_isleme.FILTRELER[1:]:   # "yok" için önce/sonra anlamsız
        filtre_ornekleri(filtre, kareler)
    for ek, baslik, kare in kareler:
        tum_filtreler(ek, baslik, kare)
    spektrum_orani_grafigi(kareler)
    cekirdek_grafigi()

    print(f"Görseller yazıldı: {CIKTI_KLASORU}/")


if __name__ == "__main__":
    main()
