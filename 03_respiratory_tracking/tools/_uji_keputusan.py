"""
UJI KEPUTUSAN: berapa margin tepi yang SEBENARNYA dibutuhkan pada 0,10 Hz?

Pada 0,05 Hz terbukti butuh margin ~20 s (galat tepi 0,49 px saat margin 10 s).
Pertanyaannya: apakah 0,10 Hz cukup dengan margin 5-10 s?
Itu yang menentukan latensi, karena respons ~= margin ekor + panjang window.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
A_NAPAS = 2.0

def sos(f_lo):
    return sg.butter(4, [f_lo, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x, s):
    return sg.sosfiltfilt(s, x)

# acuan panjang 600 s
n_ref = int(600*FS)
t_ref = np.arange(n_ref)/FS
# napas 12 RPM + drift, supaya realistis
x_ref = A_NAPAS*np.sin(2*np.pi*0.20*t_ref) + 45.0*np.sin(2*np.pi*0.02*t_ref)

def profil_galat(f_lo, buf, head, tail, win):
    s = sos(f_lo)
    y_ref = filt(x_ref, s)
    n_buf, n_win = int(buf*FS), int(win*FS)
    n_h = int(head*FS)
    errs = np.zeros(n_win); cnt = 0
    for k in range(14):
        start = int((180+k*7)*FS)
        seg = x_ref[start:start+n_buf]
        if len(seg) < n_buf: continue
        out = filt(seg, s)
        w = out[n_h:n_h+n_win]
        ref = y_ref[start+n_h:start+n_h+n_win]
        errs += np.abs(w-ref); cnt += 1
    e = errs/cnt
    return {
        'rmse': float(np.sqrt(np.mean(e**2))),
        'bad': float(100*np.mean(e > 0.10*A_NAPAS)),
        'awal': float(np.max(e[:int(5*FS)])),
        'akhir': float(np.max(e[-int(5*FS):])),
    }

print("="*92)
print("A. GALAT TEPI vs MARGIN, pada cutoff 0,10 Hz (napas 12 RPM, amplitudo 2 px)")
print("="*92)
print(f"{'head':>6}{'tail':>6}{'buffer':>8}{'awal 5s':>10}{'akhir 5s':>10}{'%buruk':>9}{'RMSE':>9}")
for m in [3, 5, 8, 10, 15, 20]:
    buf = m + 30 + m
    r = profil_galat(0.10, buf, m, m, 30)
    print(f"{m:>6}{m:>6}{buf:>8}{r['awal']:>10.3f}{r['akhir']:>10.3f}{r['bad']:>8.1f}%{r['rmse']:>9.3f}")

print()
print("="*92)
print("B. PERBANDINGAN LANGSUNG: margin yang dibutuhkan tiap cutoff")
print("="*92)
print(f"{'cutoff':>8}{'margin':>8}{'buffer':>8}{'awal 5s':>10}{'akhir 5s':>10}{'%buruk':>9}{'status':>10}")
for f_lo in [0.05, 0.10]:
    for m in [5, 10, 15, 20]:
        buf = m + 30 + m
        r = profil_galat(f_lo, buf, m, m, 30)
        ok = "BERSIH" if r['bad'] < 2.0 else ("cukup" if r['bad'] < 10 else "BURUK")
        print(f"{f_lo:>8.2f}{m:>8}{buf:>8}{r['awal']:>10.3f}{r['akhir']:>10.3f}{r['bad']:>8.1f}%{ok:>10}")
    print()

print("="*92)
print("C. TOTAL LATENSI vs AKURASI untuk kandidat konfigurasi")
print("="*92)
print("  respons ~= margin_ekor + panjang_window (dari _uji_latensi.py)")
print()
print(f"{'konfigurasi':<40}{'buffer':>8}{'latensi':>9}{'6RPM amp':>10}{'MAE 12RPM':>11}")
for label, f_lo, m, win in [
    ("0,05 Hz, margin 20, win 30 (sekarang)", 0.05, 20, 30),
    ("0,05 Hz, margin 20, win 20", 0.05, 20, 20),
    ("0,10 Hz, margin 10, win 30", 0.10, 10, 30),
    ("0,10 Hz, margin 10, win 20", 0.10, 10, 20),
    ("0,10 Hz, margin 5,  win 30", 0.10, 5, 30),
    ("0,10 Hz, margin 5,  win 20", 0.10, 5, 20),
]:
    buf = m + win + m
    # amplitudo napas 6 RPM setelah filter
    n = int(200*FS); tt = np.arange(n)/FS
    x6 = A_NAPAS*np.sin(2*np.pi*0.10*tt)
    y6 = filt(x6, sos(f_lo))
    amp6 = np.max(np.abs(y6[int(70*FS):int(130*FS)]))
    # MAE pada 12 RPM
    errs = []
    rng = np.random.default_rng(1)
    for k in range(10):
        n2 = int(80*FS); t2 = np.arange(n2)/FS
        y = A_NAPAS*np.sin(2*np.pi*0.20*t2) + 0.6*rng.standard_normal(n2)
        y += 45*np.sin(2*np.pi*0.02*t2 + rng.uniform(0,6.28))
        f = filt(y, sos(f_lo))
        core = f[int(m*FS):len(f)-int(m*FS)]
        if len(core) < int(win*FS): continue
        seg = core[-int(win*FS):]
        p, _ = sg.find_peaks(seg, distance=int(1.2*FS), prominence=0.35*np.std(seg))
        if len(p) >= 2:
            est = 60.0/np.mean(np.diff(p)/FS)
            errs.append(abs(est-12))
    mae = np.mean(errs) if errs else np.nan
    print(f"{label:<40}{buf:>8}{m+win:>8}s{amp6:>10.3f}{mae:>11.3f}")
