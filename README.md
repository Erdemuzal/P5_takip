# P5 - Video Tabanlı Kişi/Nesne Takip Modülü

EEM474 Görüntü İşleme dersi dönem projesi.

Python + OpenCV ile bir videoda kullanıcının seçtiği hedef (kişi/nesne)
**CSRT** veya **KCF** tracker ile kare kare takip edilir. Hedefin rotası,
piksel tabanlı hızı ve takibin kaybedildiği anlar (track-loss) CSV dosyasına
kaydedilir; sonuçlar ground-truth (GT) verisiyle doğrulanır.

Öne çıkan özellikler:

- Tkinter arayüzü: video açma, fareyle hedef (ROI) seçme, canlı takip görüntüsü
- CSRT ve KCF tracker desteği
- Rota, hız (piksel/saniye) ve track-loss olaylarının kaydı
- İsteğe bağlı Kalman filtresi tahmini ve şablon eşleştirme ile yeniden tespit
- İsteğe bağlı ön işleme filtreleri (Gauss, medyan, bilateral, keskinleştirme,
  CLAHE) ve etkilerini ölçen ayrı bir deney
- Sentetik video üretici, OTB-100 indirici ve elle GT etiketleme aracı
- IoU, merkez hatası, başarı/hassasiyet eğrileri ile doğrulama
- Deney sonuçlarından otomatik rapor (docx) ve sunum (pptx) taslağı

> **Not:** Kamera kalibre edilmediği için hız fiziksel birim (m/s) değil,
> **piksel/saniye** cinsindendir.

## Kurulum

Windows + PowerShell için:

```powershell
git clone https://github.com/Erdemuzal/P5_takip.git
cd P5_takip
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python kurulum_testi.py
```

Ekranda `Kurulum tamam` görmelisiniz. (macOS / Linux'ta sanal ortam
`source venv/bin/activate` ile etkinleştirilir.)

> **Uyarı:** `opencv-python` paketini **kurmayın**; `opencv-contrib-python` ile
> çakışır ve CSRT/KCF tracker'ları bulunamayabilir.

## Grafik arayüz (GUI) kullanımı

```powershell
python main.py
```

1. **Video Aç**: bir video seçin. Çözünürlük, FPS, süre ve kare sayısı sağ
   altta görünür.
2. **ROI Seç**: video görüntüsü üzerinde fareyi basılı tutup hedefin
   çevresine bir kutu çizin.
3. Sağ panelden **tracker** türünü (CSRT / KCF) seçin; isterseniz bir
   **Ön işleme filtresi** seçin (varsayılan `yok`) ve **Kalman tahmini ve
   yeniden tespit** seçeneğini işaretleyin.
4. **Takibi Başlat**: takip başlar. Görüntü üzerinde kutu ve rota çizilir;
   sağ panelde kare, zaman, merkez, hız ve durum bilgileri güncellenir.
   Durum yeşil "Takip başarılı" veya kırmızı "Takip kaybedildi" olarak görünür.
5. **Takibi Durdur** ile ya da video bitince takip sonlanır. Rota ve hız
   grafikleri otomatik olarak `ciktilar/` klasörüne kaydedilir.
6. **CSV Kaydet**: takip tablosunu ve olay listesini kaydeder.
   **İşlenmiş Videoyu Kaydet**: üzerine çizim yapılmış videoyu kaydeder.

## Komut satırı kullanımı

```powershell
python main.py --video videolar\S1_normal_01.mp4 --tracker CSRT --roi 40,190,64,96 --cikti ciktilar
```

| Argüman         | Açıklama                                                      |
|-----------------|---------------------------------------------------------------|
| `--video`       | Takip edilecek video (verilmezse arayüz açılır)               |
| `--tracker`     | `CSRT` (varsayılan) veya `KCF`                                |
| `--roi x,y,w,h` | Başlangıç kutusu; verilmezse açılan pencerede fareyle seçilir |
| `--cikti`       | Çıktı klasörü (varsayılan: `ciktilar`)                        |
| `--kalman`      | Kalman tahmini ve yeniden tespiti açar                        |
| `--gostermeden` | Takip penceresini açmadan çalışır                             |
| `--on-isleme`   | Ön işleme filtresi: `yok` (varsayılan), `gauss`, `medyan`, `bilateral`, `keskinlestirme`, `clahe` |

Takip penceresinde: **boşluk** = durdur/devam, **q** = çık.

