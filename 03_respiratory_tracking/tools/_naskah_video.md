# Naskah video demo — Tugas 3 Respiratory Tracking

Durasi sasaran: **2 menit**. Batas tugas 1–3 menit.
Siapkan: kamera siap, badan terlihat sampai bahu, layar bersih (tutup tab lain).

Tanda baca naskah:
- **TEGAS** = hal yang harus diucapkan, jangan diubah jadi kalimat lain.
- `[...]` = **isian Paduka** setelah uji mandiri. Jangan dibacakan sebelum diisi.
- (kurung) = petunjuk gerakan, tidak diucapkan.

---

## BAGI 0 — Pembuka (0:00–0:15)

(Tampilkan halaman aplikasi, kamera BELUM dinyalakan)

> "Tugas 3, pelacakan napas dari gerak bahu. Aplikasi ini membaca webcam,
> melacak naik-turun bahu, mengubahnya menjadi sinyal napas, lalu menghitung
> napas per menit. Ada dua metode yang bisa dibandingkan: A klasik, dan B pose."

---

## BAGI 1 — Cara menghitung (0:15–0:45)

(Buka panel "Cara pakai & cara kerjanya", atau tunjuk diagram di layar)

> "Perhitungannya lima langkah.
> **Pertama**, kedua bahu dilacak tiap frame, lalu posisi vertikalnya dirata-rata
> dan dibagi lebar bahu. Pembagian ini supaya angkanya tidak berubah kalau saya
> menjauh atau mendekat dari kamera.
> **Kedua**, sinyal itu disaring band-pass 0,10 sampai 0,70 hertz. Batas bawah
> membuang drift badan yang bergeser, batas atas membuang getaran tangan dan
> noise kamera.
> **Ketiga**, filter dijalankan maju-mundur supaya puncak tidak bergeser.
> **Keempat**, puncak dideteksi, dengan jarak minimum 1,2 detik supaya satu
> tarikan napas tidak terhitung dua kali.
> **Kelima**, jarak antar-puncak diubah menjadi napas per menit, memakai median
> supaya tahan kalau satu puncak terlewat."

---

## BAGI 2 — Metode B · Pose (0:45–1:15)

(Klik **B · Pose**, klik **Nyalakan kamera**, izinkan kamera)

> "Ini Metode B. Ia memakai MediaPipe Pose untuk mendapat titik bahu kiri dan
> kanan, yaitu landmark 11 dan 12. Tidak perlu klik apa pun, langsung jalan.
> Perhatikan, dua titik biru menandai bahu yang terbaca."

(Tunjuk bilah progres yang berjalan)

> "Aplikasi butuh sekitar empat puluh detik sebelum angka pertama muncul, karena
> sinyalnya harus cukup panjang untuk dihitung. Bilah ini menunjukkan bahwa ia
> sedang bekerja, bukan macet."

(Tunggu sampai status "siap", lalu bernapas normal)

> "Sekarang angkanya keluar, sekitar **[.....] napas per menit**.
> Grafik biru itu sinyal napas, titik oranye puncak yang terdeteksi."

(Bernapas cepat, tunjukkan angka berubah)

> "Kalau saya bernapas lebih cepat, angkanya ikut naik, sekarang **[.....]**."

---

## BAGI 3 — Metode A · Klasik (1:15–1:45)

(Klik **A · Klasik** — buffer otomatis kosong)

> "Sekarang saya ganti ke Metode A. Ini tanpa model sama sekali, memakai
> Lucas-Kanade, pelacakan titik secara klasik. Karena berganti metode, datanya
> direset — sinyal dua metode tidak boleh dicampur."

(Klik bahu kiri, lalu bahu kanan pada gambar)

> "Saya klik bahu kiri, lalu bahu kanan. Dua klik ini menentukan kotak area
> yang dilacak sekaligus lebar bahu untuk normalisasi. Kotak oranye itu areanya,
> titik biru itu yang dilacak."

(Tunggu sampai "siap")

> "Hasilnya **[.....] napas per menit**. Kalau saya bandingkan dengan Metode B
> tadi, selisihnya **[.....]**."

---

## BAGI 4 — Ketahanan & penutup (1:45–2:00)

(Bergerak sedikit, geser badan)

> "Saya coba bergerak sedikit. Angkanya bisa terganggu, dan aplikasi menandai
> kalau pelacakan terputus, bukan menampilkan angka lama seolah masih benar."

> "Kesimpulan saya: Metode **[B / A]** lebih **[stabil / mudah]** untuk saya,
> karena **[.....]**. Seluruh pemrosesan terjadi di browser, video tidak dikirim
> atau disimpan ke mana pun. Kode dan penjelasan lengkap ada di repository."

---

## Isian yang harus Paduka lengkapi setelah uji mandiri

Isi tabel ini dulu, lalu bacakan angkanya di video. Jangan menebak.

| Yang diisi | Dari mana |
|---|---|
| RPM Metode B saat napas normal | layar aplikasi |
| RPM Metode B saat napas cepat | layar aplikasi |
| RPM Metode A saat napas normal | layar aplikasi |
| Selisih A vs B | hitung sendiri |
| Metode mana yang lebih stabil bagi Paduka | pendapat Paduka |
| Alasannya | pendapat Paduka |

**Cara mengisi dengan benar:** hitung napas sendiri selama 1 menit (mulai setelah
status "siap"), catat angka aplikasi di menit yang sama, lalu tulis keduanya.
Kalau hasilnya meleset, jangan disembunyikan — sebutkan apa adanya di video dan
di README. Melaporkan meleset lebih aman daripada mengaku akurat lalu ditanya
saat crosscheck.

---

## Hal yang jangan dilakukan di video

| Jangan | Kenapa |
|---|---|
| Membaca istilah teknis yang tidak dipahami | crosscheck akan menanyakan itu |
| Menyebut angka tanpa menunjukkan layarnya | terlihat seperti hafalan |
| Mengklaim "akurat" atau "terbaik" | tidak ada data pembanding yang cukup |
| Menyebut angka uji sintetis (MAE 0,13) sebagai hasil uji manusia | itu dua hal berbeda |
| Mempercepat video saat menunggu 40 detik | justru bagus ditampilkan apa adanya, tunjukkan bilah progresnya |

---

## Tips teknis merekam

1. Rekam dengan **OBS** atau **Xbox Game Bar** (Win+G), resolusi 1280x720 cukup.
2. Rekam layar penuh, bukan hanya jendela — supaya bilah progres dan status terlihat.
3. Pastikan mikrofon jelas; kalau berisik, rekam suara terpisah lalu gabungkan.
4. Ukuran 2 menit dengan 720p biasanya di bawah 200 MB — aman untuk YouTube unlisted.
5. Unggah sebagai **Unlisted** (bukan Private), lalu uji tautannya di Incognito.
