"""
rapor.py - Raporlama ve çıktı kaydetme
======================================

Amaç:
    Takip kayıtlarını ve olayları CSV'ye yazmak, rota ve hız grafiklerini
    çizmek, kareler üzerine takip bilgilerini (kutu, rota, hız, durum) çizmek
    ve işlenmiş videoyu kaydetmek için yardımcı fonksiyonlar sağlamak.
    Çıktılar genellikle ciktilar/ klasörüne yazılır.

Bağımlılıklar: pandas, matplotlib, cv2, Pillow (Türkçe karakterli yazı için)
"""

import csv
import os

import cv2
import matplotlib
matplotlib.use("Agg")   # grafikleri pencere açmadan doğrudan dosyaya kaydet
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

import analiz

KALIBRASYON_NOTU = ("Not: Kamera kalibre edilmediği için hız fiziksel birim (m/s) "
                    "değil, piksel/saniye cinsindendir.")

# Çizim renkleri (OpenCV BGR sırası kullanır)
YESIL = (0, 200, 0)
KIRMIZI = (0, 0, 255)
SARI = (0, 220, 255)
MAVI = (255, 120, 0)

# cv2.putText Türkçe karakterleri (ş, ğ, ı, İ ...) çizemez. Bu yüzden yazılar
# Pillow ile çizilir. Font olarak matplotlib ile birlikte gelen DejaVu Sans
# kullanılır; böylece her bilgisayarda aynı font bulunur.
_FONT_YOLU = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans.ttf")
_FONTLAR = {}   # boyut -> font (her karede yeniden yüklememek için)


def _font_al(boyut):
    """İstenen boyuttaki fontu döndürür (ilk kullanımda yükler)."""
    if boyut not in _FONTLAR:
        _FONTLAR[boyut] = ImageFont.truetype(_FONT_YOLU, boyut)
    return _FONTLAR[boyut]


# ---------------------------------------------------------------------------
# CSV çıktıları
# ---------------------------------------------------------------------------

def csv_kaydet(kayitlar, yol):
    """Kayıt listesini ortak formatta CSV dosyasına yazar.

    Girdi:
        kayitlar (list[dict]): analiz.kayit_olustur() çıktılarının listesi.
        yol (str): Kaydedilecek dosya yolu, örn. "ciktilar/yaya1_CSRT.csv".

    Çıktı:
        None (dosya diske yazılır). Sütun sırası analiz.SUTUNLAR'dır;
        None değerler boş hücre olarak yazılır.

    Örnek:
        >>> csv_kaydet(kayitlar, "ciktilar/yaya1_CSRT.csv")
    """
    _klasoru_olustur(yol)
    with open(yol, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=analiz.SUTUNLAR)
        yazici.writeheader()
        for kayit in kayitlar:
            # None değerleri boş metne çevir (LOST satırlarındaki boş hücreler)
            satir = {sutun: ("" if kayit[sutun] is None else kayit[sutun])
                     for sutun in analiz.SUTUNLAR}
            yazici.writerow(satir)


def olaylari_kaydet(olaylar, yol):
    """Olay listesini (kayıp, yeniden görünme, yeniden tespit) CSV'ye yazar.

    Girdi:
        olaylar (list[dict]): "frame", "time_s", "olay", "aciklama" anahtarlı sözlükler.
        yol (str): Dosya yolu, örn. "ciktilar/yaya1_CSRT_olaylar.csv".

    Örnek:
        >>> olaylari_kaydet(oturum.tum_olaylar(), "ciktilar/yaya1_CSRT_olaylar.csv")
    """
    _klasoru_olustur(yol)
    sutunlar = ["frame", "time_s", "olay", "aciklama"]
    with open(yol, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=sutunlar)
        yazici.writeheader()
        yazici.writerows(olaylar)


def _klasoru_olustur(dosya_yolu):
    """Dosyanın yazılacağı klasör yoksa oluşturur."""
    klasor = os.path.dirname(str(dosya_yolu))
    if klasor:
        os.makedirs(klasor, exist_ok=True)


