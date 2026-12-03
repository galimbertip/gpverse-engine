// GPverse Engine · Forge — dipinti per le parti dei modelli (volti, divise, abiti, segmenti)
// Ogni pezzo del corpo è un solido di rotazione: la sua texture va da u=0 (davanti) a u=1, e
// dall'alto (y=0 del canvas) al basso. Qui si "veste" il corpo dipingendo bande e motivi.
import { makeCanvas, ctx2d, rng } from '../core.js';
import { mix, darken, lighten, css } from '../color.js';

export function canvas(w = 256, h = 128) { const c = makeCanvas(w, h); return [c, ctx2d(c)]; }

// motivo di una stoffa in un rettangolo (x,y,w,h) del canvas
// pattern: 'tinta unita' | 'strisce' | 'cerchi' | 'metà' | 'diagonale' | 'bordi' | 'mimetico' | 'jeans'
export function cloth(c, x, y, w, h, { base, second, pattern = 'tinta unita', seed = 1, stripes = 6 }) {
  c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip();
  c.fillStyle = base; c.fillRect(x, y, w, h);
  c.fillStyle = second;
  if (pattern === 'strisce') { const n = stripes * 2, sw = w / n; for (let i = 0; i < n; i += 2) c.fillRect(x + i * sw + sw * 0.5, y, sw, h); }
  else if (pattern === 'cerchi') { const n = 5, sh = h / (n * 2); for (let i = 0; i < n * 2; i += 2) c.fillRect(x, y + i * sh + sh * 0.5, w, sh); }
  else if (pattern === 'metà') c.fillRect(x + w / 2, y, w / 2, h);
  else if (pattern === 'diagonale') { c.translate(x + w * 0.1, y); c.rotate(0.5); c.fillRect(0, -h, w * 0.08, h * 4); c.setTransform(1, 0, 0, 1, 0, 0); }
  else if (pattern === 'bordi') { c.fillRect(x, y, w, h * 0.08); c.fillRect(x, y + h - h * 0.06, w, h * 0.06); c.fillRect(x + w * 0.24, y, w * 0.02, h); c.fillRect(x + w * 0.74, y, w * 0.02, h); }
  else if (pattern === 'mimetico') { const r = rng(seed); for (let i = 0; i < 60; i++) { c.fillStyle = r() < 0.5 ? second : mix(base, second, 0.5); c.beginPath(); c.ellipse(x + r() * w, y + r() * h, 6 + r() * 18, 4 + r() * 10, r() * 3, 0, 7); c.fill(); } }
  else if (pattern === 'jeans') { for (let i = 0; i < 400; i++) { c.fillStyle = css(i % 2 ? lighten(base, 0.12) : darken(base, 0.08), 0.35); c.fillRect(x + (i * 37 % w), y + (i * 53 % h), 3, 1); } }
  c.restore();
}

// numero di maglia (con bordo)
export function number(c, n, x, y, size, color, outline) {
  if (!n && n !== 0) return;
  c.save();
  c.font = `900 ${size}px "Arial Black", Impact, system-ui, sans-serif`;
  c.textAlign = 'center'; c.textBaseline = 'middle';
  c.lineWidth = size * 0.12; c.strokeStyle = outline; c.lineJoin = 'round';
  c.strokeText(String(n), x, y); c.fillStyle = color; c.fillText(String(n), x, y);
  c.restore();
}

