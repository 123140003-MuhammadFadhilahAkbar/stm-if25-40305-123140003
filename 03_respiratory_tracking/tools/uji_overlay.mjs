/**
 * uji_overlay.mjs — apakah kotak ROI dan titik yang DIGAMBAR menutupi titik klik?
 *
 * Latar masalah: ROI dan titik lacak Metode A ada dalam koordinat kanvas kerja
 * (mis. 320x213), sedangkan kanvas overlay berukuran piksel video (mis. 1000x667).
 * Kalau digambar tanpa diskalakan, kotak tampak mengecil dan bergeser ke kiri
 * atas, walau lingkarah klik (koordinat overlay) tetap tepat.
 *
 * Uji ini menangkap lapisan GAMBAR, bukan logika tracker, karena itulah yang
 * lolos dari uji sebelumnya.
 *
 * Jalankan: node tools/uji_overlay.mjs
 */
import { TrackerA } from '../js/trackerA.js';

/* ---- tiruan kecil kanvas + konteks 2D, mencatat apa yang digambar ---- */
function fakeCanvas(w, h) {
  const calls = [];
  const ctx = {
    clearRect: (...a) => calls.push(['clearRect', ...a]),
    beginPath: () => calls.push(['beginPath']),
    moveTo: (...a) => calls.push(['moveTo', ...a]),
    lineTo: (...a) => calls.push(['lineTo', ...a]),
    stroke: () => calls.push(['stroke']),
    fill: () => calls.push(['fill']),
    setLineDash: () => {},
    arc: (x, y, r) => calls.push(['arc', x, y, r]),
    strokeRect: (x, y, w2, h2) => calls.push(['strokeRect', x, y, w2, h2]),
    set strokeStyle(_v) {},
    set fillStyle(_v) {},
    set lineWidth(_v) {},
  };
  return { width: w, height: h, getContext: () => ctx, calls };
}

/**
 * Salinan drawOverlay untuk Metode A, memakai kanvas tiruan.
 * Sengaja ditulis mengikuti app.js; kalau app.js berubah, uji ini harus
 * ikut disesuaikan — itu memang tujuannya, supaya perbedaan skala ketahuan.
 */
function gambarMetodeA(canvas, trackerA, aClicks) {
  const ctx = canvas.getContext();
  const c = canvas;
  const work = { width: canvas.workW, height: canvas.workH };
  const sx = c.width / (work.width || 1);
  const sy = c.height / (work.height || 1);

  const roi = trackerA.getRoi();
  if (roi) ctx.strokeRect(roi.x * sx, roi.y * sy, roi.w * sx, roi.h * sy);

  const r = Math.max(3, 3 * sx / 2);
  for (const p of trackerA.getPoints()) ctx.arc(p.x * sx, p.y * sy, r, 0, Math.PI * 2);

  for (const p of aClicks) ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
  return { sx, sy };
}

let gagal = 0;
function cek(nama, ok, detail = '') {
  console.log(`  [${ok ? 'OK' : 'GAGAL'}] ${nama}${detail ? '  <- ' + detail : ''}`);
  if (!ok) gagal++;
}
const f = (v, d = 2) => Number(v).toFixed(d);

console.log('=== Uji 1: kotak yang digambar harus memuat kedua titik klik ===');
{
  const VIDEO_W = 1000, VIDEO_H = 667;
  const WORK_W = 320, WORK_H = 213;      // kanvas kerja: skala 0,32

  const kanvas = fakeCanvas(VIDEO_W, VIDEO_H);
  kanvas.workW = WORK_W;
  kanvas.workH = WORK_H;

  // dua klik dalam koordinat overlay (piksel video)
  const klikKiri = { x: 538, y: 322 };
  const klikKanan = { x: 760, y: 327 };

  // konversi ke kanvas kerja, persis seperti overlayToWork() di app.js
  const keKerja = (p) => ({ x: p.x * WORK_W / VIDEO_W, y: p.y * WORK_H / VIDEO_H });
  const t = new TrackerA();
  t.setShoulders(keKerja(klikKiri), keKerja(klikKanan));

  gambarMetodeA(kanvas, t, [klikKiri, klikKanan]);

  const rect = kanvas.calls.find((c) => c[0] === 'strokeRect');
  cek('kotak ROI tergambar', !!rect, rect ? `x=${f(rect[1])} y=${f(rect[2])} w=${f(rect[3])} h=${f(rect[4])}` : 'tidak ada');

  if (rect) {
    const [, x, y, w, h] = rect;
    const dalam = (p) => p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h;
    cek('titik klik KIRI berada di dalam kotak', dalam(klikKiri),
      `klik(${klikKiri.x},${klikKiri.y}) vs kotak ${f(x)}..${f(x + w)} x ${f(y)}..${f(y + h)}`);
    cek('titik klik KANAN berada di dalam kotak', dalam(klikKanan),
      `klik(${klikKanan.x},${klikKanan.y}) vs kotak ${f(x)}..${f(x + w)} x ${f(y)}..${f(y + h)}`);

    // lebar kotak harus seorde dengan jarak antar-klik, bukan 0,32x-nya
    const jarakKlik = Math.abs(klikKanan.x - klikKiri.x);
    const rasio = w / jarakKlik;
    cek('lebar kotak sebanding jarak klik (1,2-1,6x)', rasio > 1.2 && rasio < 1.6,
      `w=${f(w)} jarak=${jarakKlik} rasio=${f(rasio)}`);
  }
}

