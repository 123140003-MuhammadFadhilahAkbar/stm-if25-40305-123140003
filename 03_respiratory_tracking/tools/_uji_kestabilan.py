"""
Menentukan ambang cek kestabilan antar-window DARI DATA.

Gagasan: estimasi diperbarui tiap 1 s dengan window bergeser. Pada napas
yang benar-benar stabil, estimasi berurutan hanya boleh berubah sedikit
(karena window tumpang tindih 24/25 detik). Pada kondisi buruk (sinyal
lemah, puncak hilang, gerakan badan), estimasi melompat.

Diukur: sebaran |RPM(t) - RPM(t-1)| pada kondisi BAIK vs kondisi BURUK.
Ambang dipilih di antara keduanya, bukan ditebak.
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

def rpm_at(y, i_end):
    """Estimasi pada saat i_end (indeks sampel)."""
    i_start = i_end - int(BUF*FS)
    if i_start < 0: return np.nan, 0
    f = filt(y[i_start:i_end])
    core = f[int(HEAD*FS):len(f)-int(TAIL*FS)]
    if len(core) < int(WIN*FS): return np.nan, 0
    p = peaks(core[-int(WIN*FS):])
    if len(p) < 2: return np.nan, len(p)
    return 60.0/np.median(np.diff(p)/FS), len(p)

def jejak(y, t_mulai, t_selesai, step=1.0):
    """Deret estimasi tiap `step` detik."""
    out = []
    for tk in np.arange(t_mulai, t_selesai, step):
        r, n = rpm_at(y, int(tk*FS))
        out.append((tk, r, n))
    return out

def delta(jejak_):
    """|RPM(t) - RPM(t-1)| untuk pasangan yang keduanya valid."""
    d = []
    for i in range(1, len(jejak_)):
        a, b = jejak_[i-1][1], jejak_[i][1]
        if not (np.isnan(a) or np.isnan(b)):
            d.append(abs(b-a))
    return d

def sinyal_kondisi(bpm, seed, noise=0.6, body=0.0, amp=2.0, gaps=None):
    rng = np.random.default_rng(seed)
    dur = 180.0
    n = int(dur*FS); t = np.arange(n)/FS
    y = amp*np.sin(2*np.pi*(bpm/60)*t) + noise*rng.standard_normal(n)
    y += 45*np.sin(2*np.pi*0.02*t + rng.uniform(0,6.28))
    if body:
        y += body*np.sin(2*np.pi*0.25*t + rng.uniform(0,6.28))
    if gaps:
        for g0, glen in gaps:
            y[int(g0*FS):int((g0+glen)*FS)] = np.nan
    return y

def isi_celah(y):
    idx = np.arange(len(y)); good = ~np.isnan(y)
    return np.interp(idx, idx[good], y[good])

print("="*88)
print("SEBARAN PERUBAHAN ANTAR-WINDOW (|RPM t - RPM t-1|), update 1 s")
print("="*88)
print(f"{'kondisi':<34}{'median':>9}{'p90':>8}{'p99':>8}{'maks':>8}{'n':>6}")

hasil = {}
kondisi = [
    ('BAIK: 12 RPM, tanpa noise ekstra', dict(bpm=12, noise=0.6)),
    ('BAIK: 20 RPM', dict(bpm=20, noise=0.6)),
    ('BAIK: 30 RPM', dict(bpm=30, noise=0.6)),
    ('BAIK: 12 RPM noise 1.5', dict(bpm=12, noise=1.5)),
    ('BURUK: 12 RPM + gerak badan 3 px', dict(bpm=12, noise=0.6, body=3.0)),
    ('BURUK: 12 RPM + gerakan 5 px', dict(bpm=12, noise=0.6, body=5.0)),
    ('BURUK: 12 RPM, amplitudo 0.5 px', dict(bpm=12, noise=0.6, amp=0.5)),
    ('BURUK: 12 RPM, celah 3 s berulang', dict(bpm=12, noise=0.6, gaps=[(60,3),(90,3),(120,3)])),
]
for label, kw in kondisi:
    allv = []
    for s in range(6):
        y = sinyal_kondisi(seed=s, **kw)
        if kw.get('gaps'): y = isi_celah(y)
        tr = jejak(y, 55, 175)
        allv.extend(delta(tr))
    if allv:
        a = np.array(allv)
        hasil[label] = a
        print(f"{label:<34}{np.median(a):>9.2f}{np.percentile(a,90):>8.2f}"
              f"{np.percentile(a,99):>8.2f}{np.max(a):>8.2f}{len(a):>6}")

print()
print("="*88)
print("KANDIDAT AMBANG: mana yang memisahkan BAIK dan BURUK?")
print("="*88)
baik = np.concatenate([v for k, v in hasil.items() if k.startswith('BAIK')])
buruk = np.concatenate([v for k, v in hasil.items() if k.startswith('BURUK')])
print(f"  BAIK  : n={len(baik):5}  p95={np.percentile(baik,95):5.2f}  p99={np.percentile(baik,99):5.2f}  maks={np.max(baik):5.2f}")
print(f"  BURUK : n={len(buruk):5}  p50={np.median(buruk):5.2f}  p95={np.percentile(buruk,95):5.2f}  maks={np.max(buruk):5.2f}")
print()
print(f"{'ambang':>8}{'alarm palsu (BAIK)':>22}{'tertangkap (BURUK)':>21}")
for X in [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]:
    fp = 100*np.mean(baik > X)
    tp = 100*np.mean(buruk > X)
    print(f"{X:>8.1f}{fp:>21.1f}%{tp:>20.1f}%")
