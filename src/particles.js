// GPverse Engine — particelle (fuoco, fumo, scintille, magia, polvere, neve, pioggia, foglie…)
// La simulazione è indipendente dal disegno: si disegna su Canvas 2D (drawParticles) o in
// Three.js (vedi three.js → ParticleLayer). Coordinate: x, y (schermo) oppure x, y, z (mondo).
import { rng, lerp, clamp, TAU } from './core.js';
import { parse } from './color.js';

// ricette pronte. Valori [min, max] = casuale nell'intervallo.
export const PRESETS = {
  fuoco:    { rate: 60, life: [0.5, 1.0], speed: [20, 50], angle: [-1.9, -1.25], size: [10, 18], sizeEnd: 0.2, gravity: -30, drag: 0.6, colors: ['#fff6c0', '#ffc040', '#f06020', '#802010'], additive: true, spread: 6, wobble: 18 },
  fumo:     { rate: 14, life: [1.6, 3.0], speed: [8, 20], angle: [-1.8, -1.35], size: [8, 14], sizeEnd: 3.2, gravity: -12, drag: 0.4, colors: ['#6a6470', '#4a4652', '#3a3640'], alpha: 0.45, additive: false, spread: 4, wobble: 10 },
  scintille:{ burst: 30, life: [0.25, 0.6], speed: [80, 220], angle: [0, TAU], size: [2, 3.5], sizeEnd: 0.3, gravity: 260, drag: 1.5, colors: ['#ffffff', '#ffe080', '#ff9030'], additive: true, stretch: 0.05 },
  magia:    { rate: 40, life: [0.6, 1.4], speed: [10, 40], angle: [0, TAU], size: [3, 7], sizeEnd: 0, gravity: -20, drag: 1, colors: ['#ffffff', '#a0e0ff', '#6080ff', '#8040c0'], additive: true, spread: 14, orbit: 2.5, twinkle: true },
  cosmo:    { rate: 70, life: [0.5, 1.1], speed: [30, 90], angle: [-1.9, -1.25], size: [5, 12], sizeEnd: 0, gravity: -60, drag: 0.8, colors: ['#ffffff', '#ffe890', '#f0b020', '#c06000'], additive: true, spread: 18, wobble: 30 },
  polvere:  { burst: 16, life: [0.6, 1.2], speed: [15, 45], angle: [-3.0, -0.14], size: [5, 10], sizeEnd: 2.2, gravity: 10, drag: 2.2, colors: ['#b8a888', '#9a8a70'], alpha: 0.5, spread: 8 },
  guarigione:{ rate: 25, life: [0.8, 1.5], speed: [15, 35], angle: [-1.7, -1.45], size: [3, 6], sizeEnd: 0, gravity: -25, drag: 0.3, colors: ['#ffffff', '#b0ff90', '#40c060'], additive: true, spread: 16, twinkle: true },
  esplosione:{ burst: 60, life: [0.3, 0.9], speed: [60, 260], angle: [0, TAU], size: [8, 22], sizeEnd: 0.1, gravity: 40, drag: 2.8, colors: ['#ffffff', '#ffe060', '#ff8020', '#a02010', '#402020'], additive: true },
  colpo:    { burst: 12, life: [0.15, 0.35], speed: [60, 160], angle: [0, TAU], size: [2, 4], sizeEnd: 0, gravity: 0, drag: 4, colors: ['#ffffff', '#fff0b0'], additive: true, stretch: 0.04 },
  neve:     { rate: 50, life: [6, 10], speed: [15, 30], angle: [1.4, 1.75], size: [1.5, 3.5], sizeEnd: 1, gravity: 0, drag: 0, colors: ['#ffffff', '#e8f0ff'], alpha: 0.9, area: true, wobble: 14 },
  pioggia:  { rate: 260, life: [0.6, 0.9], speed: [520, 640], angle: [1.75, 1.8], size: [1, 1.4], sizeEnd: 1, gravity: 0, drag: 0, colors: ['#a8c0e0'], alpha: 0.45, area: true, stretch: 0.03 },
  foglie:   { rate: 6, life: [4, 7], speed: [20, 40], angle: [0.3, 0.9], size: [3, 5], sizeEnd: 1, gravity: 8, drag: 0.2, colors: ['#c8a030', '#a06020', '#80a040', '#d07030'], area: true, wobble: 25, spin: 4, shape: 'foglia' },
  lucciole: { rate: 4, life: [3, 6], speed: [3, 10], angle: [0, TAU], size: [2, 3], sizeEnd: 1, gravity: 0, drag: 0.1, colors: ['#e8ff80', '#c0ff60'], additive: true, area: true, wobble: 12, twinkle: true },
  braci:    { rate: 18, life: [1.2, 2.6], speed: [10, 40], angle: [-1.9, -1.2], size: [1.5, 3], sizeEnd: 0.2, gravity: -15, drag: 0.3, colors: ['#ffe080', '#ff8020', '#c03010'], additive: true, spread: 30, wobble: 20, twinkle: true },
};

const pick = (v, r) => Array.isArray(v) ? lerp(v[0], v[1], r()) : v;

