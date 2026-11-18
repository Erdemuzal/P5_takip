# Projede Kullanılan Filtreler - Çalışma Notu

Bu not iki amaçla hazırlandı: (1) sunumda ve sözlü sınavda "hangi filtreleri,
nasıl ve neden kullandınız?" sorusuna hazırlanmak, (2) ileride yazılacak
LaTeX raporun "Filtreler" bölümüne kaynak olmak.

İki bölümden oluşur:

- **Bölüm A - Sistemin içinde zaten bulunan filtreler.** Kareler tracker'a
  ham olarak verilse bile, tracker'ların kendi içinde ve bizim kodumuzda
  birçok filtreleme işlemi vardır. Bunlar *biz eklemediğimiz halde* sonucu
  belirler.
- **Bölüm B - Yeni eklenen ön işleme filtreleri.** `on_isleme.py` ile karelere
  tracker'dan önce uygulanan ve etkisi `filtre_deneyi.py` ile ölçülen filtreler.

> **Dürüstlük notu:** Ana deneylerde (`deney_calistir.py`, 25 video × 4 yöntem)
> **hiçbir ön işleme filtresi uygulanmamıştır**; kareler doğrudan tracker'a
> verilmiştir (`on_isleme` = `"yok"`). Ön işleme filtrelerinin etkisi ayrı bir
> deneyde (`filtre_deneyi.py`) ölçülmüştür. Raporda bu ayrım korunmalıdır.

### Doğrulama kaynağı

Bölüm A'daki OpenCV ayrıntıları, `opencv_contrib` deposunun `5.x` dalındaki
kaynak koddan okunmuştur (Kasım 2026'da indirildi; `4.x` dalındaki dosyalar
birebir aynıydı):

- `modules/tracking/src/trackerKCF.cpp`
- `modules/tracking/src/trackerCSRT.cpp`, `trackerCSRTUtils.cpp`,
  `trackerCSRTSegmentation.cpp`, `trackerCSRTScaleEstimation.cpp`
- Bilateral filtre için (B.4): `opencv` deposu,
  `modules/imgproc/src/bilateral_filter.dispatch.cpp` ve
  `bilateral_filter.simd.hpp` (5.x dalı, Kasım 2026)

Projede kurulu olan paket `opencv-contrib-python==5.0.0.93`'tür. Kurulu
sürümün varsayılan parametreleri Python'dan okunmuş ve kaynak koddaki
değerlerle eşleştiği görülmüştür (aşağıdaki tablolar). Kurulu ikili paketin
derlendiği kaynağın satır satır aynı olduğu ayrıca doğrulanamamıştır; bu
yüzden satır numaraları yaklaşık kabul edilmelidir.

Makaleye dayanan ama OpenCV'de doğrulayamadığım ayrıntılar metinde
**[YALNIZCA MAKALE]** olarak işaretlidir.

---

## Bölüm A - Sistemin içindeki filtreler

### A.1 Renkli görüntüden gri tonlamaya / özniteliklere dönüşüm

**Ne:** Tracker'lar ham BGR piksel değerleriyle değil, onlardan türetilen
*özniteliklerle* (features) çalışır.

**OpenCV KCF'de (doğrulandı):**

| Parametre | Varsayılan | Anlamı |
|---|---|---|
| `desc_npca` | `GRAY` (1) | Sıkıştırılmadan kullanılan öznitelik: gri ton |
| `desc_pca` | `CN` (2) | PCA ile sıkıştırılan öznitelik: Color Names |
| `compressed_size` | 2 | CN öznitelikleri 2 boyuta sıkıştırılır |

