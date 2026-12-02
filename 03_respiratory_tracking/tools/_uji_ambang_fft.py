"""
Uji ambang cek silang FFT (poin c).
Pertanyaan: berapa selisih |RPM_puncak - RPM_FFT| yang wajar pada sinyal bersih,
dan berapa yang muncul saat estimasi puncak rusak?

Diuji dua varian FFT:
  (1) FFT polos: puncak bin terdekat -> resolusi terbatas 1/T
  (2) FFT zero-padding 4x + interpolasi parabola -> puncak sub-bin
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x): return sg.sosfiltfilt(SOS, x)

def peaks(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s*FS)))
    sd = np.std(y)
    if sd <= 0: return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx

def rpm_peak(y):
    p = peaks(y)
    if len(p) < 2: return np.nan
    return 60.0/np.median(np.diff(p)/FS)

def rpm_fft_polos(y, lo=0.10, hi=0.70):
    n = len(y)
    if n < 64: return np.nan
    m = np.mean(y); w = np.hanning(n)
    spec = np.abs(np.fft.rfft((y-m)*w))
    f = np.fft.rfftfreq(n, 1/FS)
    band = (f >= lo) & (f <= hi)
    if not np.any(band): return np.nan
    return 60.0*f[band][np.argmax(spec[band])]

def rpm_fft_padam(y, lo=0.10, hi=0.70, pad=4):
    """zero-padding + interpolasi parabola pada puncak."""
    n = len(y)
    if n < 64: return np.nan
    m = np.mean(y); w = np.hanning(n)
    N = n*pad
    spec = np.abs(np.fft.rfft((y-m)*w, N))
    f = np.fft.rfftfreq(N, 1/FS)
    band = np.where((f >= lo) & (f <= hi))[0]
    if len(band) == 0: return np.nan
    k = band[np.argmax(spec[band])]
    # parabola pada log-amplitudo
    if k <= 0 or k >= len(spec)-1:
        return 60.0*f[k]
    a, b, c = np.log(spec[k-1]+1e-20), np.log(spec[k]+1e-20), np.log(spec[k+1]+1e-20)
    den = a - 2*b + c
    delta = 0.5*(a-c)/den if abs(den) > 1e-12 else 0.0
    delta = float(np.clip(delta, -0.5, 0.5))
    return 60.0*(f[k] + delta*(f[k+1]-f[k]))

def base(bpm, dur, seed, amp=2.0, drift=45.0, noise=0.6):
    rng = np.random.default_rng(seed)
    n = int(dur*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t) + noise*rng.standard_normal(n)
    y += drift*np.sin(2*np.pi*0.02*t + rng.uniform(0,6.28))
    return y

def siap(bpm, seed, win):
    y = base(bpm, win + 2*8 + 10, seed)
    f = filt(y)
    core = f[int(8*FS):len(f)-int(8*FS)]
    return core[-int(win*FS):]

def rusak_peaks(seg, mode):
    p = peaks(seg)
    if mode == 'hilang' and len(p) > 4:
        return np.delete(p, len(p)//2)
    if mode == 'ganda' and len(p) > 3:
        i = len(p)//2
        return np.insert(p, i, (p[i-1]+p[i])//2)
    return p

for WIN in [25, 20]:
    print("="*86)
    print(f"WINDOW {WIN} s  (resolusi FFT polos = 1/{WIN} = {60/WIN:.1f} RPM per bin)")
    print("="*86)
    print(f"{'RPM':>4} {'varian FFT':<12} {'kasus':<12}{'|puncak-FFT|':>14}{'maks':>8}")
    for bpm in [8, 12, 20, 30]:
        for vname, vfn in [('polos', rpm_fft_polos), ('padam+parab', rpm_fft_padam)]:
            for mode, label in [('bersih','bersih'), ('hilang','hilang 1'), ('ganda','ganda 1')]:
                diffs = []
                for s in range(15):
                    seg = siap(bpm, s, WIN)
                    p = rusak_peaks(seg, mode)
                    rp = 60.0/np.median(np.diff(p)/FS) if len(p) >= 2 else np.nan
                    rf = vfn(seg)
                    if not (np.isnan(rp) or np.isnan(rf)):
                        diffs.append(abs(rp-rf))
                if diffs:
                    md, mx = np.median(diffs), np.max(diffs)
                    print(f"{bpm:>4} {vname:<12} {label:<12}{md:>14.2f}{mx:>8.2f}")
                else:
                    print(f"{bpm:>4} {vname:<12} {label:<12}{'n/a':>14}{'':>8}")
        print()

print("="*86)
print("RINGKASAN: ambang mana yang memisahkan bersih vs rusak?")
print("="*86)
print(f"{'varian':<14}{'window':>8}{'maks bersih':>14}{'min rusak':>12}{'celah aman':>12}")
for vname, vfn in [('polos', rpm_fft_polos), ('padam+parab', rpm_fft_padam)]:
    for WIN in [25, 20]:
        bersih, rusak = [], []
        for bpm in [8, 12, 20, 30]:
            for mode in ['bersih', 'hilang', 'ganda']:
                for s in range(15):
                    seg = siap(bpm, s, WIN)
                    p = rusak_peaks(seg, mode)
                    rp = 60.0/np.median(np.diff(p)/FS) if len(p) >= 2 else np.nan
                    rf = vfn(seg)
                    if np.isnan(rp) or np.isnan(rf): continue
                    d = abs(rp-rf)
                    (bersih if mode == 'bersih' else rusak).append(d)
        if bersih and rusak:
            print(f"{vname:<14}{WIN:>7}s{np.max(bersih):>14.2f}{np.min(rusak):>12.2f}"
                  f"{('TERPISAH' if np.max(bersih) < np.min(rusak) else 'TUMPANG TINDIH'):>12}")
