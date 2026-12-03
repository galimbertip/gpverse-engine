// GPverse Engine · Forge — AMBIENTI E OGGETTI: alberi, rocce, edifici, oggetti di scena, terreni
import { THREE } from './ref.js';
import { material, canvasTex } from './style.js';
import { limb, blob, lathe, displace, mesh, joint } from './shapes.js';
import { canvas, cloth } from './paint-parts.js';
import { rng, noise2D } from '../core.js';
import { mix, darken, lighten, shift } from '../color.js';
import { texture } from '../textures.js';

const defaults = (schema, rcp) => ({ ...Object.fromEntries(Object.entries(schema).map(([k, v]) => [k, v.def])), ...rcp });
const still = (root, extra = {}) => ({ root, rig: {}, anims: ['fermo'], pose() {}, ...extra });

// =====================================================================================
// ALBERI
// =====================================================================================
export const TREE_SCHEMA = {
  specie:  { tipo: 'scelta', valori: ['latifoglia', 'abete', 'pino', 'palma', 'betulla', 'secco', 'salice', 'ciliegio'], def: 'latifoglia', gruppo: 'Tipo' },
  altezza: { tipo: 'numero', min: 1, max: 20, passo: 0.1, def: 5, unita: 'm', gruppo: 'Forma' },
  chioma:  { tipo: 'numero', min: 0.4, max: 1.6, passo: 0.01, def: 1, gruppo: 'Forma' },
  foglie:  { tipo: 'colore', def: '#4a8a34', gruppo: 'Colori' },
  tronco:  { tipo: 'colore', def: '#6a4a2e', gruppo: 'Colori' },
  stagione:{ tipo: 'scelta', valori: ['estate', 'primavera', 'autunno', 'inverno'], def: 'estate', gruppo: 'Colori' },
};
export function buildTree(rcp, style = 'cartone') {
  const P = defaults(TREE_SCHEMA, rcp), M = (o) => material(style, o), r = rng(P.seed ?? 5), n = noise2D(P.seed ?? 5);
  const H = P.altezza, root = joint('radice'), sway = joint('chioma'); root.add(sway);
  let leaf = P.foglie;
  if (P.stagione === 'autunno') leaf = r() < 0.5 ? '#d07a20' : '#c04a18';
  if (P.stagione === 'primavera') leaf = P.specie === 'ciliegio' ? '#f4b8c8' : lighten(P.foglie, 0.08);
  if (P.specie === 'ciliegio' && P.stagione === 'estate') leaf = '#f0a8c0';
  const bark = M({ color: P.specie === 'betulla' ? '#e8e4dc' : P.tronco, rough: 0.95 });
  const leafM = M({ color: leaf }), leafM2 = M({ color: darken(leaf, 0.08) });
  const trunkH = { latifoglia: 0.45, abete: 0.2, pino: 0.62, palma: 0.9, betulla: 0.55, secco: 0.6, salice: 0.4, ciliegio: 0.4 }[P.specie] * H;
  const tr = H * 0.045 * (P.specie === 'palma' ? 0.7 : 1);
  const trunk = mesh(limb(trunkH, tr * 0.7, tr, { bulge: 0, segments: 10 }).rotateX(Math.PI), bark, 'tronco');
  sway.add(trunk);
  const blobAt = (x, y, z, s, m = leafM) => { const g = displace(new THREE.IcosahedronGeometry(s, 2), (v) => v.multiplyScalar(0.85 + n(v.x * 3 + x, v.y * 3 + v.z) * 0.35)); const b = mesh(g, m, 'fogliame'); b.position.set(x, y, z); b.rotation.set(r() * 3, r() * 3, 0); sway.add(b); return b; };
  const C = P.chioma, snowy = P.stagione === 'inverno';
  if (P.specie === 'latifoglia' || P.specie === 'ciliegio' || P.specie === 'betulla') {
    const R = H * 0.28 * C * (P.specie === 'betulla' ? 0.7 : 1);
    if (!(snowy && P.specie !== 'betulla')) {
      blobAt(0, trunkH + R * 0.7, 0, R);
      for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + r(); blobAt(Math.cos(a) * R * 0.75, trunkH + R * (0.3 + r() * 0.6), Math.sin(a) * R * 0.75, R * (0.5 + r() * 0.2), i % 2 ? leafM : leafM2); }
      blobAt(0, trunkH + R * 1.35, 0, R * 0.55);
    }
    for (let i = 0; i < 3; i++) { const br = mesh(limb(R * 0.9, tr * 0.4, tr * 0.15, { bulge: 0, segments: 6 }).rotateX(Math.PI), bark, 'ramo'); br.position.y = trunkH * 0.85; br.rotation.set((r() - 0.5) * 1.4, i * 2.1, 0.5 + r() * 0.4); sway.add(br); }
  }
  if (P.specie === 'salice') {
    const R = H * 0.3 * C; blobAt(0, trunkH + R * 0.6, 0, R * 0.8);
    for (let i = 0; i < 14; i++) { const a = i / 14 * Math.PI * 2; const d = mesh(blob(R * 0.22, R * 0.9, R * 0.22, 8), i % 2 ? leafM : leafM2, 'fronda'); d.position.set(Math.cos(a) * R * 0.8, trunkH + R * 0.05, Math.sin(a) * R * 0.8); sway.add(d); }
  }
  if (P.specie === 'abete' || P.specie === 'pino') {
    const tiers = P.specie === 'abete' ? 5 : 3, base = P.specie === 'abete' ? trunkH : trunkH * 0.95, span = H - base;
    for (let i = 0; i < tiers; i++) {
      const t = i / tiers, rad = H * (P.specie === 'abete' ? 0.24 : 0.2) * C * (1 - t * 0.7), hh = span / tiers * 1.6;
      const g = displace(new THREE.ConeGeometry(rad, hh, 9, 2), (v) => { v.x *= 1 + (n(v.x * 4, v.z * 4 + i) - 0.5) * 0.35; v.z *= 1 + (n(v.z * 4 + 7, v.x * 4) - 0.5) * 0.35; });
      const c = mesh(g, i % 2 ? leafM : leafM2, 'rami'); c.position.y = base + t * span + hh * 0.42; sway.add(c);
      if (snowy) { const sn = mesh(new THREE.ConeGeometry(rad * 0.6, hh * 0.45, 9), M({ color: '#f0f4fa' }), 'neve'); sn.position.y = c.position.y + hh * 0.3; sway.add(sn); }
    }
  }
  if (P.specie === 'palma') {
    for (let i = 0; i < 8; i++) {
      const a = i / 8 * Math.PI * 2, len = H * 0.38 * C;
      const shape = new THREE.Shape(); shape.moveTo(0, 0); shape.quadraticCurveTo(len * 0.5, len * 0.18, len, 0); shape.quadraticCurveTo(len * 0.5, -len * 0.18, 0, 0);
      const g = new THREE.ShapeGeometry(shape, 6); g.rotateX(Math.PI / 2);
      displace(g, (v) => { v.y -= Math.pow(v.x / len, 2) * len * 0.45; });
      const f = mesh(g, M({ color: i % 2 ? leaf : darken(leaf, 0.1), side: THREE.DoubleSide }), 'fronda'); f.position.y = trunkH; f.rotation.y = a; sway.add(f);
    }
    for (let i = 0; i < 4; i++) { const c = mesh(new THREE.SphereGeometry(H * 0.03, 8, 6), M({ color: '#6a4a20' }), 'cocco'); c.position.set(Math.cos(i * 1.6) * H * 0.04, trunkH - H * 0.03, Math.sin(i * 1.6) * H * 0.04); sway.add(c); }
  }
  if (P.specie === 'secco' || (snowy && (P.specie === 'latifoglia' || P.specie === 'ciliegio'))) {
    const branch = (parent, len, rad, depth) => {
      const b = mesh(limb(len, rad, rad * 0.6, { bulge: 0, segments: 6 }).rotateX(Math.PI), bark, 'ramo'); parent.add(b);
      if (depth <= 0) return;
      for (let i = 0; i < 2 + (r() < 0.5); i++) { const j = joint('nodo'); j.position.y = len * (0.6 + r() * 0.35); j.rotation.set((r() - 0.5) * 1.6, r() * 6.28, 0.5 + r() * 0.5); b.add(j); branch(j, len * 0.62, rad * 0.6, depth - 1); }
    };
    const top = joint('nodo'); top.position.y = trunkH * 0.95; sway.add(top);
    for (let i = 0; i < 3; i++) { const j = joint('nodo'); j.rotation.set((r() - 0.5) * 0.8, i * 2.1, 0.55); top.add(j); branch(j, H * 0.25, tr * 0.6, 2); }
  }
  // radici a terra
  for (let i = 0; i < 4; i++) { const rt = mesh(blob(tr * 0.6, tr * 0.35, tr * 1.6, 8), bark, 'radice'); rt.position.set(Math.cos(i * 1.57) * tr * 0.9, tr * 0.1, Math.sin(i * 1.57) * tr * 0.9); rt.rotation.y = -i * 1.57 + Math.PI / 2; root.add(rt); }
  root.userData.gp = { tipo: 'albero', ricetta: P };
  return {
    root, rig: { chioma: sway }, anims: ['fermo', 'vento'], pose(name, t) {
      sway.rotation.set(0, 0, 0);
      if (name === 'vento') { const ph = t * Math.PI * 2; sway.rotation.z = Math.sin(ph) * 0.035 + Math.sin(ph * 3) * 0.008; sway.rotation.x = Math.cos(ph) * 0.015; }
    },
  };
}

