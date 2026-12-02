/**
 * uji_analysis.mjs — uji rantai Stage 3 lengkap pada baseline final.
 *
 * Baseline: 0,10-0,70 Hz | margin 8/8 s | window 25 s | buffer 41 s
 *
 * Yang dibuktikan:
 *   1. Akurasi RPM pada 6-42 RPM (dan 6 RPM memang lemah, dilaporkan jujur).
 *   2. Window di TENGAH area valid lebih baik daripada di ujung buffer.
 *   3. Median interval lebih tahan daripada rata-rata saat puncak hilang/ganda.
 *   4. Status berjenjang sesuai durasi data.
 *   5. Celah tracking > 1 s ditolak (bukan diinterpolasi diam-diam).
 *   6. Penanda kestabilan hanya menandai, tidak menggugurkan angka.
 *
 * Jalankan: node tools/uji_analysis.mjs
 */
import {
  SampleBuffer, analyze, resample, findPeaks, rpmFromPeaks,
  BASELINE, STATUS, STATUS_LABEL,
} from '../js/analysis.js';
import { FS, bandpassZeroPhase } from '../js/filter.js';

let seed = 987654321;
const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
const gauss = () => Math.sqrt(-2 * Math.log(rnd() || 1e-9)) * Math.cos(2 * Math.PI * rnd());

/**
 * Bangun buffer berisi sinyal sintetis.
 * amp/drift/noise dalam piksel; bodyAmp = amplitudo gerakan badan periodik.
 */
function buildBuffer({ bpm, durSec, amp = 2, drift = 45, noise = 0.6, bodyHz = 0, bodyAmp = 0, gapAt = null, gapLen = 0 }) {
  const buf = new SampleBuffer(durSec + 5);
  const n = Math.round(durSec * FS);
  const t0 = 100;
  for (let i = 0; i < n; i++) {
    const t = i / FS;
    // celah: sampel tidak dimasukkan sama sekali (meniru tracking hilang)
    if (gapAt !== null && t >= gapAt && t < gapAt + gapLen) continue;
    let y = amp * Math.sin(2 * Math.PI * (bpm / 60) * t);
    y += drift * Math.sin(2 * Math.PI * 0.02 * t + 0.7);
    y += 1.5 * (t / durSec);
    y += noise * gauss();
    if (bodyAmp) y += bodyAmp * Math.sin(2 * Math.PI * bodyHz * t + 1.1);
    buf.push(t0 + t, y);
  }
  return buf;
}

const f = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v) ? '-' : Number(v).toFixed(d));

console.log('BASELINE:', JSON.stringify(BASELINE));
console.log('LABEL   :', JSON.stringify(STATUS_LABEL));
console.log();

let allPass = true;
function verdict(ok, msg) {
  console.log(`  [${ok ? 'OK' : 'GAGAL'}] ${msg}`);
  if (!ok) allPass = false;
}

/* ---------- 1. akurasi ---------- */
console.log('=== Uji 1: akurasi RPM (20 undian noise per laju) ===');
console.log('  RPM   status     terbaca    galat   puncak  interval');
let maxErrHigh = 0;
let maxMaeHigh = 0;
let maxP90High = 0;
for (const bpm of [6, 7, 8, 10, 12, 15, 20, 30, 42]) {
  const errs = [];
  let lastRes = null;
  let gagal = 0;
  for (let k = 0; k < 20; k++) {
    const buf = buildBuffer({ bpm, durSec: 80 });
    const res = analyze(buf);
    lastRes = res;
    if (res.status === STATUS.VALID || res.status === STATUS.UNSTABLE) {
      errs.push(Math.abs(res.rpm - bpm));
    } else gagal++;
  }
  const mae = errs.length ? errs.reduce((a, b) => a + b, 0) / errs.length : NaN;
  const mx = errs.length ? Math.max(...errs) : NaN;
  // Laju yang dinilai: 8 RPM ke atas. Pada 6-7 RPM dengan cutoff 0,10 Hz
  // sinyal tersisa separuh dan window 25 s hanya memuat 2-3 puncak, sehingga
  // secara desain memang di luar jangkauan yang dapat diandalkan (lihat README).
  if (bpm >= 8 && Number.isFinite(mx) && mx > maxErrHigh) maxErrHigh = mx;
  if (bpm >= 8 && Number.isFinite(mae) && mae > maxMaeHigh) maxMaeHigh = mae;
  if (bpm >= 8 && errs.length) {
    const s = errs.slice().sort((a, b) => a - b);
    const p90 = s[Math.floor(s.length * 0.9)];
    if (p90 > maxP90High) maxP90High = p90;
  }
  console.log(`  ${String(bpm).padStart(3)}   ${(lastRes.status || '').padEnd(10)} ${f(lastRes.rpm).padStart(8)}  ${f(mae).padStart(7)}  ${String(lastRes.nPeaks ?? '-').padStart(6)}  ${String(lastRes.nIntervals ?? '-').padStart(8)}${gagal ? `  (${gagal} gagal)` : ''}`);
}
verdict(maxMaeHigh < 0.5,
  `MAE terburuk 8-42 RPM = ${f(maxMaeHigh)} (kriteria lulus: < 0,5)`);
