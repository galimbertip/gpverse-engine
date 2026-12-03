// GPverse Engine — vetrina delle funzioni
import * as GP from '../src/gpverse-engine.js';
import * as THREE from 'three';

const $ = (s) => document.querySelector(s);
const A = 'assets/';

// ---- versione e storia --------------------------------------------------------------
$('#ver').textContent = GP.VERSION;
$('#ver').onclick = () => {
  $('#histBody').innerHTML = GP.HISTORY.map(h => `<p><b>${h.version}</b> — ${h.title} · ${new Date(h.date).toLocaleDateString('it-IT')}</p><ul>${h.notes.map(n => `<li>${n}</li>`).join('')}</ul>`).join('');
  $('#hist').showModal();
};

// ---- schede ---------------------------------------------------------------------------
const inits = {}, started = {};
let active = 't3d';
for (const b of document.querySelectorAll('#tabs button')) b.onclick = () => show(b.dataset.t);
function show(id) {
  active = id;
  for (const b of document.querySelectorAll('#tabs button')) b.classList.toggle('on', b.dataset.t === id);
  for (const s of document.querySelectorAll('main section')) s.classList.toggle('on', s.id === id);
  if (!started[id]) { started[id] = true; inits[id]?.(); }
  window.dispatchEvent(new Event('resize'));
}

// ---- immagini Arena -----------------------------------------------------------------------
let sizes = {};
const img = {};
async function loadSprites(names) {
  if (!Object.keys(sizes).length) sizes = await (await fetch(A + 'sizes.json')).json();
  await Promise.all(names.filter(n => !img[n]).map(async n => { img[n] = await GP.loadImage(A + n + '.webp'); }));
}
const hiDPI = (c, w, h) => { const r = Math.min(2, devicePixelRatio || 1); c.width = w * r; c.height = h * r; const x = c.getContext('2d'); x.scale(r, r); return x; };
function figure(parent, caption, w, h, cls = '') {
  const f = document.createElement('figure');
  const c = document.createElement('canvas'); if (cls) c.className = cls;
  f.append(c);
  const fc = document.createElement('figcaption'); fc.innerHTML = caption; f.append(fc);
  parent.append(f);
  return { canvas: c, ctx: w ? hiDPI(c, w, h) : c.getContext('2d') };
}

// =====================================================================================
// PITTORE 2D
// =====================================================================================
// pittore "a mano": stessa interfaccia, colore piatto e bordo nero (come disegnavo prima)
function flatPainter(ctx) {
  const st = (p, c) => { ctx.fillStyle = c; ctx.fill(p); ctx.lineWidth = 1.5; ctx.strokeStyle = '#111'; ctx.stroke(p); };
  const api = {
    shadow() { return api; }, glow() { return api; }, spec() { return api; },
    sphere(x, y, rx, c, { ry = rx } = {}) { const p = new Path2D(); p.ellipse(x, y, rx, ry, 0, 0, 7); st(p, c); return api; },
    capsule(x1, y1, x2, y2, r, c) { ctx.save(); ctx.lineCap = 'round'; ctx.lineWidth = r * 2 + 3; ctx.strokeStyle = '#111'; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.lineWidth = r * 2; ctx.strokeStyle = c; ctx.stroke(); ctx.restore(); return api; },
    box(x, y, w, h, c) { const p = new Path2D(); p.rect(x, y, w, h); st(p, c); return api; },
    cylinder(x, y, rx, h, c) { const p = new Path2D(); p.rect(x - rx, y - h, rx * 2, h); st(p, c); return api; },
    poly(pts, c) { const p = new Path2D(); p.moveTo(...pts[0]); for (const q of pts.slice(1)) p.lineTo(...q); p.closePath(); st(p, c); return api; },
  };
  return api;
}
const T = {};
const tx = (n, o) => (T[n] ??= GP.texture(n, { size: 96, ...o }));

