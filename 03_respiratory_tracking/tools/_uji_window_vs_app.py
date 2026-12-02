"""
Panjang window vs kondisi aplikasi sungguhan.

Kenapa berkas ini ada: angka "window 15 s MAE 0,18 gagal 0" dan
"window 20 s MAE 0,15 gagal 0" yang pernah dilaporkan TIDAK sahih. Keduanya
diukur pada kondisi yang tidak sama dengan aplikasi:

  MODE IDEAL : sinyal 120 s, filter memakai SELURUH 120 s itu, window dipotong
               dari tengahnya. Filter mendapat data berlimpah di kedua sisi.
  MODE APP   : buffer hanya margin + window + margin (sepersis aplikasi),
               filter seluruh buffer, buang margin, window di tengah.
               Filter hanya punya data sepanjang buffer itu.

Pada cutoff 0,10 Hz, filter butuh riwayat panjang; memberi 120 s membuat
hasilnya tampak jauh lebih baik daripada yang akan dialami pengguna.

Selain itu kriteria kelulusan yang dipakai di sini sama dengan aplikasi:
minimal 3 puncak (2 interval). Versi lama sebagian memakai 2 puncak,
sehingga kasus yang sebenarnya GAGAL terlihat lolos.

Jalankan: py -3.10 tools/_uji_window_vs_app.py
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
N = 25                 # undian noise per laju
SEED = 777
LAJU = [6, 7, 8, 10, 12, 15, 20]
HEAD = 8
TAIL = 8
MIN_PEAKS = 3          # sama dengan BASELINE.minPeaks di js/analysis.js


def sinyal(bpm, dur, rng, amp=2.0, drift=45.0, noise=0.6):
    t = np.arange(int(dur * FS)) / FS
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / dur)
    y += noise * rng.standard_normal(len(t))
    return y


def rpm_dari_segmen(seg, min_peaks=MIN_PEAKS):
    """Kembalikan (rpm atau None, jumlah puncak)."""
    sd = float(np.std(seg))
    if sd <= 0:
        return None, 0
    idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)), prominence=0.35 * sd)
    if len(idx) < min_peaks:
        return None, len(idx)
    return float(60.0 / np.median(np.diff(idx) / FS)), len(idx)


def mode_ideal(bpm, win, rng, min_peaks=MIN_PEAKS):
    """Filter mendapat 120 s data, walau window yang dinilai lebih pendek."""
    y = sinyal(bpm, 120, rng)
    f = sg.sosfiltfilt(SOS, y)
    core = f[int(HEAD * FS): len(f) - int(TAIL * FS)]
    winN = int(round(win * FS))
    if len(core) < winN:
        return None, 0
    s = (len(core) - winN) // 2
    return rpm_dari_segmen(core[s:s + winN], min_peaks)


def mode_app(bpm, win, rng, min_peaks=MIN_PEAKS):
    """Buffer hanya sepanjang margin+window+margin, seperti aplikasi."""
    dur = HEAD + win + TAIL
    y = sinyal(bpm, dur, rng)
    f = sg.sosfiltfilt(SOS, y)
    core = f[int(HEAD * FS): len(f) - int(TAIL * FS)]
    winN = int(round(win * FS))
    if len(core) < winN:
        return None, 0
    s = (len(core) - winN) // 2
    return rpm_dari_segmen(core[s:s + winN], min_peaks)


def agregat(fn, win, laju, min_peaks=MIN_PEAKS):
    errs, gagal, total = [], 0, 0
    for bpm in laju:
        rng = np.random.default_rng(SEED + bpm * 7)
        for _ in range(N):
            total += 1
            r, _ = fn(bpm, win, rng, min_peaks)
            if r is None:
                gagal += 1
            else:
                errs.append(abs(r - bpm))
    mae = float(np.mean(errs)) if errs else float('nan')
    return mae, gagal, total


def per_laju(win, laju=LAJU, min_peaks=MIN_PEAKS):
    hasil = []
    for bpm in laju:
        rng = np.random.default_rng(SEED + bpm * 7)
        errs, gagal, puncak_gagal = [], 0, []
        for _ in range(N):
            r, k = mode_app(bpm, win, rng, min_peaks)
            if r is None:
                gagal += 1
                puncak_gagal.append(k)
            else:
                errs.append(abs(r - bpm))
        hasil.append((bpm, gagal, np.mean(errs) if errs else float('nan'),
                      np.mean(puncak_gagal) if puncak_gagal else 0.0))
    return hasil


print("=" * 78)
print("A. DUA KONDISI UJI — napas lambat 6-10 RPM (100 undian)")
print("   MODE IDEAL = filter dapat 120 s | MODE APP = buffer pas seperti app")
print("=" * 78)
print(f"{'window':>7}{'tunggu':>8}{'MAE ideal':>12}{'gagal':>9}"
      f"{'MAE app':>10}{'gagal':>9}")
print("-" * 78)
for win in (15, 20, 25, 30):
    mi, gi, _ = agregat(mode_ideal, win, [6, 7, 8, 10])
    ma, ga, _ = agregat(mode_app, win, [6, 7, 8, 10])
    print(f"{win:>5} s{HEAD + win + TAIL:>6} s{mi:>12.2f}{gi:>6}/100"
          f"{ma:>10.2f}{ga:>6}/100")

print()
print("=" * 78)
print("B. RINCIAN PER LAJU, MODE APP, kriteria >= 3 puncak (sama dengan app)")
print("=" * 78)
ringkas = {}
for win in (15, 20, 25, 30):
    print(f"\nwindow {win} s  (tunggu {HEAD + win + TAIL} s)")
    print(f"{'RPM':>5}{'gagal':>9}{'MAE':>9}{'puncak saat gagal':>20}")
    rows = per_laju(win)
    ringkas[win] = rows
    for bpm, gagal, mae, pk in rows:
        print(f"{bpm:>5}{gagal:>6}/25{mae:>9.2f}{pk:>20.1f}")

print()
print("=" * 78)
print("C. NAPAS NORMAL 12-20 RPM, MODE APP (yang paling mungkin diuji dosen)")
print("=" * 78)
print(f"{'window':>7}{'tunggu':>8}{'MAE':>9}{'gagal':>10}")
for win in (15, 20, 25, 30):
    m, g, t = agregat(mode_app, win, [12, 15, 20])
    print(f"{win:>5} s{HEAD + win + TAIL:>6} s{m:>9.2f}{str(g) + '/' + str(t):>10}")

print()
print("=" * 78)
print("D. JIKA KRITERIA DILONGGARKAN jadi >= 2 puncak (BUKAN yang dipakai app)")
print("=" * 78)
for win in (20, 25, 30):
    m, g, t = agregat(mode_app, win, LAJU, min_peaks=2)
    print(f"  window {win:>2} s: gagal {g}/{t}, MAE {m:.2f}")
print("  -> 6 RPM gagal bukan karena window terlalu pendek, tapi karena")
print("     25 detik hanya memuat 2-3 puncak sehingga syarat 3 puncak ketat.")
print("     Tapi 1 interval (2 puncak) rapuh: satu puncak salah = 100% galat.")

print()
print("=" * 78)
print("E. KESIMPULAN")
print("=" * 78)
print("15 s dan 20 s TIDAK layak: pada 6-7 RPM hampir selalu gagal (puncak < 3).")
print("25 s (sekarang) masih gagal 17/25 pada 6 RPM; aman untuk 7 RPM ke atas.")
print("30 s bersih di semua laju, tetapi tunggu 46 detik.")
print("Untuk napas 12-20 RPM, semua window 15-30 s gagal 0/75.")
