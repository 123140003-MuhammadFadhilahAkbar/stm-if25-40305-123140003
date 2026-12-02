/**
 * trackerA.js — Metode A: pelacakan klasik tanpa model pose.
 *
 * Yang dilacak: sekumpulan titik di sekitar dua bahu yang DIPILIH PENGGUNA
 * dengan mengeklik bahu kiri lalu bahu kanan. Satu gerakan itu memberi dua
 * hal sekaligus:
 *   1. ROI (kotak) di sekitar kedua titik, tempat titik-titik dilacak;
 *   2. lebar bahu = jarak antara dua klik, dipakai untuk normalisasi.
 *
 * Titiknya dilacak dengan Lucas-Kanade piramidal (implementasi sendiri).
 * CSRT/KCF tidak dipakai karena tidak tersedia di OpenCV.js, dan OpenCV.js
 * sendiri tidak dipakai supaya halaman tidak perlu mengunduh ~9 MB.
 *
 * Sinyal: y(t) = -median(y titik) / lebar_bahu.
 * Median dipakai supaya satu titik yang salah lacak tidak menggeser sinyal.
 * Rumus ini SAMA dengan Metode B, supaya perbandingan adil.
 */

/* --------------------------- konfigurasi --------------------------- */
export const LK = {
  levels: 3,      // level piramida: 3 cukup untuk pergeseran +-28 px
  win: 7,         // radius jendela (15x15 px)
  iters: 10,      // iterasi Gauss-Newton per level
  minEig: 1e-4,   // ambang tekstur: titik di area polos ditolak
  maxErr: 800,    // ambang residual rata-rata
  cols: 5,        // grid titik di dalam ROI
  rows: 3,
};

/* --------------------------- gambar --------------------------- */

/** RGBA -> grayscale Float32. */
export function toGray(rgba, w, h) {
  const out = new Float32Array(w * h);
  for (let i = 0, p = 0; i < out.length; i++, p += 4) {
    out[i] = 0.299 * rgba[p] + 0.587 * rgba[p + 1] + 0.114 * rgba[p + 2];
  }
  return { data: out, w, h };
}

/** Blur 3x3 binomial. Menekan noise sensor sebelum gradient dihitung. */
export function blur3(img) {
  const { data: s, w, h } = img;
  const out = new Float32Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      if (x === 0 || y === 0 || x === w - 1 || y === h - 1) { out[i] = s[i]; continue; }
      out[i] = (s[i - w - 1] + 2 * s[i - w] + s[i - w + 1]
        + 2 * s[i - 1] + 4 * s[i] + 2 * s[i + 1]
        + s[i + w - 1] + 2 * s[i + w] + s[i + w + 1]) / 16;
    }
  }
  return { data: out, w, h };
}

/** Blur Gaussian 5x5 binomial, separabel. */
function gauss5(img) {
  const { data: s, w, h } = img;
  const tmp = new Float32Array(w * h);
  const out = new Float32Array(w * h);
  const K = [1, 4, 6, 4, 1], S = 16;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let a = 0;
      for (let k = -2; k <= 2; k++) {
        const xx = x + k < 0 ? 0 : x + k > w - 1 ? w - 1 : x + k;
        a += K[k + 2] * s[y * w + xx];
      }
      tmp[y * w + x] = a / S;
    }
  }
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let a = 0;
      for (let k = -2; k <= 2; k++) {
        const yy = y + k < 0 ? 0 : y + k > h - 1 ? h - 1 : y + k;
        a += K[k + 2] * tmp[yy * w + x];
      }
      out[y * w + x] = a / S;
    }
  }
  return out;
}

/**
 * Piramida: blur Gaussian lalu decimate 2x.
 * Blur WAJIB sebelum decimate. Tanpa itu tekstur halus terlipat (aliasing)
 * dan perpindahan di level kasar salah beberapa piksel (terukur 4 px -> 12 px).
 */
export function buildPyramid(img, levels) {
  const pyr = [img];
  let cur = img;
  for (let l = 1; l < levels; l++) {
    const w = cur.w >> 1, h = cur.h >> 1;
    if (w < 16 || h < 16) break;
    const sm = gauss5(cur);
    const d = new Float32Array(w * h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) d[y * w + x] = sm[(2 * y) * cur.w + 2 * x];
    }
    cur = { data: d, w, h };
    pyr.push(cur);
  }
  return pyr;
}