- Gri ton: `cvtColor(..., COLOR_BGR2GRAY)`, ardından değerler
  `x / 255 - 0.5` ile [-0.5, 0.5] aralığına taşınır (sıfır ortalamaya yakın
  sinyal, FFT'de sıfır frekans bileşeninin baskın olmasını azaltır).
- Color Names (CN): her pikselin rengini 11 dilsel renk adına (siyah, mavi,
  kahverengi, ... ) olasılık olarak eşleyen bir arama tablosu; OpenCV 10
  boyutlu bir CN vektörü kullanır ve PCA ile 2 boyuta indirir.
- **Önemli:** OpenCV'nin KCF'si, Henriques ve ark. (2015) makalesindeki gibi
  **HOG kullanmaz.** Raporda "KCF HOG kullanır" denirse bu, *makaledeki*
  KCF için doğrudur, *bizim kullandığımız* OpenCV KCF için değildir.
- Görüntü tek kanallıysa CN kapatılır. Bizim OTB videolarımızın bir kısmı
  (David2, Dancer2, Man, CarDark ...) aslında gri tonludur ama mp4'e 3 kanal
  olarak yazılmıştır; bu videolarda CN, birbirinin aynı üç kanaldan
  hesaplanır ve renk bilgisi taşımaz.

**OpenCV CSRT'de (doğrulandı):**

| Parametre | Varsayılan | Anlamı |
|---|---|---|
| `use_hog` | True | HOG öznitelikleri (32 kanallı hesaplanır, ilk 18'i kullanılır: `num_hog_channels_used = 18`) |
| `use_color_names` | True | Color Names |
| `use_gray` | True | Gri ton (`/255 - 0.5`) |
| `use_rgb` | False | Ham RGB kullanılmaz |

Ayrıca segmentasyon için görüntü HSV renk uzayına çevrilir (A.7).

**Neden önemli:** Bizim ön işleme filtrelerimiz (Bölüm B) bu dönüşümlerden
*önce* uygulanır. Örneğin keskinleştirme HOG gradyanlarını, CLAHE ise gri ton
ve CN değerlerini doğrudan değiştirir.

### A.2 Kosinüs (Hann) penceresi

**Ne:** Öznitelik görüntüsü, kenarlara doğru sıfıra inen bir pencere
fonksiyonuyla piksel piksel çarpılır:

    w(i, j) = 0.5 · (1 − cos(2π i / (H − 1))) · 0.5 · (1 − cos(2π j / (W − 1)))

**Nerede (doğrulandı):**
- KCF: `createHanningWindow` ile oluşturulur; gri ton özniteliği
  `feat.mul(hann)`, CN özniteliği `feat.mul(hann_cn)` ile çarpılır.
- CSRT: `window_function = "hann"` (varsayılan; `"cheb"` ve `"kaiser"`
  seçenekleri de var); tüm öznitelik kanalları `features[i].mul(window)` ile
  çarpılır.

**Neden:** Korelasyon filtreleri hesaplamayı Fourier uzayında yapar. Ayrık
Fourier dönüşümü (DFT) görüntünün *periyodik* olduğunu, yani sağ kenarın sol
kenara, alt kenarın üst kenara bitiştiğini varsayar (dairesel/döngüsel
varsayım). Gerçek bir görüntü parçasında karşılıklı kenarlar birbirini
tutmaz; bu süreksizlik spektrumda yapay yüksek frekanslar (**spektral
sızıntı**) üretir ve filtre bu yapay kenarlara "kilitlenebilir". Hann
penceresi kenarları yumuşakça sıfıra indirerek süreksizliği ortadan kaldırır
ve filtrenin dikkatini parçanın merkezine (hedefe) toplar.

**Filtre türü:** Uzamsal alanda bir çarpma işlemidir (maske); Fourier
uzayında spektrumun pencerenin spektrumuyla evrişimine karşılık gelir.
Kenar süreksizliğinin yüksek frekanslı etkisini bastırır.

### A.3 Gauss biçimli hedef (regresyon etiketi)

**Ne:** Filtre eğitilirken "doğru cevap" olarak, merkezde 1 olan ve dışa
doğru Gauss biçiminde azalan bir yanıt haritası `y` kullanılır.

**Nerede (doğrulandı):**
- KCF: `y = exp(−((i − h/2)² + (j − w/2)²) / (2σ²))`, `σ = √(w·h) / 16`
  (`output_sigma_factor = 1/16`; w, h dolgu eklenmiş arama bölgesinin boyutu).
- CSRT: `gaussian_shaped_labels(gsl_sigma = 1.0, ...)`; tepe noktası dairesel
  kaydırma ile (0, 0)'a taşınır, sonra DFT'si alınır.

**Neden:** Tek bir pikselde 1, diğer her yerde 0 olan "keskin" bir hedef
yerine yumuşak bir tepe kullanmak, hedefin bir iki piksel kaymış hali için de
yüksek yanıt istenmesi demektir. Bu, eğitimi kararlı hale getirir ve küçük
konum hatalarına karşı dayanıklılık sağlar.

### A.4 Fourier uzayında korelasyon (evrişim teoremi)

**Ne:** Filtrenin yeni karedeki her konumla korelasyonu, doğrudan kaydırarak
hesaplanmaz. Evrişim teoremi gereği uzamsal alandaki korelasyon, Fourier
uzayında eleman eleman çarpmaya dönüşür:

    f ⋆ h  ⟷  F̂ · Ĥ*      (⋆: korelasyon, *: karmaşık eşlenik)

**Nerede (doğrulandı):** KCF ve CSRT `dft`, `mulSpectrums(..., conjB = true)`
ve `idft` çağrılarıyla yanıt haritasını hesaplar; tepe noktası
`minMaxLoc` ile bulunur.

**Neden:** N piksellik bir parça için doğrudan korelasyon O(N²) işlem
gerektirirken FFT ile O(N log N) olur. KCF'nin yüzlerce kare/saniye hıza
ulaşmasının temel nedeni budur.

**Dikkat:** Bu yöntem A.2'deki dairesel varsayımı getirir; Hann penceresi bu
yüzden gereklidir.

### A.5 KCF'nin Gauss çekirdeği

**Ne:** KCF, doğrusal korelasyon yerine iki öznitelik görüntüsü arasındaki
benzerliği bir Gauss (RBF) çekirdeğiyle ölçer:

    k(x, z) = exp( −(‖x‖² + ‖z‖² − 2 · F⁻¹(Σ_kanal X̂ · Ẑ*)) / (σ² · N) )

Burada N = piksel × kanal sayısı, `σ = 0.2` (`sigma` parametresi).

**Nerede (doğrulandı):** `denseGaussKernel`; çapraz terim yine Fourier
uzayında hesaplanır, normalizasyon `x_data.rows · x_data.cols · channels`
ile yapılır.

**Neden:** Çekirdek hilesi (kernel trick) sayesinde filtre doğrusal olmayan
bir benzerlik ölçüsüyle çalışır; makaleye göre bu, doğrusal korelasyona
(MOSSE / DCF) göre daha ayırt edicidir. Döngüsel yapı korunduğu için çözüm
yine Fourier uzayında kapalı biçimde bulunur:

    α̂ = ŷ / (k̂ˣˣ + λ),   λ = 0.0001 (`lambda`)

**Not:** Buradaki "Gauss" bir *görüntü bulanıklaştırma* filtresi değildir;
öznitelik vektörleri arasındaki uzaklığı benzerliğe çeviren bir fonksiyondur.
Bölüm B'deki Gauss filtresiyle karıştırılmamalıdır.

### A.6 HOG gradyanları: türev (yüksek geçiren) filtreleri

**Ne:** HOG (Histogram of Oriented Gradients), her pikselde yatay ve dikey
türev alır, gradyan yönlerini hücreler (cell) içinde histograma dönüştürür.

**Nerede (doğrulandı, yalnızca CSRT):** `computeHOG32D` (Felzenszwalb tarzı
32 boyutlu HOG). Türevler merkezi farkla alınır:

    dx = I(x+1, y) − I(x−1, y),   dy = I(x, y+1) − I(x, y−1)

yani `[−1, 0, 1]` çekirdeğiyle evrişim. Üç renk kanalının her birinde
hesaplanır ve gradyan büyüklüğü en yüksek olan kanal seçilir; yön 18
yönden birine yuvarlanır. Hücre boyutu hedef alanına göre 1-4 piksel
arasında seçilir (`cell_size`).

**Filtre türü:** `[−1, 0, 1]` bir **türev / yüksek geçiren** (aslında bant
geçiren) filtredir: sabit (düşük frekanslı) bölgelerde sıfır, kenarlarda
büyük yanıt verir. Frekans yanıtı |H(f)| = |2 sin(2πf)|'dir; f = 0'da 0'dır.

**Neden önemli:** HOG kenar ve doku yapısını yakalar, aydınlatmanın düzgün
değişimine görece dayanıklıdır. Bölüm B'deki alçak geçiren filtreler (Gauss,
medyan, bilateral) bu gradyanları zayıflatır; keskinleştirme ise güçlendirir.
Bu, filtre sonuçlarını CSRT ve KCF için farklı yorumlamamızın nedenidir:
**OpenCV KCF HOG kullanmaz** (A.1).

### A.7 CSRT'nin uzamsal güvenilirlik haritası

**Ne:** Filtrenin yalnızca hedefe ait piksellerden öğrenmesini sağlayan
ikili (0/1) bir maske.

**Nasıl hesaplanır (doğrulandı):**
1. Kare HSV renk uzayına çevrilir (H kanalı 0-180'den 0-255'e ölçeklenir).
2. Hedef kutusunun içinden (ön plan) ve çevresinden (arka plan) kanal başına
   16 bölmeli renk histogramları çıkarılır; her karede öğrenme oranı 0.04 ile
   güncellenir (`histogram_bins = 16`, `histogram_lr = 0.04`).
3. Her piksel için Bayes kuralıyla "ön plan olma olasılığı" hesaplanır; kutu
   merkezine yakın piksellere daha yüksek önsel (prior) olasılık verilir
   (`get_location_prior`).
4. Olasılık haritası Gauss ağırlıklı bir komşuluk düzenlemesinden geçirilir
   (`getRegularizedSegmentation`; bir tür uzamsal yumuşatma).
5. En yüksek değerin yarısında eşiklenir (ikili maske), 3×3 elips yapı
   elemanıyla genişletilir (`dilate`). Maskenin alanı çok küçükse varsayılan
   dikdörtgen maske kullanılır.
6. Maske, filtre öğrenilirken ADMM yinelemelerinde filtreye çarpılır
   (`H = H.mul(P)`, 4 yineleme): filtre maske dışında sıfıra zorlanır.

**Neden:** Dikdörtgen kutu, dikdörtgen olmayan hedeflerde (insan, hayvan)
arka plan piksellerini de içerir. Maske bunları dışarıda bırakır; böylece
arama bölgesi büyütülebilir (`padding = 3`) ve filtre arka plana daha az
"öğrenir".

**Kanal güvenilirliği (doğrulandı, makaleden farklı):** OpenCV'de her
öznitelik kanalının ağırlığı, o kanalın tek başına verdiği yanıtın en yüksek
değeriyle orantılıdır; ağırlıklar 0.02 öğrenme oranıyla güncellenip
normalize edilir. Makalede bu "öğrenme güvenilirliği" ikinci bir "tespit
güvenilirliği" terimiyle (birinci ve ikinci tepe oranı) çarpılır
**[YALNIZCA MAKALE]**; OpenCV kodunda bu ikinci terimi bulamadım.

**Kayıp kararı (doğrulandı):** Parametrenin adı `psr_threshold` (PSR: tepe
/ yan lob oranı) olsa da kod, PSR'yi değil yanıt haritasının **en yüksek
değerini** 0.035 eşiğiyle karşılaştırır. Eşiğin altındaysa hedef "kayıp"
sayılır.

**Bizim filtrelerimizle ilişkisi:** CLAHE ve bilateral filtre renk
histogramlarını (dolayısıyla maskeyi) değiştirir.

### A.8 Yeniden boyutlandırma ve ara değerleme (interpolation)

| Yer | İşlem | Ara değerleme |
|---|---|---|
| `gui.py` (`_kareyi_goster`) | Kareyi tuvale sığdırmak için küçültme | `INTER_AREA` |
| `gt_etiketle.py` | Büyük kareyi ekrana sığdırma | `INTER_LINEAR` (varsayılan) |
| OpenCV KCF (doğrulandı) | Hedef alanı 80×80 = 6400 pikseli aşarsa tüm kare yarıya küçültülür (`resize = true`) | `INTER_LINEAR_EXACT` |
| OpenCV CSRT (doğrulandı) | Arama parçası sabit şablon boyutuna (`template_size = 200`) ölçeklenir; gri ton özniteliği öznitelik ızgarasına ölçeklenir | `INTER_CUBIC` |
| OpenCV CSRT (doğrulandı) | Segmentasyon maskesi öznitelik ızgarasına ölçeklenir | `INTER_NEAREST` |

**Neden önemli:** Küçültme bir **alçak geçiren** işlemdir: yeni ızgaranın
Nyquist frekansının üzerindeki ayrıntı ya yok olur ya da örtüşme (aliasing)
yapar. `INTER_AREA`, küçültmede piksel ortalaması aldığı için örtüşmeyi
azaltır; bu yüzden arayüzde onu seçtik. Arayüzdeki küçültme **yalnızca
gösterim içindir**; tracker'a giden kare küçültülmez. Fare ile seçilen kutu
ölçek ve kenar boşluğu hesaba katılarak özgün piksel koordinatlarına geri
çevrilir.

KCF'nin kendi içindeki yarıya küçültme, büyük hedeflerde (örneğin bizim
640×480 sentetik videolarımızdaki 64×96 nesne: 6144 piksel, eşiğin hemen
altında) devreye girmeyebilir, büyük OTB hedeflerinde (örneğin BlurBody,
87×319) girer. Bu, KCF'nin hedef boyutuna bağlı olarak farklı çözünürlükte
çalıştığı anlamına gelir.

