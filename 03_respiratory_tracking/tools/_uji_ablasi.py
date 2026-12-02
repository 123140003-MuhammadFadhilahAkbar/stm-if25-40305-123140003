"""
Ablasi: apa yang terjadi kalau tiap langkah pipeline DIBUANG?

Kondisi uji sama dengan aplikasi: buffer 46 s (41 s analisis + 5 s cadangan),
margin 8/8, window 25 s, min peak distance 1,2 s, minimal 3 puncak,
prominensi 0,35 x simpangan baku window.

CATATAN METODE (dua varian pernah salah didefinisikan):
  * "Tanpa margin" TIDAK boleh berarti window tetap di tengah buffer. Dengan
    margin simetris, window di tengah area valid dan window di tengah seluruh
    buffer menempati piksel yang SAMA, sehingga selisihnya nol secara
    matematis. Tanpa margin, aplikasi real-time akan memakai 25 detik TERAKHIR.
    Itu yang diuji di sini.
  * "Rata-rata ganti median" tidak diuji dengan menambah noise, tetapi pada
    tingkat daftar puncak: satu puncak hilang atau muncul ganda. Di situlah
    median dan rata-rata benar-benar berbeda.

Jalankan: py -3.10 tools/_uji_ablasi.py
Keluaran: tabel + img/ablasi.png
"""
import os
import numpy as np
from scipy import signal as sg
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 25.0
HEAD, TAIL, WIN = 8, 8, 25
BUF = HEAD + WIN + TAIL
DUR = BUF + 5
SOS = sg.butter(4, [0.10, 0.70], btype='bandpass', fs=FS, output='sos')
SOS_HI = sg.butter(4, 0.10, btype='highpass', fs=FS, output='sos')
LAJU = [8, 10, 12, 15, 20, 28]
N = 20
SEED = 4242
HERE = os.path.dirname(os.path.abspath(__file__))
IMGDIR = os.path.join(os.path.dirname(HERE), "img")
LEBAR_BAHU_PX = 85.0


def sinyal(bpm, rng, amp=2.0, drift=45.0, noise=0.6):
    t = np.arange(int(DUR * FS)) / FS
    y = amp * np.sin(2 * np.pi * (bpm / 60) * t)
    y += drift * np.sin(2 * np.pi * 0.02 * t + 0.7)
    y += 1.5 * (t / DUR)
    y += noise * rng.standard_normal(len(t))
    return y


def siapkan(y, varian):
    """Kembalikan (segmen window, jumlah puncak mentah)."""
    x = y / LEBAR_BAHU_PX if varian != "tanpa_normalisasi" else y.copy()

    if varian == "tanpa_filter":
        t = np.arange(len(x)) / FS
        x = x - np.polyval(np.polyfit(t, x, 1), t)
    elif varian == "hanya_highpass":
        x = sg.sosfiltfilt(SOS_HI, x)
    elif varian == "kausal":
        x = sg.sosfilt(SOS, x)
    else:
        x = sg.sosfiltfilt(SOS, x)

    winN = int(WIN * FS)
    if varian == "tanpa_margin":
        # tanpa margin: ambil 25 detik TERAKHIR (perilaku real-time)
        seg = x[-winN:]
    else:
        core = x[int(HEAD * FS): len(x) - int(TAIL * FS)]
        if len(core) < winN:
            return None
        s = (len(core) - winN) // 2
        seg = core[s:s + winN]
    return seg


def rpm_dari_segmen(seg, varian):
    if seg is None:
        return None, 0
    sd = float(np.std(seg))
    if sd <= 0:
        return None, 0
    if varian == "tanpa_prominence":
        idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)))
    else:
        idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)),
                               prominence=0.35 * sd)
    if len(idx) < 3:
        return None, len(idx)
    return float(60.0 / np.median(np.diff(idx) / FS)), len(idx)


