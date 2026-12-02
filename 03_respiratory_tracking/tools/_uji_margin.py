"""
Cari aturan yang sebenarnya: berapa jarak minimum antara UJUNG WINDOW dan
UJUNG BUFFER agar hasil filtfilt bersih?

Variasinya: jarak ujung window ke ujung buffer (k), dan jarak ujung awal
window ke awal buffer (h). Panjang window tetap.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x):
    return sg.sosfiltfilt(SOS, x)

# acuan panjang
n_ref = int(600 * FS)
t_ref = np.arange(n_ref) / FS
x_ref = 2.0*np.sin(2*np.pi*0.10*t_ref) + 45.0*np.sin(2*np.pi*0.02*t_ref)
y_ref = filt(x_ref)
A = 2.0  # amplitudo napas

def ukur(buf, head, tail, win=30.0, shifts=14):
    """window = [buf-head-win ... buf-head] dihitung dari awal buffer.

    head = jarak ujung awal window ke awal buffer
    tail = jarak ujung akhir window ke akhir buffer
    """
    n_buf, n_win = int(buf*FS), int(win*FS)
    n_h, n_t = int(head*FS), int(tail*FS)
    assert n_h + n_win + n_t <= n_buf, "buffer tidak cukup"
    rmse, bad, amps = [], [], []
    for k in range(shifts):
        start = int((200 + k*7)*FS)
        seg = x_ref[start:start+n_buf]
        out = filt(seg)
        i0 = n_h
        i1 = n_h + n_win
        w = out[i0:i1]
        ref = y_ref[start+i0:start+i1]
        e = w - ref
        rmse.append(np.sqrt(np.mean(e**2)))
        bad.append(100*np.mean(np.abs(e) > 0.10*A))
        amps.append(np.max(np.abs(w)))
    return np.mean(rmse), np.mean(bad), np.mean(amps)

print("="*82)
print("A. JARAK UJUNG WINDOW KE UJUNG BUFFER (tail), head tetap 10 s, window 30 s")
print("="*82)
print(f"{'tail':>6}{'buffer':>9}{'RMSE':>9}{'%buruk':>9}{'amp':>8}")
for tail in [5, 10, 15, 20, 25, 30]:
    buf = 10 + 30 + tail
    r, b, a = ukur(buf, 10, tail)
    print(f"{tail:>6}{buf:>9}{r:>9.3f}{b:>8.1f}%{a:>8.2f}")

print()
print("="*82)
print("B. JARAK UJUNG AWAL WINDOW KE AWAL BUFFER (head), tail tetap 20 s")
print("="*82)
print(f"{'head':>6}{'buffer':>9}{'RMSE':>9}{'%buruk':>9}{'amp':>8}")
for head in [3, 5, 8, 10, 15, 20]:
    buf = head + 30 + 20
    r, b, a = ukur(buf, head, 20)
    print(f"{head:>6}{buf:>9}{r:>9.3f}{b:>8.1f}%{a:>8.2f}")

print()
print("="*82)
print("C. KONFIGURASI PADUKA vs PERBAIKAN MINIMAL (window tetap 30 s)")
print("="*82)
kandidat = [
    ("Paduka: buf 60, head 10, tail 10", 60, 10, 10),
    ("buf 60, head 10, tail 20", 60, 10, 20),
    ("buf 70, head 10, tail 30", 70, 10, 30),
    ("buf 80, head 10, tail 40", 80, 10, 40),
    ("buf 80, head 20, tail 30", 80, 20, 30),
]
print(f"{'konfigurasi':<36}{'RMSE':>9}{'%buruk':>9}{'amp':>8}{'lag':>8}")
for label, buf, h, t in kandidat:
    r, b, a = ukur(buf, h, t)
    print(f"{label:<36}{r:>9.3f}{b:>8.1f}%{a:>8.2f}{t:>7.0f}s")

print("\n'lag' = jarak ujung window ke data terbaru (makin besar makin tertinggal).")
print("'%buruk' = sampel dengan galat >10% amplitudo napas.")
print("Amplitudo acuan = 2.00 px.")