verdict(maxP90High < 0.5,
  `p90 galat 8-42 RPM = ${f(maxP90High)} (kriteria lulus: < 0,5)`);
console.log(`  [info] galat maksimum 8-42 RPM = ${f(maxErrHigh)} (ekor distribusi, bukan kriteria lulus)`);

/* ---------- 2. posisi window ---------- */
console.log();
console.log('=== Uji 2: posisi window (napas 12 RPM) ===');
console.log('  Catatan: 6 RPM tidak dipakai di sini. Pada 0,10 Hz sinyal 6 RPM');
console.log('  tersisa separuh amplitudo dan window hanya memuat 2-3 puncak,');
console.log('  sehingga kedua posisi sama-sama bising dan uji ini tidak sahih.');
{
  const errs = { tengah: [], ujung: [] };
  for (let k = 0; k < 12; k++) {
    const buf = buildBuffer({ bpm: 12, durSec: 80 });
    const tengah = analyze(buf);
    const rs = resample(buf.t, buf.y, FS);
    const filt = bandpassZeroPhase(rs.y);
    const winN = Math.round(BASELINE.windowSec * FS);
    const pk = findPeaks(filt.slice(filt.length - winN), FS, BASELINE.minPeakDistSec, BASELINE.promK);
    const est = rpmFromPeaks(pk.idx, FS);
    if (tengah.rpm) errs.tengah.push(Math.abs(tengah.rpm - 12));
    if (est) errs.ujung.push(Math.abs(est.rpm - 12));
  }
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN);
  console.log(`  window tengah area valid : ${f(avg(errs.tengah), 3)}  (n=${errs.tengah.length})`);
  console.log(`  window di ujung buffer   : ${f(avg(errs.ujung), 3)}  (n=${errs.ujung.length})`);
  verdict(avg(errs.tengah) <= avg(errs.ujung), 'window tengah tidak lebih buruk dari ujung');
}

/* ---------- 3. median vs rata-rata ---------- */
console.log();
console.log('=== Uji 3: median interval vs rata-rata (puncak dirusak sengaja) ===');
{
  const kasus = [];
  for (let k = 0; k < 12; k++) {
    const buf = buildBuffer({ bpm: 12, durSec: 80 });
    const res = analyze(buf);
    if (!res.peaks || res.peaks.length < 5) continue;
    const p = res.peaks;
    const hilang = p.filter((_, i) => i !== (p.length >> 1));
    const i = p.length >> 1;
    const ganda = [...p.slice(0, i), Math.round((p[i - 1] + p[i]) / 2), ...p.slice(i)];
    const mH = rpmFromPeaks(hilang, FS);
    const mG = rpmFromPeaks(ganda, FS);
    if (mH && mG) kasus.push({ hilang: mH, ganda: mG });
  }
  if (kasus.length) {
    const medianOf = (arr) => {
      const s = arr.slice().sort((a, b) => a - b);
      return s[s.length >> 1];
    };
    const medH = medianOf(kasus.map((c) => c.hilang.rpm));
    const medG = medianOf(kasus.map((c) => c.ganda.rpm));
    // rata-rata: ubah rata-rata interval kembali ke RPM
    const meanH = medianOf(kasus.map((c) => 60 / c.hilang.meanIntervalSec));
    const meanG = medianOf(kasus.map((c) => 60 / c.ganda.meanIntervalSec));
    console.log(`  puncak hilang : median ${f(medH)}  rata-rata ${f(meanH)}`);
    console.log(`  puncak ganda  : median ${f(medG)}  rata-rata ${f(meanG)}`);
    verdict(Math.abs(medH - 12) < Math.abs(meanH - 12) && Math.abs(medG - 12) < Math.abs(meanG - 12),
      'median lebih dekat ke 12 RPM pada kedua kasus');
  } else {
    verdict(false, 'tidak ada kasus puncak cukup untuk diuji');
  }
}

