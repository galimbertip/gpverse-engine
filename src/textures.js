// GPverse Engine — texture procedurali (senza cuciture, ripetibili con il seme)
// Restituiscono un <canvas>: si usano nel 2D (pattern) o in Three.js (CanvasTexture).
import { noise2D, makeCanvas, ctx2d, clamp, lerp, smoothstep, rng } from './core.js';
import { parse } from './color.js';

function paint(size, fn) {
  const c = makeCanvas(size, size), x = ctx2d(c);
  const img = x.createImageData(size, size), d = img.data;
  for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
    const [r, g, b, a = 255] = fn(i / size, j / size, i, j);
    const k = (j * size + i) * 4;
    d[k] = r; d[k + 1] = g; d[k + 2] = b; d[k + 3] = a;
  }
  x.putImageData(img, 0, 0);
  return c;
}
const col = (c) => { const p = parse(c); return [p.r, p.g, p.b]; };
const mixc = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];

// ogni ricetta: (opzioni) => canvas. P = periodo del rumore (scala) → seamless
export const TEXTURES = {
  erba({ size = 256, seed = 1, base = '#5d8c3a', dark = '#2f5424', light = '#9cc25a', dry = '#a8a050', scale = 8 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark), Lc = col(light), Y = col(dry);
    return paint(size, (u, v) => {
      const big = n.fbm(u * scale, v * scale, { period: scale, octaves: 4 });
      const blade = n.fbm(u * scale * 8, v * scale * 2, { period: scale * 8, octaves: 2 });
      const fine = n(u * scale * 32, v * scale * 32, scale * 32);
      let c = mixc(D, B, smoothstep(0.25, 0.6, big));
      c = mixc(c, Lc, smoothstep(0.55, 0.85, blade) * 0.6);
      c = mixc(c, Y, smoothstep(0.62, 0.8, n.fbm(u * scale * 0.5 + 9, v * scale * 0.5, { period: scale * 0.5 || 1, octaves: 2 })) * 0.35);
      return mul(c, 0.86 + fine * 0.24);
    });
  },
  terra({ size = 256, seed = 2, base = '#8a6a45', dark = '#4f3a26', light = '#b59468', scale = 6, sassi = 0.5 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark), Lc = col(light);
    return paint(size, (u, v) => {
      const f = n.fbm(u * scale, v * scale, { period: scale, octaves: 5 });
      let c = mixc(D, B, smoothstep(0.3, 0.6, f));
      const cell = n.cells(u * scale * 4, v * scale * 4, scale * 4);
      const pebble = smoothstep(0.32, 0.18, cell.d1) * (cell.id > 1 - sassi * 0.5 ? 1 : 0);
      c = mixc(c, Lc, pebble * 0.8);
      c = mul(c, 1 - smoothstep(0.34, 0.4, cell.d1) * pebble * 0.3);
      return mul(c, 0.9 + n(u * scale * 30, v * scale * 30, scale * 30) * 0.2);
    });
  },
  ciottolato({ size = 256, seed = 3, base = '#8b8780', mortar = '#4a463f', scale = 6 } = {}) {
    const n = noise2D(seed), B = col(base), M = col(mortar);
    return paint(size, (u, v) => {
      const c = n.cells(u * scale, v * scale, scale);
      const stone = smoothstep(0.02, 0.12, c.edge);
      const tint = 0.78 + c.id * 0.35;
      const bump = n.fbm(u * scale * 6, v * scale * 6, { period: scale * 6, octaves: 3 });
      // smusso: più chiaro verso l'alto a sinistra di ogni pietra
      let s = mul(B, tint * (0.85 + bump * 0.3) * (1.1 - c.d1 * 0.5));
      return mixc(M, s, stone);
    });
  },
  roccia({ size = 256, seed = 4, base = '#7d7a75', dark = '#3f3c3a', light = '#b8b4aa', scale = 4 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark), Lc = col(light);
    return paint(size, (u, v) => {
      // lastre spigolose (celle) con crepe scure, facce illuminate dall'alto a sinistra
      const c = n.cells(u * scale, v * scale, scale);
      const f = n.fbm(u * scale * 3, v * scale * 3, { period: scale * 3, octaves: 4 });
      const crack = n.ridged(u * scale * 2, v * scale * 2, { period: scale * 2, octaves: 3 });
      let col0 = mixc(D, B, 0.45 + c.id * 0.4 + (f - 0.5) * 0.5);
      col0 = mixc(col0, Lc, smoothstep(0.55, 0.0, c.d1) * 0.35 * (0.5 + c.id));
      col0 = mul(col0, 1 - smoothstep(0.06, 0.0, c.edge) * 0.55);
      col0 = mul(col0, 1 - smoothstep(0.9, 0.99, crack) * 0.45);
      return col0;
    });
  },
  sabbia({ size = 256, seed = 5, base = '#d8c08a', dark = '#b09060', scale = 5 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark);
    return paint(size, (u, v) => {
      const dune = Math.sin((u * scale * 3 + n.fbm(u * scale, v * scale, { period: scale }) * 3) * Math.PI * 2) * 0.5 + 0.5;
      const c = mixc(D, B, 0.4 + dune * 0.4);
      return mul(c, 0.92 + n(u * 200, v * 200, 200) * 0.16);
    });
  },
  neve({ size = 256, seed = 6, base = '#eef3fa', shade = '#b8c8e0', scale = 5 } = {}) {
    const n = noise2D(seed), B = col(base), S = col(shade);
    return paint(size, (u, v) => {
      const f = n.fbm(u * scale, v * scale, { period: scale, octaves: 4 });
      const c = mixc(S, B, smoothstep(0.3, 0.65, f));
      const spark = n(u * 128, v * 128, 128) > 0.93 ? 1.08 : 1;
      return mul(c, spark);
    });
  },
  cenere({ size = 256, seed = 7, base = '#4a4440', dark = '#221e1e', ember = '#e05a20', scale = 6 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark), E = col(ember);
    return paint(size, (u, v) => {
      const f = n.fbm(u * scale, v * scale, { period: scale, octaves: 5 });
      let c = mixc(D, B, smoothstep(0.3, 0.7, f));
      const crack = n.ridged(u * scale * 2, v * scale * 2, { period: scale * 2, octaves: 3 });
      c = mixc(c, E, smoothstep(0.93, 0.99, crack) * 0.9);
      return c;
    });
  },
  acqua({ size = 256, seed = 8, deep = '#1f4f78', base = '#3f7fa8', foam = '#cfe8f0', scale = 4 } = {}) {
    const n = noise2D(seed), D = col(deep), B = col(base), F = col(foam);
    return paint(size, (u, v) => {
      const f = n.fbm(u * scale, v * scale, { period: scale, octaves: 4 });
      const c2 = n.cells(u * scale * 3, v * scale * 3, scale * 3);
      let c = mixc(D, B, smoothstep(0.3, 0.7, f));
      c = mixc(c, F, smoothstep(0.08, 0.0, c2.edge) * 0.35);
      return c;
    });
  },
  legno({ size = 256, seed = 9, base = '#7a5233', dark = '#4a2f1c', light = '#a07448', planks = 4 } = {}) {
    const n = noise2D(seed), B = col(base), D = col(dark), Lc = col(light);
    return paint(size, (u, v) => {
      const p = Math.floor(v * planks), pv = v * planks - p;
      const off = (p * 0.37) % 1;
      const grain = n.fbm((u + off) * 2, pv * 0.5 + p * 3, { period: 0, octaves: 3 });
      const ring = Math.sin((grain * 12 + pv * 2) * Math.PI) * 0.5 + 0.5;
      let c = mixc(B, Lc, ring * 0.35);
      c = mixc(c, D, smoothstep(0.92, 1, pv) + smoothstep(0.06, 0, pv) * 0.6);
      const seam = Math.abs(((u + off * 3) % 1) - 0.5) > 0.495 ? 0.55 : 1;
      return mul(c, (0.9 + n(u * 60, v * 60) * 0.15) * seam);
    });
  },
  marmo({ size = 256, seed = 10, base = '#ece4d4', vein = '#9a8f88', scale = 3 } = {}) {
    const n = noise2D(seed), B = col(base), V = col(vein);
    return paint(size, (u, v) => {
      const f = n.fbm(u * scale, v * scale, { period: scale, octaves: 6 });
      const vv = Math.abs(Math.sin((u + v + f * 2.2) * Math.PI * 2));
      const soft = n.fbm(u * scale * 4, v * scale * 4, { period: scale * 4, octaves: 3 });
      return mul(mixc(V, B, smoothstep(0.0, 0.5, vv) * 0.75 + 0.25), 0.94 + soft * 0.1);
    });
  },
  lava({ size = 256, seed = 11, hot = '#ffd040', mid = '#e04a10', crust = '#2a1410', scale = 4 } = {}) {
    const n = noise2D(seed), H = col(hot), M = col(mid), C = col(crust);
    return paint(size, (u, v) => {
      const c = n.cells(u * scale, v * scale, scale);
      const f = n.fbm(u * scale * 2, v * scale * 2, { period: scale * 2 });
      const glow = smoothstep(0.12, 0.0, c.edge + (f - 0.5) * 0.08);
      return mixc(C, mixc(M, H, glow), glow);
    });
  },
};

