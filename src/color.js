// GPverse Engine — colori, rampe e palette
// L'idea chiave: non scelgo colori a mano uno per uno. Da UN colore base il motore ricava
// la rampa luce→ombra "da pittore": le ombre virano verso il freddo, le luci verso il caldo.
import { clamp, lerp } from './core.js';

// ---- conversioni ---------------------------------------------------------------------
export function parse(c) {
  if (Array.isArray(c)) return { r: c[0], g: c[1], b: c[2], a: c[3] ?? 1 };
  if (typeof c === 'object') return { a: 1, ...c };
  if (typeof c === 'number') return { r: (c >> 16) & 255, g: (c >> 8) & 255, b: c & 255, a: 1 };
  c = c.trim();
  if (c[0] === '#') {
    let h = c.slice(1);
    if (h.length <= 4) h = [...h].map(x => x + x).join('');
    const n = parseInt(h.slice(0, 6), 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255, a: h.length === 8 ? parseInt(h.slice(6), 16) / 255 : 1 };
  }
  const m = c.match(/rgba?\(([^)]+)\)/);
  if (m) { const [r, g, b, a = 1] = m[1].split(',').map(Number); return { r, g, b, a }; }
  const hm = c.match(/hsla?\(([^)]+)\)/);
  if (hm) { const [h, s, l, a = 1] = hm[1].split(',').map(v => parseFloat(v)); return { ...hsl2rgb(h, s / 100, l / 100), a }; }
  throw new Error('GPverse Engine: colore non riconosciuto ' + c);
}
export const hex = (c) => { const { r, g, b } = parse(c); return '#' + [r, g, b].map(v => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join(''); };
export const css = (c, alpha) => { const { r, g, b, a } = parse(c); return `rgba(${Math.round(r)},${Math.round(g)},${Math.round(b)},${alpha ?? a})`; };
export const toInt = (c) => { const { r, g, b } = parse(c); return (Math.round(r) << 16) | (Math.round(g) << 8) | Math.round(b); };

export function rgb2hsl({ r, g, b }) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2;
  let h = 0, s = 0;
  if (mx !== mn) {
    const d = mx - mn;
    s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
    h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    h *= 60;
  }
  return { h, s, l };
}
export function hsl2rgb(h, s, l) {
  h = ((h % 360) + 360) % 360 / 360;
  if (s === 0) return { r: l * 255, g: l * 255, b: l * 255 };
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
  const f = (t) => { t = (t + 1) % 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < 1 / 2 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; };
  return { r: f(h + 1 / 3) * 255, g: f(h) * 255, b: f(h - 1 / 3) * 255 };
}

export function mix(a, b, t) {
  a = parse(a); b = parse(b);
  return hex({ r: lerp(a.r, b.r, t), g: lerp(a.g, b.g, t), b: lerp(a.b, b.b, t) });
}
export function shift(c, { h = 0, s = 0, l = 0 } = {}) {
  const x = rgb2hsl(parse(c));
  return hex(hsl2rgb(x.h + h, clamp(x.s + s), clamp(x.l + l)));
}
export const lighten = (c, v) => shift(c, { l: v });
export const darken = (c, v) => shift(c, { l: -v });
export const luminance = (c) => { const { r, g, b } = parse(c); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };

// ---- rampa "da pittore" --------------------------------------------------------------
// steps colori dal più scuro al più chiaro; base al centro.
// hueShift: di quanti gradi le ombre vanno verso il blu/viola e le luci verso il giallo.
export function ramp(base, { steps = 5, hueShift = 24, spread = 0.32, satShift = 0.1 } = {}) {
  const b = rgb2hsl(parse(base));
  const out = [];
  const towards = (h, target, amt) => { let d = ((target - h + 540) % 360) - 180; return h + d * amt; };
  for (let i = 0; i < steps; i++) {
    const t = steps === 1 ? 0 : (i / (steps - 1)) * 2 - 1;      // -1 ombra … +1 luce
    const h = t < 0 ? towards(b.h, 250, -t * hueShift / 90) : towards(b.h, 55, t * hueShift / 90);
    const l = clamp(b.l + t * spread * (t < 0 ? Math.max(0.6, b.l * 1.6) : 1), 0.04, 0.96);
    const s = clamp(b.s + (t < 0 ? satShift * -t * 0.6 : -satShift * t));
    out.push(hex(hsl2rgb(h, s, l)));
  }
  return out;
}
// la rampa come funzione: shade(-1) ombra profonda, 0 base, +1 luce piena
export function shader(base, opts) {
  const r = ramp(base, { steps: 9, ...opts });
  const f = (t) => { const x = (clamp(t, -1, 1) + 1) / 2 * (r.length - 1); const i = Math.floor(x); return i >= r.length - 1 ? r[r.length - 1] : mix(r[i], r[i + 1], x - i); };
  f.ramp = r;
  return f;
}

