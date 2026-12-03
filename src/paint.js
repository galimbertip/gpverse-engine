// GPverse Engine — il Pittore 2D
// Si descrivono VOLUMI (sfera, capsula, blocco, cilindro, poligono) e il motore li dipinge
// con luce, ombra propria, luce riflessa, bordo luminoso e contorno selettivo, tutti coerenti
// con un'unica direzione della luce. Tre stili: 'morbido' (sfumato), 'cel' (a bande), 'pixel'.
import { shader, darken, css, mix, toRGBList, nearest, PALETTES } from './color.js';
import { makeCanvas, ctx2d, clamp } from './core.js';

const norm = ([x, y]) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l]; };

export function painter(ctx, opts = {}) {
  const o = {
    light: [-0.6, -0.8],        // da dove arriva la luce (in alto a sinistra)
    style: 'morbido',           // 'morbido' | 'cel' | 'pixel'
    outline: 'selettivo',       // 'selettivo' (colore scuro del pezzo) | colore | null
    outlineWidth: 1.5,
    rim: 0.55,                  // intensità del bordo luminoso controluce
    ambient: null,              // colore dell'ambiente (tinge le ombre), es. '#3a4466'
    ...opts,
  };
  o.light = norm(o.light);
  const L = () => o.light;

  // gradiente: con lo stile cel le bande sono nette
  function stops(g, list) {
    if (o.style === 'cel' || o.style === 'pixel') {
      for (let i = 0; i < list.length; i++) {
        const [off, col] = list[i];
        const next = list[i + 1];
        g.addColorStop(clamp(off), col);
        if (next) g.addColorStop(clamp(next[0] - 0.0001), col);
      }
    } else for (const [off, col] of list) g.addColorStop(clamp(off), col);
    return g;
  }
  const sh = (c) => {
    const f = shader(c);
    if (!o.ambient) return f;
    return (t) => t < 0 ? mix(f(t), o.ambient, -t * 0.35) : f(t);
  };
  function stroke(path, color, w) {
    if (!o.outline) return;
    ctx.save();
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.lineWidth = w ?? o.outlineWidth;
    ctx.strokeStyle = o.outline === 'selettivo' ? darken(color, 0.32) : o.outline;
    ctx.stroke(path);
    ctx.restore();
  }
  function overlayTexture(path, tex, strength = 0.35, bbox) {
    if (!tex) return;
    ctx.save();
    ctx.clip(path);
    ctx.globalAlpha = strength;
    ctx.globalCompositeOperation = 'overlay';
    const pat = ctx.createPattern(tex, 'repeat');
    ctx.fillStyle = pat;
    ctx.fillRect(bbox[0], bbox[1], bbox[2], bbox[3]);
    ctx.restore();
  }
  function rimLight(path, cx, cy, r, color) {
    if (!o.rim) return;
    const [lx, ly] = L();
    ctx.save();
    ctx.clip(path);
    const g = ctx.createRadialGradient(cx - lx * r * 0.35, cy - ly * r * 0.35, r * 0.75, cx - lx * r * 0.35, cy - ly * r * 0.35, r * 1.05);
    g.addColorStop(0, 'rgba(255,255,255,0)');
    g.addColorStop(1, css(mix(color, '#ffffff', 0.7), o.rim * 0.6));
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = g;
    ctx.fillRect(cx - r * 2, cy - r * 2, r * 4, r * 4);
    ctx.restore();
  }

  const api = {
    get options() { return o; },
    set(newOpts) { Object.assign(o, newOpts); if (newOpts.light) o.light = norm(newOpts.light); return api; },

    // ombra a terra (morbida) sotto un oggetto
    shadow(x, y, rx, ry = rx * 0.35, alpha = 0.35) {
      ctx.save();
      ctx.translate(x - L()[0] * rx * 0.25, y);
      ctx.scale(1, ry / rx);
      const g = ctx.createRadialGradient(0, 0, 0, 0, 0, rx);
      g.addColorStop(0, `rgba(10,8,20,${alpha})`);
      g.addColorStop(0.6, `rgba(10,8,20,${alpha * 0.6})`);
      g.addColorStop(1, 'rgba(10,8,20,0)');
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(0, 0, rx, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
      return api;
    },

    // sfera / ellissoide: teste, rocce tonde, frutti, cespugli, sfere magiche
    sphere(x, y, rx, color, { ry = rx, rot = 0, tex = null, texStrength } = {}) {
      const s = sh(color), [lx, ly] = L();
      const path = new Path2D();
      path.ellipse(x, y, rx, ry, rot, 0, Math.PI * 2);
      ctx.save();
      ctx.translate(x, y); ctx.rotate(rot); ctx.scale(1, ry / rx);
      const hx = lx * rx * 0.45, hy = ly * rx * 0.45;
      const g = ctx.createRadialGradient(hx, hy, rx * 0.05, 0, 0, rx);
      stops(g, [[0, s(0.95)], [0.25, s(0.45)], [0.55, s(0)], [0.82, s(-0.65)], [1, s(-0.35)]]);
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(0, 0, rx, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
      overlayTexture(path, tex, texStrength, [x - rx, y - ry, rx * 2, ry * 2]);
      rimLight(path, x, y, Math.max(rx, ry), color);
      stroke(path, color);
      return api;
    },

    // capsula: braccia, gambe, tronchi, colli, tentacoli, code
    capsule(x1, y1, x2, y2, r, color, { r2 = r, tex = null, texStrength } = {}) {
      const s = sh(color);
      const ang = Math.atan2(y2 - y1, x2 - x1), nx = -Math.sin(ang), ny = Math.cos(ang);
      const path = new Path2D();
      path.arc(x1, y1, r, ang + Math.PI / 2, ang - Math.PI / 2);
      path.arc(x2, y2, r2, ang - Math.PI / 2, ang + Math.PI / 2);
      path.closePath();
      // il lato verso la luce è chiaro
      const [lx, ly] = L();
      const side = (nx * lx + ny * ly) < 0 ? 1 : -1;
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, rr = Math.max(r, r2);
      const g = ctx.createLinearGradient(mx + nx * rr * side, my + ny * rr * side, mx - nx * rr * side, my - ny * rr * side);
      stops(g, [[0, s(0.25)], [0.18, s(0.8)], [0.42, s(0.15)], [0.7, s(-0.55)], [1, s(-0.3)]]);
      ctx.fillStyle = g; ctx.fill(path);
      overlayTexture(path, tex, texStrength, [Math.min(x1, x2) - rr, Math.min(y1, y2) - rr, Math.abs(x2 - x1) + rr * 2, Math.abs(y2 - y1) + rr * 2]);
      stroke(path, color);
      return api;
    },

    // blocco in prospettiva "3/4": case, casse, mura, piattaforme. depth = quanto si vede il tetto
    box(x, y, w, h, color, { depth = h * 0.35, top = null, side = null, tex = null, texStrength } = {}) {
      const s = sh(color), [lx] = L();
      const d = depth, sk = d * 0.6 * (lx < 0 ? 1 : -1); // il lato visibile è quello in ombra
      // facce
      const front = new Path2D(); front.rect(x, y, w, h);
      const topP = new Path2D(); topP.moveTo(x, y); topP.lineTo(x + sk, y - d); topP.lineTo(x + w + sk, y - d); topP.lineTo(x + w, y); topP.closePath();
      const sideP = new Path2D();
      if (sk > 0) { sideP.moveTo(x + w, y); sideP.lineTo(x + w + sk, y - d); sideP.lineTo(x + w + sk, y + h - d); sideP.lineTo(x + w, y + h); }
      else { sideP.moveTo(x, y); sideP.lineTo(x + sk, y - d); sideP.lineTo(x + sk, y + h - d); sideP.lineTo(x, y + h); }
      sideP.closePath();
      const gf = ctx.createLinearGradient(x, y, x, y + h);
      stops(gf, [[0, s(0.2)], [1, s(-0.15)]]);
      ctx.fillStyle = gf; ctx.fill(front);
      const st = top ? sh(top) : s;
      ctx.fillStyle = st(0.7); ctx.fill(topP);
      const ss = side ? sh(side) : s;
      const gs = ctx.createLinearGradient(x, y, x, y + h);
      stops(gs, [[0, ss(-0.4)], [1, ss(-0.7)]]);
      ctx.fillStyle = gs; ctx.fill(sideP);
      overlayTexture(front, tex, texStrength, [x, y, w, h]);
      overlayTexture(sideP, tex, texStrength, [Math.min(x, x + sk) - 1, y - d, w + Math.abs(sk) + 2, h + d]);
      // occlusione alla base
      const ao = ctx.createLinearGradient(x, y + h - h * 0.25, x, y + h);
      ao.addColorStop(0, 'rgba(0,0,0,0)'); ao.addColorStop(1, 'rgba(10,5,20,0.28)');
      ctx.fillStyle = ao; ctx.fill(front);
      const all = new Path2D(); all.addPath(front); all.addPath(topP); all.addPath(sideP);
      stroke(front, color, o.outlineWidth * 0.6); stroke(topP, top || color, o.outlineWidth * 0.6); stroke(sideP, side || color, o.outlineWidth * 0.6);
      return api;
    },

    // cilindro verticale: torri, colonne, barili, tronchi
    cylinder(x, y, rx, h, color, { ry = rx * 0.35, tex = null, texStrength, cap = true } = {}) {
      const s = sh(color), [lx] = L();
      const body = new Path2D();
      body.moveTo(x - rx, y - h); body.lineTo(x - rx, y); body.ellipse(x, y, rx, ry, 0, Math.PI, 0, true); body.lineTo(x + rx, y - h); body.closePath();
      // da sinistra a destra rispetto alla luce
      const l2r = lx <= 0;
      const list = [[0, s(0.15)], [0.22, s(0.75)], [0.45, s(0.2)], [0.78, s(-0.6)], [1, s(-0.3)]];
      const gg = ctx.createLinearGradient(l2r ? x - rx : x + rx, 0, l2r ? x + rx : x - rx, 0);
      stops(gg, list);
      ctx.fillStyle = gg; ctx.fill(body);
      overlayTexture(body, tex, texStrength, [x - rx, y - h - ry, rx * 2, h + ry * 2]);
      if (cap) {
        const topP = new Path2D(); topP.ellipse(x, y - h, rx, ry, 0, 0, Math.PI * 2);
        const gt = ctx.createLinearGradient(x, y - h - ry, x, y - h + ry);
        stops(gt, [[0, s(0.85)], [1, s(0.35)]]);
        ctx.fillStyle = gt; ctx.fill(topP);
        stroke(topP, color, o.outlineWidth * 0.7);
      }
      stroke(body, color);
      return api;
    },

    // poligono libero sfumato nella direzione della luce (mantelli, foglie, lame, rocce spigolose)
    poly(points, color, { tex = null, texStrength, bevel = true, smooth = false } = {}) {
      const s = sh(color), [lx, ly] = L();
      const path = new Path2D();
      if (smooth && points.length > 2) {
        const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        const m0 = mid(points[points.length - 1], points[0]);
        path.moveTo(m0[0], m0[1]);
        for (let i = 0; i < points.length; i++) { const p = points[i], m = mid(p, points[(i + 1) % points.length]); path.quadraticCurveTo(p[0], p[1], m[0], m[1]); }
      } else { path.moveTo(points[0][0], points[0][1]); for (const p of points.slice(1)) path.lineTo(p[0], p[1]); }
      path.closePath();
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const [px, py] of points) { x0 = Math.min(x0, px); y0 = Math.min(y0, py); x1 = Math.max(x1, px); y1 = Math.max(y1, py); }
      const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, R = Math.hypot(x1 - x0, y1 - y0) / 2;
      const g = ctx.createLinearGradient(cx + lx * R, cy + ly * R, cx - lx * R, cy - ly * R);
      stops(g, [[0, s(0.7)], [0.45, s(0.05)], [1, s(-0.6)]]);
      ctx.fillStyle = g; ctx.fill(path);
      overlayTexture(path, tex, texStrength, [x0, y0, x1 - x0, y1 - y0]);
      if (bevel) rimLight(path, cx, cy, R, color);
      stroke(path, color);
      return api;
    },

    // alone luminoso additivo (torce, magia, occhi, cosmo dei Saint)
    glow(x, y, r, color, intensity = 0.8) {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, css(mix(color, '#ffffff', 0.6), intensity));
      g.addColorStop(0.25, css(color, intensity * 0.6));
      g.addColorStop(1, css(color, 0));
      ctx.fillStyle = g;
      ctx.fillRect(x - r, y - r, r * 2, r * 2);
      ctx.restore();
      return api;
    },

    // riflesso speculare (metallo, armature, occhi)
    spec(x, y, r, alpha = 0.9) {
      ctx.save();
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, `rgba(255,255,255,${alpha})`); g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2);
      ctx.restore();
      return api;
    },
  };
  return api;
}

