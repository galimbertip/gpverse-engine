// GPverse Engine — strumenti per le immagini (le tue grafiche Arena e quelle procedurali)
// Le grafiche Arena sono statiche e con luce "loro": qui le ricoloro per fazione, le illumino
// come la scena, aggiungo ombre e contorni, e le animo senza bisogno di altri fotogrammi.
import { makeCanvas, ctx2d, clamp, TAU } from './core.js';
import { parse, rgb2hsl, hsl2rgb } from './color.js';

export function loadImage(url) {
  return new Promise((ok, ko) => {
    const im = new Image();
    im.crossOrigin = 'anonymous';
    im.onload = () => ok(im);
    im.onerror = () => ko(new Error('GPverse Engine: immagine non caricata ' + url));
    im.src = url;
  });
}
export function toCanvas(img, pad = 0) {
  const c = makeCanvas(img.width + pad * 2, img.height + pad * 2);
  ctx2d(c).drawImage(img, pad, pad);
  return c;
}
const pixels = (c) => ctx2d(c).getImageData(0, 0, c.width, c.height);

// ---- ricolore per fazione/squadra --------------------------------------------------------
// Sostituisce una tinta (es. il blu degli Uomini) con un'altra mantenendo luci e ombre.
// from: colore o tonalità in gradi; to: colore nuovo; range: ampiezza in gradi; minSat: ignora i grigi
export function recolor(img, { from, to, range = 28, minSat = 0.18 } = {}) {
  const out = toCanvas(img), c = ctx2d(out), im = pixels(out), d = im.data;
  const fromH = typeof from === 'number' ? from : rgb2hsl(parse(from)).h;
  const T = rgb2hsl(parse(to));
  for (let i = 0; i < d.length; i += 4) {
    if (!d[i + 3]) continue;
    const p = rgb2hsl({ r: d[i], g: d[i + 1], b: d[i + 2] });
    if (p.s < minSat) continue;
    const dh = Math.abs(((p.h - fromH + 540) % 360) - 180);
    if (dh > range) continue;
    const k = 1 - Math.max(0, (dh - range * 0.6) / (range * 0.4));     // bordo sfumato
    const s = clamp(p.s * 0.5 + T.s * 0.5), l = clamp(p.l + (T.l - 0.5) * 0.4);
    const n = hsl2rgb(T.h, s, l);
    d[i] += (n.r - d[i]) * k; d[i + 1] += (n.g - d[i + 1]) * k; d[i + 2] += (n.b - d[i + 2]) * k;
  }
  c.putImageData(im, 0, 0);
  return out;
}

// ---- tinta e sagoma -------------------------------------------------------------------
export function tint(img, color, amount = 0.5, mode = 'source-atop') {
  const out = toCanvas(img), c = ctx2d(out);
  c.globalCompositeOperation = mode; c.globalAlpha = amount; c.fillStyle = color;
  c.fillRect(0, 0, out.width, out.height);
  return out;
}
export function silhouette(img, color = '#000') {
  const out = toCanvas(img), c = ctx2d(out);
  c.globalCompositeOperation = 'source-in'; c.fillStyle = color; c.fillRect(0, 0, out.width, out.height);
  return out;
}
// contorno esterno (selezione, evidenziazione, stile cartoon)
export function outline(img, color = '#1a1020', width = 2) {
  const pad = Math.ceil(width) + 1;
  const sil = silhouette(toCanvas(img, pad), color);
  const out = makeCanvas(sil.width, sil.height), c = ctx2d(out);
  const steps = Math.max(8, Math.round(width * 6));
  for (let i = 0; i < steps; i++) { const a = i / steps * TAU; c.drawImage(sil, Math.cos(a) * width, Math.sin(a) * width); }
  c.drawImage(img, pad, pad);
  return out;
}

