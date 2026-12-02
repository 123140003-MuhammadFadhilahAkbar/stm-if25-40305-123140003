# Uji: ROI otomatis dari kotak wajah — layak secara teknis, TIDAK sah untuk perbandingan

Tanggal: 30 November 2026

## Pertanyaan yang diuji

Ketentuan membolehkan ROI Metode A dipilih **manual** atau **otomatis** ("mis. dari
kotak wajah"). Apakah ROI otomatis layak dipakai sebagai pembanding?

## Cara mengukur

Bukan Haar. MediaPipe Pose Landmarker mengeluarkan **wajah (landmark 0–10)** dan
**bahu (landmark 11, 12)** dari frame yang sama, sehingga keduanya bisa
dibandingkan langsung. Gambar uji: `mediapipe-assets/pose.jpg` (1000x667).
Kondisi dibuat dengan menggambar ulang gambar tersebut: diperkecil, diperbesar,
digeser, dan dimiringkan.

Dua angka yang menentukan apakah "kotak wajah" bisa menjadi ROI bahu:

| Besaran | Arti |
|---|---|
| `rasio` = lebar_bahu / lebar_wajah | seberapa jauh bahu lebih lebar dari wajah |
| `jarakVertRel` = (y_bahu − y_dasar_wajah) / lebar_wajah | berapa "kotak wajah" di bawah wajah untuk mencapai bahu |

## Hasil

| Kondisi | lebar wajah | lebar bahu | rasio | jarakVertRel |
|---|---|---|---|---|
| normal | 29,5 px | 84,9 px | 2,87 | 1,14 |
| menjauh 0,7x | 18,4 px | 58,6 px | 3,19 | 1,30 |
| mendekat 1,4x | 40,5 px | 118,9 px | 2,93 | 1,17 |
| geser 80 px | 29,1 px | 84,5 px | 2,90 | 1,04 |
| miring 8° | 27,4 px | 85,5 px | 3,12 | 1,38 |
| miring −8° + geser | 29,0 px | 84,7 px | 2,92 | 0,89 |

Semua kondisi berhasil mendeteksi wajah dan bahu (0 gagal).

**Kestabilan rasio:** 2,87 – 3,19 → simpangan **±2,6%** dari rata-rata 2,99.
**Kestabilan jarak vertikal:** 0,89 – 1,38 → simpangan **±17%** dari rata-rata 1,15.

Bacaan: `rasio` sangat stabil, sehingga lebar bahu **bisa** ditaksir dari lebar
wajah (lebar_bahu ≈ 3 × lebar_wajah). `jarakVertRel` kurang stabil, jadi posisi
vertikal ROI harus diberi padding yang cukup.

## Kesimpulan (DIKOREKSI)

Ketentuan **membolehkan** ROI otomatis dari kotak wajah (YuNet/Haar). Jadi pilihan
manual adalah keputusan di dalam batas yang diizinkan, bukan tuntutan aturan.

Yang perlu dipisahkan: **detektor wajah mana** yang dipakai, karena akibatnya
berbeda.

| Detektor wajah | Tambahan unduhan | Perbandingan A vs B |
|---|---|---|
| Manual (dua klik) | 0 | bersih |
| Haar cascade | OpenCV.js ±9 MB + berkas XML | bersih — Haar bukan deep learning |
| MediaPipe face detector | 0 (MediaPipe sudah dimuat) | **tercemar** — Metode A jadi bergantung MediaPipe |

Jadi keberatan "tidak sah untuk perbandingan" **hanya berlaku** bila kotak wajahnya
berasal dari MediaPipe. Dengan Haar, keberatan itu tidak berlaku.

Catatan penting soal ketelitian: `rasio` ±2,6% hanya **menskala** sinyal dengan
faktor tetap. RPM dihitung dari jarak antar-puncak, dan jarak itu tidak berubah
oleh penskalaan. Jadi ketaksiran lebar bahu **tidak banyak mempengaruhi RPM** —
koreksi terhadap klaim saya sebelumnya yang menyebut normalisasi sebagai penentu
akurasi.

## Hasil uji kelayakan OpenCV.js (30 Nov 2026)

Ketentuan menyebut Haar boleh dipakai. Sebelum menambahkannya, saya uji dulu
apakah `CascadeClassifier` benar-benar tersedia di `opencv.js` yang bisa dipakai
lewat CDN.

| Berkas yang diunduh | Ukuran | `CascadeClassifier` | `detectMultiScale` | `objdetect` | `calcOpticalFlowPyrLK` |
|---|---|---|---|---|---|
| `docs.opencv.org/4.10.0/opencv.js` | 10,4 MB | **tidak ada** | tidak ada | tidak ada | tidak ada |
| `@techstark/opencv-js@4.11.0` | 11,4 MB | **tidak ada** | tidak ada | tidak ada | tidak ada |

Diuji dua cara: pencarian teks pada berkas, dan pemuatan nyata di browser
(`<script>` lalu tunggu `cv.Mat` siap). Hasilnya sama: `window.cv` hanya berisi
`onRuntimeInitialized`, dan `cv.Mat` tidak pernah tersedia dalam 25 detik.

Artinya rencana "ROI otomatis Haar" **tidak bisa dijalankan dengan `opencv.js`
versi CDN yang tersedia**. Untuk memakainya perlu build OpenCV.js yang dikompilasi
sendiri dengan modul `objdetect` aktif — itu pekerjaan terpisah (Emscripten,
puluhan menit, puluhan MB) dan tidak realistis untuk sisa waktu.

**Alternatif yang tersedia tanpa OpenCV.js:** MediaPipe sudah membawa
`FaceDetector` (terverifikasi ada di `assets/vision_bundle.mjs`). Tetapi memakainya
membuat Metode A bergantung pada MediaPipe — keberatan yang sudah dijelaskan di
bawah, dan itu bertentangan dengan bunyi ketentuan "tanpa model pose/deep learning".

Kesimpulan: **ROI otomatis tidak ditambahkan.** Bukan karena tidak diizinkan, tetapi
karena tidak ada jalur yang bersih untuk mewujudkannya dalam waktu yang tersisa.

## Keputusan: MANUAL (dua klik) — ditetapkan 30 November 2026

Ketentuan mengizinkan keduanya, jadi ini soal untung-rugi, bukan aturan.
Setelah uji kelayakan di atas, ROI otomatis tidak dapat diwujudkan dengan
`opencv.js` yang tersedia, sehingga manual dipilih. Alasan utamanya:
perbandingan Metode A vs B tetap bersih karena Metode A tidak menyentuh
model apa pun.

**Alasan memilih manual:**

1. **Satu gerakan, dua fungsi.** Dua klik memberi ROI *dan* lebar bahu sekaligus.
2. **Tanpa berkas tambahan sama sekali.** Aplikasi sudah membawa 24 MB aset
   MediaPipe; menambah OpenCV.js (±9 MB) memperbesar risiko gagal muat di laptop
   dosen. Untuk ROI otomatis versi Haar, OpenCV.js memang harus dimuat.
3. **Tidak bergantung detektor apa pun**, sehingga tidak ada pertanyaan lanjutan
   soal sumber ROI saat crosscheck.
4. **Kotak wajah tidak selalu memuat bahu**, misalnya kamera agak ke atas.

**Kelemahan yang diakui:** pengguna harus melakukan satu langkah tambahan, dan bila
kedua klik meleset dari area bahu, pelacakan gagal.

**Kapan sebaiknya diubah ke otomatis:** hanya bila tersedia build OpenCV.js yang
memuat modul `objdetect` (dikompilasi sendiri), atau bila kelak boleh memakai
detektor dari MediaPipe. Keduanya belum tersedia sekarang, jadi keputusan manual
ditetapkan. Kalimat untuk crosscheck: "Saya pilih manual supaya Metode A tidak
bergantung pada model apa pun; kalau ia memakai detektor wajah dari MediaPipe,
perbandingan A vs B tidak lagi mengukur tracker, melainkan dua cara memakai
MediaPipe." 

Kalau diubah, aturannya: detektor wajah **bukan** MediaPipe, lalu kotak wajah
digeser ke bawah dengan `jarakVertRel` ≈ 1,15 x lebar wajah, dan lebar ROI
ditaksir 3,0 x lebar wajah. Kedua angka itu berasal dari tabel di atas.

## Yang bisa dipakai dari uji ini

Rasio bahu-wajah ≈ 3,0 cukup stabil untuk dua hal:

1. **Pemeriksaan kewajaran pada ROI manual.** Kalau lebar ROI yang dipilih
   pengguna menyimpang jauh dari 3 x lebar wajah, kemungkinan kliknya meleset.
   Ini peringatan, bukan penentu ROI, jadi tidak memakai MediaPipe sebagai
   penentu.
2. **Bahan opsi otomatis** bila nanti diputuskan dipakai: `rasio` = 3,0 dan
   `jarakVertRel` = 1,15 berasal dari tabel di atas, bukan angka karangan.

## Cara mereproduksi

1. Jalankan `jalankan-lokal.bat`, buka aplikasi.
2. Di konsol browser, muat `assets/vision_bundle.mjs` dan buat `PoseLandmarker`
   mode `IMAGE`.
3. Deteksi gambar acuan, hitung kotak wajah dari landmark 0–10 dan lebar bahu
   dari landmark 11–12.
4. Ulangi pada gambar yang diperkecil / diperbesar / digeser / dimiringkan.
