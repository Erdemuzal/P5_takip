"""
veri_seti_indir.py - OTB-100 dizilerini indirir ve proje biçimine çevirir
=========================================================================

Amaç:
    Gerçek test videoları için OTB-100 (Object Tracking Benchmark) veri
    setinden, her senaryoya uygun dizileri indirmek; kare dizilerini mp4
    videoya, groundtruth_rect dosyalarını bizim GT biçimimize çevirmek.

Kaynak:
    Resmî sayfa (http://cvlab.hanyang.ac.kr/tracker_benchmark/) artık
    yayında olmadığı için dosyalar, resmî sayfanın Internet Archive
    (Wayback Machine) üzerindeki arşiv kopyasından indirilir. Ayrıntılar ve
    atıf bilgisi: veri_seti/KAYNAKLAR.md

Dizi seçimi:
    Diziler, OTB'nin kendi nitelik etiketlerine göre seçilmiştir:
        IV  aydınlatma değişimi     SV  ölçek değişimi      OCC kapanma
        DEF şekil bozulması         MB  hareket bulanıklığı FM  hızlı hareket
        IPR düzlem içi dönme        OPR düzlem dışı dönme   OV  kadraj dışına çıkma
        BC  karmaşık arka plan      LR  düşük çözünürlük

Notlar:
    - OTB dizileri resim dosyalarıdır ve fps bilgisi içermez; videolar
      30 fps kabul edilerek yazılır. Hız (px/s) değerleri bu kabule bağlıdır.
    - OTB'de hedef görünmese bile bir kutu yazılıdır. Biz kutuyu kadraja
      kırparız; kutu tamamen kadraj dışındaysa GT satırı boş bırakılır.
    - İndirilen ham zip dosyaları veri_seti/ham/ klasöründe tutulur ve
      GitHub'a yüklenmez.

Çalıştırma:
    python veri_seti_indir.py
"""

import csv
import os
import re
import time
import urllib.request
import zipfile

import cv2
import numpy as np

import veri_seti_listesi

KAYNAK_ADRESI = ("https://web.archive.org/web/2020id_/"
                 "http://cvlab.hanyang.ac.kr/tracker_benchmark/seq/{dizi}.zip")
HAM_KLASOR = os.path.join("veri_seti", "ham")
VIDEO_KLASORU = "videolar"
GT_KLASORU = "ground_truth"
OTB_FPS = 30.0   # OTB fps bilgisi içermez; 30 fps kabul edilir

# Seçilen diziler: (bizim video adımız, OTB dizi adı, GT dosyası, OTB nitelikleri)
# 01 ve 02 numaralı videolar sentetik olduğu için OTB videoları 03'ten başlar.
OTB_SECIMI = [
    # S1 - Normal hareket: az sayıda zorluk etiketi olan diziler
    ("S1_normal_03", "Dancer2", "groundtruth_rect.txt", "DEF"),
    ("S1_normal_04", "David2", "groundtruth_rect.txt", "IPR, OPR"),
    ("S1_normal_05", "Twinnings", "groundtruth_rect.txt", "SV, OPR"),
    # S2 - Hızlı hareket: FM (fast motion) etiketli diziler
    ("S2_hizli_03", "Jumping", "groundtruth_rect.txt", "MB, FM"),
    ("S2_hizli_04", "Deer", "groundtruth_rect.txt", "MB, FM, IPR, BC, LR"),
    ("S2_hizli_05", "Boy", "groundtruth_rect.txt", "SV, MB, FM, IPR, OPR"),
    # S3 - Kısa süreli kapanma: OCC (occlusion) etiketli diziler
    ("S3_kapanma_03", "Jogging", "groundtruth_rect.1.txt", "OCC, DEF, OPR"),
    ("S3_kapanma_04", "Subway", "groundtruth_rect.txt", "OCC, DEF, BC"),
    ("S3_kapanma_05", "Coupon", "groundtruth_rect.txt", "OCC, BC"),
    # S4 - Kadrajdan çıkma: OV (out-of-view) etiketli diziler
    ("S4_cikis_03", "Suv", "groundtruth_rect.txt", "OCC, IPR, OV"),
    ("S4_cikis_04", "Biker", "groundtruth_rect.txt", "SV, OCC, MB, FM, OPR, OV, LR"),
    ("S4_cikis_05", "Tiger2", "groundtruth_rect.txt", "IV, OCC, DEF, MB, FM, IPR, OPR, OV"),
    # S5 - Kamera hareketi / düşük ışık: IV ve MB etiketli diziler
    ("S5_kamera_03", "CarDark", "groundtruth_rect.txt", "IV, BC"),
    ("S5_kamera_04", "Man", "groundtruth_rect.txt", "IV"),
    ("S5_kamera_05", "BlurBody", "groundtruth_rect.txt", "SV, DEF, MB, FM, IPR"),
]