/** Sampel bilinear, klamp di tepi. */
function sample(img, x, y) {
  const { data, w, h } = img;
  if (x < 0) x = 0; if (y < 0) y = 0;
  if (x > w - 1) x = w - 1; if (y > h - 1) y = h - 1;
  const x0 = x | 0, y0 = y | 0;
  const x1 = x0 + 1 < w ? x0 + 1 : x0;
  const y1 = y0 + 1 < h ? y0 + 1 : y0;
  const fx = x - x0, fy = y - y0;
  const a = data[y0 * w + x0], b = data[y0 * w + x1];
  const c = data[y1 * w + x0], d = data[y1 * w + x1];
  return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy;
}

/**
 * LK satu level dengan formulasi displacement.
 * p  : pusat jendela di frame SEBELUMNYA (tetap selama iterasi)
 * q0 : tebakan awal pusat jendela di frame SEKARANG
 *
 * Jendela prev TIDAK boleh ikut bergeser mengikuti q. Kalau ikut bergeser,
 * gradient dan intensitas acuan berubah tiap iterasi sehingga hasilnya bukan
 * lagi perpindahan yang sebenarnya.
 */
function lkLevel(prev, next, p, q0, win, iters) {
  const r = win;
  const nWin = (2 * r + 1) ** 2;
  const Ix = new Float32Array(nWin);
  const Iy = new Float32Array(nWin);
  const Ip = new Float32Array(nWin);

  let sumGxx = 0, sumGxy = 0, sumGyy = 0;
  let k = 0;
  for (let dy = -r; dy <= r; dy++) {
    for (let dx = -r; dx <= r; dx++, k++) {
      const x = p.x + dx, y = p.y + dy;
      Ix[k] = 0.5 * (sample(prev, x + 1, y) - sample(prev, x - 1, y));
      Iy[k] = 0.5 * (sample(prev, x, y + 1) - sample(prev, x, y - 1));
      Ip[k] = sample(prev, x, y);
      sumGxx += Ix[k] * Ix[k];
      sumGxy += Ix[k] * Iy[k];
      sumGyy += Iy[k] * Iy[k];
    }
  }

  const det = sumGxx * sumGyy - sumGxy * sumGxy;
  const minEig = 0.5 * (sumGxx + sumGyy)
    - Math.sqrt(0.25 * (sumGxx - sumGyy) ** 2 + sumGxy ** 2);
  if (minEig < LK.minEig * nWin || Math.abs(det) < 1e-12) {
    return { ok: false, d: { x: 0, y: 0 }, err: Infinity };
  }

  const inv = 1 / det;
  let q = { x: q0.x, y: q0.y };
  let err = 0;
  for (let it = 0; it < iters; it++) {
    let bx = 0, by = 0;
    err = 0;
    k = 0;
    for (let dy = -r; dy <= r; dy++) {
      for (let dx = -r; dx <= r; dx++, k++) {
        const dI = sample(next, q.x + dx, q.y + dy) - Ip[k];
        err += dI * dI;
        bx += Ix[k] * dI;
        by += Iy[k] * dI;
      }
    }
    const ux = -(inv * (sumGyy * bx - sumGxy * by));
    const uy = -(inv * (-sumGxy * bx + sumGxx * by));
    q = { x: q.x + ux, y: q.y + uy };
    if (Math.hypot(ux, uy) < 1e-3) break;
  }
  err /= nWin;
  const inside = q.x >= r && q.y >= r && q.x < next.w - r && q.y < next.h - r;
  return { ok: inside && err < LK.maxErr, d: { x: q.x - p.x, y: q.y - p.y }, err };
}

/**
 * Lacak titik dari frame sebelumnya ke frame sekarang secara piramida.
 * Displacement dijumlahkan antar-level: hasil level kasar menjadi tebakan awal
 * level halus, bukan posisi absolut.
 */
export function trackPoints(prevPyr, nextPyr, points, opts = {}) {
  const o = { ...LK, ...opts };
  const L = Math.min(prevPyr.length, nextPyr.length);
  const scale = 2 ** (L - 1);
  const out = [];
  for (const p0 of points) {
    const p = { x: p0.x / scale, y: p0.y / scale };
    let disp = { x: 0, y: 0 };
    let ok = true, err = 0;
    for (let l = L - 1; l >= 0; l--) {
      const q0 = { x: p.x + disp.x, y: p.y + disp.y };
      const r = lkLevel(prevPyr[l], nextPyr[l], p, q0, o.win, o.iters);
      disp = r.d; err = r.err; ok = r.ok;
      if (!ok) break;
      if (l > 0) disp = { x: disp.x * 2, y: disp.y * 2 };
    }
    out.push({
      x: p.x * scale + disp.x,
      y: p.y * scale + disp.y,
      ok, err,
    });
  }
  return out;
}

