"""
Hasilkan sinyal uji deterministik + hasil analisis Python, untuk dibandingkan
dengan JS pada DATA YANG SAMA PERSIS.

Ini penting: perbedaan angka sebelumnya bisa berasal dari sinyal berbeda,
bukan dari algoritma berbeda. Dengan satu berkas JSON, perbandingannya adil.
"""
import json
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
HEAD, TAIL, WIN = 8, 8, 25
BUF = HEAD + WIN + TAIL

def filt(x): return sg.sosfiltfilt(SOS, x)

def find_peaks_scipy(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s*FS)))
    sd = float(np.std(y))
    if sd <= 0:
        return np.array([], dtype=int), sd
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx, sd

def rpm_median(idx):
    if len(idx) < 2: return None
    iv = np.diff(idx)/FS
    return float(60.0/np.median(iv))

def buat_sinyal(bpm, seed, dur=80.0, amp=2.0, drift=45.0, noise=0.6):
    """Sama persis dengan buildBuffer() di tools/uji_analysis.mjs."""
    rng = np.random.default_rng(seed)
    n = int(dur*FS)
    t = np.arange(n)/FS
    # LCG harus identik dengan JS: pakai generator numpy, jadi JS TIDAK
    # mereproduksi noise-nya. Karena itu sinyal ditulis ke JSON.
    y = amp*np.sin(2*np.pi*(bpm/60)*t)
    y += drift*np.sin(2*np.pi*0.02*t + 0.7)
    y += 1.5*(t/dur)
    y += noise*rng.standard_normal(n)
    return t, y

def analisis(y):
    f = filt(y)
    n = len(f)
    a = int(HEAD*FS); b = n - int(TAIL*FS)
    core = f[a:b]
    winN = int(WIN*FS)
    if len(core) < winN:
        return None
    start = (len(core) - winN)//2
    seg = core[start:start+winN]
    idx, sd = find_peaks_scipy(seg)
    return {
        'nPeaks': int(len(idx)),
        'peaks': [int(i) for i in idx],
        'sd': sd,
        'minProm': 0.35*sd,
        'rpm': rpm_median(idx),
        'winFirst': float(seg[0]),
        'winLast': float(seg[-1]),
        'winMin': float(np.min(seg)),
        'winMax': float(np.max(seg)),
    }

kasus = []
for bpm in [6, 7, 8, 10, 12, 15, 20, 30, 42]:
    for seed in [0, 1, 2]:
        t, y = buat_sinyal(bpm, seed)
        hasil = analisis(y)
        kasus.append({
            'bpm': bpm,
            'seed': seed,
            'n': len(y),
            'y': [round(float(v), 6) for v in y],
            'py': hasil,
        })

with open('tools/_sinyal_acuan.json', 'w') as fh:
    json.dump({'fs': FS, 'head': HEAD, 'tail': TAIL, 'win': WIN, 'kasus': kasus}, fh)

print(f"Ditulis: tools/_sinyal_acuan.json ({len(kasus)} kasus)")
print()
print(f"{'RPM':>4}{'seed':>5}{'puncak':>8}{'sd':>8}{'minProm':>9}{'RPM py':>9}")
for k in kasus:
    p = k['py']
    if p is None:
        print(f"{k['bpm']:>4}{k['seed']:>5}{'  -':>8}")
        continue
    rpm = f"{p['rpm']:.2f}" if p['rpm'] else "-"
    print(f"{k['bpm']:>4}{k['seed']:>5}{p['nPeaks']:>8}{p['sd']:>8.3f}{p['minProm']:>9.3f}{rpm:>9}")
