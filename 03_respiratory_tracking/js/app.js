/**
 * app.js — perekat. Tidak berisi algoritma.
 *
 * Tugasnya hanya empat:
 *   1. menyalakan kamera dan mengambil frame;
 *   2. memanggil tracker (A atau B) untuk mendapat y(t);
 *   3. menyerahkan y(t) ke analysis.js;
 *   4. menampilkan hasilnya.
 *
 * Timestamp memakai performance.now() per frame, BUKAN nomor frame, karena
 * webcam bisa tersendat dan jumlah frame tidak sama dengan waktu.
 *
 * Mengganti metode akan MENGOSONGKAN buffer. Sinyal dua metode tidak boleh
 * dicampur, karena satuannya berasal dari sumber berbeda.
 */

import { SampleBuffer, analyze, BASELINE, STATUS, STATUS_LABEL } from './analysis.js';
import { TrackerA } from './trackerA.js';
import * as trackerB from './trackerB.js';

/* ------------------------------ elemen ------------------------------ */
const $ = (id) => document.getElementById(id);
const el = {
  video: $('video'), overlay: $('overlay'), chart: $('chart'),
  btnStart: $('btnStart'), btnStop: $('btnStop'),
  btnA: $('btnA'), btnB: $('btnB'),
  rpm: $('rpm'), status: $('status'), hint: $('hint'),
  trackerNote: $('trackerNote'), fps: $('fps'), nPts: $('nPts'),
  loadNote: $('loadNote'), methodName: $('methodName'),
  progressBar: $('progressBar'), progressFill: $('progressFill'),
};

/* ------------------------------ keadaan ----------------------------- */
const CFG = {
  procW: 320,        // lebar kanvas kerja untuk Metode A
  chartSec: 30,      // grafik menampilkan 30 detik terakhir
  updateMs: 500,     // hitung ulang angka tiap 0,5 s
};

const state = {
  running: false,
  method: null,            // diisi lewat setMethod('B') di akhir berkas
  stream: null,
  buffer: new SampleBuffer(BASELINE.bufferSec),
  frameBuf: [],            // {t, y} untuk grafik (lebih panjang dari buffer)
  trackerA: new TrackerA(),
  aReady: false,           // Metode A sudah dapat dua klik
  aClicks: [],             // klik yang sudah masuk
  bReady: false,
  bLoader: null,
  lastVideoTime: -1,
  lastFrameTs: 0,
  fpsEma: 0,
  lastCalc: 0,
  lastRpm: null,
  lastResult: null,
  nPts: 0,
  noteKind: null,          // null | 'tracker' | 'countdown' | 'user'
};

const work = document.createElement('canvas');
const wctx = work.getContext('2d', { willReadFrequently: true });

/* ------------------------------ kamera ------------------------------ */
async function start() {
  el.btnStart.disabled = true;
  el.btnStart.textContent = 'Menyalakan…';
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
      audio: false,
    });
    el.video.srcObject = state.stream;
    await el.video.play();

    const vw = el.video.videoWidth || 640;
    const vh = el.video.videoHeight || 480;
    work.width = CFG.procW;
    work.height = Math.round(CFG.procW * (vh / vw));
    el.overlay.width = vw;
    el.overlay.height = vh;
    document.querySelector('.video-wrap').style.aspectRatio = `${vw} / ${vh}`;

    resetAll();
    state.running = true;
    el.btnStop.disabled = false;
    el.btnStart.textContent = 'Kamera aktif';
    el.hint.classList.add('hidden');
    requestAnimationFrame(loop);

    if (state.method === 'B') ensureB();
  } catch (e) {
    el.btnStart.disabled = false;
    el.btnStart.textContent = 'Nyalakan kamera';
    setNote('Kamera tidak bisa dibuka: ' + (e.message || e) +
      '. Halaman harus dibuka lewat http://localhost atau https.', true);
  }
}

function stop() {
  state.running = false;
  if (state.stream) state.stream.getTracks().forEach((t) => t.stop());
  state.stream = null;
  el.video.srcObject = null;
  el.btnStop.disabled = true;
  el.btnStart.disabled = false;
  el.btnStart.textContent = 'Nyalakan kamera';
  el.hint.classList.remove('hidden');
  resetAll();
}

