"""
on_isleme.py - Kareler için ön işleme filtreleri
================================================

Amaç:
    Kareler tracker'a verilmeden önce isteğe bağlı bir görüntü filtresi
    uygulamak ve bu filtrelerin takip başarısına etkisini ölçmek.

    Varsayılan filtre "yok"tur: kare hiç değiştirilmez. Bu sayede ana
    deneylerin (deney_calistir.py) sonuçları geçerliliğini korur.

Filtreler:
    yok            : kimlik dönüşümü (kare aynen döner)
    gauss          : alçak geçiren; Gauss bulanıklaştırma
    medyan         : alçak geçiren / dürtü (tuz-biber) gürültüsü giderme
    bilateral      : kenarları koruyarak yumuşatma
    keskinlestirme : yüksek frekansları vurgulama (unsharp mask)
    clahe          : düşük ışık için kontrast iyileştirme (LAB'ın L kanalında)

Önemli not (ground-truth):
    Bu filtrelerin hiçbiri görüntünün geometrisini (boyut, konum, ölçek)
    değiştirmez; yalnızca piksel değerlerini değiştirir. Bu yüzden
    ground-truth kutuları filtreli karelerde de aynen geçerlidir.
"""

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Filtre parametreleri
# ---------------------------------------------------------------------------

# Gauss filtresi çekirdek boyutu (piksel). 5x5, ince ayrıntıyı ve sensör
# gürültüsünü bastıracak kadar büyük, hedefin kenarlarını yok etmeyecek kadar
# küçük bir uzlaşmadır. Tek sayı olmalıdır (çekirdeğin bir merkezi olsun).
GAUSS_CEKIRDEK = (5, 5)

# Gauss filtresinin standart sapması (piksel). sigma = 1.0 ile 5x5 çekirdeğin
# kenarlarındaki ağırlıklar çok küçük kalır; yani çekirdek boyutuyla uyumludur.
# Daha büyük sigma daha güçlü bulanıklık (daha düşük kesim frekansı) demektir.
GAUSS_SIGMA = 1.0

# Medyan filtresi pencere boyutu (piksel, tek sayı). 5x5 pencere, tek tük
# parlak / karanlık noktaları (dürtü gürültüsü) siler; 3x3 bazen yetmez,
# 7x7 ise küçük hedeflerin ayrıntısını da siler.
MEDYAN_PENCERE = 5

# Bilateral filtre komşuluk çapı (piksel). 7, gerçek zamana yakın hız ile
# etkili yumuşatma arasında bir uzlaşmadır (filtre yavaştır; çap büyüdükçe
# işlem süresi hızla artar).
BILATERAL_CAP = 7

# Bilateral filtrede renk (yoğunluk) farkı ölçeği. Yoğunluğu 50'den çok
# farklı komşular neredeyse hiç katkı vermez; böylece kenarlar korunur,
# düz bölgelerdeki küçük gürültü ise yumuşatılır.
BILATERAL_SIGMA_RENK = 50

# Bilateral filtrede uzaklık ölçeği (piksel). Komşuluk çapıyla birlikte
# uzaktaki piksellerin ağırlığını belirler.
BILATERAL_SIGMA_UZAY = 50

# Keskinleştirme (unsharp mask) katsayısı k:
#     sonuc = kare + k * (kare - GaussianBlur(kare))
# (kare - bulanık) farkı görüntünün yüksek frekanslı kısmıdır (kenarlar,
# doku). k = 1.0 bu kısmı iki katına çıkarır; belirgin ama aşırı olmayan bir
# keskinleştirmedir. Bulanık kopya, yukarıdaki Gauss parametreleriyle alınır.
KESKINLESTIRME_K = 1.0

# CLAHE kırpma sınırı. Histogram eşitleme her bölgede bu sınırla kırpılır;
# böylece düz bölgelerdeki gürültünün aşırı güçlenmesi önlenir. 2.0, OpenCV
# örneklerinde de kullanılan ılımlı bir değerdir.
CLAHE_KIRPMA = 2.0

# CLAHE bölge ızgarası. Görüntü 8x8 bölgeye ayrılır ve her bölgenin
# histogramı ayrı eşitlenir (yerel kontrast iyileştirme).
CLAHE_IZGARA = (8, 8)

FILTRELER = ("yok", "gauss", "medyan", "bilateral", "keskinlestirme", "clahe")

# Arayüz ve raporlar için Türkçe açıklamalar
FILTRE_ACIKLAMALARI = {
    "yok": "Yok (ham kare)",
    "gauss": "Gauss bulanıklaştırma (alçak geçiren)",
    "medyan": "Medyan filtresi (alçak geçiren, dürtü gürültüsü)",
    "bilateral": "Bilateral filtre (kenar koruyan yumuşatma)",
    "keskinlestirme": "Keskinleştirme / unsharp mask (yüksek frekans vurgusu)",
    "clahe": "CLAHE (düşük ışıkta kontrast iyileştirme)",
}

