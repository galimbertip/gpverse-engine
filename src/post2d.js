// GPverse Engine — post-processing per i giochi 2D (Canvas)
// Si applica a fine fotogramma sul canvas del gioco. Ordine consigliato:
// lighting → bloom → grade → fog/raggi → vignette → crt
import { makeCanvas, ctx2d } from './core.js';
import { css, mix } from './color.js';

let tmpA, tmpB;
const tmp = (w, h, which = 'a') => {
  let c = which === 'a' ? tmpA : tmpB;
  if (!c || c.width !== w || c.height !== h) { c = makeCanvas(w, h); if (which === 'a') tmpA = c; else tmpB = c; }
  const x = ctx2d(c); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.filter = 'none'; x.clearRect(0, 0, w, h);
  return c;
};

// buio + luci (notte, caverne, interni): le luci "bucano" l'oscurità e colorano l'ambiente
// lights: [{ x, y, r, color, intensity, flicker }]
export function lighting(ctx, { ambient = '#0c1230', darkness = 0.72, lights = [], t = 0 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  const m = tmp(w, h, 'a'), c = ctx2d(m);
  c.fillStyle = css(ambient, darkness); c.fillRect(0, 0, w, h);
  c.globalCompositeOperation = 'destination-out';
  for (const L of lights) {
    const f = L.flicker ? 1 + Math.sin(t * 13 + L.x) * 0.04 * L.flicker + Math.sin(t * 29 + L.y) * 0.03 * L.flicker : 1;
    const r = L.r * f;
    const g = c.createRadialGradient(L.x, L.y, 0, L.x, L.y, r);
    g.addColorStop(0, `rgba(0,0,0,${L.intensity ?? 1})`); g.addColorStop(0.5, `rgba(0,0,0,${(L.intensity ?? 1) * 0.6})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g; c.fillRect(L.x - r, L.y - r, r * 2, r * 2);
  }
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(m, 0, 0);
  // colore delle luci (additivo, leggero)
  ctx.globalCompositeOperation = 'lighter';
  for (const L of lights) {
    if (!L.color) continue;
    const r = L.r * 0.8, g = ctx.createRadialGradient(L.x, L.y, 0, L.x, L.y, r);
    g.addColorStop(0, css(L.color, 0.35 * (L.intensity ?? 1))); g.addColorStop(1, css(L.color, 0));
    ctx.fillStyle = g; ctx.fillRect(L.x - r, L.y - r, r * 2, r * 2);
  }
  ctx.restore();
}

// bagliore attorno alle zone luminose
export function bloom(ctx, { threshold = 0.7, strength = 0.6, radius = 12 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  const s = 4, sw = Math.max(1, w / s | 0), sh = Math.max(1, h / s | 0);
  const a = tmp(sw, sh, 'a'), ca = ctx2d(a);
  // isolo le luci: contrasto alto e luminosità ridotta
  const k = 1 / Math.max(0.05, 1 - threshold);
  ca.filter = `brightness(${(1 - threshold) * 1.2}) contrast(${k * 1.4}) saturate(1.3)`;
  ca.drawImage(ctx.canvas, 0, 0, sw, sh);
  const b = tmp(sw, sh, 'b'), cb = ctx2d(b);
  cb.filter = `blur(${radius / s}px)`; cb.drawImage(a, 0, 0);
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = 'screen'; ctx.globalAlpha = strength; ctx.imageSmoothingEnabled = true;
  ctx.drawImage(b, 0, 0, w, h); ctx.drawImage(b, 0, 0, w, h);
  ctx.restore();
}

// correzione colore: saturazione, contrasto, luminosità, tinta d'atmosfera
export function grade(ctx, { saturation = 1.1, contrast = 1.05, brightness = 1, tint = null, tintAmount = 0.12, sepia = 0 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  const a = tmp(w, h, 'a'), c = ctx2d(a);
  c.filter = `saturate(${saturation}) contrast(${contrast}) brightness(${brightness}) sepia(${sepia})`;
  c.drawImage(ctx.canvas, 0, 0);
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'copy'; ctx.drawImage(a, 0, 0); ctx.restore();
  if (tint) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'soft-light'; ctx.globalAlpha = tintAmount * 3; ctx.fillStyle = tint; ctx.fillRect(0, 0, w, h); ctx.restore(); }
}

export function vignette(ctx, { strength = 0.45, color = '#05040c', inner = 0.55 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  const g = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * inner * 0.5, w / 2, h / 2, Math.hypot(w, h) / 2);
  g.addColorStop(0, css(color, 0)); g.addColorStop(1, css(color, strength));
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h); ctx.restore();
}

// foschia dal basso o dall'orizzonte (profondità, mattino, palude)
export function fog(ctx, { color = '#c8d0e0', amount = 0.35, from = 0.55, to = 1, t = 0, wisps = true } = {}) {
  const { width: w, height: h } = ctx.canvas;
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  const g = ctx.createLinearGradient(0, h * from, 0, h * to);
  g.addColorStop(0, css(color, 0)); g.addColorStop(1, css(color, amount));
  ctx.fillStyle = g; ctx.fillRect(0, h * from, w, h * (to - from) + 1);
  if (wisps) {
    for (let i = 0; i < 6; i++) {
      const y = h * (from + (to - from) * (0.3 + i * 0.12)), x = ((t * (8 + i * 3) + i * 230) % (w + 600)) - 300;
      const gg = ctx.createRadialGradient(x, y, 0, x, y, 260);
      gg.addColorStop(0, css(color, amount * 0.35)); gg.addColorStop(1, css(color, 0));
      ctx.save(); ctx.translate(x, y); ctx.scale(1, 0.25); ctx.translate(-x, -y);
      ctx.fillStyle = gg; ctx.fillRect(x - 260, y - 260, 520, 520); ctx.restore();
    }
  }
  ctx.restore();
}

// raggi di luce (finestre di templi, sottobosco, cosmo)
export function lightRays(ctx, { x = 0, y = 0, angle = 0.9, spread = 0.5, count = 7, length = 900, color = '#fff0c0', alpha = 0.16, t = 0 } = {}) {
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < count; i++) {
    const a = angle + (i / (count - 1) - 0.5) * spread, wv = 0.02 + 0.02 * Math.sin(i * 7.3);
    const al = alpha * (0.6 + 0.4 * Math.sin(t * 0.7 + i * 2.1));
    const ex = x + Math.cos(a) * length, ey = y + Math.sin(a) * length;
    const g = ctx.createLinearGradient(x, y, ex, ey);
    g.addColorStop(0, css(color, al)); g.addColorStop(1, css(color, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(x, y);
    ctx.lineTo(x + Math.cos(a - wv) * length, y + Math.sin(a - wv) * length);
    ctx.lineTo(x + Math.cos(a + wv) * length, y + Math.sin(a + wv) * length);
    ctx.closePath(); ctx.fill();
  }
  ctx.restore();
}

// effetto monitor CRT anni '90 (per i remake e le avventure pixel art)
export function crt(ctx, { scanlines = 0.18, curvature = 0, aberration = 1 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  if (aberration) {
    const a = tmp(w, h, 'a'), c = ctx2d(a); c.drawImage(ctx.canvas, 0, 0);
    ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 0.08;
    ctx.drawImage(a, aberration, 0); ctx.drawImage(a, -aberration, 0);
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  }
  ctx.fillStyle = `rgba(0,0,0,${scanlines})`;
  for (let y = 0; y < h; y += 3) ctx.fillRect(0, y, w, 1);
  ctx.restore();
  void curvature;
}

// cielo a gradiente con sole/luna e stelle (sfondi 2D)
export function sky(ctx, { top = '#3a6ab0', horizon = '#f0d8a8', sun = null, stars = 0, t = 0, seed = 1 } = {}) {
  const { width: w, height: h } = ctx.canvas;
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, top); g.addColorStop(0.75, mix(top, horizon, 0.7)); g.addColorStop(1, horizon);
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  if (stars) {
    let s = seed * 9301;
    const r = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
    for (let i = 0; i < stars; i++) {
      const x = r() * w, y = r() * h * 0.7, b = r();
      ctx.fillStyle = `rgba(255,255,255,${(0.3 + b * 0.7) * (0.7 + 0.3 * Math.sin(t * 2 + i))})`;
      ctx.fillRect(x, y, b > 0.9 ? 2 : 1, b > 0.9 ? 2 : 1);
    }
  }
  if (sun) {
    const { x, y, r = 30, color = '#fff4d0' } = sun;
    const gg = ctx.createRadialGradient(x, y, 0, x, y, r * 6);
    gg.addColorStop(0, css(color, 0.9)); gg.addColorStop(0.12, css(color, 0.8)); gg.addColorStop(0.18, css(color, 0.25)); gg.addColorStop(1, css(color, 0));
    ctx.fillStyle = gg; ctx.fillRect(x - r * 6, y - r * 6, r * 12, r * 12);
  }
}
