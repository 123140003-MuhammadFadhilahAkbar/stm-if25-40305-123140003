"""
Uji lanjutan untuk tiga keberatan Paduka:
  2. median vs mean interval -> diuji DENGAN puncak hilang/ganda
  3. cek silang FFT -> diuji pada estimasi yang sengaja dirusak
  4. celah data (tracking hilang) -> apa yang terjadi kalau di-interpolasi
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS05 = sg.butter(4, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x):
    return sg.sosfiltfilt(SOS05, x)

def peaks(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s*FS)))
    sd = np.std(y)
    if sd <= 0: return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k*sd)
    return idx

def rpm_mean(p):
    if len(p) < 2: return np.nan
    return 60.0/np.mean(np.diff(p)/FS)

def rpm_median(p):
    if len(p) < 2: return np.nan
    return 60.0/np.median(np.diff(p)/FS)

def rpm_fft(y, lo=0.10, hi=0.70):
    n = len(y)
    if n < 64: return np.nan
    m = np.mean(y); w = np.hanning(n)
    spec = np.abs(np.fft.rfft((y-m)*w, n*4))
    f = np.fft.rfftfreq(n*4, 1/FS)
    band = (f >= lo) & (f <= hi)
    if not np.any(band): return np.nan
    return 60.0*f[band][np.argmax(spec[band])]

def base_signal(bpm, dur, seed, amp=2.0, drift=45.0, noise=0.6):
    rng = np.random.default_rng(seed)
    n = int(dur*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t) + noise*rng.standard_normal(n)
    y += drift*np.sin(2*np.pi*0.02*t + rng.uniform(0,6.28))
    return y

def siapkan(bpm, seed):
    y = base_signal(bpm, 80, seed)
    f = filt(y)
    core = f[int(20*FS):len(f)-int(20*FS)]
    return core[-int(30*FS):]

print("="*86)
print("1. MEDIAN vs MEAN: kasus BERSIH, lalu dengan puncak HILANG dan GANDA")
print("="*86)
print(f"{'RPM':>4} {'kasus':<22}{'mean':>9}{'median':>9}{'FFT':>9}{'|mean-FFT|':>12}")
for bpm in [6, 12, 20, 30, 42]:
    for kasus in ['bersih', 'hilang 1 puncak', 'ganda 1 puncak']:
        em, ed, ef = [], [], []
        for s in range(12):
            seg = siapkan(bpm, s)
            p = peaks(seg)
            if kasus == 'hilang 1 puncak' and len(p) > 4:
                p = np.delete(p, len(p)//2)          # buang satu puncak
            elif kasus == 'ganda 1 puncak' and len(p) > 3:
                i = len(p)//2
                mid = (p[i-1]+p[i])//2               # sisipkan puncak palsu di antara
                p = np.insert(p, i, mid)
            em.append(rpm_mean(p)); ed.append(rpm_median(p)); ef.append(rpm_fft(seg))
        m, d, ff = np.nanmean(em), np.nanmean(ed), np.nanmean(ef)
        print(f"{bpm:>4} {kasus:<22}{m:>9.2f}{d:>9.2f}{ff:>9.2f}{abs(m-ff):>12.2f}")
    print()

print("="*86)
print("2. CEK SILANG FFT: berapa selisih yang muncul kalau estimasi puncak salah?")
print("="*86)
print(f"{'RPM':>4} {'kasus':<22}{'mean':>9}{'FFT':>9}{'selisih':>10}{'ambang 3':>11}{'ambang 5':>11}")
for bpm in [12, 20]:
    for kasus in ['bersih', 'hilang 1 puncak', 'ganda 1 puncak']:
        diffs = []
        for s in range(12):
            seg = siapkan(bpm, s)
            p = peaks(seg)
            if kasus == 'hilang 1 puncak' and len(p) > 4:
                p = np.delete(p, len(p)//2)
            elif kasus == 'ganda 1 puncak' and len(p) > 3:
                i = len(p)//2
                p = np.insert(p, i, (p[i-1]+p[i])//2)
            m = rpm_mean(p); ff = rpm_fft(seg)
            if not (np.isnan(m) or np.isnan(ff)): diffs.append(abs(m-ff))
        md = np.median(diffs) if diffs else np.nan
        print(f"{bpm:>4} {kasus:<22}{md:>10.2f}"
              f"{'tidak' if md <= 3 else 'YA':>11}{'tidak' if md <= 5 else 'YA':>11}")

print()
print("="*86)
print("3. CELAH DATA: tracking hilang 3 detik, diisi interpolasi linear")
print("="*86)
print("Sinyal napas 12 RPM. Celah di tengah window. Yang diukur: RPM dan bentuk sinyal.")
for label, gap_sec in [("tanpa celah", 0.0), ("celah 1 s", 1.0), ("celah 3 s", 3.0)]:
    errs = []
    for s in range(12):
        y = base_signal(12, 80, s)
        if gap_sec > 0:
            i0 = int(45*FS); n_gap = int(gap_sec*FS)
            y[i0:i0+n_gap] = np.nan              # tracking hilang
        # interpolasi linear seperti yang dilakukan resample()
        idx = np.arange(len(y))
        good = ~np.isnan(y)
        y_interp = np.interp(idx, idx[good], y[good])
        f = filt(y_interp)
        core = f[int(20*FS):len(f)-int(20*FS)]
        seg = core[-int(30*FS):]
        p = peaks(seg)
        est = rpm_mean(p)
        if not np.isnan(est): errs.append(abs(est-12))
    mae = np.mean(errs) if errs else np.nan
    print(f"  {label:<16} MAE = {mae:6.3f} RPM  ({len(errs)}/12 berhasil)")

print()
print("="*86)
print("4. RINGKASAN BIAYA LATENSI vs AKURASI (dari _uji_latensi.py)")
print("="*86)
print("  cutoff 0,05 Hz: napas 6 RPM utuh (2,000 px), drift -68 dB")
print("  cutoff 0,10 Hz: napas 6 RPM jadi 1,000 px (separuh), drift lebih dalam")
print("  Catatan: 0,10 Hz hanya merugikan pada 6 RPM; 7 RPM ke atas praktis sama.")
