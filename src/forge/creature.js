// GPverse Engine · Forge — CREATURE a quattro zampe (lupo, cane, cavallo, orso, gatto, drago…)
import { THREE } from './ref.js';
import { material, canvasTex } from './style.js';
import { limb, blob, lathe, mesh, joint, displace } from './shapes.js';
import { canvas } from './paint-parts.js';
import { rng } from '../core.js';
import { mix, darken, lighten } from '../color.js';

export const PRESETS = {
  lupo:    { lunghezza: 1.2, altezza: 0.8, zampe: 0.5, collo: 0.35, muso: 0.55, orecchie: 'punta', coda: 'folta', pelo: '#7a7470', ventre: '#d0c8bc', motivo: 'sfumato', occhi: '#e8c030' },
  cane:    { lunghezza: 0.9, altezza: 0.6, zampe: 0.5, collo: 0.35, muso: 0.5, orecchie: 'cadenti', coda: 'sottile', pelo: '#b07840', ventre: '#f0e0c0', motivo: 'sfumato', occhi: '#4a2a10' },
  cavallo: { lunghezza: 2.0, altezza: 1.6, zampe: 0.62, collo: 0.75, muso: 0.75, orecchie: 'punta', coda: 'crine', pelo: '#6a4024', ventre: '#6a4024', motivo: 'tinta unita', occhi: '#1a1008', criniera: '#1a1008' },
  orso:    { lunghezza: 1.7, altezza: 1.2, zampe: 0.4, collo: 0.25, muso: 0.4, orecchie: 'tonde', coda: 'corta', pelo: '#4a3020', ventre: '#5a3a28', motivo: 'tinta unita', occhi: '#1a1008', corporatura: 1 },
  gatto:   { lunghezza: 0.55, altezza: 0.3, zampe: 0.5, collo: 0.25, muso: 0.25, orecchie: 'punta', coda: 'sottile', pelo: '#e09040', ventre: '#f8e8d0', motivo: 'strisce', occhi: '#80c040' },
  drago:   { lunghezza: 3.2, altezza: 1.6, zampe: 0.45, collo: 0.9, muso: 0.8, orecchie: 'corna', coda: 'drago', pelo: '#8a2a20', ventre: '#e0a050', motivo: 'scaglie', occhi: '#ffd020', ali: 'sì' },
};

export const SCHEMA = {
  preset:    { tipo: 'scelta', valori: Object.keys(PRESETS), def: 'lupo', gruppo: 'Tipo', preset: true },
  lunghezza: { tipo: 'numero', min: 0.3, max: 5, passo: 0.05, def: 1.2, unita: 'm', gruppo: 'Corpo' },
  altezza:   { tipo: 'numero', min: 0.2, max: 3, passo: 0.05, def: 0.8, unita: 'm', gruppo: 'Corpo' },
  corporatura:{ tipo: 'numero', min: 0, max: 1, passo: 0.01, def: 0.5, gruppo: 'Corpo' },
  zampe:     { tipo: 'numero', min: 0.3, max: 0.75, passo: 0.01, def: 0.5, gruppo: 'Corpo' },
  collo:     { tipo: 'numero', min: 0.1, max: 1, passo: 0.01, def: 0.35, gruppo: 'Corpo' },
  muso:      { tipo: 'numero', min: 0.2, max: 1, passo: 0.01, def: 0.55, gruppo: 'Testa' },
  orecchie:  { tipo: 'scelta', valori: ['punta', 'cadenti', 'tonde', 'corna', 'nessuna'], def: 'punta', gruppo: 'Testa' },
  occhi:     { tipo: 'colore', def: '#e8c030', gruppo: 'Testa' },
  coda:      { tipo: 'scelta', valori: ['folta', 'sottile', 'corta', 'crine', 'drago'], def: 'folta', gruppo: 'Corpo' },
  ali:       { tipo: 'scelta', valori: ['no', 'sì'], def: 'no', gruppo: 'Corpo' },
  pelo:      { tipo: 'colore', def: '#7a7470', gruppo: 'Colori' },
  ventre:    { tipo: 'colore', def: '#d0c8bc', gruppo: 'Colori' },
  criniera:  { tipo: 'colore', def: '#1a1008', gruppo: 'Colori' },
  motivo:    { tipo: 'scelta', valori: ['tinta unita', 'sfumato', 'macchie', 'strisce', 'scaglie'], def: 'sfumato', gruppo: 'Colori' },
};
export const ANIMS = ['fermo', 'camminata', 'corsa', 'attacco', 'volo'];
export const ANIM_INFO = { fermo: { durata: 2.4, ciclo: true }, camminata: { durata: 1.2, ciclo: true }, corsa: { durata: 0.6, ciclo: true }, attacco: { durata: 0.9, ciclo: false }, volo: { durata: 1.0, ciclo: true } };

