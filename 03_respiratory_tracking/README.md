# Tugas 3: Respiratory Tracking dari Gerak Bahu

Muhammad Fadhilah Akbar · 123140003 · IF25-40305 Sistem Teknologi Multimedia

Aplikasi webcam yang melacak gerak naik-turun bahu, mengubahnya menjadi sinyal
napas, lalu menghitung laju napas dalam napas per menit. Dua metode tracking
disediakan dan bisa dibandingkan langsung: **A klasik** (Lucas-Kanade, tanpa
model) dan **B pose** (MediaPipe Pose Landmarker).

| | |
|---|---|
| URL aplikasi | **https://123140003-muhammadfadhilahakbar.github.io/stm-if25-40305-123140003/03_respiratory_tracking/** |
| Jalan lokal | klik dua kali `jalankan-lokal.bat` → `http://localhost:8765/` |
| Video demo | [Muhammad Fadhilah Akbar - 123140003](https://drive.google.com/file/d/1OKCgL8c4VtusRv6yMrEUkvfqou5Tsatw/view?usp=sharing) |

---

## 1. Cara pakai

1. Buka aplikasi, klik **Nyalakan kamera**, izinkan akses kamera.
2. Siapkan posisi (ini menentukan hasil, lihat bagian 4.5):
   - duduk tegak, **tetap di depan kamera** selama pengukuran
   - jarak sekitar satu lengan, **kedua bahu terlihat penuh**
   - cahaya dari depan, jangan dari belakang (jendela di belakang membuat bahu gelap)
   - **jangan bergeser, jangan membungkuk, jangan memiringkan badan** selama 41 detik pengumpulan
3. Pilih metode:
   - **B · Pose**: langsung jalan, tidak perlu klik apa pun.
   - **A · Klasik**: klik **bahu kiri** lalu **bahu kanan** pada gambar kamera.
4. Tunggu **±40 detik** tanpa mengubah posisi. Status berubah dari *mengumpulkan data*
   menjadi *siap*, bilah progres menunjukkan aplikasi sedang bekerja. Kalau Paduka
   bergerak saat tahap ini, data yang terkumpul ikut tercemar dan angkanya meleset.
5. Setelah angka muncul, ia diperbarui tiap 0,5 detik tanpa menunggu lagi.

**Privasi:** seluruh pemrosesan terjadi di browser. Tidak ada frame yang dikirim
ke server, disimpan, atau diunggah.

---

## 2. Rancangan Pipeline

Bagian ini menjelaskan perjalanan sinyal dari kamera sampai menjadi angka napas
per menit. Isinya tiga hal: alur tiap langkah, alasan langkah itu dipakai, dan
apa yang terjadi kalau langkah itu dibuang. Semua angka di sini sama dengan yang
dipakai kode di folder `js/`.

### 2.1 Alur tujuh tahap

```
 1. KAMERA
    640x480, ambil gambar tiap frame, catat waktunya dengan performance.now()
                    |
 2. LACAK BAHU
    Metode A: klik bahu kiri lalu kanan, 15 titik (grid 5x3) dilacak Lucas-Kanade
    Metode B: MediaPipe Pose, ambil landmark 11 (bahu kiri) dan 12 (bahu kanan)
                    |
 3. JADIKAN SATU ANGKA
    y(t) = -posisi_vertikal / lebar_bahu
                    |
 4. BUFFER 41 detik
    ada celah lebih dari 1 detik? buang data SEBELUM celah, sisakan sesudahnya
                    |
 5. SERAGAMKAN 25 Hz
    interpolasi memakai cap waktu asli (bukan nomor frame)
                    |
 6. BAND-PASS 0,10 sampai 0,70 Hz, orde 4, zero-phase
                    |
 7. ESTIMASI
    buang margin 8 detik awal dan 8 detik akhir, ambil window 25 detik di tengah
    lalu deteksi puncak, RPM = 60 / median(jarak antar puncak)
```

### 2.2 Kenapa posisi bahu dibagi lebar bahu

Rumusnya:

$$y=\frac{-\text{posisi vertikal bahu}}{\text{lebar bahu}}$$

Tujuannya supaya besar gerakan tidak bergantung pada ukuran tubuh atau jarak
orang ke kamera. Contohnya, orang A bahunya bergerak 5 piksel dengan lebar bahu
100 piksel, sedangkan orang B bergerak 10 piksel dengan lebar bahu 200 piksel.
Kalau dilihat dari pikselnya saja, gerakan B terlihat dua kali lebih besar.
Padahal kalau dibandingkan dengan ukuran bahu masing masing, gerakan mereka
sebenarnya sama:

$$\frac{5}{100}=\frac{10}{200}=0{,}05$$

**Kenapa ini tidak menaikkan akurasi RPM?** Karena RPM dihitung dari waktu
antar puncak, bukan dari besar kecilnya gerakan. Membagi sinyal dengan angka
tetap (angka yang tidak berubah ubah) hanya mengubah skalanya. Waktu terjadinya
puncak tidak ikut bergeser. Jadi normalisasi membuat ukuran sinyal konsisten
antar pengguna, tetapi tidak otomatis membuat frekuensi lebih tepat.

Hal ini juga terlihat pada tabel ablasi di bagian 5.2. Tanpa normalisasi, MAE
(galat rata rata) tetap 0,13. Artinya untuk perhitungan RPM, langkah ini tidak
memberi perubahan. Langkah ini tetap dipakai karena membuat ambang deteksi tidak
bergantung pada jarak orang ke kamera.

### 2.3 Kenapa cutoff bawah 0,10 Hz, bukan 0,05 Hz

Band-pass (penyaring yang meloloskan rentang frekuensi tertentu) membuang
gerakan yang terlalu lambat dan terlalu cepat. Cutoff bawah menentukan seberapa
lambat sebuah gerakan masih dianggap bagian dari napas.

| Cutoff bawah | Artinya |
|---|---|
| 0,05 Hz | 3 gerakan per menit |
| 0,10 Hz | 6 gerakan per menit |

Dengan 0,10 Hz, gerakan lambat seperti pergeseran postur lebih banyak dibuang.
Risikonya, orang yang bernapas sangat lambat (sekitar 4 sampai 5 napas per
menit) bisa ikut teredam atau terdistorsi.

**Pilihan ini bergantung pada rentang RPM yang ingin dideteksi.** Pada
penelitian ini 0,10 Hz dipilih karena target utamanya napas normal, dan karena
0,05 Hz menuntut margin yang jauh lebih panjang. Uji terpisah menunjukkan
0,05 Hz baru bersih pada margin 20 detik, sehingga angka pertama baru muncul
sekitar 46 detik. Itu terlalu lama kalau dipakai di depan kelas.

Konsekuensinya harus diakui: napas di bawah 6 RPM kurang terdeteksi. Hal ini
dicatat di bagian 6 (Keterbatasan).

### 2.4 Kenapa margin 8 detik, bukan 3 detik

Saat sinyal melewati filter, bagian awal dan bagian akhir data belum akurat.
Filter butuh sampel sebelum dan sesudah suatu titik untuk menghitung hasil yang
baik. Di ujung data, salah satu sisinya tidak ada. Karena itu tepi dibuang dan
yang dipakai hanya bagian tengah:

$$8 + 25 + 8 = 41 \text{ detik}$$

Margin 3 detik terlalu pendek, sebab sisa pengaruh tepi filter masih masuk ke
bagian yang dipakai menghitung RPM. Tetapi angka 8 detik bukan aturan umum
untuk filter Butterworth (jenis filter yang dipakai di sini). Angka itu berasal
dari pengujian konfigurasi ini sendiri.

Uji margin menunjukkan margin 4 sampai 6 detik memperbanyak kegagalan, yaitu
23 per 100 dan 21 per 100, dibanding 14 per 100 pada margin 8 detik.

Ringkas untuk dijelaskan: margin dipakai supaya perhitungan RPM hanya memakai
bagian sinyal yang sudah stabil setelah proses penyaringan.

### 2.5 Kenapa median, bukan rata rata

Yang dihitung adalah jarak waktu antar puncak. Tiap jarak itu mewakili satu
siklus napas. Contoh jarak yang terukur: 2,8 lalu 3,0 lalu 3,1 lalu 3,0 lalu
7,0 detik. Angka 7 detik muncul karena satu puncak gagal terdeteksi.

Kalau memakai rata rata: $(2{,}8+3+3{,}1+3+7)/5 = 3{,}78$ detik, sehingga
hasilnya **15,9 RPM**.
Kalau memakai median (nilai tengah setelah diurutkan): **3** detik, sehingga
hasilnya **20 RPM**.

Nilai sebenarnya 20 RPM. Jadi rata rata meleset 4 RPM hanya karena satu puncak
hilang, sedangkan median tetap tepat.

**Median bukan solusi untuk semua masalah.** Kalau banyak puncak hilang atau
muncul puncak palsu, median juga bisa salah. Karena itu kualitas sinyal tetap
perlu diperiksa. Aplikasi menolak menghitung kalau puncak yang ditemukan kurang
dari 3.

### 2.6 Kenapa Metode A memakai klik manual, bukan kotak wajah

Yang diamati adalah gerakan bahu, bukan wajah. Kalau memakai kotak wajah, hasil
deteksi wajah harus diterjemahkan dulu menjadi perkiraan letak bahu. Letak bahu
berbeda beda tergantung postur, ukuran tubuh, jarak kamera, dan posisi kepala.
Dengan memilih langsung, area yang diamati menjadi jelas.

Setelah dua klik, Lucas-Kanade (algoritma pelacak titik, mencari titik yang sama
di frame berikutnya) melacak 15 titik dalam susunan grid 5 kali 3 di dalam area
tersebut, dari frame ke frame.

| Kelebihan | Kekurangan |
|---|---|
| area yang dilacak pasti, sesuai kehendak pengguna | perlu satu langkah tambahan di awal |
| tidak bergantung pada keberhasilan deteksi wajah | penempatan titik bisa berbeda antar pengguna |
| bisa menyesuaikan postur | kalau titik awal meleset, pelacakan terganggu |

Kalau ditanya "kenapa tidak otomatis?", jawaban yang jujur bukan bahwa otomatis
itu buruk. Manual dipilih sebagai cara yang lebih sederhana dan lebih terkontrol
untuk menentukan area bahu, sehingga penelitian bisa menilai pelacakan gerakan
bahu tanpa bergantung pada berhasil atau gagalnya deteksi objek lain. Perlu
dicatat juga bahwa Metode B memang sudah otomatis, jadi penelitian ini tetap
punya pembanding otomatis.

Satu catatan dari pengujian: ROI (area yang dilacak) otomatis dari kotak wajah
versi Haar tidak bisa diwujudkan pada `opencv.js` yang tersedia, karena modul
`objdetect` (bagian OpenCV yang berisi detektor) tidak ada di dua versi yang
diuji. Rinciannya ada di `tools/_hasil_uji_roi_otomatis.md`.

### 2.7 Kenapa dua metode ini yang dibandingkan

Keduanya mengukur hal yang sama, yaitu gerakan bahu. Yang berbeda adalah cara
menentukan titik yang dilacak.

| | Metode A (Lucas-Kanade) | Metode B (MediaPipe) |
|---|---|---|
| Titik ditentukan oleh | pengguna, lewat dua klik | model pose |
| Cara kerja | mencari kembali titik yang sama di frame berikutnya | memperkirakan letak landmark tubuh tiap frame |
| Butuh model | tidak | ya |
| Sering gagal karena | titik hilang saat gambar berubah | landmark salah saat tubuh sulit dideteksi |

Perbedaan cara kerja inilah yang membuat perbandingan jadi bermakna. Keduanya
bisa gagal, tetapi penyebabnya berbeda.

### 2.8 Bila satu langkah dihilangkan

Angka berikut berasal dari simulasi yang kebenarannya sudah diketahui
(lihat `tools/_uji_ablasi.py`). Angka ini bukan jaminan performa pada manusia.

| Langkah dihilangkan | Hasil pengujian | Penjelasan sederhana |
|---|---|---|
| Band-pass | **120 dari 120 gagal** | tanpa penyaringan, gangguan membuat deteksi napas gagal total |
| Hanya high-pass (tanpa batas atas) | MAE 0,13 menjadi **25,08** | gerakan cepat masih lolos dan menciptakan puncak palsu |
| Zero-phase (dibuat satu arah) | MAE 0,13 menjadi **0,26** | filter satu arah menggeser waktu, puncak ikut bergeser |
| Margin tepi | MAE 0,13 menjadi 0,15 | bagian tepi yang belum stabil ikut dipakai |
| Ambang prominence | MAE 0,13 menjadi 0,14 | puncak kecil yang tidak berarti lebih mudah terdeteksi |
| Normalisasi lebar bahu | MAE **tetap 0,13** | perubahan skala tidak mengubah waktu antar puncak |
| Median diganti rata rata | 0,42 menjadi **3,06** saat 1 puncak hilang | satu jarak yang menyimpang sangat memengaruhi rata rata |

### 2.9 Pertanyaan yang mungkin muncul

**Kenapa 25 Hz?** Gerakan napas jauh lebih lambat daripada gerakan pada video
biasa. 25 sampel per detik sudah cukup untuk mengamati perubahan sinyal napas,
sekaligus tidak membebani pemrosesan. Uji menunjukkan FPS 20 sampai 21
(MediaPipe) maupun 35 yang tidak stabil memberi hasil sama baiknya, dengan
selisih MAE 0,02 RPM, karena cap waktu tetap dipakai. Lihat bagian 4.6.

**Kenapa memakai cap waktu, bukan nomor frame?** Frame kamera tidak datang
dengan jarak waktu yang benar benar sama. Cap waktu membuat perhitungan memakai
waktu sebenarnya.

**Kenapa perlu resampling (penyeragaman jarak waktu)?** Supaya jarak waktu antar
data seragam. Filter digital dan perhitungan frekuensi lebih tepat kalau interval
sampelnya teratur.

**Kenapa celah di atas 1 detik membuat data sebelum celah dibuang?** Selama titik
tidak terlacak, posisi bahu yang sebenarnya tidak diketahui. Kalau data sebelum
dan sesudah celah langsung disambung, perubahan posisi selama jeda bisa dianggap
sebagai gerakan napas. Setelah celah, sistem mengumpulkan buffer baru sebelum
kembali memberi angka yang sah.

**Kenapa zero-phase?** Supaya penyaringan tidak menggeser waktu terjadinya
puncak. Karena RPM dihitung dari waktu antar puncak, pergeseran waktu langsung
memengaruhi hasil.

**Kenapa window 25 detik?** Window (jendela data) yang lebih panjang memberi
lebih banyak siklus napas sehingga hasilnya lebih stabil, tetapi respons
terhadap perubahan napas jadi lebih lambat. 25 detik adalah jalan tengahnya. Uji
pada bagian 4.7 menunjukkan window 15 dan 20 detik gagal untuk napas lambat.

**Kenapa angka pertama butuh sekitar 40 detik?** Karena buffer 41 detik harus
terisi lebih dulu (margin 8 ditambah window 25 ditambah margin 8). Selama
menunggu, aplikasi menampilkan status dan bilah progres, dan tidak menampilkan
angka yang belum sah.

### 2.10 Tiga hal yang dipastikan sebelum baseline dikunci

1. **Buffer 41 detik** benar benar 8 ditambah 25 ditambah 8, dan margin diuji
   memakai filter yang sama dengan implementasi (`js/filter.js`, koefisiennya
   dari `scipy.signal.butter(4, [0.10, 0.70], fs=25, output='sos')`).
2. **Rumus RPM** yang dipakai adalah $RPM = 60 / \mathrm{median}(\Delta t)$
   dengan $\Delta t$ (jarak waktu antar puncak) dalam detik. Bukan rata rata
   jarak, dan bukan median dari RPM tiap jarak. Ini terlihat di
   `js/analysis.js` baris 261 dan diperiksa ulang oleh `tools/uji_analysis.mjs`.
3. **Estimasi awal tidak ditampilkan.** Saat ini aplikasi hanya menampilkan
   status dan bilah progres selama pengumpulan data. Fitur perkiraan awal sudah
   diukur galatnya (window 36 detik memberi MAE 0,13 dan gagal 0 dari 140),
   tetapi belum dipasang karena menambah satu label yang harus dijelaskan.
   Kalau nanti dipasang, ia wajib diberi label "estimasi awal" dan tidak boleh
   disamakan dengan angka final.

---

## 3. Parameter penting

| Tahap | Nilai | Alasan ringkas |
|---|---|---|
| Sinyal | `y(t) = −posisi_vertikal_bahu / lebar_bahu` | agar tidak berubah saat menjauh/mendekat |
| Sampling | 25 Hz, cap waktu asli | webcam tidak pernah seragam |
| Filter | Butterworth band-pass orde 4, 0,10–0,70 Hz | bawah: buang drift; atas: buang getaran |
| Zero-phase | `filtfilt` (maju-mundur) | puncak tidak bergeser |
| Buffer | 41 detik (disimpan 46) | 8 + 25 + 8 |
| Margin tepi | 8 detik tiap sisi | tepi hasil filter tidak sahih |
| Window analisis | 25 detik | tempat puncak dihitung |
| Jarak puncak minimum | 1,2 detik | 42 RPM masih terhitung |
| Ambang prominensi | 0,35 × simpangan baku window | adaptif, bukan angka piksel tetap |
| Minimal puncak | 3 (2 interval) | 1 interval terlalu rapuh |
| Estimasi | RPM = 60 / **median** interval | tahan puncak hilang/ganda |
| Celah tracking | > 1 detik → data sebelum celah dibuang | menghindari interpolasi palsu |

---

## 4. Hasil uji mandiri

Diukur dengan menghitung napas sendiri selama 1 menit sambil aplikasi berjalan.
Hitungan dimulai **setelah** status berubah menjadi *siap*, dan angka aplikasi
dibaca pada menit yang sama.

### 4.1 Hasil per pengukuran

| No | Metode | Hitungan manual | Angka aplikasi | Selisih | Galat |
|---|---|---|---|---|---|
| 1 | B · Pose | 15 | 12,8 | -2,2 | 2,2 |
| 2 | B · Pose | 16 | 13,6 | -2,4 | 2,4 |
| 3 | B · Pose | 25 (cepat) | 22,3 | -2,7 | 2,7 |
| 4 | A · Klasik | 14 | 9,3 | -4,7 | 4,7 |
| 5 | A · Klasik | 15 | 12,4 | -2,6 | 2,6 |
| 6 | A · Klasik | 26 (cepat) | 29,1 | +3,1 | 3,1 |

### 4.2 Ringkasan galat

| Ukuran | B · Pose | A · Klasik |
|---|---|---|
| **Galat rata rata (MAE)** | **2,43** napas/menit | **3,47** napas/menit |
| Galat terbesar | 2,7 | 4,7 |
| Galat relatif | 10,8% sampai 15,0% | 11,9% sampai 33,6% |
| Arah galat | selalu **kurang** (bias -2,43) | campur (-4,7 lalu -2,6 lalu +3,1) |

**Metode B lebih baik** pada uji ini, baik dari galat rata rata (2,43 melawan
3,47) maupun dari kestabilan arah galat.

### 4.3 Yang harus diakui dari hasil ini

Bagian ini sengaja ditulis apa adanya, karena hasilnya tidak sebaik yang
diharapkan.

1. **Kedua metode cenderung membaca lebih rendah daripada hitungan manual**,
   terutama Metode B yang selalu kurang 2,2 sampai 2,7 sepanjang tiga
   pengukuran. Arah galat yang selalu sama (bias) menunjukkan ada penyebab
   sistematis, bukan salah acak.

2. **Dugaan penyebab bias pada Metode B.** MediaPipe berjalan sekitar 20 sampai
   21 fps, sedangkan Metode A 30 sampai 40 fps. Pada napas cepat, window 25
   detik hanya memuat sekitar 8 sampai 10 puncak. Bila satu puncak di awal
   window tidak terdeteksi, median jarak antar puncak menjadi lebih panjang dan
   RPM terbaca lebih rendah. Ini **dugaan**, belum diuji tersendiri, dan
   diajukan sebagai kemungkinan yang perlu diperiksa.

3. **Metode A lebih tidak terduga arahnya.** Pada napas 26 per menit ia justru
   membaca lebih tinggi (29,1), sedangkan pada dua pengukuran lain lebih
   rendah. Galat terbesarnya 4,7 napas/menit (33,6%), hampir dua kali galat
   terbesar Metode B.

4. **Metode A jauh lebih sensitif terhadap perubahan kecil** daripada Metode B.
   Pelacakan titik pada Metode A bergantung pada tekstur di sekitar titik, dan
   amplitudo napas hanya sekitar 2 piksel. Karena itu geseran badan sedikit,
   kerutan baju, atau bayangan yang bergeser bisa sebanding dengan sinyal napas
   itu sendiri. Pada Metode B, selama bahu masih terbaca model, hasilnya tidak
   berubah oleh tekstur permukaan.

5. **Semua hasil tampaknya ikut dipengaruhi cara pengambilan data**, bukan hanya
   oleh algoritma. Karena satu buffer berisi 41 detik sekaligus, satu gerakan
   kecil di tengah pengumpulan akan memengaruhi seluruh 25 detik yang dianalisis.
   Saran cara mengambil data ada di bagian 4.5d.

6. **Ini bukan hasil yang bisa disebut akurat.** Galat 2,4 sampai 3,5
   napas/menit berarti aplikasi masih memberi gambaran kasar, bukan angka yang
   layak dipakai untuk penilaian medis.

### 4.4 Batasan klaim

| Klaim | Boleh dikatakan? |
|---|---|
| Aplikasi bisa mengukur laju napas | **ya**, angkanya bergerak sesuai tempo napas |
| Metode B lebih baik daripada Metode A | **ya, pada 3 pengukuran ini** |
| Galat kedua metode sekitar 2,4 dan 3,5 napas/menit | **ya**, dengan catatan sampel kecil |
| Aplikasi akurat | **tidak**, sampel hanya 3 dan galatnya masih besar |
| Metode B sudah tervalidasi | **tidak**, belum diuji pada orang lain atau kondisi cahaya lain |
| Metode B lebih stabil daripada Metode A | **ya**, terlihat dari arah galat dan reaksi terhadap perubahan kecil |
| Metode A tahan terhadap gerakan kecil | **tidak**, justru paling sensitif |
| Hasil sama bila diulang dengan posisi berbeda | **tidak**, cara pengambilan data sangat menentukan |
| Bisa dipakai untuk keperluan medis | **tidak**, ini aplikasi tugas kuliah |

Catatan sampel: 3 pengukuran per metode, satu orang, satu kamera, satu ruangan.
Angka ini cukup untuk membandingkan dua metode secara kasar, tetapi **tidak
cukup** untuk menyimpulkan akurasi alat.

### 4.5 Kestabilan metode dan pengaruh cara pengambilan data

Dua hal ini muncul saat pengujian dan penting dicatat, karena memengaruhi
hasil lebih besar daripada perbedaan parameter filter.

#### a. Metode B lebih stabil, Metode A sangat sensitif

| Yang diamati | B · Pose | A · Klasik |
|---|---|---|
| Angka saat didiamkan | bergerak halus, sedikit | sering meloncat |
| Reaksi terhadap perubahan kecil (geser sedikit, miring, cahaya berubah) | kecil | **besar** |
| Arah galat | selalu kurang (konsisten) | berubah arah |
| fps saat diuji | 20 sampai 21 | 30 sampai 40, tidak stabil |

Metode A melacak 15 titik dengan Lucas-Kanade. Bila tekstur di sekitar titik
berubah sedikit saja (bayangan bergeser, baju berkerut, badan miring), titik
bisa meleset beberapa piksel. Kesalahan sekecil itu langsung terlihat pada
sinyal, karena amplitudo napas hanya sekitar 2 piksel. Jadi pada Metode A,
**gangguan kecil bisa sebanding atau lebih besar daripada sinyal napasnya.**

Metode B tidak melacak titik, tetapi membaca letak landmark tubuh dari model.
Selama bahu masih terbaca, hasilnya tidak berubah karena tekstur permukaan.
Itu sebabnya B lebih stabil, meskipun fps-nya lebih rendah.

Kesimpulan praktis: **Metode B lebih cocok dipakai untuk pengukuran**, sedangkan
Metode A lebih cocok untuk menunjukkan cara kerja pelacakan klasik.

#### b. Cara pengambilan data sangat menentukan hasil

Dari 6 pengukuran, yang paling berpengaruh bukan pilihan filter, melainkan
bagaimana data diambil. Tiga hal yang paling terasa:

| Faktor | Akibat bila dilanggar |
|---|---|
| Badan bergeser atau membungkuk saat 41 detik pengumpulan | sinyal tercampur gerakan badan, angka bisa meleset beberapa napas |
| Jarak ke kamera berubah | lebar bahu berubah, sinyal ikut berubah |
| Cahaya berubah (jendela, lampu, bayangan) | Metode A kehilangan titik, Metode B bisa gagal membaca landmark |

Karena buffer berisi 41 detik data sekaligus, **satu gerakan kecil di tengah
pengumpulan akan memengaruhi seluruh 25 detik yang dianalisis**, bukan hanya
sesaat. Inilah sebabnya hasil uji bisa berbeda cukup jauh antar percobaan.

#### c. Kenapa titik Metode A hilang saat bergerak cepat

Ini terlihat langsung saat pengujian: pada Metode A, kalau badan digerakkan cepat,
banyak titik lacak hilang. Penyebabnya bisa ditunjuk di kode (`js/trackerA.js`):

| Ambang | Nilai | Arti |
|---|---|---|
| Level piramida | 3 | pergeseran yang bisa ditangani hanya sekitar 28 piksel per frame |
| Jendela LK | radius 7 piksel (15x15) | area pembanding di sekitar titik |
| Ambang tekstur `minEig` | 1e-4 | titik di area polos langsung ditolak |
| Ambang galat `maxErr` | 800 | titik dengan galat besar dibuang |
| Titik minimum | 3 dari 15 | di bawah ini dianggap gagal, alasan "titik lacak hilang" |

Mekanismenya seperti ini. Lucas-Kanade mencari titik yang **sama** di frame
berikutnya dengan membandingkan tekstur di sekitar titik. Kalau badan bergerak
cepat, ada dua hal yang terjadi sekaligus:

1. **Pergeseran melebihi jangkauan piramida.** Tiga level piramida menangani
   pergeseran sekitar 28 piksel per frame. Gerakan cepat melewati itu, sehingga
   titik keluar dari jangkauan pencarian.
2. **Tekstur di sekitar titik berubah.** Saat badan bergerak, bayangan ikut
   bergeser dan kerutan baju berubah. Tekstur yang tadinya cocok jadi tidak
   cocok lagi, sehingga galatnya melewati `maxErr` dan titik dibuang.

Karena hanya 3 dari 15 titik yang perlu bertahan, aplikasi tidak langsung
berhenti. Tetapi kalau gerakannya cukup cepat, titik yang bertahan kurang dari 3
dan status berubah menjadi "titik lacak hilang". Setelah itu grid disusun ulang
di area semula, dan buffer perlu diisi lagi.

Sebagai pembanding, Metode B tidak mengalami ini. Ia tidak mencari titik yang
sama, melainkan membaca letak landmark dari model, jadi gerakan cepat tidak
membuat titik hilang. Yang bisa terjadi adalah landmark-nya kurang yakin
(ambang keyakinan 0,5), dan itu hanya butuh satu frame untuk pulih.

**Yang terlihat saat pengujian:** ketika badan digerakkan cepat, **5 dari 15
titik hilang**, sehingga 10 titik masih bertahan. Angka itu masih jauh di atas
batas minimum 3, jadi aplikasi tetap menghitung dan hasilnya masih terpakai.
Meski begitu, hilangnya sepertiga titik menunjukkan bahwa gerakan cepat sudah
mulai mengganggu pelacakan. Bila gerakan berlanjut lebih cepat, titik yang
bertahan bisa turun di bawah 3 dan status berubah menjadi "titik lacak hilang".

**Kesimpulan untuk crosscheck:** hilangnya titik pada Metode A bukan bug,
melainkan batas dari cara kerja optical flow. Semakin cepat gerakan, semakin
besar pergeseran antar frame, dan semakin besar kemungkinan titik keluar dari
jangkauan pencarian.

#### d. Saran cara mengambil data

Supaya hasil bisa dibandingkan dan diulang:

1. **Tetap di depan kamera** selama proses berjalan, jangan menggeser kursi.
2. Duduk tegak, punggung bersandar, bahu rileks, kedua bahu terlihat penuh.
3. Jarak sekitar satu lengan. Kalau badan terasa sempit di layar, mundur sedikit.
4. Cahaya dari depan atau samping. Hindari jendela tepat di belakang badan.
5. **Jangan mengubah posisi selama 41 detik pertama** (tahap pengumpulan).
6. Mulai menghitung napas manual **setelah** status berubah menjadi siap.
7. Ulangi 3 kali untuk tempo yang sama, lalu ratakan. Sekali ukur tidak cukup,
   karena satu gerakan kecil bisa menggeser hasil.
8. Kalau angka terlihat jauh berbeda dari perkiraan, **ulangi pengukuran**
   daripada langsung menyimpulkan alatnya salah.

### 4.6 Pengaruh FPS

Saat diuji, Metode B berjalan sekitar **20–21 fps** dan Metode A sekitar
**30–40 fps dengan FPS tidak stabil**. Pertanyaannya: apakah itu merusak angka?

Diuji dengan simulasi yang memakai cap waktu asli lalu di-resample ke 25 Hz,
persis seperti aplikasi (`tools/_uji_fps.py`):

| Kasus | Sampel per buffer | MAE (RPM) | Gagal |
|---|---|---|---|
| Seragam 25 fps (acuan) | 1.151 | 0,11 | 0/140 |
| ~20 fps + jitter 15% (seperti MediaPipe) | 943 | 0,13 | 0/140 |
| ~21 fps + jitter 20% | 967 | 0,14 | 0/140 |
| ~35 fps tidak stabil (seperti klasik) | 1.650 | 0,11 | 0/140 |
| ~12 fps + jitter 15% (laptop lambat) | 552 | 0,15 | 0/140 |
| ~8 fps + jitter 20% (sangat lambat) | 368 | 0,16 | 0/140 |

**Kesimpulan:** FPS rendah dan FPS tidak stabil **tidak merusak angka**. Selisih
MAE antara 25 fps seragam dan 20 fps berjitter hanya **0,02 RPM**. Sebabnya,
aplikasi tidak memakai nomor frame sebagai waktu: ia menyimpan cap waktu tiap
sampel lalu menyeragamkannya. Yang akan merusak adalah bila nomor frame
dianggap sama dengan waktu.

Yang perlu dicatat: FPS tidak mempengaruhi **ketelitian**, tetapi mempengaruhi
**banyaknya sampel**. Pada 8 fps hanya ada 368 sampel untuk 46 detik, dan pada
napas cepat window 25 detik memuat sedikit puncak. Di situlah batasnya, bukan
pada ketelitian hitungannya.

### 4.7 Batas kemampuan yang terukur

Diuji pada sinyal dengan kebenaran yang diketahui (`tools/_uji_window_vs_app.py`):

| Window | Angka pertama | Gagal pada 6–7 RPM |
|---|---|---|
| 15 detik | ~31 detik | 100% gagal |
| 20 detik | ~36 detik | 7 RPM gagal total |
| **25 detik (dipakai)** | **~41 detik** | 6 RPM gagal 17/25 |
| 30 detik | ~46 detik | 0% gagal |

Untuk napas 12–20 RPM, semua pilihan window gagal 0/75. Jadi batas praktis
aplikasi ini adalah **7 RPM ke atas**; di bawah itu jumlah puncak dalam window
tidak cukup.

---

## 5. Bukti preprocessing & ablasi

### 5.1 Sebelum vs sesudah preprocessing

Sinyal 60 detik dengan kebenaran diketahui: napas 18/menit ber amplitudo **2 px**,
diberi drift badan **45 px** dan noise kamera. Ini kondisi realistis, bukan
sinyal bersih.

![Sebelum dan sesudah preprocessing](img/before-after.png)

| | SNR | Terbaca |
|---|---|---|
| Sebelum (mentah) | **−27,5 dB** | angka laju tidak bisa dipercaya |
| Sesudah (band-pass 0,10–0,70 Hz, zero-phase) | **+11,9 dB** | **18,07** napas/menit (acuan 18) |

Perbaikan **39,5 dB**. Amplitudo napas hanya 2 px, sementara drift 45 px. Jadi
sebelum preprocessing, napas **22 kali lebih kecil** daripada gangguan yang
menutupinya.

![Spektrum sebelum dan sesudah](img/spektrum.png)

Spektrum memperlihatkan alasannya: drift berada di sekitar 0,02 Hz, jauh di bawah
pita napas, sedangkan noise kamera tersebar sampai frekuensi tinggi. Band-pass
mempertahankan 0,10–0,70 Hz dan membuang keduanya.

### 5.2 Tabel ablasi

Setiap langkah dibuang satu per satu, lalu diukur akibatnya pada 120 pengukuran
(napas 8, 10, 12, 15, 20, 28 per menit × 20 undian). Kondisi sama dengan
aplikasi: buffer 46 detik, margin 8/8, window 25 detik.

![Ablasi pipeline](img/ablasi.png)

| Varian | MAE (napas/menit) | p90 | Gagal | Akibat |
|---|---|---|---|---|
| **Penuh (dipakai)** | **0,13** | 0,30 | 0/120 | tidak ada |
| Tanpa band-pass (detrend saja) | tidak terdefinisi | tidak terdefinisi | **120/120** | drift 45 px mendominasi; tidak satu pun berhasil |
| Hanya high-pass 0,10 Hz | **25,08** | 35,54 | 0/120 | noise frekuensi tinggi menciptakan puncak palsu |
| Tanpa zero-phase (kausal) | 0,26 | 0,50 | 0/120 | fasa bergeser; galat **dua kali** lipat |
| Tanpa margin tepi | 0,15 | 0,30 | 0/120 | tepi filter belum matang; galat naik sedikit |
| Tanpa normalisasi lebar bahu | 0,13 | 0,30 | 0/120 | **tidak berpengaruh pada RPM** (lihat catatan) |
| Tanpa ambang prominence | 0,14 | 0,30 | 0/120 | sedikit puncak palsu; pengaruhnya kecil di data ini |

**Catatan jujur:** dua varian tidak memberi harga besar pada data uji ini, dan
itu dilaporkan apa adanya.

- **Normalisasi lebar bahu tidak mengubah RPM.** RPM dihitung dari *jarak antar
  puncak*; membagi sinyal dengan angka tetap hanya menskala amplitudo, tidak
  menggeser posisi puncak. Normalisasi tetap dipakai karena membuat ambang
  menjadi tidak bergantung pada jarak orang ke kamera, bukan karena ia menaikkan
  ketelitian RPM.
- **Margin 8 detik hanya menaikkan MAE 0,13 → 0,15.** Pada uji terpisah dengan
  drift lebih besar, margin 4–6 detik jauh lebih buruk (gagal 23/100 vs 14/100),
  sehingga margin 8 detik tetap dipakai sebagai keamanan, bukan karena di sini
  terlihat mahal.

### 5.3 Median vs rata-rata

Diuji pada tingkat daftar puncak, karena di situlah keduanya berbeda: satu
puncak hilang, atau muncul puncak ganda (mis. tracker tersendat).

| Laju | Kondisi | Galat rata-rata | Galat median | Median lebih baik |
|---|---|---|---|---|
| 12/menit | satu puncak hilang | 3,06 | **0,42** | 2,64 |
| 12/menit | puncak ganda | 3,04 | **0,26** | 2,78 |
| 20/menit | satu puncak hilang | 2,86 | **0,14** | 2,72 |
| 20/menit | puncak ganda | 2,86 | **0,16** | 2,69 |

Satu puncak yang salah membuat rata-rata meleset hampir **3 napas/menit**,
sementara median tetap di bawah 0,5. Ini alasan memakai median.

---

## 6. Keterbatasan

| Keterbatasan | Sebab | Dampak |
|---|---|---|
| Angka pertama butuh ±40 detik | margin tepi filter 8+8 detik | tidak cocok untuk pengukuran sekejap |
| Napas sangat lambat (< 7 RPM) gagal | 25 detik hanya memuat 2–3 puncak | status "sinyal tidak cukup", bukan angka salah |
| Napas 6 RPM teredam | 0,10 Hz tepat di titik cutoff | amplitudo tersisa separuh, dicatat sadar |
| Gerakan badan lolos filter | spektrumnya menempati pita napas | angka bisa naik palsu |
| Penanda "kurang stabil" buta terhadap gerakan badan | gerakan badan menghasilkan angka stabil tapi salah | hanya penanda, bukan penjaga validitas |
| Metode A butuh dua klik | ROI manual | satu langkah tambahan bagi pengguna |
| FPS sangat rendah (< 12) | sampel sedikit | lebih sering status tidak cukup |
| Galat uji mandiri 2,4 (B) dan 3,5 (A) napas/menit | window 25 detik dan puncak yang bisa meleset | masih jauh dari cukup untuk dipakai sebagai alat ukur serius |
| Metode B selalu membaca lebih rendah (bias -2,43) | dugaan: puncak hilang di awal window saat fps rendah | angka perlu dikoreksi manual bila dipakai |
| Sampel hanya 3 pengukuran per metode, 1 orang, 1 kamera | waktu dan kesempatan terbatas | belum bisa disebut tervalidasi |
| Metode A sangat sensitif terhadap perubahan kecil | pelacakan titik bergantung tekstur; amplitudo napas hanya sekitar 2 px | geseran badan, kerutan baju, atau bayangan bisa merusak angka |
| Titik Metode A hilang saat bergerak cepat | jangkauan piramida hanya sekitar 28 px per frame, dan tekstur berubah | status "titik lacak hilang", buffer harus diisi ulang |
| Hasil sangat bergantung cara pengambilan data | buffer 41 detik sekaligus; satu gerakan memengaruhi seluruh window | angka bisa berbeda jauh antar percobaan walau orangnya sama |
| Belum diuji pada kondisi cahaya berbeda | pengujian hanya di satu ruangan | belum diketahui batas terang atau gelapnya |

Angka yang dilaporkan di sini berasal dari uji dengan kebenaran yang diketahui
dan dari satu sesi uji manusia. **Belum ada validasi terhadap alat medis atau
banyak subjek**, dan aplikasi ini bukan alat diagnosis.

---

## 7. Keputusan yang pernah diuji lalu ditolak

Bagian ini menunjukkan pilihan yang diambil bukan karena tidak tahu, melainkan
karena sudah diukur.

| Yang ditolak | Alasan (dengan angka) |
|---|---|
| Dua high-pass berurutan | HP 0,05 + HP 0,10 menghasilkan hampir sama dengan HP 0,10 saja; di pita napas bedanya hanya 0,02 sampai 0,26 dB |
| Detrend linear | salah bentuk untuk drift yang melengkung/berhenti |
| Moving average sebagai tahap wajib | band-pass sudah membuang jitter (MA-5 hanya −0,19 dB pada napas tercepat) |
| Window 15–20 detik | gagal pada napas lambat (tabel 4.7) |
| Margin 4–6 detik | memperkecil margin menaikkan gagal 14 → 21 → 23 per 100 |
| Cek kestabilan sebagai penjaga validitas | gerak badan 5 px: galat 2,85 RPM tapi perubahan antar-window hanya 0,29 → terlihat stabil padahal salah |
| Cek silang FFT sebagai penjaga | 4 dari 4 kasus tumpang tindih; resolusi FFT window 25 s sekitar 2,4 RPM/bin |
| ROI otomatis dari kotak wajah (Haar) | `CascadeClassifier` tidak ada di `opencv.js` CDN yang diuji (dua versi, 10 sampai 11 MB). Memakai `FaceDetector` MediaPipe akan mencemari perbandingan A vs B |

---

## 8. Struktur berkas

```
03_respiratory_tracking/
├── index.html              # halaman aplikasi
├── jalankan-lokal.bat      # klik dua kali: server lokal + browser
├── css/style.css
├── js/
│   ├── app.js              # perekat: kamera, tracker, tampilan (tanpa algoritma)
│   ├── trackerA.js         # Metode A: Lucas-Kanade piramidal, ROI manual
│   ├── trackerB.js         # Metode B: MediaPipe Pose, landmark 11 & 12
│   ├── analysis.js         # buffer, resample, deteksi puncak, estimasi RPM
│   └── filter.js           # Butterworth band-pass zero-phase (SOS)
├── img/                    # grafik bukti (ablasi, sebelum/sesudah, spektrum)
├── assets/                 # model & WASM MediaPipe (lokal, bukan CDN)
└── tools/                  # skrip uji & bukti angka
```

`app.js` sengaja tidak memuat logika filter maupun deteksi puncak, karena semua
algoritma ada di modul tersendiri, sehingga bisa diuji terpisah dari tampilan.

---

## 9. Bagian yang dibantu AI

Tugas memperbolehkan AI menulis kode, tetapi rancangan pipeline wajib milik
penulis. Karena itu pembagiannya perlu dinyatakan terus terang, termasuk bagian
yang dibantu AI dalam penyusunan kalimat.

| Bagian | Dikerjakan |
|---|---|
| Keputusan rancangan: titik yang dilacak, urutan langkah, pilihan parameter, menerima/menolak tiap opsi | **penulis**. Setiap angka di sini berasal dari keputusan penulis, bukan saran AI yang diterima begitu saja |
| Kalimat penjelasan tiap langkah di bagian 2 | **disusun bersama**: kerangka, draf awal, dan pemeriksaan angka oleh AI; **penulis** yang memutuskan isi, mengoreksi yang tidak sesuai, dan merangkai menjadi kalimat sendiri |
| Tabel ablasi dan angka pengujian di `tools/` | skrip dan pengukuran dijalankan dengan bantuan AI; hasilnya diperiksa dan dipakai penulis sebagai bukti |
| Penulisan kode JS (filter, tracker, analysis, UI) | dibantu AI |
| Uji mandiri dengan kamera dan napas sendiri | **penulis** |
| Koreksi terhadap draf AI | **penulis**. Beberapa klaim draf terbukti tidak sesuai kode dan dibatalkan, misalnya fitur "estimasi awal" yang belum dipasang |

Dengan kata lain: **AI membantu menyusun kalimat dan mengukur, penulis yang
menentukan isi dan bertanggung jawab atas kebenarannya.** Kalau ada pertanyaan
saat crosscheck, penjelasannya ada pada penulis, bukan pada AI.

Angka pada bagian 4 berasal dari pengukuran penulis sendiri. Angka pada bagian
4.6, 4.7, dan 5 berasal dari skrip di `tools/` yang bisa dijalankan ulang oleh
siapa pun untuk memeriksa kebenarannya.

---

## 10. Cara menjalankan ulang uji

```bash
cd 03_respiratory_tracking
py -3.10 tools/_uji_fps.py            # pengaruh FPS
py -3.10 tools/_uji_window_vs_app.py  # window vs kondisi aplikasi
node tools/uji_analysis.mjs           # rantai analisis vs baseline
node tools/uji_paritas.mjs            # JS vs Python pada sinyal identik
node tools/uji_gap.mjs                # perilaku saat pelacakan terputus
node tools/uji_overlay.mjs            # kotak ROI menutupi titik klik
node tools/uji_trackerA.mjs           # tracker klasik pada citra sintetis
py -3.10 tools/_uji_ablasi.py         # ablasi: harga membuang tiap langkah
py -3.10 tools/_buat_grafik.py        # gambar img/before-after.png & spektrum.png
```
