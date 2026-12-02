"""
Validasi konfigurasi final Paduka: 0,10 Hz | margin 8 s | window 25 s.
Sekaligus uji apakah minPeaks=3 tercapai pada napas lambat (6-8 RPM).
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
HEAD, TAIL, WIN = 8, 8, 25
BUF = HEAD + WIN + TAIL

def filt(x): return sg.sosfiltfilt(SOS, x)

def peaks(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s*FS)))
    sd = np.std(y)
    if sd <= 0: return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx

def base(bpm, dur, seed, amp=2.0, drift=45.0, noise=0.6):
    rng = np.random.default_rng(seed)
    n = int(dur*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t) + noise*rng.standard_normal(n)
    y += drift*np.sin(2*np.pi*0.02*t + rng.uniform(0,6.28))
    return y

def analisis(y):
    f = filt(y)
    core = f[int(HEAD*FS):len(f)-int(TAIL*FS)]
    if len(core) < int(WIN*FS): return np.nan, 0
    seg = core[-int(WIN*FS):]
    p = peaks(seg)
    if len(p) < 2: return np.nan, len(p)
    return 60.0/np.median(np.diff(p)/FS), len(p)

print("="*84)
print(f"KONFIGURASI: 0,10-0,70 Hz | margin {HEAD}/{TAIL} | window {WIN} | buffer {BUF} s")
print(f"Latensi teoretis = margin ekor + window = {TAIL+WIN} s")
print("="*84)
print(f"{'RPM':>4}{'siklus/25s':>12}{'MAE':>9}{'galat maks':>12}{'puncak min':>12}{'gagal':>8}")
for bpm in [6, 7, 8, 10, 12, 15, 20, 30, 42]:
    errs, npk, fail = [], [], 0
    for s in range(20):
        y = base(bpm, BUF + 10, s)
        est, n = analisis(y)
        npk.append(n)
        if np.isnan(est): fail += 1
        else: errs.append(abs(est - bpm))
    mae = np.mean(errs) if errs else np.nan
    mx = np.max(errs) if errs else np.nan
    siklus = WIN * bpm / 60
    print(f"{bpm:>4}{siklus:>12.2f}{mae:>9.3f}{mx:>12.3f}{min(npk):>12}{fail:>5}/20")

print()
print("="*84)
print("WAKTU RESPONS: 12 -> 30 RPM, diperbarui tiap 1 s")
print("="*84)
lat = []
for s in range(10):
    y = np.concatenate([base(12, 80, s), base(30, 70, s + 100)])
    t_change = 80.0
    hasil = []
    for tk in np.arange(t_change, 150, 1.0):
        i_end = int(tk*FS); i_start = i_end - int(BUF*FS)
        if i_start < 0: continue
        f = filt(y[i_start:i_end])
        core = f[int(HEAD*FS):len(f)-int(TAIL*FS)]
        if len(core) < int(WIN*FS): continue
        p = peaks(core[-int(WIN*FS):])
        est = 60.0/np.median(np.diff(p)/FS) if len(p) >= 2 else np.nan
        hasil.append((tk-t_change, est))
    first = None
    for j, (dt, e) in enumerate(hasil):
        if not np.isnan(e) and abs(e-30) <= 2:
            if all((not np.isnan(x)) and abs(x-30) <= 2 for _, x in hasil[j:]):
                first = dt; break
    if first is not None: lat.append(first)
print(f"  median waktu respons = {np.median(lat):.0f} s  ({len(lat)}/10 berhasil)")
print(f"  teoretis margin+window = {TAIL+WIN} s")

print()
print("="*84)
print("BIAYA: amplitudo napas 6 RPM yang tersisa pada 0,10 Hz")
print("="*84)
n = int(200*FS); t = np.arange(n)/FS
x6 = 2.0*np.sin(2*np.pi*0.10*t)
y6 = filt(x6)
print(f"  masukan 2,000 px -> tersisa {np.max(np.abs(y6[int(70*FS):int(130*FS)])):.3f} px")