// ---- modalità PIXEL ART -----------------------------------------------------------------
// Dipingo in alta risoluzione con il Pittore, poi il motore riduce a pixel con palette limitata,
// dithering ordinato e contorno a 1 pixel. Così ottengo pixel art pulita senza piazzare pixel a mano.
const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => v / 16 - 0.5);

export function pixelate(src, { width, height, palette = PALETTES.avventura, dither = 0.35, outline = 'auto', alphaCut = 0.5 } = {}) {
  width = width ?? Math.round(src.width / 4); height = height ?? Math.round(src.height / 4);
  const small = makeCanvas(width, height), c = ctx2d(small);
  c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
  c.drawImage(src, 0, 0, width, height);
  const img = c.getImageData(0, 0, width, height), d = img.data;
  const pal = palette ? toRGBList(palette) : null;
  const spread = 40 * dither;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const i = (y * width + x) * 4;
    if (d[i + 3] < 255 * alphaCut) { d[i + 3] = 0; continue; }
    d[i + 3] = 255;
    if (!pal) continue;
    const b = BAYER4[(y & 3) * 4 + (x & 3)] * spread;
    const k = nearest(pal, d[i] + b, d[i + 1] + b, d[i + 2] + b);
    d[i] = pal[k][0]; d[i + 1] = pal[k][1]; d[i + 2] = pal[k][2];
  }
  // contorno: pixel trasparente accanto a un pixel pieno → colore scuro del vicino
  if (outline) {
    const src2 = new Uint8ClampedArray(d);
    for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4;
      if (src2[i + 3]) continue;
      let found = -1;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const X = x + dx, Y = y + dy;
        if (X < 0 || Y < 0 || X >= width || Y >= height) continue;
        const j = (Y * width + X) * 4;
        if (src2[j + 3]) { found = j; break; }
      }
      if (found < 0) continue;
      let r, g, b;
      if (outline === 'auto') { r = src2[found] * 0.3; g = src2[found + 1] * 0.25; b = src2[found + 2] * 0.35 + 10; }
      else { const p = toRGBList([outline])[0]; [r, g, b] = p; }
      if (pal && outline === 'auto') { const k = nearest(pal, r, g, b); [r, g, b] = pal[k]; }
      d[i] = r; d[i + 1] = g; d[i + 2] = b; d[i + 3] = 255;
    }
  }
  c.putImageData(img, 0, 0);
  return small;
}

// ingrandisce senza sfocare (pixel netti)
export function upscale(src, scale = 4) {
  const out = makeCanvas(src.width * scale, src.height * scale), c = ctx2d(out);
  c.imageSmoothingEnabled = false;
  c.drawImage(src, 0, 0, out.width, out.height);
  return out;
}

// riduce un'immagine qualsiasi (anche una tua grafica Arena) a una palette, con dithering
export function quantize(src, palette, dither = 0.5) {
  return pixelate(src, { width: src.width, height: src.height, palette, dither, outline: null, alphaCut: 0.02 });
}
