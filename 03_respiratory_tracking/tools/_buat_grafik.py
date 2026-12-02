"""
Grafik SEBELUM vs SESUDAH preprocessing + spektrum.

Membuat dua gambar di img/:
  before-after.png : sinyal mentah, hasil preprocessing, dan puncak terdeteksi
  spektrum.png     : spektrum sebelum vs sesudah, memperlihatkan pita napas

Data yang dipakai: sinyal dengan kebenaran diketahui (18 napas/menit) yang
diberi dua gangguan realistis -- drift posisi badan 45 px dan noise kamera --
supaya terlihat apa yang sebenarnya dibuang preprocessing.

Jalankan: py -3.10 tools/_buat_grafik.py
"""
import os
import numpy as np
from scipy import signal as sg
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 25.0
DUR = 60.0
BPM = 18.0
AMP = 2.0          # amplitudo napas, piksel
DRIFT = 45.0       # drift badan, piksel
NOISE = 0.6        # noise kamera, piksel
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
HERE = os.path.dirname(os.path.abspath(__file__))
IMGDIR = os.path.join(os.path.dirname(HERE), "img")
SEED = 2026


def bangun():
    rng = np.random.default_rng(SEED)
    t = np.arange(int(DUR * FS)) / FS
    napas = AMP * np.sin(2 * np.pi * (BPM / 60) * t)
    drift = DRIFT * np.sin(2 * np.pi * 0.02 * t + 0.7)
    linier = 2.0 * (t / DUR)
    noise = NOISE * rng.standard_normal(len(t))
    mentah = napas + drift + linier + noise
    bersih = sg.sosfiltfilt(SOS, mentah)
    return t, napas, mentah, bersih


def snr(bersih, acuan):
    """SNR dalam dB: daya sinyal acuan dibanding daya sisa galat."""
    galat = bersih - acuan
    return 10 * np.log10(np.sum(acuan ** 2) / np.sum(galat ** 2))


def puncak(x):
    sd = float(np.std(x))
    idx, _ = sg.find_peaks(x, distance=int(round(1.2 * FS)), prominence=0.35 * sd)
    if len(idx) < 3:
        return idx, None
    return idx, float(60.0 / np.median(np.diff(idx) / FS))


def gambar_before_after():
    t, napas, mentah, bersih = bangun()
    ip, rp = puncak(bersih)
    snr_mentah = snr(mentah, napas)
    snr_bersih = snr(bersih, napas)

    fig, ax = plt.subplots(2, 1, figsize=(12, 7.2), sharex=True)

    ax[0].plot(t, mentah, color="#dc2626", lw=1.0)
    ax[0].set_ylabel("posisi bahu (piksel)")
    ax[0].set_title(
        f"SEBELUM — sinyal mentah: napas 2 px terkubur drift 45 px + noise\n"
        f"SNR {snr_mentah:.1f} dB", fontsize=10.5, loc="left")
    ax[0].axhline(0, color="#94a3b8", lw=0.6, ls=":")

    ax[1].plot(t, bersih, color="#2563eb", lw=1.3, label="sesudah preprocessing")
    ax[1].plot(t, napas, color="#16a34a", lw=1.0, ls="--", alpha=0.85,
               label=f"kebenaran (acuan {BPM:.0f} napas/menit)")
    if len(ip):
        ax[1].plot(t[ip], bersih[ip], "o", ms=5, color="#f59e0b",
                   label=f"puncak terdeteksi ({len(ip)} buah)")
    ax[1].set_xlabel("waktu (detik)")
    ax[1].set_ylabel("amplitudo ternormalisasi")
    ax[1].set_title(
        f"SESUDAH — band-pass 0,10–0,70 Hz, zero-phase: SNR {snr_bersih:.1f} dB"
        + (f", terbaca {rp:.1f} napas/menit" if rp else ""),
        fontsize=10.5, loc="left")
    ax[1].legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    ax[1].axhline(0, color="#94a3b8", lw=0.6, ls=":")

    fig.suptitle("Pengaruh preprocessing pada sinyal napas dari gerak bahu",
                 fontsize=13)
    fig.tight_layout()
    out = os.path.join(IMGDIR, "before-after.png")
    fig.savefig(out, dpi=140)
    plt.close(fig)

    print(f"  SNR mentah  : {snr_mentah:6.2f} dB")
    print(f"  SNR sesudah : {snr_bersih:6.2f} dB")
    print(f"  perbaikan   : {snr_bersih - snr_mentah:6.2f} dB")
    print(f"  puncak      : {len(ip)} buah, terbaca {rp:.2f} napas/menit (acuan {BPM:.0f})")
    print("  gambar      :", out)


def gambar_spektrum():
    t, napas, mentah, bersih = bangun()
    n = len(mentah)
    f = np.fft.rfftfreq(n, 1 / FS)
    def amp(x):
        X = np.abs(np.fft.rfft(x * np.hanning(n)))
        return 2 * X / np.sum(np.hanning(n))
    a_mentah, a_bersih = amp(mentah), amp(bersih)

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.semilogy(f, a_mentah, color="#dc2626", lw=1.0, label="sebelum (mentah)")
    ax.semilogy(f, a_bersih, color="#2563eb", lw=1.3, label="sesudah (band-pass)")
    ax.axvspan(0.10, 0.70, color="#22c55e", alpha=0.12,
               label="pita napas 0,10–0,70 Hz")
    ax.axvline(BPM / 60, color="#16a34a", lw=1.2, ls="--",
               label=f"napas sebenarnya ({BPM:.0f}/menit = {BPM/60:.2f} Hz)")
    ax.set_xlim(0, 2.0)
    ax.set_xlabel("frekuensi (Hz)")
    ax.set_ylabel("amplitudo")
    ax.set_title("Spektrum: apa yang dibuang dan apa yang dipertahankan", fontsize=12)
    ax.legend(fontsize=8.5)
    ax.grid(alpha=0.25, which="both")
    fig.tight_layout()
    out = os.path.join(IMGDIR, "spektrum.png")
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print("  gambar      :", out)


if __name__ == "__main__":
    os.makedirs(IMGDIR, exist_ok=True)
    print("Membuat grafik sebelum/sesudah:")
    gambar_before_after()
    print("Membuat spektrum:")
    gambar_spektrum()
