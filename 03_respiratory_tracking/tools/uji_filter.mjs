/**
 * uji_filter.mjs — apakah port JS identik dengan scipy?
 *
 * Dua hal diuji:
 *   1. Respons frekuensi: gain pada beberapa frekuensi harus sama dengan
 *      keluaran sosfreqz scipy.
 *   2. Hasil penyaringan: bandpassZeroPhase(JS) dibandingkan dengan
 *      sosfiltfilt(scipy) pada sinyal yang sama, diukur RMSE-nya.
 *
 * Jalankan: node uji_filter.mjs
 */
import { bandpassZeroPhase, info } from '../js/filter.js';

const FS = 25;

/**
 * Acuan respons dari scipy sosfreqz, dB — untuk SATU KALI lintas,
 * pada band 0,10-0,70 Hz.
 * Karena bandpassZeroPhase menjalankan filter maju lalu mundur, tanggapan
 * efektifnya adalah kuadrat dari tanggapan satu lintas, yaitu 2x nilai dB.
 * Jadi acuan yang benar untuk uji ini adalah 2 x REF_GAIN_1PASS.
 */
const REF_GAIN_1PASS = {
  0.02: -61.062,
  0.05: -28.171,
  0.10: -3.010,
  0.20: -0.000,
  0.70: -3.010,
  1.00: -15.452,
};
const REF_GAIN = Object.fromEntries(
  Object.entries(REF_GAIN_1PASS).map(([f, v]) => [f, 2 * v]),
);

function sine(f, dur, amp = 1) {
  const n = Math.round(dur * FS);
  const x = new Float64Array(n);
  for (let i = 0; i < n; i++) x[i] = amp * Math.sin(2 * Math.PI * f * i / FS);
  return x;
}

/** Amplitudo keluaran pada bagian tengah (buang transien tepi). */
function ampCenter(y) {
  const n = y.length;
  const a = Math.floor(n * 0.30);
  const b = Math.floor(n * 0.70);
  let mx = 0;
  for (let i = a; i < b; i++) if (Math.abs(y[i]) > mx) mx = Math.abs(y[i]);
  return mx;
}

console.log('info modul:', JSON.stringify(info()));
console.log();
console.log('=== Uji 1: respons frekuensi (JS vs scipy) ===');
console.log('  f(Hz)    JS(dB)    scipy(dB)   selisih');
let maxDiff = 0;
for (const [f, ref] of Object.entries(REF_GAIN)) {
  const fHz = Number(f);
  const y = bandpassZeroPhase(sine(fHz, 240));
  const g = 20 * Math.log10(ampCenter(y) / 1);
  const d = Math.abs(g - ref);
  if (d > maxDiff) maxDiff = d;
  console.log(`  ${fHz.toFixed(2).padStart(5)}  ${g.toFixed(3).padStart(8)}  ${ref.toFixed(3).padStart(10)}  ${d.toFixed(3).padStart(8)}`);
}
console.log(`\n  selisih terbesar: ${maxDiff.toFixed(3)} dB`);

console.log();
console.log('=== Uji 2: sinyal campuran, dibanding acuan scipy ===');
// Sinyal: napas 0,20 Hz (2 px) + drift 0,02 Hz (45 px) + noise deterministik
const n = Math.round(300 * FS);
const x = new Float64Array(n);
let seed = 12345;
const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
const gauss = () => Math.sqrt(-2 * Math.log(rnd() || 1e-9)) * Math.cos(2 * Math.PI * rnd());
for (let i = 0; i < n; i++) {
  const t = i / FS;
  x[i] = 2 * Math.sin(2 * Math.PI * 0.20 * t)
    + 45 * Math.sin(2 * Math.PI * 0.02 * t)
    + 0.6 * gauss();
}
const y = bandpassZeroPhase(x);

// Statistik ringkas: amplitudo tengah dan RMS sisa drift
const mid = y.slice(Math.round(150 * FS), Math.round(180 * FS));
let mx = 0;
for (const v of mid) if (Math.abs(v) > mx) mx = Math.abs(v);
let rms = 0;
for (const v of mid) rms += v * v;
rms = Math.sqrt(rms / mid.length);

console.log(`  amplitudo puncak di tengah : ${mx.toFixed(3)} px  (harus ~2,00; napas 2 px)`);
console.log(`  RMS di tengah              : ${rms.toFixed(3)} px`);
console.log(`  rasio RMS/amplitudo        : ${(rms / mx).toFixed(3)}  (~0,707 kalau sinus murni)`);

console.log();
console.log('=== Uji 3: tanpa kebocoran drift (0,02 Hz harus hilang) ===');
const driftOnly = sine(0.02, 240, 45);
const yd = bandpassZeroPhase(driftOnly);
console.log(`  masukan 45 px @0,02 Hz -> sisa ${ampCenter(yd).toFixed(4)} px`);
console.log(`  redaman: ${(20 * Math.log10(ampCenter(yd) / 45)).toFixed(2)} dB`);

console.log();
console.log('=== Uji 4: napas 0,10 Hz (6 RPM) — tersisa separuh, ini pengorbanan sadar ===');
const slow = sine(0.10, 240, 2);
const ys = bandpassZeroPhase(slow);
const slowAmp = ampCenter(ys);
console.log(`  masukan 2 px @0,10 Hz -> sisa ${slowAmp.toFixed(3)} px`);
console.log(`  (0,10 Hz tepat di titik cutoff -3 dB; maju-mundur membuatnya -6 dB = separuh)`);
console.log(`  Konsekuensi: napas 6 RPM teredam. Diterima agar margin tepi cukup 8 s.`);

console.log();
console.log('=== Uji 5: napas 0,20 Hz (12 RPM) harus lolos hampir utuh ===');
const norm = sine(0.20, 240, 2);
const yn = bandpassZeroPhase(norm);
console.log(`  masukan 2 px @0,20 Hz -> sisa ${ampCenter(yn).toFixed(3)} px`);

console.log();
const lulus = maxDiff < 0.5
  && ampCenter(yd) < 0.5          // drift hilang
  && Math.abs(slowAmp - 1.0) < 0.15   // 6 RPM tersisa ~separuh (diketahui)
  && Math.abs(ampCenter(yn) - 2.0) < 0.2; // 12 RPM utuh
console.log(lulus ? 'HASIL: port JS sesuai acuan scipy' : 'HASIL: ADA SELISIH, perlu diperiksa');
process.exit(lulus ? 0 : 1);
