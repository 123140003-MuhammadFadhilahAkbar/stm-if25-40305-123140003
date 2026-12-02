"""
Uji MAE estimasi RPM: window 20 vs 30 detik, pada napas lambat 6 RPM.
Metrik: MAE terhadap ground truth, bukan 'kelihatan halus'.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x):
    return sg.sosfiltfilt(SOS, x)

def find_peaks_sig(y, fs, min_dist_s=0.8, prom_k=0.35):
    d = max(1, int(min_dist_s*fs))
    sd = np.std(y)
    if sd <= 0:
        return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx

def rpm_from_peaks(y, fs, **kw):
    p = find_peaks_sig(y, fs, **kw)
    if len(p) < 2:
        return np.nan, len(p)
    span = (p[-1]-p[0])/fs
    if span <= 0:
        return np.nan, len(p)
    return 60.0*(len(p)-1)/span, len(p)

def make_signal(bpm, dur, seed, amp=2.0, drift=45.0, noise=0.6):
    rng = np.random.default_rng(seed)
    n = int(dur*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t)
    y += drift*np.sin(2*np.pi*0.02*t + rng.uniform(0, 6.28))
    y += 1.5*(t/dur)
    y += noise*rng.standard_normal(n)
    return y

def uji_window(bpm, win_sec, buf_sec, drop_head, drop_tail, trials=25):
    errs = []; misses = 0
    for s in range(trials):
        total = buf_sec + 5.0
        x = make_signal(bpm, total, s)
        y = filt(x)
        core = y[int(drop_head*FS):len(y)-int(drop_tail*FS)]
        n_win = int(win_sec*FS)
        if len(core) < n_win:
            errs.append(np.nan); continue
        seg = core[-n_win:]
        est, npeak = rpm_from_peaks(seg, FS)
        if np.isnan(est):
            misses += 1; errs.append(np.nan)
        else:
            errs.append(abs(est-bpm))
    a = np.array(errs, dtype=float)
    ok = a[~np.isnan(a)]
    return {
        'mae': np.mean(ok) if len(ok) else np.nan,
        'max': np.max(ok) if len(ok) else np.nan,
        'fail': misses,
        'n': trials,
    }

print("="*78)
print("A. DAMPAK PANJANG WINDOW PADA NAPAS LAMBAT (6 RPM)")
print("   buffer 120 s, buang 10 s kepala + 20 s ekor, 25 percobaan")
print("="*78)
print(f"{'window':>8}{'MAE (RPM)':>12}{'galat maks':>12}{'gagal':>8}{'galat relatif':>15}")
for w in [10, 15, 20, 25, 30, 45, 60]:
    r = uji_window(6, w, 120, 10, 20)
    rel = 100*r['mae']/6 if not np.isnan(r['mae']) else np.nan
    print(f"{w:>7}s{r['mae']:>12.2f}{r['max']:>12.2f}{r['fail']:>5}/{r['n']}{rel:>14.0f}%")

print()
print("="*78)
print("B. HAL YANG SAMA UNTUK NAPAS NORMAL & CEPAT")
print("="*78)
print(f"{'RPM':>5}{'window':>8}{'MAE':>9}{'galat maks':>12}{'gagal':>8}")
for bpm in [12, 20, 30, 42]:
    for w in [20, 30]:
        r = uji_window(bpm, w, 120, 10, 20, trials=20)
        print(f"{bpm:>5}{w:>7}s{r['mae']:>9.2f}{r['max']:>12.2f}{r['fail']:>5}/{r['n']}")

print()
print("="*78)
print("C. EFEK MIN PEAK DISTANCE (window 30 s)")
print("="*78)
print(f"{'RPM':>5}" + "".join(f"{d:>10}s" for d in [0.6, 0.8, 1.0, 1.2, 1.43, 1.6]))
for bpm in [6, 12, 30, 42]:
    line = f"{bpm:>5}"
    for d in [0.6, 0.8, 1.0, 1.2, 1.43, 1.6]:
        errs = []
        for s in range(15):
            x = make_signal(bpm, 125, s)
            y = filt(x)
            core = y[int(10*FS):len(y)-int(20*FS)]
            seg = core[-int(30*FS):]
            est, _ = rpm_from_peaks(seg, FS, min_dist_s=d)
            errs.append(abs(est-bpm) if not np.isnan(est) else np.nan)
        a = np.array(errs, float); ok = a[~np.isnan(a)]
        line += f"{(np.mean(ok) if len(ok) else np.nan):>10.1f}"
    print(line)

print("\n(bukan detik; angka = MAE dalam RPM. NaN tidak ditampilkan sebagai 0.)")

print()
print("="*78)
print("D. APAKAH TORSO REFERENCE MEMBANTU? simulasi gerakan badan 0.25 Hz")
print("="*78)
print("Bahu bergerak: napas 0.20 Hz (2 px) + gerak badan 0.25 Hz (3 px)")
print("Torso bergerak: napas 0.20 Hz (1 px) + gerak badan 0.25 Hz (3 px) -- fase sama")
for label, use_ref in [("bahu rata-rata (L+R)/2", False), ("relatif torso (L+R)/2 - T", True)]:
    errs = []
    for s in range(20):
        rng = np.random.default_rng(s)
        n = int(125*FS); t = np.arange(n)/FS
        napas = 2.0*np.sin(2*np.pi*0.20*t)
        badan = 3.0*np.sin(2*np.pi*0.25*t + rng.uniform(0, 0.5))
        noise_L = 0.5*rng.standard_normal(n)
        shoulder = napas + badan + noise_L
        torso = 0.5*napas + badan + 0.5*rng.standard_normal(n)
        sig = shoulder - torso if use_ref else shoulder
        y = filt(sig)
        core = y[int(10*FS):len(y)-int(20*FS)]
        seg = core[-int(30*FS):]
        est, _ = rpm_from_peaks(seg, FS)
        errs.append(abs(est-12) if not np.isnan(est) else np.nan)
    a = np.array(errs, float); ok = a[~np.isnan(a)]
    print(f"  {label:<28} MAE = {np.mean(ok):5.2f} RPM  (GT 12 RPM, gagal {np.sum(np.isnan(a))}/20)")