function paintScene(ctx, p, w, h, fancy) {
  // sfondo
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, '#a8cce8'); g.addColorStop(0.72, '#e8e4cc'); g.addColorStop(0.72, '#7aa050'); g.addColorStop(1, '#4f7a38');
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  if (fancy) { ctx.save(); ctx.globalAlpha = 0.35; ctx.globalCompositeOperation = 'overlay'; ctx.fillStyle = ctx.createPattern(tx('erba'), 'repeat'); ctx.fillRect(0, h * 0.72, w, h); ctx.restore(); }
  // ombre a terra
  p.shadow(70, 232, 40, 11).shadow(160, 232, 56, 12).shadow(270, 252, 44, 11).shadow(200, 264, 20, 5).shadow(325, 266, 26, 7);
  // torre
  p.cylinder(70, 232, 28, 118, '#a8a49a', { tex: fancy && tx('ciottolato', { scale: 4 }), texStrength: 0.5 });
  p.poly([[34, 116], [106, 116], [70, 52]], '#b04530', { tex: fancy && tx('legno', { planks: 8 }), texStrength: 0.25 });
  p.box(62, 150, 16, 22, '#3a2a40', { depth: 0 });
  p.glow(70, 161, 26, '#ffb040', 0.7);
  // casa
  p.box(116, 176, 88, 56, '#e0d0a8', { depth: 0, tex: fancy && tx('marmo'), texStrength: 0.25 });
  p.poly([[106, 178], [214, 178], [194, 128], [126, 128]], '#8a4a30', { tex: fancy && tx('legno', { planks: 6 }), texStrength: 0.4 });
  p.box(130, 196, 18, 18, '#4a6a9a', { depth: 0 }).box(172, 200, 20, 32, '#6a4228', { depth: 0, tex: fancy && tx('legno') });
  // albero
  p.capsule(270, 252, 268, 190, 8, '#6a4a2a', { r2: 5, tex: fancy && tx('legno', { planks: 1 }), texStrength: 0.5 });
  p.sphere(250, 182, 26, '#4a8a3a', { tex: fancy && tx('erba', { scale: 4 }), texStrength: 0.45 }).sphere(290, 178, 24, '#4a8a3a', { tex: fancy && tx('erba', { scale: 4 }), texStrength: 0.45 }).sphere(270, 154, 30, '#5a9a42', { tex: fancy && tx('erba', { scale: 4 }), texStrength: 0.45 });
  // cavaliere
  p.capsule(194, 262, 195, 238, 5, '#4a4a5a').capsule(207, 262, 206, 238, 5, '#4a4a5a');
  p.poly([[184, 242], [216, 242], [219, 206], [181, 206]], '#2f5fa8', { tex: fancy && tx('terra', { scale: 10 }), texStrength: 0.2 });
  p.capsule(182, 210, 176, 232, 4.5, '#b8bcc4');
  p.poly([[171, 234], [176, 234], [175, 186], [173, 180]], '#d8dce4');
  p.sphere(200, 194, 11, '#d8a07a');
  p.poly([[187, 196], [187, 186], [200, 177], [213, 186], [213, 196], [200, 191]], '#b8bcc4', { smooth: false });
  p.sphere(219, 226, 11, '#c03030', { ry: 14 });
  p.sphere(219, 226, 4, '#e8c050');
  p.spec(204, 184, 4, 0.8);
  // roccia
  p.poly([[302, 266], [306, 248], [318, 240], [336, 244], [348, 262]], '#8b8a85', { smooth: true, tex: fancy && tx('roccia'), texStrength: 0.5 });
}

inits.tpaint = () => {
  const grid = $('#paintGrid'), W = 360, H = 300;
  const figs = [
    figure(grid, '<b>Prima</b> · colore piatto e bordo nero', W, H),
    figure(grid, '<b>Pittore · morbido</b> · luce, ombra propria, luce riflessa, controluce, texture', W, H),
    figure(grid, '<b>Pittore · cel</b> · bande nette stile cartone', W, H),
    figure(grid, '<b>Pittore · pixel art</b> · palette "avventura" 32 colori, dithering, contorno 1px', 0, 0, 'px'),
  ];
  const draw = () => {
    const a = $('#lightA').value * Math.PI / 180, light = [Math.cos(a), Math.sin(a)];
    figs[0].ctx.clearRect(0, 0, W, H); paintScene(figs[0].ctx, flatPainter(figs[0].ctx), W, H, false);
    paintScene(figs[1].ctx, GP.painter(figs[1].ctx, { light, ambient: '#3a4466' }), W, H, true);
    paintScene(figs[2].ctx, GP.painter(figs[2].ctx, { light, style: 'cel', outline: '#2a1a2a', outlineWidth: 2, ambient: '#3a4466' }), W, H, false);
    const big = GP.makeCanvas(W * 2, H * 2), bx = big.getContext('2d'); bx.scale(2, 2);
    paintScene(bx, GP.painter(bx, { light, style: 'cel', outline: null, rim: 0.3 }), W, H, false);
    const px = GP.upscale(GP.pixelate(big, { width: W / 3, height: H / 3, palette: GP.PALETTES.avventura, dither: 0.25, outline: null }), 3);
    figs[3].canvas.width = px.width; figs[3].canvas.height = px.height; figs[3].ctx.drawImage(px, 0, 0);
  };
  $('#lightA').oninput = draw;
  draw();
};