// genera una texture per nome: texture('erba', { seed: 3 })
export function texture(name, opts) {
  const f = TEXTURES[name];
  if (!f) throw new Error('GPverse Engine: texture sconosciuta ' + name);
  return f(opts);
}

// ---- terreno a strati (splat) ---------------------------------------------------------
// Fonde più texture secondo una funzione che dice "quanto" di ogni strato c'è in ogni punto.
// layers: [{ tex: canvas, weight: (x, y) => 0..1 }]  (x, y in pixel del risultato)
// Bordi irregolari grazie al rumore: niente confini dritti tra erba e terra.
export function splat(width, height, layers, { seed = 1, edgeNoise = 0.25, tileSize = 128 } = {}) {
  const n = noise2D(seed);
  const out = makeCanvas(width, height), c = ctx2d(out);
  const img = c.createImageData(width, height), d = img.data;
  const src = layers.map(l => {
    const t = l.tex, cx = ctx2d(t);
    return { data: cx.getImageData(0, 0, t.width, t.height).data, w: t.width, h: t.height, weight: l.weight, scale: (l.tileSize ?? tileSize) / t.width };
  });
  // gli strati si sovrappongono in ordine (il successivo copre il precedente secondo il suo peso)
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const jitter = (n.fbm(x / 40, y / 40, { octaves: 3 }) - 0.5) * edgeNoise * 2;
    let r = 0, g = 0, b = 0;
    for (let li = 0; li < src.length; li++) {
      const L = src[li];
      let w = li === 0 ? 1 : clamp(L.weight(x, y) + jitter);
      if (w <= 0.001) continue;
      w = w * w * (3 - 2 * w);
      const tx = Math.floor(x / L.scale) % L.w, ty = Math.floor(y / L.scale) % L.h;
      const k = (ty * L.w + tx) * 4;
      r += (L.data[k] - r) * w; g += (L.data[k + 1] - g) * w; b += (L.data[k + 2] - b) * w;
    }
    const k = (y * width + x) * 4;
    d[k] = r; d[k + 1] = g; d[k + 2] = b; d[k + 3] = 255;
  }
  c.putImageData(img, 0, 0);
  return out;
}

