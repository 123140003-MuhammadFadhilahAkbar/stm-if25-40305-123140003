"""
Uji rancangan Stage 3: geometri buffer, edge effect filtfilt, definisi filter,
dan window 20 vs 30 detik untuk napas lambat.

Semua angka yang keluar dari sini adalah hasil hitung, bukan klaim.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
print("=" * 74)
print("1. BAND-PASS BUTTERWORTH: definisi eksplisit")
print("=" * 74)

# Desain dari spesifikasi analog (bukan transformasi lowpass->bandpass),
# supaya orde prototype jelas: orde N band-pass = 2N kutub analog.
for N in (2, 4):
    sos = sg.butter(N, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')
    w, h = sg.sosfreqz(sos, worN=[0.02, 0.05, 0.10, 0.20, 0.70, 1.0], fs=FS)
    print(f"\nButterworth bandpass N={N}  fs={FS}  -> SOS shape {sos.shape} ({sos.shape[0]} seksi biquad)")
    for f, hh in zip(w, h):
        print(f"   f={f:5.2f} Hz : {20*np.log10(abs(hh)):8.2f} dB")

print("\nCatatan: 'N=4' di sini = orde prototype 4 -> 8 kutub analog -> 4 seksi SOS.")
print("Kalau dipakai filtfilt (maju+mundur), orde efektif menjadi 2x -> tanggapan kuadrat.")

print()
print("=" * 74)
print("2. GEOMETRI BUFFER: posisi window valid terhadap buffer")
print("=" * 74)

def bp_filtfilt(x, N=4, padlen=None):
    sos = sg.butter(N, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')
    return sg.sosfiltfilt(sos, x, padlen=padlen)

# Sinyal acuan panjang: 600 s supaya 'kebenaran' tepi tidak terpengaruh
dur_ref = 600.0
n_ref = int(dur_ref * FS)
t_ref = np.arange(n_ref) / FS
F_NAPAS, A_NAPAS = 0.10, 2.0        # napas paling lambat 6 RPM
F_DRIFT, A_DRIFT = 0.02, 45.0       # drift badan
x_ref = A_NAPAS*np.sin(2*np.pi*F_NAPAS*t_ref) + A_DRIFT*np.sin(2*np.pi*F_DRIFT*t_ref)
y_ref = bp_filtfilt(x_ref)

print(f"Sinyal acuan {dur_ref:.0f} s: napas 6 RPM (2 px @0.10 Hz) + drift 45 px @0.02 Hz")
print(f"Amplitudo napas setelah filter di bagian tengah: "
      f"{np.max(np.abs(y_ref[int(300*FS):int(320*FS)])):.3f} px\n")

def uji_geometri(buf_sec, win_sec, label):
    """Filter seluruh buffer, lalu ambil window terakhir; bandingkan dgn acuan."""
    n_buf = int(buf_sec*FS); n_win = int(win_sec*FS)
    start = int(250*FS)                      # ambil potongan dari tengah sinyal acuan
    buf = x_ref[start:start+n_buf]
    out = bp_filtfilt(buf)
    win = out[-n_win:]                        # window = win_sec terakhir buffer
    ref = y_ref[start+n_buf-n_win:start+n_buf]
    err = win - ref
    # di mana galat > 10% amplitudo napas?
    thr = 0.10*A_NAPAS
    bad = np.abs(err) > thr
    return {
        'label': label, 'buf': buf_sec, 'win': win_sec,
        'rmse_win': np.sqrt(np.mean(err**2)),
        'max_err': np.max(np.abs(err)),
        'pct_bad': 100*np.mean(bad),
        'amp_win': np.max(np.abs(win)),
        'edge_deg': (np.max(np.abs(err[:int(3*FS)])) if n_win > int(3*FS) else np.nan),
    }

rows = []
for buf, win in [(20, 20), (30, 30), (40, 30), (60, 30), (60, 20), (90, 30), (120, 60)]:
    rows.append(uji_geometri(buf, win, f"buffer {buf}s -> window {win}s"))

print(f"{'konfigurasi':<24}{'RMSE':>8}{'maks err':>10}{'%buruk':>9}{'amp window':>12}{'err tepi 3s':>13}")
for r in rows:
    print(f"{r['label']:<24}{r['rmse_win']:>8.2f}{r['max_err']:>10.2f}{r['pct_bad']:>8.1f}%"
          f"{r['amp_win']:>12.2f}{r['edge_deg']:>13.2f}")

print("\n'%buruk' = persentase sampel window yang galatnya >10% amplitudo napas (0.2 px).")

print()
print("=" * 74)
print("3. SOLUSI: buang tepi (valid region) vs padding cermin")
print("=" * 74)

def uji_valid_region(buf_sec, win_sec, drop_head, drop_tail):
    n_buf=int(buf_sec*FS); n_win=int(win_sec*FS)
    start=int(250*FS)
    buf=x_ref[start:start+n_buf]
    out=bp_filtfilt(buf)
    # buang tepi, lalu ambil window terakhir dari sisa
    core=out[int(drop_head*FS):n_buf-int(drop_tail*FS)]
    if len(core)<n_win:
        return None
    win=core[-n_win:]
    idx_end = start+n_buf-int(drop_tail*FS)
    ref=y_ref[idx_end-n_win:idx_end]
    err=win-ref
    return {'rmse':np.sqrt(np.mean(err**2)), 'max':np.max(np.abs(err)),
            'pct_bad':100*np.mean(np.abs(err)>0.2), 'amp':np.max(np.abs(win))}

print(f"{'buffer':>7}{'buang kpl':>11}{'buang ekor':>12}{'window':>8}{'RMSE':>8}{'maks':>8}{'%buruk':>8}{'amp':>7}")
for buf, dh, dt, win in [(60,10,10,30),(90,10,10,30),(60,10,20,20),(90,10,20,30),(120,10,20,30),(90,15,15,30)]:
    r=uji_valid_region(buf,win,dh,dt)
    if r is None:
        print(f"{buf:>7}{dh:>11}{dt:>12}{win:>8}   (tidak cukup data)")
        continue
    print(f"{buf:>7}{dh:>11}{dt:>12}{win:>8}{r['rmse']:>8.2f}{r['max']:>8.2f}{r['pct_bad']:>7.1f}%{r['amp']:>7.2f}")

print("\nArtinya: window harus diambil dari bagian DALAM, bukan menempel di ujung buffer.")
print("Konsekuensi: perlu data lebih baru daripada titik analisis -> latensi tambahan.")
