/**
 * filter.js — Butterworth band-pass orde 4, 0,10–0,70 Hz, zero-phase.
 *
 * Koefisien di bawah TIDAK diketik manual. Angka ini keluaran:
 *   scipy.signal.butter(4, [0.10, 0.70], btype='bandpass', fs=25.0, output='sos')
 * Didesain ulang setiap kali cutoff berubah, supaya hasil di browser identik
 * dengan hasil di Python.
 *
 * Bentuk SOS (second-order sections): tiap baris [b0, b1, b2, a0, a1, a2]
 * dengan a0 = 1. Empat baris = empat biquad = "N=4" pada spesifikasi analog.
 * Dipakai maju lalu mundur, sehingga tanggapan efektifnya menjadi kuadrat.
 *
 * Respons SATU KALI LINTAS (sosfreqz), dB:
 *   0,02 Hz  -61,062      0,05 Hz  -28,171
 *   0,10 Hz   -3,010  <- batas bawah (titik -3 dB)
 *   0,20 Hz   -0,000
 *   0,70 Hz   -3,010  <- batas atas (titik -3 dB)
 *   1,00 Hz  -15,452
 *
 * Karena dipakai maju-mundur, tanggapan efektif = 2 x nilai di atas (dalam dB).
 * Konsekuensi yang disadari: napas 6 RPM (0,10 Hz) tersisa sekitar separuh
 * amplitudo. Itu pengorbanan yang dipilih agar margin tepi bisa kecil, dan
 * dicatat sebagai keterbatasan.
 */

export const FS = 25;            // Hz, sampling seragam untuk analisis

/** Batas pita, dipakai juga oleh modul lain untuk penjelasan. */
export const BAND = { lo: 0.10, hi: 0.70 };

/** Koefisien dari scipy butter(). Jangan diubah tanpa mendesain ulang di Python. */
export const SOS = [
  [2.6734904005273978e-05, 5.3469808010547955e-05, 2.6734904005273978e-05,
    1.0, -1.7816678234478598, 0.79822620936513122],
  [1.0, 2.0, 1.0,
    1.0, -1.8768839333629084, 0.90482931855277404],
  [1.0, -2.0, 1.0,
    1.0, -1.9463784677584208, 0.94741253893978161],
  [1.0, -2.0, 1.0,
    1.0, -1.9843578925448169, 0.98501771382440739],
];

/**
 * Satu seksi biquad, direct form II transposed (paling tahan numerik
 * dibanding direct form I untuk kutub yang dekat z = 1).
 */
function biquad(x, c) {
  const [b0, b1, b2, , a1, a2] = c;
  const y = new Float64Array(x.length);
  let z1 = 0, z2 = 0;
  for (let i = 0; i < x.length; i++) {
    const v = x[i];
    const out = b0 * v + z1;
    z1 = b1 * v - a1 * out + z2;
    z2 = b2 * v - a2 * out;
    y[i] = out;
  }
  return y;
}

/**
 * Padding cermin-ganjil, meniru scipy.signal.sosfiltfilt.
 *
 * Panjang padding sengaja lebih panjang daripada default scipy, yang hanya
 * sekitar 3 x (orde + 1) = 27 sampel untuk filter ini. Pada 0,10 Hz konstanta
 * waktu filter sekitar 1/(2*pi*0.1) = 1,6 detik, jadi 27 sampel (~1,1 detik)
 * kurang untuk meredam transien. Nilai 3 detik (75 sampel) dipakai supaya
 * tepi hasil mendekati hasil scipy dengan padding panjang.
 *
 * Meski begitu, margin 8 detik di analysis.js TETAP diperlukan: padding hanya
 * mengurangi artefak tepi, tidak menghilangkannya.
 */
const PAD_SEC = 3;

function oddReflect(x, pad) {
  const n = x.length;
  const p = Math.min(pad, n - 1);
  const out = new Float64Array(n + 2 * p);
  for (let i = 0; i < p; i++) out[i] = 2 * x[0] - x[p - i];
  for (let i = 0; i < n; i++) out[p + i] = x[i];
  for (let i = 0; i < p; i++) out[p + n + i] = 2 * x[n - 1] - x[n - 2 - i];
  return { data: out, pad: p };
}

/** Terapkan seluruh rangkaian SOS satu arah. */
function sosFilt(x) {
  let y = x;
  for (const c of SOS) y = biquad(y, c);
  return y;
}

/**
 * zero-phase filtering: maju, balik, maju lagi ke arah asli.
 * Hasilnya tidak menggeser fasa, sehingga puncak di grafik tetap sejajar
 * dengan puncak napas sebenarnya.
 */
export function bandpassZeroPhase(x) {
  const n = x.length;
  if (n < 10) return new Float64Array(n);

  const { data: ext, pad } = oddReflect(x, Math.round(PAD_SEC * FS));
  const fwd = sosFilt(ext);
  const rev = sosFilt(Float64Array.from(fwd).reverse()).reverse();

  const out = new Float64Array(n);
  for (let i = 0; i < n; i++) out[i] = rev[pad + i];
  return out;
}

/** Cek cepat bahwa modul ini termuat dengan benar. */
export function info() {
  return { fs: FS, sections: SOS.length, padSec: PAD_SEC, band: BAND };
}