// sparge "decorazioni" (fili d'erba, fiori, sassolini) su un canvas: dà vita ai terreni piatti
export function scatter(canvas, { seed = 1, count = 400, kinds = ['filo', 'fiore', 'sasso'], colors = {}, where = () => true, scale = 1 } = {}) {
  const r = rng(seed), c = ctx2d(canvas);
  const C = { filo: ['#3f6a2a', '#7aa84a', '#a8c86a'], fiore: ['#f0e060', '#f08080', '#e0e0ff', '#c080f0'], sasso: ['#8a8680', '#6a6660', '#a8a49a'], ...colors };
  for (let i = 0; i < count; i++) {
    const x = r() * canvas.width, y = r() * canvas.height;
    if (!where(x, y)) continue;
    const k = r.pick(kinds), s = scale * (0.7 + r() * 0.6);
    c.save(); c.translate(x, y);
    if (k === 'filo') {
      c.strokeStyle = r.pick(C.filo); c.lineWidth = 1 * s; c.lineCap = 'round';
      for (let b = 0; b < 3; b++) { c.beginPath(); c.moveTo(b - 1, 0); c.quadraticCurveTo(b - 1 + (r() - 0.5) * 3 * s, -3 * s, b - 1 + (r() - 0.5) * 5 * s, -6 * s); c.stroke(); }
    } else if (k === 'fiore') {
      c.fillStyle = r.pick(C.fiore);
      for (let p = 0; p < 5; p++) { const a = p / 5 * Math.PI * 2; c.beginPath(); c.arc(Math.cos(a) * 1.4 * s, Math.sin(a) * 1.4 * s, 1.1 * s, 0, Math.PI * 2); c.fill(); }
      c.fillStyle = '#f8d040'; c.beginPath(); c.arc(0, 0, 0.9 * s, 0, Math.PI * 2); c.fill();
    } else {
      const col0 = r.pick(C.sasso);
      c.fillStyle = 'rgba(0,0,0,0.25)'; c.beginPath(); c.ellipse(0.8 * s, 1 * s, 2.4 * s, 1.2 * s, 0, 0, Math.PI * 2); c.fill();
      c.fillStyle = col0; c.beginPath(); c.ellipse(0, 0, 2.2 * s, 1.5 * s, r() * 0.5, 0, Math.PI * 2); c.fill();
      c.fillStyle = 'rgba(255,255,255,0.35)'; c.beginPath(); c.ellipse(-0.6 * s, -0.5 * s, 1 * s, 0.6 * s, 0, 0, Math.PI * 2); c.fill();
    }
    c.restore();
  }
  return canvas;
}
