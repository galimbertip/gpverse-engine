// GPverse Engine · Forge — PERSONAGGIO UMANO parametrico
// Dalla ricetta (altezza, corporatura, pelle, capelli, abito…) costruisce un modello 3D con
// scheletro: radice → bacino → busto → collo → testa, spalle → braccia → mani, anche → gambe → piedi.
import { THREE } from './ref.js';
import { material, canvasTex } from './style.js';
import { limb, blob, cap, lathe, displace, mesh, joint } from './shapes.js';
import { canvas, cloth, number, face } from './paint-parts.js';
import { rng, noise2D, clamp } from '../core.js';
import { mix, darken, lighten } from '../color.js';

// ---- schema della ricetta (l'Atelier costruisce i cursori da qui) ------------------------
export const SCHEMA = {
  sesso:     { tipo: 'scelta', valori: ['uomo', 'donna'], def: 'uomo', gruppo: 'Corpo' },
  altezza:   { tipo: 'numero', min: 1.45, max: 2.10, passo: 0.01, def: 1.80, unita: 'm', gruppo: 'Corpo' },
  corporatura:{ tipo: 'numero', min: 0, max: 1, passo: 0.01, def: 0.45, etichette: ['magro', 'robusto'], gruppo: 'Corpo' },
  muscoli:   { tipo: 'numero', min: 0, max: 1, passo: 0.01, def: 0.5, gruppo: 'Corpo' },
  eta:       { tipo: 'numero', min: 14, max: 85, passo: 1, def: 27, unita: 'anni', gruppo: 'Corpo' },
  testa:     { tipo: 'numero', min: 0.85, max: 1.4, passo: 0.01, def: 1, etichette: ['realistica', 'cartoon'], gruppo: 'Corpo' },
  pelle:     { tipo: 'colore', def: '#d9a27c', suggeriti: ['#f3d2bd', '#e8b896', '#d9a27c', '#c08a62', '#9a6844', '#6e4a32', '#4a3022'], gruppo: 'Volto' },
  occhi:     { tipo: 'colore', def: '#5a3a24', suggeriti: ['#5a3a24', '#2a1a10', '#3a6a9a', '#4a7a4a', '#7a8a9a'], gruppo: 'Volto' },
  espressione:{ tipo: 'scelta', valori: ['neutra', 'sorriso', 'grinta', 'urlo'], def: 'neutra', gruppo: 'Volto' },
  capelli:   { tipo: 'scelta', valori: ['corti', 'rasati', 'mossi', 'ricci', 'afro', 'lunghi', 'coda', 'cresta', 'calvo'], def: 'corti', gruppo: 'Capelli' },
  coloreCapelli:{ tipo: 'colore', def: '#2a1c14', suggeriti: ['#0e0a08', '#2a1c14', '#5a3a20', '#a06a30', '#d8b060', '#b04a20', '#c8c4c0', '#f0f0f0'], gruppo: 'Capelli' },
  barba:     { tipo: 'scelta', valori: ['nessuna', 'corta', 'pizzetto', 'folta', 'baffi'], def: 'nessuna', gruppo: 'Capelli' },
  abito:     { tipo: 'scelta', valori: ['calcio', 'casual', 'tuta', 'pilota', 'armatura', 'tunica'], def: 'calcio', gruppo: 'Abito' },
  colore1:   { tipo: 'colore', def: '#1e4aa8', gruppo: 'Abito' },
  colore2:   { tipo: 'colore', def: '#f4f4f4', gruppo: 'Abito' },
  motivo:    { tipo: 'scelta', valori: ['tinta unita', 'strisce', 'cerchi', 'metà', 'diagonale', 'bordi', 'mimetico'], def: 'tinta unita', gruppo: 'Abito' },
  pantaloni: { tipo: 'colore', def: '#f4f4f4', gruppo: 'Abito' },
  calzettoni:{ tipo: 'colore', def: '#1e4aa8', gruppo: 'Abito' },
  scarpe:    { tipo: 'colore', def: '#1a1a1a', gruppo: 'Abito' },
  numero:    { tipo: 'numero', min: 0, max: 99, passo: 1, def: 10, gruppo: 'Abito' },
  maniche:   { tipo: 'scelta', valori: ['corte', 'lunghe'], def: 'corte', gruppo: 'Abito' },
  guanti:    { tipo: 'scelta', valori: ['no', 'sì'], def: 'no', gruppo: 'Abito' },
};

