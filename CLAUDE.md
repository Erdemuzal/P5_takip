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
| `sentetik_video.py`, `veri_seti_indir.py`, `veri_seti_listesi.py`, `gt_etiketle.py` | Veri seti |
| `rapor_olustur.py`, `sunum_olustur.py` | docx rapor ve pptx sunum taslakları |
| `tests/` | pytest |

## Bilinen davranışlar / kararlar

- OpenCV 5.0 CSRT, hedefi kaybettikten sonra sol üst köşede sahte kutu
  döndürüyor; `TakipOturumu._sicrama_var_mi` kayıp sonrası uzağa sıçrayan
  kutuyu reddediyor.
- KCF'nin sık kayıp bildirmesi varsayılan `detect_thresh=0.5` kaynaklı (özgün
  OTB JPEG'lerinde de aynı); ana deneyde varsayılan kullanılır.
- Kalman ile tahmin edilen kareler CSV'ye yine LOST yazılır (dürüst ölçüm).
- OTB resmî sitesi 404; diziler Internet Archive'daki resmî zip'lerden
  indirildi, 30 fps kabul edildi (bkz. `veri_seti/KAYNAKLAR.md`).

## Durum

- Tamamlanan: çekirdek modüller, GUI/CLI, 25 videoluk veri seti (10 sentetik +
  15 OTB), 100 deney koşusu, KCF eşik deneyi, docx/pptx taslakları, demo planı.
- Devam eden: ön işleme filtresi çalışması (aşağıya bakın).

## Yapılacaklar (kullanıcı)

- Kendi telefon videolarını çekip `gt_etiketle.py` ile etiketlemek, sonra
  `deney_calistir.py --devam` ve taslak üreticilerini yeniden çalıştırmak.
- Rapordaki `[BURAYI KENDİ CÜMLELERİNLE YAZ]` ve `[DOĞRULA]` yerleri.
- Sunum provası (`rapor/DEMO_PLANI.md`).
- LaTeX rapor (sonraki adım; henüz başlanmadı).
