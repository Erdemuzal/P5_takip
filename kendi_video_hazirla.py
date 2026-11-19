"""
kendi_video_hazirla.py - Ham telefon videosunu veri setine hazırlar
===================================================================

Amaç:
    kendi_videolar_ham/ klasöründeki ham bir telefon videosunu, projedeki
    diğer videolarla aynı biçime getirip videolar/ klasörüne yazmak:

    1) Baştaki boş kısmı kırpar: hedefin ilk karede tamamen görünmesi için
       video, verilen başlangıç karesinden (veya saniyesinden) itibaren alınır.
    2) Sabit 30 fps'ye çevirir. Telefonlar çoğu zaman 60 fps veya değişken kare
       hızıyla (VFR) çeker. Kare numarasına göre "her ikinci kareyi al" demek
       VFR videoda zamanlamayı bozar. Bu yüzden her karenin zaman damgası
       okunur; çıktıdaki n. kare için hedef zaman
           t0 + n * (1000 / 30) ms
       olarak hesaplanır ve bu zamana EN YAKIN kaynak kare yazılır.
       Kaynak zaten 30 fps ise kareler birebir kopyalanmış olur.
    3) Özgün çözünürlüğü korur (büyütme yapılmaz); ses yazılmaz.
    4) Codec ve kapsayıcı diğer videolarla aynıdır: OpenCV VideoWriter, mp4v.
    5) Hedef dosya varsa ÜZERİNE YAZMAZ, hata verip durur.
    6) İşlemi veri_seti/kendi_cekimler.csv dosyasına kaydeder (özgün dosya adı,
       kırpma noktası, fps dönüşümü) ve videoyu kaynak haritasına
       "kendi çekimim" olarak ekler.

    Özgün (ham) dosya yalnızca okunur, hiçbir zaman değiştirilmez.

Kullanım:
    python kendi_video_hazirla.py kendi_videolar_ham/S4.1_cikip_girme.mp4.mp4 videolar/S4_cikis_06.mp4 --baslangic-karesi 36 --not "açıklama"
    python kendi_video_hazirla.py <kaynak> <hedef> --baslangic-saniye 1.2

    --kayit-yok : kendi_cekimler.csv ve kaynak haritasına yazma (deneme amaçlı)

Sonra:
    python veri_seti_listesi.py                         (liste.csv'yi güncelle)
    python gt_etiketle.py videolar/S4_cikis_06.mp4      (GT etiketle)
"""

import argparse
import csv
import os
import sys

import cv2

import veri_seti_listesi
import video_giris

HEDEF_FPS = 30.0
KAYIT_YOLU = os.path.join("veri_seti", "kendi_cekimler.csv")
KAYIT_SUTUNLARI = ["video", "ozgun_dosya", "ozgun_cozunurluk", "ozgun_fps", "ozgun_kare_sayisi",
                   "ozgun_sure_s", "kirpma_baslangic_karesi", "kirpma_baslangic_s", "hedef_fps",
                   "fps_donusumu", "cikti_kare_sayisi", "cikti_sure_s", "codec", "ses", "not"]


# ---------------------------------------------------------------------------
# 1) Kaynak videonun zaman damgaları ve kırpma başlangıcı
# ---------------------------------------------------------------------------

def zaman_damgalarini_oku(kaynak):
    """Kaynaktaki her karenin sunum zamanını (ms) okur.

    Kareler çözülür ama saklanmaz (bellek dostu). Sonuç, kaynak kare
    numarasına göre sıralı bir listedir.
    """
    cap = cv2.VideoCapture(kaynak)
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {kaynak}")
    zamanlar = []
    while True:
        okundu, _ = cap.read()
        if not okundu:
            break
        zamanlar.append(cap.get(cv2.CAP_PROP_POS_MSEC))
    cap.release()
    return zamanlar


def baslangic_karesini_bul(zamanlar, baslangic_karesi, baslangic_saniye):
    """Kırpma başlangıcını kare numarası olarak döndürür.

    Saniye verilmişse, zamanı o saniyeye eşit veya ondan büyük olan ilk kare
    seçilir (0.5 ms tolerans, yuvarlama hataları için).
    """
    if baslangic_saniye is None:
        if not 0 <= baslangic_karesi < len(zamanlar):
            raise ValueError(f"Başlangıç karesi 0 ile {len(zamanlar) - 1} arasında olmalı.")
        return baslangic_karesi

    hedef_ms = baslangic_saniye * 1000
    for indeks, zaman in enumerate(zamanlar):
        if zaman >= hedef_ms - 0.5:
            return indeks
    raise ValueError(f"Video {baslangic_saniye} saniyeden kısa.")


