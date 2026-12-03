# Sistem Teknologi Multimedia

Repositori tugas mata kuliah **IF25-40305 Sistem Teknologi Multimedia**.

## Profil

| Data | Keterangan |
|---|---|
| Nama | Muhammad Fadhilah Akbar |
| NIM | 123140003 |
| Program Studi | Teknik Informatika |
| Institusi | Institut Teknologi Sumatera (ITERA) |

## Daftar Tugas

| Pertemuan | Topik | Folder | Status |
|---|---|---|---|
| 02 | Analisis Audio dan Noise Statis | [`02_audio_noise_statis/`](02_audio_noise_statis/) | Selesai |
| 03 | Respiratory Tracking dari Gerak Bahu | [`03_respiratory_tracking/`](03_respiratory_tracking/) | Selesai |
| … | (tugas pertemuan berikutnya) | - | - |

Daftar ini diperbarui setiap kali ada tugas pertemuan baru.

## Menjalankan Notebook

Proyek menggunakan `uv` dan virtual environment `.venv` (Python 3.12).

```bash
# 1) Buat environment & pasang dependensi dari root repositori
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt

# 2) Daftarkan kernel untuk Jupyter/VS Code (sekali saja)
.venv/Scripts/python.exe -m ipykernel install --user --name stm --display-name "STM (uv)"
```

Buka notebook preferensi (Jupyter / VS Code), pilih kernel **STM (uv)**, lalu
jalankan semua cell secara berurutan.

## Struktur Repositori

```text
stm-if25-40305-123140003/
├── README.md                         # Ringkasan profil & daftar tugas
├── requirements.txt                  # Dependensi project (timpang dengan .venv)
├── .venv/                            # Virtual environment (tidak di-commit)
├── 02_audio_noise_statis/           # Folder khusus Tugas 2
│   ├── README.md                    # Catatan perangkat & sumber noise
│   ├── tugas_audio_noise_statis.ipynb
│   ├── tugas_audio_noise_statis.pdf
│   ├── audio_original.wav           # Rekaman asli
│   ├── audio_downsampled_naive.wav  # 8 kHz, tanpa anti-aliasing (resmi)
│   ├── audio_downsampled_clean.wav  # 8 kHz, dengan anti-aliasing (resmi)
│   ├── audio_downsampled_naive_3k.wav  # 3 kHz, tanpa anti-aliasing (pembanding)
│   └── audio_downsampled_clean_3k.wav  # 3 kHz, dengan anti-aliasing (pembanding)
└── 03_respiratory_tracking/         # Folder khusus Tugas 3
    ├── README.md                    # Rancangan pipeline, uji, keterbatasan
    ├── index.html                   # Aplikasi webcam (Metode A & B)
    ├── jalankan-lokal.bat           # Server lokal + buka browser
    ├── css/, js/                    # Tampilan dan modul (filter, tracker, analysis)
    ├── assets/                      # Model & WASM MediaPipe (lokal, bukan CDN)
    ├── img/                         # Grafik sebelum/sesudah & ablasi
    └── tools/                       # Skrip uji & bukti angka
```

Lihat [`02_audio_noise_statis/README.md`](02_audio_noise_statis/README.md) untuk
detail tugas, perangkat perekam, sumber noise, dan cara menjalankan.

## Tugas 3: Aplikasi Webcam

Aplikasi pelacak napas dari gerak bahu sudah ter-deploy dan bisa langsung dicoba:

**https://123140003-muhammadfadhilahakbar.github.io/stm-if25-40305-123140003/03_respiratory_tracking/**

Penjelasan rancangan pipeline, hasil uji mandiri, tabel ablasi, dan keterbatasan
ada di [`03_respiratory_tracking/README.md`](03_respiratory_tracking/README.md).