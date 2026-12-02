/**
 * analysis.js — Stage 3: dari buffer sinyal bahu menjadi angka napas/menit.
 *
 * Modul ini bebas DOM, jadi bisa diuji di Node maupun dipakai di browser.
 *
 * Alur (baseline final):
 *   buffer 41 s (timestamp asli)
 *     -> tolak celah > 1 s                                  (cegah data palsu)
 *     -> resample seragam 25 Hz
 *     -> band-pass 0,10-0,70 Hz, zero-phase, SELURUH buffer
 *     -> buang margin 8 s awal + 8 s akhir
 *     -> ambil 25 s di TENGAH area valid
 *     -> deteksi puncak (jarak min 1,2 s + prominensi adaptif)
 *     -> RPM = 60 / MEDIAN interval antar-puncak
 *
 * Latensi: margin ekor (8 s) + panjang window (25 s) = 33 s secara teoretis;
 * terukur 19 s untuk berpindah dari 12 ke 30 RPM (lihat tools/_uji_final_a.py).
 */

import { FS, bandpassZeroPhase, BAND } from './filter.js';

export const BASELINE = {
  fs: FS,
  bufferSec: 41,          // 8 + 25 + 8
  headMarginSec: 8,
  tailMarginSec: 8,
  windowSec: 25,
  minPeakDistSec: 1.2,
  minPeaks: 3,            // minimal 3 puncak = 2 interval
  promK: 0.35,            // prominensi = 0,35 x simpangan baku window
  maxGapSec: 1.0,         // celah tracking di atas ini -> window tidak valid
  stabilityRpm: 1.0,      // penanda "kurang stabil", BUKAN penjaga validitas
};

/**
 * Status yang ditampilkan.
 *
 * Catatan penting soal cakupan penanda: `stabilityRpm` hanya menandai estimasi
 * yang BERGETAR. Ia buta terhadap gerakan badan, karena gerakan badan
 * menghasilkan angka yang stabil tapi salah (terukur: galat 2,85 RPM dengan
 * perubahan antar-window hanya 0,29 RPM). Karena itu perubahan angka TIDAK
 * digantungkan pada penanda ini.
 */
export const STATUS = {
  INITIALIZING: 'INITIALIZING',
  COLLECTING: 'COLLECTING',
  VALID: 'VALID',
  UNSTABLE: 'UNSTABLE',        // angka ditampilkan, diberi label "kurang stabil"
  INSUFFICIENT: 'INSUFFICIENT',
  GAP: 'GAP',                  // celah tracking terlalu panjang
};

/** Label bahasa Indonesia untuk UI, sesuai spesifikasi tugas. */
export const STATUS_LABEL = {
  INITIALIZING: 'menyiapkan',
  COLLECTING: 'mengumpulkan data',
  VALID: 'siap',
  UNSTABLE: 'kurang stabil',
  INSUFFICIENT: 'sinyal tidak cukup',
  GAP: 'pelacakan terputus',
};

/* ------------------------------------------------------------------ */
/* Buffer sampel                                                       */
/* ------------------------------------------------------------------ */

/**
 * Buffer dering dengan cap waktu asli.
 *
 * PENTING: kapasitas penyimpanan dibuat lebih panjang daripada durasi yang
 * diminta analisis. Kalau sama persis, data tertua terpotong tepat pada
 * batas sehingga span tidak pernah mencapai durasi yang diminta (span
 * mentok di 40,99 s untuk buffer 41 s) dan status COLLECTING tidak pernah
 * berakhir. Sisa 5 detik memberi ruang untuk itu.
 */
export class SampleBuffer {
  constructor(keepSec = BASELINE.bufferSec) {
    this.keepSec = keepSec;
    this.capacitySec = keepSec + 5;
    this.t = [];
    this.y = [];
  }

  push(t, y) {
    if (!Number.isFinite(t) || !Number.isFinite(y)) return;
    this.t.push(t);
    this.y.push(y);
    const cut = t - this.capacitySec;
    let drop = 0;
    while (drop < this.t.length && this.t[drop] < cut) drop++;
    if (drop > 0) {
      this.t.splice(0, drop);
      this.y.splice(0, drop);
    }
  }

