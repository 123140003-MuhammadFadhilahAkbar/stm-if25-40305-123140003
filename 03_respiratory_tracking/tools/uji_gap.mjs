/**
 * uji_gap.mjs — perilaku saat pelacakan terputus.
 *
 * Dua hal yang diuji, keduanya sempat SALAH sebelum diperbaiki:
 *
 *  1. DATA BASI. Kalau pelacakan berhenti, tidak ada sampel baru, isi buffer
 *     tidak berubah, sehingga dulu angka lama tetap tampil sebagai "siap".
 *     Terukur: 16,0 tetap tampil selama 29,5 detik tanpa data sama sekali.
 *     Sekarang analyze() dengan opts.nowSec harus melaporkan GAP.
 *
 *  2. PEMULIHAN. Dulu satu celah mengosongkan SELURUH buffer sehingga harus
 *     menunggu 41 detik lagi. Sekarang hanya data SEBELUM celah yang dibuang,
 *     jadi pemulihan jauh lebih cepat.
 *
 * Jalankan: node tools/uji_gap.mjs
 */
import { SampleBuffer, analyze, BASELINE, STATUS } from '../js/analysis.js';
import { FS } from '../js/filter.js';

const f = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v) ? '-' : Number(v).toFixed(d));
let gagal = 0;
function cek(nama, ok, detail = '') {
  console.log(`  [${ok ? 'OK' : 'GAGAL'}] ${nama}${detail ? '  <- ' + detail : ''}`);
  if (!ok) gagal++;
}

/** Isi buffer dengan napas sintetis; celah = rentang waktu tanpa sampel. */
function isiBuffer(buf, detik, { bpm = 16, tMulai = 0, celah = null } = {}) {
  const n = Math.round(detik * FS);
  for (let i = 0; i < n; i++) {
    const t = tMulai + i / FS;
    if (celah && t >= celah[0] && t < celah[1]) continue;
    const y = 2 * Math.sin(2 * Math.PI * (bpm / 60) * t)
      + 45 * Math.sin(2 * Math.PI * 0.02 * t + 0.7)
      + 0.3 * Math.sin(2 * Math.PI * 3.1 * t);
    buf.push(t, y);
  }
}

console.log('=== Uji 1: data basi harus terdeteksi (dulu GAGAL) ===');
{
  const buf = new SampleBuffer(BASELINE.bufferSec);
  isiBuffer(buf, 50);
  const tAkhir = buf.t[buf.t.length - 1];

  const segar = analyze(buf, { nowSec: tAkhir + 0.2 });
  cek('saat data segar -> VALID/UNSTABLE',
    segar.status === STATUS.VALID || segar.status === STATUS.UNSTABLE,
    `${segar.status}, rpm ${f(segar.rpm)}`);

  // angka harus benar saat data masih segar
  cek('rpm mendekati 16 saat segar', Math.abs((segar.rpm ?? 0) - 16) < 0.5, f(segar.rpm));

  for (const diam of [1.5, 5, 30]) {
    const r = analyze(buf, { nowSec: tAkhir + diam });
    cek(`diam ${diam} s -> GAP (bukan angka basi)`,
      r.status === STATUS.GAP, `${r.status}, stale=${r.stale}, gapSec=${f(r.gapSec)}`);
  }

  // di bawah ambang celah, masih boleh dianggap segar
  const rKecil = analyze(buf, { nowSec: tAkhir + 0.5 });
  cek('diam 0,5 s masih diterima (di bawah maxGapSec)',
    rKecil.status === STATUS.VALID || rKecil.status === STATUS.UNSTABLE,
    rKecil.status);
}