/* ------------------------------ reset ------------------------------- */
function resetAll() {
  state.buffer.clear();
  state.frameBuf = [];
  state.trackerA.reset();
  state.aClicks = [];
  state.aReady = false;
  state.lastRpm = null;
  state.lastResult = null;
  state.lastVideoTime = -1;
  state.lastCalc = 0;
  state.nPts = 0;
  el.rpm.textContent = '--';
  el.rpm.classList.add('stale');
  el.nPts.textContent = '--';
  showStatus(STATUS.INITIALIZING);
  setProgress(null);
  drawChart();
}

/* ------------------------------ status ------------------------------ */
function showStatus(status, extra = '') {
  el.status.textContent = STATUS_LABEL[status] || status || '-';
  el.status.dataset.kode = status || '';
  if (extra) el.status.title = extra;
}

function updateMethodLabel() {
  el.methodName.textContent = state.method === 'A' ? 'A · Klasik (LK)' : 'B · Pose (MediaPipe)';
}

/**
 * Bilah progres pengumpulan data. frac = 0..1, atau null untuk menyembunyikan.
 * Tujuannya supaya pengguna tahu aplikasi masih bekerja, bukan macet —
 * hitung mundur berbasis teks saja mudah terasa "diam".
 */
function setProgress(frac) {
  const bar = el.progressBar;
  const fill = el.progressFill;
  if (!bar || !fill) return;
  if (frac === null || frac === undefined) {
    bar.hidden = true;
    fill.style.width = '0%';
    return;
  }
  bar.hidden = false;
  fill.style.width = `${Math.round(100 * Math.max(0, Math.min(1, frac)))}%`;
}

/**
 * Tulis catatan status. Penjaga di sini hanya mencegah penulisan DOM yang
 * benar-benar sama; teks sebelumnya tidak disimpan, karena pesan seperti
 * "mengumpulkan data… N s lagi" berubah terus dan harus ikut diperbarui.
 */
function setNote(text, warn = false) {
  const t = text || '';
  if (el.trackerNote.textContent !== t) el.trackerNote.textContent = t;
  el.trackerNote.classList.toggle('warn', !!warn);
}

/**
 * Catatan punya JENIS, supaya tidak saling menghapus:
 *   'tracker'   alasan tracker gagal (mis. "bahu tidak terdeteksi")
 *   'countdown' hitung mundur pengumpulan data
 *   'user'      petunjuk dari aksi pengguna (klik bahu, ganti metode)
 *   null        kosong
 *
 * Loop hanya boleh menghapus jenis 'tracker'. Hitung mundur dihapus oleh
 * updateReading saat status berubah, bukan oleh loop — kalau loop yang
 * menghapus, teks berkedip karena loop berjalan 40-60x/detik sedangkan
 * hitung mundur hanya ditulis 2x/detik.
 */
function setNoteKind(kind, text, warn = false) {
  state.noteKind = kind;
  setNote(text, warn);
}

/** Hapus catatan HANYA kalau jenisnya cocok. */
function clearNoteIf(kind) {
  if (state.noteKind !== kind) return;
  state.noteKind = null;
  setNote('');
}

/* ------------------------------ loop -------------------------------- */
function loop() {
  if (!state.running) return;
  requestAnimationFrame(loop);

  const v = el.video;
  if (v.readyState < 2 || !v.videoWidth) return;

  // satu frame video diproses sekali saja
  if (v.currentTime === state.lastVideoTime) return;
  state.lastVideoTime = v.currentTime;

  const now = performance.now();
  const tSec = now / 1000;

  // FPS rata-rata bergerak
  if (state.lastFrameTs) {
    const inst = 1000 / Math.max(1, now - state.lastFrameTs);
    state.fpsEma = state.fpsEma ? 0.9 * state.fpsEma + 0.1 * inst : inst;
  }
  state.lastFrameTs = now;
  el.fps.textContent = state.fpsEma ? state.fpsEma.toFixed(0) : '--';

  let res = { ok: false, reason: '' };

  if (state.method === 'B') {
    if (!state.bReady) { ensureB(); res = { ok: false, reason: 'memuat model' }; }
    else res = trackerB.track(v, now);
  } else {
    if (!state.aReady) {
      res = { ok: false, reason: 'klik bahu kiri lalu bahu kanan' };
    } else {
      wctx.drawImage(v, 0, 0, work.width, work.height);
      const img = wctx.getImageData(0, 0, work.width, work.height);
      res = state.trackerA.update(img.data, work.width, work.height);
    }
  }

  if (res.ok) {
    state.nPts = state.method === 'A' ? (res.n || 0) : 2;
    // waktu memakai performance.now(), bukan nomor frame
    state.buffer.push(tSec, res.y);
    state.frameBuf.push({ t: tSec, y: res.y });
    const cut = tSec - CFG.chartSec - 10;
    while (state.frameBuf.length && state.frameBuf[0].t < cut) state.frameBuf.shift();
    // Hanya catatan GAGAL-LACAK yang dihapus di sini. Hitung mundur TIDAK
    // disentuh, karena loop berjalan tiap frame sedangkan hitung mundur
    // ditulis 2x/detik -> teks akan berkedip (terukur 24 transisi/6 detik).
    clearNoteIf('tracker');
  } else {
    state.nPts = state.method === 'A' ? 0 : 0;
    if (res.reason) setNoteKind('tracker', res.reason, true);
    setProgress(null);
  }
  el.nPts.textContent = state.nPts || '--';

  drawOverlay(res);

  if (now - state.lastCalc > CFG.updateMs) {
    state.lastCalc = now;
    updateReading();
  }
}

