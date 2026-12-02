# Petunjuk mencoba di komputer sendiri

Berkas ini hanya berisi cara menjalankan. Rancangan pipeline tidak ditulis di sini.

## Cara tercepat

Klik dua kali **`jalankan-lokal.bat`**.

Skrip itu menyalakan server lokal lalu membuka `http://localhost:8765/` di browser.
Biarkan jendela hitamnya terbuka selama mencoba. Untuk berhenti: tutup jendela itu.

Kalau muncul peringatan Windows SmartScreen, pilih **More info → Run anyway**.

## Kalau ingin manual

```bash
cd "D:\Muhammad Fadhilah Akbar\Semester 7\Sistem Teknologi Multimedia\stm-if25-40305-123140003\03_respiratory_tracking"
py -3 -m http.server 8765 --bind 127.0.0.1
```

Lalu buka `http://localhost:8765/` di browser.

## Kenapa tidak boleh klik `index.html` langsung

Dua hal diblokir browser pada `file://`:

1. **Modul ES** (`<script type="module">`) tidak dimuat dari `file://`.
2. **Kamera** hanya diizinkan pada `https://` atau `http://localhost`.

Jadi lewat `file://` halaman akan tampil tapi tidak berfungsi.

## Langkah mencoba

1. Klik **Nyalakan kamera**, lalu **Allow** pada permintaan izin browser.
2. Pilih metode:
   - **B · Pose** — langsung jalan, tidak perlu klik apa pun.
   - **A · Klasik** — klik **bahu kiri**, lalu klik **bahu kanan**, pada gambar kamera.
     Dua klik itu menentukan area yang dilacak sekaligus lebar bahu untuk normalisasi.
3. Duduk tenang, hadap kamera, jarak sekitar satu lengan, kedua bahu masuk gambar.
4. Tunggu sampai status berubah dari **mengumpulkan data** menjadi **siap** (±41 detik).
5. Setelah angka muncul, hitung napas sendiri selama 1 menit dan bandingkan.

## Yang perlu diperiksa saat mencoba

| Gejala | Kemungkinan penyebab |
|---|---|
| Kamera tidak muncul | Izin kamera ditolak, atau dipakai aplikasi lain (Zoom/Teams) |
| Status tetap "mengumpulkan data" | Bahu tidak terdeteksi; pastikan kedua bahu masuk gambar |
| Metode A: "titik lacak hilang" | Klik meleset dari bahu, atau baju polos tanpa tekstur |
| Grafik datar | Amplitudo gerak terlalu kecil; bernapas lebih dalam atau dekatkan kamera |
| Angka tidak masuk akal | Gerakan badan ikut terhitung — duduk lebih tenang |
| Halaman kosong / tombol mati | Dibuka lewat `file://`, bukan `localhost` |

## Ukuran dan waktu muat

Folder `assets/` berisi model dan WASM MediaPipe: sekitar **24 MB**.
Pemuatan pertama di komputer sendiri cepat. Kalau lambat, akan muncul tulisan
"Memuat MediaPipe: …" di bawah tombol.

Model dan WASM disimpan lokal, bukan diambil dari CDN, jadi tidak terpengaruh
kalau internet lambat atau CDN berubah versi.

## Privasi

Video diproses di dalam browser. Tidak ada frame yang dikirim ke server mana pun,
tidak disimpan, dan tidak diunggah.