# ---------------------------------------------------------------------------
# Grafikler
# ---------------------------------------------------------------------------

def rota_grafigi(df, yol, ilk_kare=None):
    """Hedefin merkez noktalarından (cx, cy) rota grafiği çizip kaydeder.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu.
        yol (str): PNG dosya yolu, örn. "ciktilar/yaya1_rota.png".
        ilk_kare (numpy.ndarray | None): Verilirse sol tarafa bu karenin
            üzerine rota çizilir; sağ tarafa ayrı bir grafik çizilir.

    Çıktı:
        None (grafik dosyaya kaydedilir).
        Not: Görüntü koordinatlarında y aşağı doğru artar; bu yüzden ayrı
        grafikte y ekseni ters çevrilir.

    Örnek:
        >>> rota_grafigi(df, "ciktilar/yaya1_rota.png", ilk_kare)
    """
    # LOST satırlarında cx, cy boş (NaN) olduğu için çizgi orada kendiliğinden kesilir
    cx = pd.to_numeric(df["cx"], errors="coerce")
    cy = pd.to_numeric(df["cy"], errors="coerce")
    gecerli = df[cx.notna()]

    if ilk_kare is not None:
        fig, (ax_kare, ax_grafik) = plt.subplots(1, 2, figsize=(13, 5))
        # OpenCV BGR kullanır, matplotlib RGB bekler
        ax_kare.imshow(cv2.cvtColor(ilk_kare, cv2.COLOR_BGR2RGB))
        _rotayi_ciz(ax_kare, cx, cy, gecerli)
        ax_kare.set_title("İlk kare üzerinde rota")
        ax_kare.axis("off")
    else:
        fig, ax_grafik = plt.subplots(figsize=(7, 5))

    _rotayi_ciz(ax_grafik, cx, cy, gecerli)
    ax_grafik.invert_yaxis()            # görüntü koordinatları gibi: y aşağı doğru artar
    ax_grafik.set_aspect("equal", adjustable="datalim")
    ax_grafik.set_xlabel("x (piksel)")
    ax_grafik.set_ylabel("y (piksel)")
    ax_grafik.set_title("Hedef merkezinin rotası")
    ax_grafik.grid(True, alpha=0.3)
    ax_grafik.legend(loc="best")

    fig.tight_layout()
    _klasoru_olustur(yol)
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def _rotayi_ciz(ax, cx, cy, gecerli):
    """Rota çizgisini, başlangıç ve bitiş noktalarını verilen eksene çizer."""
    ax.plot(cx, cy, "-", color="tab:blue", linewidth=1.8, label="Rota")
    if len(gecerli) > 0:
        ilk = gecerli.iloc[0]
        son = gecerli.iloc[-1]
        ax.plot(ilk["cx"], ilk["cy"], "o", color="green", markersize=9, label="Başlangıç")
        ax.plot(son["cx"], son["cy"], "s", color="red", markersize=9, label="Bitiş")


def lost_araliklari(df):
    """Tablodaki kesintisiz LOST aralıklarını (başlangıç, bitiş zamanı) olarak döndürür.

    Çıktı:
        list[tuple]: [(baslangic_s, bitis_s), ...]

    Örnek:
        >>> lost_araliklari(df)
        [(2.0, 2.6667)]
    """
    araliklar = []
    baslangic = None
    son_zaman = None
    for _, satir in df.iterrows():
        if satir["status"] == "LOST":
            if baslangic is None:
                baslangic = satir["time_s"]
            son_zaman = satir["time_s"]
        elif baslangic is not None:
            araliklar.append((baslangic, son_zaman))
            baslangic = None
    if baslangic is not None:
        araliklar.append((baslangic, son_zaman))
    return araliklar


