"""
gui.py - Kullanıcı arayüzü (Tkinter)
====================================

Amaç:
    Tek pencereli grafik arayüz. Kullanıcı bir video açar, fareyle hedefi
    (ROI) seçer, tracker türünü belirler, takibi başlatıp durdurur ve
    sonuçları (CSV, işlenmiş video, grafikler) kaydeder.

Pencere düzeni:
    Sol   : video görüntüsü (kutu + rota çizili), ilerleme çubuğu, butonlar
    Sağ   : "Takip Bilgileri" paneli (tracker seçimi, kare, zaman, merkez,
            hız, durum, kaydetme butonları) ve video bilgileri
    Alt   : durum çubuğu

Önemli nokta:
    Takip sırasında arayüzün donmaması için kareler bir "while" döngüsüyle
    değil, Tkinter'in after() fonksiyonuyla tek tek işlenir. Her çağrıda bir
    kare işlenir ve bir sonraki kare için yeniden after() kurulur.
"""

import os
import shutil
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

import on_isleme
import rapor
import video_giris
from takip_oturumu import TakipOturumu

# Video görüntüsünün çizildiği tuvalin (canvas) boyutu
TUVAL_GENISLIK = 800
TUVAL_YUKSEKLIK = 480

CIKTI_KLASORU = "ciktilar"
# Takip sırasında işlenmiş kareler bu geçici dosyaya yazılır; kullanıcı
# "İşlenmiş Videoyu Kaydet" butonuna basınca istediği yere kopyalanır.
GECICI_VIDEO = os.path.join(CIKTI_KLASORU, "_gecici_islenmis.mp4")


