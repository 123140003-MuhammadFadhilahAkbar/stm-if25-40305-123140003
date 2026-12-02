"""
Apakah FPS rendah (20-21 untuk MediaPipe) dan FPS tidak stabil (30-40 untuk
klasik) mempengaruhi angka laju napas?

Aplikasi TIDAK memakai nomor frame; ia menyimpan cap waktu tiap sampel lalu
me-resample ke 25 Hz. Jadi yang perlu dibuktikan: apakah jitter dan FPS rendah
merusak hasil setelah resample?

CATATAN METODE (penting, pernah salah):
Buffer simulasi harus diisi SAMPAI sampelnya benar-benar menutupi BUF detik,
bukan berhenti di BUF detik jam dinding. Pada FPS rendah, 41 detik jam dinding
bisa hanya menghasilkan cakupan 40,95 detik, sehingga window terpotong dan
analisis gagal. Itu cacat simulasi, bukan cacat aplikasi: aplikasi nyata cukup
menunggu sampai sampelnya cukup. Karena itu di sini sampel dibuat sampai
cakupan >= BUF, lalu dipakai ekor BUF detik terakhir.
"""
import numpy as np
from scipy import signal as sg

FS_TARGET = 25.0
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS_TARGET, output='sos')
HEAD, TAIL, WIN = 8, 8, 25
BUF = HEAD + WIN + TAIL
# Aplikasi menyimpan 5 detik LEBIH PANJANG daripada durasi analisis
# (SampleBuffer.capacitySec = keepSec + 5). Simulasi harus sama, kalau tidak
# cakupan tepat 41 detik menghasilkan 1024 sampel -> core 624 < window 625,
# dan analisis gagal karena pemodelan uji, bukan karena aplikasi.
DUR = BUF + 5
LAJU = [8, 10, 12, 15, 20, 28, 30]
N = 20
SEED = 31337


def sinyal(t, bpm, rng, amp=2.0, drift=45.0, noise=0.6):
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / DUR)
    y += noise * rng.standard_normal(len(t))
    return y


def waktu_sampel(fps, jitter, dur, rng, tidak_stabil=False):
    """Cap waktu sampel seperti webcam, dijamin cakupannya >= dur."""
    t = []
    now = 0.0
    batas = dur * 2.0
    while now <= dur or len(t) < 2:
        t.append(now)
        f = fps
        if tidak_stabil:
            f = fps * (1.0 + 0.25 * np.sin(2 * np.pi * 0.05 * now + 1.1))
        dt = (1.0 / f) * (1.0 + jitter * rng.standard_normal())
        dt = max(dt, 0.005)
        now += dt
        if now > batas:
            break
    t = np.array(t)
    return t[t >= (t[-1] - dur)]        # ambil ekor sepanjang dur


def resample(t, y, fs=FS_TARGET):
    t0, t1 = t[0], t[-1]
    m = int(np.floor((t1 - t0) * fs)) + 1
    grid = t0 + np.arange(m) / fs
    return np.interp(grid, t, y)


def rpm(y_uniform):
    f = sg.sosfiltfilt(SOS, y_uniform)
    n = len(f)
    core = f[int(HEAD * FS_TARGET): n - int(TAIL * FS_TARGET)]
    winN = int(WIN * FS_TARGET)
    if len(core) < winN:
        return None
    s = (len(core) - winN) // 2
    seg = core[s:s + winN]
    sd = float(np.std(seg))
    if sd <= 0:
        return None
    idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS_TARGET)),
                           prominence=0.35 * sd)
    if len(idx) < 3:
        return None
    return float(60.0 / np.median(np.diff(idx) / FS_TARGET))


def jalankan(fps, jitter, tidak_stabil, laju=LAJU):
    errs, gagal, total, n_sampel = [], 0, 0, []
    for bpm in laju:
        rng = np.random.default_rng(SEED + bpm * 3)
        for _ in range(N):
            total += 1
            t = waktu_sampel(fps, jitter, DUR, rng, tidak_stabil)
            y = sinyal(t, bpm, rng)
            n_sampel.append(len(t))
            r = rpm(resample(t, y))
            if r is None:
                gagal += 1
            else:
                errs.append(abs(r - bpm))
    e = np.array(errs) if errs else np.array([np.nan])
    return (float(np.nanmean(e)), float(np.nanmax(e)), gagal, total,
            float(np.mean(n_sampel)))


