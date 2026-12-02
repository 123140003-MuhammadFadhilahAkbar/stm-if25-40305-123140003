"""
Ukur galat "PERKIRAAN AWAL": kalau angka ditampilkan lebih cepat (data belum 41 s),
seberapa kasar hasilnya pada 9 laju napas yang sama?

Baseline resmi (41 s = margin 8 + window 25 + margin 8) tetap jadi acuan.
Pertanyaannya: pada titik mana angka sudah cukup layak untuk diberi label
"perkiraan", dan berapa galatnya di titik itu.

Semua angka keluar dari hitungan, bukan perkiraan.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
LAJU = [8, 10, 12, 15, 20, 30, 42]          # 6 dan 7 RPM sudah diketahui lemah
N_ULANG = 20                               # undian noise per laju
SEED = 20261130


def sinyal(bpm, dur, rng, amp=2.0, drift=45.0, noise=0.6):
    t = np.arange(int(dur * FS)) / FS
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / dur)
    y += noise * rng.standard_normal(len(t))
    return y


def puncak_rpm(seg):
    """RPM dari median interval antar-puncak, ambang prominensi adaptif."""
    sd = float(np.std(seg))
    if sd <= 0:
        return None
    idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)), prominence=0.35 * sd)
    if len(idx) < 3:
        return None
    return float(60.0 / np.median(np.diff(idx) / FS))


def jalankan(y, head, tail, win):
    """
    Filter SELURUH data yang tersedia, buang margin, ambil window di tengah
    area valid. Kalau area valid lebih pendek dari window -> gagal.
    """
    n = len(y)
    f = sg.sosfiltfilt(SOS, y)
    a, b = int(round(head * FS)), n - int(round(tail * FS))
    core = f[a:b]
    winN = int(round(win * FS))
    if len(core) < winN:
        return None
    start = (len(core) - winN) // 2
    return puncak_rpm(core[start:start + winN])


def uji(label, tersedia, head, tail, win):
    """Kembalikan (MAE, p90, gagal, total) pada 9 laju."""
    rng = np.random.default_rng(SEED)
    errs, gagal, total = [], 0, 0
    per_laju = {}
    for bpm in LAJU:
        le = []
        for _ in range(N_ULANG):
            y = sinyal(bpm, tersedia, rng)
            est = jalankan(y, head, tail, win)
            total += 1
            if est is None:
                gagal += 1
                continue
            e = abs(est - bpm)
            errs.append(e)
            le.append(e)
        per_laju[bpm] = (np.mean(le) if le else np.nan, len(le))
    if not errs:
        return label, np.nan, np.nan, gagal, total, per_laju
    e = np.array(errs)
    return label, float(e.mean()), float(np.quantile(e, 0.90)), gagal, total, per_laju


print("=== Galat pada berbagai titik tampil (9 laju: 8-42 RPM) ===")
print(f"{'konfigurasi':<34}{'data':>7}{'MAE':>8}{'p90':>8}{'gagal':>8}")
print("-" * 65)

hasil = {}
for label, tersedia, head, tail, win in [
    ("baseline resmi 8+25+8", 41, 8, 8, 25),
    ("awal 20s: margin 8, win 12", 20, 8, 0, 12),
    ("awal 22s: margin 8, win 14", 22, 8, 0, 14),
    ("awal 25s: margin 8, win 12", 25, 8, 5, 12),
    ("awal 28s: margin 8, win 15", 28, 8, 5, 15),
    ("awal 30s: margin 8, win 17", 30, 8, 5, 17),
    ("awal 30s: margin 8+8, win 14", 30, 8, 8, 14),
    ("awal 31s: margin 8, win 15 (tail 8)", 31, 8, 8, 15),
    ("awal 33s: margin 8+8, win 17", 33, 8, 8, 17),
    ("awal 36s: margin 8+8, win 20", 36, 8, 8, 20),
]:
    lb, mae, p90, gagal, total, per = uji(label, tersedia, head, tail, win)
    hasil[label] = (tersedia, mae, p90, gagal, total, per)
    print(f"{lb:<34}{tersedia:>5}s{mae:>8.2f}{p90:>8.2f}{gagal:>5}/{total}")

print()
print("=== Rincian per laju untuk kandidat 'perkiraan awal' terbaik ===")
# kandidat: konfigurasi 20-33 s dengan MAE terkecil yang gagal 0
# v = (tersedia, mae, p90, gagal, total, per) -> gagal ada di indeks 3
kandidat = [(v[1], k) for k, v in hasil.items()
            if v[0] < 41 and v[3] == 0 and np.isfinite(v[1])]
kandidat.sort()
print(f"{'konfigurasi':<34}{'data':>7}{'MAE':>8}{'p90':>8}")
for mae, k in kandidat:
    v = hasil[k]
    print(f"{k:<34}{v[0]:>5}s{mae:>8.2f}{v[2]:>8.2f}")

if kandidat:
    terbaik = kandidat[0][1]
    v = hasil[terbaik]
    print()
    print(f"Dipilih untuk dirinci: {terbaik} (data {v[0]} s)")
    print(f"{'RPM':>5}{'MAE':>9}{'n':>5}")
    for bpm in LAJU:
        mae_l, n = v[5][bpm]
        print(f"{bpm:>5}{mae_l:>9.2f}{n:>5}")

print()
print("=== Ambang keputusan yang dipakai ===")
print("Angka 'perkiraan' hanya layak ditampilkan kalau MAE < 1,0 RPM")
print("(galat rata-rata kurang dari satu napas per menit).")
print("Kalau tidak ada konfigurasi yang memenuhi, tampilkan progres saja.")

layak = [k for k, v in hasil.items()
         if v[0] < 41 and np.isfinite(v[1]) and v[1] < 1.0 and v[3] == 0]
print()
if layak:
    print("LAYAK ditampilkan sebagai perkiraan:")
    for k in layak:
        print(f"  - {k}: data {hasil[k][0]} s, MAE {hasil[k][1]:.2f}")
else:
    print("TIDAK ADA yang layak -> jangan tampilkan angka lebih awal.")
