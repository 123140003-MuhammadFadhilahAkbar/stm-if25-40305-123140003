"""
Berapa margin tepi yang BENAR-BENAR dibutuhkan, diukur ulang pada napas lambat.

Latar: margin 8 s dipilih karena margin 5 s menghasilkan 16,1% sampel
terkontaminasi tepi filter. Tapi pertanyaan Paduka sekarang: kalau margin
dikecilkan, berapa angka pertamanya dan apa harganya?

Total tunggu = margin kepala + margin ekor + window.
Jadi mengecilkan margin 8 -> 6 menghemat 4 detik, TANPA memendekkan window.

Fokus uji: napas lambat 6-10 RPM (paling rawan) + napas normal 12-20 RPM.
Metrik: MAE, p90, jumlah gagal (puncak < 3).
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
N = 25
SEED = 777


def sinyal(bpm, dur, rng, amp=2.0, drift=45.0, noise=0.6):
    t = np.arange(int(dur * FS)) / FS
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / dur)
    y += noise * rng.standard_normal(len(t))
    return y


def estimasi(y, head, tail, win):
    """Filter SELURUH buffer (seperti aplikasi), buang margin, window di tengah."""
    n = len(y)
    f = sg.sosfiltfilt(SOS, y)
    a = int(round(head * FS))
    b = n - int(round(tail * FS))
    core = f[a:b]
    winN = int(round(win * FS))
    if len(core) < winN:
        return None
    s = (len(core) - winN) // 2
    seg = core[s:s + winN]
    sd = float(np.std(seg))
    if sd <= 0:
        return None
    idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)), prominence=0.35 * sd)
    if len(idx) < 3:
        return None
    return float(60.0 / np.median(np.diff(idx) / FS))


def uji(head, tail, win, laju):
    """Total buffer = head + win + tail (persis seperti aplikasi)."""
    dur = head + win + tail
    rng = np.random.default_rng(SEED)
    errs, gagal, total = [], 0, 0
    for bpm in laju:
        for _ in range(N):
            total += 1
            r = estimasi(sinyal(bpm, dur, rng), head, tail, win)
            if r is None:
                gagal += 1
            else:
                errs.append(abs(r - bpm))
    e = np.array(errs) if errs else np.array([np.nan])
    return {
        'mae': float(np.nanmean(e)) if errs else float('nan'),
        'p90': float(np.nanquantile(e, 0.9)) if errs else float('nan'),
        'maks': float(np.nanmax(e)) if errs else float('nan'),
        'gagal': gagal, 'total': total,
        'tunggu': dur,
    }


LAMBAT = [6, 7, 8, 10]
NORMAL = [12, 15, 20]

print("=" * 78)
print("A. MARGIN DIKECILKAN, WINDOW TETAP 25 s")
print("   Tunggu = margin + 25 + margin")
print("=" * 78)
print(f"{'margin':>7}{'tunggu':>8}{'MAE lambat':>12}{'gagal':>9}"
      f"{'MAE normal':>12}{'gagal':>9}")
print("-" * 78)
hasil_a = {}
for m in (4, 5, 6, 7, 8, 10, 12):
    a = uji(m, m, 25, LAMBAT)
    b = uji(m, m, 25, NORMAL)
    hasil_a[m] = (a, b)
    print(f"{m:>5} s{2*m+25:>7} s{a['mae']:>12.2f}"
          f"{a['gagal']:>5}/{a['total']:<3}{b['mae']:>12.2f}{b['gagal']:>5}/{b['total']:<3}")

print()
print("=" * 78)
print("B. MARGIN TETAP 8 s, WINDOW DIPENDEKKAN (pembanding)")
print("=" * 78)
print(f"{'window':>7}{'tunggu':>8}{'MAE lambat':>12}{'gagal':>9}"
      f"{'MAE normal':>12}{'gagal':>9}")
print("-" * 78)
hasil_b = {}
for w in (15, 18, 20, 22, 25, 30):
    a = uji(8, 8, w, LAMBAT)
    b = uji(8, 8, w, NORMAL)
    hasil_b[w] = (a, b)
    print(f"{w:>5} s{w+16:>7} s{a['mae']:>12.2f}"
          f"{a['gagal']:>5}/{a['total']:<3}{b['mae']:>12.2f}{b['gagal']:>5}/{b['total']:<3}")

print()
print("=" * 78)
print("C. KOMBINASI: margin 6 s + window 20 s (tunggu 32 s)")
print("=" * 78)
for m, w in ((6, 20), (6, 25), (5, 20), (8, 20), (8, 25)):
    a = uji(m, m, w, LAMBAT)
    b = uji(m, m, w, NORMAL)
    print(f"  margin {m} s + window {w} s = tunggu {2*m+w:>2} s | "
          f"lambat MAE {a['mae']:.2f} gagal {a['gagal']}/{a['total']} | "
          f"normal MAE {b['mae']:.2f} gagal {b['gagal']}/{b['total']}")

print()
print("=" * 78)
print("D. KESIMPULAN")
print("=" * 78)
print("Ambang yang saya pakai untuk menilai: gagal harus 0/{} dan MAE < 0,5 RPM."
      .format(len(LAMBAT) * N))
print()
layak_a = [m for m, (a, b) in hasil_a.items()
           if a['gagal'] == 0 and b['gagal'] == 0
           and a['mae'] < 0.5 and b['mae'] < 0.5]
if layak_a:
    print(f"Margin terkecil yang masih layak (window 25 s): {min(layak_a)} s "
          f"-> tunggu {2*min(layak_a)+25} s")
    for m in sorted(layak_a):
        a, b = hasil_a[m]
        print(f"   margin {m:>2} s : tunggu {2*m+25:>2} s, "
              f"lambat MAE {a['mae']:.2f} (gagal {a['gagal']}), "
              f"normal MAE {b['mae']:.2f} (gagal {b['gagal']})")
else:
    print("TIDAK ADA margin yang layak pada window 25 s -> margin jangan dikecilkan.")

layak_b = [w for w, (a, b) in hasil_b.items()
           if a['gagal'] == 0 and b['gagal'] == 0
           and a['mae'] < 0.5 and b['mae'] < 0.5]
if layak_b:
    print()
    print(f"Window terpendek yang masih layak (margin 8 s): {min(layak_b)} s "
          f"-> tunggu {16+min(layak_b)} s")