  get spanSec() {
    if (this.t.length < 2) return 0;
    return this.t[this.t.length - 1] - this.t[0];
  }

  /** Celah terpanjang antar-sampel berurutan, dalam detik. */
  maxGap() {
    let g = 0;
    for (let i = 1; i < this.t.length; i++) {
      const d = this.t[i] - this.t[i - 1];
      if (d > g) g = d;
    }
    return g;
  }

  /**
   * Buang HANYA sampel sebelum celah terpanjang, pertahankan sesudahnya.
   *
   * Dipakai saat pelacakan terputus: data sebelum celah tidak boleh dicampur
   * dengan data sesudahnya, tetapi data sesudah celah masih sah. Karena itu
   * tidak perlu menunggu 41 detik lagi dari nol.
   *
   * Mengembalikan { index, gapSec, dibuang } — dibuang = jumlah sampel yang
   * dihapus, atau 0 kalau tidak ada celah.
   */
  dropBeforeLastGap(minGapSec = BASELINE.maxGapSec) {
    let gi = -1;
    let gapSec = 0;
    for (let i = 1; i < this.t.length; i++) {
      const d = this.t[i] - this.t[i - 1];
      if (d > gapSec) {
        gapSec = d;
        if (d > minGapSec) gi = i;
      }
    }
    if (gi <= 0) return { index: 0, gapSec, dibuang: 0 };
    this.t.splice(0, gi);
    this.y.splice(0, gi);
    return { index: gi, gapSec, dibuang: gi };
  }

  clear() {
    this.t = [];
    this.y = [];
  }
}

/* ------------------------------------------------------------------ */
/* Resampling                                                          */
/* ------------------------------------------------------------------ */

/**
 * Ubah sampel tak seragam menjadi grid seragam pada fs tertentu.
 * Interpolasi linear; sampel di luar rentang data tidak dibuat.
 *
 * PERINGATAN: interpolasi mengisi celah dengan garis lurus, yaitu data palsu.
 * Karena itu pemanggil wajib memeriksa celah lebih dulu (lihat analyze()).
 */
export function resample(t, y, fs = FS) {
  const n = t.length;
  if (n < 2) return { t: [], y: new Float64Array(0) };
  const t0 = t[0];
  const t1 = t[n - 1];
  const m = Math.max(2, Math.floor((t1 - t0) * fs) + 1);
  const outT = new Array(m);
  const outY = new Float64Array(m);
  let j = 0;
  for (let i = 0; i < m; i++) {
    const ti = t0 + i / fs;
    outT[i] = ti;
    while (j < n - 2 && t[j + 1] < ti) j++;
    const a = t[j];
    const b = t[j + 1];
    if (b > a) {
      let u = (ti - a) / (b - a);
      if (u < 0) u = 0;
      if (u > 1) u = 1;
      outY[i] = y[j] + (y[j + 1] - y[j]) * u;
    } else {
      outY[i] = y[j];
    }
  }
  return { t: outT, y: outY };
}

/* ------------------------------------------------------------------ */
/* Deteksi puncak                                                      */
/* ------------------------------------------------------------------ */

/**
 * Puncak lokal dengan jarak minimum dan prominensi.
 *
 * Prominensi dihitung relatif terhadap simpangan baku window, bukan angka
 * piksel tetap, karena amplitudo gerak bahu berbeda tiap orang dan jarak
 * kamera. Ini juga membuat metode A dan B bisa memakai ambang yang sama
 * meski satuannya berbeda (piksel vs lebar bahu).
 */