/* ------------------------------ analisis ---------------------------- */
function updateReading() {
  // nowSec dikirim supaya analyze() bisa mendeteksi data basi saat
  // pelacakan berhenti (tidak ada sampel baru, isi buffer tidak berubah).
  const res = analyze(state.buffer, {
    prevRpm: state.lastRpm,
    nowSec: performance.now() / 1000,
  });

  if (res.status === STATUS.VALID || res.status === STATUS.UNSTABLE) {
    state.lastRpm = res.rpm;
    el.rpm.textContent = res.rpm.toFixed(1);
    el.rpm.classList.remove('stale');
    showStatus(res.status,
      `${res.nPeaks} puncak, ${res.nIntervals} interval, median ${res.medianIntervalSec.toFixed(2)} s`);
    // Progres hanya relevan selama pengumpulan data. Setelah angka siap,
    // bilahnya disembunyikan supaya tidak menetap sebagai elemen mati.
    setProgress(null);
    state.noteKind = null;
    setNote('');
  } else {
    el.rpm.textContent = '--';
    el.rpm.classList.add('stale');
    showStatus(res.status, res.reason || '');
    if (res.status === STATUS.GAP && res.stale) {
      // Pelacakan berhenti: belum ada sampel baru, jadi tidak ada yang perlu
      // dibuang. Cukup jangan tampilkan angka lama sebagai valid.
      el.rpm.textContent = '--';
      el.rpm.classList.add('stale');
      state.lastRpm = null;
      setNoteKind('tracker',
        `Tidak ada data ${res.gapSec.toFixed(1)} s. Pastikan bahu terlihat kamera.`, true);
      setProgress(null);
    } else if (res.status === STATUS.GAP) {
      // Buang HANYA data sebelum celah, bukan seluruh buffer. Data sesudah
      // celah masih sah dan sudah melewati filter; mempertahankannya membuat
      // aplikasi pulih seketika, bukan menunggu 41 detik lagi.
      // Ini aman karena SampleBuffer menyimpan 5 detik lebih panjang daripada
      // durasi analisis, jadi span tidak bisa mentok di bawah ambang.
      const dibuang = state.buffer.dropBeforeLastGap();

      // window yang MEMUAT celah tidak bermakna: itu diisi interpolasi linear
      // (data palsu). Tapi respons-nya sudah dihitung di atas dengan buffer
      // lama, jadi angka lama tidak boleh ditampilkan lagi.
      state.lastRpm = null;
      el.rpm.textContent = '--';
      el.rpm.classList.add('stale');

      const sisa = state.buffer.spanSec;
      if (sisa >= BASELINE.bufferSec) {
        setNoteKind('tracker',
          `Pelacakan terputus ${res.gapSec.toFixed(1)} s. ${dibuang} sampel sebelum celah dibuang; data sesudahnya dipakai.`, true);
      } else {
        const kurang = Math.max(0, BASELINE.bufferSec - sisa);
        setNoteKind('countdown',
          `Pelacakan terputus ${res.gapSec.toFixed(1)} s. Mengumpulkan ${kurang.toFixed(0)} s lagi.`, true);
        setProgress(0.5 * (1 - kurang / BASELINE.bufferSec));
      }
    } else if (res.status === STATUS.COLLECTING) {
      const sisa = Math.max(0, res.needSec);
      setNoteKind('countdown', `Mengumpulkan data… ${sisa.toFixed(0)} s lagi.`);
      setProgress(0.5 * (1 - sisa / BASELINE.bufferSec));
    }
  }

  state.lastResult = res;
  drawChart();
}

