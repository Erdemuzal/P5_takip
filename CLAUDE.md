# CLAUDE.md - P5 Takip Projesi

EEM474 Görüntü İşleme dönem projesi "P5 - Video Tabanlı Kişi/Nesne Takip
Modülü". Proje tek kişi tarafından yürütülür (başlangıçta 6 kişilik grup
iskeleti olarak açıldı; grup / "N. kişi" ifadeleri kaldırıldı, geri eklenmemeli).

## Kurallar

- **Kullanıcıya görünen tüm metinler Türkçe:** arayüz, kod yorumları,
  docstring'ler, README, grafikler, rapor, sunum. Fonksiyon / değişken adları
  Türkçe kalır (`video_bilgisi_oku`, `kayit_olustur` ...).
- Kod öğrenci düzeyinde okunur olmalı: kısa fonksiyonlar, açıklayıcı yorumlar,
  gereksiz soyutlama yok. Kullanıcı kodu kendisi sunup açıklayacak.
- Ortam: Windows + PowerShell, `venv` (komutları her zaman
  `venv\Scripts\python.exe` ile çalıştır).
- `requirements.txt` sürümlerini değiştirme; **`opencv-python` kurma**
  (`opencv-contrib-python` ile çakışır). Yeni paket gerekirse kurulan sürümü
  sabitleyerek ekle.
- Videolar (`videolar/`), ham veri (`veri_seti/ham/`) ve çıktılar (`ciktilar/`)
  GitHub'a yüklenmez. GT CSV'leri, `veri_seti/liste.csv`, rapor taslakları yüklenir.
- `kendi_videolar_ham/`: telefonla çekilen ham (işlenmemiş) kendi videolarımız; GitHub'a yüklenmez, yalnızca `.gitkeep` depoda.
  `kendi_video_hazirla.py` ile `videolar/` klasörüne hazırlanır (S4_cikis_06/07
  bu betikle bayt bayt aynı yeniden üretilebiliyor: 06 = S4.1, kare 36;
  07 = S4.2, kare 120 / 2.0 s). GT: `ground_truth/S4_cikis_06_gt.csv`, `..._07_gt.csv`
  (her 10 karede bir, kullanıcı etiketledi). Görsel incelemeden sonra 3 satır
  düzeltildi (06/210, 07/210, 07/550); kayıt: `ground_truth/DUZELTMELER.md`.
  GT düzeltmeleri bu dosyaya yazılmalı.
- Her anlamlı adımdan sonra test et ve anlamlı mesajla commit et.
- Ağır deneyleri (fps ölçen) arka planda ve tek başına çalıştır; aynı anda
  başka ağır iş çalıştırma, yoksa işlem hızı ölçümü bozulur.

## Ortak veri biçimi (DEĞİŞTİRME)

Takip CSV'si, her satır bir kare:
`frame,time_s,x,y,w,h,cx,cy,speed_px_s,status`
- `time_s = frame / fps`; `cx = x + w/2`, `cy = y + h/2`
- `speed_px_s`: ardışık iki OK karedeki merkez mesafesi / süre (ilk karede ve
  LOST sonrası ilk OK karede boş)
- `status` "OK" / "LOST"; LOST satırlarında sayısal sütunlar boş

GT CSV'si: `frame,x,y,w,h` (hedef görünmüyorsa x,y,w,h boş; her kare gerekmez).

Adlandırma: `videolar/S1_normal_01.mp4` ↔ `ground_truth/S1_normal_01_gt.csv`.
Senaryolar: S1 normal, S2 hızlı, S3 kapanma, S4 kadrajdan çıkma, S5 kamera/ışık.

## Modüller