# Keterangan tiap ablasi. Ditaruh di sini, bukan di dalam loop, supaya
# fungsi main() tetap ringkas dan teksnya mudah ditinjau.
ALASAN = {
    "Tanpa band-pass (detrend saja)":
        "drift 45 px tidak terbuang, ayunan lambat mendominasi window\n"
        "  sehingga ambang prominensi membuang puncak napas yang kecil.",
    "Hanya high-pass 0,10 Hz":
        "getaran frekuensi tinggi lolos, puncak palsu muncul, MAE melonjak.",
    "Tanpa zero-phase (kausal)":
        "filter maju saja menggeser fasa, puncak bergeser, galat naik.",
    "Tanpa margin tepi":
        "window menyentuh tepi buffer tempat filtfilt belum matang;\n"
        "  inilah yang dijaga margin 8 detik.",
    "Tanpa normalisasi lebar bahu":
        "RPM dari jarak antar-puncak; pembagi tetap hanya menskala amplitudo,\n"
        "  tidak menggeser puncak. Jadi nol untuk RPM; normalisasi berguna\n"
        "  untuk membuat ambang tidak bergantung jarak ke kamera.",
    "Tanpa ambang prominence":
        "sedikit puncak palsu dari noise; pengaruhnya kecil di data ini.",
}

VARIAN = [
    ("Penuh (baseline aplikasi)", "penuh"),
    ("Tanpa band-pass (detrend saja)", "tanpa_filter"),
    ("Hanya high-pass 0,10 Hz", "hanya_highpass"),
    ("Tanpa zero-phase (kausal)", "kausal"),
    ("Tanpa margin tepi", "tanpa_margin"),
    ("Tanpa normalisasi lebar bahu", "tanpa_normalisasi"),
    ("Tanpa ambang prominence", "tanpa_prominence"),
]


def ukur(varian, laju=LAJU):
    errs, gagal, total, puncak = [], 0, 0, []
    for bpm in laju:
        rng = np.random.default_rng(SEED + bpm * 11)
        for _ in range(N):
            total += 1
            y = sinyal(bpm, rng)
            seg = siapkan(y, varian)
            r, k = rpm_dari_segmen(seg, varian)
            if r is None:
                gagal += 1
                puncak.append(k)
            else:
                errs.append(abs(r - bpm))
    e = np.array(errs) if errs else np.array([])
    mae = float(e.mean()) if e.size else float("nan")
    p90 = float(np.quantile(e, 0.9)) if e.size else float("nan")
    return mae, p90, gagal, total, (np.mean(puncak) if puncak else 0.0)