console.log();
console.log('=== Uji 2: dropBeforeLastGap hanya membuang data SEBELUM celah ===');
{
  const buf = new SampleBuffer(BASELINE.bufferSec);
  isiBuffer(buf, 30, { tMulai: 0 });
  const nSebelum = buf.t.length;
  const spanSebelum = buf.spanSec;

  // celah 2,5 detik
  isiBuffer(buf, 30, { tMulai: 32.5 });
  const gap = buf.maxGap();
  cek('celah terdeteksi > maxGapSec', gap > BASELINE.maxGapSec, `${f(gap)} s`);

  const nSampelSebelumPotong = buf.t.length;
  const r = buf.dropBeforeLastGap();
  cek('ada sampel yang dibuang', r.dibuang > 0, `${r.dibuang} sampel`);
  cek('celah sesudah dipotong hilang', buf.maxGap() < 1.0, `${f(buf.maxGap())} s`);
  cek('data sesudah celah TETAP ada', buf.t.length > 0, `${buf.t.length} sampel`);
  // Span tidak dipakai sebagai patokan: buffer sudah penuh dan memotong dari
  // depan, jadi span bisa tetap sama walau isinya bergeser. Yang menentukan
  // adalah sampel PERTAMA berasal dari sesudah celah.
  cek('span tidak nol setelah dipotong', buf.spanSec > 0, f(buf.spanSec, 1));
  cek('jumlah sampel berkurang sebanyak yang dibuang',
    buf.t.length === nSampelSebelumPotong - r.dibuang,
    `${nSampelSebelumPotong} - ${r.dibuang} = ${nSampelSebelumPotong - r.dibuang}, nyata ${buf.t.length}`);

  // sampel pertama sesudah pemotongan harus setelah celah
  const tPertama = buf.t[0];
  cek('sampel pertama berasal dari sesudah celah', tPertama >= 32.5, `t=${f(tPertama)}`);
}

console.log();
console.log('=== Uji 3: pemulihan lebih cepat daripada mengosongkan buffer ===');
{
  // Skenario A: buffer dikosongkan total (perilaku lama)
  const a = new SampleBuffer(BASELINE.bufferSec);
  isiBuffer(a, 50, { celah: [25, 27] });
  const idxCelah = a.t.findIndex((t) => t >= 27);
  const spanKalauKosong = 0;

  // Skenario B: hanya buang sebelum celah (perilaku baru)
  const b = new SampleBuffer(BASELINE.bufferSec);
  isiBuffer(b, 50, { celah: [25, 27] });
  b.dropBeforeLastGap();
  const spanBaru = b.spanSec;

  console.log(`    sisa data: total-kosong ${f(spanKalauKosong, 1)} s | potong-sebagian ${f(spanBaru, 1)} s`);
  console.log(`    sampel sesudah celah: ${b.t.length} (indeks celah ${idxCelah})`);

  cek('potong-sebagian menyisakan data lebih banyak',
    spanBaru > 10, `${f(spanBaru, 1)} s vs 0 s`);
  cek('data hasil potong masih bisa dianalisis',
    analyze(b, { nowSec: b.t[b.t.length - 1] + 0.2 }).status !== STATUS.GAP,
    analyze(b, { nowSec: b.t[b.t.length - 1] + 0.2 }).status);
}

console.log();
console.log('=== Uji 4: celah PANJANG tetap butuh kumpul ulang (jujur) ===');
{
  // celah 40 detik: data sesudah celah hanya 10 detik -> belum cukup
  const buf = new SampleBuffer(BASELINE.bufferSec);
  isiBuffer(buf, 30, { tMulai: 0 });
  isiBuffer(buf, 41, { tMulai: 70 });
  buf.dropBeforeLastGap();
  const r = analyze(buf, { nowSec: buf.t[buf.t.length - 1] + 0.2 });
  cek('celah panjang -> COLLECTING (bukan angka palsu)',
    r.status === STATUS.COLLECTING, `${r.status}, span ${f(buf.spanSec, 1)} s`);
}

console.log();
console.log(gagal === 0 ? 'HASIL: perilaku celah benar (basi terdeteksi, pemulihan cepat)'
  : `HASIL: ${gagal} pemeriksaan gagal`);
process.exit(gagal === 0 ? 0 : 1);