| Dosya | Görev |
|---|---|
| `main.py` | Argümansız GUI; `--video` ile komut satırı modu |
| `gui.py` | Tkinter arayüzü (after() döngüsü, tuvalde fareyle ROI) |
| `video_giris.py` | Video bilgisi, `roi_sec` (cv2.selectROI) |
| `tracker.py` | CSRT/KCF oluşturma (önce cv2, sonra cv2.legacy), bbox kırpma |
| `kalman_tahmin.py` | Kalman (sabit hız) + matchTemplate ile yeniden tespit |
| `takip_oturumu.py` | `TakipOturumu` sınıfı ve `videoyu_isle`; GUI/CLI/deneyler ortak kullanır |
| `analiz.py` | `kayit_olustur`, `kayip_olaylari`, `ozet_istatistik` |
| `rapor.py` | CSV/olay kaydı, rota/hız grafikleri, kare üzerine çizim, video yazma |
| `dogrulama.py` | IoU, merkez hatası, `degerlendir`, başarı/hassasiyet eğrileri |
| `deney_calistir.py` | 25 video × (CSRT, CSRT+Kalman, KCF, KCF+Kalman); `--devam`, `--filtre` |
| `kcf_esik_deneyi.py` | KCF `detect_thresh` 0.5/0.3/0.0 ek deneyi |
| `on_isleme.py` | Ön işleme filtreleri (`on_isle(kare, filtre_adi)`); varsayılan `"yok"` |
| `filtre_deneyi.py` | 25 video × 6 filtre × CSRT/KCF (Kalman kapalı); `--devam`, `--filtre` |
| `filtre_gorselleri.py` | Önce/sonra, FFT spektrumu, çekirdek/frekans yanıtı görselleri |
| `parametre_taramasi.py` | Gauss σ {0.5,1,2} × CLAHE clipLimit {1,2,4}, CSRT/KCF, Kalman kapalı |
| `sentetik_video.py`, `veri_seti_indir.py`, `veri_seti_listesi.py`, `gt_etiketle.py` | Veri seti |
| `gt_etiketle.py --kare 210 550` | Etiketli videoda yalnızca verilen kareleri yeniden etiketler (ENTER yeni kutu, b boş, s koru); yedek `ground_truth/yedekler/` (git'e girmez), yalnızca değişen satırlar metin düzeyinde yeniden yazılır |
| `kendi_video_hazirla.py` | Ham telefon videosu → `videolar/`: kırpma, zaman damgasına göre sabit 30 fps, mp4v, sessiz, üzerine yazmaz; `veri_seti/kendi_cekimler.csv`'ye kaydeder |
| `rapor_olustur.py` | docx rapor taslağı (eski; asıl rapor LaTeX) |
| `sunum_videolari.py` | Sunuma gömülen 7 video: 2 kendi çekim + 5 OTB (CSRT \| KCF, GT kutulu), CLI + ffmpeg H.264 → `ciktilar/sunum_videolari/`; `--yenile` |
| `sunum_olustur.py` | `rapor/sunum.pptx`: raporla aynı içerik ve özgün görünüm, 33 slayt (sunucu adları sol üstte), konuşmacı notları; sayılar `degerler.tex`'ten, şekil no'ları `ana.aux`'tan (önce rapor derlenmeli) |
| `latex_tablolari.py` | `ciktilar/`'dan LaTeX raporun tüm sayılarını (`rapor/latex/uretilen/degerler.tex`), tablolarını, şekil parçalarını üretir; PNG'leri `rapor/latex/sekiller/`'e kopyalar |
| `tests/` | pytest |

## Bilinen davranışlar / kararlar

- OpenCV 5.0 CSRT, hedefi kaybettikten sonra sol üst köşede sahte kutu
  döndürüyor; `TakipOturumu._sicrama_var_mi` kayıp sonrası uzağa sıçrayan
  kutuyu reddediyor.
- KCF'nin sık kayıp bildirmesi varsayılan `detect_thresh=0.5` kaynaklı (özgün
  OTB JPEG'lerinde de aynı); ana deneyde varsayılan kullanılır.
- Kalman ile tahmin edilen kareler CSV'ye yine LOST yazılır (dürüst ölçüm).
- **Ana deneylerde ön işleme filtresi YOKTUR** (kareler doğrudan tracker'a
  gider). Ön işleme etkisi yalnızca `filtre_deneyi.py` ile ölçüldü; raporda
  aksi iddia edilmemeli. Filtre seçilirse ilk kare, her kare ve Kalman
  şablonu aynı filtreden geçer; çizim özgün kareye yapılır. CLI: `--on-isleme`
  (`--filtre` adı deney betiklerinde video süzgeci olarak kullanılıyor).
- Filtre deneyi sonucu: hiçbir filtre tutarlı iyileşme sağlamadı (±0.02 IoU);
  alçak geçiren + keskinleştirme CSRT isabetini düşürdü; CLAHE ortalaması
  pozitif ama 2 videoya dayalı ve Twinnings'te sessiz başarısızlık üretti.
  Ayrıntı: `rapor/FILTRELER.md`.
- OpenCV KCF HOG kullanmaz (gri ton + PCA ile sıkıştırılmış Color Names);
  CSRT HOG + CN + gri ton kullanır. CSRT'nin `psr_threshold`'u aslında tepe
  değeriyle karşılaştırılır (kaynak koddan doğrulandı).
- CSRT kayıptan sonra neredeyse hiç toparlanmaz (175 Kalman'sız koşudan 1'i).
- **Kayma metriği** (`dogrulama.KAYMA_IOU_ESIGI = 0.2`): GT var + OK + IoU < 0.2
  kareleri; `kayma_yuzdesi`. Eski metrik tanımları değişmedi (kayma kareleri
  yine "GT var + OK" sayılır). Ana deney ortalaması (27 video): CSRT %2.21,
  CSRT+Kalman %4.76, KCF %0.09, KCF+Kalman %4.11 (yeniden tespit bazen yanlış
  yere kilitleniyor: Biker %52-60). Twinnings + CSRT + CLAHE: %44.8.
- **Kendi çekimler (S4_cikis_06/07):** S4_cikis_07'de CSRT, hedef kadraj
  dışındaki 21 GT karesinin hepsinde "OK" diyor (yanlış takip 21, track-loss
  %0, kayma %43.9); KCF doğru biçimde "kayıp" diyor. İlk kez yanlis_takip > 0.
  Filtreler bunu çözmedi (gauss/bilateral/clahe 21, medyan 11, keskin. 10).
  Bu videolarda Kalman yeniden tespiti hiç tetiklenmedi. Büyük hedef + yüksek
  çözünürlük: KCF'nin hız üstünlüğü kayboluyor (06'da KCF yavaş 16 vs 25,
  07'de biraz hızlı 13 vs 11 kare/s).
- `deney_calistir.py` artık `kaynak` sütunu ve `ciktilar/kaynak_ozeti.csv`
  (sentetik / OTB / kendi çekimim) yazar; örnek karelerde öncelik kendi
  çekim > OTB > sentetik. `veri_seti_listesi.kaynak_turu()` kısa türü verir.
  Başarısız örnekte hata türü önceliği: yanlış takip > kayma > kayıp
  (`basarisiz_kare_bul`); `--sadece-ornekler` yalnızca örnek kareleri üretir.
  S4 başarısız örneği: S4_cikis_07, CSRT, kare 220 (hedef kadraj dışında).
- Tüm deney betiklerinde `--devam` = takibi tekrarlama, metrikleri kayıtlı
  CSV'den yeniden hesapla, işlem hızını önceki ölçümden al.
- `on_isle(kare, filtre_adi, parametre=None)`: parametre yalnızca tarama için
  (gauss: σ, çekirdek yarıçapı = 2σ; clahe: clipLimit); None = varsayılan.
- Parametre taraması (27 video): sonuç değişmedi. Hafif ayarlar ≈ nötr,
  güçlü ayarlar CSRT'ye zarar (CLAHE clip 4.0: −0.035, CarDark −0.33). CSRT +
  CLAHE'nin +0.017'si yalnızca clip 2.0'da var (Suv'a bağlı, ayara duyarlı).