// ---- volto su una sfera (proiezione equirettangolare: davanti = u 0.25) ----------------------
// f: { pelle, occhi, capelli, sesso, eta, espressione, seed, trucco }
export function face(f) {
  const W = 512, H = 256, [cv, c] = canvas(W, H);
  const skin = f.pelle;
  c.fillStyle = skin; c.fillRect(0, 0, W, H);
  const cx = W * 0.25;                   // centro del volto
  const eyeY = H * 0.53, eyeDX = W * 0.052;
  const dk = darken(skin, 0.18), dk2 = darken(skin, 0.32);
  // guance e ombre morbide
  const blush = (x, y, r, col, a) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, css(col, a)); g.addColorStop(1, css(col, 0)); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); };
  blush(cx - eyeDX * 1.25, eyeY + 20, 22, '#e07070', f.sesso === 'donna' ? 0.28 : 0.12);
  blush(cx + eyeDX * 1.25, eyeY + 20, 22, '#e07070', f.sesso === 'donna' ? 0.28 : 0.12);
  blush(cx, eyeY - 4, 14, dk, 0.25);            // radice del naso
  // occhi
  for (const s of [-1, 1]) {
    const ex = cx + s * eyeDX, ew = 15, eh = f.eta > 60 ? 5.5 : 7;
    blush(ex, eyeY - 2, 18, dk, 0.35);          // incavo
    c.fillStyle = '#f6f2ec';
    c.beginPath(); c.ellipse(ex, eyeY, ew, eh, 0, 0, Math.PI * 2); c.fill();
    c.save(); c.beginPath(); c.ellipse(ex, eyeY, ew, eh, 0, 0, Math.PI * 2); c.clip();
    c.fillStyle = f.occhi; c.beginPath(); c.arc(ex + s * 1, eyeY + 0.5, 7.2, 0, 7); c.fill();
    c.fillStyle = darken(f.occhi, 0.25); c.beginPath(); c.arc(ex + s * 1, eyeY + 0.5, 7.2, Math.PI * 1.1, Math.PI * 1.9); c.fill();
    c.fillStyle = '#0c0a10'; c.beginPath(); c.arc(ex + s * 1, eyeY + 0.5, 3.4, 0, 7); c.fill();
    c.fillStyle = '#ffffff'; c.beginPath(); c.arc(ex + s * 1 - 2.5, eyeY - 2, 1.8, 0, 7); c.fill();
    c.restore();
    // palpebra superiore e ciglia
    c.strokeStyle = f.sesso === 'donna' ? '#140c10' : dk2; c.lineWidth = f.sesso === 'donna' ? 3 : 2.2; c.lineCap = 'round';
    c.beginPath(); c.ellipse(ex, eyeY + 1, ew + 1, eh + 1.5, 0, Math.PI * 1.08, Math.PI * 1.92); c.stroke();
    if (f.sesso === 'donna') { c.beginPath(); c.moveTo(ex + s * (ew + 1), eyeY - 2); c.lineTo(ex + s * (ew + 5), eyeY - 5); c.stroke(); }
    // sopracciglio
    c.strokeStyle = f.capelli; c.lineWidth = f.sesso === 'donna' ? 3 : 4.5;
    c.beginPath(); c.moveTo(ex - s * 12, eyeY - 15); c.quadraticCurveTo(ex + s * 2, eyeY - 21, ex + s * 16, eyeY - 15); c.stroke();
    if (f.eta > 55) { c.strokeStyle = css(dk2, 0.5); c.lineWidth = 1; c.beginPath(); c.moveTo(ex + s * 17, eyeY + 2); c.lineTo(ex + s * 23, eyeY + 5); c.stroke(); }
  }
  // naso (solo ombre: la forma è un pezzo 3D)
  c.strokeStyle = css(dk2, 0.55); c.lineWidth = 2;
  c.beginPath(); c.moveTo(cx - 6, eyeY + 30); c.quadraticCurveTo(cx, eyeY + 34, cx + 6, eyeY + 30); c.stroke();
  // barba dipinta (la bocca resta sopra)
  const my = eyeY + 50, mw = f.sesso === 'donna' ? 15 : 17;
  const bc = f.capelli, B = f.barba || 'nessuna';
  if (B === 'corta' || B === 'folta') {
    c.save(); c.globalAlpha = B === 'folta' ? 0.95 : 0.62; c.fillStyle = bc;
    c.beginPath(); c.moveTo(cx - 62, eyeY + 12); c.quadraticCurveTo(cx - 50, my + 40, cx, my + 62); c.quadraticCurveTo(cx + 50, my + 40, cx + 62, eyeY + 12);
    c.lineTo(cx + 46, eyeY + 24); c.quadraticCurveTo(cx + 30, eyeY + 34, cx + 22, my - 12); c.lineTo(cx - 22, my - 12); c.quadraticCurveTo(cx - 30, eyeY + 34, cx - 46, eyeY + 24); c.closePath(); c.fill();
    // granulosità
    for (let i = 0; i < 500; i++) { const a = Math.random(); c.fillStyle = `rgba(0,0,0,${0.12 * a})`; c.fillRect(cx - 60 + (i * 47 % 120), eyeY + 10 + (i * 31 % 100), 2, 2); }
    c.restore();
  }
  if (B === 'pizzetto') { c.fillStyle = bc; c.beginPath(); c.ellipse(cx, my + 22, 14, 16, 0, 0, 7); c.fill(); }
  if (B === 'baffi' || B === 'pizzetto' || B === 'corta' || B === 'folta') {
    c.fillStyle = bc; c.beginPath(); c.moveTo(cx - 22, my + 1); c.quadraticCurveTo(cx, my - 12, cx + 22, my + 1); c.quadraticCurveTo(cx, my - 5, cx - 22, my + 1); c.fill();
  }
  // bocca
  const smile = f.espressione === 'sorriso' ? 5 : f.espressione === 'grinta' ? -3 : 1.5;
  if (f.espressione === 'urlo') {
    c.fillStyle = '#4a1418'; c.beginPath(); c.ellipse(cx, my + 2, 12, 9, 0, 0, 7); c.fill();
    c.fillStyle = '#f0ece4'; c.fillRect(cx - 9, my - 6, 18, 4);
  } else {
    const lip = f.sesso === 'donna' ? mix(skin, '#b03040', 0.55) : mix(skin, '#a04848', 0.3);
    c.fillStyle = lip;
    c.beginPath(); c.moveTo(cx - mw, my); c.quadraticCurveTo(cx, my + smile + 7, cx + mw, my); c.quadraticCurveTo(cx, my + smile + 2, cx - mw, my); c.fill();
    c.strokeStyle = darken(lip, 0.35); c.lineWidth = 2;
    c.beginPath(); c.moveTo(cx - mw, my); c.quadraticCurveTo(cx, my + smile, cx + mw, my); c.stroke();
  }
  if (B === 'nessuna' || B === 'baffi') blush(cx, my + 14, 12, dk, 0.2);              // ombra sotto il labbro
  if (f.eta > 55) { c.strokeStyle = css(dk2, 0.4); c.lineWidth = 1.2; for (const s of [-1, 1]) { c.beginPath(); c.moveTo(cx + s * 14, eyeY + 32); c.quadraticCurveTo(cx + s * 22, my, cx + s * 20, my + 8); c.stroke(); } }
  return cv;
}