/* ---------- 4. status ---------- */
console.log();
console.log('=== Uji 4: status pada berbagai durasi ===');
console.log('  durasi   status          label                  keterangan');
for (const dur of [0, 3, 10, 30, 40, 42, 45]) {
  const buf = buildBuffer({ bpm: 15, durSec: dur });
  const res = analyze(buf);
  const ket = res.needSec !== undefined ? `kurang ${f(res.needSec, 1)} s`
    : res.reason || `${res.nPeaks ?? ''} puncak`;
  console.log(`  ${String(dur).padStart(4)} s   ${(res.status || '').padEnd(15)} ${(STATUS_LABEL[res.status] || '-').padEnd(22)} ${ket}`);
}
{
  const r0 = analyze(buildBuffer({ bpm: 15, durSec: 0 }));
  const r10 = analyze(buildBuffer({ bpm: 15, durSec: 10 }));
  const r45 = analyze(buildBuffer({ bpm: 15, durSec: 45 }));
  verdict(r0.status === STATUS.INITIALIZING && r10.status === STATUS.COLLECTING,
    '0 s INITIALIZING, 10 s COLLECTING');
  verdict(r45.status === STATUS.VALID || r45.status === STATUS.UNSTABLE,
    `45 s menghasilkan angka (status ${r45.status})`);
}

/* ---------- 5. celah tracking ---------- */
console.log();
console.log('=== Uji 5: celah tracking harus DITOLAK, bukan diinterpolasi ===');
console.log('  panjang celah   status            keterangan');
for (const gapLen of [0.5, 1.0, 1.5, 3.0]) {
  const buf = buildBuffer({ bpm: 15, durSec: 60, gapAt: 30, gapLen });
  const res = analyze(buf);
  const ket = res.status === STATUS.GAP
    ? `celah ${f(res.gapSec, 2)} s > batas ${res.maxGapSec} s`
    : (res.rpm ? `angka ${f(res.rpm)}` : res.reason || '-');
  console.log(`  ${String(gapLen).padStart(6)} s        ${(res.status || '').padEnd(17)} ${ket}`);
}
{
  const r05 = analyze(buildBuffer({ bpm: 15, durSec: 60, gapAt: 30, gapLen: 0.5 }));
  const r3 = analyze(buildBuffer({ bpm: 15, durSec: 60, gapAt: 30, gapLen: 3.0 }));
  verdict(r05.status !== STATUS.GAP, 'celah 0,5 s masih diterima');
  verdict(r3.status === STATUS.GAP, 'celah 3 s ditolak dengan status GAP');
}

/* ---------- 6. penanda kestabilan ---------- */
console.log();
console.log('=== Uji 6: penanda kestabilan (hanya menandai) ===');
{
  const buf = buildBuffer({ bpm: 15, durSec: 80 });
  const a = analyze(buf);
  const b = analyze(buf, { prevRpm: a.rpm + 10 });
  console.log(`  prevRpm jauh (${f(a.rpm + 10)}) -> status ${b.status}, rpm tetap ${f(b.rpm)}, delta ${f(b.deltaRpm)}`);
  verdict(b.rpm !== undefined && b.status === STATUS.UNSTABLE,
    'angka tetap dihitung, hanya statusnya berubah jadi UNSTABLE');
}

/* ---------- 7. gerakan badan (keterbatasan yang jujur) ---------- */
console.log();
console.log('=== Uji 7: gerakan badan periodik (keterbatasan, bukan bug) ===');
console.log('  kondisi                          terbaca   galat');
for (const [label, opts] of [
  ['tanpa gerakan badan', { bodyAmp: 0 }],
  ['gerakan 3 px @0,25 Hz', { bodyAmp: 3, bodyHz: 0.25 }],
]) {
  const errs = [];
  let last = null;
  for (let k = 0; k < 10; k++) {
    const buf = buildBuffer({ bpm: 12, durSec: 80, ...opts });
    const res = analyze(buf);
    last = res;
    if (res.rpm) errs.push(Math.abs(res.rpm - 12));
  }
  const avg = errs.length ? errs.reduce((a, b) => a + b, 0) / errs.length : NaN;
  console.log(`  ${label.padEnd(32)} ${f(last.rpm).padStart(8)}   ${f(avg).padStart(6)}`);
}

console.log();
console.log(allPass ? 'HASIL: rantai Stage 3 sesuai baseline final' : 'HASIL: ADA YANG GAGAL, periksa di atas');
process.exit(allPass ? 0 : 1);