- Ayrı çalıştırmalar arasında fps ≈ %5-10 oynuyor; fps yalnızca aynı
  çalıştırma içinde karşılaştırılmalı.
- OpenCV bilateralFilter (8 bit, 3 kanal): renk uzaklığı = |Δb|+|Δg|+|Δr| (L1),
  komşuluk yarıçapı d/2 olan daire (kaynak koddan doğrulandı).
- OTB resmî sitesi 404; diziler Internet Archive'daki resmî zip'lerden
  indirildi, 30 fps kabul edildi (bkz. `veri_seti/KAYNAKLAR.md`).

## Durum

- **Veri seti son haliyle tamam: 27 video** (10 sentetik + 15 OTB + 2 kendi
  çekim; kendi çekimler yalnızca S4: S4_cikis_06, S4_cikis_07; başka kendi
  video olmayacak). Senaryo başına 5 video, S4'te 7.
- Tamamlanan: çekirdek modüller, GUI/CLI, 108 ana deney koşusu (27 × 4), KCF
  eşik deneyi (81), filtre deneyi (324), parametre taraması (324),
  docx/pptx taslakları (25 videoluk eski sonuçlarla), demo planı.
- Ön işleme filtresi çalışması tamamlandı: `on_isleme.py`, GUI/CLI
  entegrasyonu, 300 koşuluk `filtre_deneyi.py`, `filtre_gorselleri.py`,
  `rapor/FILTRELER.md` (Bölüm A: sistem içindeki filtreler, Bölüm B: ölçülen
  ön işleme etkileri). docx/pptx taslakları bu çalışmayı henüz içermiyor.