/** Grid titik merata di dalam ROI (koordinat gambar penuh). */
export function makeGrid(roi, cols = LK.cols, rows = LK.rows, margin = 0.12) {
  const pts = [];
  const mx = roi.w * margin, my = roi.h * margin;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const fx = cols === 1 ? 0.5 : c / (cols - 1);
      const fy = rows === 1 ? 0.5 : r / (rows - 1);
      pts.push({
        x: roi.x + mx + fx * (roi.w - 2 * mx),
        y: roi.y + my + fy * (roi.h - 2 * my),
      });
    }
  }
  return pts;
}

/* --------------------------- perekat per-frame --------------------------- */

/**
 * Satu pelacak Metode A. Dipakai begini:
 *   const t = new TrackerA();
 *   t.setShoulders({x,y}, {x,y});   // dari dua klik pengguna
 *   t.update(rgba, w, h);           // tiap frame
 *   t.signal                        // {ok, y, n}
 */
export class TrackerA {
  constructor() {
    this.pts = [];
    this.prevPyr = null;
    this.shoulderWidth0 = 0;
    this.roi = null;
    this.ok = false;
    this.reason = 'menunggu klik bahu';
  }

  /** Dua titik klik (koordinat gambar penuh) -> ROI + lebar bahu. */
  setShoulders(left, right) {
    const dx = right.x - left.x;
    const dy = right.y - left.y;
    const w = Math.hypot(dx, dy);
    if (!(w > 8)) {
      this.ok = false;
      this.reason = 'dua klik terlalu dekat';
      return false;
    }
    this.shoulderWidth0 = w;

    // ROI: kotak yang mencakup kedua bahu, sedikit dilonggarkan ke atas-bawah
    const padX = w * 0.18;
    const padY = Math.max(w * 0.22, 12);
    const x0 = Math.min(left.x, right.x) - padX;
    const x1 = Math.max(left.x, right.x) + padX;
    const y0 = Math.min(left.y, right.y) - padY;
    const y1 = Math.max(left.y, right.y) + padY;
    this.roi = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };

    this.pts = makeGrid(this.roi, LK.cols, LK.rows);
    this.prevPyr = null;
    this.ok = true;
    this.reason = null;
    return true;
  }

  reset() {
    this.pts = [];
    this.prevPyr = null;
    this.ok = false;
    this.reason = 'menunggu klik bahu';
    this.roi = null;
    this.shoulderWidth0 = 0;
  }

  /**
   * Proses satu frame.
   * Mengembalikan { ok, y, n } — y sudah dinormalisasi lebar bahu.
   */
  update(rgba, w, h) {
    if (!this.ok || !this.pts.length) return { ok: false, reason: this.reason };

    const gray = blur3(toGray(rgba, w, h));
    const pyr = buildPyramid(gray, LK.levels);

    if (!this.prevPyr) {
      this.prevPyr = pyr;
      return { ok: false, reason: 'menyiapkan pelacakan' };
    }

    const tracked = trackPoints(this.prevPyr, pyr, this.pts, {});
    const good = tracked.filter((p) => p.ok && p.err < LK.maxErr);

    this.prevPyr = pyr;

    if (good.length < 3) {
      // terlalu banyak titik hilang: susun ulang grid di ROI semula
      this.pts = makeGrid(this.roi, LK.cols, LK.rows);
      this.prevPyr = pyr;
      return { ok: false, reason: 'titik lacak hilang' };
    }

    this.pts = good;

    // median posisi vertikal titik yang masih valid
    const ys = good.map((p) => p.y).sort((a, b) => a - b);
    const med = ys[ys.length >> 1];

    // rumus sinyal sama dengan Metode B: tanda dibalik, dibagi lebar bahu
    return { ok: true, y: -med / (this.shoulderWidth0 || 1), n: good.length };
  }

  /** Titik aktif untuk digambar di overlay. */
  getPoints() { return this.pts; }
  getRoi() { return this.roi; }
}