// =====================================================================================
// GRAFICHE ARENA
// =====================================================================================
inits.tarena = async () => {
  const names = ['unit_men_soldier', 'unit_men_hero', 'unit_men_knight', 'unit_men_archer', 'unit_men_villager', 'res_tree_1', 'creature_wolf'];
  await loadSprites(names);
  const grid = $('#arenaGrid'), W = 480, H = 300;
  const bg = (ctx, c1 = '#2a2840', c2 = '#16142a') => { const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, c1); g.addColorStop(1, c2); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); };
  const put = (ctx, im, x, h = 200, y = 270) => GP.drawSprite(ctx, im, x, y, h, {});

  // 1. ricolore
  const f1 = figure(grid, '<b>Ricolore per fazione</b> · lo stesso soldato Arena: Uomini → Elfi, Nani, Ombra', W, H);
  bg(f1.ctx);
  const sold = img.unit_men_soldier;
  [['#2f5fa8', 'Uomini'], ['#2f9a4a', 'Elfi'], ['#d8702a', 'Nani'], ['#7a2a9a', 'Ombra']].forEach(([c, n], i) => {
    const im = i === 0 ? sold : GP.recolor(sold, { from: 218, to: c, range: 40 });
    put(f1.ctx, im, 70 + i * 113, 210);
    f1.ctx.fillStyle = '#cfc8e8'; f1.ctx.font = '13px system-ui'; f1.ctx.textAlign = 'center'; f1.ctx.fillText(n, 70 + i * 113, 290);
  });

  // 2. luce della scena
  const f2 = figure(grid, '<b>Luce della scena</b> · lo stesso eroe all\'alba, a mezzogiorno e di notte', W, H);
  const hero = img.unit_men_hero;
  const looks = [
    { bg: ['#f0a070', '#4a3050'], light: [-1, -0.3], color: '#ffb070', shade: '#3a2050', t: ['#ffd0a0', 0.18] },
    { bg: ['#8ac0e8', '#c8dcc0'], light: [-0.5, -0.9], color: '#fff6e0', shade: '#304070', t: null },
    { bg: ['#0a1030', '#1a2448'], light: [0.8, -0.6], color: '#a8c0ff', shade: '#0a0a30', t: ['#3040a0', 0.45] },
  ];
  looks.forEach((L, i) => {
    const x = i * 160, c = f2.ctx;
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, L.bg[0]); g.addColorStop(1, L.bg[1]); c.fillStyle = g; c.fillRect(x, 0, 160, H);
    let im = GP.relight(hero, { light: L.light, color: L.color, shade: L.shade, strength: 0.85, radius: 8 });
    if (L.t) im = GP.tint(im, L.t[0], L.t[1], 'source-atop');
    put(c, im, x + 80, 220);
  });

  // 3. selezione e ombra
  const f3 = figure(grid, '<b>Contorno di selezione e ombra proiettata</b> · ombra lunga col sole basso', W, H);
  bg(f3.ctx, '#7a9a5a', '#4a6a38');
  const kn = img.unit_men_knight;
  const sh = GP.castShadow(kn, { angle: 1.0, length: 0.9, alpha: 0.4, blur: 3 });
  const hh = 200, sc = hh / kn.height;
  f3.ctx.drawImage(sh, 130 - sh.anchor.x * sc, 270 - sh.anchor.y * sc, sh.width * sc, sh.height * sc);
  f3.ctx.drawImage(GP.outline(kn, '#ffd040', 6), 130 - (kn.width / 2 + 7) * sc, 270 - (kn.height + 7) * sc, (kn.width + 14) * sc, (kn.height + 14) * sc);
  const ar = img.unit_men_archer;
  const sh2 = GP.castShadow(ar, { angle: -0.7, length: 0.5, alpha: 0.4, blur: 3 });
  const sc2 = 200 / ar.height;
  f3.ctx.drawImage(sh2, 360 - sh2.anchor.x * sc2, 270 - sh2.anchor.y * sc2, sh2.width * sc2, sh2.height * sc2);
  f3.ctx.drawImage(GP.outline(ar, '#ff4040', 5), 360 - (ar.width / 2 + 6) * sc2, 270 - (ar.height + 6) * sc2, (ar.width + 12) * sc2, (ar.height + 12) * sc2);

  // 4. in pixel art
  const f4 = figure(grid, '<b>Arena → pixel art</b> · la stessa grafica ridotta a palette con dithering (per Sacro Imperio o i remake)', 0, 0, 'px');
  const src = GP.makeCanvas(480, 300), sx = src.getContext('2d');
  const g4 = sx.createLinearGradient(0, 0, 0, 300); g4.addColorStop(0, '#6a8ac0'); g4.addColorStop(1, '#3a4a30'); sx.fillStyle = g4; sx.fillRect(0, 0, 480, 300);
  put(sx, img.unit_men_soldier, 120); put(sx, hero, 240, 210); put(sx, img.unit_men_villager, 360);
  const px = GP.upscale(GP.pixelate(src, { width: 160, height: 100, palette: GP.PALETTES.avventura, dither: 0.3, outline: null }), 3);
  f4.canvas.width = px.width; f4.canvas.height = px.height; f4.ctx.drawImage(px, 0, 0);

  // animazioni
  const c = $('#cMotion'), ctx = c.getContext('2d');
  const list = [['unit_men_villager', 'respiro'], ['unit_men_soldier', 'camminata'], ['creature_wolf', 'corsa'], ['unit_men_knight', 'attacco'], ['unit_men_archer', 'colpito'], ['unit_men_hero', 'fluttuare'], ['res_tree_1', 'vento']];
  const loop = (t) => {
    if (active === 'tarena') {
      const w = c.clientWidth, h = c.clientHeight, r = Math.min(2, devicePixelRatio);
      if (c.width !== w * r) { c.width = w * r; c.height = h * r; }
      ctx.setTransform(r, 0, 0, r, 0, 0);
      const g = ctx.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#2a3a5a'); g.addColorStop(1, '#3a5a30'); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
      list.forEach(([n, m], i) => {
        GP.drawSprite(ctx, img[n], (i + 0.5) * w / list.length, h - 40, m === 'vento' ? 190 : 160, { motion: m, t: t / 1000, k: m === 'vento' ? 2.5 : 1 });
        ctx.fillStyle = '#e0dcf0'; ctx.font = '13px system-ui'; ctx.textAlign = 'center'; ctx.fillText(m, (i + 0.5) * w / list.length, h - 14);
      });
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
};

// =====================================================================================
// LUCI E PARTICELLE (2D)
// =====================================================================================
inits.tfx = async () => {
  await loadSprites(['unit_men_villager', 'unit_men_soldier', 'unit_men_archer']);
  const c = $('#cfx'), W = 1280, H = 640;
  c.width = W; c.height = H;
  const ctx = c.getContext('2d');
  // sfondo statico disegnato una volta sola
  const bg = GP.makeCanvas(W, H), b = bg.getContext('2d');
  GP.post.sky(b, { top: '#070b22', horizon: '#2a3060', stars: 260, seed: 3 });
  const moon = { x: 1040, y: 110 };
  b.save(); b.globalCompositeOperation = 'lighter';
  const mg = b.createRadialGradient(moon.x, moon.y, 0, moon.x, moon.y, 140); mg.addColorStop(0, 'rgba(220,230,255,.9)'); mg.addColorStop(0.15, 'rgba(200,215,255,.7)'); mg.addColorStop(0.2, 'rgba(160,180,255,.15)'); mg.addColorStop(1, 'rgba(0,0,0,0)');
  b.fillStyle = mg; b.fillRect(moon.x - 140, moon.y - 140, 280, 280); b.restore();
  const p = GP.painter(b, { light: [0.7, -0.7], ambient: '#0a1030', outline: 'selettivo', rim: 0.3 });
  // montagne
  const r = GP.rng(7);
  for (let layer = 0; layer < 2; layer++) {
    const pts = [[0, H]], base = 330 + layer * 60;
    for (let x = 0; x <= W; x += 80) pts.push([x, base - r() * (120 - layer * 40)]);
    pts.push([W, H]);
    p.poly(pts, layer ? '#1a2238' : '#222a48', { bevel: false });
  }
  // terreno
  const gg = b.createLinearGradient(0, 430, 0, H); gg.addColorStop(0, '#24321f'); gg.addColorStop(1, '#141c12');
  b.fillStyle = gg; b.fillRect(0, 430, W, H);
  b.save(); b.globalAlpha = 0.4; b.globalCompositeOperation = 'overlay'; b.fillStyle = b.createPattern(GP.texture('erba', { size: 128 }), 'repeat'); b.fillRect(0, 430, W, H); b.restore();
  GP.scatter(bg, { seed: 4, count: 900, kinds: ['filo', 'filo', 'sasso'], where: (x, y) => y > 440, colors: { filo: ['#2a4a2a', '#3a5a2a', '#1f3a1f'] } });
  // case
  const houses = [[160, 470, 150, 90], [380, 490, 120, 80], [900, 480, 170, 95]];
  for (const [x, y, w, h] of houses) {
    p.shadow(x + w / 2, y + h, w * 0.65, 14, 0.5);
    p.box(x, y, w, h, '#6a5a4a', { depth: 0, tex: GP.texture('legno', { size: 64, planks: 6 }), texStrength: 0.5 });
    p.poly([[x - 12, y + 2], [x + w + 12, y + 2], [x + w - 16, y - 55], [x + 16, y - 55]], '#4a2a24', { tex: GP.texture('legno', { size: 64, planks: 10 }), texStrength: 0.4 });
    p.box(x + w * 0.2, y + h * 0.3, 22, 22, '#ffc860', { depth: 0 });
    p.box(x + w * 0.6, y + h * 0.3, 22, 22, '#ffc860', { depth: 0 });
  }
  // falò
  p.poly([[600, 560], [620, 548], [660, 548], [680, 560], [660, 568], [620, 568]], '#3a2a20');
  for (let i = 0; i < 7; i++) { const a = i / 7 * Math.PI * 2; p.sphere(640 + Math.cos(a) * 44, 560 + Math.sin(a) * 12, 9, '#6a6660', { ry: 6 }); }

  const ps = new GP.ParticleSystem();
  ps.add('fuoco', { x: 640, y: 552, scale: 1.6 });
  ps.add('fumo', { x: 640, y: 500, scale: 1.8 });
  ps.add('braci', { x: 640, y: 540, scale: 1.4 });
  ps.add('fuoco', { x: 222, y: 412, scale: 0.55 });      // camino
  ps.add('fumo', { x: 222, y: 400, scale: 1 });
  ps.add('lucciole', { area: { x: 0, y: 420, w: W, h: 200 } });
  let rain = null;
  $('#rain').onchange = (e) => { if (e.target.checked) rain = ps.add('pioggia', { area: { x: -100, y: -40, w: W + 200, h: 40 } }); else { rain?.stop(); rain = null; } };
  c.onclick = (e) => {
    const R = c.getBoundingClientRect(), x = (e.clientX - R.left) / R.width * W, y = (e.clientY - R.top) / R.height * H;
    ps.add('esplosione', { x, y }); ps.add('scintille', { x, y }); const f = ps.add('fumo', { x, y, scale: 2 }); setTimeout(() => f.stop(), 600);
    flashes.push({ x, y, t: 0 });
  };
  const flashes = [];
  const people = [['unit_men_villager', 560, 600, 'respiro'], ['unit_men_soldier', 730, 610, 'respiro'], ['unit_men_archer', 500, 590, 'respiro']];

  let last = performance.now();
  const loop = (now) => {
    const dt = Math.min(0.05, (now - last) / 1000), t = now / 1000; last = now;
    if (active === 'tfx') {
      ps.update(dt);
      ctx.globalCompositeOperation = 'source-over'; ctx.drawImage(bg, 0, 0);
      for (const [n, x, y, m] of people) GP.drawSprite(ctx, img[n], x, y, 110, { motion: m, t, phase: x });
      ps.draw(ctx);
      const lights = [
        { x: 640, y: 540, r: 360, color: '#ff9030', intensity: 1, flicker: 1 },
        ...houses.flatMap(([x, y, w, h]) => [{ x: x + w * 0.2 + 11, y: y + h * 0.3 + 11, r: 110, color: '#ffb050', intensity: 0.8 }, { x: x + w * 0.6 + 11, y: y + h * 0.3 + 11, r: 110, color: '#ffb050', intensity: 0.8 }]),
        { x: moon.x, y: moon.y, r: 240, intensity: 0.7 },
      ];
      for (let i = flashes.length - 1; i >= 0; i--) { const f = flashes[i]; f.t += dt; if (f.t > 0.6) { flashes.splice(i, 1); continue; } lights.push({ x: f.x, y: f.y, r: 500 * (1 - f.t / 0.6), color: '#ffd080', intensity: 1 }); }
      GP.post.lighting(ctx, { ambient: '#060a24', darkness: 0.62, lights, t });
      GP.post.lightRays(ctx, { x: moon.x, y: moon.y, angle: 2.3, spread: 0.7, count: 6, length: 900, color: '#a8b8ff', alpha: 0.05, t });
      GP.post.fog(ctx, { color: '#5a6a9a', amount: 0.25, from: 0.6, to: 1, t });
      GP.post.bloom(ctx, { threshold: 0.6, strength: 0.7, radius: 18 });
      GP.post.vignette(ctx, { strength: 0.55 });
      if ($('#crtOn').checked) GP.post.crt(ctx, { scanlines: 0.2, aberration: 1.5 });
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
};

// =====================================================================================
// TEXTURE
// =====================================================================================
inits.ttex = () => {
  const grid = $('#texGrid');
  for (const name of Object.keys(GP.TEXTURES)) {
    const f = figure(grid, `<b>${name}</b> · ripetuta 2×2 per mostrare che non ha cuciture`, 0, 0);
    const t = GP.texture(name, { size: 192 });
    f.canvas.width = 384; f.canvas.height = 200;
    f.ctx.fillStyle = f.ctx.createPattern(t, 'repeat'); f.ctx.fillRect(0, 0, 384, 200);
  }
  const c = $('#cSplat'), W = 1100, H = 420; c.width = W; c.height = H;
  const n = GP.noise2D(21);
  const lake = (x, y) => Math.hypot((x - 250) / 1.6, y - 230) / 150;
  const path = (x, y) => Math.abs(y - (200 + Math.sin(x / 120) * 60));
  const L = [
    { tex: GP.texture('erba', { size: 256 }), weight: () => 0.5 },
    { tex: GP.texture('terra', { size: 256 }), weight: (x, y) => GP.smoothstep(48, 20, path(x, y)) * (x > 420 ? 1 : 0) + n.fbm(x / 90, y / 90) * 0.35 },
    { tex: GP.texture('ciottolato', { size: 256 }), weight: (x, y) => GP.smoothstep(170, 140, Math.hypot(x - 900, y - 220)) },
    { tex: GP.texture('sabbia', { size: 256 }), weight: (x, y) => GP.smoothstep(1.3, 1.05, lake(x, y)) },
    { tex: GP.texture('acqua', { size: 256 }), weight: (x, y) => GP.smoothstep(1.0, 0.92, lake(x, y)) * 2 },
  ];
  const ground = GP.splat(W, H, L, { seed: 5, edgeNoise: 0.18, tileSize: 160 });
  GP.scatter(ground, { seed: 8, count: 1600, where: (x, y) => lake(x, y) > 1.35 && path(x, y) > 40 && Math.hypot(x - 900, y - 220) > 175, scale: 1.4 });
  c.getContext('2d').drawImage(ground, 0, 0);
};

// =====================================================================================
// 3D — OMBRA & CORONA
// =====================================================================================
inits.t3d = async () => {
  const hud = $('#hud3d'); hud.textContent = 'Preparo terreno, texture e sprite…';
  const names = ['bld_men_tc', 'bld_men_house', 'bld_men_barracks', 'bld_men_farm', 'res_tree_1', 'res_tree_2', 'res_tree_3', 'res_bush', 'res_stone', 'res_gold', 'obj_ruins',
    'unit_men_villager', 'unit_men_soldier', 'unit_men_archer', 'unit_men_knight', 'unit_men_hero', 'unit_shadow_knight', 'unit_elves_archer', 'unit_dwarves_soldier', 'creature_dragon', 'creature_wolf'];
  await loadSprites(names);
  await new Promise(r => setTimeout(r, 20));
  const G3 = GP.gp3d(THREE);
  const canvas = $('#c3d');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const S = 48;                                   // mappa 48×48
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 400);
  const cam = { x: 22, z: 26, zoom: 22, pitch: 0.72 };

  const atmo = new G3.Atmosphere(scene, { hour: 10, sky: false, fogNear: 85, fogFar: 190 });

  // --- terreno a strati: erba, terra battuta attorno al villaggio, sentiero, sabbia e lago
  const n = GP.noise2D(12), PX = 768, k = PX / S;
  const lakeC = { x: 33, z: 33, r: 6.5 };
  const lake = (x, z) => Math.hypot((x - lakeC.x) / 1.25, z - lakeC.z) / lakeC.r;
  const village = (x, z) => Math.hypot(x - 20, z - 22) / 10;
  const road = (x, z) => Math.abs(z - (24 + Math.sin(x / 6) * 3));
  const groundTex = GP.splat(PX, PX, [
    { tex: GP.texture('erba', { size: 256, seed: 3 }), weight: () => 0.5 },
    { tex: GP.texture('erba', { size: 256, seed: 9, base: '#7a9a40', dark: '#4a6a2a', light: '#b8c86a' }), weight: (x, y) => GP.smoothstep(0.5, 0.75, n.fbm(x / 120, y / 120)) },
    { tex: GP.texture('terra', { size: 256 }), weight: (x, y) => GP.smoothstep(1.1, 0.7, village(x / k, y / k)) * 0.9 + GP.smoothstep(1.6, 0.9, road(x / k, y / k)) },
    { tex: GP.texture('sabbia', { size: 256 }), weight: (x, y) => GP.smoothstep(1.35, 1.1, lake(x / k, y / k)) },
    { tex: GP.texture('roccia', { size: 256 }), weight: (x, y) => GP.smoothstep(0.66, 0.76, n.fbm(x / 70 + 50, y / 70)) * 0.9 },
  ], { seed: 4, edgeNoise: 0.2, tileSize: 96 });
  GP.scatter(groundTex, { seed: 5, count: 5000, where: (x, y) => lake(x / k, y / k) > 1.4 && village(x / k, y / k) > 1.05 && road(x / k, y / k) > 1.8, scale: 0.8 });
  const terrain = G3.terrain({ size: S, segments: 1, texture: groundTex });
  terrain.position.set(S / 2, 0, S / 2);
  scene.add(terrain);
  // bordo: terre oltre la mappa
  const wild = G3.terrain({ size: 260, texture: GP.texture('erba', { size: 256, seed: 7, base: '#4a6a34', dark: '#2a4020' }), repeat: 40 });
  wild.position.set(S / 2, -0.02, S / 2); scene.add(wild);

  // --- lago con riva schiumosa
  const mask = GP.makeCanvas(128, 128), mx = mask.getContext('2d');
  for (let y = 0; y < 128; y++) for (let x = 0; x < 128; x++) {
    const wx = lakeC.x - lakeC.r * 1.25 * 1.2 + x / 128 * lakeC.r * 2.5 * 1.2, wz = lakeC.z - lakeC.r * 1.2 + (y / 128) * lakeC.r * 2.4;
    const v = GP.smoothstep(0.7, 1.0, lake(wx, wz)); mx.fillStyle = `rgb(${v * 255 | 0},0,0)`; mx.fillRect(x, y, 1, 1);
  }
  const maskTex = new THREE.CanvasTexture(mask);
  const lakeMesh = G3.water({ width: lakeC.r * 2.5 * 1.2, depth: lakeC.r * 2.4, shoreMask: maskTex });
  lakeMesh.position.set(lakeC.x, 0.03, lakeC.z);
  scene.add(lakeMesh);

  // --- sprite Arena
  const texs = {};
  const tex = (nm) => {
    if (!texs[nm]) { const t = new THREE.Texture(img[nm]); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; t.needsUpdate = true; texs[nm] = t; }
    return texs[nm];
  };
  const mats = {};
  const mat = (nm, wind = 0) => {
    const key = nm + wind;
    if (!mats[key]) { mats[key] = new THREE.SpriteMaterial({ map: tex(nm), transparent: true, alphaTest: 0.08, depthWrite: false, fog: true }); if (wind) G3.windify(mats[key], { strength: wind }); }
    return mats[key];
  };
  const things = [];
  const r = GP.rng(42);
  function put(nm, x, z, { height, width, wind = 0, motion = null, walk = null, fly = 0 } = {}) {
    const [iw, ih] = sizes[nm];
    const h = height ?? width * ih / iw, w = width ?? h * iw / ih;
    const s = new THREE.Sprite(mat(nm, wind));
    s.center.set(0.5, 0); s.scale.set(w, h, 1); s.position.set(x, 0, z);
    s.userData.size = { w, h };
    scene.add(s);
    const th = { s, x, z, w, motion, walk, fly, phase: r() * 10, home: { x, z } };
    things.push(th);
    return th;
  }
  // villaggio degli Uomini
  put('bld_men_tc', 20, 21, { width: 6 });
  put('bld_men_house', 14, 17, { width: 3.4 }); put('bld_men_house', 26, 16.5, { width: 3.4 });
  put('bld_men_barracks', 27, 26, { width: 4.6 });
  put('bld_men_farm', 12, 27, { width: 4.4 }); put('bld_men_farm', 15.5, 31, { width: 4.4 });
  put('obj_ruins', 40, 12, { width: 4.5 });
  // foreste
  for (let i = 0; i < 140; i++) {
    const x = r() * S, z = r() * S;
    if (village(x, z) < 1.5 || lake(x, z) < 1.25 || road(x, z) < 2.5 || Math.hypot(x - 40, z - 12) < 4) continue;
    const dens = n.fbm(x / 9 + 3, z / 9);
    if (dens < 0.47) continue;
    const t = r.pick(['res_tree_1', 'res_tree_2', 'res_tree_3']);
    put(t, x, z, { height: 2.0 + r() * 0.9, wind: 0.06 });
    if (r() < 0.25) put('res_bush', x + 0.8, z + 0.5, { width: 0.9, wind: 0.05 });
  }
  put('res_stone', 6, 10, { width: 1.3 }); put('res_stone', 7.2, 11, { width: 1.1 }); put('res_gold', 36, 21, { width: 1.3 }); put('res_gold', 37.3, 22, { width: 1.1 });
  // unità
  const unit = (nm, x, z, motion = 'respiro', walk = null) => put(nm, x, z, { height: 1.15, motion, walk });
  unit('unit_men_villager', 17, 24, 'camminata', { dx: 6, dz: 0, speed: 0.12 });
  unit('unit_men_villager', 22, 28, 'camminata', { dx: 0, dz: 5, speed: 0.1 });
  unit('unit_men_villager', 35, 20.5, 'attacco');
  unit('unit_men_villager', 8, 11.5, 'attacco');
  for (let i = 0; i < 5; i++) unit('unit_men_soldier', 29 + (i % 3) * 0.9, 29 + Math.floor(i / 3) * 0.9);
  unit('unit_men_archer', 31.5, 28.5); unit('unit_men_archer', 32.3, 29.4);
  unit('unit_men_knight', 24, 31);
  const hero = put('unit_men_hero', 21.5, 25.5, { height: 1.35, motion: 'respiro' });
  unit('unit_elves_archer', 34, 40); unit('unit_dwarves_soldier', 9, 36);
  unit('unit_shadow_knight', 41, 13, 'attacco'); unit('unit_shadow_knight', 42.5, 14);
  put('creature_wolf', 38, 15, { height: 1.0, motion: 'corsa', walk: { dx: 4, dz: 2, speed: 0.18 } });
  const dragon = put('creature_dragon', 12, 8, { height: 3.2, motion: 'volo', fly: 1 });

  const shadows = new G3.ShadowLayer(scene);
  const fx = new G3.ParticleLayer(scene, { unit: 0.016 });
  const fires = [{ x: 18.5, z: 25.5 }, { x: 25, z: 23.5 }];
  const fireLights = [];
  for (const f of fires) {
    fx.add('fuoco', { x: f.x, y: 0.1, z: f.z }, { scale: 0.9 });
    fx.add('fumo', { x: f.x, y: 0.6, z: f.z }, { scale: 1.2 });
    fx.add('braci', { x: f.x, y: 0.2, z: f.z }, { scale: 0.8 });
    const L = new THREE.PointLight(0xff9040, 0, 9, 1.6); L.position.set(f.x, 1, f.z + 0.5); scene.add(L); fireLights.push(L);
  }
  fx.add('fumo', { x: 14.6, y: 2.9, z: 17 }, { scale: 0.8 });           // camino
  const aura = fx.add('magia', { x: hero.x, y: 0.6, z: hero.z }, { scale: 0.7 });
  fx.add('lucciole', { x: 30, y: 0.4, z: 36 }, { area: { x: -400, y: 0, w: 800, h: 40 }, scale: 1 });

  const post = new G3.PostFX(renderer, { bloom: 0.5, threshold: 0.75, vignette: 0.4 });
  const flash = new THREE.PointLight(0xc0d0ff, 0, 18, 1.2); scene.add(flash);

  // --- comandi
  const hourIn = $('#hour'), hourLbl = $('#hourLbl');
  const fmt = (h) => `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor(h % 1 * 60)).padStart(2, '0')}`;
  hourIn.oninput = () => { atmo.hour = +hourIn.value; };
  $('#cycle').onchange = (e) => { atmo.dayLength = e.target.checked ? 60 : 0; };
  $('#boom').onclick = () => {
    const tx2 = 41.5, tz2 = 13.5;
    fx.add('esplosione', { x: tx2, y: 0.3, z: tz2 }, { scale: 0.8 }); fx.add('scintille', { x: tx2, y: 0.4, z: tz2 });
    const sm = fx.add('fumo', { x: tx2, y: 0.4, z: tz2 }, { scale: 1.5 }); setTimeout(() => sm.stop(), 700);
    flash.position.set(tx2, 3, tz2); flash.intensity = 60;
  };
  let drag = null;
  canvas.onpointerdown = (e) => { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); };
  canvas.onpointermove = (e) => { if (!drag) return; const s = cam.zoom / canvas.clientHeight; cam.x -= (e.clientX - drag.x) * s; cam.z -= (e.clientY - drag.y) * s / Math.sin(cam.pitch); drag = { x: e.clientX, y: e.clientY }; };
  canvas.onpointerup = () => { drag = null; };
  canvas.onwheel = (e) => { e.preventDefault(); cam.zoom = Math.max(8, Math.min(40, cam.zoom * (1 + Math.sign(e.deltaY) * 0.1))); };

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w) return;
    renderer.setSize(w, h, false); post.setSize(w, h);
  }
  window.addEventListener('resize', resize); resize();

  let last = performance.now(), frames = 0, fpsT = 0, fps = 0;
  const loop = (now) => {
    requestAnimationFrame(loop);
    if (active !== 't3d') { last = now; return; }
    const dt = Math.min(0.05, (now - last) / 1000), t = now / 1000; last = now;
    frames++; fpsT += dt; if (fpsT > 0.5) { fps = Math.round(frames / fpsT); frames = 0; fpsT = 0; }
    G3.tick(dt);
    // camera "isometrica" come in O&C
    cam.x = GP.clamp(cam.x, 0, S); cam.z = GP.clamp(cam.z, 0, S);
    const a = canvas.clientWidth / canvas.clientHeight;
    Object.assign(camera, { left: -cam.zoom * a / 2, right: cam.zoom * a / 2, top: cam.zoom / 2, bottom: -cam.zoom / 2 });
    camera.updateProjectionMatrix();
    camera.position.set(cam.x, Math.sin(cam.pitch) * 80, cam.z + Math.cos(cam.pitch) * 80);
    camera.lookAt(cam.x, 0, cam.z);
    // giorno/notte
    atmo.update(dt, new THREE.Vector3(cam.x, 0, cam.z));
    if (atmo.dayLength) hourIn.value = atmo.hour;
    hourLbl.textContent = fmt(atmo.hour);
    scene.background = new THREE.Color(atmo.state.fog);
    for (const m of Object.values(mats)) m.color.copy(atmo.tint);
    lakeMesh.material.uniforms.uTint.value.copy(atmo.tint).lerp(new THREE.Color(1, 1, 1), 0.3);
    const nightK = atmo.isNight ? 1 : GP.smoothstep(16.5, 19, atmo.hour) + GP.smoothstep(7.5, 5.5, atmo.hour);
    fireLights.forEach((L, i) => { L.intensity = (4 + nightK * 22) * (1 + Math.sin(t * 13 + i) * 0.08 + Math.sin(t * 31 + i * 3) * 0.05); });
    flash.intensity *= Math.exp(-dt * 7);
    // movimento delle unità
    const items = [];
    for (const th of things) {
      if (th.walk) {
        const u = (Math.sin(t * th.walk.speed * Math.PI * 2 + th.phase) + 1) / 2;
        const nx = th.home.x + th.walk.dx * u, nz = th.home.z + th.walk.dz * u;
        th.x = nx; th.z = nz;
      }
      if (th.fly) { th.x = 22 + Math.cos(t * 0.15) * 16; th.z = 22 + Math.sin(t * 0.15) * 12; }
      let lift = 0;
      if (th.motion) lift = G3.animateSprite(th.s, th.motion, t, { phase: th.phase }) || 0;
      if (th.fly) lift += 4;
      th.s.position.set(th.x, lift, th.z);
      items.push({ x: th.x, z: th.z, w: th.w * (th.fly ? 0.7 : 1), lift });
    }
    aura.origin.set(hero.x, 0.5, hero.z);
    shadows.mesh.visible = $('#shOn').checked;
    if (shadows.mesh.visible) shadows.update(items, atmo);
    fx.update(dt, renderer);
    if ($('#fxOn').checked) post.render(scene, camera); else { renderer.setRenderTarget(null); renderer.render(scene, camera); }
    hud.textContent = `${fmt(atmo.hour)} · ${atmo.isNight ? 'notte' : 'giorno'} · ${things.length} sprite · ${fps} fps`;
  };
  requestAnimationFrame(loop);
};

// avvio: scheda richiesta via #hash o la prima
show(location.hash.slice(1) || 't3d');