- Kayma metriği eklendi ve tüm kayıtlı koşulara (100 + 75 + 300) uygulandı;
  parametre taraması (300 koşu) yapıldı; FILTRELER.md B.1, B.4, B.6, B.7,
  B.8 (tarama), B.9 ve A.10 güncellendi. docx/pptx kayma metriğini henüz
  içermiyor (yeniden üretilmeleri gerekir).
- Tüm deneyler 27 videoya güncellendi (`--devam`; eski koşular tekrarlanmadı,
  sayıları değişmedi); FILTRELER.md 27 videoya göre güncellendi, kendi
  çekimler için B.9 eklendi. docx/pptx henüz yeniden üretilmedi.

## LaTeX teknik rapor

- **Düzen: hocanın ders notları biçimi** (IEEE sürümü git geçmişinde):
  `article` 11pt, A4, 2 cm kenar, tek sütun, newtx; lacivert (#1F3B63)
  başlıklar (titlesec; alt-alt başlıklar numarasız); üst bilgi "Samsun
  Üniversitesi Elektrik-Elektronik Mühendisliği Görüntü İşleme EEM474", alt
  bilgi "Sayfa N" (fancyhdr, gri, çizgisiz; kapakta yalnızca alt bilgi).
  Kapak: GÖRÜNTÜ İŞLEME / EEM474, proje adı, "Ders Sorumlusu: Dr. Yasin
  GENÇ" (e-posta yok), lacivert çerçeveli Ad Soyad | Öğrenci No tablosu.
  **Rapor yazılma/derlenme zamanını göstermez:** kapakta tarih yok, `\today`
  / `\date` kullanılmaz, kaynakçada erişim tarihi yok, PDF'e
  `\pdfinfoomitdate=1` ve `\pdftrailerid{}` ile tarih/ID yazılmaz (yayın
  yılları kalır). Yeni tarih eklenmemeli. Sayfa 2: büyük harf başlık, Özet, Genel bakış; sayfa 3 İçindekiler.
  Denklem (5-1), Şekil/Tablo 5.1 (caption: kalın etiket + nokta), alt şekiller
  (a)/(b) (subcaption), tablolarda ince lacivert booktabs çizgileri,
  kalın başlık satırı; geniş tablolar adjustbox ile yalnızca gerekirse
  küçülür. `\kenarnotu` (italik "Kenar notu:"), `ornek` ortamı ("Örnek 7.1:"),
  3 çözümlü örnek (4.1 hız, 5.1 Gauss/unsharp frekans yanıtı, 7.1 IoU ve
  merkez hatası) değerleri `latex_tablolari.cozumlu_ornek_degerleri`
  (`hesap/*` anahtarları, S1 başarılı örnek karesi) üretir.
  Atıf: natbib `[square,authoryear]`, `\citet` / `\citep`, stil
  `plainnat-tr.bst` (plainnat'tan türetildi: vd., ve, cilt, ss., Türkçe
  aylar); kaynakça "Kaynaklar", alfabetik. Tarihsiz web kaynakları
  `year = {t.y.}`. Ek: `\appendix`, başlık "Ek A".
- `rapor/latex/`: `ana.tex`, `bolumler/00_ozet … 11_sonuc, ek.tex`,
  `kaynaklar.bib` (21 kaynak, DOI'liler Crossref ile doğrulandı; uydurma
  DOI/sayfa yok), `uretilen/` (üretilir, elle düzenlenmez), `sekiller/`.
  Derleme: `powershell -ExecutionPolicy Bypass -File rapor\latex\derle.ps1`
  (`-TablolariAtla` ile üretimi atlar) → `rapor/teknik_rapor.pdf` (36 sayfa:
  kapak, özet, içindekiler, ~29 sayfa ana metin + kaynaklar, 3 sayfa ek).
  MiKTeX: `%LOCALAPPDATA%\Programs\MiKTeX\miktex\bin\x64`
  (bash oturumunda PATH'e elle eklenmeli; `pdftoppm`/`pdffonts` da orada).
- **Bölümlerde deney sayısı elle yazılmaz**: `\deger{anahtar}` (eksikse
  kırmızı `??anahtar??`, derleme sonunda "EKSIK DEGER SAYISI"). Yeni sayı
  gerekirse `latex_tablolari.py`'de `\degerTanimla` üret.
- Bölüm başlığı `\bolum{}` (artık düz `\section`; başlıklar normal yazımda).
  Eksi işareti metinde `$-$` (`\textminus` Type 3 bitmap font üretir),
  matematik içinde kullanılan değerlerde düz `-`; ondalık `{,}`.
- `\kendin{}` / `\dogrula{}` kırmızı işaretler; derleme sayılarını yazar.
  Tüm işaretler grup ağzından ("biz") dolduruldu, şu an 0 / 0; yeni işaret
  eklenmemeli. Kendi çekim bilgileri (kullanıcıdan): iPhone (model yok),
  telefon elde tutuldu (tripod yok, hafif sarsıntı var; etkisi ölçülmedi),
  videodaki kişiler grup dışından, isim/yer/tarih verilmez;
  konuyu grup filtreleme ve Fourier'i daha iyi anlamak için kendisi seçti.
  Lewis 1995: sayfa numaraları yalnızca ikincil kaynaklarda, sayfasız atıf.
  Deney bilgisayarı: i7-1165G7, 16 GB DDR4-3200, Windows 11 Home.
- Ana deneyde ön işleme olmadığı raporda da açıkça belirtilir; değiştirme.

## Sunum (rapor/sunum.pptx)

- `sunum_olustur.py` (python-pptx): **özgün tasarım** — 16:9, beyaz zemin,
  lacivert #1F3B63 başlıklar (30 pt), tüm metin Times New Roman (gövde ≥ 18
  pt), kapak dışında gri üst bilgi (ortada, daraltılmış kutu) ve "N / toplam".
  Kapak raporun kapağıyla aynı (lacivert çerçeveli 6 üyeli tablo). Tablolar
  ince lacivert çizgili; şekiller `rapor/latex/sekiller/`'den, yazılar
  "Şekil 8.2." (`ana.aux`). 6e766ea'daki Dilan stili (teal, Segoe UI, 5 ek
  slayt) **geri alındı**: kod 48685fa sürümünden geri yüklendi. Dilan'ın
  dosyası (`rapor/P5_Video_Takip_Sunumu_dilan.pptx`) .gitignore'da, depoya
  girmez, dokunulmaz. Yedekler: `rapor/yedek/sunum_onceki_28_slayt.pptx`,
  `rapor/yedek/sunum_onceki_33_slayt_dilan_stili.pptx`.