# ---------------------------------------------------------------------------
# 2) Zaman damgasına göre sabit 30 fps'ye dönüştürme
# ---------------------------------------------------------------------------

def kareleri_sec(zamanlar, baslangic):
    """Çıktıya yazılacak kaynak kare numaralarını zaman damgasına göre seçer.

    Çıktıdaki n. karenin hedef zamanı t0 + n * (1000 / 30) ms'dir. Hedef
    zaman kaynak videonun son karesini geçene kadar devam edilir; her hedef
    zaman için ona en yakın kaynak kare seçilir. Eşitlikte sonraki kare seçilir.

    Örnek (60 fps kaynak, kareler 16.67 ms arayla):
        >>> kareleri_sec([0, 16.67, 33.33, 50.0, 66.67], 0)
        [0, 2, 4]
    """
    kare_suresi = 1000.0 / HEDEF_FPS
    t0 = zamanlar[baslangic]
    secilenler = []
    hedef_zaman = t0

    for indeks in range(baslangic, len(zamanlar)):
        zaman = zamanlar[indeks]
        # Bu karenin zamanına kadar gelen tüm hedef zamanları doldur
        while hedef_zaman <= zaman + 1e-6:
            onceki_daha_yakin = (indeks > baslangic and
                                 abs(zamanlar[indeks - 1] - hedef_zaman) < abs(zaman - hedef_zaman))
            secilenler.append(indeks - 1 if onceki_daha_yakin else indeks)
            hedef_zaman = t0 + len(secilenler) * kare_suresi

    return secilenler


def videoyu_yaz(kaynak, hedef, secilenler):
    """Seçilen kaynak kareleri sırayla mp4v codec'iyle hedef dosyaya yazar."""
    secilen_kume = set(secilenler)
    cap = cv2.VideoCapture(kaynak)
    yazici = None
    sira = 0          # secilenler listesinde sıradaki öğe
    indeks = -1

    while sira < len(secilenler):
        okundu, kare = cap.read()
        if not okundu:
            break
        indeks += 1
        if indeks not in secilen_kume:
            continue
        if yazici is None:
            yukseklik, genislik = kare.shape[:2]   # özgün çözünürlük korunur
            yazici = cv2.VideoWriter(hedef, cv2.VideoWriter_fourcc(*"mp4v"), HEDEF_FPS,
                                     (genislik, yukseklik))
            if not yazici.isOpened():
                raise IOError(f"Video yazıcı açılamadı: {hedef}")
        # Aynı kaynak kare birden fazla seçilmişse (kaynak 30 fps'den yavaşsa) tekrarla
        while sira < len(secilenler) and secilenler[sira] == indeks:
            yazici.write(kare)
            sira += 1

    cap.release()
    if yazici is not None:
        yazici.release()
    return sira


# ---------------------------------------------------------------------------
# 3) Kayıt
# ---------------------------------------------------------------------------

def fps_aciklamasi(zamanlar):
    """Kaynak fps'yi ve sabit/değişken olduğunu açıklayan metni üretir."""
    araliklar = sorted({round(b - a, 2) for a, b in zip(zamanlar, zamanlar[1:])})
    ortalama = 1000 * (len(zamanlar) - 1) / (zamanlar[-1] - zamanlar[0])
    if len(araliklar) == 1:
        return f"{ortalama:.2f} (sabit)"
    return f"{ortalama:.2f} (değişken: " + "/".join(f"{a:.2f}" for a in araliklar) + " ms)"


def donusum_aciklamasi(secilenler):
    """Hangi kaynak kare adımlarının kullanıldığını açıklayan metni üretir."""
    adimlar = [b - a for a, b in zip(secilenler, secilenler[1:])]
    if set(adimlar) == {1}:
        return "yok (30 fps sabit; kareler birebir kopyalandı)"
    sayilar = sorted(((adimlar.count(a), a) for a in set(adimlar)), reverse=True)
    metin = ", ".join(f"{adim} → {sayi} kez" for sayi, adim in sayilar)
    return f"zaman damgasına göre en yakın kare (her 33.33 ms için); kaynak kare adımları: {metin}"