def hiz_grafigi(df, yol):
    """Zamana göre piksel hızını (time_s - speed_px_s) çizip kaydeder.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu.
        yol (str): PNG dosya yolu, örn. "ciktilar/yaya1_hiz.png".

    Çıktı:
        None (grafik dosyaya kaydedilir). LOST aralıkları kırmızı gölgeli
        bölge olarak gösterilir; bu aralıklarda hız çizgisi kesilir.

    Örnek:
        >>> hiz_grafigi(df, "ciktilar/yaya1_hiz.png")
    """
    hiz = pd.to_numeric(df["speed_px_s"], errors="coerce")

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(df["time_s"], hiz, "-", color="tab:blue", linewidth=1.3, label="Hız")

    # Kayıp aralıklarını gölgelendir (etiket yalnızca bir kez eklenir)
    kare_suresi = df["time_s"].diff().median() if len(df) > 1 else 0
    for sira, (baslangic, bitis) in enumerate(lost_araliklari(df)):
        ax.axvspan(baslangic, bitis + kare_suresi, color="red", alpha=0.2,
                   label="Takip kaybı (LOST)" if sira == 0 else None)

    ax.set_xlabel("Zaman (s)")
    ax.set_ylabel("Hız (piksel/saniye)")
    ax.set_title("Zamana göre hedef hızı")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best")

    # Kalibrasyon notunu grafiğin altına yaz
    fig.text(0.5, 0.01, KALIBRASYON_NOTU, ha="center", fontsize=8, style="italic")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    _klasoru_olustur(yol)
    fig.savefig(yol, dpi=120)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Video çıktısı ve kare üzerine çizim
# ---------------------------------------------------------------------------

def video_yazici_olustur(yol, fps, genislik, yukseklik):
    """İşaretlenmiş kareleri kaydetmek için bir cv2.VideoWriter oluşturur.

    Girdi:
        yol (str): Çıktı video yolu, örn. "ciktilar/yaya1_CSRT.mp4".
        fps (float): Çıktı videonun fps değeri (giriş videosuyla aynı).
        genislik (int): Kare genişliği (piksel).
        yukseklik (int): Kare yüksekliği (piksel).

    Çıktı:
        cv2.VideoWriter: Açılmış yazıcı nesnesi. Kullanım sonunda
        yazici.release() çağrılmalı.

    Örnek:
        >>> yazici = video_yazici_olustur("ciktilar/out.mp4", 30.0, 1280, 720)
        >>> yazici.write(kare)
        >>> yazici.release()
    """
    _klasoru_olustur(yol)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    yazici = cv2.VideoWriter(str(yol), fourcc, fps, (int(genislik), int(yukseklik)))
    if not yazici.isOpened():
        raise IOError(f"Video yazıcı açılamadı: {yol}")
    return yazici


def yazilari_ciz(kare, satirlar, konum=(10, 8), boyut=18):
    """Kareye alt alta yazı satırları çizer (Türkçe karakter destekli).

    Girdi:
        kare (numpy.ndarray): BGR kare; üzerine doğrudan çizilir.
        satirlar (list[tuple]): [(metin, bgr_renk), ...]
        konum (tuple): İlk satırın sol üst köşesi (x, y).
        boyut (int): Yazı boyutu (piksel).

    Örnek:
        >>> yazilari_ciz(kare, [("Hız: 120.5 px/s", (255, 255, 255))])
    """
    # Kareyi Pillow görüntüsüne çevir (BGR -> RGB), yaz, sonra geri çevir
    resim = Image.fromarray(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB))
    cizim = ImageDraw.Draw(resim)
    font = _font_al(boyut)

    x, y = konum
    for metin, renk in satirlar:
        rgb = (renk[2], renk[1], renk[0])
        # Siyah kenarlık: yazı her arka planda okunabilsin
        cizim.text((x, y), metin, font=font, fill=rgb, stroke_width=2, stroke_fill=(0, 0, 0))
        y += boyut + 6

    kare[:] = cv2.cvtColor(np.array(resim), cv2.COLOR_RGB2BGR)


