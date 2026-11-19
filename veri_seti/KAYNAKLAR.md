# Veri Seti Kaynakları

Bu projede üç tür video kullanılır. Videoların kendisi GitHub deposuna
**yüklenmez**; yalnızca ground-truth (GT) CSV dosyaları ve `liste.csv` depoda
tutulur. Videolar aşağıdaki betiklerle yeniden üretilebilir / indirilebilir.

## 1. Sentetik videolar

- Üreten betik: `sentetik_video.py`
- Dosyalar: `S1_normal_01-02`, `S2_hizli_01-02`, `S3_kapanma_01-02`,
  `S4_cikis_01-02`, `S5_kamera_01-02`
- Tamamen bu proje tarafından üretilmiştir; herhangi bir lisans kısıtı yoktur.
- GT her karede kesin olarak bilinir (nesnenin konumu betik tarafından belirlenir).

## 2. OTB-100 (Object Tracking Benchmark) dizileri

- İndiren betik: `veri_seti_indir.py`
- Veri setinin resmî sayfası: `http://cvlab.hanyang.ac.kr/tracker_benchmark/`
  (Visual Tracker Benchmark). Bu sayfa 17.11.2026 tarihinde denendiğinde
  yayında değildi (HTTP 404).
- **Kullanılan indirme kaynağı:** resmî sayfanın Internet Archive (Wayback
  Machine) üzerindeki arşiv kopyası. Dosyalar resmî sitedeki özgün zip
  dosyalarının arşivlenmiş halleridir:
  `https://web.archive.org/web/2020id_/http://cvlab.hanyang.ac.kr/tracker_benchmark/seq/<Dizi>.zip`
- Dizi nitelikleri (IV, SV, OCC, ...) resmî "Datasets" sayfasının arşiv
  kopyasından alınmıştır:
  `https://web.archive.org/web/20230321033248/http://cvlab.hanyang.ac.kr/tracker_benchmark/datasets.html`
- Erişim tarihi: 17.11.2026

### Seçilen diziler

| Bizim dosya adımız | OTB dizisi | OTB nitelikleri | Senaryo |
|--------------------|------------|-----------------|---------|
| S1_normal_03 | Dancer2 | DEF | S1 - Normal hareket |
| S1_normal_04 | David2 | IPR, OPR | S1 - Normal hareket |
| S1_normal_05 | Twinnings | SV, OPR | S1 - Normal hareket |
| S2_hizli_03 | Jumping | MB, FM | S2 - Hızlı hareket |
| S2_hizli_04 | Deer | MB, FM, IPR, BC, LR | S2 - Hızlı hareket |
| S2_hizli_05 | Boy | SV, MB, FM, IPR, OPR | S2 - Hızlı hareket |
| S3_kapanma_03 | Jogging (1. hedef) | OCC, DEF, OPR | S3 - Kısa süreli kapanma |
| S3_kapanma_04 | Subway | OCC, DEF, BC | S3 - Kısa süreli kapanma |
| S3_kapanma_05 | Coupon | OCC, BC | S3 - Kısa süreli kapanma |
| S4_cikis_03 | Suv | OCC, IPR, OV | S4 - Kadrajdan çıkma |
| S4_cikis_04 | Biker | SV, OCC, MB, FM, OPR, OV, LR | S4 - Kadrajdan çıkma |
| S4_cikis_05 | Tiger2 | IV, OCC, DEF, MB, FM, IPR, OPR, OV | S4 - Kadrajdan çıkma |
| S5_kamera_03 | CarDark | IV, BC | S5 - Düşük ışık |
| S5_kamera_04 | Man | IV | S5 - Düşük ışık |
| S5_kamera_05 | BlurBody | SV, DEF, MB, FM, IPR | S5 - Kamera hareketi |

Nitelik kısaltmaları: IV aydınlatma değişimi, SV ölçek değişimi, OCC kapanma,
DEF şekil bozulması, MB hareket bulanıklığı, FM hızlı hareket, IPR düzlem içi
dönme, OPR düzlem dışı dönme, OV kadraj dışına çıkma, BC karmaşık arka plan,
LR düşük çözünürlük.

### Dönüştürme sırasında yapılanlar

- Kare dizileri (`img/0001.jpg ...`) **30 fps** kabul edilerek mp4 videoya
  çevrilmiştir. OTB fps bilgisi içermez; bu nedenle bu videolardaki hız
  (piksel/saniye) değerleri 30 fps kabulüne bağlıdır.
- `groundtruth_rect.txt` dosyaları `frame,x,y,w,h` biçimine çevrilmiştir
  (kare numarası 0'dan başlar). Kutular kadraja kırpılmıştır.
- OTB'de hedef tamamen kapansa bile bir kutu yazılıdır; bu yüzden OTB
  GT'lerinde boş satır yalnızca kutu tamamen kadraj dışındaysa oluşur.

### Lisans ve atıf

- Resmî sayfada açık bir lisans metni bulunmamaktadır; veri seti takip
  algoritmalarının akademik karşılaştırması için yayımlanmıştır.
  **[DOĞRULA: rapora eklemeden önce kullanım koşullarını kendiniz de kontrol edin.]**
- Bu projede diziler yalnızca ders kapsamında, eğitim amaçlı kullanılmış;
  videolar yeniden dağıtılmamıştır (depoda yer almaz).
- Veri setini kullanan çalışmaların aşağıdaki yayınlara atıf yapması istenir:
  - Y. Wu, J. Lim, M.-H. Yang, "Online Object Tracking: A Benchmark",
    IEEE CVPR, 2013.
  - Y. Wu, J. Lim, M.-H. Yang, "Object Tracking Benchmark", IEEE
    Transactions on Pattern Analysis and Machine Intelligence (TPAMI), 2015.

## 3. Kendi çekimlerim

- Telefonla çekilen videolar `videolar/` klasörüne `S<no>_<ad>_<sıra>.mp4`
  biçiminde konur (örn. `S1_normal_06.mp4`).
- GT, `gt_etiketle.py` aracıyla elle etiketlenir (varsayılan: her 10 karede bir).
  S4_cikis_06 ve S4_cikis_07 etiketleri görsel olarak gözden geçirildi ve 3
  kare sonradan düzeltildi; ayrıntılar `ground_truth/DUZELTMELER.md`.
- `veri_seti/kaynak_haritasi.csv` dosyasında bulunmayan videolar listede
  otomatik olarak "kendi çekimim" olarak görünür.
- Ham telefon videoları `kendi_videolar_ham/` klasöründe durur (GitHub'a
  yüklenmez) ve değiştirilmez. `videolar/` klasörüne konan sürümler OpenCV
  ile hazırlanır: baştaki boş kısım kırpılır (ilk karede hedef tamamen
  görünür olsun diye), sabit 30 fps'ye çevrilir (60 fps kaynakta zaman
  damgasına göre en yakın kare seçilir), özgün çözünürlük korunur, ses
  atılır, codec `mp4v`. Her videonun özgün dosya adı, kırpma noktası ve fps
  dönüşümü `veri_seti/kendi_cekimler.csv` dosyasında kayıtlıdır.

| Video | Özgün dosya | Kırpma başlangıcı | FPS dönüşümü |
|---|---|---|---|
| S4_cikis_06.mp4 | S4.1_cikip_girme.mp4.mp4 | kare 36 (1.200 s) | 30 → 30 (birebir) |
| S4_cikis_07.mp4 | S4.2_cikip_girme.mp4.mp4 | kare 120 (2.002 s) | 59.97 (değişken) → 30 |