export const ANIMS = ['fermo', 'camminata', 'corsa', 'tiro', 'esultanza', 'salto', 'attacco', 'saluto', 'parata'];

export function buildHuman(rcp, style = 'cartone') {
  const P = { ...Object.fromEntries(Object.entries(SCHEMA).map(([k, v]) => [k, v.def])), ...rcp };
  const r = rng(P.seed ?? 1), H = P.altezza, donna = P.sesso === 'donna';
  const b = P.corporatura, mu = P.muscoli, old = clamp((P.eta - 45) / 35);
  const wide = 0.86 + b * 0.38, musc = 0.9 + mu * 0.25;
  const M = (o) => material(style, o);

  // ---- proporzioni (frazioni dell'altezza) ----
  const head = P.testa;
  const hr = H * 0.064 * head;                      // raggio testa
  const ankleH = H * 0.045, shinL = H * 0.215, thighL = H * 0.245;
  const hipY = ankleH + shinL + thighL;
  const pelvisH = H * 0.13, chestH = H * 0.2;
  const shW = H * (donna ? 0.098 : 0.112) * (0.9 + b * 0.15) * (0.92 + mu * 0.14);
  const hipW = H * (donna ? 0.088 : 0.078) * wide;
  const uaL = H * 0.165, faL = H * 0.148;
  const pal = { pelle: P.pelle, c1: P.colore1, c2: P.colore2 };
  const hairCol = old > 0.4 ? mix(P.coloreCapelli, '#c8c4c0', clamp((old - 0.4) * 1.6)) : P.coloreCapelli;

  // ---- abito: che colore ha ogni segmento, dall'alto in basso ----
  const A = P.abito;
  const shirt = { base: P.colore1, second: P.colore2, pattern: P.motivo, seed: P.seed };
  const plain = (c) => ({ base: c, second: c, pattern: 'tinta unita' });
  const skinC = plain(P.pelle);
  let legTop = plain(P.pantaloni), legLow = plain(P.pantaloni), shin = skinC, sock = plain(P.calzettoni), shoe = P.scarpe;
  let sleeve = P.maniche === 'lunghe' ? 1 : 0.55, shortsLen = 0.42;
  if (A === 'calcio') { shin = sock; legLow = skinC; }
  if (A === 'casual') { legTop = legLow = { base: P.pantaloni, second: P.pantaloni, pattern: 'jeans' }; shin = legTop; shortsLen = 1; }
  if (A === 'tuta') { legTop = legLow = { base: P.colore1, second: P.colore2, pattern: 'bordi' }; shin = legTop; sleeve = 1; shortsLen = 1; }
  if (A === 'pilota') { legTop = legLow = shin = { base: P.colore1, second: P.colore2, pattern: P.motivo === 'tinta unita' ? 'bordi' : P.motivo }; sleeve = 1; shortsLen = 1; }
  if (A === 'tunica') { legTop = legLow = shin = plain(P.pantaloni); sleeve = P.maniche === 'lunghe' ? 1 : 0.4; shortsLen = 1; }
  if (A === 'armatura') { legTop = legLow = plain(darken(P.colore2, 0.35)); shin = plain(P.colore1); sleeve = 0.35; shortsLen = 1; }
  const gloves = P.guanti === 'sì' || A === 'pilota' || A === 'armatura';
  const metal = A === 'armatura';

  // segmento dipinto: bande [frazione, stoffa] dall'alto (0) al basso (1)
  function segMat(bands, opts = {}) {
    const [cv, c] = canvas(256, 128);
    for (const [from, to, st] of bands) cloth(c, 0, from * 128, 256, (to - from) * 128 + 1, st);
    if (opts.paint) opts.paint(c);
    return M({ color: '#ffffff', map: canvasTex(cv), metal: opts.metal ? 0.75 : 0, rough: opts.metal ? 0.32 : 0.8 });
  }

  // ---- scheletro ----
  const root = joint('radice');
  const hips = joint('bacino', 0, hipY, 0); root.add(hips);
  const spine = joint('busto', 0, pelvisH * 0.75, 0); hips.add(spine);
  const neck = joint('collo', 0, chestH * 0.92, 0); spine.add(neck);
  const headJ = joint('testa', 0, H * 0.045, 0); neck.add(headJ);
  const rig = { radice: root, bacino: hips, busto: spine, collo: neck, testa: headJ };

  // ---- bacino e busto ----
  const pelvisProf = [[0.001, -pelvisH * 0.35], [hipW * 0.75, -pelvisH * 0.3], [hipW * 1.0, -pelvisH * 0.05], [hipW * 1.02, pelvisH * 0.25], [hipW * (donna ? 0.84 : 0.92) * (0.96 + b * 0.1), pelvisH * 0.65], [hipW * 0.9 * (donna ? 0.86 : 0.96) * (0.95 + b * 0.12), pelvisH * 0.95]];
  const pelvisBands = A === 'calcio' ? [[0, 0.32, shirt], [0.32, 1, legTop]] : A === 'tunica' || A === 'pilota' || A === 'tuta' ? [[0, 1, A === 'tunica' ? shirt : legTop]] : [[0, 0.3, shirt], [0.3, 1, legTop]];
  hips.add(mesh(lathe(pelvisProf, { scaleZ: 0.66 }), segMat(pelvisBands), 'bacino'));

  const w0 = hipW * 0.92 * (donna ? 0.86 : 0.96) * (0.95 + b * 0.12);
  const chestW = shW * 0.86 * (1 + b * 0.06);
  const chestProf = [[w0, -chestH * 0.05], [w0 * (0.98 + b * 0.08), chestH * 0.2], [chestW * (donna ? 1.02 : 1.0), chestH * 0.55], [chestW * 1.02, chestH * 0.72], [shW * 0.88, chestH * 0.86], [shW * 0.55, chestH * 0.98], [H * 0.032, chestH * 1.02], [0.001, chestH * 1.03]];
  const chestMat = segMat([[0, 1, metal ? plain(P.colore1) : shirt]], {
    metal,
    paint: (c) => {
      if (A === 'calcio' && P.numero) { number(c, P.numero, 128, 62, 62, P.colore2 === P.colore1 ? '#ffffff' : P.colore2, darken(P.colore1, 0.4)); number(c, P.numero, 34, 48, 16, P.colore2, darken(P.colore1, 0.4)); }
      if (A === 'calcio' || A === 'tuta') { c.fillStyle = P.colore2; c.fillRect(0, 0, 256, 6); }       // colletto
      if (A === 'pilota') { c.fillStyle = P.colore2; c.fillRect(0, 50, 22, 6); c.fillRect(234, 50, 22, 6); c.fillStyle = '#e8e0c0'; c.fillRect(22, 34, 16, 10); }
      if (A === 'armatura') { c.strokeStyle = darken(P.colore1, 0.35); c.lineWidth = 3; for (let i = 0; i < 3; i++) { c.beginPath(); c.moveTo(0, 70 + i * 16); c.lineTo(256, 70 + i * 16); c.stroke(); } c.fillStyle = P.colore2; c.beginPath(); c.arc(0, 40, 12, 0, 7); c.arc(256, 40, 12, 0, 7); c.fill(); }
      if (A === 'tunica') { c.fillStyle = P.colore2; c.fillRect(0, 96, 256, 10); }
    },
  });
  spine.add(mesh(lathe(chestProf, { scaleZ: donna ? 0.66 : 0.62 }), chestMat, 'torace'));

  // collo
  neck.add(mesh(limb(H * 0.06, H * 0.03 * (0.9 + mu * 0.2), H * 0.034 * (0.9 + mu * 0.2), { bulge: 0 }).rotateX(Math.PI).translate(0, -H * 0.02, 0), segMat([[0, 1, A === 'pilota' || A === 'tuta' ? plain(P.colore1) : skinC]]), 'collo'));

  // ---- testa e volto ----
  const headGeo = displace(blob(hr * 0.9, hr * 1.1, hr * 0.98, 40), (v) => { if (v.y < 0) { const k = 1 - Math.min(0.24, (-v.y / hr) * 0.22); v.x *= k; v.z *= 1 - (1 - k) * 0.3; } });
  const faceMat = M({ color: '#ffffff', map: canvasTex(face({ pelle: P.pelle, occhi: P.occhi, capelli: hairCol, sesso: P.sesso, eta: P.eta, espressione: P.espressione, barba: P.barba })) });
  const headM = mesh(headGeo, faceMat, 'testa'); headM.position.y = hr * 1.05; headJ.add(headM);
  const skinM = M({ color: P.pelle });
  const nose = mesh(blob(hr * 0.13, hr * 0.2, hr * 0.15), skinM, 'naso'); nose.position.set(0, hr * 0.92, hr * 0.94); nose.rotation.x = -0.25; headJ.add(nose);
  for (const s of [-1, 1]) { const e = mesh(blob(hr * 0.1, hr * 0.2, hr * 0.13), skinM, 'orecchio'); e.position.set(s * hr * 0.86, hr * 1.05, -hr * 0.02); headJ.add(e); }

  // ---- capelli ----
  const hairM = M({ color: hairCol, rough: 0.9 });
  const n = noise2D((P.seed ?? 1) + 7);
  const hairShell = (k = 1.06, len = 0.47, tilt = -0.5, rough = 0) => {
    const g = cap(hr, { thetaLength: Math.PI * len, seg: 32 });
    g.scale(0.9 * k, 1.1 * k, 0.98 * k);
    if (rough) displace(g, (v) => { const d = 1 + (n(v.x * 30 / H, v.z * 30 / H + v.y * 20 / H) - 0.5) * rough; v.multiplyScalar(d); });
    const m = mesh(g, hairM, 'capelli'); m.position.y = hr * 1.05; m.rotation.x = tilt;
    headJ.add(m); return m;
  };
  const hs = P.capelli;
  if (hs === 'corti') hairShell(1.07, 0.47, -0.5, 0.06);
  if (hs === 'rasati') hairShell(1.02, 0.48, -0.5, 0);
  if (hs === 'mossi') { hairShell(1.1, 0.5, -0.48, 0.2); }
  if (hs === 'cresta') { hairShell(1.015, 0.48, -0.5, 0); for (let i = 0; i < 7; i++) { const a = -0.9 + i * 0.32; const c = mesh(new THREE.ConeGeometry(hr * 0.13, hr * 0.5, 6), hairM, 'cresta'); c.position.set(0, hr * 1.05 + Math.cos(a) * hr * 1.08, Math.sin(a) * hr * 1.0); c.rotation.x = a; headJ.add(c); } }
  if (hs === 'ricci' || hs === 'afro') {
    hairShell(1.03, 0.48, -0.5, 0);
    const big = hs === 'afro' ? 1.45 : 1.12, cnt = hs === 'afro' ? 150 : 90, rr = hr * (hs === 'afro' ? 0.3 : 0.2);
    const g = new THREE.IcosahedronGeometry(rr, 1);
    for (let i = 0; i < cnt; i++) {
      const th = Math.acos(1 - r() * (hs === 'afro' ? 1.15 : 1.05)), ph = r() * Math.PI * 2;
      const d = new THREE.Vector3(Math.sin(th) * Math.cos(ph), Math.cos(th), Math.sin(th) * Math.sin(ph));
      if (d.z > 0.35 && d.y < 0.55) continue;                  // lascia libero il viso
      const c = mesh(g, hairM, 'riccio');
      c.position.set(d.x * hr * 0.9 * big, hr * 1.05 + d.y * hr * 1.1 * big + (hs === 'afro' ? hr * 0.25 : 0), d.z * hr * 0.98 * big - hr * 0.05);
      c.scale.setScalar(0.8 + r() * 0.5); headJ.add(c);
    }
  }
  if (hs === 'lunghi' || hs === 'coda') {
    hairShell(1.08, 0.49, -0.48, 0.08);
    if (hs === 'lunghi') {
      const back = mesh(displace(blob(hr * 0.98, hr * 1.5, hr * 0.55, 24), (v) => { v.x *= 1 + Math.max(0, -v.y / hr) * 0.15; }), hairM, 'capelli-lunghi');
      back.position.set(0, hr * 0.45, -hr * 0.48); headJ.add(back);
      for (const s of [-1, 1]) { const ss = mesh(blob(hr * 0.22, hr * 0.85, hr * 0.32), hairM, 'ciocca'); ss.position.set(s * hr * 0.88, hr * 0.62, hr * 0.05); headJ.add(ss); }
    } else {
      const tail = mesh(limb(hr * 1.4, hr * 0.26, hr * 0.12, { bulge: 0.3, at: 0.3 }), hairM, 'coda');
      tail.position.set(0, hr * 1.55, -hr * 0.95); tail.rotation.x = -0.35; headJ.add(tail);
      const knot = mesh(blob(hr * 0.2, hr * 0.2, hr * 0.2), M({ color: P.colore1 }), 'elastico'); knot.position.set(0, hr * 1.55, -hr * 0.95); headJ.add(knot);
    }
  }
  // barba
  const B = P.barba;
  if (B === 'folta') {
    // volume della barba folta sotto la bocca (il resto è dipinto sul volto)
    const g = cap(hr, { thetaStart: Math.PI * 0.77, thetaLength: Math.PI * 0.2, phiStart: 0.15, phiLength: Math.PI - 0.3, seg: 28 });
    g.scale(0.92 * 1.08, 1.12 * 1.1, 1.0 * 1.12);
    displace(g, (v) => { const k = 1 - Math.min(0.22, (-v.y / hr) * 0.2); v.x *= k; v.multiplyScalar(1 + (n(v.x * 60 / H, v.y * 60 / H) - 0.5) * 0.15); });
    const bm = mesh(g, hairM, 'barba'); bm.position.y = hr * 1.05; headJ.add(bm);
  }

  // ---- braccia ----
  const armR1 = H * 0.027 * musc * (0.92 + b * 0.18) * (donna ? 0.86 : 1), armR2 = armR1 * 0.72, foreR2 = armR1 * 0.58;
  const sleeveSt = metal ? plain(P.colore1) : shirt;
  for (const s of [1, -1]) {
    const side = s > 0 ? 'sx' : 'dx';
    const sh = joint('spalla_' + side, s * (shW * 0.86 + armR1 * 0.15), chestH * 0.83, 0); spine.add(sh);
    const ua = mesh(limb(uaL, armR1, armR2, { bulge: 0.12 + mu * 0.15, at: 0.4 }), segMat(sleeve >= 1 ? [[0, 1, sleeveSt]] : [[0, sleeve, sleeveSt], [sleeve, 1, skinC]], { metal }), 'braccio');
    sh.add(ua);
    if (metal || A === 'armatura') { const pad = mesh(blob(armR1 * 2.0, armR1 * 1.3, armR1 * 1.7), M({ color: P.colore2, metal: 0.8, rough: 0.3 }), 'spallaccio'); pad.position.set(s * armR1 * 0.3, armR1 * 0.3, 0); sh.add(pad); }
    const el = joint('gomito_' + side, 0, -uaL, 0); sh.add(el);
    const foreSt = sleeve >= 1 ? sleeveSt : skinC;
    el.add(mesh(limb(faL, armR2 * 0.98, foreR2, { bulge: 0.1 + mu * 0.1, at: 0.25 }), segMat(gloves && A === 'armatura' ? [[0, 0.3, foreSt], [0.3, 1, plain(P.colore1)]] : [[0, 1, foreSt]], { metal: A === 'armatura' }), 'avambraccio'));
    const wr = joint('polso_' + side, 0, -faL, 0); el.add(wr);
    const handM = gloves ? M({ color: A === 'armatura' ? P.colore1 : darken(P.colore2 === '#f4f4f4' ? '#303030' : P.colore2, 0.1), metal: A === 'armatura' ? 0.7 : 0 }) : skinM;
    const hand = mesh(blob(foreR2 * 1.05, H * 0.05, foreR2 * 1.4), handM, 'mano'); hand.position.y = -H * 0.042; wr.add(hand);
    const th = mesh(blob(foreR2 * 0.45, H * 0.022, foreR2 * 0.45), handM, 'pollice'); th.position.set(-s * foreR2 * 0.2, -H * 0.03, foreR2 * 1.1); th.rotation.x = 0.5; wr.add(th);
    rig['spalla_' + side] = sh; rig['gomito_' + side] = el; rig['polso_' + side] = wr;
  }

  // ---- gambe ----
  const thR1 = H * 0.05 * wide * (donna ? 1.05 : 1) * (0.94 + mu * 0.12), thR2 = H * 0.031 * (0.92 + b * 0.12), shR2 = H * 0.019 * (0.95 + b * 0.1);
  for (const s of [1, -1]) {
    const side = s > 0 ? 'sx' : 'dx';
    const hp = joint('anca_' + side, s * hipW * 0.52, -pelvisH * 0.08, 0); hips.add(hp);
    const thighBands = A === 'calcio' ? [[0, shortsLen, legTop], [shortsLen, 1, skinC]] : [[0, 1, legTop]];
    hp.add(mesh(limb(thighL - pelvisH * 0.08, thR1, thR2, { bulge: 0.08 + mu * 0.08, at: 0.35, capTop: 0.35 }), segMat(thighBands), 'coscia'));
    const kn = joint('ginocchio_' + side, 0, -thighL + pelvisH * 0.08, 0); hp.add(kn);
    kn.add(mesh(limb(shinL, thR2 * 0.98, shR2, { bulge: 0.14 + mu * 0.12, at: 0.3 }), segMat(A === 'calcio' ? [[0, 0.12, skinC], [0.12, 1, sock]] : [[0, 1, shin]], { metal: A === 'armatura' }), 'stinco'));
    const an = joint('caviglia_' + side, 0, -shinL, 0); kn.add(an);
    const footL = H * 0.14, footM = M({ color: A === 'armatura' ? P.colore1 : shoe, metal: A === 'armatura' ? 0.7 : 0.05, rough: 0.5 });
    const foot = mesh(displace(blob(shR2 * 1.45, ankleH * 0.6, footL * 0.5), (v) => { if (v.y < -ankleH * 0.15) v.y = -ankleH * 0.15 - (v.y + ankleH * 0.15) * 0.1; if (v.z > 0) v.y -= v.z * 0.1; }), footM, 'piede');
    foot.position.set(0, -ankleH * 0.55, footL * 0.25); an.add(foot);
    if (A === 'calcio' || A === 'casual') { const sole = mesh(blob(shR2 * 1.5, ankleH * 0.15, footL * 0.52), M({ color: A === 'casual' ? '#f0f0f0' : lighten(shoe, 0.15) }), 'suola'); sole.position.set(0, -ankleH * 0.82, footL * 0.25); an.add(sole); }
    rig['anca_' + side] = hp; rig['ginocchio_' + side] = kn; rig['caviglia_' + side] = an;
  }

  // ---- extra: gonna della tunica, cintura, mantello dell'armatura ----
  if (A === 'tunica') {
    const sk = mesh(lathe([[hipW * 1.05, 0], [hipW * 1.45, -thighL * 0.55], [hipW * 1.7, -thighL * 0.95], [hipW * 1.69, -thighL * 1.0]].reverse(), { scaleZ: 0.8, segments: 24 }), segMat([[0, 0.85, shirt], [0.85, 1, plain(P.colore2)]]), 'gonna');
    sk.material.side = THREE.DoubleSide; sk.position.y = pelvisH * 0.15; hips.add(sk);
    const belt = mesh(new THREE.TorusGeometry(hipW * 1.0, H * 0.008, 6, 28).rotateX(Math.PI / 2).scale(1, 1, 0.68), M({ color: '#5a3a20' }), 'cintura'); belt.position.y = pelvisH * 0.55; hips.add(belt);
  }
  if (A === 'pilota' || A === 'tuta' || A === 'casual') {
    const belt = mesh(new THREE.TorusGeometry(hipW * 0.99, H * 0.006, 6, 28).rotateX(Math.PI / 2).scale(1, 1, 0.68), M({ color: A === 'casual' ? '#3a2818' : P.colore2 }), 'cintura'); belt.position.y = pelvisH * 0.5; hips.add(belt);
  }

  // ombre e nomi
  root.traverse(o => { if (o.isMesh) { o.castShadow = true; } });
  root.userData.gp = { tipo: 'umano', ricetta: P, altezza: H };
  return { root, rig, H, anims: ANIMS, pose: (name, t) => poseHuman(rig, name, t, { H, hipY }) };
}

