"""
Bisakah laju napas dihitung dari data 5-10 detik saja, lalu dikalikan jadi per menit?

Dua cara "dikalikan" yang berbeda, dan keduanya diukur di sini:

  A. HITUNG PUNCAK lalu kalikan: RPM = jumlah_puncak * 60 / durasi
     Ini yang biasa orang maksud "dikalikan". Resolusinya kasar karena
     jumlah puncak itu bilangan bulat.

  B. INTERVAL antar-puncak: RPM = 60 / median(interval)
     Ini yang dipakai aplikasi sekarang. Secara matematis TIDAK butuh
     jendela panjang; yang butuh panjang adalah FILTER-nya (margin tepi).

Jadi yang menentukan bukan "berapa detik data", tapi "berapa puncak didapat".
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
LAJU = [6, 8, 10, 12, 15, 20, 30, 42]
N = 20
SEED = 4242


def sinyal(bpm, dur, rng, amp=2.0, drift=45.0, noise=0.6):
    t = np.arange(int(dur * FS)) / FS
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / dur)
    y += noise * rng.standard_normal(len(t))
    return y


def puncak(seg, prom_k=0.35):
    sd = float(np.std(seg))
    if sd <= 0:
        return np.array([], dtype=int)
    idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)), prominence=prom_k * sd)
    return idx


def rpm_interval(idx):
    if len(idx) < 2:
        return None
    return float(60.0 / np.median(np.diff(idx) / FS))


print("=" * 72)
print("A. CARA 'DIKALIKAN': RPM = jumlah puncak x 60 / durasi")
print("   Galat ini murni matematika (kuantisasi), bukan noise.")
print("=" * 72)
print(f"{'RPM asli':>9}" + "".join(f"{f'{w}s':>16}" for w in (5, 10, 15, 30)))
for bpm in LAJU:
    baris = f"{bpm:>9}"
    for W in (5, 10, 15, 30):
        # jumlah napas yang sebenarnya terjadi dalam W detik
        siklus = bpm / 60.0 * W
        n_puncak = max(1, round(siklus))
        rpm_tebak = n_puncak * 60.0 / W
        galat = abs(rpm_tebak - bpm)
        baris += f"{rpm_tebak:>8.0f} ({galat:>4.1f})"
    print(baris)
print("Kurung = galat dalam RPM.")

print()
print("Resolusi cara ini per jendela:")
for W in (5, 10, 15, 30):
    print(f"  {W:>2} s -> satu puncak bernilai {60/W:>5.1f} RPM; "
          f"galat maksimum +-{60/W/2:>4.1f} RPM")

print()
print("=" * 72)
print("B. CARA INTERVAL: RPM = 60 / median(interval)  [yang dipakai aplikasi]")
print("=" * 72)


def uji_interval(dur, mode, head=0, tail=0):
    """mode: 'ideal' (filter di sinyal panjang) | 'kausal' (filter satu arah)."""
    rng = np.random.default_rng(SEED)
    errs, gagal, total, nint = [], 0, 0, []
    for bpm in LAJU:
        for _ in range(N):
            total += 1
            if mode == 'ideal':
                panjang = 120
                y = sinyal(bpm, panjang, rng)
                f = sg.sosfiltfilt(SOS, y)
                a = int(round(head * FS))
                b = len(f) - int(round(tail * FS))
                seg = f[a:b]
                if len(seg) < int(dur * FS):
                    gagal += 1
                    continue
                seg = seg[:int(dur * FS)]
            else:
                y = sinyal(bpm, dur, rng)
                f = sg.sosfilt(SOS, y)          # kausal: hanya data lampau
                seg = f[int(2.0 * FS):]          # buang transien awal singkat
            idx = puncak(seg)
            if len(idx) < 2:
                gagal += 1
                continue
            r = rpm_interval(idx)
            if r is None:
                gagal += 1
                continue
            errs.append(abs(r - bpm))
            nint.append(len(idx) - 1)
    e = np.array(errs) if errs else np.array([np.nan])
    return {
        'mae': float(np.nanmean(e)),
        'p90': float(np.nanquantile(e, 0.90)),
        'maks': float(np.nanmax(e)),
        'gagal': gagal,
        'total': total,
        'interval_rata': float(np.mean(nint)) if nint else 0.0,
    }


print(f"{'data':>6}{'filter':>9}{'MAE':>8}{'p90':>8}{'maks':>8}{'gagal':>9}{'interval':>10}")
for dur in (5, 10, 15, 20, 25, 41):
    for mode in ('kausal', 'ideal'):
        head, tail = (8, 8) if mode == 'ideal' and dur > 16 else (0, 0)
        h = uji_interval(dur, mode, head, tail)
        print(f"{dur:>5}s{mode:>9}{h['mae']:>8.2f}{h['p90']:>8.2f}"
              f"{h['maks']:>8.2f}{h['gagal']:>6}/{h['total']:<3}"
              f"{h['interval_rata']:>10.1f}")

print()
print("Catatan: mode 'ideal' memakai filter dua arah penuh (butuh masa depan),")
print("'kausal' hanya data lampau. 'interval' = rata-rata jumlah interval yang")
print("tersedia untuk menghitung median.")

print()
print("=" * 72)
print("C. KESIMPULAN YANG DIDUKUNG ANGKA")
print("=" * 72)
h5 = uji_interval(5, 'kausal')
h10 = uji_interval(10, 'kausal')
h15 = uji_interval(15, 'kausal')
h41 = uji_interval(41, 'ideal', 8, 8)

print(f"5 s kausal   : MAE {h5['mae']:.2f}, gagal {h5['gagal']}/{h5['total']}, "
      f"interval rata-rata {h5['interval_rata']:.1f}")
print(f"10 s kausal  : MAE {h10['mae']:.2f}, gagal {h10['gagal']}/{h10['total']}, "
      f"interval rata-rata {h10['interval_rata']:.1f}")
print(f"15 s kausal  : MAE {h15['mae']:.2f}, gagal {h15['gagal']}/{h15['total']}, "
      f"interval rata-rata {h15['interval_rata']:.1f}")
print(f"41 s resmi   : MAE {h41['mae']:.2f}, gagal {h41['gagal']}/{h41['total']}, "
      f"interval rata-rata {h41['interval_rata']:.1f}")