export function findPeaks(x, fs = FS, minDistSec = BASELINE.minPeakDistSec, promK = BASELINE.promK) {
  const n = x.length;
  if (n < 3) return { idx: [], prom: [] };

  let mean = 0;
  for (let i = 0; i < n; i++) mean += x[i];
  mean /= n;

  let sd = 0;
  for (let i = 0; i < n; i++) sd += (x[i] - mean) * (x[i] - mean);
  sd = Math.sqrt(sd / n);
  const minProm = promK * sd;

  const minDist = Math.max(1, Math.round(minDistSec * fs));

  // kandidat puncak: lebih tinggi dari tetangga kiri dan tidak lebih rendah
  // dari tetangga kanan (>= supaya plato tidak terhitung dua kali)
  const cand = [];
  for (let i = 1; i < n - 1; i++) {
    if (x[i] > x[i - 1] && x[i] >= x[i + 1]) cand.push(i);
  }

  /**
   * Prominensi = tinggi puncak di atas lembah terdalam di antara puncak ini
   * dan puncak lebih tinggi terdekat. Disederhanakan: selisih terhadap
   * lembah terdekat di kiri dan kanan, diambil yang lebih tinggi.
   */
  const promOf = (i) => {
    const v = x[i];
    let lm = v;
    for (let k = i - 1; k >= 0; k--) {
      if (x[k] > v) break;
      if (x[k] < lm) lm = x[k];
    }
    let rm = v;
    for (let k = i + 1; k < n; k++) {
      if (x[k] > v) break;
      if (x[k] < rm) rm = x[k];
    }
    return v - Math.max(lm, rm);
  };

  const kept = [];
  const keptProm = [];
  for (const i of cand) {
    const p = promOf(i);
    if (p < minProm) continue;
    if (kept.length && i - kept[kept.length - 1] < minDist) {
      // dua kandidat terlalu rapat: simpan yang lebih tinggi
      if (x[i] > x[kept[kept.length - 1]]) {
        kept[kept.length - 1] = i;
        keptProm[keptProm.length - 1] = p;
      }
      continue;
    }
    kept.push(i);
    keptProm.push(p);
  }

  return { idx: kept, prom: keptProm, sd, minProm };
}

/* ------------------------------------------------------------------ */
/* Estimasi laju                                                       */
/* ------------------------------------------------------------------ */

/**
 * RPM dari MEDIAN interval antar-puncak.
 *
 * Mengapa median, bukan rata-rata: satu puncak yang hilang atau ganda
 * menggeser rata-rata jauh lebih besar daripada median. Terukur pada 12 RPM:
 * puncak hilang -> rata-rata 9,58 (meleset 2,4) sedangkan median 11,73;
 * puncak ganda -> rata-rata 14,37 sedangkan median 12,24.
 *
 * Mengapa interval, bukan "jumlah puncak x 60 / panjang window": cara itu
 * mengasumsikan window dimulai dan diakhiri pada fasa napas yang sama,
 * asumsi yang tidak berlaku.
 */
export function rpmFromPeaks(idx, fs = FS) {
  if (!idx || idx.length < 2) return null;
  const intervals = [];
  for (let i = 1; i < idx.length; i++) {
    const d = (idx[i] - idx[i - 1]) / fs;
    if (d > 0) intervals.push(d);
  }
  if (!intervals.length) return null;

  const sorted = intervals.slice().sort((a, b) => a - b);
  const m = sorted.length >> 1;
  const med = sorted.length % 2 ? sorted[m] : 0.5 * (sorted[m - 1] + sorted[m]);
  if (med <= 0) return null;

  let mean = 0;
  for (const d of intervals) mean += d;
  mean /= intervals.length;

  let sd = 0;
  for (const d of intervals) sd += (d - mean) * (d - mean);
  sd = Math.sqrt(sd / intervals.length);

  return {
    rpm: 60 / med,
    medianIntervalSec: med,
    meanIntervalSec: mean,
    nIntervals: intervals.length,
    intervalSd: sd,
  };
}

/* ------------------------------------------------------------------ */
/* Orkestrasi: satu pemanggilan = satu estimasi                        */
/* ------------------------------------------------------------------ */

/**
 * Jalankan seluruh rantai pada buffer.
 * opts.prevRpm: estimasi sebelumnya, untuk penanda kestabilan (opsional).
 */