// =====================================================================================
// ANIMAZIONI PROCEDURALI (t da 0 a 1 = un ciclo)
// =====================================================================================
export const ANIM_INFO = {
  fermo: { durata: 2.4, ciclo: true }, camminata: { durata: 1.1, ciclo: true }, corsa: { durata: 0.66, ciclo: true },
  tiro: { durata: 1.1, ciclo: false }, esultanza: { durata: 1.4, ciclo: true }, salto: { durata: 1.0, ciclo: false },
  attacco: { durata: 0.8, ciclo: false }, saluto: { durata: 1.2, ciclo: true }, parata: { durata: 1.2, ciclo: false },
};
const S = Math.sin, C = Math.cos, TAU = Math.PI * 2;
const ease = (x) => x < 0 ? 0 : x > 1 ? 1 : x * x * (3 - 2 * x);
const env = (t, a, b, c, d) => ease((t - a) / (b - a)) * (1 - ease((t - c) / (d - c)));   // su a→b, giù c→d

function reset(rig) {
  for (const j of Object.values(rig)) { j.rotation.set(0, 0, 0); if (j.userData.rest) j.position.copy(j.userData.rest); else j.userData.rest = j.position.clone(); }
}
export function poseHuman(rig, name, t, { H, hipY }) {
  reset(rig);
  const R = (j, x = 0, y = 0, z = 0) => { const k = rig[j]; if (k) { k.rotation.x += x; k.rotation.y += y; k.rotation.z += z; } };
  const lift = (y) => { rig.bacino.position.y = hipY + y * H; };
  const ph = t * TAU;
  // braccia leggermente aperte a riposo
  R('spalla_sx', 0, 0, 0.12); R('spalla_dx', 0, 0, -0.12);
  R('gomito_sx', -0.12); R('gomito_dx', -0.12);
  switch (name) {
    case 'fermo': {
      const br = S(ph);
      R('busto', br * 0.015); R('spalla_sx', 0, 0, br * 0.02); R('spalla_dx', 0, 0, -br * 0.02); R('testa', S(ph * 0.5) * 0.04, S(ph * 0.5) * 0.08);
      R('anca_sx', 0, 0, 0.04); R('anca_dx', 0, 0, -0.04); lift(br * 0.002);
      break;
    }
    case 'camminata': case 'corsa': {
      const run = name === 'corsa', a = run ? 0.95 : 0.5, s = S(ph), s2 = S(ph + Math.PI);
      // gambe: la coscia oscilla, il ginocchio si piega quando la gamba torna avanti
      R('anca_sx', -s * a); R('anca_dx', -s2 * a);
      R('ginocchio_sx', Math.max(0, C(ph)) * (run ? 1.6 : 0.8) + (run ? 0.25 : 0.05));
      R('ginocchio_dx', Math.max(0, C(ph + Math.PI)) * (run ? 1.6 : 0.8) + (run ? 0.25 : 0.05));
      R('caviglia_sx', s * 0.25); R('caviglia_dx', s2 * 0.25);
      // braccia opposte alle gambe
      R('spalla_sx', s * a * 0.8); R('spalla_dx', s2 * a * 0.8);
      R('gomito_sx', -(run ? 1.4 : 0.35)); R('gomito_dx', -(run ? 1.4 : 0.35));
      R('busto', run ? 0.22 : 0.04, s * 0.12); R('bacino', 0, -s * 0.1); R('testa', run ? -0.15 : 0);
      lift(Math.abs(C(ph)) * (run ? 0.03 : 0.012) - (run ? 0.03 : 0.006));
      break;
    }
    case 'tiro': {
      // carica (0-.35) → colpo (.35-.5) → accompagnamento (.5-1)
      const back = env(t, 0.05, 0.35, 0.35, 0.47), kick = env(t, 0.37, 0.5, 0.6, 0.95);
      R('anca_dx', back * 0.9 - kick * 1.4); R('ginocchio_dx', back * 1.6 + kick * 0.1);
      R('anca_sx', -0.15 * kick + back * -0.1); R('ginocchio_sx', 0.25);
      R('spalla_sx', -back * 0.6 + kick * 0.6, 0, 0.6 * (back + kick)); R('spalla_dx', back * 0.5 - kick * 0.5, 0, -0.5 * (back + kick));
      R('busto', -back * 0.15 + kick * 0.15, -back * 0.3 + kick * 0.35); R('bacino', 0, back * 0.25 - kick * 0.3);
      lift(-0.02 * (back + kick));
      break;
    }
    case 'esultanza': {
      const j = Math.abs(S(ph));
      R('spalla_sx', -2.6 + S(ph * 2) * 0.15, 0, 0.35); R('spalla_dx', -2.6 - S(ph * 2) * 0.15, 0, -0.35);
      R('gomito_sx', -0.3); R('gomito_dx', -0.3);
      R('anca_sx', -j * 0.4); R('ginocchio_sx', j * 0.8); R('anca_dx', -j * 0.25); R('ginocchio_dx', j * 0.5);
      R('busto', -0.15); R('testa', -0.3);
      lift(j * 0.12);
      break;
    }
    case 'salto': {
      const crouch = env(t, 0.0, 0.2, 0.22, 0.3), air = env(t, 0.25, 0.45, 0.6, 0.85), land = env(t, 0.82, 0.9, 0.92, 1);
      const air2 = air; const y = S(clampT((t - 0.25) / 0.6) * Math.PI) * 0.35;
      R('anca_sx', -crouch * 0.9 - air2 * 0.5 - land * 0.7); R('anca_dx', -crouch * 0.9 - air2 * 0.3 - land * 0.7);
      R('ginocchio_sx', crouch * 1.6 + air2 * 0.9 + land * 1.2); R('ginocchio_dx', crouch * 1.6 + air2 * 0.6 + land * 1.2);
      R('caviglia_sx', -crouch * 0.6); R('caviglia_dx', -crouch * 0.6);
      R('spalla_sx', crouch * 0.6 - air * 2.4, 0, 0.2); R('spalla_dx', crouch * 0.6 - air * 2.4, 0, -0.2);
      R('busto', crouch * 0.35 + land * 0.3);
      lift(y - (crouch + land) * 0.08);
      break;
    }
    case 'attacco': {
      const wind = env(t, 0, 0.3, 0.3, 0.4), hit = env(t, 0.32, 0.42, 0.55, 0.95);
      R('spalla_dx', -0.3 * wind - 1.55 * hit, 0, -0.2); R('gomito_dx', -1.8 * wind + 1.6 * hit * 0.9 - 0.2);
      R('spalla_sx', -0.6, 0, 0.3); R('gomito_sx', -1.6);
      R('busto', 0.08, 0.5 * wind - 0.55 * hit); R('bacino', 0, 0.2 * wind - 0.25 * hit);
      R('anca_sx', -0.35); R('ginocchio_sx', 0.35); R('anca_dx', 0.3); R('ginocchio_dx', 0.15);
      lift(-0.025);
      break;
    }
    case 'saluto': {
      R('spalla_dx', -0.2, 0, -2.5); R('gomito_dx', -0.2, 0, S(ph * 2) * 0.45 - 0.3);
      R('testa', 0, 0.12, 0.1 * S(ph)); R('busto', 0, 0.08);
      break;
    }
    case 'parata': {
      const dive = env(t, 0.1, 0.45, 0.7, 1);
      R('bacino', 0, 0, -dive * 1.25); lift(-dive * 0.12);
      rig.bacino.position.x = -dive * H * 0.35;
      R('spalla_sx', -dive * 2.5, 0, 0.5 * dive); R('spalla_dx', -dive * 2.8, 0, -0.3 * dive); R('gomito_sx', 0.1); R('gomito_dx', 0.1);
      R('anca_sx', -dive * 0.4, 0, 0.25 * dive); R('ginocchio_sx', dive * 0.6); R('anca_dx', 0, 0, -0.15 * dive); R('ginocchio_dx', dive * 0.2);
      break;
    }
  }
}
const clampT = (x) => x < 0 ? 0 : x > 1 ? 1 : x;