export function buildCreature(rcp, style = 'cartone') {
  const pre = PRESETS[rcp.preset || 'lupo'] || {};
  const P = { ...Object.fromEntries(Object.entries(SCHEMA).map(([k, v]) => [k, v.def])), ...pre, ...rcp };
  const M = (o) => material(style, o), r = rng(P.seed ?? 3);
  const L = P.lunghezza, Hh = P.altezza, legH = Hh * P.zampe, bodyR = (Hh - legH) * 0.5 * (0.8 + P.corporatura * 0.5);
  const body = Math.max(bodyR * 2.2, L * 0.55);

  // pelliccia dipinta: dorso scuro, ventre chiaro, motivo
  const coat = (w = 256, h = 128) => {
    const [cv, c] = canvas(w, h);
    const g = c.createLinearGradient(0, 0, w, 0);
    // u: 0 = davanti… nella lathe ruotata il dorso è a u=0.5 → ventre ai bordi
    if (P.motivo === 'tinta unita') { c.fillStyle = P.pelo; c.fillRect(0, 0, w, h); }
    else { g.addColorStop(0, P.ventre); g.addColorStop(0.3, P.pelo); g.addColorStop(0.5, darken(P.pelo, 0.12)); g.addColorStop(0.7, P.pelo); g.addColorStop(1, P.ventre); c.fillStyle = g; c.fillRect(0, 0, w, h); }
    if (P.motivo === 'macchie') for (let i = 0; i < 26; i++) { c.fillStyle = darken(P.pelo, 0.35); c.beginPath(); c.ellipse(r() * w, r() * h, 6 + r() * 12, 4 + r() * 9, r() * 3, 0, 7); c.fill(); }
    if (P.motivo === 'strisce') for (let i = 0; i < 9; i++) { c.fillStyle = darken(P.pelo, 0.3); c.fillRect(w * 0.28, i * h / 9, w * 0.44, h / 30 + 3); }
    if (P.motivo === 'scaglie') { c.strokeStyle = darken(P.pelo, 0.35); c.lineWidth = 2; for (let y = 0; y < h; y += 10) for (let x = (y / 10 % 2) * 8; x < w; x += 16) { c.beginPath(); c.arc(x, y, 8, 0, Math.PI); c.stroke(); } }
    return M({ color: '#ffffff', map: canvasTex(cv) });
  };
  const furM = coat(), legM = M({ color: P.motivo === 'scaglie' ? P.pelo : P.pelo }), darkM = M({ color: darken(P.pelo, 0.45) }), maneM = M({ color: P.criniera });

  const root = joint('radice');
  const torso = joint('corpo', 0, legH + bodyR * 0.7, 0); root.add(torso);
  const rig = { radice: root, corpo: torso };
  // corpo: solido di rotazione disteso lungo z (petto davanti, groppa dietro)
  const prof = [[0.001, -body / 2 - bodyR * 0.4], [bodyR * 0.75, -body / 2 - bodyR * 0.1], [bodyR * 0.95, -body * 0.25], [bodyR * (0.85 + P.corporatura * 0.1), 0], [bodyR * 1.05, body * 0.25], [bodyR * 0.85, body / 2 + bodyR * 0.1], [0.001, body / 2 + bodyR * 0.45]];
  const bodyG = lathe(prof, { segments: 22 }).rotateX(Math.PI / 2).rotateZ(Math.PI);
  torso.add(mesh(bodyG, furM, 'corpo'));
  // collo e testa
  const neckJ = joint('collo', 0, bodyR * 0.3, body / 2); torso.add(neckJ); rig.collo = neckJ;
  const neckL = Hh * P.collo * 0.6 + bodyR * 0.4;
  const neck = mesh(limb(neckL, bodyR * 0.45, bodyR * 0.55 * (0.8 + P.corporatura * 0.3), { bulge: 0 }), furM, 'collo');
  neck.rotation.x = -(Math.PI - 0.9 + P.collo * 0.3); neckJ.add(neck);
  const headJ = joint('testa', 0, Math.cos(0.9 - P.collo * 0.3) * neckL, Math.sin(0.9 - P.collo * 0.3) * neckL); neckJ.add(headJ); rig.testa = headJ;
  const hr = bodyR * 0.55 * (P.preset === 'cavallo' ? 0.8 : 1);
  headJ.add(mesh(blob(hr * 0.85, hr * 0.8, hr), furM, 'cranio'));
  const snL = hr * 2.2 * P.muso;
  const snout = mesh(limb(snL, hr * 0.55, hr * 0.38, { bulge: 0 }), furM, 'muso'); snout.rotation.x = -(Math.PI / 2 - 0.25); snout.position.set(0, -hr * 0.15, hr * 0.4); headJ.add(snout);
  const nose = mesh(blob(hr * 0.2, hr * 0.15, hr * 0.15), M({ color: '#1a1410' }), 'naso'); nose.position.set(0, -hr * 0.15 - Math.sin(0.25) * snL - hr * 0.1, hr * 0.4 + Math.cos(0.25) * snL + hr * 0.2); headJ.add(nose);
  const jaw = joint('mascella', 0, -hr * 0.42, hr * 0.35); headJ.add(jaw); rig.mascella = jaw;
  const jm = mesh(limb(snL * 0.8, hr * 0.32, hr * 0.22, { bulge: 0 }), M({ color: P.ventre }), 'mandibola'); jm.rotation.x = -(Math.PI / 2 - 0.35); jaw.add(jm);
  for (const s of [-1, 1]) {
    const eye = mesh(blob(hr * 0.16, hr * 0.16, hr * 0.12), M({ color: P.occhi, emissive: P.preset === 'drago' ? P.occhi : null, emissiveIntensity: 0.6 }), 'occhio'); eye.position.set(s * hr * 0.52, hr * 0.15, hr * 0.62); headJ.add(eye);
    const pup = mesh(blob(hr * 0.06, hr * 0.12, hr * 0.06), M({ color: '#000' }), 'pupilla'); pup.position.set(s * hr * 0.58, hr * 0.15, hr * 0.72); pup.userData.noOutline = true; headJ.add(pup);
    let ear = null;
    if (P.orecchie === 'punta') { ear = mesh(new THREE.ConeGeometry(hr * 0.28, hr * 0.8, 6), furM, 'orecchio'); ear.position.set(s * hr * 0.45, hr * 0.85, -hr * 0.1); ear.rotation.z = -s * 0.25; }
    if (P.orecchie === 'cadenti') { ear = mesh(blob(hr * 0.22, hr * 0.55, hr * 0.12), darkM, 'orecchio'); ear.position.set(s * hr * 0.8, hr * 0.1, -hr * 0.1); ear.rotation.z = s * 0.3; }
    if (P.orecchie === 'tonde') { ear = mesh(blob(hr * 0.28, hr * 0.28, hr * 0.12), furM, 'orecchio'); ear.position.set(s * hr * 0.6, hr * 0.7, -hr * 0.15); }
    if (P.orecchie === 'corna') { ear = mesh(limb(hr * 1.4, hr * 0.2, hr * 0.03, { bulge: 0 }), M({ color: '#e8dcc0' }), 'corno'); ear.position.set(s * hr * 0.45, hr * 0.6, -hr * 0.3); ear.rotation.set(2.3, 0, s * 0.35); }
    if (ear) headJ.add(ear);
  }
  if (P.coda === 'crine' || P.preset === 'cavallo') {
    const th = 0.9 - P.collo * 0.3, dir = new THREE.Vector3(0, Math.cos(th), Math.sin(th)), back = new THREE.Vector3(0, Math.sin(th), -Math.cos(th));
    for (let i = 0; i < 8; i++) { const m = mesh(blob(bodyR * 0.1, bodyR * 0.3, bodyR * 0.2), maneM, 'criniera'); m.position.copy(dir).multiplyScalar(i / 8 * neckL + bodyR * 0.2).addScaledVector(back, bodyR * 0.42); m.rotation.x = th; neckJ.add(m); }
  }
  // zampe
  const legR = bodyR * (0.32 + P.corporatura * 0.12) * (P.preset === 'cavallo' ? 0.7 : 1);
  const up = legH * 0.55, lo = legH * 0.5;
  for (const [nm, x, z] of [['ant_sx', 1, 1], ['ant_dx', -1, 1], ['post_sx', 1, -1], ['post_dx', -1, -1]]) {
    const hp = joint('zampa_' + nm, x * bodyR * 0.55, -bodyR * 0.35, z * body * 0.36); torso.add(hp);
    hp.add(mesh(limb(up, legR * (z < 0 ? 1.35 : 1.1), legR * 0.75, { bulge: 0.2, at: 0.25 }), furM, 'coscia'));
    const kn = joint('ginocchio_' + nm, 0, -up, 0); hp.add(kn);
    kn.add(mesh(limb(lo, legR * 0.72, legR * 0.55, { bulge: 0 }), legM, 'stinco'));
    const paw = mesh(blob(legR * 0.8, legR * 0.5, legR * 1.05), P.preset === 'cavallo' ? M({ color: '#2a2018' }) : darkM, 'zoccolo'); paw.position.set(0, -lo - legR * 0.1, legR * 0.25); kn.add(paw);
    rig['zampa_' + nm] = hp; rig['ginocchio_' + nm] = kn;
  }
  // coda (due snodi)
  const tailJ = joint('coda', 0, bodyR * 0.3, -body / 2 - bodyR * 0.1); torso.add(tailJ); rig.coda = tailJ;
  const tl = { folta: [L * 0.38, bodyR * 0.3, bodyR * 0.14, 0.6], sottile: [L * 0.4, bodyR * 0.14, bodyR * 0.06, 0], corta: [L * 0.08, bodyR * 0.2, bodyR * 0.12, 0], crine: [L * 0.4, bodyR * 0.22, bodyR * 0.1, 0.3], drago: [L * 0.65, bodyR * 0.55, bodyR * 0.05, 0] }[P.coda];
  const tail = mesh(limb(tl[0], tl[1], tl[2], { bulge: tl[3], at: 0.5 }), P.coda === 'crine' ? maneM : furM, 'coda');
  const tailA = { folta: 0.75, sottile: 2.2, corta: 1.8, crine: 0.45, drago: 1.65 }[P.coda];
  tail.rotation.x = tailA; tailJ.add(tail);
  if (P.coda === 'drago') for (let i = 0; i < 6; i++) {
    const d = (i + 0.5) / 6 * tl[0];
    const sp = mesh(new THREE.ConeGeometry(bodyR * 0.12 * (1 - i / 7), bodyR * 0.35 * (1 - i / 8), 4), M({ color: P.ventre }), 'spina');
    const v = new THREE.Vector3(0, -d, 0).applyAxisAngle(new THREE.Vector3(1, 0, 0), tailA);
    sp.position.set(0, v.y + bodyR * 0.18 * (1 - i / 7), v.z); tailJ.add(sp);
  }
  // ali
  if (P.ali === 'sì') {
    for (const s of [1, -1]) {
      const w = joint('ala_' + (s > 0 ? 'sx' : 'dx'), s * bodyR * 0.4, bodyR * 0.6, body * 0.15); torso.add(w); rig[w.name] = w;
      const span = L * 0.75;
      const shape = new THREE.Shape(); shape.moveTo(0, 0); shape.lineTo(span, span * 0.25); shape.lineTo(span * 0.85, -span * 0.15); shape.lineTo(span * 0.6, -span * 0.05); shape.lineTo(span * 0.5, -span * 0.35); shape.lineTo(span * 0.3, -span * 0.12); shape.lineTo(span * 0.12, -span * 0.4); shape.lineTo(0, -span * 0.2);
      const g = new THREE.ShapeGeometry(shape); g.rotateX(Math.PI / 2); if (s < 0) g.scale(-1, 1, 1);
      const memb = mesh(g, M({ color: darken(P.pelo, 0.2), side: THREE.DoubleSide }), 'ala'); w.add(memb);
      const bone = mesh(limb(span * 1.02, bodyR * 0.1, bodyR * 0.03, { bulge: 0 }), M({ color: darken(P.pelo, 0.4) }), 'osso'); bone.rotation.z = s * (Math.PI / 2 - 0.25); w.add(bone);
    }
  }
  root.userData.gp = { tipo: 'creatura', ricetta: P };
  const restY = torso.position.y;
  return { root, rig, anims: ANIMS, pose: (name, t) => poseCreature(rig, name, t, { restY, Hh, wings: P.ali === 'sì' }) };
}