console.log();
console.log('=== Uji 2: titik lacak (biru) juga harus berada di dalam kotak ===');
{
  const VIDEO_W = 800, VIDEO_H = 600;
  const WORK_W = 320, WORK_H = 240;

  const kanvas = fakeCanvas(VIDEO_W, VIDEO_H);
  kanvas.workW = WORK_W;
  kanvas.workH = WORK_H;

  const klikKiri = { x: 300, y: 300 };
  const klikKanan = { x: 500, y: 305 };
  const keKerja = (p) => ({ x: p.x * WORK_W / VIDEO_W, y: p.y * WORK_H / VIDEO_H });

  const t = new TrackerA();
  t.setShoulders(keKerja(klikKiri), keKerja(klikKanan));
  gambarMetodeA(kanvas, t, [klikKiri, klikKanan]);

  const rect = kanvas.calls.find((c) => c[0] === 'strokeRect');
  const arcs = kanvas.calls.filter((c) => c[0] === 'arc' && c[4] === undefined);
  const titikGrid = arcs.filter((c) => Math.abs(c[3] - 6 * (VIDEO_W / WORK_W) / 2) > 0.001);

  console.log(`    jumlah titik tergambar: ${arcs.length}`);
  if (rect) {
    const [, x, y, w, h] = rect;
    const diLuar = titikGrid.filter((c) => {
      const px = c[1], py = c[2];
      return !(px >= x - 1 && px <= x + w + 1 && py >= y - 1 && py <= y + h + 1);
    });
    cek('semua titik grid di dalam kotak', diLuar.length === 0,
      diLuar.length ? `${diLuar.length} titik di luar` : `${titikGrid.length} titik`);
    cek('titik tergambar (bukan kosong)', titikGrid.length >= 10, titikGrid.length);
  }
}

console.log();
console.log('=== Uji 3: kalau skala SALAH (tanpa perkalian), uji ini harus menangkap ===');
{
  const VIDEO_W = 1000, VIDEO_H = 667;
  const WORK_W = 320, WORK_H = 213;

  // gambar tanpa skala, meniru bug lama
  const kanvas = fakeCanvas(VIDEO_W, VIDEO_H);
  kanvas.workW = WORK_W;
  kanvas.workH = WORK_H;
  const ctx = kanvas.getContext();

  const klikKiri = { x: 538, y: 322 };
  const klikKanan = { x: 760, y: 327 };
  const keKerja = (p) => ({ x: p.x * WORK_W / VIDEO_W, y: p.y * WORK_H / VIDEO_H });
  const t = new TrackerA();
  t.setShoulders(keKerja(klikKiri), keKerja(klikKanan));

  const roi = t.getRoi();
  ctx.strokeRect(roi.x, roi.y, roi.w, roi.h);   // TANPA skala (bug lama)

  const rect = kanvas.calls.find((c) => c[0] === 'strokeRect');
  const [, x, y, w, h] = rect;
  const dalam = (p) => p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h;
  const bugTertangkap = !dalam(klikKiri) || !dalam(klikKanan);

  console.log(`    kotak tanpa skala: x=${f(x)} w=${f(w)} (titik klik di x=${klikKiri.x})`);
  cek('bug lama memang terdeteksi oleh uji ini', bugTertangkap,
    bugTertangkap ? 'ya: klik tidak tertutup kotak' : 'tidak: uji tidak sensitif');
}

console.log();
console.log(gagal === 0 ? 'HASIL: overlay Metode A menutupi titik klik'
  : `HASIL: ${gagal} pemeriksaan gagal`);
process.exit(gagal === 0 ? 0 : 1);