### A.9 Normalize çapraz korelasyon ile şablon eşleştirme (yeniden tespit)

**Ne:** Kalman seçeneği açıkken hedef kaybolunca, ilk karede kesilen şablon
T, tahmin edilen konumun çevresindeki bölgede `cv2.matchTemplate(...,
TM_CCOEFF_NORMED)` ile aranır (`kalman_tahmin.py`, gri tonlamada).

**Formül (OpenCV belgelerindeki tanım):**

    R(x, y) = Σ T'(x', y') · I'(x + x', y + y')
              / √( Σ T'(x', y')² · Σ I'(x + x', y + y')² )

    T' = T − ortalama(T),   I' = I − (pencere içindeki ortalama I)

**Filtre türü:** Şablonun kendisiyle yapılan bir korelasyon filtresidir
(eşleşmiş filtre, *matched filter*). Ortalamanın çıkarılması parlaklık
kaymasını, normalizasyon ise kontrast değişimini yok eder; skor −1 ile 1
arasındadır.

**Neden bu yöntem:** Basit, açıklanabilir ve parlaklık/kontrast farkına
dayanıklıdır. Ölçek ve dönme değişimine dayanıklı **değildir**; eşik 0.65.

**Bizim filtrelerimizle ilişkisi:** Şablon da seçilen ön işleme filtresiyle
filtrelenmiş kareden kesilir, arama da filtrelenmiş karede yapılır (iki taraf
tutarlı).

### A.10 Kalman filtresi (zamansal / durum filtresi)

**Ne:** `cv2.KalmanFilter(4, 2)`; durum `[cx, cy, vx, vy]`, ölçüm `[cx, cy]`,
sabit hız modeli. Her karede *tahmin* (predict) ve, tracker başarılıysa,
*düzeltme* (correct) adımı yapılır.

**Filtre türü:** Kalman filtresi bir **görüntü filtresi değildir**; piksellere
dokunmaz. Zaman içinde gelen gürültülü ölçümlerden (merkez konumu) sistemin
durumunu kestiren özyinelemeli bir **durum kestiricisidir**. Frekans
diliminde bakılırsa ölçüm dizisini zaman ekseninde yumuşatan (bir tür
uyarlamalı alçak geçiren) davranış gösterir, ama bu raporda "uzamsal filtre"
olarak sunulmamalıdır.

**Neden:** Hedef kaybolduğunda konumu tahmin etmek ve yeniden tespit
aramasını doğru yere yönlendirmek. Tahmin edilen kareler CSV'ye yine LOST
olarak yazılır.

