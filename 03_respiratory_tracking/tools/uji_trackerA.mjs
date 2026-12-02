/**
 * uji_trackerA.mjs — uji TrackerA pada citra sintetis dengan pergeseran diketahui.
 *
 * Dua hal diperiksa:
 *   1. Apakah sinyal yang dihasilkan mengikuti pergeseran yang diberikan.
 *   2. Apakah tracker bertahan (tidak "titik lacak hilang") selama beberapa frame.
 *
 * Jalankan: node tools/uji_trackerA.mjs
 */
import { TrackerA, LK, toGray, blur3, buildPyramid } from '../js/trackerA.js';

const W = 320, H = 240;

/** Tekstur analitik: pola halus seperti kain, bukan kotak-kotak. */
function tex(x, y) {
  let v = 100 + 0.30 * x + 0.20 * y;
  v += 25 * Math.sin(2 * Math.PI * (x + 0.3 * y) / 22);
  v += 18 * Math.cos(2 * Math.PI * y / 14);
  v += 10 * Math.sin(2 * Math.PI * x / 9);
  return v;
}

/**
 * Frame RGBA dengan pola tergeser.
 * frame(+k) membuat pola tampak bergeser NAIK sebesar k piksel, karena
 * piksel di baris y menampilkan tex(y+k) = isi baris y+k pada frame dasar.
 */
function frame(dy) {
  const d = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const v = tex(x, y + dy);
      const p = (y * W + x) * 4;
      d[p] = v; d[p + 1] = v; d[p + 2] = v; d[p + 3] = 255;
    }
  }
  return d;
}

const f = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v) ? '-' : Number(v).toFixed(d));
let gagal = 0;
function cek(nama, ok, detail = '') {
  console.log(`  [${ok ? 'OK' : 'GAGAL'}] ${nama}${detail ? '  <- ' + detail : ''}`);
  if (!ok) gagal++;
}

console.log('=== Uji 1: dua bahu diketahui, geser 0 px (diam) ===');
{
  const t = new TrackerA();
  const ok = t.setShoulders({ x: 120, y: 130 }, { x: 200, y: 130 });
  cek('setShoulders menerima', ok === true);
  cek('ROI terbentuk', !!t.getRoi(), JSON.stringify(t.getRoi()));

  let hasil = [];
  for (let i = 0; i < 10; i++) hasil.push(t.update(frame(0), W, H));
  const sukses = hasil.filter((r) => r.ok).length;
  console.log(`    frame sukses: ${sukses}/10`);
  if (hasil[hasil.length - 1].ok) {
    console.log(`    y akhir: ${f(hasil[hasil.length - 1].y)}`);
  } else {
    console.log(`    alasan terakhir: ${hasil[hasil.length - 1].reason}`);
  }
  cek('tracker bertahan saat diam', sukses >= 1, `${sukses}/10`);
}

console.log();
console.log('=== Uji 2: pergeseran bertahap 1 px per frame (napas) ===');
{
  const t = new TrackerA();
  t.setShoulders({ x: 120, y: 130 }, { x: 200, y: 130 });
  t.update(frame(0), W, H);   // inisialisasi frame acuan

  const ys = [];
  let hilang = 0;
  for (let i = 1; i <= 12; i++) {
    // frame(+k): pola naik k piksel, meniru tarikan napas
    const r = t.update(frame(i * 0.5), W, H);
    if (r.ok) ys.push(r.y);
    else hilang++;
  }
  console.log(`    frame ok: ${ys.length}/12, hilang: ${hilang}`);
  if (ys.length >= 2) {
    const d = ys[ys.length - 1] - ys[0];
    console.log(`    perubahan y: ${f(d)} (harus positif: bahu naik -> sinyal naik)`);
    cek('arah sinyal benar (naik = positif)', d > 0, f(d));
  }
  cek('tracker tidak kehilangan titik', ys.length >= 10, `${ys.length}/12`);
}

console.log();
console.log('=== Uji 3: koordinat klik skala video TIDAK boleh dipakai langsung ===');
{
  const t = new TrackerA();
  // klik pada koordinat video 1000x667, tetapi kanvas kerja 320x240
  t.setShoulders({ x: 538, y: 322 }, { x: 453, y: 327 });
  const roi = t.getRoi();
  console.log(`    ROI dari klik skala video: ${JSON.stringify(roi)}`);
  console.log(`    kanvas kerja yang dipakai : ${W}x${H}`);
  const luar = roi.x + roi.w > W || roi.y + roi.h > H;
  const r = t.update(frame(0), W, H);
  console.log(`    ROI keluar kanvas? ${luar ? 'YA' : 'tidak'}`);
  console.log(`    hasil update: ok=${r.ok} alasan=${r.reason || '-'}`);
  cek('klik skala video tanpa konversi memang gagal (ini bug yang dicegah)', luar === true,
    luar ? 'ROI di luar kanvas' : 'ROI kebetulan masih di dalam');
}

console.log();
console.log('=== Uji 4: skala koordinat yang benar ===');
{
  // Skala klik video (1000x667) ke kanvas kerja (320x213)
  const sx = W / 1000, sy = H / 667;
  const t = new TrackerA();
  const ok = t.setShoulders({ x: 538 * sx, y: 322 * sy }, { x: 453 * sx, y: 327 * sy });
  cek('setShoulders dengan skala benar', ok === true, JSON.stringify(t.getRoi()));

  let ys = [];
  for (let i = 0; i < 10; i++) {
    const r = t.update(frame(-i * 0.5), W, H);
    if (r.ok) ys.push(r.y);
  }
  console.log(`    frame ok: ${ys.length}/10`);
  cek('tracker bertahan dengan koordinat terskala', ys.length >= 8, `${ys.length}/10`);
}

console.log();
console.log(gagal === 0 ? 'HASIL: TrackerA berperilaku benar'
  : `HASIL: ${gagal} pemeriksaan gagal`);
process.exit(gagal === 0 ? 0 : 1);