// =====================================================================================
// ROCCE E CRISTALLI
// =====================================================================================
export const ROCK_SCHEMA = {
  forma:   { tipo: 'scelta', valori: ['masso', 'gruppo', 'spuntone', 'cristalli', 'minerale'], def: 'masso', gruppo: 'Tipo' },
  grandezza:{ tipo: 'numero', min: 0.2, max: 6, passo: 0.05, def: 1.2, unita: 'm', gruppo: 'Forma' },
  colore:  { tipo: 'colore', def: '#8a8680', gruppo: 'Colori' },
  vena:    { tipo: 'colore', def: '#e8c040', gruppo: 'Colori' },
  muschio: { tipo: 'numero', min: 0, max: 1, passo: 0.01, def: 0.2, gruppo: 'Colori' },
};
export function buildRock(rcp, style = 'cartone') {
  const P = defaults(ROCK_SCHEMA, rcp), M = (o) => material(style, o), r = rng(P.seed ?? 9), n = noise2D(P.seed ?? 9), S = P.grandezza;
  const root = joint('radice');
  const stoneTex = canvasTex(texture('roccia', { size: 128, base: P.colore, dark: darken(P.colore, 0.3), light: lighten(P.colore, 0.18), seed: P.seed ?? 9 }));
  const rockM = M({ color: '#ffffff', map: stoneTex, rough: 0.95 }), moss = M({ color: '#5a7a34' });
  const boulder = (x, z, s, tall = 0.65) => {
    const g = displace(new THREE.IcosahedronGeometry(s, 2), (v) => { const k = 0.75 + n(v.x * 2 / s + x, v.z * 2 / s + v.y / s) * 0.5; v.multiplyScalar(k); v.y *= tall; if (v.y < -s * 0.2) v.y = -s * 0.2; });
    const m = mesh(g, rockM, 'roccia'); m.position.set(x, s * 0.18, z); m.rotation.y = r() * 6; root.add(m);
    if (P.muschio > 0.05) { const c = mesh(displace(new THREE.SphereGeometry(s * 0.92, 14, 8, 0, 6.3, 0, 0.9), (v) => v.multiplyScalar(0.9 + n(v.x * 5, v.z * 5) * 0.15)), moss, 'muschio'); c.scale.set(1, tall * 0.9, 1); c.position.copy(m.position); c.position.y += s * tall * 0.12; c.visible = r() < P.muschio * 1.5; root.add(c); }
    return m;
  };
  if (P.forma === 'masso') boulder(0, 0, S * 0.5);
  if (P.forma === 'gruppo') { boulder(0, 0, S * 0.42); boulder(S * 0.45, S * 0.2, S * 0.25); boulder(-S * 0.35, S * 0.3, S * 0.2); boulder(S * 0.1, -S * 0.4, S * 0.16); }
  if (P.forma === 'spuntone') { const g = displace(new THREE.ConeGeometry(S * 0.3, S * 1.4, 7, 4), (v) => { v.x *= 0.8 + n(v.y * 3, 1) * 0.4; v.z *= 0.8 + n(v.y * 3, 5) * 0.4; }); const m = mesh(g, rockM, 'spuntone'); m.position.y = S * 0.7; root.add(m); boulder(S * 0.3, S * 0.1, S * 0.18); }
  if (P.forma === 'cristalli' || P.forma === 'minerale') {
    boulder(0, 0, S * 0.4, 0.5);
    const cm = M({ color: P.vena, emissive: P.vena, emissiveIntensity: 0.35, rough: 0.2, metal: 0.1 });
    for (let i = 0; i < (P.forma === 'cristalli' ? 7 : 5); i++) {
      const h = S * (0.3 + r() * 0.6), c = mesh(new THREE.CylinderGeometry(0, S * 0.07, h, 6).translate(0, h / 2, 0), cm, 'cristallo');
      if (P.forma === 'minerale') c.scale.setScalar(0.5);
      c.position.set((r() - 0.5) * S * 0.5, S * 0.12, (r() - 0.5) * S * 0.5); c.rotation.set((r() - 0.5) * 0.9, r() * 6, (r() - 0.5) * 0.9); root.add(c);
    }
  }
  root.userData.gp = { tipo: 'roccia', ricetta: P };
  return still(root);
}