**Ölçülen yan etki (kayma metriği, B.1'e bakın):** Kalman + şablonla yeniden
tespit ortalama IoU'yu artırsa da bazı videolarda tracker'ı **yanlış bir
yerde yeniden başlatıyor**; sonrasında tracker "OK" demeye devam ediyor ama
kutu hedefte değil. Ana deneyde (25 video) kayma yüzdesi ortalaması:
CSRT %0.37, CSRT+Kalman %3.11, KCF %0.00, KCF+Kalman %4.34. En kötü örnekler:
S4_cikis_04 (Biker) CSRT+Kalman %52.1, KCF+Kalman %59.9; S2_hizli_04 (Deer)
KCF+Kalman %21.1; S4_cikis_03 (Suv) CSRT+Kalman %21.2; S5_kamera_03
(CarDark) KCF+Kalman %19.8. Yani yeniden tespit, "kayıp" karelerinin bir
kısmını "sessiz başarısızlık" karelerine çevirebiliyor; şablon eşleştirme
eşiği (0.65) benzer görünümlü arka plan bölgelerini elemeye her zaman
yetmiyor.

### A.11 Bizim kodumuzdaki diğer küçük işlemler

- `rapor.py`: Türkçe yazı çizimi için kare BGR → RGB → Pillow → BGR çevrilir;
  çizim yalnızca çıktı/ekran karesine yapılır, tracker'a giden kareye değil.
- `sentetik_video.py`: Sentetik arka plan ve nesne üretilirken
  `GaussianBlur` kullanılır (dokuyu doğal göstermek için). Bu, test
  *verisinin* üretimidir; takip hattının bir parçası değildir. S5_kamera_02
  videosunda karartma ve Gauss gürültüsü (σ = 12) eklenir.

---

## Bölüm B - Yeni eklenen ön işleme filtreleri

Bu filtreler `on_isleme.py` içindedir ve **isteğe bağlıdır** (varsayılan
`yok`). Seçilen filtre her kareye aynı biçimde uygulanır: tracker'ın
başlatıldığı ilk kareye, takip edilen her kareye ve Kalman yeniden tespit
şablonuna. Tracker yalnızca filtreli kareyi görür; ekranda ve işlenmiş videoda
özgün kare gösterilir. Filtreler geometriyi değiştirmediği için GT kutuları
aynen geçerlidir.

### B.0 Deney düzeneği

- Betik: `filtre_deneyi.py`. GT'si olan 25 video × 6 filtre × {CSRT, KCF} =
  **300 koşu**.
- Filtrenin etkisini ayırmak için **Kalman / yeniden tespit kapalı**.
- Başlangıç kutusu ve metrikler ana deneyle aynı (GT'deki ilk dolu kare;
  `dogrulama.py`). `yok` satırları ana deneydeki CSRT ve KCF sonuçlarıyla
  birebir aynıdır; bu, entegrasyonun mevcut sonuçları bozmadığını da doğrular.
- Süreler: `fps_islem` = filtre + takip; `filtre_ms_kare` = yalnızca filtre
  (videonun kendi çözünürlüğünde). Ayrıca her filtre sabit 640×480 bir karede
  200 kez tek başına ölçüldü (`filtre_sure_olcumu.csv`).
- Deney tek başına, arka planda çalıştırıldı (başka ağır iş yokken).
- Sonuç dosyaları: `ciktilar/filtre_deneyi/filtre_sonuclari.csv` (koşu
  bazında), `filtre_ozeti.csv` (filtre × tracker × senaryo), `grafikler/`.
- Görseller: `ciktilar/filtre_gorselleri/` (`python filtre_gorselleri.py`).

### B.1 Genel sonuç tablosu (25 videonun ortalaması)

| Filtre | Tracker | Ort. IoU | Fark (filtre − yok) | Başarı oranı | Track-loss (%) | İşlem hızı (kare/s) | Filtre süresi (ms/kare) |
|---|---|---|---|---|---|---|---|
| yok | CSRT | 0.702 | — | 0.818 | 15.1 | 59.7 | 0.00 |
| gauss | CSRT | 0.687 | −0.015 | 0.800 | 13.5 | 60.9 | 0.20 |
| medyan | CSRT | 0.698 | −0.004 | 0.826 | 13.2 | 55.0 | 1.51 |
| bilateral | CSRT | 0.685 | −0.017 | 0.794 | 15.1 | 36.9 | 11.86 |
| keskinlestirme | CSRT | 0.682 | −0.020 | 0.811 | 15.1 | 48.8 | 4.17 |
| clahe | CSRT | **0.717** | **+0.014** | 0.835 | 11.5 | 52.6 | 1.60 |
| yok | KCF | 0.378 | — | 0.446 | 56.9 | 483.4 | 0.00 |
| gauss | KCF | 0.368 | −0.010 | 0.432 | 58.4 | 407.1 | 0.20 |
| medyan | KCF | 0.372 | −0.007 | 0.434 | 57.8 | 253.9 | 1.50 |
| bilateral | KCF | 0.370 | −0.008 | 0.435 | 58.1 | 86.9 | 11.85 |
| keskinlestirme | KCF | 0.382 | +0.004 | 0.449 | 56.2 | 195.1 | 4.27 |
| clahe | KCF | **0.390** | **+0.012** | 0.456 | 55.5 | 239.9 | 1.56 |

Yanlış takip sayısı (GT boşken takibin "OK" dediği kare) tüm koşularda 0'dır.

**Kayma yüzdesi** (GT varken takibin "OK" dediği ama IoU'nun 0.2'nin altında
kaldığı kareler / GT'si dolu kareler; `dogrulama.KAYMA_IOU_ESIGI = 0.2`). Bu
metrik sonradan eklendi ve 300 koşunun tamamı için kayıtlı takip CSV'lerinden
yeniden hesaplandı (takip tekrarlanmadı; eski metrikler birebir aynı kaldı):

| Filtre | CSRT kayma (%) | KCF kayma (%) |
|---|---|---|
| yok | 0.37 | 0.00 |
| gauss | 0.91 | 0.00 |
| medyan | 0.33 | 0.00 |
| bilateral | 0.41 | 0.00 |
| keskinlestirme | 0.55 | 0.00 |
| clahe | **2.11** | 0.00 |

CSRT + CLAHE'nin %2.11'lik ortalamasının neredeyse tamamı tek bir videodan
geliyor: S1_normal_05 (Twinnings) **%44.8** (B.6). Gauss'taki artış Suv (%8.2)
ve Biker (%8.5) kaynaklı. KCF hiçbir filtreyle kaymadı: emin olmadığında
"kayıp" bildiriyor (varsayılan `detect_thresh = 0.5`). Karşılaştırma için KCF
eşik deneyinde eşik 0.3'e indirilince kayma %1.3'e, 0'a indirilince %14.8'e
çıkıyor; yani KCF'nin "hiç kaymaması" sıkı eşiğinin bir sonucu.

**Kaç videoda iyileştirdi / kötüleştirdi?** (IoU farkı ±0.02 eşiğiyle, 25 video)

| Filtre | CSRT iyileşen | CSRT kötüleşen | KCF iyileşen | KCF kötüleşen |
|---|---|---|---|---|
| gauss | 2 | 10 | 0 | 2 |
| medyan | 3 | 9 | 2 | 2 |
| bilateral | 2 | 8 | 0 | 1 |
| keskinlestirme | 1 | 10 | 2 | 0 |
| clahe | 3 | 5 | 1 | 1 |

**Yalnızca takibin başarılı olduğu karelerde IoU (konumlandırma isabeti):**
CSRT için `yok` 0.808 iken tüm filtreler bunu düşürdü (gauss 0.787, medyan
0.791, bilateral 0.790, keskinlestirme 0.792, clahe 0.802); 25 videonun
9-11'inde 0.02'den fazla düşüş var. KCF'de bu değer neredeyse hiç değişmedi
(0.808-0.817).

Grafikler: `grafikler/iou_CSRT.png`, `iou_KCF.png`, `iou_farki_CSRT.png`,
`iou_farki_KCF.png`, `hiz_maliyeti.png`.

### B.2 Gauss bulanıklaştırma (`gauss`)

**Matematik:** 5×5 Gauss çekirdeğiyle evrişim, σ = 1.0. Çekirdek ayrılabilir:
`G(x, y) = g(x) · g(y)`, `g = cv2.getGaussianKernel(5, 1.0)`. Sayısal değerler
(toplamı 1):

    0.0030 0.0133 0.0219 0.0133 0.0030
    0.0133 0.0596 0.0983 0.0596 0.0133
    0.0219 0.0983 0.1621 0.0983 0.0219
    0.0133 0.0596 0.0983 0.0596 0.0133
    0.0030 0.0133 0.0219 0.0133 0.0030

**Tür:** Doğrusal, **alçak geçiren**. Frekans yanıtı da Gauss biçimlidir:
|H| f = 0'da 1'dir, yaklaşık 0.19 devir/piksel'de yarıya iner, Nyquist
frekansında (0.5 devir/piksel) 0.023'tür (`cekirdekler.png`).

**Neden denedik:** Sensör gürültüsünü ve mp4 sıkıştırma kırıntılarını (yüksek
frekanslı) bastırmak; özellikle gürültülü S5 videolarında daha kararlı bir
korelasyon tepesi beklenir.

**Beklenti:** Gürültülü S5'te yardım; hedefin ince doku ve kenar bilgisini
(özellikle CSRT'nin HOG gradyanlarını, A.6) azalttığı için diğer
senaryolarda zarar.

**Ölçülen:**
- CSRT: ortalama IoU −0.015; 25 videonun 10'unda kötüleşti, 2'sinde iyileşti.
  En büyük düşüşler: S2_hizli_03 (Jumping) −0.16, S1_normal_03 (Dancer2)
  −0.13, S4_cikis_05 (Tiger2) −0.12. Bu videolarda takip hiç kaybedilmedi;
  yani düşüş tamamen **kutunun daha az isabetli yerleşmesinden** geliyor.
- CSRT'de tek büyük iyileşme: S4_cikis_03 (Suv) +0.29. Burada CSRT 538.
  karede hedefi kaybetti ama daha sonra kendiliğinden yeniden yakaladı (175
  Kalman'sız CSRT koşusunda görülen tek kendiliğinden toparlanma). Bu,
  sistematik bir iyileşmeden çok kritik bir karedeki şans farkıdır.
- KCF: ortalama −0.010; 23 videoda değişim yok, S5_kamera_05 (BlurBody)
  −0.20. KCF bu videoda her durumda 4. karede kaybediyor; filtresiz halde
  sonradan hedefe geri dönebiliyor, filtreyle dönemiyor.
- Gürültülü sentetik S5 (S5_kamera_02): değişim yok; CSRT zaten 0.96, KCF
  0.88 IoU ile tavana yakın.

**Yorum:** Beklenen fayda ölçülmedi; zarar beklentisi CSRT için doğrulandı.
Bulanıklaştırma hedefin ayırt edici yüksek frekanslı ayrıntısını sildiği için
CSRT'nin konumlandırma isabeti düştü. KCF'nin neredeyse hiç etkilenmemesi,
OpenCV KCF'nin HOG değil gri ton + Color Names kullanmasıyla ve
özniteliklerin zaten Hann penceresiyle çarpılmasıyla tutarlıdır (A.1, A.2).
Maliyet çok düşük (640×480'de 0.20 ms).

### B.3 Medyan filtresi (`medyan`)

**Matematik:** Her kanalda, her pikselin değeri 5×5 komşuluğundaki 25 değerin
**ortancası** ile değiştirilir: `I'(p) = medyan{ I(q) : q ∈ N₅ₓ₅(p) }`.

**Tür:** **Doğrusal olmayan**, alçak geçiren davranışlı. Evrişim olmadığı için
sabit bir frekans yanıtı yoktur; `spektrum_orani.png`'deki eğri o görüntüye
özgü bir gözlemdir. Tek tük aşırı değerleri (tuz-biber / dürtü gürültüsü)
tamamen siler, basamak kenarlarını Gauss'a göre daha iyi korur, ama ince
çizgileri ve köşeleri yuvarlar.

**Neden denedik:** Dürtü gürültüsünü ve sıkıştırma kırıntılarını kenarları
bulanıklaştırmadan gidermek.

**Beklenti:** Gürültülü karelerde yardım; ince dokulu küçük hedeflerde zarar.

**Ölçülen:**
- CSRT: ortalama −0.004; 9 videoda kötüleşti, 3'ünde iyileşti.
- CSRT S1 ortalaması +0.037, ama bu tamamen S1_normal_05 (Twinnings)
  +0.28'den geliyor: medyan ile CSRT 246. karedeki kaybı yaşamadı ve
  sonrasında da hedefte kaldı (250. kare sonrası başarılı karelerde IoU 0.55;
  gerçek bir iyileşme).
- CSRT S5 −0.034: S5_kamera_03 (CarDark, karanlık) −0.10. Karanlık sahnede
  hedef (arabanın arka kısmı) zaten az ayrıntı içerir; medyan bunu daha da
  azalttı.
- KCF: ortalama −0.007; BlurBody −0.20.

**Yorum:** Bizim videolarımızda dürtü gürültüsü yok (sentetik gürültü Gauss
gürültüsüdür, OTB'de ise sıkıştırma kırıntıları baskındır); bu yüzden
medyanın asıl güçlü olduğu durum veri setinde temsil edilmiyor. Twinnings'teki
büyük iyileşme tek bir videoya bağlıdır ve genellenmemelidir.

### B.4 Bilateral filtre (`bilateral`)

**Matematik:**

    I'(p) = (1 / W_p) · Σ_q  G_uzay(‖p − q‖) · G_renk(|I(p) − I(q)|) · I(q)

`G_uzay` ve `G_renk` Gauss ağırlıklarıdır (σ_uzay = 50, σ_renk = 50), `W_p`
ağırlıkların toplamıdır.

**OpenCV'de nasıl hesaplandığı (kaynak koddan doğrulandı):**
`opencv` deposu, `modules/imgproc/src/bilateral_filter.dispatch.cpp` ve
`bilateral_filter.simd.hpp` (5.x dalı; 4.x'teki SIMD dosyası birebir aynı),
8 bitlik görüntü yolu:

- Komşuluk yarıçapı `radius = d / 2 = 3`. Komşuluk 7×7'lik bir kare değil,
  **yarıçapı 3 olan bir dairedir**: merkeze uzaklığı 3'ten büyük noktalar
  atlanır (`if (r > radius) continue`).
- Uzamsal ağırlık: `exp(−r² / (2 σ_uzay²))`.
- Renk ağırlığı önceden bir tabloya yazılır: `color_weight[i] = exp(−i² /
  (2 σ_renk²))`, tablo boyutu `kanal sayısı × 256`.
- Renkli (3 kanallı) görüntüde tablo indeksi **üç kanaldaki mutlak
  farkların toplamıdır** (L1 uzaklığı):
  `color_weight[|b − b₀| + |g − g₀| + |r − r₀|]`. Gri görüntüde tek kanalın
  mutlak farkıdır.

Sonuç: renk terimi her kanal için ayrı değil, toplam L1 farkı üzerinden
çalışır. Örneğin her kanalda 20 birimlik bir fark, L1 = 60 eder ve ağırlık
`exp(−60² / 5000) ≈ 0.49` olur; yani σ_renk = 50 kanal başına
düşünüldüğünden daha seçicidir.

Not: σ_uzay = 50, yarıçapı 3 piksellik komşuluğa göre çok büyüktür; bu yüzden
uzamsal ağırlık komşuluk içinde neredeyse sabittir (en uzak noktada
`exp(−9 / 5000) ≈ 0.998`) ve filtreyi asıl belirleyen renk terimidir. Yani
filtre pratikte "rengi benzer olan komşuların ortalaması"dır.

**Tür:** **Doğrusal olmayan, kenar koruyan yumuşatma.** Düz bölgelerde alçak
geçiren gibi davranır, kenarlarda (renk farkı büyükse) yumuşatma yapmaz.
`spektrum_orani.png`: normal ve karanlık OTB karelerinde oran ≈ 1 (neredeyse
hiçbir şey değişmiyor), gürültülü sentetik karede ise yüksek frekanslar
belirgin biçimde bastırılıyor (gürültü renk eşiğinin altında kaldığı için).

**Neden denedik:** Gauss'un kenarları bozma sorununu yaşamadan gürültüyü
azaltmak.

**Ölçülen:**
- CSRT: ortalama −0.017; 8 videoda kötüleşti, 2'sinde iyileşti (en çok
  +0.03). En büyük düşüşler: S1_normal_03 (Dancer2) −0.13, CarDark −0.10,
  S2_hizli_04 (Deer) −0.09.
- KCF: ortalama −0.008 (BlurBody −0.20 dışında değişim yok).
- **En pahalı filtre:** 640×480'de 17.9 ms/kare. CSRT'nin işlem hızı
  59.7 → 36.9 kare/s, KCF'ninki 483 → 87 kare/s düştü.

**Yorum:** Kenar koruma, takip açısından beklenen faydayı sağlamadı. Hedef
içindeki düşük kontrastlı doku (yüz, giysi kıvrımı) renk eşiğinin altında
kaldığı için yumuşatıldı; bu da CSRT'nin ayırt edici bilgisini azalttı.
Maliyet/fayda açısından en kötü seçenek.

### B.5 Keskinleştirme / unsharp mask (`keskinlestirme`)

**Matematik:**

    I' = I + k · (I − G * I),   k = 1.0

`G * I` Gauss bulanıklaştırılmış kopyadır (B.2 ile aynı çekirdek);
`I − G * I` görüntünün yüksek frekanslı kısmıdır. Eşdeğer tek çekirdek
`(1 + k)·δ − k·G`'dir (merkez değeri 1.838, diğerleri negatif;
`cekirdekler.png`). Sonuç 0-255 aralığına kırpılır.

**Tür:** Doğrusal (kırpma hariç), **yüksek frekans vurgusu** (high-boost).
Frekans yanıtı `H(f) = 1 + k·(1 − G(f))`: f = 0'da 1'dir (ortalama parlaklık
korunur), Nyquist frekansında 1.977'dir (≈ 2 kat).

**Neden denedik:** Hareket bulanıklığı olan (S2, BlurBody) ve düşük
çözünürlüklü hedeflerde kenarları belirginleştirip HOG gradyanlarını
güçlendirmek.

**Beklenti:** Bulanık videolarda yardım; gürültü ve sıkıştırma kırıntıları da
güçlendiği için gürültülü videolarda zarar.

**Ölçülen:**
- CSRT: ortalama **−0.020 (en kötü ortalama)**; 10 videoda kötüleşti,
  1'inde iyileşti. S3 ortalaması −0.054: S3_kapanma_05 (Coupon) −0.16,
  S3_kapanma_03 (Jogging) −0.10. Tek büyük iyileşme Suv'da (+0.16).
- KCF: ortalama +0.004; 2 videoda küçük iyileşme (en çok +0.04), hiç
  kötüleşme yok. BlurBody'de KCF'yi bozmayan tek filtre bu.
- Bulanık videolarda (S2 ortalaması) CSRT için −0.027: beklenen fayda yok.
- Maliyet: 640×480'de 7.5 ms/kare; CLAHE ve medyandan daha yavaş. Bunun
  nedeni bizim uygulamamızın hesabı numpy ile float32'de yapmasıdır; aynı
  formül `cv2.addWeighted` ile daha hızlı hesaplanabilir (denenmedi).

**Yorum:** Unsharp mask yalnızca hedef kenarlarını değil, mp4 sıkıştırma
blok kırıntılarını ve gürültüyü de yaklaşık iki kat güçlendirir
(`spektrum_orani.png`'de yüksek frekanslarda yükseliş). CSRT bu yapay yüksek
frekanslara da "öğrenir" ve isabeti düşer. Hareket bulanıklığı ise bir alçak
geçiren bozulmadır; neredeyse sıfıra inmiş frekansları keskinleştirme geri
getiremez, yalnızca kalanları güçlendirir.

### B.6 CLAHE (`clahe`)

**Matematik:** Kare LAB renk uzayına çevrilir; yalnızca L (aydınlık)
kanalına **Contrast Limited Adaptive Histogram Equalization** uygulanır:
1. L kanalı 8×8 = 64 bölgeye ayrılır.
2. Her bölgede histogram çıkarılır; histogram `clipLimit = 2.0` ile
   orantılı bir sınırda kırpılır, taşan kısım bölmelere eşit dağıtılır.
3. Kırpılmış histogramın birikimli dağılımı o bölgenin parlaklık dönüşüm
   eğrisi olur (histogram eşitleme).
4. Bölge sınırlarında yapay kenar oluşmaması için dönüşümler komşu bölgeler
   arasında çift doğrusal ara değerlemeyle birleştirilir.

a ve b (renk) kanalları değiştirilmez.

**Tür:** Doğrusal olmayan, **yerel nokta işlemi** (her pikselin yeni değeri
yalnızca kendi değerine ve bulunduğu bölgenin histogramına bağlıdır).
Klasik anlamda alçak ya da yüksek geçiren bir filtre değildir; ama yerel
kontrastı artırdığı için **gürültüyü de güçlendirir**: `spektrum_orani.png`'de
gürültülü sentetik karede tüm frekanslar ≈ 2.7 kat, normal karede ≈ 1.3 kat
yükseliyor.

**Neden denedik:** Düşük ışıklı (S5) videolarda hedefin görünür ayrıntısını
artırmak; karanlıkta korelasyon yanıtı zayıf kalan tracker'lara daha belirgin
öznitelik vermek.

**Beklenti:** Karanlık videolarda (CarDark, Man, karartılan sentetik S5)
yardım; iyi aydınlatılmış videolarda nötr veya hafif zarar.

**Ölçülen:**
- **Her iki tracker için ortalaması pozitif olan tek filtre:** CSRT +0.014
  (track-loss %15.1 → %11.5), KCF +0.012.
- Ancak ortalama birkaç videodan geliyor:
  - CSRT, S4_cikis_03 (Suv): **+0.61**. CLAHE ile hedef hiç kaybedilmedi ve
    takip boyunca isabetli kaldı (başarılı karelerde IoU 0.84). Gerçek bir
    iyileşme. Suv gri tonlu ve düşük kontrastlı bir dizidir.
  - KCF, S3_kapanma_05 (Coupon): **+0.42**; kayıp %50 → %2 (başarılı karelerde
    IoU 0.91). Gerçek bir iyileşme.
  - CSRT, S1_normal_05 (Twinnings): kayıp %47.9 → %0, **ama IoU yalnızca
    +0.02.** Kayma metriği bunu doğrudan gösteriyor: **kayma yüzdesi %0'dan
    %44.8'e** çıktı (471 GT'li karenin 211'inde tracker "OK" dediği halde
    kutu hedefin üzerinde değil, IoU < 0.2). Yani CLAHE burada kaybı önlemedi,
    **tracker'ın kaybı fark etmesini engelledi** (sessiz başarısızlık). Bu,
    dürüstçe "LOST" bildirmekten daha kötüdür. "Track-loss azaldı" her zaman
    "takip iyileşti" demek değildir.
  - KCF, S5_kamera_05 (BlurBody): −0.21.
- **Asıl hedeflenen karanlık videolarda fayda ölçülmedi:** CarDark CSRT
  0.00, KCF +0.01; Man CSRT +0.02, KCF 0.00; karartılmış sentetik S5
  (S5_kamera_02) +0.01.
- Maliyet: 640×480'de 1.7 ms/kare.

**Yorum:** CLAHE en umut verici filtre, ama ortalamadaki artış iki videodaki
büyük değişime dayanıyor ve bir videoda sessiz başarısızlık üretti. Karanlık
videolarda beklenen faydanın görülmemesinin olası nedenleri: CSRT bu
videolarda zaten iyi çalışıyor (CarDark 0.87, Man 0.87); KCF ise filtreden
bağımsız olarak varsayılan kayıp eşiği yüzünden erken kaybediyor (bkz. ana
rapordaki KCF eşik deneyi).

### B.7 Genel değerlendirme

1. **Hiçbir filtre tutarlı bir iyileşme sağlamadı.** Ortalama etkiler ±0.02
   IoU içinde kaldı; bu, videolar arasındaki farkla kıyaslandığında küçük.
   Her senaryoda yalnızca 5 video olduğu için tek bir videodaki büyük
   değişim senaryo ortalamasını belirleyebiliyor (örnek: CSRT'nin S4
   ortalamasındaki +0.11 tamamen Suv'dan geliyor).
2. **Alçak geçiren filtreler ve keskinleştirme, CSRT'nin konumlandırma
   isabetini sistematik olarak düşürdü** (başarılı karelerde IoU 0.808 →
   0.787-0.792; 25 videonun 9-11'inde). Bu, CSRT'nin HOG gibi yüksek
   frekansa duyarlı özniteliklere dayanmasıyla tutarlı.
3. **KCF filtrelere neredeyse duyarsız.** Çoğu videoda IoU farkı 0.00. Olası
   nedenler: (a) OpenCV KCF gri ton + Color Names kullanır, HOG kullanmaz;
   (b) öznitelikler zaten Hann penceresiyle çarpılır; (c) KCF birçok videoda
   varsayılan `detect_thresh = 0.5` nedeniyle erken kaybediyor ve bu kayıp
   filtreden bağımsız olarak aynı karede oluyor (örneğin BlurBody'de tüm
   filtrelerle 4. kare).
4. **Büyük olumlu değişimler "ikili" olaylardır:** filtre, tracker'ın kritik
   bir karede (kapanma, kadraj dışına çıkma, ani görünüm değişimi) tutunup
   tutunamamasını değiştiriyor. Bu tür etkiler küçük değişikliklere çok
   duyarlıdır ve yeni videolarda tekrarlanacağı garanti değildir.
5. **"Daha az kayıp" ≠ "daha iyi takip":** Twinnings + CLAHE örneğinde kayıp
   bildirimi ortadan kalktı ama kutu yanlış yerdeydi. "Yanlış takip"
   metriği yalnızca GT'nin boş olduğu kareleri saydığı için bunu
   yakalayamıyordu; bu boşluk **kayma metriğiyle** kapatıldı (Twinnings +
   CLAHE: %44.8). Track-loss her zaman kayma yüzdesiyle birlikte
   okunmalıdır. Aynı metrik, Kalman + yeniden tespitin de bazı videolarda
   tracker'ı yanlış yere kilitlediğini gösterdi (A.10).
6. **Maliyet:** gauss ihmal edilebilir (0.2 ms), medyan ve CLAHE ≈ 2 ms,
   keskinleştirme 7.5 ms (bizim uygulamamız), bilateral 17.9 ms (640×480).
   KCF gibi hızlı bir tracker'da filtre süresi toplam sürenin büyük kısmını
   oluşturabiliyor (KCF + bilateral: 483 → 87 kare/s).
7. **Karar:** Varsayılan `yok` olarak kalmalı. Hiçbir filtrenin ek maliyeti
   tutarlı bir doğruluk kazancıyla karşılanmıyor. CLAHE, düşük kontrastlı
   videolarda kullanıcının arayüzden deneyebileceği bir seçenek olarak
   bırakıldı.

### B.8 Parametre taraması: daha hafif veya daha güçlü ayar sonucu değiştiriyor mu?

Yukarıdaki sonuçların tek bir parametre değerine bağlı olmadığını görmek için
iki filtrenin parametresi değiştirildi (`parametre_taramasi.py`):

- Gauss σ ∈ {0.5, 1.0, 2.0}; çekirdek boyutu σ'dan türetildi (yarıçap = 2σ,
  yuvarlanmış): 3×3, 5×5, 9×9 (`on_isleme.gauss_cekirdek_boyutu`).
- CLAHE kırpma sınırı (clipLimit) ∈ {1.0, 2.0, 4.0}.

Kurallar filtre deneyiyle aynı: 25 video × {CSRT, KCF}, Kalman kapalı;
toplam 300 koşu, arka planda tek başına çalıştırıldı. σ = 1.0 ve
clipLimit = 2.0, filtre deneyindeki `gauss` ve `clahe` ile aynı ayardır;
bu koşular **50 koşunun hepsinde birebir aynı IoU'yu** verdi (tutarlılık
denetimi).

**Tüm videoların ortalaması** (fark = aynı tracker'ın filtresiz değerine göre;
iyileşen / kötüleşen = IoU farkı > +0.02 / < −0.02 olan video sayısı):

| Ayar | CSRT IoU | CSRT fark | CSRT iyileşen / kötüleşen | CSRT kayma (%) | KCF IoU | KCF fark | KCF iyileşen / kötüleşen |
|---|---|---|---|---|---|---|---|
| yok | 0.702 | — | — | 0.37 | 0.378 | — | — |
| gauss σ = 0.5 (3×3) | 0.696 | −0.006 | 4 / 4 | 0.34 | 0.378 | −0.001 | 0 / 0 |
| gauss σ = 1.0 (5×5) | 0.687 | −0.015 | 2 / 10 | 0.91 | 0.368 | −0.010 | 0 / 2 |
| gauss σ = 2.0 (9×9) | 0.685 | −0.017 | 4 / 8 | 0.61 | 0.369 | −0.009 | 0 / 1 |
| clahe clip = 1.0 | 0.702 | 0.000 | 2 / 7 | 0.46 | 0.390 | +0.011 | 1 / 1 |
| clahe clip = 2.0 | **0.717** | **+0.015** | 3 / 5 | 2.11 | 0.390 | +0.012 | 1 / 1 |
| clahe clip = 4.0 | 0.652 | **−0.050** | 4 / 8 | 3.27 | 0.390 | +0.012 | 1 / 1 |

**Senaryolara göre CSRT ortalama IoU:**

| Ayar | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|
| yok | 0.770 | 0.847 | 0.640 | 0.391 | 0.864 |
| gauss σ = 0.5 | 0.766 | 0.831 | 0.652 | 0.403 | 0.830 |
| gauss σ = 1.0 | 0.720 | 0.803 | 0.635 | 0.428 | 0.849 |
| gauss σ = 2.0 | 0.724 | 0.833 | 0.641 | 0.387 | 0.840 |
| clahe clip = 1.0 | 0.756 | 0.831 | 0.634 | 0.430 | 0.859 |
| clahe clip = 2.0 | 0.767 | 0.827 | 0.618 | 0.504 | 0.868 |
| clahe clip = 4.0 | 0.766 | 0.770 | 0.529 | 0.449 | 0.746 |

Grafikler: `ciktilar/parametre_taramasi/grafikler/iou_parametre.png`
(parametreye göre ortalama IoU, kesikli çizgiler filtresiz değer) ve
`iou_parametre_senaryo.png` (senaryolara ayrılmış).

**Yorum:**

1. **Sonuç değişmiyor: hiçbir ayar tutarlı bir iyileşme sağlamıyor.**
   Hafif ayarlar (σ = 0.5, clip = 1.0) yaklaşık nötr (CSRT −0.006 ve 0.000);
   yani filtre "neredeyse hiçbir şey yapmadığında" zarar da vermiyor.
   Güçlendikçe CSRT'deki zarar artıyor.
2. **Gauss için zarar σ ile artıyor:** σ = 0.5'te CSRT −0.006, σ ≥ 1'de
   −0.015 / −0.017. σ = 2.0 sentetik S1_normal_01'de bile −0.28 IoU
   düşüşe yol açtı (kutu, bulanıklaşan dokuda isabetini kaybediyor). KCF'yi
   BlurBody'de bozan etki σ = 0.5'te yok, σ ≥ 1.0'da var.
3. **CSRT + CLAHE'nin +0.015'lik kazancı sağlam değil.** Yalnızca clip = 2.0'da
   görülüyor; komşu değerlerde kayboluyor (1.0: 0.000) veya belirgin zarara
   dönüşüyor (4.0: −0.050). Kazancın kaynağı olan Suv videosundaki artış da
   ayara çok duyarlı: clip 1.0 → +0.17, 2.0 → +0.61, 4.0 → +0.26. Bu, B.7'de
   "ikili olay" dediğimiz kırılganlığın doğrudan kanıtı.
4. **Güçlü CLAHE (clip = 4.0) özellikle zararlı:** S3 0.640 → 0.529, S5 0.864
   → 0.746. En büyük düşüşler S3_kapanma_03 (Jogging) −0.56 (kayma %14.0)
   ve S5_kamera_03 (CarDark, karanlık) −0.33 (kayma %26.0). Yani karanlık
   video için tasarlanan filtre, güçlendirilince tam da karanlık videoda
   tracker'ı yanlış yere kaydırıyor: kontrastla birlikte gürültü ve parlak
   ışık kaynakları da güçleniyor (`spektrum_orani.png`'deki ≈ 2.7 katlık
   genel yükselişle tutarlı).
5. **CSRT'de kayma clipLimit ile artıyor:** %0.46 → %2.11 → %3.27.
6. **KCF'nin CLAHE kazancı (+0.011 / +0.012) üç ayarda da aynı** ve tamamen
   tek bir videodan geliyor: S3_kapanma_05 (Coupon) +0.42 (üç ayarda da). Bu,
   CSRT'deki Suv örneğinin aksine ayara duyarsız, ama yine de tek videoya
   dayalı.
7. **Maliyet:** Gauss'un süresi σ ile biraz artıyor (çekirdek büyüdüğü için;
   25 videonun ortalamasında 0.16 → 0.19 → 0.33 ms/kare). CLAHE'nin süresi
   clipLimit'ten bağımsız (≈ 1.5 ms/kare).
8. **Karar değişmedi:** varsayılan `yok` kalmalı. CLAHE seçeneği arayüzde
   varsayılan clip = 2.0 ile duruyor; güçlü ayarların zararlı olduğu
   gösterildi.

**Not (işlem hızı):** Bu taramada CSRT + filtre koşuları ≈ 64 kare/s ölçüldü;
aynı ayarlar filtre deneyinde ≈ 60 kare/s idi. Ayrı zamanlarda yapılan
çalıştırmalar arasında bilgisayarın durumuna bağlı ≈ %5-10 fark olabiliyor.
Bu yüzden işlem hızı yalnızca **aynı çalıştırma içindeki** satırlar arasında
karşılaştırılmalıdır.

### B.9 Sınırlılıklar ve dikkat edilmesi gerekenler

- Senaryo başına 5 video istatistiksel olarak az; anlamlılık testi yapılmadı.
- Parametre taraması yalnızca iki filtre (Gauss σ, CLAHE clipLimit) ve üçer
  değerle yapıldı; medyan pencere boyutu, bilateral σ'ları ve keskinleştirme
  katsayısı k taranmadı. CLAHE ızgara boyutu (8×8) sabit tutuldu.
- İşlem hızı ölçümleri tek bir bilgisayarda ve tek seferde yapıldı; aynı
  koşulun tekrarında birkaç yüzde fark beklenir (örneğin CSRT + gauss'un
  CSRT + yok'tan biraz hızlı görünmesi bu ölçüm gürültüsünden kaynaklanır).
- Kayma eşiği (IoU < 0.2) bir tasarım seçimidir; farklı bir eşik kayma
  yüzdelerini değiştirir ama eski metrikleri etkilemez.
- Veri setinde gerçek dürtü (tuz-biber) gürültüsü yok; medyan filtresinin
  asıl kullanım alanı test edilmedi.
- Sonuçlar OpenCV 5.0'ın CSRT/KCF uygulamalarına özgüdür; HOG kullanan
  başka bir KCF uygulamasında filtre etkileri farklı olabilir.
- Spektrum görsellerinde FFT'den önce pencere uygulanmadı; bu yüzden
  spektrumlarda yatay ve dikey eksen boyunca parlak bir "artı" deseni
  görünür. Bu, görüntünün karşılıklı kenarlarının birbirini tutmamasından
  doğan spektral sızıntıdır (tracker'ların Hann penceresi kullanma nedeni,
  A.2). Gauss filtresinden sonra bile bu artı kaybolmaz, çünkü süreksizlik
  görüntünün kenarındadır. Deneysel oranın yüksek frekanslarda kuramsal
  değerin (0.023) üzerinde kalmasının muhtemel nedenleri bu sızıntı ve 8
  bitlik yuvarlama gürültüsüdür.