- **Sayılar elle yazılmaz:** `degerleri_oku()` `degerler.tex`'i düz metne
  çevirir (0{,}677 → 0,677); notlar ve slaytlar f-string ile bu değerleri
  kullanır. Sabit kod parametreleri (KCF eşiği 0,5, CSRT 0,035) metinde.
- 33 slayt; notlar "[Sunan: Ad Soyad]" + "[Bölüm: ...]" ile başlar; betik
  sözcük sayısından toplam ve sunucu başına süreyi yazar (dakikada 115
  sözcük → ≈ 31 dk). **Kısaltmalar** (`KISALTMALAR`, `kisaltmalari_ac`): her sunucu bloğunda (ardışık aynı ad) ilk kullanımda "KISALTMA (English expansion, Türkçe karşılığı)" eklenir, slayt metni ve notlar ayrı izlenir; başlıklar ("Baslik"), şekil yazıları ("Yazi"), çözümlü örnek panelleri ("Ornek"), tablolar ve şema kutuları atlanır; CSRT ile CSR-DCF tek grup; "CSRT+Kalman" ve "S4_cikis" gibi birleşik adlar atlanır; Türkçe ek ('nin) korunur. Yeni kısaltma eklenirse listeye yazılmalı. **Sunucular** (`sunucu_ata`, `SUNUCULAR`; adı sol üstte
  12 pt gri, kapak dahil). Kullanıcının onayladığı dengeli dağılım (süreler
  notlardan): Erdem Uzal 1–5 ve 33 (≈ 4,9 dk), İrem Çakır 6–9 yöntem, rota,
  hız, Kalman (≈ 3,7), Figen Yılmaz 10–13 arayüz, canlı gösterim, kendi
  çekim videoları (≈ 3,6 + ~4 dk canlı), Gamze Görmüşoğlu 14–19 veri seti,
  metrikler, sonuçlar, KCF eşik deneyi (≈ 5,4), Ceyda Nur Cıplak 20–27
  filtreler ve OTB videoları (≈ 5,7), Dilan Bayrak 28–32 hata analizi,
  sınırlılıklar, sonuç, kaynaklar (≈ 4,6). KCF eşik slaytı (19) ölçütlerden
  önce gelirse akış bozulacağı için yerinde bırakıldı. Akış slaytı altı blok.
  Canlı gösterim 11., kendi çekim videoları
  12–13., OTB videoları 23–27. slayt. Tarih yok; core.xml'den
  created/modified silinir, yazar = "EEM474 P5 Proje Grubu". `app_xml_duzelt`
  app.xml'i yeniden yazar (Application "sunum_olustur.py", 16:9, 7 video) ve
  zip girdisi tarihlerini 1980-01-01 yapar.
