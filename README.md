# P5 - Video Tabanlı Kişi/Nesne Takip Modülü

EEM474 Görüntü İşleme dersi grup projesi.

Python + OpenCV ile bir videoda kullanıcının seçtiği hedef (kişi/nesne)
**CSRT** veya **KCF** tracker ile kare kare takip edilir. Hedefin rotası,
piksel tabanlı hızı ve takibin kaybedildiği anlar (track-loss) CSV dosyasına
kaydedilir; sonuçlar elle etiketlenmiş ground-truth verisiyle doğrulanır.

## Kurulum

Python **3.11** önerilir.

```bash
git clone <depo-linki>
cd P5_takip
python -m venv venv
```

Sanal ortamı etkinleştirin:

- Windows: `venv\Scripts\activate`
- macOS / Linux: `source venv/bin/activate`

Paketleri kurun ve kurulumu test edin:

```bash
pip install -r requirements.txt
python kurulum_testi.py
```

Ekranda `Kurulum tamam` görmelisiniz.

> **Not:** `opencv-python` paketini **kurmayın**; `opencv-contrib-python` ile
> çakışır ve CSRT/KCF tracker'ları bulunamayabilir. Kuruluysa:
> `pip uninstall opencv-python opencv-contrib-python` sonra
> `pip install opencv-contrib-python`.

## Çalıştırma

```bash
python main.py
```

Klavye kontrolleri (OpenCV penceresinde):

| Tuş     | İşlev                      |
|---------|----------------------------|
| `r`     | ROI (hedef) seç            |
| `space` | Durdur / devam             |
| `q`     | Çık (kayıtlar kaydedilir)  |

## Klasör yapısı

```
P5_takip/
├── main.py            # 4. kişi - uygulamayı başlatır
├── video_giris.py     # 1. kişi - video bilgisi, ROI seçimi
├── tracker.py         # 2. kişi - CSRT/KCF tracker
├── analiz.py          # 3. kişi - rota, hız, track-loss
├── gui.py             # 4. kişi - Tkinter arayüzü (ileride)
├── dogrulama.py       # 5. kişi - IoU, merkez hatası, değerlendirme
├── rapor.py           # 6. kişi - CSV, grafikler, çıktı videosu
├── kurulum_testi.py   # kurulum kontrolü
├── requirements.txt
├── README.md
├── .gitignore
├── videolar/          # test videoları (GitHub'a yüklenmez)
├── ground_truth/      # elle etiketlenmiş GT CSV dosyaları
└── ciktilar/          # üretilen CSV, grafik ve videolar (GitHub'a yüklenmez)
```

> **Videolar GitHub'a yüklenmez, Google Drive'daki ortak klasörde tutulur.**
> İndirdiğiniz videoları yerel `videolar/` klasörüne koyun.

## Ortak veri formatı

Herkes aşağıdaki formatı kullanır.

**Takip CSV'si** — her satır bir kare:

```
frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
```

- `time_s = frame / fps`
- `x, y`: bbox sol üst köşe; `cx = x + w/2`, `cy = y + h/2`
- `speed_px_s`: ardışık iki **OK** karedeki merkez mesafesi / süre
  (ilk karede ve LOST sonrası ilk karede **boş**)
- `status`: `OK` veya `LOST`; LOST satırlarında sayısal sütunlar **boş**

Örnek:

```
frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
0,0.0,100,50,40,80,120.0,90.0,,OK
1,0.0333,103,54,40,80,123.0,94.0,150.0,OK
2,0.0667,,,,,,,,LOST
3,0.1,108,58,40,80,128.0,98.0,,OK
```

**Ground-truth dosyaları** (`ground_truth/`):

```
frame,x,y,w,h
```

## Görev dağılımı

| Kişi | Sorumluluk                              | Dosya(lar)                        |
|------|-----------------------------------------|-----------------------------------|
| 1    | Video girişi, ROI seçimi, altyapı       | `video_giris.py`, depo/kurulum    |
| 2    | Tracker (CSRT / KCF)                    | `tracker.py`                      |
| 3    | Rota, hız ve track-loss analizi         | `analiz.py`                       |
| 4    | GUI ve entegrasyon                      | `main.py`, `gui.py`               |
| 5    | Test veri seti ve doğrulama             | `dogrulama.py`, `ground_truth/`   |
| 6    | Raporlama, rapor ve sunum               | `rapor.py`                        |

## Git kullanım kuralları

1. **Çalışmaya başlamadan önce mutlaka `git pull` yapın.**
2. **Herkes kendi dosyasında çalışır.** Başkasının dosyasını değiştirmeniz
   gerekirse önce o kişiyle konuşun.
3. **Anlamlı commit mesajları yazın.** Örn. `tracker: KCF desteği eklendi`
   (kötü örnek: `düzeltme`, `asdf`).
4. Küçük ve sık commit atın; push etmeden önce kodun çalıştığından emin olun.
5. Video, büyük dosya ve `venv/` klasörünü commit etmeyin (`.gitignore` bunları engeller).
6. Ortak veri formatını değiştirmeniz gerekirse önce grupla konuşun ve
   README'yi güncelleyin.

Temel akış:

```bash
git pull
# ... kendi dosyanızda çalışın ...
git add tracker.py
git commit -m "tracker: CSRT oluşturma eklendi"
git push
```
