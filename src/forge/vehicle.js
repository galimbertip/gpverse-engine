// GPverse Engine · Forge — VEICOLI (auto sportiva, utilitaria, fuoristrada, formula, kart)
import { THREE } from './ref.js';
import { material, canvasTex } from './style.js';
import { mesh, joint } from './shapes.js';
import { canvas, number } from './paint-parts.js';
import { darken, lighten } from '../color.js';

export const SCHEMA = {
  modello:  { tipo: 'scelta', valori: ['sportiva', 'utilitaria', 'fuoristrada', 'formula', 'kart', 'furgone'], def: 'sportiva', gruppo: 'Tipo' },
  lunghezza:{ tipo: 'numero', min: 1.5, max: 6, passo: 0.05, def: 4.2, unita: 'm', gruppo: 'Forma' },
  colore:   { tipo: 'colore', def: '#d02a20', gruppo: 'Colori' },
  colore2:  { tipo: 'colore', def: '#f4f4f4', gruppo: 'Colori' },
  livrea:   { tipo: 'scelta', valori: ['tinta unita', 'strisce', 'fiancata', 'scacchi'], def: 'strisce', gruppo: 'Colori' },
  numero:   { tipo: 'numero', min: 0, max: 99, passo: 1, def: 7, gruppo: 'Colori' },
  cerchi:   { tipo: 'colore', def: '#c8ccd4', gruppo: 'Colori' },
  vetri:    { tipo: 'colore', def: '#1a2838', gruppo: 'Colori' },
};
export const ANIMS = ['fermo', 'marcia', 'curva'];
export const ANIM_INFO = { fermo: { durata: 1, ciclo: true }, marcia: { durata: 0.5, ciclo: true }, curva: { durata: 1.2, ciclo: true } };

// profilo laterale [x avanti, y alto] per ogni modello (in unità di lunghezza)
const PROFILES = {
  sportiva:   { body: [[-0.5, 0.1], [0.5, 0.1], [0.5, 0.2], [0.4, 0.26], [0.12, 0.28], [0.02, 0.38], [-0.22, 0.38], [-0.38, 0.3], [-0.5, 0.3]], w: 0.44, clear: 0.05, wheel: 0.085 },
  utilitaria: { body: [[-0.5, 0.1], [0.5, 0.1], [0.5, 0.26], [0.36, 0.3], [0.2, 0.5], [-0.4, 0.52], [-0.5, 0.44]], w: 0.46, clear: 0.06, wheel: 0.09 },
  fuoristrada:{ body: [[-0.5, 0.16], [0.5, 0.16], [0.5, 0.34], [0.3, 0.36], [0.2, 0.58], [-0.48, 0.58], [-0.5, 0.36]], w: 0.48, clear: 0.12, wheel: 0.12 },
  formula:    { body: [[-0.5, 0.06], [0.5, 0.06], [0.5, 0.09], [0.1, 0.14], [-0.05, 0.2], [-0.25, 0.2], [-0.42, 0.16], [-0.5, 0.15]], w: 0.18, clear: 0.03, wheel: 0.09, open: true },
  kart:       { body: [[-0.5, 0.05], [0.5, 0.05], [0.5, 0.1], [0.2, 0.12], [-0.3, 0.12], [-0.5, 0.1]], w: 0.5, clear: 0.03, wheel: 0.09, open: true },
  furgone:    { body: [[-0.5, 0.12], [0.5, 0.12], [0.5, 0.34], [0.36, 0.4], [0.3, 0.62], [-0.5, 0.64]], w: 0.42, clear: 0.07, wheel: 0.08 },
};