/* ------------------------------ grafik ------------------------------ */
function drawChart() {
  const c = el.chart;
  const dpr = window.devicePixelRatio || 1;
  const cssW = c.clientWidth || 480;
  const cssH = 150;
  if (c.width !== Math.round(cssW * dpr) || c.height !== Math.round(cssH * dpr)) {
    c.width = Math.round(cssW * dpr);
    c.height = Math.round(cssH * dpr);
  }
  const ctx = c.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssW, cssH);

  const padL = 8, padR = 8, padT = 8, padB = 16;
  const pw = cssW - padL - padR;
  const ph = cssH - padT - padB;

  ctx.strokeStyle = '#2a3444';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(padL, padT + ph);
  ctx.lineTo(padL + pw, padT + ph);
  ctx.stroke();

  const res = state.lastResult;
  const data = (res && res.series && res.series.length)
    ? Array.from(res.series)
    : state.frameBuf.map((d) => d.y);

  if (data.length < 3) {
    ctx.fillStyle = '#5b6a7d';
    ctx.font = '12px Segoe UI, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('menunggu data…', padL + pw / 2, padT + ph / 2);
    return;
  }

  let lo = Infinity, hi = -Infinity;
  for (const v of data) { if (v < lo) lo = v; if (v > hi) hi = v; }
  if (!(hi > lo)) { lo -= 1; hi += 1; }
  const pad = (hi - lo) * 0.12;
  lo -= pad; hi += pad;

  const X = (i) => padL + pw * (i / (data.length - 1));
  const Y = (v) => padT + ph * (1 - (v - lo) / (hi - lo));

  // garis nol
  if (lo < 0 && hi > 0) {
    ctx.strokeStyle = '#33405a';
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(padL, Y(0));
    ctx.lineTo(padL + pw, Y(0));
    ctx.stroke();
    ctx.setLineDash([]);
  }

  ctx.strokeStyle = '#4aa3ff';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  for (let i = 0; i < data.length; i++) {
    const x = X(i), y = Y(data[i]);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.stroke();

  // puncak
  if (res && res.peaks) {
    ctx.fillStyle = '#ff8a3d';
    for (const p of res.peaks) {
      ctx.beginPath();
      ctx.arc(X(p), Y(data[p]), 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

/* ------------------------------ overlay ----------------------------- */
/**
 * Gambar overlay.
 *
 * PENTING soal skala: titik dari Metode B sudah dalam koordinat video, tetapi
 * ROI dan titik lacak Metode A ada dalam koordinat KANVAS KERJA (mis. 320x213).
 * Kanvas overlay berukuran piksel video (mis. 1000x667), jadi koordinat kerja
 * harus diskalakan naik saat MENGGAMBAR saja. Koordinat internal tracker tidak
 * diubah, karena tracker memang bekerja di kanvas kerja.
 *
 * Tanpa perkalian ini, kotak ROI tampak mengecil dan bergeser ke kiri atas,
 * sementara lingkaran oranye hasil klik (yang disimpan dalam koordinat overlay)
 * tetap tepat. Gejalanya: "klik pas, tapi kotaknya tidak".
 */
function drawOverlay(res) {
  const c = el.overlay;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, c.width, c.height);

  if (state.method === 'B') {
    if (res.ok && res.l && res.r) {
      ctx.strokeStyle = 'rgba(63,208,127,.95)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(res.l.x, res.l.y);
      ctx.lineTo(res.r.x, res.r.y);
      ctx.stroke();
      for (const p of [res.l, res.r]) {
        ctx.fillStyle = 'rgba(74,163,255,.95)';
        ctx.beginPath();
        ctx.arc(p.x, p.y, 5, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#0d1117';
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }
    return;
  }

  // Metode A: skala kerja -> overlay
  const sx = c.width / (work.width || 1);
  const sy = c.height / (work.height || 1);

  const roi = state.trackerA.getRoi();
  if (roi) {
    ctx.strokeStyle = 'rgba(255,138,61,.9)';
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 4]);
    ctx.strokeRect(roi.x * sx, roi.y * sy, roi.w * sx, roi.h * sy);
    ctx.setLineDash([]);
  }
  const r = Math.max(3, 3 * sx / 2);
  for (const p of state.trackerA.getPoints()) {
    ctx.fillStyle = 'rgba(74,163,255,.95)';
    ctx.beginPath();
    ctx.arc(p.x * sx, p.y * sy, r, 0, Math.PI * 2);
    ctx.fill();
  }
  // lingkaran klik sudah dalam koordinat overlay, jangan diskalakan lagi
  ctx.fillStyle = 'rgba(255,138,61,.95)';
  for (const p of state.aClicks) {
    ctx.beginPath();
    ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
    ctx.fill();
  }
}

/* ------------------------------ klik ROI ---------------------------- */
/**
 * Klik diterima dalam koordinat overlay (piksel video, mis. 1000x667),
 * tetapi TrackerA bekerja di kanvas kerja (mis. 320x213). Tanpa konversi,
 * ROI jatuh di luar kanvas dan semua titik lacak ditolak — inilah penyebab
 * pesan "titik lacak hilang".
 */
function overlayToWork(px, py) {
  const vw = el.overlay.width || 1;
  const vh = el.overlay.height || 1;
  return {
    x: px * (work.width / vw),
    y: py * (work.height / vh),
  };
}

el.overlay.addEventListener('click', (e) => {
  if (state.method !== 'A' || !state.running) return;
  const rect = el.overlay.getBoundingClientRect();
  const vx = (e.clientX - rect.left) * (el.overlay.width / rect.width);
  const vy = (e.clientY - rect.top) * (el.overlay.height / rect.height);

  state.aClicks.push({ x: vx, y: vy });
  if (state.aClicks.length === 1) {
    setNoteKind('user', 'Bagus. Sekarang klik bahu KANAN.');
    return;
  }

  const [p1, p2] = state.aClicks;
  // urutkan kiri-kanan supaya "bahu kiri" konsisten, tidak bergantung urutan klik
  const leftV = p1.x <= p2.x ? p1 : p2;
  const rightV = p1.x <= p2.x ? p2 : p1;

  // konversi ke koordinat kanvas kerja sebelum diserahkan ke tracker
  const left = overlayToWork(leftV.x, leftV.y);
  const right = overlayToWork(rightV.x, rightV.y);

  if (state.trackerA.setShoulders(left, right)) {
    state.aReady = true;
    state.buffer.clear();
    state.frameBuf = [];
    state.lastRpm = null;
    setNoteKind('user', 'Pelacakan dimulai. Duduk tenang dan bernapas normal.');
  } else {
    state.aClicks = [];
    setNoteKind('user', 'Dua klik terlalu dekat. Ulangi: klik bahu kiri, lalu bahu kanan.', true);
  }
});

/* ------------------------------ metode ------------------------------ */
function setMethod(m) {
  if (state.method === m) return;
  state.method = m;
  el.btnA.classList.toggle('active', m === 'A');
  el.btnB.classList.toggle('active', m === 'B');

  // JANGAN mencampur sinyal dua metode: buffer selalu dikosongkan
  state.buffer.clear();
  state.frameBuf = [];
  state.lastRpm = null;
  state.lastResult = null;
  state.aClicks = [];
  state.aReady = false;
  state.trackerA.reset();
  el.rpm.textContent = '--';
  el.rpm.classList.add('stale');
  updateMethodLabel();
  showStatus(state.running ? STATUS.COLLECTING : STATUS.INITIALIZING);
  setProgress(null);
  drawChart();

  if (m === 'B') {
    setNoteKind('user', state.bReady ? '' : 'memuat model…');
    ensureB();
  } else {
    setNoteKind('user', 'Klik bahu KIRI, lalu bahu KANAN, di gambar kamera.');
  }
}

function ensureB() {
  if (state.bReady || state.bLoader) return;
  state.bLoader = trackerB.load((s) => {
    el.loadNote.textContent = s === 'siap' ? '' : `Memuat MediaPipe: ${s}`;
  }).then(() => {
    state.bReady = true;
    el.loadNote.textContent = '';
    setNote('');
  }).catch((e) => {
    state.bLoader = null;
    el.loadNote.textContent = '';
    setNote('Gagal memuat MediaPipe: ' + (e.message || e) +
      '. Pastikan folder assets/ lengkap.', true);
  });
}

/* ------------------------------ tombol ------------------------------ */
el.btnStart.addEventListener('click', start);
el.btnStop.addEventListener('click', stop);
el.btnA.addEventListener('click', () => setMethod('A'));
el.btnB.addEventListener('click', () => setMethod('B'));
window.addEventListener('resize', drawChart);

/* ------------------------------ mulai ------------------------------- */
// Teks privasi sengaja ditulis di index.html, bukan diisi dari sini, supaya
// tetap tampil walaupun modul JavaScript gagal dimuat.
setMethod('B');   // B dulu: paling cepat memberi data nyata
drawChart();

// Hook untuk pemeriksaan saat pengembangan. Tidak dipakai oleh aplikasi.
window.__rt = { state, CFG, BASELINE };
