/**
 * uji_paritas.mjs — apakah JS menghasilkan angka yang SAMA dengan Python
 * pada DATA YANG SAMA PERSIS (tools/_sinyal_acuan.json)?
 *
 * Ini memisahkan dua sumber perbedaan:
 *   (a) algoritma berbeda  -> selisih di sini
 *   (b) sekadar sinyal berbeda (undian noise lain) -> bukan bug
 *
 * Jalankan: node tools/uji_paritas.mjs
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { analyze, SampleBuffer, rpmFromPeaks, findPeaks, BASELINE } from '../js/analysis.js';
import { FS, bandpassZeroPhase } from '../js/filter.js';
import { resample } from '../js/analysis.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const data = JSON.parse(fs.readFileSync(path.join(here, '_sinyal_acuan.json'), 'utf8'));

let gagal = 0;
let maxRpmDiff = 0;
let maxPeakDiff = 0;

console.log('=== Paritas JS vs Python pada sinyal identik ===');
console.log('  RPM seed  puncak_py puncak_js   RPM_py   RPM_js   selisih');

for (const k of data.kasus) {
  const py = k.py;
  if (!py) continue;

  const buf = new SampleBuffer(200);
  for (let i = 0; i < k.y.length; i++) buf.push(100 + i / FS, k.y[i]);

  const res = analyze(buf);
  const jsPeaks = res.peaks ? res.peaks.length : 0;
  const jsRpm = res.rpm;

  const dPeak = Math.abs(jsPeaks - py.nPeaks);
  if (dPeak > maxPeakDiff) maxPeakDiff = dPeak;
  let dRpm = 0;
  if (py.rpm !== null && Number.isFinite(jsRpm)) {
    dRpm = Math.abs(jsRpm - py.rpm);
    if (dRpm > maxRpmDiff) maxRpmDiff = dRpm;
  } else if (py.rpm !== null || Number.isFinite(jsRpm)) {
    dRpm = NaN;
  }

  const flag = (dPeak > 0 || (Number.isFinite(dRpm) && dRpm > 0.05)) ? '   <-- BEDA' : '';
  if (flag) gagal++;

  console.log(`  ${String(k.bpm).padStart(3)} ${String(k.seed).padStart(4)}`
    + `${String(py.nPeaks).padStart(10)}${String(jsPeaks).padStart(10)}`
    + `${(py.rpm === null ? '-' : py.rpm.toFixed(2)).padStart(9)}`
    + `${(Number.isFinite(jsRpm) ? jsRpm.toFixed(2) : '-').padStart(9)}`
    + `${(Number.isFinite(dRpm) ? dRpm.toFixed(3) : 'n/a').padStart(10)}${flag}`);
}

console.log();
console.log(`  selisih jumlah puncak maksimum : ${maxPeakDiff}`);
console.log(`  selisih RPM maksimum           : ${maxRpmDiff.toFixed(3)}`);

// Uji terpisah: berapa puncak yang ditemukan scipy vs JS pada window yang sama
console.log();
console.log('=== Cek filter: apakah window hasil filter JS sama dengan Python? ===');
{
  const k = data.kasus.find((x) => x.bpm === 12 && x.seed === 0);
  const buf = new SampleBuffer(200);
  for (let i = 0; i < k.y.length; i++) buf.push(100 + i / FS, k.y[i]);
  const rs = resample(buf.t, buf.y, FS);
  const filt = bandpassZeroPhase(rs.y);
  const n = filt.length;
  const head = Math.round(BASELINE.headMarginSec * FS);
  const tail = Math.round(BASELINE.tailMarginSec * FS);
  const winN = Math.round(BASELINE.windowSec * FS);
  const core = filt.slice(head, n - tail);
  const start = (core.length - winN) >> 1;
  const seg = core.slice(start, start + winN);

  let mn = Infinity, mx = -Infinity;
  for (const v of seg) { if (v < mn) mn = v; if (v > mx) mx = v; }
  let mean = 0;
  for (const v of seg) mean += v;
  mean /= seg.length;
  let sd = 0;
  for (const v of seg) sd += (v - mean) ** 2;
  sd = Math.sqrt(sd / seg.length);

  console.log(`  window JS : min ${mn.toFixed(6)}  max ${mx.toFixed(6)}  sd ${sd.toFixed(6)}  n ${seg.length}`);
  console.log(`  window py : min ${k.py.winMin.toFixed(6)}  max ${k.py.winMax.toFixed(6)}  sd ${k.py.sd.toFixed(6)}  n ${winN}`);
  const dMin = Math.abs(mn - k.py.winMin);
  const dMax = Math.abs(mx - k.py.winMax);
  console.log(`  selisih   : min ${dMin.toExponential(2)}  max ${dMax.toExponential(2)}`);
  if (dMax > 1e-3) { console.log('  [GAGAL] window berbeda -> masalah ada di filter/resample'); gagal++; }
  else console.log('  [OK] window identik -> perbedaan (kalau ada) ada di deteksi puncak');
}

console.log();
if (gagal === 0) {
  console.log('HASIL: JS dan Python identik pada sinyal yang sama');
} else {
  console.log(`HASIL: ${gagal} kasus berbeda, lihat tanda <-- BEDA`);
}
process.exit(gagal === 0 ? 0 : 1);
