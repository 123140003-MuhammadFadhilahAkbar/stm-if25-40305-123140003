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
| … | (tugas pertemuan berikutnya) | — | — |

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
└── 02_audio_noise_statis/           # Folder khusus Tugas 2
    ├── README.md                    # Catatan perangkat & sumber noise
    ├── tugas_audio_noise_statis.ipynb
    ├── tugas_audio_noise_statis.pdf
    ├── audio_original.wav           # Rekaman asli
    ├── audio_downsampled_naive.wav  # 8 kHz, tanpa anti-aliasing (resmi)
    ├── audio_downsampled_clean.wav  # 8 kHz, dengan anti-aliasing (resmi)
    ├── audio_downsampled_naive_3k.wav  # 3 kHz, tanpa anti-aliasing (pembanding)
    └── audio_downsampled_clean_3k.wav  # 3 kHz, dengan anti-aliasing (pembanding)
```

Lihat [`02_audio_noise_statis/README.md`](02_audio_noise_statis/README.md) untuk
detail tugas, perangkat perekam, sumber noise, dan cara menjalankan.