function poseCreature(rig, name, t, { restY, Hh, wings }) {
  for (const j of Object.values(rig)) { j.rotation.set(0, 0, 0); if (j.userData.rest) j.position.copy(j.userData.rest); else j.userData.rest = j.position.clone(); }
  const R = (j, x = 0, y = 0, z = 0) => { const k = rig[j]; if (k) { k.rotation.x += x; k.rotation.y += y; k.rotation.z += z; } };
  const ph = t * Math.PI * 2, S = Math.sin, C = Math.cos;
  const legs = (amp, kneeAmp, offs) => {
    for (const [nm, o] of Object.entries(offs)) { const s = S(ph + o); R('zampa_' + nm, -s * amp); R('ginocchio_' + nm, (nm.startsWith('ant') ? 1 : -1) * Math.max(0, C(ph + o)) * kneeAmp); }
  };
  if (wings) { R('ala_sx', 0, 0, 0.5); R('ala_dx', 0, 0, -0.5); }
  switch (name) {
    case 'fermo': R('corpo', S(ph) * 0.01); R('testa', S(ph * 0.5) * 0.06, S(ph * 0.5) * 0.15); R('coda', 0, S(ph * 2) * 0.3); if (wings) { R('ala_sx', 0, 0, S(ph) * 0.1); R('ala_dx', 0, 0, -S(ph) * 0.1); } break;
    case 'camminata': legs(0.4, 0.6, { ant_sx: 0, post_dx: 0, ant_dx: Math.PI, post_sx: Math.PI }); R('coda', 0, S(ph) * 0.25); R('testa', S(ph * 2) * 0.05); rig.corpo.position.y = restY + Math.abs(S(ph)) * Hh * 0.015; break;
    case 'corsa': legs(0.85, 1.1, { ant_sx: 0, ant_dx: 0.5, post_sx: Math.PI, post_dx: Math.PI + 0.5 }); R('corpo', S(ph) * 0.12); R('testa', -S(ph) * 0.1); R('coda', 0.3, S(ph) * 0.2); rig.corpo.position.y = restY + (S(ph) * 0.5 + 0.5) * Hh * 0.06; break;
    case 'attacco': {
      const k = t < 0.35 ? t / 0.35 : Math.max(0, 1 - (t - 0.35) / 0.65), lunge = t < 0.35 ? -k * 0.3 : k;
      R('corpo', -lunge * 0.15); rig.corpo.position.z = lunge * Hh * 0.25; R('testa', lunge * 0.3); R('mascella', Math.max(0, lunge) * 0.7);
      R('zampa_ant_sx', -lunge * 0.6); R('zampa_ant_dx', -lunge * 0.5); R('zampa_post_sx', lunge * 0.3); R('zampa_post_dx', lunge * 0.3); R('coda', -0.4 * k);
      break;
    }
    case 'volo': {
      const f = S(ph);
      if (wings) { R('ala_sx', 0, 0, -0.5 + f * 0.9); R('ala_dx', 0, 0, 0.5 - f * 0.9); }
      rig.corpo.position.y = restY + Hh * (0.9 - f * 0.08);
      for (const nm of ['ant_sx', 'ant_dx']) { R('zampa_' + nm, 0.9); R('ginocchio_' + nm, -1.2); }
      for (const nm of ['post_sx', 'post_dx']) { R('zampa_' + nm, 1.0); R('ginocchio_' + nm, 0.6); }
      R('coda', 0.5 + S(ph + 1) * 0.15); R('testa', -0.15);
      break;
    }
  }
}
