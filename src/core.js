// GPverse Engine — core: numeri casuali ripetibili, rumore, matematica
// (c) GPverse — motore grafico per i giochi GPverse

// ---- numeri casuali con seme (stesso seme = stesso disegno) -------------------
export function rng(seed = 1) {
  let s = (typeof seed === 'string' ? hashString(seed) : seed >>> 0) || 1;
  const r = () => {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  r.range = (a, b) => a + r() * (b - a);
  r.int = (a, b) => Math.floor(a + r() * (b - a + 1));
  r.pick = (arr) => arr[Math.floor(r() * arr.length)];
  r.chance = (p) => r() < p;
  return r;
}

export function hashString(str) {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}

// ---- matematica ------------------------------------------------------------------
export const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v;
export const lerp = (a, b, t) => a + (b - a) * t;
export const smoothstep = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
export const fract = (v) => v - Math.floor(v);
export const TAU = Math.PI * 2;

// ---- rumore (value noise 2D, ripetibile e piastrellabile) -----------------------
// period: se indicato il rumore si ripete ogni `period` unità (texture senza cuciture)
export function noise2D(seed = 1) {
  const perm = new Uint8Array(512);
  const r = rng(seed);
  const p = [...Array(256).keys()];
  for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; }
  for (let i = 0; i < 512; i++) perm[i] = p[i & 255];
  const grad = new Float32Array(512);
  for (let i = 0; i < 512; i++) grad[i] = perm[i] / 255;
  const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);

  function n(x, y, period = 0) {
    let xi = Math.floor(x), yi = Math.floor(y);
    const xf = x - xi, yf = y - yi;
    let x1 = xi + 1, y1 = yi + 1;
    if (period) { xi = ((xi % period) + period) % period; yi = ((yi % period) + period) % period; x1 = (xi + 1) % period; y1 = (yi + 1) % period; }
    const h = (a, b) => grad[perm[(a & 255) + perm[b & 255]]];
    const u = fade(xf), v = fade(yf);
    return lerp(lerp(h(xi, yi), h(x1, yi), u), lerp(h(xi, y1), h(x1, y1), u), v);
  }
  // somma di ottave (fBm): 0..1
  n.fbm = (x, y, { octaves = 4, lacunarity = 2, gain = 0.5, period = 0 } = {}) => {
    let amp = 0.5, f = 1, sum = 0, norm = 0;
    for (let o = 0; o < octaves; o++) {
      sum += amp * n(x * f, y * f, period ? period * f : 0);
      norm += amp; amp *= gain; f *= lacunarity;
    }
    return sum / norm;
  };
  // rumore "a creste" per rocce, crepe, venature
  n.ridged = (x, y, opts = {}) => 1 - Math.abs(n.fbm(x, y, opts) * 2 - 1);
  // celle di Voronoi: distanza dal centro più vicino (ciottoli, pietre, scaglie)
  n.cells = (x, y, period = 0) => {
    const xi = Math.floor(x), yi = Math.floor(y);
    let d1 = 9, d2 = 9, id = 0;
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
      let cx = xi + i, cy = yi + j;
      let wx = cx, wy = cy;
      if (period) { wx = ((cx % period) + period) % period; wy = ((cy % period) + period) % period; }
      const k = perm[(wx & 255) + perm[wy & 255]];
      const px = cx + grad[k], py = cy + grad[(k + 37) & 511];
      const d = Math.hypot(px - x, py - y);
      if (d < d1) { d2 = d1; d1 = d; id = k; } else if (d < d2) d2 = d;
    }
    return { d1, d2, edge: d2 - d1, id: id / 255 };
  };
  return n;
}

// ---- tempo e ciclo di gioco --------------------------------------------------------
export function loop(update, { maxDt = 0.1 } = {}) {
  let last = performance.now(), running = true, id = 0;
  const tick = (now) => {
    if (!running) return;
    const dt = Math.min(maxDt, (now - last) / 1000);
    last = now;
    update(dt, now / 1000);
    id = requestAnimationFrame(tick);
  };
  id = requestAnimationFrame(tick);
  return { stop() { running = false; cancelAnimationFrame(id); } };
}

// ---- canvas di lavoro -----------------------------------------------------------------
export function makeCanvas(w, h) {
  const c = (typeof OffscreenCanvas !== 'undefined' && !globalThis.document)
    ? new OffscreenCanvas(w, h)
    : Object.assign(document.createElement('canvas'), { width: w, height: h });
  return c;
}
export const ctx2d = (c) => c.getContext('2d', { willReadFrequently: true });