// ---- palette pronte -----------------------------------------------------------------
// Ogni palette: colori nominati + "luce" (colore della luce del sole) + "ombra" (colore dell'ombra ambiente).
export const PALETTES = {
  // generiche
  giorno:   { cielo: '#8fc4e8', orizzonte: '#e8e2c8', luce: '#fff1cf', ombra: '#3a4466', erba: '#6a9a45', terra: '#8a6a45', pietra: '#8b8a85', acqua: '#3f7fa8', legno: '#7a5233', neve: '#eef4fa' },
  tramonto: { cielo: '#4a4a8a', orizzonte: '#f08a4b', luce: '#ffb070', ombra: '#3a2550', erba: '#5a7a3a', terra: '#7a5035', pietra: '#7a6a70', acqua: '#4a5a8a', legno: '#6a4028', neve: '#f0d8d0' },
  notte:    { cielo: '#0d1328', orizzonte: '#243058', luce: '#9db4ff', ombra: '#070a18', erba: '#2a4030', terra: '#3a3040', pietra: '#4a4c5e', acqua: '#1a2a4a', legno: '#3a2a2a', neve: '#a8b8d8' },
  // Ombra & Corona
  uomini:   { primario: '#2f5fa8', secondario: '#d8c48a', metallo: '#b8bcc4', pelle: '#d8a07a', stoffa: '#2f5fa8' },
  elfi:     { primario: '#3f8f5a', secondario: '#e8d890', metallo: '#e0d8b0', pelle: '#f0c8a0', stoffa: '#3f8f5a' },
  nani:     { primario: '#a8552f', secondario: '#e0a040', metallo: '#9a8a70', pelle: '#c88a68', stoffa: '#a8552f' },
  ombra:    { primario: '#5a2a6a', secondario: '#c03030', metallo: '#3a3a44', pelle: '#8a9a8a', stoffa: '#2a1a30' },
  // Saint Seiya: Sacro Imperio
  santuario:{ marmo: '#ece4d4', oro: '#e8b830', cielo: '#7ab0e0', ombra: '#4a3a6a', terra: '#c0a070', bronzo: '#b87840', argento: '#c8d0dc' },
  // pixel art: palette limitate classiche (per la modalità pixel)
  pico8: ['#000000', '#1d2b53', '#7e2553', '#008751', '#ab5236', '#5f574f', '#c2c3c7', '#fff1e8', '#ff004d', '#ffa300', '#ffec27', '#00e436', '#29adff', '#83769c', '#ff77a8', '#ffccaa'],
  ega:   ['#000000', '#0000aa', '#00aa00', '#00aaaa', '#aa0000', '#aa00aa', '#aa5500', '#aaaaaa', '#555555', '#5555ff', '#55ff55', '#55ffff', '#ff5555', '#ff55ff', '#ffff55', '#ffffff'],
  // "VGA Monkey Island": 32 colori caldi/freddi, buona per avventure punta e clicca
  avventura: ['#0b0a14', '#1c1830', '#2e2a4a', '#45406a', '#615e8c', '#8a8ab0', '#bcc0d8', '#f2f0e8',
    '#1a2a1a', '#2a4a2a', '#3f6a33', '#5f8f3f', '#8ab85a', '#c0d88a', '#3a2418', '#5a3a24',
    '#7a5233', '#a07040', '#c89a5a', '#e8c890', '#5a1a24', '#8a2a2a', '#c04a30', '#e87a3a',
    '#f8b850', '#fae08a', '#1a3a5a', '#2a5a8a', '#3a80b0', '#6ab0d8', '#a8d8f0', '#e0a0b0'],
};

// colore più vicino in una palette (distanza percettiva semplice)
export function nearest(palette, r, g, b) {
  let best = 0, bd = Infinity;
  for (let i = 0; i < palette.length; i++) {
    const p = palette[i];
    const dr = r - p[0], dg = g - p[1], db = b - p[2];
    const rm = (r + p[0]) / 2;
    const d = (2 + rm / 256) * dr * dr + 4 * dg * dg + (2 + (255 - rm) / 256) * db * db;
    if (d < bd) { bd = d; best = i; }
  }
  return best;
}
export const toRGBList = (pal) => pal.map(c => { const { r, g, b } = parse(c); return [r, g, b]; });