# CLAHE nesneleri kırpma sınırına göre bir kez oluşturulur ve yeniden kullanılır
_clahe_nesneleri = {}


def gauss_cekirdek_boyutu(sigma):
    """Sigma'dan çekirdek boyutunu türetir: yarıçap = 2 * sigma (yuvarlanmış).

    Gauss eğrisinin değeri merkezden 2 sigma uzakta tepe değerinin yaklaşık
    %13'üne iner; bu noktadan sonraki ağırlıklar küçüktür. Varsayılan
    sigma = 1.0 için boyut 5 olur (GAUSS_CEKIRDEK ile aynı).

    Örnek:
        >>> gauss_cekirdek_boyutu(0.5), gauss_cekirdek_boyutu(1.0), gauss_cekirdek_boyutu(2.0)
        (3, 5, 9)
    """
    yaricap = max(1, int(round(2 * sigma)))
    return 2 * yaricap + 1


def on_isle(kare, filtre_adi="yok", parametre=None):
    """Kareye seçilen ön işleme filtresini uygular.

    Girdi:
        kare (numpy.ndarray): BGR kare (H x W x 3, uint8).
        filtre_adi (str): FILTRELER içindeki adlardan biri.
        parametre (float | None): Yalnızca parametre taraması için kullanılır.
            "gauss" için sigma (çekirdek boyutu sigma'dan türetilir),
            "clahe" için kırpma sınırı (clipLimit). None ise dosyanın başındaki
            varsayılan değerler kullanılır. Diğer filtrelerde yok sayılır.

    Çıktı:
        numpy.ndarray: Aynı boyut ve veri tipinde (uint8) filtrelenmiş BGR kare.
            "yok" seçilirse kare kopyalanmadan aynen döndürülür.

    Hata:
        Bilinmeyen bir filtre adı verilirse ValueError fırlatılır.

    Örnek:
        >>> yumusak = on_isle(kare, "gauss")
        >>> yumusak.shape == kare.shape and yumusak.dtype == kare.dtype
        True
    """
    if filtre_adi == "yok":
        return kare

    if filtre_adi == "gauss":
        if parametre is None:
            return cv2.GaussianBlur(kare, GAUSS_CEKIRDEK, GAUSS_SIGMA)
        boyut = gauss_cekirdek_boyutu(parametre)
        return cv2.GaussianBlur(kare, (boyut, boyut), parametre)

    if filtre_adi == "medyan":
        return cv2.medianBlur(kare, MEDYAN_PENCERE)

    if filtre_adi == "bilateral":
        return cv2.bilateralFilter(kare, BILATERAL_CAP, BILATERAL_SIGMA_RENK, BILATERAL_SIGMA_UZAY)

    if filtre_adi == "keskinlestirme":
        return keskinlestir(kare)

    if filtre_adi == "clahe":
        return clahe_uygula(kare, CLAHE_KIRPMA if parametre is None else parametre)

    raise ValueError(f"Bilinmeyen filtre: {filtre_adi}. Seçenekler: {FILTRELER}")


def keskinlestir(kare):
    """Unsharp mask: kare + k * (kare - GaussianBlur(kare)).

    Hesap taşmasın diye float ile yapılır, sonra 0-255 aralığına kırpılıp
    tekrar uint8'e çevrilir.
    """
    bulanik = cv2.GaussianBlur(kare, GAUSS_CEKIRDEK, GAUSS_SIGMA)
    kare_f = kare.astype(np.float32)
    sonuc = kare_f + KESKINLESTIRME_K * (kare_f - bulanik.astype(np.float32))
    return np.clip(sonuc, 0, 255).astype(np.uint8)


def clahe_uygula(kare, kirpma=CLAHE_KIRPMA):
    """CLAHE'yi yalnızca LAB renk uzayının L (aydınlık) kanalına uygular.

    Renk bilgisi (a, b kanalları) değiştirilmez; böylece renk tonları bozulmadan
    yalnızca parlaklık ve yerel kontrast iyileşir.
    """
    if kirpma not in _clahe_nesneleri:
        _clahe_nesneleri[kirpma] = cv2.createCLAHE(clipLimit=kirpma, tileGridSize=CLAHE_IZGARA)
    lab = cv2.cvtColor(kare, cv2.COLOR_BGR2LAB)
    aydinlik, a, b = cv2.split(lab)
    aydinlik = _clahe_nesneleri[kirpma].apply(aydinlik)
    return cv2.cvtColor(cv2.merge((aydinlik, a, b)), cv2.COLOR_LAB2BGR)
