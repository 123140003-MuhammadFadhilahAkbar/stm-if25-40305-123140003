/**
 * trackerB.js — Metode B: landmark bahu dari MediaPipe Pose Landmarker.
 *
 * Yang dilacak: landmark 11 (bahu kiri) dan 12 (bahu kanan).
 * Sinyal: y(t) = -(y11 + y12) / 2 / lebar_bahu, dengan lebar_bahu = |p12 - p11|.
 *
 * Tanda negatif dipakai karena koordinat gambar tumbuh ke bawah, sedangkan
 * kita ingin "bahu naik" berarti sinyal naik. Pembagian lebar bahu membuat
 * angka tidak bergantung pada jarak orang ke kamera.
 *
 * Rumus ini SAMA dengan Metode A, supaya perbandingan A vs B hanya
 * mencerminkan mutu tracking, bukan beda cara menghitung sinyal.
 *
 * Dua jebakan MediaPipe yang ditangani:
 *  1. Mode VIDEO mewajibkan timestamp naik KETAT. Satu timestamp mundur atau
 *     sama membuat graph internal error dan landmarker tidak pulih sendiri.
 *     Karena itu timestamp dipaksa monoton.
 *  2. Kalau graph tetap error, landmarker dibuat ulang otomatis (maks 3x).
 */

const MODEL_NAME = 'pose_landmarker_lite.task';

// Basis aset ABSOLUT terhadap halaman. Wajib absolut: FilesetResolver
// menyisipkan <script> ke halaman dan model di-fetch dari halaman, sehingga
// path relatif '../assets' salah saat aplikasi tidak di akar situs
// (mis. GitHub Pages /repo/03_respiratory_tracking/).
const aset = new URL('assets/', document.baseURI).href;

let landmarker = null;
let loading = null;
let filesetCache = null;
let lastTs = 0;
let recoveries = 0;
let lastError = null;
let Ctor = null;

export const POSE = { L_SHOULDER: 11, R_SHOULDER: 12 };

export const META = { model: MODEL_NAME };

/**
 * Muat modul MediaPipe dari folder lokal (./assets/), bukan CDN.
 * Alasannya: kalau koneksi lambat atau CDN diblokir, aplikasi tetap jalan.
 */
export function load(onStatus = () => {}) {
  if (landmarker) return Promise.resolve(landmarker);
  if (loading) return loading;

  loading = (async () => {
    onStatus('memuat MediaPipe…');
    const mod = await import(aset + 'vision_bundle.mjs');
    Ctor = mod.PoseLandmarker;

    onStatus('menyiapkan WASM…');
    filesetCache = await mod.FilesetResolver.forVisionTasks(aset + 'wasm');

    onStatus('memuat model pose…');
    landmarker = await Ctor.createFromOptions(filesetCache, {
      baseOptions: { modelAssetPath: aset + MODEL_NAME, delegate: 'GPU' },
      runningMode: 'VIDEO',
      numPoses: 1,
      minPoseDetectionConfidence: 0.5,
      minPosePresenceConfidence: 0.5,
      minTrackingConfidence: 0.5,
    });
    onStatus('siap');
    return landmarker;
  })().catch((e) => {
    loading = null;
    throw e;
  });

  return loading;
}

/** Buang landmarker rusak dan buat ulang. */
async function recover() {
  if (!filesetCache || recoveries >= 3) return false;
  recoveries++;
  try { landmarker && landmarker.close && landmarker.close(); } catch (_) { /* abaikan */ }
  landmarker = null;
  lastTs = 0;
  try {
    landmarker = await Ctor.createFromOptions(filesetCache, {
      baseOptions: { modelAssetPath: aset + MODEL_NAME, delegate: 'GPU' },
      runningMode: 'VIDEO',
      numPoses: 1,
    });
    return true;
  } catch (e) {
    lastError = String(e.message || e);
    return false;
  }
}

/**
 * Proses satu frame.
 * timestampMs: performance.now() saat frame ini diambil (bukan nomor frame).
 * Mengembalikan { ok, y, x, scale, l, r, vis } dengan y & scale dalam piksel video.
 */
export function track(video, timestampMs) {
  if (!landmarker) return { ok: false, reason: 'belum siap' };

  let ts = Math.round(timestampMs);
  if (ts <= lastTs) ts = lastTs + 1;
  lastTs = ts;

  let res;
  try {
    res = landmarker.detectForVideo(video, ts);
  } catch (e) {
    lastError = String(e.message || e).split('\n')[0].slice(0, 160);
    recover().then((done) => { if (!done) lastError += ' (pemulihan gagal)'; });
    return { ok: false, reason: 'graph error', needsRecovery: true };
  }

  const lm = res && res.landmarks && res.landmarks[0];
  if (!lm) return { ok: false, reason: 'bahu tidak terdeteksi' };

  const l = lm[POSE.L_SHOULDER];
  const r = lm[POSE.R_SHOULDER];
  if (!l || !r) return { ok: false, reason: 'landmark bahu tidak lengkap' };

  const vis = Math.min(l.visibility ?? 1, r.visibility ?? 1);
  if (vis <= 0.5) return { ok: false, reason: 'landmark kurang yakin', vis };

  const W = video.videoWidth;
  const H = video.videoHeight;
  const lx = l.x * W, ly = l.y * H;
  const rx = r.x * W, ry = r.y * H;

  const shoulderWidth = Math.hypot(rx - lx, ry - ly);
  if (!(shoulderWidth > 1)) return { ok: false, reason: 'lebar bahu tidak valid' };

  const midY = 0.5 * (ly + ry);

  return {
    ok: true,
    // rumus sinyal yang sama dengan Metode A
    y: -midY / shoulderWidth,
    rawY: midY,
    x: 0.5 * (lx + rx),
    scale: shoulderWidth,
    l: { x: lx, y: ly },
    r: { x: rx, y: ry },
    vis,
  };
}

export function status() {
  return { ready: !!landmarker, loading: !!loading, lastTs, recoveries, lastError };
}