export function buildVehicle(rcp, style = 'cartone') {
  const P = { ...Object.fromEntries(Object.entries(SCHEMA).map(([k, v]) => [k, v.def])), ...rcp };
  const M = (o) => material(style, o);
  const pr = PROFILES[P.modello], L = P.lunghezza, W = L * pr.w;
  const root = joint('radice'), body = joint('scocca', 0, L * pr.clear, 0); root.add(body);
  const rig = { radice: root, scocca: body };
  // livrea dipinta su un canvas usato dai lati
  const [cv, c] = canvas(512, 256);
  c.fillStyle = P.colore; c.fillRect(0, 0, 512, 256);
  c.fillStyle = P.colore2;
  if (P.livrea === 'strisce') { c.fillRect(0, 128, 512, 16); c.fillRect(0, 152, 512, 16); }
  if (P.livrea === 'fiancata') { c.beginPath(); c.moveTo(0, 150); c.lineTo(512, 90); c.lineTo(512, 140); c.lineTo(0, 210); c.fill(); }
  if (P.livrea === 'scacchi') for (let y = 0; y < 256; y += 32) for (let x = (y / 32 % 2) * 32; x < 512; x += 64) c.fillRect(x, y, 32, 32);
  if (P.numero) { c.fillStyle = '#ffffff'; c.beginPath(); c.arc(256, 190, 34, 0, 7); c.fill(); number(c, P.numero, 256, 193, 46, '#111', '#ffffff'); }
  const paint = M({ color: '#ffffff', map: canvasTex(cv), metal: 0.3, rough: 0.35 });
  // scocca: profilo estruso sulla larghezza con smusso
  const sh = new THREE.Shape(pr.body.map(([x, y]) => new THREE.Vector2(x * L, y * L)));
  const bev = Math.min(W * 0.12, L * 0.04);
  const g = new THREE.ExtrudeGeometry(sh, { depth: W - bev * 2, bevelEnabled: true, bevelThickness: bev, bevelSize: bev * 0.8, bevelSegments: 3, curveSegments: 4 });
  g.translate(0, 0, -(W - bev * 2) / 2);
  g.rotateY(-Math.PI / 2);                 // muso verso +z
  // UV dei fianchi: proiezione laterale
  const p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, 0.5 + p.getZ(i) / L, p.getY(i) / (L * 0.65));
  body.add(mesh(g, paint, 'scocca'));
  // vetri / abitacolo
  if (!pr.open) {
    // finestrini laterali: la sagoma dell'abitacolo rimpicciolita, un filo più larga della scocca
    const hood = pr.body[3][1];
    const cabin = pr.body.filter(([, y]) => y > hood + 0.015);
    const cx = cabin.reduce((a, q) => a + q[0], 0) / cabin.length, cy0 = Math.min(...cabin.map(q => q[1]));
    const pts = [[cabin[0][0], cy0 - 0.005], ...cabin, [cabin[cabin.length - 1][0], cy0 - 0.005]];
    const win = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2((cx + (x - cx) * 0.86) * L, (y - (y - cy0) * 0.12 - 0.012) * L)));
    const wg = new THREE.ExtrudeGeometry(win, { depth: W * 1.03, bevelEnabled: false }); wg.translate(0, 0, -W * 0.515); wg.rotateY(-Math.PI / 2);
    body.add(mesh(wg, M({ color: P.vetri, metal: 0.6, rough: 0.15 }), 'vetri'));
  } else {
    // pilota con casco
    const helm = mesh(new THREE.SphereGeometry(L * 0.055, 16, 12), M({ color: P.colore2 }), 'casco'); helm.position.set(0, L * 0.2, -L * 0.12); body.add(helm);
    const visor = mesh(new THREE.SphereGeometry(L * 0.056, 16, 8, -0.9, 1.8, 1.1, 0.6), M({ color: '#202830', metal: 0.5, rough: 0.2 }), 'visiera'); visor.position.copy(helm.position); body.add(visor);
    if (P.modello === 'formula') {
      const wingF = mesh(new THREE.BoxGeometry(L * 0.42, L * 0.015, L * 0.08), M({ color: P.colore2 }), 'alettone'); wingF.position.set(0, L * 0.04, L * 0.48); body.add(wingF);
      const wingR = mesh(new THREE.BoxGeometry(L * 0.36, L * 0.02, L * 0.09), M({ color: P.colore }), 'alettone'); wingR.position.set(0, L * 0.24, -L * 0.47); body.add(wingR);
      for (const s of [-1, 1]) { const st = mesh(new THREE.BoxGeometry(L * 0.01, L * 0.1, L * 0.06), M({ color: '#202020' }), 'supporto'); st.position.set(s * L * 0.12, L * 0.18, -L * 0.46); body.add(st); }
      for (const s of [-1, 1]) { const pod = mesh(new THREE.CapsuleGeometry(L * 0.05, L * 0.22, 4, 10).rotateX(Math.PI / 2), paint, 'pance'); pod.position.set(s * L * 0.13, L * 0.08, -L * 0.1); body.add(pod); }
    }
  }
  // fari
  for (const s of [-1, 1]) {
    const hl = mesh(new THREE.SphereGeometry(L * 0.025, 10, 8), M({ color: '#fff8d8', emissive: '#fff0c0', emissiveIntensity: 0.8 }), 'faro');
    const fy = pr.body[2][1] * L * 0.75; hl.position.set(s * W * 0.32, fy, L * 0.5); hl.scale.set(1.3, 0.7, 0.5); hl.userData.noOutline = true; body.add(hl);
    if (!pr.open) { const tl = mesh(new THREE.BoxGeometry(L * 0.06, L * 0.025, L * 0.01), M({ color: '#c01010', emissive: '#a00000', emissiveIntensity: 0.6 }), 'stop'); tl.position.set(s * W * 0.34, pr.body[pr.body.length - 1][1] * L * 0.8, -L * 0.505); body.add(tl); }
  }
  // ruote
  const wr = L * pr.wheel, ww = wr * (P.modello === 'formula' ? 0.9 : 0.65);
  const tyre = M({ color: '#1c1c1e', rough: 0.9 }), rim = M({ color: P.cerchi, metal: 0.8, rough: 0.3 });
  const wheelX = P.modello === 'formula' ? W * 1.15 : W * 0.5 - ww * 0.35;
  for (const [nm, x, z] of [['ant_sx', 1, 1], ['ant_dx', -1, 1], ['post_sx', 1, -1], ['post_dx', -1, -1]]) {
    const steer = joint('sterzo_' + nm, x * wheelX, wr - L * pr.clear, z * L * 0.33); body.add(steer);
    const spin = joint('ruota_' + nm); steer.add(spin);
    const t = mesh(new THREE.TorusGeometry(wr * 0.72, wr * 0.3, 10, 22).rotateY(Math.PI / 2).scale(ww / (wr * 0.6), 1, 1), tyre, 'gomma'); spin.add(t);
    const rm = mesh(new THREE.CylinderGeometry(wr * 0.55, wr * 0.55, ww * 0.6, 14).rotateZ(Math.PI / 2), rim, 'cerchio'); spin.add(rm);
    for (let k = 0; k < 5; k++) { const sp = mesh(new THREE.BoxGeometry(ww * 0.62, wr * 0.12, wr * 0.9), M({ color: darken(P.cerchi, 0.3) }), 'raggio'); sp.rotation.x = k / 5 * Math.PI; spin.add(sp); }
    rig['sterzo_' + nm] = steer; rig['ruota_' + nm] = spin;
  }
  root.userData.gp = { tipo: 'veicolo', ricetta: P };
  const restY = body.position.y;
  return {
    root, rig, anims: ANIMS, pose(name, t) {
      for (const j of Object.values(rig)) j.rotation.set(0, 0, 0);
      body.position.y = restY;
      const ph = t * Math.PI * 2;
      if (name === 'marcia' || name === 'curva') {
        for (const k of Object.keys(rig)) if (k.startsWith('ruota_')) rig[k].rotation.x = ph * 2;
        body.position.y = restY + Math.sin(ph * 4) * L * 0.003;
        body.rotation.x = -0.01;
      }
      if (name === 'curva') {
        const st = Math.sin(ph) * 0.4;
        rig.sterzo_ant_sx.rotation.y = st; rig.sterzo_ant_dx.rotation.y = st;
        body.rotation.z = -st * 0.12;
        root.rotation.y = 0;
      }
    },
  };
}