- **Kendi çekim videoları (12–13. slayt):** `sunum_videolari.py` → main.py
  `--gostermeden` ile S4_cikis_06 CSRT ve S4_cikis_07 CSRT/KCF (ROI = GT ilk
  kutusu; takip sonuçları `ciktilar/deney` ile birebir aynı), 07 yan yana +
  etiket bantları, ffmpeg H.264 high/yuv420p/30 fps/sessiz (CRF 23 / 27).
  Poster: 06 ilk kare, 07 kare 251. Notlardaki saniyeler `video_zamanlari`.
- **OTB videoları (23–27. slayt):** `OTB_VIDEOLARI` = Dancer2 (S1_normal_03),
  Jumping (S2_hizli_03), Jogging (S3_kapanma_03), Suv (S4_cikis_03), CarDark
  (S5_kamera_03); liste.csv ile denetlenir. CSRT | KCF yan yana, 2 kat
  büyütülmüş (etiketler keskin), ince beyaz GT kutusu + "GT: ince beyaz kutu"
  açıklaması; takip sonuçları deneylerle birebir aynı. Klip: ≤ 20 s ise
  tamamı, değilse ilk durum ayrılmasından 1 s önce başlayan 15 s (Suv: kare
  175–624, 1-tabanlı). Poster: KCF LOST & CSRT OK ilk kare + 30. CRF 26.
  Suv'da CSRT+Kalman 551. karede yeniden tespit yapıyor ama hemen yanlış
  yere kilitleniyor (kayma), bu yüzden düz CSRT gösterildi. Slaytta video,
  kısa açıklama, CSRT/KCF için IoU, track-loss, kayma (video/* anahtarları,
  videonun tamamı), kare aralığı ve "Video: OTB-100 veri seti (Wu vd.)".
  Notlardaki saniyeler `otb_olaylari` ile klip başından hesaplanır.
- ffmpeg 9.0.2 WinGet ile kurulu; `ffmpeg_bul()` PATH → kayıt defteri PATH →
  WinGet Links/Packages.
- Kontrol: PowerPoint COM ile `Slide.Export` (salt okunur aç, kaydetme —
  kaydetmek tarih ekler); videolar slayt gösterisinde `View.Player(id).Play()`
  ile oynatılıp `CurrentPosition` ilerliyor mu diye sınandı (7/7).
- Demo: `rapor/DEMO_PLANI.md`; yedek videolar `ciktilar/demo_yedek/`
  (git'e girmez; komutlar planda).

## Yapılacaklar (kullanıcı)

- docx taslağı güncel değil (istenirse yeniden üretilir).
- Sunum provası (`rapor/DEMO_PLANI.md`).
- LaTeX rapordaki grup ağzından yazılan paragrafların kullanıcı onayı.
- `rapor_olustur.py` ile docx yeniden üretilecekse önce açık docx kapatılmalı
  (CSRT toparlanma cümlesi üreticide güncellendi, docx'te henüz eski hali var).