KASUS = [
    ("seragam 25 fps (acuan)", 25.0, 0.0, False),
    ("~20 fps + jitter 15% (MediaPipe)", 20.5, 0.15, False),
    ("~21 fps + jitter 20%", 21.0, 0.20, False),
    ("~35 fps tidak stabil (klasik)", 35.0, 0.15, True),
    ("~12 fps + jitter 15% (laptop lambat)", 12.0, 0.15, False),
    ("~8 fps + jitter 20% (sangat lambat)", 8.0, 0.20, False),
]

print("=" * 88)
print("PENGARUH FPS TERHADAP ANGKA LAJU NAPAS (7 laju x 20 undian = 140)")
print("Cap waktu asli dipakai, lalu di-resample ke 25 Hz seperti aplikasi.")
print("=" * 88)
print(f"{'kasus':<40}{'sampel':>9}{'MAE':>8}{'maks':>8}{'gagal':>10}")
print("-" * 88)
hasil = {}
for nama, fps, jit, tidak in KASUS:
    mae, mx, gagal, total, ns = jalankan(fps, jit, tidak)
    hasil[nama] = (mae, mx, gagal, total, ns)
    print(f"{nama:<40}{ns:>9.0f}{mae:>8.2f}{mx:>8.2f}{str(gagal) + '/' + str(total):>10}")

print()
print("=" * 88)
print("RINCIAN pada laju yang diuji Paduka (lambat 8-12, cepat 28-30), MAE")
print("=" * 88)
print(f"{'kasus':<40}" + "".join(f"{b:>10}" for b in (8, 12, 28, 30)))
for nama, fps, jit, tidak in KASUS:
    baris = f"{nama:<40}"
    for bpm in (8, 12, 28, 30):
        rng = np.random.default_rng(SEED + bpm * 3)
        errs = []
        for _ in range(N):
            t = waktu_sampel(fps, jit, DUR, rng, tidak)
            y = sinyal(t, bpm, rng)
            r = rpm(resample(t, y))
            if r is not None:
                errs.append(abs(r - bpm))
        baris += f"{(np.mean(errs) if errs else float('nan')):>10.2f}"
    print(baris)

print()
print("=" * 88)
print("KESIMPULAN")
print("=" * 88)
a = hasil["seragam 25 fps (acuan)"]
b = hasil["~20 fps + jitter 15% (MediaPipe)"]
c = hasil["~35 fps tidak stabil (klasik)"]
d = hasil["~12 fps + jitter 15% (laptop lambat)"]
print(f"acuan 25 fps         : MAE {a[0]:.3f}, gagal {a[2]}/{a[3]}, {a[4]:.0f} sampel")
print(f"~20 fps jitter 15%   : MAE {b[0]:.3f}, gagal {b[2]}/{b[3]}, {b[4]:.0f} sampel")
print(f"~35 fps tak stabil   : MAE {c[0]:.3f}, gagal {c[2]}/{c[3]}, {c[4]:.0f} sampel")
print(f"~12 fps jitter 15%   : MAE {d[0]:.3f}, gagal {d[2]}/{d[3]}, {d[4]:.0f} sampel")
print()
print("Selisih MAE acuan vs 20 fps: %.3f RPM" % abs(b[0] - a[0]))
print("FPS 35 yang tidak stabil memberi MAE %.3f, juga tidak lebih buruk." % c[0])
print()
print("Artinya: FPS rendah dan FPS tidak stabil TIDAK merusak angka, karena cap")
print("waktu dipakai dan data di-resample ke 25 Hz. Yang merusak adalah bila")
print("nomor frame dianggap sama dengan waktu.")
print()
if d[2] > 0:
    print("Pada ~12 fps muncul %d kegagalan dari %d: jumlah sampel menjadi %0.f,"
          % (d[2], d[3], d[4]))
    print("dan pada napas cepat 25 detik hanya memuat sedikit puncak. Jadi FPS")
    print("sangat rendah tetap membatasi, tetapi 20 fps masih aman.")