// =====================================================================================
// EDIFICI
// =====================================================================================
export const BUILDING_SCHEMA = {
  stile:    { tipo: 'scelta', valori: ['casa', 'villa', 'torre', 'capanna', 'moderno', 'tempio', 'stadio'], def: 'casa', gruppo: 'Tipo' },
  larghezza:{ tipo: 'numero', min: 2, max: 40, passo: 0.5, def: 6, unita: 'm', gruppo: 'Forma' },
  profondita:{ tipo: 'numero', min: 2, max: 40, passo: 0.5, def: 5, unita: 'm', gruppo: 'Forma' },
  piani:    { tipo: 'numero', min: 1, max: 12, passo: 1, def: 2, gruppo: 'Forma' },
  tetto:    { tipo: 'scelta', valori: ['falde', 'piatto', 'cono', 'padiglione', 'paglia'], def: 'falde', gruppo: 'Forma' },
  muro:     { tipo: 'colore', def: '#e8dcc0', gruppo: 'Colori' },
  materiale:{ tipo: 'scelta', valori: ['intonaco', 'pietra', 'legno', 'mattoni', 'marmo', 'vetro'], def: 'intonaco', gruppo: 'Colori' },
  coloreTetto:{ tipo: 'colore', def: '#a8442c', gruppo: 'Colori' },
  finestre: { tipo: 'colore', def: '#3a5a7a', gruppo: 'Colori' },
  luci:     { tipo: 'scelta', valori: ['spente', 'accese'], def: 'spente', gruppo: 'Colori' },
};
function facadeTex(P, w, h, floors) {
  const W = 512, Hh = Math.round(512 * h / Math.max(w, h)) || 256, [cv, c] = canvas(W, Math.max(64, Hh));
  const base = { intonaco: null, pietra: 'ciottolato', legno: 'legno', mattoni: null, marmo: 'marmo', vetro: null }[P.materiale];
  c.fillStyle = P.muro; c.fillRect(0, 0, W, cv.height);
  if (base) { c.globalAlpha = 0.55; c.globalCompositeOperation = 'multiply'; c.fillStyle = c.createPattern(texture(base, { size: 128 }), 'repeat'); c.fillRect(0, 0, W, cv.height); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; }
  if (P.materiale === 'mattoni') { c.strokeStyle = darken(P.muro, 0.25); c.lineWidth = 1.5; for (let y = 0; y < cv.height; y += 10) { c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); for (let x = (y / 10 % 2) * 12; x < W; x += 24) { c.beginPath(); c.moveTo(x, y); c.lineTo(x, y + 10); c.stroke(); } } }
  const lit = P.luci === 'accese';
  const cols = Math.max(1, Math.round(w / 2.2)), fh = cv.height / floors;
  for (let f = 0; f < floors; f++) for (let i = 0; i < cols; i++) {
    if (P.materiale === 'vetro') continue;
    const x = (i + 0.5) * W / cols, y = f * fh + fh * 0.5, ww = W / cols * 0.42, wh = fh * 0.46;
    if (f === floors - 1 && i === Math.floor(cols / 2)) { c.fillStyle = darken(P.muro, 0.55); c.fillRect(x - ww * 0.6, y - wh * 0.3, ww * 1.2, fh * 0.78); c.fillStyle = '#5a3a20'; c.fillRect(x - ww * 0.5, y - wh * 0.2, ww, fh * 0.7); continue; }
    c.fillStyle = darken(P.muro, 0.35); c.fillRect(x - ww / 2 - 3, y - wh / 2 - 3, ww + 6, wh + 6);
    c.fillStyle = lit && (i + f) % 3 !== 0 ? '#ffd27a' : P.finestre; c.fillRect(x - ww / 2, y - wh / 2, ww, wh);
    c.fillStyle = 'rgba(255,255,255,.25)'; c.fillRect(x - ww / 2, y - wh / 2, ww * 0.35, wh);
    c.strokeStyle = darken(P.muro, 0.4); c.lineWidth = 2; c.beginPath(); c.moveTo(x, y - wh / 2); c.lineTo(x, y + wh / 2); c.moveTo(x - ww / 2, y); c.lineTo(x + ww / 2, y); c.stroke();
  }
  if (P.materiale === 'vetro') { const g = c.createLinearGradient(0, 0, W, cv.height); g.addColorStop(0, lighten(P.finestre, 0.25)); g.addColorStop(1, darken(P.finestre, 0.1)); c.fillStyle = g; c.fillRect(0, 0, W, cv.height); c.strokeStyle = 'rgba(220,230,240,.6)'; c.lineWidth = 2; for (let x = 0; x < W; x += W / Math.max(2, Math.round(w / 1.5))) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, cv.height); c.stroke(); } for (let f = 0; f <= floors; f++) { c.beginPath(); c.moveTo(0, f * fh); c.lineTo(W, f * fh); c.stroke(); } }
  return canvasTex(cv);
}
export function buildBuilding(rcp, style = 'cartone') {
  const P = defaults(BUILDING_SCHEMA, rcp), M = (o) => material(style, o);
  const root = joint('radice'), W = P.larghezza, D = P.profondita, fl = P.piani, fh = 3, H = fl * fh;
  const roofM = M({ color: P.coloreTetto, rough: 0.8 });
  if (P.stile === 'stadio') return buildStadium(P, M, root);
  if (P.stile === 'torre') {
    const R = W / 2, wallM = M({ color: '#ffffff', map: facadeTex(P, Math.PI * W, H, fl) });
    root.add(mesh(new THREE.CylinderGeometry(R, R * 1.05, H, 20).translate(0, H / 2, 0), wallM, 'muro'));
    for (let i = 0; i < 10; i++) { const m = mesh(new THREE.BoxGeometry(R * 0.3, fh * 0.35, R * 0.25), M({ color: P.muro }), 'merlo'); const a = i / 10 * Math.PI * 2; m.position.set(Math.cos(a) * R * 0.92, H + fh * 0.17, Math.sin(a) * R * 0.92); m.rotation.y = -a; root.add(m); }
    if (P.tetto !== 'piatto') { const c = mesh(new THREE.ConeGeometry(R * 1.15, R * 2.2, 20).translate(0, H + R * 1.1 + fh * 0.2, 0), roofM, 'tetto'); root.add(c); }
  } else if (P.stile === 'tempio') {
    const base = mesh(new THREE.BoxGeometry(W * 1.1, 0.6, D * 1.1).translate(0, 0.3, 0), M({ color: P.muro }), 'basamento'); root.add(base);
    const step = mesh(new THREE.BoxGeometry(W * 1.2, 0.3, D * 1.2).translate(0, 0.15, 0), M({ color: darken(P.muro, 0.06) }), 'gradino'); root.add(step);
    const cols = Math.max(4, Math.round(W / 1.6)), colM = M({ color: '#ffffff', map: canvasTex(texture('marmo', { size: 128 })) });
    for (const z of [D / 2 - 0.4, -D / 2 + 0.4]) for (let i = 0; i < cols; i++) { const x = -W / 2 + 0.4 + i * (W - 0.8) / (cols - 1); const c = mesh(new THREE.CylinderGeometry(0.32, 0.36, H, 12).translate(0, H / 2 + 0.6, 0), colM, 'colonna'); c.position.set(x, 0, z); root.add(c); }
    root.add(mesh(new THREE.BoxGeometry(W * 0.9, H * 0.9, D * 0.6).translate(0, H * 0.45 + 0.6, 0), M({ color: darken(P.muro, 0.1) }), 'cella'));
    const ent = mesh(new THREE.BoxGeometry(W * 1.05, 0.6, D * 1.05).translate(0, H + 0.9, 0), M({ color: P.muro }), 'trabeazione'); root.add(ent);
    const tri = new THREE.Shape([new THREE.Vector2(-W * 0.53, 0), new THREE.Vector2(W * 0.53, 0), new THREE.Vector2(0, W * 0.2)]);
    const pg = new THREE.ExtrudeGeometry(tri, { depth: D * 1.05, bevelEnabled: false }); pg.translate(0, H + 1.2, -D * 0.525); root.add(mesh(pg, M({ color: P.coloreTetto }), 'frontone'));
  } else {
    const wallM = M({ color: '#ffffff', map: facadeTex(P, W, H, fl) }), sideM = M({ color: '#ffffff', map: facadeTex(P, D, H, fl) });
    const box = new THREE.BoxGeometry(W, H, D).translate(0, H / 2, 0);
    const mats = [sideM, sideM, M({ color: P.muro }), M({ color: P.muro }), wallM, wallM];
    const walls = new THREE.Mesh(box, mats); walls.name = 'muri'; walls.castShadow = true; root.add(walls);
    if (P.stile === 'capanna') walls.scale.set(1, 0.7, 1);
    const top = P.stile === 'capanna' ? H * 0.7 : H;
    const roofType = P.stile === 'moderno' ? 'piatto' : P.stile === 'capanna' ? 'paglia' : P.tetto;
    if (roofType === 'falde' || roofType === 'paglia') {
      const rh = Math.min(W, D) * 0.45, sh = new THREE.Shape([new THREE.Vector2(-W / 2 - 0.4, 0), new THREE.Vector2(W / 2 + 0.4, 0), new THREE.Vector2(0, rh)]);
      const g = new THREE.ExtrudeGeometry(sh, { depth: D + 0.6, bevelEnabled: false }); g.translate(0, top, -D / 2 - 0.3);
      const rm = roofType === 'paglia' ? M({ color: '#c8a050', rough: 1 }) : roofM;
      root.add(mesh(g, rm, 'tetto'));
      if (P.stile !== 'capanna') { const ch = mesh(new THREE.BoxGeometry(0.6, rh * 0.8, 0.6).translate(W * 0.25, top + rh * 0.6, D * 0.1), M({ color: darken(P.muro, 0.2) }), 'camino'); root.add(ch); }
    } else if (roofType === 'padiglione' || roofType === 'cono') {
      const g = new THREE.ConeGeometry(Math.hypot(W, D) / 2 + 0.3, Math.min(W, D) * 0.5, 4).rotateY(Math.PI / 4); g.scale(W / Math.hypot(W, D) * 1.42, 1, D / Math.hypot(W, D) * 1.42);
      g.translate(0, top + Math.min(W, D) * 0.25, 0); root.add(mesh(g, roofM, 'tetto'));
    } else {
      root.add(mesh(new THREE.BoxGeometry(W + 0.3, 0.3, D + 0.3).translate(0, top + 0.15, 0), M({ color: darken(P.muro, 0.25) }), 'cornicione'));
    }
  }
  root.userData.gp = { tipo: 'edificio', ricetta: P };
  return still(root);
}
function buildStadium(P, M, root) {
  const W = Math.max(P.larghezza, 20), D = Math.max(P.profondita, 14), H = Math.max(4, P.piani * 2);
  root.add(buildField({ larghezza: W * 0.8, profondita: D * 0.75 }, 'cartone', M).root);
  const standM = M({ color: P.muro }), seatM = M({ color: P.coloreTetto });
  const ring = (w, d, y, h, m) => { for (const [x, z, sx, sz] of [[0, d / 2, w, 1.2], [0, -d / 2, w, 1.2], [w / 2, 0, 1.2, d], [-w / 2, 0, 1.2, d]]) { const b = mesh(new THREE.BoxGeometry(sx, h, sz).translate(x, y + h / 2, z), m, 'tribuna'); root.add(b); } };
  for (let i = 0; i < 5; i++) ring(W * 0.86 + i * 2.4, D * 0.82 + i * 2.4, i * H / 5, H / 5, i % 2 ? standM : seatM);
  for (const [x, z] of [[W * 0.6, D * 0.6], [-W * 0.6, D * 0.6], [W * 0.6, -D * 0.6], [-W * 0.6, -D * 0.6]]) {
    root.add(mesh(new THREE.CylinderGeometry(0.25, 0.3, H * 2.2, 8).translate(x, H * 1.1, z), M({ color: '#8a8a90', metal: 0.6 }), 'traliccio'));
    const lamp = mesh(new THREE.BoxGeometry(2, 1.2, 0.3).translate(x, H * 2.2, z), M({ color: '#f8f4e0', emissive: '#fff8d0', emissiveIntensity: 0.9 }), 'faro'); lamp.lookAt(0, 0, 0); root.add(lamp);
  }
  root.userData.gp = { tipo: 'edificio', ricetta: P };
  return still(root);
}