// ---- illuminazione finta sulle grafiche piatte ----------------------------------------
// Ricava la "forma" dalla trasparenza: i bordi rivolti alla luce si accendono, quelli opposti
// si scuriscono, così lo sprite sembra illuminato dallo stesso sole della scena.
// light: direzione da cui arriva la luce (x,y schermo); color: colore della luce; shade: colore ombra
export function relight(img, { light = [-0.6, -0.8], color = '#fff2d0', shade = '#2a2050', strength = 0.6, radius = 6, ambient = 0 } = {}) {
  const w = img.width, h = img.height;
  const base = toCanvas(img);
  // alpha sfocato = "altezza" della forma
  const blur = makeCanvas(w, h), bc = ctx2d(blur);
  bc.filter = `blur(${radius}px)`; bc.drawImage(base, 0, 0); bc.filter = 'none';
  const A = pixels(blur).data, im = pixels(base), d = im.data;
  const L = parse(color), S = parse(shade);
  const ll = Math.hypot(light[0], light[1]) || 1, lx = light[0] / ll, ly = light[1] / ll;
  const a = (x, y) => A[(clamp(y, 0, h - 1) * w + clamp(x, 0, w - 1)) * 4 + 3] / 255;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = (y * w + x) * 4;
    if (!d[i + 3]) continue;
    // normale dal gradiente dell'altezza
    const gx = a(x + 1, y) - a(x - 1, y), gy = a(x, y + 1) - a(x, y - 1);
    const edge = clamp(Math.hypot(gx, gy) * radius * 0.9);
    const nx = -gx, ny = -gy, nl = Math.hypot(nx, ny) || 1;
    const facing = (nx / nl) * -lx + (ny / nl) * -ly;      // >0 guarda la luce
    // gradiente generale lungo la direzione della luce su tutto lo sprite
    const gl = ((x / w - 0.5) * -lx + (y / h - 0.5) * -ly) * 0.5;
    const lit = clamp(facing * edge + gl + ambient, -1, 1) * strength;
    if (lit > 0) {
      d[i] += (L.r - d[i]) * lit * 0.55; d[i + 1] += (L.g - d[i + 1]) * lit * 0.55; d[i + 2] += (L.b - d[i + 2]) * lit * 0.55;
    } else {
      const k = -lit * 0.6;
      d[i] = d[i] * (1 - k) + d[i] * (S.r / 255) * k; d[i + 1] = d[i + 1] * (1 - k) + d[i + 1] * (S.g / 255) * k; d[i + 2] = d[i + 2] * (1 - k) + d[i + 2] * (S.b / 255) * k;
    }
  }
  ctx2d(base).putImageData(im, 0, 0);
  return base;
}

// ---- ombra proiettata dal sole -------------------------------------------------------------
// Sagoma schiacciata e inclinata a terra. angle: verso dove cade l'ombra (radianti), length 0..1.5
export function castShadow(img, { angle = 0.6, length = 0.6, alpha = 0.38, blur = 2, color = '#140c24' } = {}) {
  const w = img.width, h = img.height;
  const skew = Math.sin(angle) * length * 1.6, sy = Math.max(0.12, Math.cos(angle) * length * 0.5);
  const ow = Math.ceil(w + Math.abs(skew) * h) + blur * 4, oh = Math.ceil(h * sy) + blur * 4;
  const out = makeCanvas(ow, oh), c = ctx2d(out);
  const sil = silhouette(img, color);
  c.globalAlpha = alpha;
  if (blur) c.filter = `blur(${blur}px)`;
  // i piedi restano fermi (in basso), la testa scivola
  const ox = blur * 2 + (skew < 0 ? -skew * h : 0);
  c.setTransform(1, 0, -skew, sy, ox + skew * h, blur * 2);
  c.drawImage(sil, 0, 0);
  c.setTransform(1, 0, 0, 1, 0, 0);
  // l'ancora (punto dei piedi) dentro l'immagine dell'ombra
  out.anchor = { x: ox + skew * h + w / 2 - skew * h, y: blur * 2 + h * sy };
  return out;
}

// ombra "a disco" morbida (la più semplice e quella che funziona sempre)
export function blobShadow(size = 64, alpha = 0.5) {
  const c = makeCanvas(size, size), x = ctx2d(c);
  const g = x.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, `rgba(12,8,24,${alpha})`); g.addColorStop(0.55, `rgba(12,8,24,${alpha * 0.55})`); g.addColorStop(1, 'rgba(12,8,24,0)');
  x.fillStyle = g; x.fillRect(0, 0, size, size);
  return c;
}

// ---- fogli di sprite e animazioni -------------------------------------------------------
export function sheet(img, cols, rows = 1, { count = cols * rows } = {}) {
  const fw = img.width / cols, fh = img.height / rows, frames = [];
  for (let i = 0; i < count; i++) {
    const f = makeCanvas(fw, fh);
    ctx2d(f).drawImage(img, (i % cols) * fw, Math.floor(i / cols) * fh, fw, fh, 0, 0, fw, fh);
    frames.push(f);
  }
  return frames;
}
export function animation(frames, fps = 8, loop = true) {
  return { frames, fps, loop, frame(t) { const i = Math.floor(t * fps); return frames[loop ? i % frames.length : Math.min(i, frames.length - 1)]; } };
}