export function analyze(buffer, opts = {}) {
  const cfg = { ...BASELINE, ...opts };
  const span = buffer.spanSec;

  /**
   * Deteksi data BASI.
   *
   * Kalau pelacakan berhenti, tidak ada sampel baru yang masuk, sehingga
   * isi buffer tidak berubah dan `span` tetap terlihat cukup. Tanpa
   * pemeriksaan ini, aplikasi akan terus menampilkan angka lama seolah-olah
   * masih berlaku — angka basi yang menyamar valid.
   *
   * Karena itu pemanggil wajib memberi opts.nowSec (waktu sekarang). Selisih
   * antara waktu sekarang dan sampel terakhir dibandingkan dengan maxGapSec.
   */
  if (Number.isFinite(opts.nowSec) && buffer.t.length) {
    const terakhir = buffer.t[buffer.t.length - 1];
    const diam = opts.nowSec - terakhir;
    if (diam > cfg.maxGapSec) {
      return {
        status: STATUS.GAP,
        gapSec: diam,
        maxGapSec: cfg.maxGapSec,
        stale: true,
        span,
      };
    }
  }

  if (buffer.t.length < 10 || span < 5) {
    return { status: STATUS.INITIALIZING, needSec: Math.max(0, cfg.bufferSec - span), span };
  }

  // celah tracking: ditolak sebelum resample, karena resample akan
  // mengisi celah dengan garis lurus (data palsu)
  const gap = buffer.maxGap();
  if (gap > cfg.maxGapSec) {
    return {
      status: STATUS.GAP,
      gapSec: gap,
      maxGapSec: cfg.maxGapSec,
      span,
      needSec: Math.max(0, cfg.bufferSec - span),
    };
  }

  if (span < cfg.bufferSec) {
    return {
      status: STATUS.COLLECTING,
      progress: span / cfg.bufferSec,
      needSec: cfg.bufferSec - span,
      span,
    };
  }

  // 1. resample ke grid seragam
  const rs = resample(buffer.t, buffer.y, cfg.fs);
  const n = rs.y.length;

  // 2. filter seluruh buffer (zero-phase)
  const filt = bandpassZeroPhase(rs.y);

  // 3. buang margin, ambil window di TENGAH area valid
  const head = Math.round(cfg.headMarginSec * cfg.fs);
  const tail = Math.round(cfg.tailMarginSec * cfg.fs);
  const winN = Math.round(cfg.windowSec * cfg.fs);
  const validStart = head;
  const validEnd = n - tail;
  const validLen = validEnd - validStart;

  if (validLen < winN) {
    return {
      status: STATUS.INSUFFICIENT,
      reason: 'area valid lebih pendek dari window',
      validLenSec: validLen / cfg.fs,
      span,
    };
  }

  const wStart = validStart + Math.floor((validLen - winN) / 2);
  const wEnd = wStart + winN;
  const win = filt.slice(wStart, wEnd);
  const winT = rs.t.slice(wStart, wEnd);

  // 4. puncak & RPM
  const pk = findPeaks(win, cfg.fs, cfg.minPeakDistSec, cfg.promK);

  if (pk.idx.length < cfg.minPeaks) {
    return {
      status: STATUS.INSUFFICIENT,
      reason: `puncak hanya ${pk.idx.length}, minimal ${cfg.minPeaks}`,
      nPeaks: pk.idx.length,
      span,
      window: { t0: winT[0], t1: winT[winT.length - 1] },
      series: win,
      seriesT: winT,
      peaks: pk.idx,
    };
  }

  const est = rpmFromPeaks(pk.idx, cfg.fs);

  // 5. penanda kestabilan: hanya penanda, TIDAK menggugurkan angka
  let unstable = false;
  let deltaRpm = null;
  if (Number.isFinite(opts.prevRpm) && Number.isFinite(est.rpm)) {
    deltaRpm = Math.abs(est.rpm - opts.prevRpm);
    unstable = deltaRpm > cfg.stabilityRpm;
  }

  return {
    status: unstable ? STATUS.UNSTABLE : STATUS.VALID,
    rpm: est.rpm,
    medianIntervalSec: est.medianIntervalSec,
    meanIntervalSec: est.meanIntervalSec,
    nIntervals: est.nIntervals,
    intervalSd: est.intervalSd,
    deltaRpm,
    stabilityRpm: cfg.stabilityRpm,
    nPeaks: pk.idx.length,
    peaks: pk.idx,
    peakProm: pk.prom,
    series: win,
    seriesT: winT,
    window: { t0: winT[0], t1: winT[winT.length - 1] },
    span,
    maxGap: gap,
    band: BAND,
    lagSec: cfg.tailMarginSec + (validLen - winN) / (2 * cfg.fs),
  };
}
