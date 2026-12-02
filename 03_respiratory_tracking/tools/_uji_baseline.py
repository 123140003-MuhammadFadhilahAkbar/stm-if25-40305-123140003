"""
Uji konfigurasi baseline Paduka PERSIS:
buffer 60 s, buang 10 s awal + 10 s akhir, ambil 30 s terakhir area valid.
Juga uji usulan Paduka: RPM dari rata-rata interval antar-peak
(vs hitung jumlah peak dikali 60/window).
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')
print("Rancangan: Butterworth bandpass N=4, 0.05-0.70 Hz, fs=25, sosfiltfilt")
print(f"Jumlah seksi SOS: {SOS.shape[0]}\n")

def filt(x):
    return sg.sosfiltfilt(SOS, x)

def peaks(y, min_dist_s=1.2, prom_k=0.35):
    d = max(1, int(round(min_dist_s * FS)))
    sd = np.std(y)
    if sd <= 0:
        return np.array([], dtype=int)
    idx, _ = sg.find_peaks(y, distance=d, prominence=prom_k * sd)
    return idx

def rpm_interval(y):
    """Rata-rata interval antar-peak (usulan Paduka)."""
    p = peaks(y)
    if len(p) < 2:
        return np.nan, len(p)
    intervals = np.diff(p) / FS
    if np.any(intervals <= 0):
        return np.nan, len(p)
    return 60.0 / np.mean(intervals), len(p)

def rpm_count(y, win_sec):
    """Cara naif: jumlah peak * 60 / window."""
    p = peaks(y)
    return p, (60.0 * len(p) / win_sec if len(p) else np.nan)

def make(bpm, dur, seed, amp=2.0, drift=45.0, noise=0.6, body=None):
    rng = np.random.default_rng(seed)
    n = int(dur * FS); t = np.arange(n) / FS
    x = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    x += drift * np.sin(2 * np.pi * 0.02 * t + rng.uniform(0, 6.28))
    x += 1.5 * (t / dur)
    x += noise * rng.standard_normal(n)
    if body:
        x += body * np.sin(2 * np.pi * 0.25 * t + rng.uniform(0, 6.28))
    return x

# --- sinyal acuan panjang untuk menilai kebenaran bagian dalam ---
ref_dur = 600.0
n_ref = int(ref_dur * FS)
t_ref = np.arange(n_ref) / FS
x_ref = (2.0 * np.sin(2 * np.pi * 0.10 * t_ref)
         + 45.0 * np.sin(2 * np.pi * 0.02 * t_ref))
y_ref = filt(x_ref)

print("=" * 80)
print("A. KONFIGURASI PADUKA: buffer 60, buang 10+10, window 30")
print("=" * 80)

def uji_margin(buf, dh, dt, win, trials_shift=12):
    """Geser potongan acuan supaya tidak bergantung satu fasa."""
    n_buf, n_win = int(buf * FS), int(win * FS)
    rmse_all, bad_all, amp_all = [], [], []
    for k in range(trials_shift):
        start = int((200 + k * 7) * FS)
        bufseg = x_ref[start:start + n_buf]
        out = filt(bufseg)
        core = out[int(dh * FS):n_buf - int(dt * FS)]
        if len(core) < n_win:
            continue
        w = core[-n_win:]
        i_end = start + n_buf - int(dt * FS)
        ref = y_ref[i_end - n_win:i_end]
        e = w - ref
        rmse_all.append(np.sqrt(np.mean(e ** 2)))
        bad_all.append(100 * np.mean(np.abs(e) > 0.2))
        amp_all.append(np.max(np.abs(w)))
    return np.mean(rmse_all), np.mean(bad_all), np.mean(amp_all)

print(f"{'buffer':>7}{'kepala':>9}{'ekor':>7}{'window':>8}{'RMSE':>9}{'%buruk':>9}{'amp':>8}")
for buf, dh, dt, win in [
    (60, 10, 10, 30),   # <- konfigurasi Paduka
    (60, 10, 15, 30),
    (60, 10, 20, 30),
    (60, 5, 10, 30),
    (60, 8, 12, 30),
    (70, 10, 10, 30),
    (90, 10, 20, 30),
]:
    r, b, a = uji_margin(buf, dh, dt, win)
    tag = "  <- PADUKA" if (buf, dh, dt, win) == (60, 10, 10, 30) else ""
    print(f"{buf:>7}{dh:>9}{dt:>7}{win:>8}{r:>9.3f}{b:>8.1f}%{a:>8.2f}{tag}")

print("\n'%buruk' = persentase sampel yang galatnya >10% amplitudo napas (0.2 px).")
print("Amplitudo acuan di bagian tengah = 2.017 px.")

print()
print("=" * 80)
print("B. RPM: interval antar-peak vs hitung-peak-dikali-60/window")
print("=" * 80)
print(f"{'RPM':>5}{'window':>8}{'MAE interval':>15}{'MAE hitung':>13}{'selisih':>10}")
for bpm in [6, 12, 20, 30, 42]:
    win = 30.0
    ei, ec = [], []
    for s in range(25):
        x = make(bpm, 125, s)
        y = filt(x)
        core = y[int(10 * FS):len(y) - int(10 * FS)]
        seg = core[-int(win * FS):]
        est, _ = rpm_interval(seg)
        _, estc = rpm_count(seg, win)
        if not np.isnan(est):
            ei.append(abs(est - bpm))
        if not np.isnan(estc):
            ec.append(abs(estc - bpm))
    mi, mc = (np.mean(ei) if ei else np.nan), (np.mean(ec) if ec else np.nan)
    print(f"{bpm:>5}{win:>7}s{mi:>15.2f}{mc:>13.2f}{mc - mi:>+10.2f}")

print("\n(selisih positif = cara hitung-peak lebih buruk daripada interval)")

print()
print("=" * 80)
print("C. PANJANG WINDOW: apakah 30 s memang lebih baik dari 20 s di TEPI rentang?")
print("=" * 80)
print(f"{'RPM':>5}" + "".join(f"{w:>9}s" for w in [15, 20, 30, 45]))
for bpm in [6, 8, 12, 20, 30, 42]:
    line = f"{bpm:>5}"
    for win in [15, 20, 30, 45]:
        errs = []
        for s in range(20):
            x = make(bpm, 125, s)
            y = filt(x)
            core = y[int(10 * FS):len(y) - int(10 * FS)]
            n_win = int(win * FS)
            if len(core) < n_win:
                errs.append(np.nan); continue
            seg = core[-n_win:]
            est, _ = rpm_interval(seg)
            errs.append(abs(est - bpm) if not np.isnan(est) else np.nan)
        a = np.array(errs, float); ok = a[~np.isnan(a)]
        fail = int(np.sum(np.isnan(a)))
        line += f"{(np.mean(ok) if len(ok) else np.nan):>9.2f}" + ("*" if fail else " ")
    print(line)

print("\n(* = ada percobaan yang gagal mendapat 2 peak)")