// =====================================================================================
// TERRENI (tessere) e CAMPO DA CALCIO
// =====================================================================================
export const GROUND_SCHEMA = {
  superficie:{ tipo: 'scelta', valori: ['erba', 'terra', 'ciottolato', 'roccia', 'sabbia', 'neve', 'cenere', 'acqua', 'legno', 'marmo', 'lava', 'campo da calcio'], def: 'erba', gruppo: 'Tipo' },
  larghezza: { tipo: 'numero', min: 1, max: 120, passo: 0.5, def: 4, unita: 'm', gruppo: 'Forma' },
  profondita:{ tipo: 'numero', min: 1, max: 120, passo: 0.5, def: 4, unita: 'm', gruppo: 'Forma' },
  rilievo:   { tipo: 'numero', min: 0, max: 1, passo: 0.01, def: 0, gruppo: 'Forma' },
  decorazioni:{ tipo: 'scelta', valori: ['no', 'sì'], def: 'sì', gruppo: 'Forma' },
};
export function buildGround(rcp, style = 'cartone') {
  const P = defaults(GROUND_SCHEMA, rcp), M = (o) => material(style, o);
  if (P.superficie === 'campo da calcio') return buildField(P, style, M);
  const root = joint('radice'), W = P.larghezza, D = P.profondita, n = noise2D(P.seed ?? 2);
  const tex = texture(P.superficie, { size: 256, seed: P.seed ?? 2 });
  const t = canvasTex(tex, { repeat: [Math.max(1, W / 4), Math.max(1, D / 4)] });
  const g = new THREE.PlaneGeometry(W, D, Math.ceil(W * 2), Math.ceil(D * 2)).rotateX(-Math.PI / 2);
  if (P.rilievo) displace(g, (v) => { const e = Math.min(1, Math.min(W / 2 - Math.abs(v.x), D / 2 - Math.abs(v.z)) / 1.5); v.y = n.fbm(v.x / 6 + 9, v.z / 6) * P.rilievo * 3 * e; });
  const m = mesh(g, M({ color: '#ffffff', map: t, rough: P.superficie === 'acqua' ? 0.1 : 0.95 }), 'terreno'); m.userData.noOutline = true; root.add(m);
  if (P.decorazioni === 'sì' && P.superficie === 'erba') {
    const r = rng(P.seed ?? 2), bladeM = M({ color: '#6a9a3a' }), flowerM = [M({ color: '#f0e060' }), M({ color: '#f08090' }), M({ color: '#ffffff' })];
    const cnt = Math.min(400, W * D * 3);
    for (let i = 0; i < cnt; i++) {
      const x = (r() - 0.5) * W * 0.96, z = (r() - 0.5) * D * 0.96;
      const flower = r() < 0.12, b = mesh(flower ? new THREE.SphereGeometry(0.05, 6, 4) : new THREE.ConeGeometry(0.03, 0.22, 3), flower ? flowerM[i % 3] : bladeM, flower ? 'fiore' : 'erba');
      b.position.set(x, flower ? 0.1 : 0.1, z); b.rotation.set((r() - 0.5) * 0.5, r() * 3, (r() - 0.5) * 0.5); b.userData.noOutline = true; root.add(b);
    }
  }
  root.userData.gp = { tipo: 'terreno', ricetta: P };
  return still(root);
}
function buildField(P, style, M) {
  const root = joint('campo'), W = P.larghezza || 68, D = P.profondita || 105;
  const [cv, c] = canvas(512, 768);
  for (let i = 0; i < 12; i++) { c.fillStyle = i % 2 ? '#4f9a3a' : '#5aa844'; c.fillRect(0, i * 64, 512, 64); }
  c.globalAlpha = 0.25; c.globalCompositeOperation = 'overlay'; c.fillStyle = c.createPattern(texture('erba', { size: 128 }), 'repeat'); c.fillRect(0, 0, 512, 768); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  c.strokeStyle = '#f4f8f0'; c.lineWidth = 4; const m = 20;
  c.strokeRect(m, m, 512 - m * 2, 768 - m * 2); c.beginPath(); c.moveTo(m, 384); c.lineTo(512 - m, 384); c.stroke();
  c.beginPath(); c.arc(256, 384, 60, 0, 7); c.stroke(); c.fillStyle = '#f4f8f0'; c.beginPath(); c.arc(256, 384, 5, 0, 7); c.fill();
  for (const y of [m, 768 - m]) { const s = y === m ? 1 : -1; c.strokeRect(256 - 150, y, 300, s * 110); c.strokeRect(256 - 65, y, 130, s * 40); c.beginPath(); c.arc(256, y + s * 80, 4, 0, 7); c.fill(); c.beginPath(); c.arc(256, y + s * 80, 60, s > 0 ? 0.65 : Math.PI + 0.65, s > 0 ? Math.PI - 0.65 : -0.65); c.stroke(); }
  const g = new THREE.PlaneGeometry(W, D).rotateX(-Math.PI / 2);
  const f = mesh(g, M({ color: '#ffffff', map: canvasTex(cv), rough: 0.95 }), 'campo'); f.userData.noOutline = true; root.add(f);
  for (const s of [-1, 1]) { const goal = buildProp({ oggetto: 'porta da calcio' }, style).root; goal.position.z = s * (D / 2 - D * 0.026); goal.rotation.y = s > 0 ? Math.PI : 0; root.add(goal); }
  root.userData.gp = { tipo: 'terreno', ricetta: P };
  return still(root);
}

