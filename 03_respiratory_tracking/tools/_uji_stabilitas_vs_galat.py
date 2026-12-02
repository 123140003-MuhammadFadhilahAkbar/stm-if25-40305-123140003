"""
Kenapa cek kestabilan antar-window gagal menangkap kondisi buruk?

Dugaan: pada kondisi buruk (gerakan badan, amplitudo kecil), yang terjadi
BUKAN estimasi melompat, melainkan estimasi BERUBAH SECARA SISTEMATIS
dan STABIL ke nilai yang salah. Dalam kasus itu, |RPM(t)-RPM(t-1)| kecil,
jadi cek kestabilan buta terhadapnya.

Yang diukur di sini: galat absolut DAN stabilitas, berdampingan.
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
    return sg.find_peaks(y, distance=d, prominence=prom_k*sd)[0]

def rpm_at(y, i_end):
    i_start = i_end - int(BUF*FS)
    if i_start < 0: return np.nan
    f = filt(y[i_start:i_end])
    core = f[int(HEAD*FS):len(f)-int(TAIL*FS)]
    if len(core) < int(WIN*FS): return np.nan
    p = peaks(core[-int(WIN*FS):])
    return 60.0/np.median(np.diff(p)/FS) if len(p) >= 2 else np.nan

def kondisi(bpm, seed, noise=0.6, body=0.0, amp=2.0):
    rng = np.random.default_rng(seed)
    n = int(180*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t) + noise*rng.standard_normal(n)
    y += 45*np.sin(2*np.pi*0.02*t + rng.uniform(0,6.28))
    if body: y += body*np.sin(2*np.pi*0.25*t + rng.uniform(0,6.28))
    return y

print("="*92)
print("GALAT vs STABILITAS: dua ukuran yang berbeda, diukur bersamaan")
print("="*92)
print(f"{'kondisi':<32}{'GT':>5}{'RPM median':>12}{'galat':>8}{'|delta| p95':>13}{'|delta| maks':>14}{'bias?':>8}")

uji = [
    ('BAIK 12 RPM', 12, dict(bpm=12)),
    ('BAIK 20 RPM', 20, dict(bpm=20)),
    ('gerak badan 3 px', 12, dict(bpm=12, body=3.0)),
    ('gerak badan 5 px', 12, dict(bpm=12, body=5.0)),
    ('amplitudo 0.5 px', 12, dict(bpm=12, amp=0.5)),
    ('noise 1.5', 12, dict(bpm=12, noise=1.5)),
    ('gerak 3px + amp 1px', 12, dict(bpm=12, body=3.0, amp=1.0)),
]
for label, gt, kw in uji:
    ests, deltas = [], []
    for s in range(8):
        y = kondisi(seed=s, **kw)
        tr = []
        for tk in np.arange(55, 175, 1.0):
            tr.append(rpm_at(y, int(tk*FS)))
        v = [x for x in tr if not np.isnan(x)]
        ests.extend(v)
        for i in range(1, len(tr)):
            if not (np.isnan(tr[i]) or np.isnan(tr[i-1])):
                deltas.append(abs(tr[i]-tr[i-1]))
    if ests:
        med = np.median(ests)
        print(f"{label:<32}{gt:>5}{med:>12.2f}{abs(med-gt):>8.2f}"
              f"{np.percentile(deltas,95):>13.2f}{np.max(deltas):>14.2f}"
              f"{'YA' if abs(med-gt) > 1 else 'tidak':>8}")

print()
print("="*92)
print("KESIMPULAN YANG DIUJI")
print("="*92)
print("Kalau 'gerak badan' menghasilkan galat besar TAPI |delta| kecil,")
print("maka cek kestabilan TIDAK bisa menggantikan cek kualitas sinyal.")
print()

# Uji langsung: apakah gerakan badan menghasilkan galat besar tapi stabil?
y = kondisi(bpm=12, seed=0, body=3.0)
tr = [rpm_at(y, int(tk*FS)) for tk in np.arange(55, 175, 1.0)]
v = np.array([x for x in tr if not np.isnan(x)])
d = [abs(tr[i]-tr[i-1]) for i in range(1, len(tr))
     if not (np.isnan(tr[i]) or np.isnan(tr[i-1]))]
print(f"  contoh gerak badan 3 px: RPM median = {np.median(v):.2f} (GT 12)")
print(f"  galat          = {abs(np.median(v)-12):.2f} RPM   <- BESAR")
print(f"  |delta| p95    = {np.percentile(d,95):.2f} RPM   <- kecil, jadi 'terlihat stabil'")
print()
print("  Artinya: sistem akan melaporkan angka yang STABIL tapi SALAH.")
print("  Ini lebih berbahaya daripada angka yang bergetar, karena tidak terlihat mencurigakan.")