def kayit_ekle(satir):
    """Satırı kendi_cekimler.csv'ye ekler; aynı video için eski satır varsa değiştirir."""
    satirlar = []
    if os.path.exists(KAYIT_YOLU):
        with open(KAYIT_YOLU, newline="", encoding="utf-8") as dosya:
            satirlar = [s for s in csv.DictReader(dosya) if s["video"] != satir["video"]]
    satirlar.append(satir)
    satirlar.sort(key=lambda s: s["video"])

    with open(KAYIT_YOLU, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=KAYIT_SUTUNLARI, lineterminator="\n")
        yazici.writeheader()
        yazici.writerows(satirlar)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def hazirla(kaynak, hedef, baslangic_karesi=0, baslangic_saniye=None, aciklama="", kayit=True):
    """Ham videoyu kırpıp 30 fps'ye çevirir; isteğe bağlı olarak kaydını tutar.

    Çıktı:
        dict: kendi_cekimler.csv'ye yazılan (veya yazılacak) satır.
    """
    if os.path.exists(hedef):
        raise FileExistsError(f"{hedef} zaten var; üzerine yazılmaz.")

    bilgi = video_giris.video_bilgisi_oku(kaynak)
    zamanlar = zaman_damgalarini_oku(kaynak)
    baslangic = baslangic_karesini_bul(zamanlar, baslangic_karesi, baslangic_saniye)
    secilenler = kareleri_sec(zamanlar, baslangic)

    klasor = os.path.dirname(hedef)
    if klasor:
        os.makedirs(klasor, exist_ok=True)
    yazilan = videoyu_yaz(kaynak, hedef, secilenler)

    satir = {
        "video": os.path.basename(hedef),
        "ozgun_dosya": os.path.basename(kaynak),
        "ozgun_cozunurluk": f"{bilgi['genislik']}x{bilgi['yukseklik']}",
        "ozgun_fps": fps_aciklamasi(zamanlar),
        "ozgun_kare_sayisi": len(zamanlar),
        "ozgun_sure_s": f"{bilgi['sure_s']:.3f}",
        "kirpma_baslangic_karesi": baslangic,
        "kirpma_baslangic_s": f"{zamanlar[baslangic] / 1000:.3f}",
        "hedef_fps": int(HEDEF_FPS),
        "fps_donusumu": donusum_aciklamasi(secilenler),
        "cikti_kare_sayisi": yazilan,
        "cikti_sure_s": f"{yazilan / HEDEF_FPS:.3f}",
        "codec": "mp4v (OpenCV VideoWriter)",
        "ses": "yok",
        "not": aciklama,
    }

    if kayit:
        kayit_ekle(satir)
        veri_seti_listesi.kaynak_kaydet(satir["video"], "kendi çekimim")

    return satir


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="Ham telefon videosunu veri setine hazırlar")
    ayristirici.add_argument("kaynak", help="Ham video, örn. kendi_videolar_ham/xxx.mp4")
    ayristirici.add_argument("hedef", help="Çıktı, örn. videolar/S4_cikis_08.mp4")
    baslangic = ayristirici.add_mutually_exclusive_group()
    baslangic.add_argument("--baslangic-karesi", type=int, default=0,
                           help="Kırpma başlangıcı (kaynak kare numarası)")
    baslangic.add_argument("--baslangic-saniye", type=float, default=None,
                           help="Kırpma başlangıcı (saniye)")
    ayristirici.add_argument("--not", dest="aciklama", default="",
                             help="kendi_cekimler.csv'ye yazılacak açıklama")
    ayristirici.add_argument("--kayit-yok", action="store_true",
                             help="kendi_cekimler.csv ve kaynak haritasına yazma (deneme)")
    args = ayristirici.parse_args()

    satir = hazirla(args.kaynak, args.hedef, args.baslangic_karesi, args.baslangic_saniye,
                    args.aciklama, kayit=not args.kayit_yok)

    print(f"{satir['ozgun_dosya']} -> {args.hedef}")
    print(f"  Kırpma: kare {satir['kirpma_baslangic_karesi']} ({satir['kirpma_baslangic_s']} s)")
    print(f"  Özgün: {satir['ozgun_cozunurluk']}, {satir['ozgun_fps']} fps, {satir['ozgun_kare_sayisi']} kare")
    print(f"  Çıktı: {satir['cikti_kare_sayisi']} kare, {satir['cikti_sure_s']} s, 30 fps")
    print(f"  FPS dönüşümü: {satir['fps_donusumu']}")
    if args.kayit_yok:
        print("  (--kayit-yok: kendi_cekimler.csv ve kaynak haritası değiştirilmedi)")
    else:
        print(f"  Kaydedildi: {KAYIT_YOLU}. Listeyi güncellemek için: python veri_seti_listesi.py")


if __name__ == "__main__":
    main()
