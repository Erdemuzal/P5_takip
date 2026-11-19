"""
veri_seti_listesi.py - Veri seti listesini (veri_seti/liste.csv) üretir
=======================================================================

Amaç:
    videolar/ klasöründeki tüm videoları tarayıp her biri için senaryo,
    kaynak, çözünürlük, fps, süre, kare sayısı ve GT aralığı bilgilerini
    veri_seti/liste.csv dosyasına yazmak.

Kaynak bilgisi:
    Videoyu üreten betikler (sentetik_video.py, veri_seti_indir.py) her
    videonun kaynağını veri_seti/kaynak_haritasi.csv dosyasına kaydeder.
    Bu dosyada bulunmayan videolar "kendi çekimim" sayılır.

Dosya adı kuralı:
    videolar/S1_normal_01.mp4  <->  ground_truth/S1_normal_01_gt.csv
    Senaryo, dosya adının baştaki kısmından okunur (S1 ... S5).

Çalıştırma:
    python veri_seti_listesi.py
"""

import csv
import os

import pandas as pd

import video_giris

VIDEO_KLASORU = "videolar"
GT_KLASORU = "ground_truth"
VERI_SETI_KLASORU = "veri_seti"
LISTE_YOLU = os.path.join(VERI_SETI_KLASORU, "liste.csv")
KAYNAK_HARITASI_YOLU = os.path.join(VERI_SETI_KLASORU, "kaynak_haritasi.csv")

VIDEO_UZANTILARI = (".mp4", ".avi", ".mov")

SENARYO_ACIKLAMALARI = {
    "S1": "S1 - Normal hareket",
    "S2": "S2 - Hızlı hareket",
    "S3": "S3 - Kısa süreli kapanma",
    "S4": "S4 - Kadrajdan çıkıp geri girme",
    "S5": "S5 - Kamera hareketi / düşük ışık",
}


def kaynak_haritasini_oku():
    """Kaynak haritasını {video_adi: kaynak} sözlüğü olarak okur."""
    if not os.path.exists(KAYNAK_HARITASI_YOLU):
        return {}
    with open(KAYNAK_HARITASI_YOLU, newline="", encoding="utf-8") as dosya:
        return {satir["video"]: satir["kaynak"] for satir in csv.DictReader(dosya)}


def kaynak_kaydet(video_adi, kaynak):
    """Bir videonun kaynağını haritaya ekler veya günceller.

    Örnek:
        >>> kaynak_kaydet("S1_normal_01.mp4", "sentetik")
    """
    harita = kaynak_haritasini_oku()
    harita[video_adi] = kaynak

    os.makedirs(VERI_SETI_KLASORU, exist_ok=True)
    with open(KAYNAK_HARITASI_YOLU, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.writer(dosya)
        yazici.writerow(["video", "kaynak"])
        for ad in sorted(harita):
            yazici.writerow([ad, harita[ad]])


def gt_yolu_bul(video_adi):
    """Videoya karşılık gelen GT dosyasının yolunu döndürür.

    Örnek:
        >>> gt_yolu_bul("S1_normal_01.mp4")
        'ground_truth/S1_normal_01_gt.csv'
    """
    govde = os.path.splitext(video_adi)[0]
    return os.path.join(GT_KLASORU, govde + "_gt.csv")


def gt_araligi(gt_yolu):
    """GT'nin kaç karede bir etiketlendiğini döndürür (GT yoksa boş metin).

    Örnek: her kare etiketliyse 1, her 10 karede bir etiketliyse 10.
    """
    if not os.path.exists(gt_yolu):
        return ""
    gt = pd.read_csv(gt_yolu)
    if len(gt) < 2:
        return 1
    return int(gt["frame"].diff().median())


def kaynak_turu(video_adi, harita=None):
    """Videonun kaynak türünü döndürür: "sentetik", "OTB" veya "kendi çekimim".

    Kaynak haritasındaki ayrıntılı metin (ör. "OTB (Suv: OCC, IPR, OV)")
    kısa türe indirgenir; haritada olmayan videolar "kendi çekimim" sayılır.

    Örnek:
        >>> kaynak_turu("S4_cikis_03.mp4")
        'OTB'
    """
    if harita is None:
        harita = kaynak_haritasini_oku()
    kaynak = harita.get(video_adi, "kendi çekimim")
    if kaynak.startswith("OTB"):
        return "OTB"
    return kaynak


def senaryo_bul(video_adi):
    """Dosya adından senaryo açıklamasını bulur (bilinmiyorsa "Belirsiz")."""
    kod = video_adi[:2].upper()
    return SENARYO_ACIKLAMALARI.get(kod, "Belirsiz")


def video_listesi():
    """videolar/ klasöründeki video dosyalarının adlarını sıralı döndürür."""
    if not os.path.isdir(VIDEO_KLASORU):
        return []
    return sorted(ad for ad in os.listdir(VIDEO_KLASORU)
                  if ad.lower().endswith(VIDEO_UZANTILARI))


def liste_olustur():
    """veri_seti/liste.csv dosyasını baştan üretir ve satır listesini döndürür."""
    harita = kaynak_haritasini_oku()
    satirlar = []

    for video_adi in video_listesi():
        bilgi = video_giris.video_bilgisi_oku(os.path.join(VIDEO_KLASORU, video_adi))
        satirlar.append({
            "video": video_adi,
            "senaryo": senaryo_bul(video_adi),
            "kaynak": harita.get(video_adi, "kendi çekimim"),
            "cozunurluk": f"{bilgi['genislik']}x{bilgi['yukseklik']}",
            "fps": round(bilgi["fps"], 2),
            "sure_s": round(bilgi["sure_s"], 2),
            "kare_sayisi": bilgi["kare_sayisi"],
            "gt_araligi": gt_araligi(gt_yolu_bul(video_adi)),
        })

    os.makedirs(VERI_SETI_KLASORU, exist_ok=True)
    sutunlar = ["video", "senaryo", "kaynak", "cozunurluk", "fps", "sure_s",
                "kare_sayisi", "gt_araligi"]
    with open(LISTE_YOLU, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=sutunlar)
        yazici.writeheader()
        yazici.writerows(satirlar)

    print(f"Veri seti listesi yazıldı: {LISTE_YOLU} ({len(satirlar)} video)")
    return satirlar


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    liste_olustur()
