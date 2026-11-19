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

> **Dürüstlük notu:** Ana deneylerde (`deney_calistir.py`, 27 video × 4 yöntem)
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
kutu hedefte değil. Ana deneyde (27 video) kayma yüzdesi ortalaması:
CSRT %2.21, CSRT+Kalman %4.76, KCF %0.09, KCF+Kalman %4.11 (25 videoyla:
%0.37 / %3.11 / %0.00 / %4.34; CSRT'deki artış Kalman'dan değil, kendi
çekimimiz S4_cikis_07'den geliyor, bkz. B.9). Kalman kaynaklı en kötü örnekler:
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

- Betik: `filtre_deneyi.py`. GT'si olan 27 video × 6 filtre × {CSRT, KCF} =
  **324 koşu** (25 video ile yapılan 300 koşuya, kendi çekimlerimiz
  S4_cikis_06 ve S4_cikis_07 için 24 koşu `--devam` ile eklendi; eski koşular
  tekrarlanmadı).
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

### B.1 Genel sonuç tablosu (27 videonun ortalaması)

| Filtre | Tracker | Ort. IoU | Fark (filtre − yok) | Başarı oranı | Track-loss (%) | İşlem hızı (kare/s) | Filtre süresi (ms/kare) |
|---|---|---|---|---|---|---|---|
| yok | CSRT | 0.677 | — | 0.783 | 15.2 | 56.8 | 0.00 |
| gauss | CSRT | 0.665 | −0.012 | 0.776 | 13.7 | 58.0 | 0.21 |
| medyan | CSRT | 0.676 | −0.001 | 0.795 | 14.5 | 52.7 | 1.61 |
| bilateral | CSRT | 0.664 | −0.013 | 0.764 | 15.2 | 35.5 | 12.09 |
| keskinlestirme | CSRT | 0.664 | −0.013 | 0.782 | 16.1 | 46.6 | 4.59 |
| clahe | CSRT | **0.694** | **+0.017** | 0.808 | 11.8 | 50.1 | 1.73 |
| yok | KCF | 0.374 | — | 0.445 | 57.4 | 448.7 | 0.00 |
| gauss | KCF | 0.364 | −0.010 | 0.433 | 58.8 | 378.0 | 0.21 |
| medyan | KCF | 0.368 | −0.006 | 0.434 | 58.2 | 236.1 | 1.61 |
| bilateral | KCF | 0.366 | −0.007 | 0.435 | 58.5 | 81.4 | 12.06 |
| keskinlestirme | KCF | 0.378 | +0.004 | 0.448 | 56.7 | 181.6 | 4.62 |
| clahe | KCF | **0.383** | **+0.009** | 0.451 | 56.4 | 223.2 | 1.68 |

(25 videoyla CSRT yok/clahe 0.702/0.717, KCF 0.378/0.390 idi; sıralama ve
işaretler aynı kaldı.)

**Yanlış takip** (GT boşken takibin "OK" dediği kare): 25 videoda tüm
koşularda 0 idi. Kendi çekimimiz S4_cikis_07 eklenince **CSRT için sıfırdan
farklı** oldu: filtresiz, gauss, bilateral ve clahe ile 21 kare (videodaki
21 boş GT karesinin hepsi), medyan ile 11, keskinleştirme ile 10. KCF'de
hiçbir filtreyle yanlış takip yok. Ayrıntı: B.9.

**Kayma yüzdesi** (GT varken takibin "OK" dediği ama IoU'nun 0.2'nin altında
kaldığı kareler / GT'si dolu kareler; `dogrulama.KAYMA_IOU_ESIGI = 0.2`). Bu
metrik sonradan eklendi ve tüm koşular için kayıtlı takip CSV'lerinden
yeniden hesaplandı (takip tekrarlanmadı; eski metrikler birebir aynı kaldı).
27 videonun ortalaması (parantez içinde 25 videoyla):

| Filtre | CSRT kayma (%) | KCF kayma (%) |
|---|---|---|
| yok | 2.21 (0.37) | 0.09 (0.00) |
| gauss | 2.45 (0.91) | 0.09 (0.00) |
| medyan | 1.25 (0.33) | 0.09 (0.00) |
| bilateral | 1.95 (0.41) | 0.09 (0.00) |
| keskinlestirme | 1.18 (0.55) | 0.09 (0.00) |
| clahe | **3.31** (2.11) | 0.09 (0.00) |

CSRT'deki artışın kaynağı kendi çekimimiz S4_cikis_07 (filtresiz %43.9;
filtrelerle %14.6-39.0). CSRT + CLAHE'nin yüksekliğine ayrıca S1_normal_05
(Twinnings) **%44.8** katkı veriyor (B.6). Gauss'taki artış Suv (%8.2) ve
Biker (%8.5) kaynaklı. KCF'nin %0.09'u tamamen S4_cikis_07'den (%2.4) geliyor;
25 videoda KCF hiçbir filtreyle kaymamıştı: emin olmadığında "kayıp"
bildiriyor (varsayılan `detect_thresh = 0.5`). Karşılaştırma için KCF eşik
deneyinde (27 video) eşik 0.3'e indirilince kayma %1.5'e, 0'a indirilince
%13.9'a çıkıyor; yani KCF'nin "neredeyse hiç kaymaması" sıkı eşiğinin bir
sonucu.

**Kaç videoda iyileştirdi / kötüleştirdi?** (IoU farkı ±0.02 eşiğiyle, 27 video)

| Filtre | CSRT iyileşen | CSRT kötüleşen | KCF iyileşen | KCF kötüleşen |
|---|---|---|---|---|
| gauss | 3 | 10 | 0 | 2 |
| medyan | 4 | 9 | 2 | 2 |
| bilateral | 3 | 8 | 0 | 1 |
| keskinlestirme | 2 | 10 | 2 | 0 |
| clahe | 4 | 5 | 1 | 2 |

Kendi çekimlerimizin eklenmesi her CSRT satırına bir "iyileşen" ekledi
(S4_cikis_07'de tüm filtreler IoU'yu artırdı, ama sessiz başarısızlık sürdü;
B.9), CLAHE + KCF satırına bir "kötüleşen" ekledi (S4_cikis_06, −0.04).

**Yalnızca takibin başarılı olduğu karelerde IoU (konumlandırma isabeti):**
CSRT için `yok` 0.780 iken tüm filtreler bunu düşürdü (gauss 0.763, medyan
0.770, bilateral 0.766, keskinlestirme 0.772, clahe 0.779); 27 videonun
9-11'inde 0.02'den fazla düşüş var (clahe: 6). KCF'de bu değer neredeyse hiç
değişmedi (0.798-0.806). 25 videoyla aynı tablo 0.808 → 0.787-0.802 idi.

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
- CSRT: ortalama IoU −0.012 (25 videoyla −0.015); 27 videonun 10'unda
  kötüleşti, 3'ünde iyileşti.
  En büyük düşüşler: S2_hizli_03 (Jumping) −0.16, S1_normal_03 (Dancer2)
  −0.13, S4_cikis_05 (Tiger2) −0.12. Bu videolarda takip hiç kaybedilmedi;
  yani düşüş tamamen **kutunun daha az isabetli yerleşmesinden** geliyor.
- CSRT'de tek büyük iyileşme: S4_cikis_03 (Suv) +0.29. Burada CSRT 538.
  karede hedefi kaybetti ama daha sonra kendiliğinden yeniden yakaladı (175
  Kalman'sız CSRT koşusunda görülen tek kendiliğinden toparlanma). Bu,
  sistematik bir iyileşmeden çok kritik bir karedeki şans farkıdır.
- KCF: ortalama −0.010; 25 videoda değişim yok, S5_kamera_05 (BlurBody)
  −0.20. KCF bu videoda her durumda 4. karede kaybediyor; filtresiz halde
  sonradan hedefe geri dönebiliyor, filtreyle dönemiyor.
- Gürültülü sentetik S5 (S5_kamera_02): değişim yok; CSRT zaten 0.96, KCF
  0.88 IoU ile tavana yakın.

**Yorum:** Beklenen fayda ölçülmedi; zarar beklentisi CSRT için doğrulandı.
Bulanıklaştırma hedefin ayırt edici yüksek frekanslı ayrıntısını sildiği için
CSRT'nin konumlandırma isabeti düştü. KCF'nin neredeyse hiç etkilenmemesi,
OpenCV KCF'nin HOG değil gri ton + Color Names kullanmasıyla ve
özniteliklerin zaten Hann penceresiyle çarpılmasıyla tutarlıdır (A.1, A.2).
Maliyet çok düşük (640×480'de 0.13-0.20 ms; iki ölçüm).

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
- CSRT: ortalama −0.001 (25 videoyla −0.004); 9 videoda kötüleşti, 4'ünde
  iyileşti.
- CSRT S1 ortalaması +0.037, ama bu tamamen S1_normal_05 (Twinnings)
  +0.28'den geliyor: medyan ile CSRT 246. karedeki kaybı yaşamadı ve
  sonrasında da hedefte kaldı (250. kare sonrası başarılı karelerde IoU 0.55;
  gerçek bir iyileşme).
- CSRT S5 −0.034: S5_kamera_03 (CarDark, karanlık) −0.10. Karanlık sahnede
  hedef (arabanın arka kısmı) zaten az ayrıntı içerir; medyan bunu daha da
  azalttı.
- KCF: ortalama −0.006; BlurBody −0.20.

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
- CSRT: ortalama −0.013 (25 videoyla −0.017); 8 videoda kötüleşti, 3'ünde
  iyileşti (en çok +0.08, S4_cikis_07). En büyük düşüşler: S1_normal_03 (Dancer2) −0.13, CarDark −0.10,
  S2_hizli_04 (Deer) −0.09.
- KCF: ortalama −0.007 (BlurBody −0.20 dışında değişim yok).
- **En pahalı filtre:** 640×480'de 16.5-17.9 ms/kare (iki ölçüm). 27 videoda
  CSRT'nin işlem hızı 56.8 → 35.5 kare/s, KCF'ninki 449 → 81 kare/s düştü.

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
- CSRT: ortalama **−0.013** (25 videoyla −0.020 ve en kötü ortalamaydı;
  27 videoda bilateral ile eşit, en kötü); 10 videoda kötüleşti, 2'sinde
  iyileşti (Suv +0.16, S4_cikis_07 +0.14). S3 ortalaması −0.054: S3_kapanma_05 (Coupon) −0.16,
  S3_kapanma_03 (Jogging) −0.10. Tek büyük iyileşme Suv'da (+0.16).
- KCF: ortalama +0.004; 2 videoda küçük iyileşme (en çok +0.04), hiç
  kötüleşme yok. BlurBody'de KCF'yi bozmayan tek filtre bu.
- Bulanık videolarda (S2 ortalaması) CSRT için −0.027: beklenen fayda yok.
- Maliyet: 640×480'de 5.3-7.5 ms/kare (iki ölçüm); CLAHE ve medyandan daha
  yavaş. Bunun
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
- **Her iki tracker için ortalaması pozitif olan tek filtre:** 27 videoda
  CSRT +0.017 (track-loss %15.2 → %11.8), KCF +0.009 (25 videoyla +0.014 ve
  +0.012).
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
  - KCF, S5_kamera_05 (BlurBody): −0.21; KCF, S4_cikis_06: −0.04.
  - CSRT, S4_cikis_07: +0.09, ama kayma %36.6 ve yanlış takip 21 kare
    olarak kaldı (B.9).
- **Asıl hedeflenen karanlık videolarda fayda ölçülmedi:** CarDark CSRT
  0.00, KCF +0.01; Man CSRT +0.02, KCF 0.00; karartılmış sentetik S5
  (S5_kamera_02) +0.01.
- Maliyet: 640×480'de 1.7 ms/kare (iki ölçümde de).

**Yorum:** CLAHE en umut verici filtre, ama ortalamadaki artış iki videodaki
büyük değişime dayanıyor ve bir videoda sessiz başarısızlık üretti. Karanlık
videolarda beklenen faydanın görülmemesinin olası nedenleri: CSRT bu
videolarda zaten iyi çalışıyor (CarDark 0.87, Man 0.87); KCF ise filtreden
bağımsız olarak varsayılan kayıp eşiği yüzünden erken kaybediyor (bkz. ana
rapordaki KCF eşik deneyi).

### B.7 Genel değerlendirme

1. **Hiçbir filtre tutarlı bir iyileşme sağlamadı.** Ortalama etkiler ±0.02
   IoU içinde kaldı (27 videoda da); bu, videolar arasındaki farkla
   kıyaslandığında küçük. Senaryo başına 5 video (S4'te 7) olduğu için tek
   bir videodaki büyük değişim senaryo ortalamasını belirleyebiliyor (örnek:
   CSRT + CLAHE'nin S4 ortalamasındaki +0.096'nın büyük kısmı Suv'dan
   geliyor).
2. **Alçak geçiren filtreler ve keskinleştirme, CSRT'nin konumlandırma
   isabetini sistematik olarak düşürdü** (27 video, başarılı karelerde IoU
   0.780 → 0.763-0.772; videoların 9-11'inde). Bu, CSRT'nin HOG gibi yüksek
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
   tracker'ı yanlış yere kilitlediğini gösterdi (A.10). Kendi çekimimiz
   S4_cikis_07, hedef kadraj dışındayken bile CSRT'nin "OK" demeye devam
   ettiğini gösterdi (yanlış takip 21 kare; B.9); hiçbir filtre bunu
   tamamen çözmedi.
6. **Maliyet:** gauss ihmal edilebilir (≈ 0.1-0.2 ms), medyan ve CLAHE
   ≈ 2 ms, keskinleştirme 5.3-7.5 ms (bizim uygulamamız), bilateral
   16.5-17.9 ms (640×480; iki ayrı ölçüm). KCF gibi hızlı bir tracker'da
   filtre süresi toplam sürenin büyük kısmını oluşturabiliyor (27 video,
   KCF + bilateral: 449 → 81 kare/s).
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

Kurallar filtre deneyiyle aynı: 27 video × {CSRT, KCF}, Kalman kapalı;
toplam 324 koşu (kendi çekimlerimiz için 24 koşu `--devam` ile eklendi),
arka planda tek başına çalıştırıldı. σ = 1.0 ve clipLimit = 2.0, filtre
deneyindeki `gauss` ve `clahe` ile aynı ayardır; bu koşular **54 koşunun
hepsinde birebir aynı IoU'yu** verdi (tutarlılık denetimi).

**Tüm videoların ortalaması (27 video)** (fark = aynı tracker'ın filtresiz
değerine göre; iyileşen / kötüleşen = IoU farkı > +0.02 / < −0.02 olan video
sayısı):

| Ayar | CSRT IoU | CSRT fark | CSRT iyileşen / kötüleşen | CSRT kayma (%) | KCF IoU | KCF fark | KCF iyileşen / kötüleşen |
|---|---|---|---|---|---|---|---|
| yok | 0.677 | — | — | 2.21 | 0.374 | — | — |
| gauss σ = 0.5 (3×3) | 0.676 | −0.001 | 5 / 4 | 1.91 | 0.373 | −0.001 | 0 / 0 |
| gauss σ = 1.0 (5×5) | 0.665 | −0.012 | 3 / 10 | 2.45 | 0.364 | −0.010 | 0 / 2 |
| gauss σ = 2.0 (9×9) | 0.662 | −0.015 | 5 / 9 | 1.50 | 0.365 | −0.008 | 0 / 1 |
| clahe clip = 1.0 | 0.681 | +0.004 | 3 / 8 | 2.02 | 0.382 | +0.009 | 1 / 2 |
| clahe clip = 2.0 | **0.694** | **+0.017** | 4 / 5 | 3.31 | 0.383 | +0.009 | 1 / 2 |
| clahe clip = 4.0 | 0.642 | **−0.035** | 5 / 8 | 3.48 | 0.382 | +0.008 | 1 / 3 |

(25 videoyla CSRT farkları: σ 0.5/1/2 → −0.006/−0.015/−0.017; clip 1/2/4 →
0.000/+0.015/−0.050.)

**Senaryolara göre CSRT ortalama IoU** (S4 artık 7 video; diğer senaryolar
değişmedi):

| Ayar | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|
| yok | 0.770 | 0.847 | 0.640 | 0.383 | 0.864 |
| gauss σ = 0.5 | 0.766 | 0.831 | 0.652 | 0.407 | 0.830 |
| gauss σ = 1.0 | 0.720 | 0.803 | 0.635 | 0.418 | 0.849 |
| gauss σ = 2.0 | 0.724 | 0.833 | 0.641 | 0.384 | 0.840 |
| clahe clip = 1.0 | 0.756 | 0.831 | 0.634 | 0.426 | 0.859 |
| clahe clip = 2.0 | 0.767 | 0.827 | 0.618 | 0.478 | 0.868 |
| clahe clip = 4.0 | 0.766 | 0.770 | 0.529 | 0.468 | 0.746 |

Grafikler: `ciktilar/parametre_taramasi/grafikler/iou_parametre.png`
(parametreye göre ortalama IoU, kesikli çizgiler filtresiz değer) ve
`iou_parametre_senaryo.png` (senaryolara ayrılmış).

**Yorum:**

1. **Sonuç değişmiyor: hiçbir ayar tutarlı bir iyileşme sağlamıyor.**
   Hafif ayarlar (σ = 0.5, clip = 1.0) yaklaşık nötr (CSRT −0.001 ve +0.004);
   yani filtre "neredeyse hiçbir şey yapmadığında" zarar da vermiyor.
   Güçlendikçe CSRT'deki zarar artıyor.
2. **Gauss için zarar σ ile artıyor:** σ = 0.5'te CSRT −0.001, σ ≥ 1'de
   −0.012 / −0.015. σ = 2.0 sentetik S1_normal_01'de bile −0.28 IoU
   düşüşe yol açtı (kutu, bulanıklaşan dokuda isabetini kaybediyor). KCF'yi
   BlurBody'de bozan etki σ = 0.5'te yok, σ ≥ 1.0'da var.
3. **CSRT + CLAHE'nin +0.017'lik kazancı sağlam değil.** Yalnızca clip = 2.0'da
   görülüyor; komşu değerlerde neredeyse kayboluyor (1.0: +0.004) veya
   belirgin zarara dönüşüyor (4.0: −0.035). Kazancın kaynağı olan Suv videosundaki artış da
   ayara çok duyarlı: clip 1.0 → +0.17, 2.0 → +0.61, 4.0 → +0.26. Bu, B.7'de
   "ikili olay" dediğimiz kırılganlığın doğrudan kanıtı.
4. **Güçlü CLAHE (clip = 4.0) özellikle zararlı:** S3 0.640 → 0.529, S5 0.864
   → 0.746. En büyük düşüşler S3_kapanma_03 (Jogging) −0.56 (kayma %14.0)
   ve S5_kamera_03 (CarDark, karanlık) −0.33 (kayma %26.0). Yani karanlık
   video için tasarlanan filtre, güçlendirilince tam da karanlık videoda
   tracker'ı yanlış yere kaydırıyor: kontrastla birlikte gürültü ve parlak
   ışık kaynakları da güçleniyor (`spektrum_orani.png`'deki ≈ 2.7 katlık
   genel yükselişle tutarlı).
5. **CSRT'de kayma clipLimit ile artıyor:** %2.02 → %3.31 → %3.48 (25
   videoyla %0.46 → %2.11 → %3.27).
6. **KCF'nin CLAHE kazancı (+0.009 / +0.009 / +0.008) üç ayarda da aynı** ve tamamen
   tek bir videodan geliyor: S3_kapanma_05 (Coupon) +0.42 (üç ayarda da). Bu,
   CSRT'deki Suv örneğinin aksine ayara duyarsız, ama yine de tek videoya
   dayalı.
7. **Maliyet:** Gauss'un süresi σ ile biraz artıyor (çekirdek büyüdüğü için;
   27 videonun ortalamasında 0.17 → 0.21 → 0.35 ms/kare). CLAHE'nin süresi
   clipLimit'ten bağımsız (≈ 1.7 ms/kare).
8. **Karar değişmedi:** varsayılan `yok` kalmalı. CLAHE seçeneği arayüzde
   varsayılan clip = 2.0 ile duruyor; güçlü ayarların zararlı olduğu
   gösterildi.

**Not (işlem hızı):** Bu taramada CSRT + filtre koşuları ≈ 64 kare/s ölçüldü;
aynı ayarlar filtre deneyinde ≈ 60 kare/s idi. Ayrı zamanlarda yapılan
çalıştırmalar arasında bilgisayarın durumuna bağlı ≈ %5-10 fark olabiliyor.
Bu yüzden işlem hızı yalnızca **aynı çalıştırma içindeki** satırlar arasında
karşılaştırılmalıdır.

### B.9 Kendi çekimlerimiz (S4_cikis_06, S4_cikis_07) eklenince ne değişti?

Veri seti, kendi çektiğimiz iki S4 videosuyla 27 videoya tamamlandı (diğer
senaryolar için kendi çekimimiz yok). İki video da `--devam` ile eklendi;
önceki koşuların sayıları değişmedi.

**Filtresiz sonuçlar (ana deney):**

| Video | Yöntem | IoU | Başarı | Track-loss (%) | Kayma (%) | Yanlış takip (kare) | İşlem hızı (kare/s) |
|---|---|---|---|---|---|---|---|
| S4_cikis_06 | CSRT | 0.417 | 0.433 | 32.3 | 6.7 | 0 | 25 |
| S4_cikis_06 | KCF | 0.301 | 0.433 | 60.4 | 0.0 | 0 | 16 |
| S4_cikis_07 | CSRT | 0.306 | 0.268 | 0.0 | **43.9** | **21** | 11 |
| S4_cikis_07 | KCF | 0.328 | 0.439 | 66.8 | 2.4 | 0 | 13 |

(Kalman açıkken sonuçlar birebir aynı; bu iki videoda yeniden tespit hiç
tetiklenmedi.)

1. **CSRT, hedef kadraj dışındayken "OK" demeye devam ediyor.** S4_cikis_07'de
   hedefin görünmediği 21 GT karesinin hepsinde CSRT "OK" dedi (track-loss
   %0) ve görünen karelerin %43.9'unda kutu hedefte değildi (merkez hatası
   ortalaması 223 px). Yani CSRT arka plandaki bir bölgeye kilitlendi ve bunu
   fark etmedi. KCF aynı karelerde doğru biçimde "kayıp" dedi (yanlış takip
   0), ama erken kaybettiği için IoU'su da düşük.
2. **Filtreler bunu çözmedi.** S4_cikis_07'de tüm filtreler CSRT'nin IoU'sunu
   artırdı (+0.07 ile +0.14), ama yanlış takip gauss/bilateral/clahe ile 21
   kare olarak kaldı; medyan (11) ve keskinleştirme (10) CSRT'nin bir kısım
   boş karede "kayıp" demesini sağladı. Kayma %14.6-39.0 arasında kaldı.
3. **S4_cikis_06'da filtrelerin etkisi küçük:** CSRT −0.017 ile +0.012 arası;
   KCF'de clahe −0.04, diğerleri 0.
4. **Hız:** iki video yüksek çözünürlüklü ve hedef çok büyük (≈ 190×420 piksel).
   Bu videolarda **KCF'nin hız üstünlüğü kayboluyor**: S4_cikis_06'da KCF
   CSRT'den yavaş (16'ya karşı 25 kare/s), S4_cikis_07'de yalnızca biraz
   hızlı (13'e karşı 11 kare/s); iki videonun ortalamasında KCF daha yavaş. KCF'nin arama bölgesi hedef boyutuyla büyüyor (A.8:
   alan 6400 pikseli aşınca kare yarıya küçültülse de bölge hâlâ büyük);
   CSRT ise bölgeyi sabit bir şablon boyutuna (200) ölçekliyor.

### B.10 Sınırlılıklar ve dikkat edilmesi gerekenler

- Senaryo başına 5 video (S4'te 7) istatistiksel olarak az; anlamlılık testi
  yapılmadı. Kendi çekimimiz yalnızca 2 videodur ve yalnızca S4 senaryosundadır.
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
