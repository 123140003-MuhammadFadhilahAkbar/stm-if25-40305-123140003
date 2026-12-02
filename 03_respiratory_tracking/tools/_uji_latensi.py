"""
Uji keputusan: batas bawah filter 0,05 Hz vs 0,10 Hz.
Fokus pada RESPONS terhadap perubahan kecepatan napas, bukan hanya akurasi statis.

Skenario: 80 s napas 12 RPM, lalu berubah mendadak ke 30 RPM.
Diukur: berapa detik sampai angka yang ditampilkan masuk +-2 RPM dari 30.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0

def desain(f_lo):
    return sg.butter(4, [f_lo, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x, sos):
    return sg.sosfiltfilt(sos, x)

def peaks(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s*FS)))
    sd = np.std(y)
    if sd <= 0:
        return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx

def rpm_mean(y):
    p = peaks(y)
    if len(p) < 2: return np.nan, len(p)
    return 60.0/np.mean(np.diff(p)/FS), len(p)

def rpm_median(y):
    p = peaks(y)
    if len(p) < 2: return np.nan, len(p)
    return 60.0/np.median(np.diff(p)/FS), len(p)

def rpm_fft(y, lo=0.10, hi=0.70):
    n = len(y)
    if n < 64: return np.nan
    m = np.mean(y); w = np.hanning(n)
    spec = np.abs(np.fft.rfft((y-m)*w, n*4))
    f = np.fft.rfftfreq(n*4, 1/FS)
    band = (f >= lo) & (f <= hi)
    if not np.any(band): return np.nan
    return 60.0*f[band][np.argmax(spec[band])]

def sinyal(bpm_seg, dur_seg, seed, amp=2.0, drift=45.0, noise=0.6, body=0.0):
    rng = np.random.default_rng(seed)
    out = []
    for (bpm, dur) in zip(bpm_seg, dur_seg):
        n = int(dur*FS); t = np.arange(n)/FS
        y = amp*np.sin(2*np.pi*(bpm/60)*t)
        y += noise*rng.standard_normal(n)
        if body: y += body*np.sin(2*np.pi*0.25*t + rng.uniform(0, 6.28))
        out.append(y)
    y = np.concatenate(out)
    t = np.arange(len(y))/FS
    y = y + drift*np.sin(2*np.pi*0.02*t + rng.uniform(0, 6.28))
    return y

def respons_waktu(f_lo, buf_sec, head, tail, win, target=30.0, tol=2.0, trials=8):
    """Berapa detik setelah perubahan sampai angka masuk toleransi dan tetap di sana."""
    sos = desain(f_lo)
    lag_list = []
    for s in range(trials):
        y = sinyal([12, 30], [80, 60], s)
        t_change = 80.0
        # evaluasi tiap 1 s, mulai dari t_change
        hasil = []
        for tk in np.arange(t_change, 140, 1.0):
            i_end = int(tk*FS)
            i_start = i_end - int(buf_sec*FS)
            if i_start < 0: continue
            seg = y[i_start:i_end]
            f = filt(seg, sos)
            a = int(head*FS); b = len(f) - int(tail*FS)
            core = f[a:b]
            if len(core) < int(win*FS): continue
            w = core[-int(win*FS):]
            est, n = rpm_mean(w)
            hasil.append((tk-t_change, est))
        # waktu pertama saat est masuk toleransi DAN tetap di dalamnya
        pertama = None
        for j, (dt, est) in enumerate(hasil):
            if not np.isnan(est) and abs(est-target) <= tol:
                sisa = [e for _, e in hasil[j:]]
                if all((not np.isnan(e)) and abs(e-target) <= tol for e in sisa):
                    pertama = dt
                    break
        if pertama is not None:
            lag_list.append(pertama)
    return (np.median(lag_list) if lag_list else np.nan), len(lag_list), trials

print("="*84)
print("A. WAKTU RESPONS: napas 12 RPM -> 30 RPM pada t=80 s (median 8 undian)")
print("="*84)
print(f"{'konfigurasi':<44}{'respons':>10}{'berhasil':>10}")
konfig = [
    ("0,05 Hz | buf70 20/20 win30", 0.05, 70, 20, 20, 30),
    ("0,05 Hz | buf50 10/10 win30", 0.05, 50, 10, 10, 30),
    ("0,10 Hz | buf70 20/20 win30", 0.10, 70, 20, 20, 30),
    ("0,10 Hz | buf46 08/08 win30", 0.10, 46, 8, 8, 30),
    ("0,10 Hz | buf40 05/05 win30", 0.10, 40, 5, 5, 30),
    ("0,10 Hz | buf35 05/05 win25", 0.10, 35, 5, 5, 25),
    ("0,10 Hz | buf30 05/05 win20", 0.10, 30, 5, 5, 20),
]
for label, flo, buf, h, t, w in konfig:
    med, ok, tot = respons_waktu(flo, buf, h, t, w)
    print(f"{label:<44}{med:>9.0f}s{ok:>7}/{tot}")

print()
print("="*84)
print("B. AKURASI STATIS: apakah 0,10 Hz merusak napas lambat?")
print("="*84)
print(f"{'RPM':>5}{'0,05 Hz MAE':>14}{'0,10 Hz MAE':>14}{'selisih':>10}")
sos05, sos10 = desain(0.05), desain(0.10)
for bpm in [6, 7, 8, 10, 12, 20, 30, 42]:
    e05, e10 = [], []
    for s in range(15):
        y = sinyal([bpm], [80], s)
        for sos, acc in [(sos05, e05), (sos10, e10)]:
            f = filt(y, sos)
            core = f[int(20*FS):len(f)-int(20*FS)]
            if len(core) < int(30*FS): continue
            est, _ = rpm_mean(core[-int(30*FS):])
            if not np.isnan(est): acc.append(abs(est-bpm))
    m05 = np.mean(e05) if e05 else np.nan
    m10 = np.mean(e10) if e10 else np.nan
    print(f"{bpm:>5}{m05:>14.3f}{m10:>14.3f}{m10-m05:>+10.3f}")

print()
print("="*84)
print("C. AMPLITUDO TERSISA pada napas lambat (penyebab potensial kegagalan)")
print("="*84)
print(f"{'RPM':>5}{'f(Hz)':>8}{'0,05 Hz':>10}{'0,10 Hz':>10}")
for bpm in [6, 8, 10, 12]:
    f0 = bpm/60
    n = int(200*FS); t = np.arange(n)/FS
    x = 2.0*np.sin(2*np.pi*f0*t)
    for lab, sos in [("0,05", sos05), ("0,10", sos10)]:
        y = filt(x, sos)
        a = int(70*FS); b = int(130*FS)
        amp = np.max(np.abs(y[a:b]))
        if lab == "0,05": v05 = amp
        else: v10 = amp
    print(f"{bpm:>5}{f0:>8.3f}{v05:>10.3f}{v10:>10.3f}")

print()
print("="*84)
print("D. MEDIAN vs MEAN interval (ketahanan terhadap puncak hilang/ganda)")
print("="*84)
print(f"{'RPM':>5}{'mean MAE':>11}{'median MAE':>12}{'mean maks':>11}{'median maks':>13}")
for bpm in [6, 12, 20, 30, 42]:
    em, ed = [], []
    for s in range(20):
        y = sinyal([bpm], [80], s)
        f = filt(y, sos05)
        core = f[int(20*FS):len(f)-int(20*FS)]
        seg = core[-int(30*FS):]
        a, _ = rpm_mean(seg); b, _ = rpm_median(seg)
        if not np.isnan(a): em.append(abs(a-bpm))
        if not np.isnan(b): ed.append(abs(b-bpm))
    print(f"{bpm:>5}{np.mean(em):>11.3f}{np.mean(ed):>12.3f}{np.max(em):>11.3f}{np.max(ed):>13.3f}")

print()
print("="*84)
print("E. CEK SILANG FFT: apakah bisa mendeteksi estimasi puncak yang salah?")
print("="*84)
print(f"{'RPM':>5}{'puncak':>9}{'FFT':>9}{'selisih':>9}{'perlu ditolak?':>15}")
for bpm in [6, 12, 20, 30, 42]:
    for s in range(3):
        y = sinyal([bpm], [80], s)
        f = filt(y, sos05)
        core = f[int(20*FS):len(f)-int(20*FS)]
        seg = core[-int(30*FS):]
        rp, _ = rpm_mean(seg); rf = rpm_fft(seg)
        diff = abs(rp-rf) if not (np.isnan(rp) or np.isnan(rf)) else np.nan
        if s == 0:
            print(f"{bpm:>5}{rp:>9.2f}{rf:>9.2f}{diff:>9.2f}{'ya' if diff>5 else 'tidak':>15}")