def zip_indir(dizi):
    """Dizinin zip dosyasını veri_seti/ham/ klasörüne indirir (varsa yeniden indirmez).

    Çıktı:
        str: İndirilen zip dosyasının yolu.
    """
    os.makedirs(HAM_KLASOR, exist_ok=True)
    zip_yolu = os.path.join(HAM_KLASOR, dizi + ".zip")

    if os.path.exists(zip_yolu) and zipfile.is_zipfile(zip_yolu):
        print(f"  Zaten indirilmiş: {zip_yolu}")
        return zip_yolu

    adres = KAYNAK_ADRESI.format(dizi=dizi)
    print(f"  İndiriliyor: {adres}")
    istek = urllib.request.Request(adres, headers={"User-Agent": "Mozilla/5.0 (ders projesi)"})

    # Arşiv sunucusu bazen yavaş yanıt verir; birkaç kez dene
    for deneme in range(1, 4):
        try:
            with urllib.request.urlopen(istek, timeout=120) as yanit:
                veri = yanit.read()
            with open(zip_yolu, "wb") as dosya:
                dosya.write(veri)
            break
        except OSError as hata:
            print(f"  Deneme {deneme} başarısız: {hata}")
            time.sleep(5)

    if not os.path.exists(zip_yolu) or not zipfile.is_zipfile(zip_yolu):
        raise IOError(f"{dizi} indirilemedi. Kaynak adresi erişilebilir olmayabilir: {adres}")

    time.sleep(2)   # arşiv sunucusunu yormamak için kısa bekleme
    return zip_yolu


def gt_satirlarini_oku(metin):
    """OTB groundtruth_rect içeriğini [(x, y, w, h), ...] listesine çevirir.

    OTB dosyalarında değerler virgül, boşluk veya sekme ile ayrılmış olabilir.

    Örnek:
        >>> gt_satirlarini_oku("150,53,40,148\\n149 52 40 148")
        [(150, 53, 40, 148), (149, 52, 40, 148)]
    """
    kutular = []
    for satir in metin.strip().splitlines():
        parcalar = [parca for parca in re.split(r"[,\s]+", satir.strip()) if parca]
        if len(parcalar) >= 4:
            kutular.append(tuple(int(float(parca)) for parca in parcalar[:4]))
    return kutular


def kutuyu_kadraja_kirp(kutu, genislik, yukseklik):
    """Kutuyu kare sınırlarına kırpar; tamamen dışarıdaysa None döndürür."""
    x, y, w, h = kutu
    sol, ust = max(x, 0), max(y, 0)
    sag, alt = min(x + w, genislik), min(y + h, yukseklik)
    if sag <= sol or alt <= ust:
        return None
    return (sol, ust, sag - sol, alt - ust)


def diziyi_donustur(zip_yolu, dizi, gt_dosyasi, video_adi):
    """Zip içindeki kareleri mp4 videoya, GT dosyasını bizim biçimimize çevirir.

    Kareler diske açılmadan doğrudan zip içinden okunur.

    Çıktı:
        int: Yazılan kare sayısı.
    """
    os.makedirs(VIDEO_KLASORU, exist_ok=True)
    os.makedirs(GT_KLASORU, exist_ok=True)
    video_yolu = os.path.join(VIDEO_KLASORU, video_adi + ".mp4")
    gt_yolu = os.path.join(GT_KLASORU, video_adi + "_gt.csv")

    with zipfile.ZipFile(zip_yolu) as arsiv:
        # Kare dosyaları: <Dizi>/img/0001.jpg, 0002.jpg ... (ada göre sıralı)
        kare_adlari = sorted(ad for ad in arsiv.namelist()
                             if ad.startswith(f"{dizi}/img/") and ad.lower().endswith(".jpg"))
        gt_metni = arsiv.read(f"{dizi}/{gt_dosyasi}").decode("utf-8", errors="replace")
        kutular = gt_satirlarini_oku(gt_metni)

        # Kare ve GT sayısı farklıysa ortak olan kısım kullanılır
        kare_sayisi = min(len(kare_adlari), len(kutular))

        yazici = None
        with open(gt_yolu, "w", newline="", encoding="utf-8") as dosya:
            gt_yazici = csv.writer(dosya)
            gt_yazici.writerow(["frame", "x", "y", "w", "h"])

            for frame_no in range(kare_sayisi):
                # Resmi zip içinden belleğe oku ve çöz
                ham = np.frombuffer(arsiv.read(kare_adlari[frame_no]), dtype=np.uint8)
                kare = cv2.imdecode(ham, cv2.IMREAD_COLOR)
                yukseklik, genislik = kare.shape[:2]

                if yazici is None:
                    yazici = cv2.VideoWriter(video_yolu, cv2.VideoWriter_fourcc(*"mp4v"),
                                             OTB_FPS, (genislik, yukseklik))
                yazici.write(kare)

                # Özgün dosyada "0 0 0 0" gibi boyutu sıfır olan satırlar etiketsiz
                # kare demektir; bu kareler için GT satırı yazılmaz.
                if kutular[frame_no][2] <= 0 or kutular[frame_no][3] <= 0:
                    continue

                kutu = kutuyu_kadraja_kirp(kutular[frame_no], genislik, yukseklik)
                if kutu is None:
                    gt_yazici.writerow([frame_no, "", "", "", ""])
                else:
                    gt_yazici.writerow([frame_no, *kutu])

        yazici.release()

    return kare_sayisi


def main():
    """Seçilen tüm OTB dizilerini indirir, dönüştürür ve listeyi günceller."""
    for video_adi, dizi, gt_dosyasi, nitelikler in OTB_SECIMI:
        print(f"{video_adi}  <-  OTB/{dizi}  ({nitelikler})")
        zip_yolu = zip_indir(dizi)
        kare_sayisi = diziyi_donustur(zip_yolu, dizi, gt_dosyasi, video_adi)
        veri_seti_listesi.kaynak_kaydet(video_adi + ".mp4", f"OTB ({dizi}: {nitelikler})")
        print(f"  Tamam: {kare_sayisi} kare")

    veri_seti_listesi.liste_olustur()


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için
    main()
