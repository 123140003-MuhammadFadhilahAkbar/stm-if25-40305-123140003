# Tugas 02 - Analisis Audio dan Noise Statis

## Identitas

| Data | Keterangan |
|---|---|
| Nama | Muhammad Fadhilah Akbar |
| NIM | 123140003 |
| Mata Kuliah | IF25-40305 Sistem Teknologi Multimedia |
| Topik | Analisis audio, noise statis, resampling, dan aliasing |

## Deskripsi

Tugas ini membedah rekaman pembacaan berita (12,6 detik) di dekat sumber noise
statis ke dalam empat dimensi visualisasi, lalu menguji efek downsampling tanpa
maupun dengan filter anti-aliasing. Analisis mencakup:

1. **Waveform** - amplitudo terhadap waktu; membedakan segmen hening (noise floor)
   vs segmen vokal aktif (rasio ±11,9×).
2. **Spektrum FFT (dBFS)** - sebaran frekuensi; menemukan frekuensi dominan derau.
3. **Spektrogram STFT** - waktu-frekuensi; melihat pita noise statis yang tak padam.
4. **Mel-Spektrogram** - skala perseptual; formant vokal tampak lebih jelas.
5. **Downsampling 8 kHz vs 3 kHz** - naive (tanpa filter) vs `resample_poly`
   (dengan anti-aliasing), diuji pada sinyal sintetis dan rekaman asli.

## Perangkat dan Sumber Rekaman

| Komponen | Keterangan |
|---|---|
| Perangkat perekam | Redmi Note 13 Pro 5G (mikrofon internal) |
| Sumber noise statis | Kipas genggam portable merek Jamay |
| Format rekaman | WAV PCM 16-bit, 48 kHz |
| Durasi rekaman | 12,6 detik |

## Hasil Analisis

| Metrik | Nilai |
|---|---|
| Frekuensi dominan derau | 3679,7 Hz (zona Presence) |
| Energi zona terbesar | Midrange 250–2000 Hz ≈ 65,5 % |
| Rasio vokal : hening | ±11,9× |
| SNR 8 kHz clean | 18,7 dB |
| SNR 3 kHz clean | 12,3 dB |

Sepanjang rekaman terdapat **pita dengung kontinu di < 300 Hz** (getaran kipas)
dan **desis konstan** (noise statis). File resmi utama memakai **8 kHz** karena
SNR lebih tinggi (lebih fidel ke rekaman asli); versi 3 kHz disimpan sebagai
pembanding.

## Berkas

| Berkas | Fungsi |
|---|---|
| `tugas_audio_noise_statis.ipynb` | Notebook analisis lengkap (hasil eksekusi tersimpan) |
| `tugas_audio_noise_statis.pdf` | Ekspor visual notebook |
| `audio_original.wav` | Rekaman berita dan noise asli |
| `audio_downsampled_naive.wav` | Downsampling 8 kHz tanpa anti-aliasing (resmi) |
| `audio_downsampled_clean.wav` | Resampling 8 kHz dengan anti-aliasing (resmi) |
| `audio_downsampled_naive_3k.wav` | Downsampling 3 kHz tanpa anti-aliasing (pembanding) |
| `audio_downsampled_clean_3k.wav` | Resampling 3 kHz dengan anti-aliasing (pembanding) |

## Cara Menjalankan

1. Letakkan rekaman di folder ini dengan nama `audio_original.wav`.
2. Buka `tugas_audio_noise_statis.ipynb`.
3. Pilih kernel **STM (uv)** (lihat langkah daftar kernel pada README root).
4. Jalankan semua cell secara berurutan.
5. Pastikan file hasil audio terbentuk (2 versi 8 kHz resmi + 2 versi 3 kHz pembanding).
6. Ekspor PDF dari notebook yang sudah dijalankan ke `tugas_audio_noise_statis.pdf`.

Dependensi dipasang dari root repositori:

```bash
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```

## Alur Notebook

Notebook `tugas_audio_noise_statis.ipynb` (62 sel) mengalir dari metadata → empat
dimensi visualisasi → pembuktian aliasing → keputusan kualitas:

| No | Bagian | Isi |
|---|---|---|
| 1 | Setup & Konfigurasi | Import pustaka, palet warna, kernel 48 kHz |
| 2 | Akuisisi & Metadata | Muat `audio_original.wav`, durasi, RMS, laju sampel |
| 3 | Waveform | Amplitudo-waktu, zoom transisi diam→bicara, segmen hening vs vokal (0,9 s) + pemutar |
| 4 | Spektrum FFT (dBFS) | Frekuensi dominan derau + 5 zona EQ + energi per zona |
| 5 | Spektrogram STFT | Waktu-frekuensi + trade-off 3 jendela (n_fft 256/1024/4096) |
| 6 | Mel-Spektrogram | Skala perseptual, formant vokal tampak lebih padat |
| 7 | Galeri 2×2 | Rangkuman 4 dimensi dalam satu rekaman |
| 8 | Uji Aliasing Terkontrol | Sinyal sintetis 1+6,5 kHz → 8 kHz (M=6) & 200+2000 Hz → 3 kHz (M=16) |
| 9 | Terapkan ke Rekaman | Downsample asli ke 8 kHz & 3 kHz, naive vs `resample_poly`, + waveform/pemutar |
| 9.5 | Perbandingan 8 vs 3 kHz | Ukur SNR objektif, bar chart, diskusi subjektif |
| 10 | Kesimpulan | 4 dimensi saling melengkapi; keputusan file resmi |

Setiap bagian komputasi diikuti blok `### Hasil` (markdown) berisi interpretasi
angka nyata hasil eksekusi, dan di titik pemutaran disediakan widget `Audio`.

## Ringkasan Temuan

* **Noise Statis Bersifat Periodik & Broadband:** Frekuensi derau yang paling dominan berada pada **3.679,7 Hz** (zona *Presence*) akibat getaran kipas. Terdeteksi juga pita dengung kontinu di bawah **300 Hz** yang terus muncul tanpa henti sepanjang rekaman, seperti yang terbukti pada spektrogram STFT.
* **Energi Vokal Mendominasi Area Midrange:** Sebanyak **65,5 %** energi audio berkumpul di rentang $250 - 2.000\text{ Hz}$ yang merupakan area vokal utama manusia (*formant*). Sementara itu, desis kipas di area *Presence* menyusun sekitar **9,9 %**, dan area *Treble* sangat tipis di angka sekitar **1 %**.
* **Terbuktinya Fenomena Aliasing pada Metode Naive:** Pada uji sinyal buatan, metode *naive* `x[::6]` memunculkan puncak frekuensi palsu di **1.500 Hz** (akibat frekuensi $6.500\text{ Hz}$ yang terlipat). Sebaliknya, penggunaan `resample_poly` menghasilkan spektrum yang bersih. Pada pemotongan ke $3\text{ kHz}$, batas Nyquist $1.500\text{ Hz}$ membuat pantulan frekuensi palsu di **1.000 Hz** terlihat jelas.
* **Laju Sampel 8 kHz Lebih Akurat Secara Objektif:** Pengukuran nilai SNR menunjukkan bahwa $8\text{ kHz}$ *clean* mencapai **18,7 dB**, jauh lebih unggul dibandingkan $3\text{ kHz}$ *clean* yang hanya **12,3 dB**. Karena $8\text{ kHz}$ mampu mempertahankan rentang frekuensi yang lebih luas, varian ini dipilih sebagai **file resmi utama** (`audio_downsampled_naive.wav` & `audio_downsampled_clean.wav`).
* **Suara Enak Dengar Tidak Selalu Sama dengan Suara Akurat:** Hasil $3\text{ kHz}$ sekilas "terdengar lebih bersih" karena pemotongan frekuensi rendah membuang desis *noise*. Namun, pemotongan tersebut juga menghilangkan kejelasan artikulasi vokal. Tolok ukur utama dalam proses *downsampling* adalah **tingkat kemiripan/akurasi terhadap sinyal asli (SNR)**, bukan sekadar persepsi pendengaran.(`audio_downsampled_naive_3k.wav` & `audio_downsampled_clean_3k.wav`)

> **Model Downsampling:** Pendekatan *naive* `y[::M]` tanpa pemotongan frekuensi awal (*low-pass*) memicu terjadinya *aliasing* (suara palsu). Sebaliknya, pendekatan *clean* menggunakan `scipy.signal.resample_poly` menerapkan filter FIR *low-pass anti-aliasing* sehingga sinyal akhir sepenuhnya bebas dari efek lipatan.