// =====================================================================================
// OGGETTI DI SCENA
// =====================================================================================
export const PROP_SCHEMA = {
  oggetto: { tipo: 'scelta', valori: ['pallone', 'porta da calcio', 'bandierina', 'panchina', 'cassa', 'barile', 'forziere', 'staccionata', 'lampione', 'cartello', 'falò', 'spada', 'scudo', 'pozione', 'moneta', 'cono'], def: 'pallone', gruppo: 'Tipo' },
  scala:   { tipo: 'numero', min: 0.2, max: 5, passo: 0.05, def: 1, gruppo: 'Forma' },
  colore:  { tipo: 'colore', def: '#c03030', gruppo: 'Colori' },
  colore2: { tipo: 'colore', def: '#f0d060', gruppo: 'Colori' },
};
function ballTex() {
  // pallone classico: 12 pentagoni neri nelle direzioni dei vertici dell'icosaedro
  const W = 256, H = 128, [cv, c] = canvas(W, H), img = c.createImageData(W, H), d = img.data;
  const ico = new THREE.IcosahedronGeometry(1, 0).attributes.position, dirs = [];
  for (let i = 0; i < ico.count; i++) { const v = new THREE.Vector3().fromBufferAttribute(ico, i).normalize(); if (!dirs.some(q => q.distanceTo(v) < 0.01)) dirs.push(v); }
  const v = new THREE.Vector3();
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const th = y / H * Math.PI, ph = x / W * Math.PI * 2;
    v.set(-Math.cos(ph) * Math.sin(th), Math.cos(th), Math.sin(ph) * Math.sin(th));
    let best = 9, second = 9; for (const q of dirs) { const a = v.angleTo(q); if (a < best) { second = best; best = a; } else if (a < second) second = a; }
    const k = (y * W + x) * 4, black = best < 0.36, seam = Math.abs(second - best) < 0.025 && !black;
    const col = black ? 25 : seam ? 150 : 245;
    d[k] = d[k + 1] = d[k + 2] = col; d[k + 3] = 255;
  }
  c.putImageData(img, 0, 0);
  return canvasTex(cv);
}
export function buildProp(rcp, style = 'cartone') {
  const P = defaults(PROP_SCHEMA, rcp), M = (o) => material(style, o), S = P.scala, root = joint('radice');
  const wood = M({ color: '#8a5a32', map: canvasTex(texture('legno', { size: 128 })) }), metal = M({ color: '#b8bcc4', metal: 0.85, rough: 0.3 }), white = M({ color: '#f4f4f4' });
  const add = (g, m, n) => { const x = mesh(g, m, n); root.add(x); return x; };
  let extra = {};
  switch (P.oggetto) {
    case 'pallone': { const b = add(new THREE.SphereGeometry(0.11, 32, 20), M({ color: '#ffffff', map: ballTex() }), 'pallone'); b.position.y = 0.11; extra = spinPose(b); break; }
    case 'porta da calcio': {
      const W = 7.32, H = 2.44, D = 2, r = 0.06;
      for (const x of [-W / 2, W / 2]) add(new THREE.CylinderGeometry(r, r, H, 10).translate(x, H / 2, 0), white, 'palo');
      add(new THREE.CylinderGeometry(r, r, W + r * 2, 10).rotateZ(Math.PI / 2).translate(0, H, 0), white, 'traversa');
      const net = M({ color: '#ffffff', transparent: true, opacity: 0.35, side: THREE.DoubleSide });
      const [cv, c] = canvas(128, 128); c.strokeStyle = '#fff'; c.lineWidth = 2; for (let i = 0; i <= 128; i += 8) { c.beginPath(); c.moveTo(i, 0); c.lineTo(i, 128); c.moveTo(0, i); c.lineTo(128, i); c.stroke(); }
      const nt = canvasTex(cv, { repeat: [12, 4] }), nm = M({ color: '#ffffff', map: nt, transparent: true, side: THREE.DoubleSide });
      const back = add(new THREE.PlaneGeometry(W, Math.hypot(H, D * 0.5)), nm, 'rete'); back.position.set(0, H / 2, -D * 0.25); back.rotation.x = -Math.atan2(D * 0.5, H); back.userData.noOutline = true;
      for (const x of [-W / 2, W / 2]) { const sh = new THREE.Shape([new THREE.Vector2(0, 0), new THREE.Vector2(0, H), new THREE.Vector2(-D * 0.5, 0)]); const s = add(new THREE.ShapeGeometry(sh).rotateY(Math.PI / 2), nm, 'rete'); s.position.x = x; s.userData.noOutline = true; }
      void net; break;
    }
    case 'bandierina': add(new THREE.CylinderGeometry(0.02, 0.02, 1.5, 6).translate(0, 0.75, 0), M({ color: '#f0f0f0' }), 'asta'); { const f = add(new THREE.PlaneGeometry(0.4, 0.3).translate(0.2, 1.35, 0), M({ color: P.colore, side: THREE.DoubleSide }), 'bandiera'); extra = { anims: ['fermo', 'vento'], pose(n, t) { f.rotation.y = n === 'vento' ? Math.sin(t * Math.PI * 2) * 0.4 : 0; } }; } break;
    case 'panchina': for (const z of [-0.15, 0.05, 0.25]) add(new THREE.BoxGeometry(1.6, 0.05, 0.16).translate(0, 0.45, z), wood, 'asse'); add(new THREE.BoxGeometry(1.6, 0.3, 0.05).translate(0, 0.7, -0.25), wood, 'schienale'); for (const x of [-0.7, 0.7]) add(new THREE.BoxGeometry(0.06, 0.45, 0.5).translate(x, 0.22, 0), metal, 'gamba'); break;
    case 'cassa': add(new THREE.BoxGeometry(0.8, 0.8, 0.8).translate(0, 0.4, 0), wood, 'cassa'); for (const y of [0.05, 0.75]) add(new THREE.BoxGeometry(0.84, 0.08, 0.84).translate(0, y, 0), M({ color: '#5a3a20' }), 'bordo'); break;
    case 'barile': add(lathe([[0.001, 0], [0.3, 0], [0.36, 0.25], [0.38, 0.45], [0.36, 0.65], [0.3, 0.9], [0.001, 0.9]], { segments: 18 }), wood, 'barile'); for (const y of [0.15, 0.75]) add(new THREE.TorusGeometry(0.345, 0.018, 6, 24).rotateX(Math.PI / 2).translate(0, y, 0), metal, 'cerchio'); break;
    case 'forziere': add(new THREE.BoxGeometry(0.9, 0.5, 0.6).translate(0, 0.25, 0), wood, 'cassa'); add(new THREE.CylinderGeometry(0.3, 0.3, 0.9, 16, 1, false, 0, Math.PI).rotateZ(Math.PI / 2).translate(0, 0.5, 0), wood, 'coperchio'); add(new THREE.BoxGeometry(0.14, 0.16, 0.05).translate(0, 0.45, 0.31), M({ color: P.colore2, metal: 0.9, rough: 0.25 }), 'serratura'); for (const x of [-0.3, 0.3]) add(new THREE.BoxGeometry(0.06, 0.55, 0.62).translate(x, 0.28, 0), M({ color: P.colore2, metal: 0.9, rough: 0.25 }), 'fascia'); break;
    case 'staccionata': for (const x of [-1, 0, 1]) add(new THREE.BoxGeometry(0.1, 1, 0.1).translate(x, 0.5, 0), wood, 'paletto'); for (const y of [0.35, 0.75]) add(new THREE.BoxGeometry(2.1, 0.1, 0.05).translate(0, y, 0.06), wood, 'traversa'); break;
    case 'lampione': add(new THREE.CylinderGeometry(0.05, 0.08, 3.2, 8).translate(0, 1.6, 0), M({ color: '#2a2a30', metal: 0.7 }), 'palo'); add(new THREE.CylinderGeometry(0.12, 0.25, 0.4, 6).translate(0, 3.3, 0), M({ color: '#2a2a30' }), 'cappello'); add(new THREE.SphereGeometry(0.14, 10, 8).translate(0, 3.12, 0), M({ color: '#fff0c0', emissive: '#ffd880', emissiveIntensity: 1 }), 'luce'); break;
    case 'cartello': add(new THREE.BoxGeometry(0.08, 1.4, 0.08).translate(0, 0.7, 0), wood, 'palo'); add(new THREE.BoxGeometry(0.9, 0.45, 0.05).translate(0.1, 1.2, 0.05), wood, 'tavola'); break;
    case 'falò': {
      for (let i = 0; i < 6; i++) { const l = add(new THREE.CylinderGeometry(0.06, 0.07, 0.8, 6), wood, 'legna'); const a = i / 6 * Math.PI * 2; l.position.set(Math.cos(a) * 0.15, 0.25, Math.sin(a) * 0.15); l.rotation.set(Math.sin(a) * 0.7, 0, -Math.cos(a) * 0.7); }
      for (let i = 0; i < 8; i++) { const st = add(new THREE.DodecahedronGeometry(0.1), M({ color: '#7a7670' }), 'pietra'); const a = i / 8 * Math.PI * 2; st.position.set(Math.cos(a) * 0.5, 0.06, Math.sin(a) * 0.5); }
      const fl = [];
      for (let i = 0; i < 3; i++) { const f = add(new THREE.ConeGeometry(0.2 - i * 0.05, 0.6 - i * 0.12, 7).translate(0, 0.3 + i * 0.05, 0), M({ color: ['#e04010', '#ff9020', '#ffe070'][i], emissive: ['#c03000', '#ff8010', '#ffd040'][i], emissiveIntensity: 1 }), 'fiamma'); f.userData.noOutline = true; f.position.y = 0.15; fl.push(f); }
      extra = { anims: ['fermo', 'fiamma'], pose(n, t) { fl.forEach((f, i) => { const k = n === 'fiamma' ? 1 + Math.sin(t * Math.PI * 2 * (2 + i) + i) * 0.15 : 1; f.scale.set(1 / Math.sqrt(k), k, 1 / Math.sqrt(k)); f.rotation.y = t * 6 * (i + 1); }); } };
      break;
    }
    case 'spada': { const g = add(new THREE.BoxGeometry(0.06, 0.9, 0.015).translate(0, 0.65, 0), metal, 'lama'); g.geometry.attributes.position; add(new THREE.ConeGeometry(0.035, 0.12, 4).rotateY(Math.PI / 4).scale(1, 1, 0.3).translate(0, 1.16, 0), metal, 'punta'); add(new THREE.BoxGeometry(0.28, 0.04, 0.05).translate(0, 0.2, 0), M({ color: P.colore2, metal: 0.9, rough: 0.3 }), 'elsa'); add(new THREE.CylinderGeometry(0.025, 0.025, 0.18, 8).translate(0, 0.09, 0), M({ color: '#4a2a18' }), 'impugnatura'); add(new THREE.SphereGeometry(0.04, 8, 6), M({ color: P.colore2, metal: 0.9 }), 'pomolo'); root.rotation.z = 0; break; }
    case 'scudo': { const g = lathe([[0.001, 0.0], [0.3, 0.03], [0.42, 0.06], [0.45, 0.08]], { segments: 28 }).rotateX(-Math.PI / 2).translate(0, 0.5, 0); add(g, M({ color: P.colore }), 'scudo'); const b = add(new THREE.SphereGeometry(0.09, 12, 8).translate(0, 0.5, 0.08), M({ color: P.colore2, metal: 0.9, rough: 0.3 }), 'umbone'); void b; add(new THREE.TorusGeometry(0.44, 0.025, 6, 32).translate(0, 0.5, 0.06), M({ color: P.colore2, metal: 0.9, rough: 0.3 }), 'bordo'); break; }
    case 'pozione': add(lathe([[0.001, 0], [0.12, 0.01], [0.16, 0.1], [0.14, 0.2], [0.05, 0.25], [0.04, 0.33], [0.001, 0.33]], { segments: 16 }), M({ color: P.colore, emissive: P.colore, emissiveIntensity: 0.4, transparent: true, opacity: 0.85 }), 'ampolla'); add(new THREE.CylinderGeometry(0.045, 0.04, 0.06, 8).translate(0, 0.35, 0), M({ color: '#8a5a32' }), 'tappo'); break;
    case 'moneta': { const c0 = add(new THREE.CylinderGeometry(0.12, 0.12, 0.025, 24).rotateX(Math.PI / 2).translate(0, 0.14, 0), M({ color: '#f0c040', metal: 0.9, rough: 0.25 }), 'moneta'); extra = { anims: ['fermo', 'giro'], pose(n, t) { root.rotation.y = n === 'giro' ? t * Math.PI * 2 : 0; void c0; } }; break; }
    case 'cono': add(new THREE.ConeGeometry(0.15, 0.45, 16).translate(0, 0.24, 0), M({ color: '#f06010' }), 'cono'); add(new THREE.CylinderGeometry(0.1, 0.12, 0.06, 16).translate(0, 0.2, 0), white, 'banda'); add(new THREE.BoxGeometry(0.36, 0.03, 0.36).translate(0, 0.015, 0), M({ color: '#f06010' }), 'base'); break;
  }
  root.scale.setScalar(S);
  root.userData.gp = { tipo: 'oggetto', ricetta: P };
  return still(root, extra);
}
function spinPose(ball) {
  return { anims: ['fermo', 'rotola', 'rimbalzo'], pose(n, t) { ball.rotation.set(0, 0, 0); ball.position.y = 0.11; if (n === 'rotola') ball.rotation.x = t * Math.PI * 2; if (n === 'rimbalzo') { ball.position.y = 0.11 + Math.abs(Math.sin(t * Math.PI)) * 0.8; ball.rotation.x = t * Math.PI; } } };
}