Çıktılar: `<video>_<TRACKER>.csv`, `_olaylar.csv`, `_rota.png`, `_hiz.png`, `.mp4`

## Veri setini hazırlama

Videolar GitHub'a yüklenmez; aşağıdaki adımlarla yeniden oluşturulur.
Ground-truth CSV dosyaları ve `veri_seti/liste.csv` depoda bulunur.

Beş test senaryosu:

| Kod | Senaryo                          | Dosya adı ön eki |
|-----|----------------------------------|------------------|
| S1  | Normal hareket                   | `S1_normal_`     |
| S2  | Hızlı hareket                    | `S2_hizli_`      |
| S3  | Kısa süreli kapanma              | `S3_kapanma_`    |
| S4  | Kadrajdan çıkıp geri girme       | `S4_cikis_`      |
| S5  | Kamera hareketi veya düşük ışık  | `S5_kamera_`     |

Adlandırma kuralı: `videolar/S1_normal_01.mp4` ↔ `ground_truth/S1_normal_01_gt.csv`

### 1) Sentetik videoları üretme

```powershell
python sentetik_video.py
```

Her senaryo için 2 video (toplam 10) üretir. Nesnenin konumu betik tarafından
belirlendiği için GT her karede kesin olarak bilinir.

### 2) OTB-100 dizilerini indirme

```powershell
python veri_seti_indir.py
```

OTB-100 veri setinden, nitelik etiketlerine göre seçilmiş 15 diziyi (her
senaryo için 3) indirir, mp4'e ve bizim GT biçimimize çevirir (yaklaşık 260 MB
indirme). Kaynak, seçilen diziler ve atıf bilgisi:
[veri_seti/KAYNAKLAR.md](veri_seti/KAYNAKLAR.md)

### 3) Kendi videonuzu hazırlama ve etiketleme