export class Emitter {
  constructor(preset, { x = 0, y = 0, z = 0, seed = 1, area = null, scale = 1, max = 2000, ...over } = {}) {
    const P = typeof preset === 'string' ? PRESETS[preset] : preset;
    if (!P) throw new Error('GPverse Engine: particelle sconosciute ' + preset);
    this.p = { ...P, ...over };
    this.x = x; this.y = y; this.z = z;
    this.area = area;         // {x, y, w, h}: per neve/pioggia/foglie su tutto lo schermo
    this.scale = scale;
    this.r = rng(seed);
    this.list = [];
    this.max = max;
    this.acc = 0;
    this.on = true;
    this.cols = this.p.colors.map(c => parse(c));
    if (this.p.burst) this.burst(this.p.burst);
  }
  spawn() {
    const p = this.p, r = this.r, s = this.scale;
    if (this.list.length >= this.max) return;
    const a = pick(p.angle, r), sp = pick(p.speed, r) * s;
    let x = this.x, y = this.y;
    if (this.area && p.area) { x = this.area.x + r() * this.area.w; y = this.area.y + r() * this.area.h * 0.2 - this.area.h * 0.1; }
    else if (p.spread) { x += (r() - 0.5) * p.spread * 2 * s; y += (r() - 0.5) * p.spread * s; }
    this.list.push({
      x, y, z: this.z, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
      life: pick(p.life, r), t: 0, size: pick(p.size, r) * s, seed: r() * 100, rot: r() * TAU,
    });
  }
  burst(n) { for (let i = 0; i < n; i++) this.spawn(); return this; }
  update(dt) {
    const p = this.p;
    if (this.on && p.rate) { this.acc += p.rate * dt; while (this.acc >= 1) { this.acc--; this.spawn(); } }
    const g = (p.gravity || 0) * this.scale, drag = Math.exp(-(p.drag || 0) * dt);
    for (let i = this.list.length - 1; i >= 0; i--) {
      const q = this.list[i];
      q.t += dt;
      if (q.t >= q.life) { this.list.splice(i, 1); continue; }
      q.vy += g * dt; q.vx *= drag; q.vy *= drag;
      if (p.wobble) q.vx += Math.sin(q.t * 3 + q.seed) * p.wobble * this.scale * dt;
      if (p.orbit) { const a = p.orbit * dt; const dx = q.x - this.x, dy = q.y - this.y; q.x = this.x + dx * Math.cos(a) - dy * Math.sin(a); q.y = this.y + dx * Math.sin(a) + dy * Math.cos(a); }
      q.x += q.vx * dt; q.y += q.vy * dt;
      if (p.spin) q.rot += p.spin * dt * (q.seed > 50 ? 1 : -1);
    }
    return this;
  }
  get alive() { return this.on || this.list.length > 0; }
  stop() { this.on = false; return this; }

  // stato visivo di una particella: colore (rgb 0-255), alpha, raggio
  look(q) {
    const p = this.p, k = q.t / q.life;
    const cs = this.cols, ci = k * (cs.length - 1), i = Math.floor(ci), f = ci - i;
    const a = cs[i], b = cs[Math.min(i + 1, cs.length - 1)];
    let alpha = (p.alpha ?? 1) * Math.min(1, k * 8) * (1 - k * k);
    if (p.twinkle) alpha *= 0.55 + 0.45 * Math.sin(q.t * 18 + q.seed);
    const size = q.size * lerp(1, p.sizeEnd ?? 1, k);
    return { r: lerp(a.r, b.r, f), g: lerp(a.g, b.g, f), b: lerp(a.b, b.b, f), a: clamp(alpha), size };
  }
}

// disegno su Canvas 2D
export function drawParticles(ctx, emitter) {
  const p = emitter.p;
  ctx.save();
  if (p.additive) ctx.globalCompositeOperation = 'lighter';
  for (const q of emitter.list) {
    const L = emitter.look(q);
    if (L.a <= 0.01 || L.size <= 0.1) continue;
    const c = `rgba(${L.r | 0},${L.g | 0},${L.b | 0},`;
    if (p.stretch) {
      ctx.strokeStyle = c + L.a + ')'; ctx.lineWidth = L.size; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(q.x - q.vx * p.stretch, q.y - q.vy * p.stretch); ctx.stroke();
    } else if (p.shape === 'foglia') {
      ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(q.rot); ctx.fillStyle = c + L.a + ')';
      ctx.beginPath(); ctx.ellipse(0, 0, L.size, L.size * 0.45, 0, 0, TAU); ctx.fill(); ctx.restore();
    } else if (p.additive) {
      const g = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, L.size);
      g.addColorStop(0, c + L.a + ')'); g.addColorStop(0.4, c + L.a * 0.5 + ')'); g.addColorStop(1, c + '0)');
      ctx.fillStyle = g; ctx.fillRect(q.x - L.size, q.y - L.size, L.size * 2, L.size * 2);
    } else {
      const g = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, L.size);
      g.addColorStop(0, c + L.a + ')'); g.addColorStop(1, c + '0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(q.x, q.y, L.size, 0, TAU); ctx.fill();
    }
  }
  ctx.restore();
}

// gestore di più emettitori (rimuove da solo quelli finiti)
export class ParticleSystem {
  constructor() { this.emitters = []; }
  add(preset, opts) { const e = new Emitter(preset, opts); this.emitters.push(e); return e; }
  update(dt) { for (let i = this.emitters.length - 1; i >= 0; i--) { const e = this.emitters[i].update(dt); if (!e.alive) this.emitters.splice(i, 1); } }
  draw(ctx) { for (const e of this.emitters) drawParticles(ctx, e); }
  get count() { return this.emitters.reduce((s, e) => s + e.list.length, 0); }
}