class TakipArayuzu:
    """Tkinter tabanlı takip arayüzü."""

    def __init__(self, kok=None):
        """Arayüzü oluşturur.

        Girdi:
            kok (tkinter.Tk | None): Ana pencere; None ise yenisi oluşturulur.
        """
        self.kok = kok if kok is not None else tk.Tk()
        self.kok.title("P5 - Video Tabanlı Kişi/Nesne Takip Modülü")
        self.kok.protocol("WM_DELETE_WINDOW", self.kapat)

        # --- Video ile ilgili değişkenler ---
        self.video_yolu = None
        self.bilgi = None          # video_bilgisi_oku() çıktısı
        self.cap = None            # cv2.VideoCapture
        self.ilk_kare = None       # videonun ilk karesi (ROI burada seçilir)
        self.frame_no = 0

        # --- Takip ile ilgili değişkenler ---
        self.bbox = None           # seçilen ROI (x, y, w, h) - video koordinatında
        self.oturum = None         # TakipOturumu
        self.rota = []             # çizim için merkez noktaları
        self.calisiyor = False     # takip döngüsü sürüyor mu?
        self.yazici = None         # işlenmiş video yazıcısı
        self.islenmis_video_hazir = False

        # --- Görüntüleme ile ilgili değişkenler ---
        self.olcek = 1.0           # video -> tuval küçültme oranı
        self.kayma_x = 0           # görüntünün tuval içindeki sol boşluğu
        self.kayma_y = 0           # görüntünün tuval içindeki üst boşluğu
        self.tuval_resmi = None    # PhotoImage referansı (silinmemesi için saklanır)
        self.roi_modu = False      # fareyle ROI seçimi açık mı?
        self.roi_baslangic = None  # sürüklemenin başladığı tuval noktası

        self._arayuzu_kur()
        self._butonlari_guncelle()

    # ------------------------------------------------------------------
    # Arayüzün kurulması
    # ------------------------------------------------------------------

    def _arayuzu_kur(self):
        """Pencere içindeki tüm bileşenleri oluşturur."""
        ana = ttk.Frame(self.kok, padding=8)
        ana.pack(fill="both", expand=True)

        sol = ttk.Frame(ana)
        sol.pack(side="left", fill="both", expand=True)
        sag = ttk.Frame(ana)
        sag.pack(side="right", fill="y", padx=(10, 0))

        self._sol_tarafi_kur(sol)
        self._sag_tarafi_kur(sag)

        # Durum çubuğu (en altta)
        self.durum_metni = tk.StringVar(value="Hazır. Başlamak için bir video açın.")
        ttk.Label(self.kok, textvariable=self.durum_metni, relief="sunken",
                  anchor="w", padding=4).pack(side="bottom", fill="x")

    def _sol_tarafi_kur(self, cerceve):
        """Video tuvali, ilerleme çubuğu ve ana butonlar."""
        self.tuval = tk.Canvas(cerceve, width=TUVAL_GENISLIK, height=TUVAL_YUKSEKLIK,
                               bg="black", highlightthickness=0)
        self.tuval.pack()
        self.tuval.create_text(TUVAL_GENISLIK // 2, TUVAL_YUKSEKLIK // 2, fill="white",
                               text="Video Aç butonu ile bir video seçin",
                               font=("Segoe UI", 14))

        # Fare olayları (ROI seçimi için)
        self.tuval.bind("<ButtonPress-1>", self._fare_basildi)
        self.tuval.bind("<B1-Motion>", self._fare_suruklendi)
        self.tuval.bind("<ButtonRelease-1>", self._fare_birakildi)

        self.ilerleme = ttk.Progressbar(cerceve, maximum=100)
        self.ilerleme.pack(fill="x", pady=6)

        butonlar = ttk.Frame(cerceve)
        butonlar.pack(fill="x")
        self.btn_video_ac = ttk.Button(butonlar, text="Video Aç", command=self.video_ac)
        self.btn_roi = ttk.Button(butonlar, text="ROI Seç", command=self.roi_secimini_baslat)
        self.btn_baslat = ttk.Button(butonlar, text="Takibi Başlat", command=self.takibi_baslat)
        self.btn_durdur = ttk.Button(butonlar, text="Takibi Durdur", command=self.takibi_durdur)
        for buton in (self.btn_video_ac, self.btn_roi, self.btn_baslat, self.btn_durdur):
            buton.pack(side="left", expand=True, fill="x", padx=3, ipady=4)

    def _sag_tarafi_kur(self, cerceve):
        """Takip Bilgileri paneli ve video bilgileri."""
        panel = ttk.LabelFrame(cerceve, text="Takip Bilgileri", padding=10)
        panel.pack(fill="x")

        # Tracker seçimi
        ttk.Label(panel, text="Tracker:").grid(row=0, column=0, sticky="w", pady=3)
        self.tracker_secimi = tk.StringVar(value="CSRT")
        self.tracker_kutusu = ttk.Combobox(panel, textvariable=self.tracker_secimi,
                                           values=["CSRT", "KCF"], state="readonly", width=10)
        self.tracker_kutusu.grid(row=0, column=1, sticky="w", pady=3)

        # Ön işleme filtresi seçimi (bkz. on_isleme.py); varsayılan "yok"
        ttk.Label(panel, text="Ön işleme filtresi:").grid(row=1, column=0, sticky="w", pady=3)
        self.filtre_secimi = tk.StringVar(value="yok")
        self.filtre_kutusu = ttk.Combobox(panel, textvariable=self.filtre_secimi,
                                          values=list(on_isleme.FILTRELER), state="readonly",
                                          width=14)
        self.filtre_kutusu.grid(row=1, column=1, sticky="w", pady=3)

        # Kalman seçeneği
        self.kalman_secimi = tk.BooleanVar(value=False)
        self.kalman_kutusu = ttk.Checkbutton(
            panel, text="Kalman tahmini ve yeniden tespit", variable=self.kalman_secimi)
        self.kalman_kutusu.grid(row=2, column=0, columnspan=2, sticky="w", pady=3)

        ttk.Separator(panel).grid(row=3, column=0, columnspan=2, sticky="ew", pady=6)

        # Anlık bilgiler: (başlık, değişken) çiftleri
        self.kare_metni = tk.StringVar(value="- / -")
        self.zaman_metni = tk.StringVar(value="-")
        self.merkez_metni = tk.StringVar(value="-")
        self.hiz_metni = tk.StringVar(value="-")
        bilgiler = [("Kare:", self.kare_metni), ("Zaman:", self.zaman_metni),
                    ("Merkez:", self.merkez_metni), ("Hız (px/s):", self.hiz_metni)]
        for sira, (baslik, degisken) in enumerate(bilgiler):
            ttk.Label(panel, text=baslik).grid(row=4 + sira, column=0, sticky="w", pady=2)
            ttk.Label(panel, textvariable=degisken, width=18).grid(row=4 + sira, column=1, sticky="w")

        # Durum etiketi (yeşil / kırmızı)
        ttk.Label(panel, text="Durum:").grid(row=8, column=0, sticky="w", pady=2)
        self.durum_etiketi = tk.Label(panel, text="-", font=("Segoe UI", 10, "bold"), anchor="w")
        self.durum_etiketi.grid(row=8, column=1, sticky="w")

        # Kalibrasyon notu
        ttk.Label(panel, text=rapor.KALIBRASYON_NOTU, wraplength=250, foreground="gray25",
                  font=("Segoe UI", 8, "italic")).grid(row=9, column=0, columnspan=2,
                                                       sticky="w", pady=(8, 8))

        # Kaydetme butonları
        self.btn_csv = ttk.Button(panel, text="CSV Kaydet", command=self.csv_kaydet)
        self.btn_csv.grid(row=10, column=0, columnspan=2, sticky="ew", pady=2, ipady=3)
        self.btn_video_kaydet = ttk.Button(panel, text="İşlenmiş Videoyu Kaydet",
                                           command=self.islenmis_videoyu_kaydet)
        self.btn_video_kaydet.grid(row=11, column=0, columnspan=2, sticky="ew", pady=2, ipady=3)

        # Video bilgileri
        video_paneli = ttk.LabelFrame(cerceve, text="Video Bilgileri", padding=10)
        video_paneli.pack(fill="x", pady=(10, 0))
        self.video_bilgi_metni = tk.StringVar(value="Henüz video açılmadı.")
        ttk.Label(video_paneli, textvariable=self.video_bilgi_metni, justify="left",
                  wraplength=250).pack(anchor="w")

    def _butonlari_guncelle(self):
        """Butonları mevcut duruma göre etkin / pasif yapar."""
        video_var = self.cap is not None
        kayit_var = self.oturum is not None and len(self.oturum.kayitlar) > 0

        def durum(kosul):
            return "normal" if kosul else "disabled"

        self.btn_video_ac.config(state=durum(not self.calisiyor))
        self.btn_roi.config(state=durum(video_var and not self.calisiyor))
        self.btn_baslat.config(state=durum(video_var and self.bbox is not None and not self.calisiyor))
        self.btn_durdur.config(state=durum(self.calisiyor))
        self.btn_csv.config(state=durum(kayit_var and not self.calisiyor))
        self.btn_video_kaydet.config(state=durum(self.islenmis_video_hazir and not self.calisiyor))
        self.tracker_kutusu.config(state="readonly" if not self.calisiyor else "disabled")
        self.kalman_kutusu.config(state=durum(not self.calisiyor))
        self.filtre_kutusu.config(state="readonly" if not self.calisiyor else "disabled")

    # ------------------------------------------------------------------
    # Video açma
    # ------------------------------------------------------------------

    def video_ac(self):
        """Dosya seçme penceresini açar ve seçilen videoyu yükler."""
        yol = filedialog.askopenfilename(
            title="Video seçin",
            filetypes=[("Video dosyaları", "*.mp4 *.avi *.mov *.mkv"), ("Tüm dosyalar", "*.*")])
        if yol:
            self.video_yukle(yol)

    def video_yukle(self, yol):
        """Verilen videoyu açar, bilgilerini gösterir ve ilk kareyi ekrana çizer."""
        try:
            bilgi = video_giris.video_bilgisi_oku(yol)
        except IOError as hata:
            messagebox.showerror("Hata", str(hata))
            return

        if self.cap is not None:
            self.cap.release()
        self.cap = cv2.VideoCapture(yol)
        okundu, kare = self.cap.read()
        if not okundu:
            messagebox.showerror("Hata", "Videodan kare okunamadı.")
            self.cap = None
            return

        self.video_yolu = yol
        self.bilgi = bilgi
        self.ilk_kare = kare
        self.frame_no = 0
        self.bbox = None
        self.oturum = None
        self.rota = []
        self.islenmis_video_hazir = False

        self.video_bilgi_metni.set(
            f"Dosya: {os.path.basename(yol)}\n"
            f"Çözünürlük: {bilgi['genislik']} x {bilgi['yukseklik']}\n"
            f"FPS: {bilgi['fps']:.2f}\n"
            f"Süre: {bilgi['sure_s']:.2f} s\n"
            f"Kare sayısı: {bilgi['kare_sayisi']}")
        self._bilgileri_sifirla()
        self._kareyi_goster(kare)
        self.durum_metni.set("Video açıldı. 'ROI Seç' ile takip edilecek hedefi işaretleyin.")
        self._butonlari_guncelle()

    # ------------------------------------------------------------------
    # ROI seçimi (tuval üzerinde fare ile sürükleyerek)
    # ------------------------------------------------------------------

    def roi_secimini_baslat(self):
        """ROI seçim modunu açar; kullanıcı ilk kare üzerinde kutu çizer."""
        self._ilk_kareye_don()
        self.roi_modu = True
        self.tuval.config(cursor="crosshair")
        self.durum_metni.set("ROI seçimi: fareyi basılı tutup hedefin çevresine bir kutu çizin.")

    def _ilk_kareye_don(self):
        """Videoyu başa sarar ve ilk kareyi gösterir."""
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        self.cap.read()            # ilk kareyi tekrar oku (sıradaki kare 1 olsun)
        self.frame_no = 0
        self._kareyi_goster(self.ilk_kare)

    def _fare_basildi(self, olay):
        if self.roi_modu:
            self.roi_baslangic = (olay.x, olay.y)

    def _fare_suruklendi(self, olay):
        """Sürükleme sırasında geçici seçim kutusunu çizer."""
        if self.roi_modu and self.roi_baslangic is not None:
            self.tuval.delete("roi")
            self.tuval.create_rectangle(self.roi_baslangic[0], self.roi_baslangic[1],
                                        olay.x, olay.y, outline="yellow", width=2, tags="roi")

    def _fare_birakildi(self, olay):
        """Sürükleme bitince tuval koordinatlarını video koordinatına çevirir."""
        if not self.roi_modu or self.roi_baslangic is None:
            return

        x0, y0 = self._tuvalden_videoya(*self.roi_baslangic)
        x1, y1 = self._tuvalden_videoya(olay.x, olay.y)
        self.roi_baslangic = None

        x, y = min(x0, x1), min(y0, y1)
        w, h = abs(x1 - x0), abs(y1 - y0)
        if w < 5 or h < 5:
            self.durum_metni.set("Seçilen kutu çok küçük. Lütfen tekrar çizin.")
            self.tuval.delete("roi")
            return

        self.roi_modu = False
        self.tuval.config(cursor="")
        self.roi_ayarla((x, y, w, h))

    def _tuvalden_videoya(self, tx, ty):
        """Tuval üzerindeki bir noktayı videonun piksel koordinatına çevirir."""
        x = int((tx - self.kayma_x) / self.olcek)
        y = int((ty - self.kayma_y) / self.olcek)
        # Nokta görüntünün dışına taşmasın
        x = min(max(x, 0), self.bilgi["genislik"])
        y = min(max(y, 0), self.bilgi["yukseklik"])
        return x, y

    def roi_ayarla(self, bbox):
        """Seçilen ROI'yi kaydeder ve ilk kare üzerinde gösterir."""
        self.bbox = tuple(int(deger) for deger in bbox)
        x, y, w, h = self.bbox
        kare = self.ilk_kare.copy()
        cv2.rectangle(kare, (x, y), (x + w, y + h), rapor.SARI, 2)
        self._kareyi_goster(kare)
        self.durum_metni.set(f"ROI seçildi: x={x}, y={y}, genişlik={w}, yükseklik={h}. "
                             "'Takibi Başlat' ile devam edin.")
        self._butonlari_guncelle()

    # ------------------------------------------------------------------
    # Takip
    # ------------------------------------------------------------------

    def takibi_baslat(self):
        """Takibi ilk kareden, seçilen ROI ile başlatır."""
        self._ilk_kareye_don()

        self.oturum = TakipOturumu(self.bilgi["fps"], self.tracker_secimi.get(),
                                   self.kalman_secimi.get(), self.filtre_secimi.get())
        kayit = self.oturum.baslat(self.ilk_kare, self.bbox, 0)
        self.rota = []

        # İşlenmiş kareler geçici video dosyasına yazılır
        self.yazici = rapor.video_yazici_olustur(GECICI_VIDEO, self.bilgi["fps"],
                                                 self.bilgi["genislik"], self.bilgi["yukseklik"])
        self.islenmis_video_hazir = False

        self._kareyi_isle_ve_goster(self.ilk_kare.copy(), kayit)
        self.calisiyor = True
        self.durum_metni.set(f"Takip sürüyor ({self.oturum.tracker_adi}, ön işleme: "
                             f"{on_isleme.FILTRE_ACIKLAMALARI[self.oturum.on_isleme_filtresi]})...")
        self._butonlari_guncelle()
        self.kok.after(1, self._dongu)

    def _dongu(self):
        """Tek bir kareyi işler ve bir sonraki kare için kendini yeniden zamanlar.

        Bu fonksiyon after() ile çağrıldığı için her kareden sonra kontrol
        Tkinter'e geri döner; böylece pencere donmaz, butonlar çalışmaya devam eder.
        """
        if not self.calisiyor:
            return

        baslangic = time.perf_counter()

        okundu, kare = self.cap.read()
        if not okundu:
            self._takibi_bitir("Video sona erdi.")
            return

        self.frame_no += 1
        kayit = self.oturum.adim(kare, self.frame_no)
        self._kareyi_isle_ve_goster(kare, kayit)

        # Videonun kendi hızında oynaması için kalan süre kadar bekle
        gecen_ms = (time.perf_counter() - baslangic) * 1000
        bekleme = max(1, int(1000 / self.bilgi["fps"] - gecen_ms))
        self.kok.after(bekleme, self._dongu)

    def _kareyi_isle_ve_goster(self, kare, kayit):
        """Kareye takip bilgilerini çizer, videoya yazar, ekranda ve panelde gösterir."""
        self.rota.append((kayit["cx"], kayit["cy"]) if kayit["status"] == "OK" else None)
        # Çizim özgün kare üzerine yapılır; tracker filtreli kareyi kullanmıştır
        rapor.kareye_ciz(kare, kayit, self.rota, self.bilgi["kare_sayisi"],
                         self.oturum.tahmin_merkezi, self.oturum.on_isleme_filtresi)
        if self.yazici is not None:
            self.yazici.write(kare)
        self._kareyi_goster(kare)
        self._bilgileri_guncelle(kayit)

    def takibi_durdur(self):
        """Kullanıcı isteğiyle takibi sonlandırır."""
        if self.calisiyor:
            self._takibi_bitir("Takip kullanıcı tarafından durduruldu.")

    def _takibi_bitir(self, mesaj):
        """Takibi sonlandırır; videoyu kapatır ve grafikleri ciktilar/ klasörüne kaydeder."""
        self.calisiyor = False

        if self.yazici is not None:
            self.yazici.release()
            self.yazici = None
            self.islenmis_video_hazir = True

        # Rota ve hız grafiklerini otomatik kaydet
        on_ek = os.path.join(CIKTI_KLASORU, self._cikti_adi())
        tablo = self.oturum.tablo()
        rapor.rota_grafigi(tablo, on_ek + "_rota.png", self.ilk_kare)
        rapor.hiz_grafigi(tablo, on_ek + "_hiz.png")

        self.durum_metni.set(f"{mesaj} Grafikler kaydedildi: {on_ek}_rota.png, {on_ek}_hiz.png")
        self._butonlari_guncelle()

    def _cikti_adi(self):
        """Çıktı dosyaları için ön ek üretir, örn. "S1_normal_01_CSRT"."""
        video_adi = os.path.splitext(os.path.basename(self.video_yolu))[0]
        ad = f"{video_adi}_{self.oturum.tracker_adi}"
        if self.oturum.kalman_acik:
            ad += "_kalman"
        if self.oturum.on_isleme_filtresi != "yok":
            ad += "_" + self.oturum.on_isleme_filtresi
        return ad

    # ------------------------------------------------------------------
    # Kaydetme butonları
    # ------------------------------------------------------------------

    def csv_kaydet(self, yol=None):
        """Takip kayıtlarını (ve olay listesini) CSV olarak kaydeder."""
        if yol is None:
            yol = filedialog.asksaveasfilename(
                title="CSV dosyasını kaydet", defaultextension=".csv",
                initialdir=CIKTI_KLASORU, initialfile=self._cikti_adi() + ".csv",
                filetypes=[("CSV dosyası", "*.csv")])
        if not yol:
            return

        olay_yolu = os.path.splitext(yol)[0] + "_olaylar.csv"
        rapor.csv_kaydet(self.oturum.kayitlar, yol)
        rapor.olaylari_kaydet(self.oturum.tum_olaylar(), olay_yolu)
        self.durum_metni.set(f"CSV kaydedildi: {yol} (olaylar: {os.path.basename(olay_yolu)})")

    def islenmis_videoyu_kaydet(self, yol=None):
        """Üzerine çizim yapılmış videoyu kullanıcının seçtiği yere kaydeder."""
        if yol is None:
            yol = filedialog.asksaveasfilename(
                title="İşlenmiş videoyu kaydet", defaultextension=".mp4",
                initialdir=CIKTI_KLASORU, initialfile=self._cikti_adi() + ".mp4",
                filetypes=[("MP4 video", "*.mp4")])
        if not yol:
            return

        shutil.copyfile(GECICI_VIDEO, yol)
        self.durum_metni.set(f"İşlenmiş video kaydedildi: {yol}")

    # ------------------------------------------------------------------
    # Görüntüleme yardımcıları
    # ------------------------------------------------------------------

    def _kareyi_goster(self, kare):
        """BGR kareyi tuvale sığacak şekilde küçültüp ortalayarak çizer."""
        yukseklik, genislik = kare.shape[:2]
        self.olcek = min(TUVAL_GENISLIK / genislik, TUVAL_YUKSEKLIK / yukseklik)
        yeni_g = int(genislik * self.olcek)
        yeni_y = int(yukseklik * self.olcek)
        self.kayma_x = (TUVAL_GENISLIK - yeni_g) // 2
        self.kayma_y = (TUVAL_YUKSEKLIK - yeni_y) // 2

        kucuk = cv2.resize(kare, (yeni_g, yeni_y), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(kucuk, cv2.COLOR_BGR2RGB)
        self.tuval_resmi = ImageTk.PhotoImage(Image.fromarray(rgb))

        self.tuval.delete("all")
        self.tuval.create_image(self.kayma_x, self.kayma_y, anchor="nw", image=self.tuval_resmi)

    def _bilgileri_guncelle(self, kayit):
        """Sağ paneldeki anlık bilgileri ve ilerleme çubuğunu günceller."""
        toplam = self.bilgi["kare_sayisi"]
        self.kare_metni.set(f"{kayit['frame'] + 1} / {toplam}")
        self.zaman_metni.set(f"{kayit['time_s']:.2f} s")

        if kayit["status"] == "OK":
            self.merkez_metni.set(f"({kayit['cx']:.1f}, {kayit['cy']:.1f})")
            self.durum_etiketi.config(text="Takip başarılı", fg="green")
        else:
            self.merkez_metni.set("-")
            self.durum_etiketi.config(text="Takip kaybedildi", fg="red")

        if kayit["speed_px_s"] is None:
            self.hiz_metni.set("-")
        else:
            self.hiz_metni.set(f"{kayit['speed_px_s']:.1f}")

        self.ilerleme["value"] = 100 * (kayit["frame"] + 1) / max(toplam, 1)

    def _bilgileri_sifirla(self):
        """Yeni video açıldığında paneli başlangıç durumuna getirir."""
        self.kare_metni.set(f"1 / {self.bilgi['kare_sayisi']}")
        self.zaman_metni.set("0.00 s")
        self.merkez_metni.set("-")
        self.hiz_metni.set("-")
        self.durum_etiketi.config(text="-", fg="black")
        self.ilerleme["value"] = 0

    # ------------------------------------------------------------------
    # Çalıştırma / kapatma
    # ------------------------------------------------------------------

    def calistir(self):
        """Arayüz ana döngüsünü (mainloop) başlatır."""
        self.kok.mainloop()

    def kapat(self):
        """Pencere kapatılırken açık dosyaları serbest bırakır."""
        self.calisiyor = False
        if self.yazici is not None:
            self.yazici.release()
        if self.cap is not None:
            self.cap.release()
        self.kok.destroy()


if __name__ == "__main__":
    TakipArayuzu().calistir()