Telefonla çektiğiniz ham videoyu `kendi_videolar_ham/` klasörüne koyun (bu
klasörün içeriği GitHub'a yüklenmez). Ardından `kendi_video_hazirla.py` ile
veri setine uygun hale getirin:

```powershell
python kendi_video_hazirla.py kendi_videolar_ham\ham_video.mp4 videolar\S4_cikis_08.mp4 --baslangic-karesi 36 --not "kısa açıklama"
python veri_seti_listesi.py
```

Betik şunları yapar:

- Baştaki boş kısmı kırpar (`--baslangic-karesi` veya `--baslangic-saniye`);
  hedefin ilk karede tamamen görünür olduğu bir nokta seçin.
- Sabit 30 fps'ye çevirir. 60 fps veya değişken kare hızlı (VFR) videolarda
  kare numarasına göre değil, **zaman damgasına göre** her 33,33 ms için en
  yakın kare seçilir; böylece zamanlama (ve hız ölçümü) bozulmaz.
- Özgün çözünürlüğü korur, ses yazmaz, OpenCV `mp4v` codec'ini kullanır.
- Hedef dosya varsa üzerine yazmaz. Ham dosyayı değiştirmez.
- İşlemi `veri_seti/kendi_cekimler.csv` dosyasına (özgün dosya adı, kırpma
  noktası, fps dönüşümü) ve kaynak haritasına ("kendi çekimim") kaydeder.
  Yalnızca denemek için `--kayit-yok` kullanın.

Sonra etiketleme aracını çalıştırın:

```powershell
python gt_etiketle.py videolar\S1_normal_06.mp4 --adim 10
```

Her 10 karede bir kare gösterilir. Fareyle hedefin çevresine kutu çizin.

| Tuş              | İşlev                                    |
|------------------|------------------------------------------|
| ENTER / BOŞLUK   | Kutuyu onayla, sonraki kareye geç        |
| `b`              | Hedef bu karede görünmüyor (boş satır)   |
| `g`              | Geri al (son etiketi sil)                |
| `q` / ESC        | Kaydet ve çık                            |

Etiketler her adımda kaydedilir; araç yeniden çalıştırıldığında kaldığı
yerden devam eder.

**Belirli kareleri yeniden etiketleme:** etiketlenmiş bir videoda yalnızca
bazı kareleri düzeltmek için `--kare` kullanın:

```powershell
python gt_etiketle.py videolar\S4_cikis_07.mp4 --kare 210 550
```

Yalnızca bu kareler açılır (GT dosyasında bulunmaları gerekir; yoksa hata
verir). Mevcut kutu sarı renkte veya "boş" olarak gösterilir. Fareyle yeni
kutu çizip ENTER ile onaylayın, `b` ile boş yapın, `s` ile mevcut etiketi
koruyun, `q` ile çıkın. Yazmadan önce dosyanın yedeği
`ground_truth/yedekler/` klasörüne alınır (GitHub'a yüklenmez); yalnızca
değişen satırlar yeniden yazılır, diğer satırlar ve sıraları aynen kalır.
Yapılan düzeltmeler `ground_truth/DUZELTMELER.md` dosyasına not edilmelidir.

### 4) Veri seti listesini güncelleme

```powershell
python veri_seti_listesi.py
```

`veri_seti/liste.csv` dosyasını yeniden üretir (video, senaryo, kaynak,
çözünürlük, fps, süre, kare sayısı, GT aralığı).

## Deneyleri çalıştırma

```powershell
python deney_calistir.py
```

GT'si olan her videoyu dört yöntemle (CSRT, CSRT+Kalman, KCF, KCF+Kalman)
takip eder. Başlangıç kutusu, tekrarlanabilirlik için GT'deki ilk dolu
kareden alınır. Çıktılar (`ciktilar/` klasörüne):

- `deney/<video>_<TRACKER>[_kalman].csv` ve `_olaylar.csv`
- `degerlendirme_sonuclari.csv`: her video ve yöntem için metrikler
- `senaryo_ozeti.csv`: senaryo bazında ortalamalar
- `grafikler/`: karşılaştırma grafikleri, başarı ve hassasiyet eğrileri
- `ornek_kareler/`: her senaryo için bir başarılı ve bir başarısız örnek

Seçenekler: `--video-kaydet` (işlenmiş videoları da kaydeder),
`--filtre S3` (yalnızca adı `S3` içeren videolar), `--devam` (takip CSV'si
zaten bulunan deneylerde takibi tekrarlamaz, metrikleri kayıtlı CSV'den
yeniden hesaplar ve işlem hızını önceki ölçümden alır; yarıda kalan bir
çalıştırmayı sürdürmek, yeni video eklemek veya yeni bir metriği eski
koşulara uygulamak için). Aynı `--devam` davranışı `kcf_esik_deneyi.py`,
`filtre_deneyi.py` ve `parametre_taramasi.py` için de geçerlidir.
`--sadece-ornekler`: takip yapmadan, kayıtlı sonuçlardan yalnızca
`ornek_kareler/` görsellerini yeniden üretir. Başarısız örnekte öncelik
sırası: yanlış takip (GT boş + OK) > kayma (GT var + OK + IoU < 0.2) > kayıp (LOST).

### Ek deney: KCF kayıp eşiği

```powershell
python kcf_esik_deneyi.py
```

KCF'yi üç farklı kayıp eşiğinde (`detect_thresh` = 0.5 / 0.3 / 0.0) çalıştırır
ve eşiğin IoU, track-loss ve yanlış takip üzerindeki etkisini ölçer
(`ciktilar/kcf_esik_ozeti.csv`, `ciktilar/grafikler/kcf_esik_deneyi.png`).
Ana deneylerde OpenCV'nin varsayılan değeri (0.5) kullanılır.

Değerlendirme kuralları:

| GT    | Takip | Sonuç                                              |
|-------|-------|----------------------------------------------------|
| var   | OK    | IoU ve merkez hatası hesaplanır                    |
| var   | LOST  | IoU = 0; merkez hatası ortalamaya girmez           |
| boş   | LOST  | Doğru davranış; IoU hesabına girmez                |
| boş   | OK    | "Yanlış takip" karesi olarak sayılır               |
| var   | OK, IoU < 0.2 | "Kayma" karesi: tracker "buldum" diyor ama kutu hedefte değil (sessiz başarısızlık). Diğer metriklerde yine "GT var + OK" sayılır |

Metrikler: ortalama IoU, ortalama merkez hatası, başarı oranı (IoU ≥ 0.5),
hassasiyet (merkez hatası ≤ 20 px), track-loss yüzdesi, yanlış takip sayısı,
kayma yüzdesi (kayma kareleri / GT'si dolu kareler), işlem hızı (kare/saniye).

## Ön işleme filtreleri

`on_isleme.py`, karelere tracker'dan önce uygulanabilen filtreleri içerir:

| Ad | Tür | Uygulama |
|---|---|---|
| `yok` | - | Kare değiştirilmez (**varsayılan**; ana deneyler bununla yapıldı) |
| `gauss` | Alçak geçiren | `cv2.GaussianBlur`, 5x5, sigma = 1.0 |
| `medyan` | Alçak geçiren (doğrusal olmayan), dürtü gürültüsü giderme | `cv2.medianBlur`, 5 |
| `bilateral` | Kenar koruyan yumuşatma | `cv2.bilateralFilter(d=7, sigmaColor=50, sigmaSpace=50)` |
| `keskinlestirme` | Yüksek frekans vurgusu | Unsharp mask: `kare + 1.0 * (kare - GaussianBlur(kare))` |
| `clahe` | Kontrast iyileştirme | LAB'ın L kanalında CLAHE (clipLimit = 2.0, 8x8) |

Seçilen filtre her kareye aynı biçimde uygulanır (tracker'ın başlatıldığı ilk
kare ve Kalman şablonu dahil). Ekranda ve işlenmiş videoda **özgün** kare
gösterilir; etkin filtrenin adı karenin üzerine yazılır. Filtreler geometriyi
değiştirmediği için ground-truth aynen geçerlidir.

### Filtre deneyi

```powershell
python filtre_deneyi.py              # tüm videolar x 6 filtre x CSRT/KCF (Kalman kapalı)
python filtre_deneyi.py --devam      # yalnızca eksik koşular
python filtre_deneyi.py --filtre S5  # yalnızca adı S5 içeren videolar
python filtre_gorselleri.py          # rapor için önce/sonra, spektrum ve çekirdek görselleri
python parametre_taramasi.py         # Gauss sigma {0.5,1,2} ve CLAHE clipLimit {1,2,4} taraması
```

Tarama çıktıları: `ciktilar/parametre_taramasi/` (`tarama_sonuclari.csv`,
`tarama_ozeti.csv`, `grafikler/iou_parametre.png`).

Çıktılar: `ciktilar/filtre_deneyi/` (`filtre_sonuclari.csv`, `filtre_ozeti.csv`,
`filtre_sure_olcumu.csv`, `grafikler/`) ve `ciktilar/filtre_gorselleri/`.
Filtrelerin nasıl çalıştığı, neden denendiği ve ölçülen etkileri:
[rapor/FILTRELER.md](rapor/FILTRELER.md)

## Rapor ve sunum

Asıl rapor LaTeX'tir (aşağıdaki bölüm). Sunum, raporla aynı içerik ve
görünümdedir (16:9, beyaz zemin, lacivert başlıklar, Times New Roman, gri üst
bilgi ve "N / toplam" numarası, rapor kapağı gibi kapak); 33 slayt, Türkçe
konuşmacı notları ≈ 31 dk (+ canlı gösterim). Kısaltmalar her sunucunun bloğundaki ilk kullanımda "KISALTMA (English, Türkçe)" biçiminde açılır. Her slaytın sol üst köşesinde
o slaytı sunan kişinin adı yazar; notlar "[Sunan: ...]" ile başlar.
Gömülü videolar: 12–13. slaytta kendi çekimlerimiz (S4_cikis_06 CSRT;
S4_cikis_07 CSRT ve KCF yan yana), 23–27. slaytta senaryo başına bir OTB
videosu (Dancer2, Jumping, Jogging, Suv, CarDark; CSRT | KCF, ince beyaz GT
kutusu). Bu videoları `sunum_videolari.py` sistemin komut satırı moduyla üretir ve ffmpeg ile
PowerPoint uyumlu H.264'e kodlar (`ciktilar/sunum_videolari/`, GitHub'a
yüklenmez); `sunum_olustur.py` eksikse otomatik üretir, yeniden üretmek için
`python sunum_videolari.py --yenile`. ffmpeg PATH'te değilse kayıt
defterindeki PATH ve WinGet klasörlerinde aranır.
Sunumdaki tüm sayılar raporun `rapor/latex/uretilen/degerler.tex` dosyasından,
şekil/tablo numaraları `rapor/latex/ana.aux`'tan okunur; bu yüzden önce rapor
derlenmelidir:

```powershell
powershell -ExecutionPolicy Bypass -File rapor\latex\derle.ps1
python sunum_olustur.py     # rapor/sunum.pptx
```

Sunumda ve dosya özelliklerinde tarih yoktur; yazar alanı grup adıdır.
Konuşmacı notları "[Bölüm: ...]" etiketleriyle konu bloklarına ayrılmıştır.
Canlı gösterim adımları ve yedek videolar (`ciktilar/demo_yedek/`):
[rapor/DEMO_PLANI.md](rapor/DEMO_PLANI.md)

Eski docx taslağı (`python rapor_olustur.py` → `rapor/teknik_rapor.docx`) hâlâ
üretilebilir, ancak güncel değildir.

### LaTeX teknik rapor (ders notları biçimi)

Asıl teknik rapor `rapor/latex/` klasöründedir: A4, tek sütun, Times benzeri
yazı tipi, lacivert başlıklar, kapak sayfası, üst/alt bilgi, bölüme göre
numaralanan denklem/şekil/tablo, yazar-yıl atıf (Türkçe). Derlenmiş hali:
`rapor/teknik_rapor.pdf`. (Eski IEEE iki sütunlu sürüm git geçmişindedir.)

| Yol | İçerik |
|---|---|
| `rapor/latex/ana.tex` | Ana dosya: paket ayarları, başlık, yazarlar, bölümlerin sırası |
| `rapor/latex/bolumler/*.tex` | Elle yazılan bölümler (buradan düzenleyin) |
| `rapor/latex/uretilen/*.tex` | `latex_tablolari.py` tarafından üretilir: tüm sayılar (`degerler.tex`), tablolar, şekil parçaları. **Elle düzenlemeyin**, her derlemede yeniden yazılır |
| `rapor/latex/sekiller/` | Grafikler (`ciktilar/`'dan kopyalanır) |
| `rapor/latex/kaynaklar.bib` | Kaynakça (BibTeX) |
| `rapor/latex/plainnat-tr.bst` | Türkçe yazar-yıl kaynakça stili (natbib plainnat uyarlaması: "vd.", "ve", cilt, ss.) |
| `rapor/latex/derle.ps1` | Derleme betiği |

**Yerelde derleme** (MiKTeX gerekli: `pdflatex` ve `bibtex` PATH'te olmalı):

```powershell
powershell -ExecutionPolicy Bypass -File rapor\latex\derle.ps1
```

Betik sırasıyla `latex_tablolari.py` → pdflatex → bibtex → pdflatex ×2
çalıştırır, PDF'i `rapor/teknik_rapor.pdf` olarak kopyalar ve sonunda sayfa
sayısını, `\kendin` / `\dogrula` işaret sayılarını, tanımsız başvuruları ve
taşan kutuları yazar. Deney çıktıları (`ciktilar/`) yoksa tabloları yeniden
üretmeden derlemek için `-TablolariAtla` ekleyin.

Bölümlerde deney sayıları elle yazılmaz; `\deger{ana/CSRT/iou}` gibi
anahtarlar kullanılır (anahtarlar `uretilen/degerler.tex`'te). Tanımsız
anahtar PDF'te kırmızı `??anahtar??` olarak görünür. Kırmızı
`\kendin{...}` ("BURAYI KENDİ CÜMLELERİNLE YAZ") ve `\dogrula{...}` işaretleri
elle tamamlanıp silinmelidir. Atıf: metin içinde yazarla `\citet{anahtar}`
("Henriques vd. [2015]"), parantez içinde `\citep{anahtar}`
("[Henriques vd., 2015]"). Kenar notları `\kenarnotu`, çözümlü örnekler
`\begin{ornek}{başlık} ... \end{ornek}` ile yazılır.

**Overleaf'te düzenleme:**

1. `rapor/latex/` klasörünü (içindeki `uretilen/` ve `sekiller/` dahil) zip'leyin.
2. Overleaf → *New Project* → *Upload Project* ile zip'i yükleyin.
3. *Menu* → *Main document* olarak `ana.tex`'i seçin; derleyici pdfLaTeX.

Zip'te `plainnat-tr.bst` de bulunmalıdır (kaynakça stili).
Overleaf'te yalnızca `bolumler/`, `ana.tex` ve `kaynaklar.bib` düzenlenmelidir;
deneyler yeniden çalıştırılırsa `uretilen/` klasörü yerelde yeniden üretilip
Overleaf'e tekrar yüklenmelidir.

## Testler

```powershell
python -m pytest
```

Birim testleri (IoU, merkez hatası, kayıt/hız/LOST kuralları, olaylar, kutu
kırpma) ve sentetik video üzerinde uçtan uca takip testi çalışır.

## Klasör yapısı

```
P5_takip/
├── main.py               # giriş noktası: arayüz veya komut satırı modu
├── gui.py                # Tkinter arayüzü
├── video_giris.py        # video bilgisi okuma, ROI seçimi
├── tracker.py            # CSRT/KCF oluşturma, başlatma, güncelleme
├── kalman_tahmin.py      # Kalman filtresi ve şablonla yeniden tespit
├── takip_oturumu.py      # bir videonun takibini yürüten sınıf
├── analiz.py             # kayıt oluşturma, hız, track-loss olayları, özet
├── rapor.py              # CSV, grafikler, kare üzerine çizim, video yazma
├── dogrulama.py          # IoU, merkez hatası, değerlendirme, eğriler
├── deney_calistir.py     # tüm videolarda deneyler
├── kcf_esik_deneyi.py    # ek deney: KCF kayıp eşiğinin etkisi
├── on_isleme.py          # ön işleme filtreleri (varsayılan: yok)
├── filtre_deneyi.py      # ön işleme filtrelerinin etkisini ölçen deney
├── filtre_gorselleri.py  # filtre görselleri (önce/sonra, FFT, çekirdek)
├── parametre_taramasi.py # Gauss sigma ve CLAHE clipLimit taraması
├── sentetik_video.py     # sentetik test videoları
├── veri_seti_indir.py    # OTB-100 indirme ve dönüştürme
├── veri_seti_listesi.py  # veri_seti/liste.csv üretimi
├── gt_etiketle.py        # elle GT etiketleme aracı
├── kendi_video_hazirla.py # ham telefon videosunu kırpıp 30 fps'ye çevirme
├── rapor_olustur.py      # teknik rapor taslağı (docx)
├── sunum_olustur.py      # sunum taslağı (pptx)
├── kurulum_testi.py      # kurulum kontrolü
├── requirements.txt
├── tests/                # pytest testleri
├── veri_seti/            # liste.csv, kaynak_haritasi.csv, KAYNAKLAR.md
├── ground_truth/         # GT CSV dosyaları
├── rapor/                # rapor ve sunum taslakları, demo planı
├── videolar/             # test videoları (GitHub'a yüklenmez)
└── ciktilar/             # üretilen çıktılar (GitHub'a yüklenmez)
```

## Veri formatı

**Takip CSV'si** (her satır bir kare):

```
frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
```

- `time_s = frame / fps`
- `x, y`: bbox sol üst köşe; `cx = x + w/2`, `cy = y + h/2`
- `speed_px_s`: ardışık iki **OK** karedeki merkez mesafesi / süre
  (ilk karede ve LOST sonrası ilk OK karede **boş**)
- `status`: `OK` veya `LOST`; LOST satırlarında sayısal sütunlar **boş**

Örnek:

```
frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
0,0.0,100,50,40,80,120.0,90.0,,OK
1,0.0333,103,54,40,80,123.0,94.0,150.0,OK
2,0.0667,,,,,,,,LOST
3,0.1,108,58,40,80,128.0,98.0,,OK
```

**Olay CSV'si:** `frame,time_s,olay,aciklama`. Olay türleri: `kayıp`
(OK→LOST), `yeniden görünme` (LOST→OK), `yeniden tespit` (Kalman seçeneği
açıkken şablon eşleşmesiyle hedefin yeniden bulunması).

**Ground-truth CSV'si** (`ground_truth/`):

```
frame,x,y,w,h
```

Hedef görünmüyorsa `x,y,w,h` boş bırakılır. Her karenin etiketlenmesi
gerekmez (örn. her 10 karede bir).

## Kalman tahmini ve yeniden tespit

Varsayılan olarak **kapalıdır**. Açıldığında:

- Hedef merkezi sabit hız modelli bir Kalman filtresiyle izlenir.
- Tracker hedefi kaybedince tahmin edilen konum kısa bir süre (30 kare)
  sarı işaretle gösterilir.
- İlk karede alınan hedef şablonu, tahmin edilen konumun çevresinde
  `cv2.matchTemplate` ile aranır; skor eşiği aşarsa tracker yeniden başlatılır.
- Tahmin edilen kareler CSV'ye yine **LOST** olarak yazılır (tahmin bir ölçüm
  değildir); yeniden tespitler olay listesine ayrıca kaydedilir.