// Animazioni "senza fotogrammi" per sprite statici: restituiscono una trasformazione
// { dx, dy, sx, sy, rot, skew } da applicare quando si disegna (2D o 3D).
// phase: sfasa gli oggetti uguali perché non si muovano all'unisono.
export const MOTION = {
  fermo: () => ({ dx: 0, dy: 0, sx: 1, sy: 1, rot: 0, skew: 0 }),
  respiro: (t, phase = 0, k = 1) => { const s = Math.sin(t * 2.2 + phase); return { dx: 0, dy: 0, sx: 1 - s * 0.012 * k, sy: 1 + s * 0.022 * k, rot: 0, skew: 0 }; },
  vento: (t, phase = 0, k = 1) => { const s = Math.sin(t * 1.3 + phase) + Math.sin(t * 2.9 + phase * 1.7) * 0.35; return { dx: 0, dy: 0, sx: 1, sy: 1, rot: 0, skew: s * 0.045 * k }; },
  camminata: (t, phase = 0, k = 1) => { const s = Math.sin(t * 10 + phase); return { dx: 0, dy: -Math.abs(s) * 0.06 * k, sx: 1 + Math.abs(s) * 0.02, sy: 1 - Math.abs(s) * 0.02, rot: s * 0.05 * k, skew: 0 }; },
  corsa: (t, phase = 0, k = 1) => { const s = Math.sin(t * 15 + phase); return { dx: 0, dy: -Math.abs(s) * 0.1 * k, sx: 1, sy: 1, rot: 0.08 * k + s * 0.04, skew: 0 }; },
  attacco: (t, phase = 0, k = 1) => { const c = (t * 2.5 + phase) % 1; const p = c < 0.3 ? -c / 0.3 * 0.4 : c < 0.42 ? -0.4 + (c - 0.3) / 0.12 * 1.4 : Math.max(0, 1 - (c - 0.42) / 0.5); return { dx: p * 0.12 * k, dy: 0, sx: 1 + Math.max(0, p) * 0.06, sy: 1 - Math.max(0, p) * 0.04, rot: p * 0.12 * k, skew: 0 }; },
  colpito: (t, phase = 0, k = 1) => { const c = (t * 3 + phase) % 1; const e = Math.max(0, 1 - c * 3); return { dx: Math.sin(c * 60) * e * 0.05 * k, dy: 0, sx: 1 + e * 0.08, sy: 1 - e * 0.08, rot: 0, skew: 0, flash: e }; },
  fluttuare: (t, phase = 0, k = 1) => ({ dx: 0, dy: -(Math.sin(t * 1.6 + phase) * 0.5 + 0.5) * 0.12 * k, sx: 1, sy: 1, rot: Math.sin(t * 0.9 + phase) * 0.03, skew: 0 }),
  volo: (t, phase = 0, k = 1) => { const s = Math.sin(t * 6 + phase); return { dx: 0, dy: -0.4 - s * 0.08 * k, sx: 1 + s * 0.04, sy: 1 - s * 0.06, rot: Math.sin(t * 1.1 + phase) * 0.05, skew: 0 }; },
};

// disegna uno sprite con piedi in (x,y), altezza h in pixel, con un movimento di MOTION
export function drawSprite(ctx, img, x, y, h, { motion = 'fermo', t = 0, phase = 0, k = 1, flip = false, shadow = true, alpha = 1 } = {}) {
  const w = h * img.width / img.height;
  const m = (MOTION[motion] || MOTION.fermo)(t, phase, k);
  if (shadow) { ctx.save(); ctx.globalAlpha = 0.45 * alpha; ctx.drawImage(blobShadow(64), x - w * 0.42, y - w * 0.12, w * 0.84, w * 0.24); ctx.restore(); }
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.translate(x + m.dx * h, y + m.dy * h);
  ctx.rotate(m.rot);
  ctx.transform(1, 0, -m.skew, 1, 0, 0);
  ctx.scale((flip ? -1 : 1) * m.sx, m.sy);
  ctx.drawImage(img, -w / 2, -h, w, h);
  if (m.flash) { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = m.flash * 0.6; ctx.drawImage(silhouette(img, '#ffffff'), -w / 2, -h, w, h); }
  ctx.restore();
}
