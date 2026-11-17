"""
sentetik_video.py - Ground-truth'u bilinen sentetik test videoları üretir
=========================================================================

Amaç:
    Beş test senaryosunun her biri için 2'şer yapay video üretmek. Videolarda
    dokulu bir arka plan üzerinde dokulu bir nesne hareket eder. Nesnenin
    konumunu biz belirlediğimiz için ground-truth (GT) her karede kesin olarak
    bilinir. Bu videolar sistemin kendi kendini doğrulaması içindir.

Senaryolar:
    S1_normal  : yavaş ve düzgün hareket
    S2_hizli   : hızlı hareket (kare başına büyük yer değiştirme)
    S3_kapanma : kısa süreli kapanma (nesnenin önünden bir engel geçer)
    S4_cikis   : nesne kadrajdan çıkar ve geri döner
    S5_kamera  : kamera hareketi (kayan arka plan) / düşük ışık + gürültü

Çıktılar:
    videolar/S1_normal_01.mp4      <->  ground_truth/S1_normal_01_gt.csv
    ...

GT kuralı:
    Nesnenin kadraj içinde kalan kısmı yazılır. Nesne tamamen kadraj dışında
    ise veya engel tarafından neredeyse tamamen (en az %95) kapatılmışsa
    hedef görünmüyor demektir ve x,y,w,h boş bırakılır.

Çalıştırma:
    python sentetik_video.py
"""

import csv
import math
import os

import cv2
import numpy as np

import veri_seti_listesi

GENISLIK = 640
YUKSEKLIK = 480
FPS = 30.0
KARE_SAYISI = 240          # 8 saniye

NESNE_G = 64               # nesne genişliği (piksel)
NESNE_Y = 96               # nesne yüksekliği (piksel)

VIDEO_KLASORU = "videolar"
GT_KLASORU = "ground_truth"


# ---------------------------------------------------------------------------
# Görüntü üretimi
# ---------------------------------------------------------------------------

