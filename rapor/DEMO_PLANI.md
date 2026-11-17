# Canlı Gösterim Planı

Toplam süre: yaklaşık **4 dakika**. Sunumdaki "Canlı Gösterim" slaytında yapılır.

## Hazırlık (sunumdan önce)

1. Bilgisayarda depo güncel olsun; sanal ortamı etkinleştirin:
   ```powershell
   cd P5_takip
   venv\Scripts\activate
   python kurulum_testi.py
   ```
2. Videoların `videolar/` klasöründe olduğunu kontrol edin. Yoksa:
   ```powershell
   python sentetik_video.py
   python veri_seti_indir.py
   ```
3. **Yedek videoları önceden kaydedin** (canlı gösterimde bir sorun çıkarsa
   bunları oynatırsınız):
   ```powershell
   python main.py --video videolar\S1_normal_04.mp4 --tracker CSRT --roi 141,73,27,34 --gostermeden
   python main.py --video videolar\S3_kapanma_01.mp4 --tracker KCF --roi 30,200,64,96 --gostermeden
   python main.py --video videolar\S3_kapanma_01.mp4 --tracker KCF --roi 30,200,64,96 --kalman --gostermeden
   ```
   Çıktılar `ciktilar/` klasörüne yazılır (`.mp4`, `.csv`, `_rota.png`, `_hiz.png`).
4. Arayüzü bir kez açıp kapatın (`python main.py`); ilk açılış daha yavaş olabilir.
5. Ekran çözünürlüğünü projeksiyona göre ayarlayın; pencere tam görünmeli.

## Adım 1 - Normal takip (CSRT) - ~1 dakika

- Video: **`videolar/S1_normal_04.mp4`** (OTB "David2": masa başında oturan
  kişinin yüzü)
- `python main.py` → **Video Aç** → video bilgilerinin (320x240, 30 fps,
  537 kare) sağ altta göründüğünü gösterin.
- **ROI Seç** → yüzün çevresine kutu çizin.
- Tracker: **CSRT**, Kalman: **kapalı** → **Takibi Başlat**.
- Gösterilecekler: yeşil kutu, mavi rota çizgisi, sağ panelde kare / zaman /
  merkez / hız, yeşil "Takip başarılı" yazısı, kalibrasyon notu.
- Deneydeki sonuç: CSRT bu videoda kayıpsız, ortalama IoU ≈ 0,83.
- Birkaç saniye sonra **Takibi Durdur** → durum çubuğunda grafiklerin
  kaydedildiğini gösterin.

## Adım 2 - Takip kaybı (KCF) - ~1 dakika

- Video: **`videolar/S3_kapanma_01.mp4`** (sentetik; nesne bir sütunun
  arkasından geçer)
- **Video Aç** → **ROI Seç** (soldaki renkli nesne) → Tracker: **KCF**,
  Kalman: **kapalı** → **Takibi Başlat**.
- Gösterilecekler: nesne sütunun arkasına girince (yaklaşık 3,7. saniye, 112.
  kare) kırmızı çerçeve ve "Takip kaybedildi" uyarısı. Nesne sütunun
  arkasından çıktığında takip geri gelmez.
- Söylenecek: izleyici kaybı dürüstçe bildiriyor; CSV'de bu kareler LOST,
  sayısal sütunlar boş.

## Adım 3 - Kalman ve yeniden tespit - ~1 dakika

- Aynı video (**`S3_kapanma_01.mp4`**), aynı ROI, Tracker: **KCF**,
  Kalman: **açık** → **Takibi Başlat**.
- Gösterilecekler: kayıp anında sarı tahmin işareti ("Kalman tahmini
  gösteriliyor"); nesne sütundan çıkınca (yaklaşık 5,3. saniye, 160. kare)
  şablon eşleşmesiyle yeniden bulunur ve takip sürer.
- Deneydeki sonuç: bu videoda KCF'nin IoU değeri 0,49'dan 0,82'ye çıkıyor.

## Adım 4 - Çıktılar - ~1 dakika

- **CSV Kaydet** → kaydedilen CSV'yi Excel'de veya bir metin düzenleyicide
  açın: LOST satırlarının boş sayısal sütunlarını gösterin.
- `_olaylar.csv` dosyasını açın: "kayıp", "yeniden tespit", "yeniden görünme"
  satırları ve zamanları.
- `ciktilar/` klasöründeki `_rota.png` ve `_hiz.png` grafiklerini açın; hız
  grafiğindeki kırmızı gölgeli kayıp aralığını gösterin.
- **İşlenmiş Videoyu Kaydet** butonunu gösterin.

## Bir sorun çıkarsa

- Arayüz açılmazsa: hazırlık adımında kaydettiğiniz `.mp4` videolarını oynatın.
- Takip beklenenden farklı giderse: ROI'yi daha sıkı (yalnızca hedefi kapsayacak
  şekilde) yeniden çizin; ROI büyük olursa arka plan da öğrenilir.
- Sorulursa: CSRT ve KCF arasındaki hız farkını sağ paneldeki akıştan değil,
  rapordaki işlem hızı grafiğinden gösterin (arayüz videoyu kendi fps'inde oynatır).

## Kendi videonuzla gösterim (isteğe bağlı)

Kendi çektiğiniz bir video hazırsa Adım 1'i onunla yapmak etkileyici olur.
`[BURAYI KENDİ CÜMLELERİNLE YAZ: hangi video, hangi hedef]`