def uji_median_vs_mean():
    """
    Satu puncak hilang atau muncul ganda. Inilah kondisi nyata saat tracker
    tersendat. Diukur pada daftar puncak, bukan dengan menambah noise.
    """
    print("=" * 84)
    print("UJI KHUSUS: median vs rata-rata saat puncak hilang / ganda")
    print("=" * 84)
    print(f"{'laju':>6}{'kondisi':>18}{'mean':>9}{'median':>9}{'selisih':>10}")
    print("-" * 84)
    ringkas = []
    for bpm in (10, 12, 15, 20):
        for kondisi in ("normal", "satu hilang", "ganda"):
            rng = np.random.default_rng(SEED + bpm)
            e_mean, e_med = [], []
            for _ in range(N):
                y = sinyal(bpm, rng)
                seg = siapkan(y, "penuh")
                sd = float(np.std(seg))
                idx, _ = sg.find_peaks(seg, distance=int(round(1.2 * FS)),
                                       prominence=0.35 * sd)
                if len(idx) < 4:
                    continue
                idx = idx.tolist()
                if kondisi == "satu hilang":
                    idx.pop(len(idx) // 2)
                elif kondisi == "ganda":
                    k = len(idx) // 2
                    idx.insert(k, idx[k] - int(0.25 * FS))
                if len(idx) < 3:
                    continue
                d = np.diff(idx) / FS
                e_mean.append(abs(60.0 / np.mean(d) - bpm))
                e_med.append(abs(60.0 / np.median(d) - bpm))
            if e_mean:
                mm, md = np.mean(e_mean), np.mean(e_med)
                print(f"{bpm:>6}{kondisi:>18}{mm:>9.2f}{md:>9.2f}{mm - md:>10.2f}")
                ringkas.append((bpm, kondisi, mm, md))
    print()
    print("Selisih positif = rata-rata lebih buruk daripada median.")
    return ringkas


def main():
    print("=" * 84)
    print("TABEL ABLASI — pengaruh membuang tiap langkah pipeline")
    print(f"{len(LAJU)} laju x {N} undian = {len(LAJU) * N} pengukuran per varian")
    print("=" * 84)
    print(f"{'varian':<34}{'MAE':>8}{'p90':>8}{'gagal':>12}{'puncak':>9}")
    print("-" * 84)
    hasil = []
    for label, var in VARIAN:
        mae, p90, gagal, total, pk = ukur(var)
        hasil.append((label, mae, p90, gagal, total, pk))
        print(f"{label:<34}{mae:>8.2f}{p90:>8.2f}"
              f"{str(gagal) + '/' + str(total):>12}{pk:>9.1f}")

    print()
    print("=" * 84)
    print("BACAAN JUJUR TIAP VARIAN")
    print("=" * 84)
    dasar = hasil[0]
    for label, mae, p90, gagal, total, pk in hasil[1:]:
        print(f"\n{label}")
        print(f"  MAE {dasar[1]:.2f} -> {mae:.2f} | gagal {dasar[3]}/{dasar[4]} -> {gagal}/{total}")
        if alasan := ALASAN.get(label):
            print("  " + alasan)

    print()
    ringkas = uji_median_vs_mean()

    # ------------------------------------------------------------- gambar
    os.makedirs(IMGDIR, exist_ok=True)
    labels = [h[0] for h in hasil]
    maes = np.array([h[1] for h in hasil], dtype=float)
    gagals = np.array([h[3] / h[4] * 100.0 for h in hasil], dtype=float)
    warna = ["#2563eb"] + ["#94a3b8"] * (len(labels) - 1)
    # "tanpa band-pass" gagal total (MAE tak terdefinisi) -> digambar 0 + label.
    # Sumbu-X DIPOTONG: satu varian (hanya high-pass) MAE-nya 25 RPM, sehingga
    # tanpa pemotongan semua batang lain tak terlihat. Nilai aslinya ditulis
    # pada batangnya, jadi tidak ada informasi yang hilang.
    maes_plot = np.nan_to_num(maes, nan=0.0)
    BATAS = 1.2
    skala = BATAS
    dipotong = maes_plot > BATAS
    maes_gambar = np.minimum(maes_plot, BATAS)

    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.6))
    ax[0].barh(range(len(labels)), maes_gambar, color=warna)
    ax[0].set_yticks(range(len(labels)))
    ax[0].set_yticklabels(labels, fontsize=8.5)
    ax[0].invert_yaxis()
    ax[0].set_xlabel("MAE (napas/menit)")
    ax[0].set_title("Galat laju napas per varian", fontsize=11)
    for i, v in enumerate(maes):
        if not np.isfinite(v):
            ax[0].text(skala * 0.01, i, "gagal total (0 dari 120 berhasil)",
                       va="center", fontsize=7.5, color="#dc2626", style="italic")
        elif dipotong[i]:
            ax[0].text(BATAS * 0.02, i, f"{v:.1f}  (dipotong)",
                       va="center", fontsize=8, color="#b91c1c", fontweight="bold")
        else:
            ax[0].text(v + skala * 0.012, i, f"{v:.2f}", va="center", fontsize=8)
    ax[0].set_xlim(0, BATAS * 1.18)
    ax[0].set_xlabel("MAE (napas/menit) — batang dipotong pada 1,2; nilai asli tertulis")

    ax[1].barh(range(len(labels)), gagals, color=warna)
    ax[1].set_yticks(range(len(labels)))
    ax[1].set_yticklabels([""] * len(labels))
    ax[1].invert_yaxis()
    ax[1].set_xlabel("Gagal menghitung (%)")
    ax[1].set_title("Persentase gagal per varian", fontsize=11)
    for i, v in enumerate(gagals):
        ax[1].text(v + 1.5, i, f"{v:.0f}%", va="center", fontsize=8,
                   color=("#dc2626" if v >= 99 else "black"))

    fig.suptitle("Ablasi pipeline: harga membuang tiap langkah "
                 f"({int(hasil[0][4])} pengukuran per varian)", fontsize=12.5)
    fig.tight_layout()
    out = os.path.join(IMGDIR, "ablasi.png")
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print()
    print("gambar tersimpan:", out)


if __name__ == "__main__":
    main()
