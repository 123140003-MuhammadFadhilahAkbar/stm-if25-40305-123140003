"""
Pisahkan galat di UJUNG AWAL vs UJUNG AKHIR window.
Tujuannya: menentukan berapa margin yang benar-benar dibutuhkan di tiap sisi,
bukan menebak dari satu angka gabungan.
"""
import numpy as np
from scipy import signal as sg

FS = 25.0
SOS = sg.butter(4, [0.05, 0.70], btype='bandpass', fs=FS, output='sos')

def filt(x):
    return sg.sosfiltfilt(SOS, x)

n_ref = int(600*FS)
t_ref = np.arange(n_ref)/FS
x_ref = 2.0*np.sin(2*np.pi*0.10*t_ref) + 45.0*np.sin(2*np.pi*0.02*t_ref)
y_ref = filt(x_ref)
A = 2.0

def profil(buf, head, tail, win=30.0, shifts=16):
    """Kembalikan profil galat per detik di dalam window."""
    n_buf, n_win = int(buf*FS), int(win*FS)
    n_h = int(head*FS)
    errs = np.zeros(n_win)
    cnt = 0
    for k in range(shifts):
        start = int((180+k*7)*FS)
        seg = x_ref[start:start+n_buf]
        if len(seg) < n_buf:
            continue
        out = filt(seg)
        w = out[n_h:n_h+n_win]
        ref = y_ref[start+n_h:start+n_h+n_win]
        errs += np.abs(w-ref)
        cnt += 1
    return errs/cnt

def ringkas(label, buf, head, tail, win=30.0):
    e = profil(buf, head, tail, win)
    n = len(e)
    awal = np.max(e[:int(5*FS)])
    akhir = np.max(e[-int(5*FS):])
    tengah = np.max(e[int(10*FS):int(20*FS)])
    bad = 100*np.mean(e > 0.10*A)
    print(f"{label:<34}{awal:>8.2f}{tengah:>8.2f}{akhir:>8.2f}{bad:>8.1f}%")
    return awal, tengah, akhir, bad

print("="*74)
print("PROFIL GALAT DI DALAM WINDOW 30 s (px; amplitudo napas = 2.00 px)")
print("="*74)
print(f"{'konfigurasi':<34}{'awal 5s':>8}{'tengah':>8}{'akhir 5s':>8}{'%buruk':>9}")

print("\n-- variasi margin KEPALA (ekor tetap 20 s) --")
for h in [5, 10, 15, 20, 25]:
    ringkas(f"head {h}s, tail 20s (buffer {h+50}s)", h+50, h, 20)

print("\n-- variasi margin EKOR (kepala tetap 20 s) --")
for t in [5, 10, 15, 20, 25]:
    ringkas(f"head 20s, tail {t}s (buffer {70-t+0}s)", 50+t, 20, t)

print()
print("="*74)
print("KONFIGURASI PADUKA vs KONFIGURASI YANG LAYAK")
print("="*74)
ringkas("PADUKA: buf60, 10/10", 60, 10, 10)
ringkas("buf70, 20/20", 70, 20, 20)
ringkas("buf80, 20/30", 80, 20, 30)
ringkas("buf90, 25/35", 90, 25, 35)

print()
print("="*74)
print("BIAYA: berapa siklus napas lambat yang hilang dari window 30 s?")
print("="*74)
for bpm in [6, 12, 20, 42]:
    print(f"  {bpm:>2} RPM = {bpm/60:.3f} Hz -> {30*bpm/60:.1f} siklus dalam 30 s")