def arka_plan_uret(rastgele, genislik=GENISLIK * 2, yukseklik=YUKSEKLIK * 2):
    """Dokulu bir arka plan üretir (kamera kayması için kareden büyük).

    Yumuşatılmış rastgele gürültünün üzerine rastgele dikdörtgen ve daireler
    eklenir; böylece arka plan düz değil, gerçek sahnelere benzer biçimde
    ayrıntılı olur.
    """
    gurultu = rastgele.integers(60, 200, (yukseklik, genislik, 3), dtype=np.uint8)
    resim = cv2.GaussianBlur(gurultu, (0, 0), 5)

    for _ in range(60):
        renk = [int(deger) for deger in rastgele.integers(40, 220, 3)]
        x = int(rastgele.integers(0, genislik))
        y = int(rastgele.integers(0, yukseklik))
        boyut = int(rastgele.integers(15, 70))
        if rastgele.random() < 0.5:
            cv2.rectangle(resim, (x, y), (x + boyut, y + boyut // 2), renk, -1)
        else:
            cv2.circle(resim, (x, y), boyut // 2, renk, -1)

    return cv2.GaussianBlur(resim, (0, 0), 1.5)


def nesne_uret(rastgele):
    """Takip edilecek dokulu nesneyi üretir (renkli karelerden oluşan desen)."""
    # 8x12'lik rastgele renkli küçük resmi büyüterek bloklu bir desen elde et
    kucuk = rastgele.integers(0, 255, (NESNE_Y // 8, NESNE_G // 8, 3), dtype=np.uint8)
    nesne = cv2.resize(kucuk, (NESNE_G, NESNE_Y), interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(nesne, (0, 0), (NESNE_G - 1, NESNE_Y - 1), (255, 255, 255), 2)
    return nesne


def engel_uret(rastgele, genislik, yukseklik):
    """Kapanma senaryosu için dokulu bir engel (gri tonlu sütun) üretir."""
    gurultu = rastgele.integers(70, 130, (yukseklik, genislik, 3), dtype=np.uint8)
    engel = cv2.GaussianBlur(gurultu, (0, 0), 2)
    engel[:, ::12] = 50   # dikey çizgiler
    return engel


def yapistir(kare, parca, x, y):
    """Parçayı karenin (x, y) konumuna yapıştırır; taşan kısımlar kırpılır."""
    kare_y, kare_g = kare.shape[:2]
    parca_y, parca_g = parca.shape[:2]
    x, y = int(round(x)), int(round(y))

    # Karede görünen bölgenin sınırları
    sol, ust = max(x, 0), max(y, 0)
    sag, alt = min(x + parca_g, kare_g), min(y + parca_y, kare_y)
    if sag <= sol or alt <= ust:
        return   # parça tamamen kare dışında

    kare[ust:alt, sol:sag] = parca[ust - y:alt - y, sol - x:sag - x]


def gorunen_kutu(x, y, engel_kutusu=None):
    """Nesnenin GT kutusunu hesaplar; nesne görünmüyorsa None döndürür.

    Girdi:
        x, y: Nesnenin sol üst köşesi (kare koordinatında).
        engel_kutusu: (x, y, w, h) veya None.
    """
    x, y = int(round(x)), int(round(y))
    sol, ust = max(x, 0), max(y, 0)
    sag, alt = min(x + NESNE_G, GENISLIK), min(y + NESNE_Y, YUKSEKLIK)
    if sag <= sol or alt <= ust:
        return None   # tamamen kadraj dışında

    if engel_kutusu is not None:
        ex, ey, eg, eyuk = engel_kutusu
        # Görünen kısım ile engelin kesişim alanı
        kesisim_g = max(0, min(sag, ex + eg) - max(sol, ex))
        kesisim_y = max(0, min(alt, ey + eyuk) - max(ust, ey))
        kapanma_orani = (kesisim_g * kesisim_y) / ((sag - sol) * (alt - ust))
        if kapanma_orani >= 0.95:
            return None   # neredeyse tamamen kapalı: hedef görünmüyor

    return (sol, ust, sag - sol, alt - ust)


# ---------------------------------------------------------------------------
# Senaryolar
# Her fonksiyon i. kare için bir sözlük döndürür:
#   "nesne"     : nesnenin sol üst köşesi (x, y)
#   "kamera"    : arka planın kayması (x, y)            [isteğe bağlı]
#   "engel"     : engelin sol üst köşesi (x, y)         [isteğe bağlı]
#   "parlaklik" : 1.0 = normal, daha küçük = karanlık   [isteğe bağlı]
#   "gurultu"   : eklenen gürültünün standart sapması   [isteğe bağlı]
# ---------------------------------------------------------------------------

def s1_normal(i, cesit):
    """S1: yavaş ve düzgün hareket."""
    if cesit == 1:
        # Soldan sağa ilerlerken hafifçe aşağı yukarı salınır (yaklaşık 2 px/kare)
        x = 40 + 2.0 * i
        y = 190 + 60 * math.sin(i / 25)
    else:
        # Elips üzerinde dolanır
        aci = 2 * math.pi * i / KARE_SAYISI
        x = 290 + 200 * math.cos(aci)
        y = 190 + 120 * math.sin(aci)
    return {"nesne": (x, y)}


def ucgen_dalga(deger, genlik):
    """0 ile genlik arasında ileri geri giden (duvardan seken) konum üretir."""
    konum = deger % (2 * genlik)
    return konum if konum <= genlik else 2 * genlik - konum


def s2_hizli(i, cesit):
    """S2: hızlı hareket; nesne kenarlardan sekerek ilerler."""
    if cesit == 1:
        hiz_x, hiz_y = 14, 9       # kare başına piksel
    else:
        hiz_x, hiz_y = 24, 15      # çok hızlı
    x = ucgen_dalga(30 + hiz_x * i, GENISLIK - NESNE_G)
    y = ucgen_dalga(50 + hiz_y * i, YUKSEKLIK - NESNE_Y)
    return {"nesne": (x, y)}


# Kapanma senaryosunda kullanılan engelin boyutları
ENGEL_G = 110
ENGEL_Y = 300


def s3_kapanma(i, cesit):
    """S3: kısa süreli kapanma."""
    if cesit == 1:
        # Nesne soldan sağa gider, sahnenin ortasındaki sabit sütunun arkasından geçer
        nesne = (30 + 2.2 * i, 200)
        engel = (300, 110)
    else:
        # Nesne yavaşça sağa giderken hareketli bir engel önünden geçer
        nesne = (200 + 0.8 * i, 180 + 30 * math.sin(i / 30))
        engel = (620 - 3.5 * i, 90)
    return {"nesne": nesne, "engel": engel}


def s4_cikis(i, cesit):
    """S4: nesne kadrajdan çıkar ve geri döner."""
    if cesit == 1:
        # Sağ kenardan çıkar, bir süre dışarıda kalır, aynı yerden geri girer
        x = 330 + 340 * math.sin(math.pi * i / KARE_SAYISI)
        y = 200
    else:
        # Sol kenardan çıkar, dışarıdayken aşağı iner, daha aşağıdan geri girer
        x = 250 - 340 * math.sin(math.pi * i / KARE_SAYISI)
        y = 80 + 1.0 * i
    return {"nesne": (x, y)}


def s5_kamera(i, cesit):
    """S5: kamera hareketi (cesit 1) veya düşük ışık + gürültü (cesit 2)."""
    if cesit == 1:
        # Kamera sağa-sola ve hafifçe yukarı-aşağı kayar. Nesnenin karedeki
        # konumu = sahnedeki konumu - kamera kayması
        kamera = (160 + 150 * math.sin(i / 20), 100 + 60 * math.sin(i / 33))
        sahne_x = 300 + 1.5 * i
        sahne_y = 300 + 40 * math.sin(i / 18)
        nesne = (sahne_x - kamera[0], sahne_y - kamera[1])
        return {"nesne": nesne, "kamera": kamera}

    # Işık giderek azalır (1.0 -> 0.25), gürültü eklenir, kamera hafifçe titrer
    parlaklik = 1.0 - 0.75 * i / KARE_SAYISI
    kamera = (100 + 6 * math.sin(i / 2.0), 100 + 6 * math.cos(i / 2.7))
    nesne = (80 + 1.8 * i, 220 + 70 * math.sin(i / 22))
    return {"nesne": nesne, "kamera": kamera, "parlaklik": parlaklik, "gurultu": 12}


SENARYOLAR = [
    ("S1_normal", s1_normal),
    ("S2_hizli", s2_hizli),
    ("S3_kapanma", s3_kapanma),
    ("S4_cikis", s4_cikis),
    ("S5_kamera", s5_kamera),
]


# ---------------------------------------------------------------------------
# Video ve GT yazma
# ---------------------------------------------------------------------------

def kare_ciz(arka_plan, nesne, engel, sahne, rastgele):
    """Sahne sözlüğüne göre tek bir kare çizer; (kare, gt_kutusu) döndürür."""
    # 1) Arka plan: kamera kayması kadar ötelenmiş bölgeyi kes
    kamera_x, kamera_y = sahne.get("kamera", (0, 0))
    kamera_x, kamera_y = int(round(kamera_x)), int(round(kamera_y))
    kare = arka_plan[kamera_y:kamera_y + YUKSEKLIK, kamera_x:kamera_x + GENISLIK].copy()

    # 2) Nesne
    nesne_x, nesne_y = sahne["nesne"]
    yapistir(kare, nesne, nesne_x, nesne_y)

    # 3) Engel (nesnenin önünde olduğu için sonra çizilir)
    engel_kutusu = None
    if "engel" in sahne:
        engel_x, engel_y = sahne["engel"]
        yapistir(kare, engel, engel_x, engel_y)
        engel_kutusu = (int(round(engel_x)), int(round(engel_y)), ENGEL_G, ENGEL_Y)

    # 4) Işık azaltma ve gürültü
    parlaklik = sahne.get("parlaklik", 1.0)
    gurultu = sahne.get("gurultu", 0)
    if parlaklik != 1.0 or gurultu > 0:
        kare = kare.astype(np.float32) * parlaklik
        kare += rastgele.normal(0, gurultu, kare.shape)
        kare = np.clip(kare, 0, 255).astype(np.uint8)

    return kare, gorunen_kutu(nesne_x, nesne_y, engel_kutusu)


def video_uret(ad, senaryo_fonksiyonu, cesit, tohum):
    """Bir sentetik videoyu ve GT dosyasını üretir.

    Girdi:
        ad (str): Dosya adı (uzantısız), örn. "S1_normal_01".
        senaryo_fonksiyonu: s1_normal, s2_hizli ... fonksiyonlarından biri.
        cesit (int): 1 veya 2 (senaryonun hangi çeşidi).
        tohum (int): Rastgele sayı tohumu (aynı tohum = aynı video).
    """
    rastgele = np.random.default_rng(tohum)
    arka_plan = arka_plan_uret(rastgele)
    nesne = nesne_uret(rastgele)
    engel = engel_uret(rastgele, ENGEL_G, ENGEL_Y)

    os.makedirs(VIDEO_KLASORU, exist_ok=True)
    os.makedirs(GT_KLASORU, exist_ok=True)
    video_yolu = os.path.join(VIDEO_KLASORU, ad + ".mp4")
    gt_yolu = os.path.join(GT_KLASORU, ad + "_gt.csv")

    yazici = cv2.VideoWriter(video_yolu, cv2.VideoWriter_fourcc(*"mp4v"), FPS,
                             (GENISLIK, YUKSEKLIK))
    with open(gt_yolu, "w", newline="", encoding="utf-8") as dosya:
        gt_yazici = csv.writer(dosya)
        gt_yazici.writerow(["frame", "x", "y", "w", "h"])

        for i in range(KARE_SAYISI):
            sahne = senaryo_fonksiyonu(i, cesit)
            kare, kutu = kare_ciz(arka_plan, nesne, engel, sahne, rastgele)
            yazici.write(kare)
            if kutu is None:
                gt_yazici.writerow([i, "", "", "", ""])   # hedef görünmüyor
            else:
                gt_yazici.writerow([i, *kutu])

    yazici.release()
    veri_seti_listesi.kaynak_kaydet(ad + ".mp4", "sentetik")
    print(f"Üretildi: {video_yolu}  +  {gt_yolu}")


def main():
    """Her senaryo için 2'şer video üretir ve veri seti listesini günceller."""
    for senaryo_no, (senaryo_adi, fonksiyon) in enumerate(SENARYOLAR, start=1):
        for cesit in (1, 2):
            ad = f"{senaryo_adi}_{cesit:02d}"
            video_uret(ad, fonksiyon, cesit, tohum=10 * senaryo_no + cesit)

    veri_seti_listesi.liste_olustur()


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için
    main()