def kareye_ciz(kare, kayit, rota, toplam_kare, tahmin_merkezi=None, on_isleme_filtresi=None):
    """Kare üzerine takip bilgilerini çizer (kutu, rota, kare/zaman, hız, durum).

    Girdi:
        kare (numpy.ndarray): BGR kare; üzerine doğrudan çizilir.
        kayit (dict): Bu kareye ait kayıt (analiz.kayit_olustur çıktısı).
        rota (list): Şimdiye kadarki merkez noktaları; her eleman (cx, cy)
            veya hedef kayıpken None.
        toplam_kare (int): Videodaki toplam kare sayısı.
        tahmin_merkezi (tuple | None): Kalman tahmini (cx, cy); verilirse
            sarı bir daire olarak çizilir.
        on_isleme_filtresi (str | None): Etkin ön işleme filtresinin adı;
            verilirse küçük bir satır olarak yazılır. Çizim her zaman özgün
            (filtresiz) kare üzerine yapılır.

    Çıktı:
        numpy.ndarray: Aynı kare (kolay kullanım için geri döndürülür).

    Örnek:
        >>> kareye_ciz(kare, kayit, rota, bilgi["kare_sayisi"])
    """
    # 1) Rota (iz): ardışık noktaları çizgiyle birleştir, kayıp olan yerde kes
    for onceki, sonraki in zip(rota[:-1], rota[1:]):
        if onceki is not None and sonraki is not None:
            cv2.line(kare, (int(onceki[0]), int(onceki[1])),
                     (int(sonraki[0]), int(sonraki[1])), MAVI, 2)

    # 2) Kutu ve merkez noktası (yalnızca takip başarılıysa)
    takip_var = kayit["status"] == "OK"
    if takip_var:
        x, y, w, h = kayit["x"], kayit["y"], kayit["w"], kayit["h"]
        cv2.rectangle(kare, (x, y), (x + w, y + h), YESIL, 2)
        cv2.circle(kare, (int(kayit["cx"]), int(kayit["cy"])), 4, KIRMIZI, -1)
    else:
        # Kayıp uyarısı: kırmızı çerçeve
        yukseklik, genislik = kare.shape[:2]
        cv2.rectangle(kare, (0, 0), (genislik - 1, yukseklik - 1), KIRMIZI, 6)

    # 3) Kalman tahmini (varsa): sarı daire
    if tahmin_merkezi is not None:
        merkez = (int(tahmin_merkezi[0]), int(tahmin_merkezi[1]))
        cv2.circle(kare, merkez, 12, SARI, 2)
        cv2.drawMarker(kare, merkez, SARI, cv2.MARKER_CROSS, 16, 2)

    # 4) Yazılar
    hiz_metni = "-" if kayit["speed_px_s"] is None else f"{kayit['speed_px_s']:.1f} px/s"
    beyaz = (255, 255, 255)
    satirlar = [
        (f"Kare: {kayit['frame'] + 1} / {toplam_kare}", beyaz),
        (f"Zaman: {kayit['time_s']:.2f} s", beyaz),
        (f"Hız: {hiz_metni}", beyaz),
    ]
    if takip_var:
        satirlar.append(("Durum: Takip başarılı", YESIL))
    else:
        satirlar.append(("Durum: TAKİP KAYBEDİLDİ", KIRMIZI))
    if tahmin_merkezi is not None:
        satirlar.append(("Kalman tahmini gösteriliyor", SARI))
    if on_isleme_filtresi is not None:
        satirlar.append((f"Ön işleme: {on_isleme_filtresi}", (200, 200, 200)))

    # Yazı boyutu kare genişliğiyle orantılı: 640 px genişlikte yaklaşık 18 px
    boyut = max(10, round(kare.shape[1] / 36))
    yazilari_ciz(kare, satirlar, konum=(boyut // 2, boyut // 2), boyut=boyut)
    return kare
