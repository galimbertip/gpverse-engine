// GPverse Engine · core — MOTORE IBRIDO: modelli base scolpiti (.glb) + ricetta
//
// Un "template" è un modello .glb ben fatto (scolpito in Blender, esportato da MakeHuman, comprato
// o con licenza libera) descritto in templates/manifest.json. La ricetta ci aggiunge sopra:
//   · colori e materiali PBR per "slot" (pelle, capelli, maglia, pantaloni, calzettoni, scarpe, occhi…)
//   · texture acquisite (webcam/foto/scansione) sugli slot
//   · proporzioni: altezza, corporatura (morph target se ci sono, altrimenti scala delle ossa)
//   · animazioni: quelle dentro il .glb, oppure quelle procedurali GPverse mappate sulle ossa
// Il risultato è un "modello" identico a quelli procedurali: si fotografa in sprite e si esporta .glb.
//
// Ricetta:
//   { "tipo": "umano", "base": { "template": "gpverse-umano-base" },
//     "pelle": "#c08a62", "colore1": "#f4f4f4",
//     "materiali": { "maglia": { "preset": "tessuto", "texture": "data:image/webp;base64,…", "ripeti": 1 } } }
import { THREE } from '../src/forge/ref.js';
import { pbr } from './materials.js';
import { material as styleMaterial, setOutline } from '../src/forge/style.js';
import { poseHuman, ANIM_INFO as HUMAN_ANIMS } from '../src/forge/human.js';

// slot standard: parti del nome di mesh/materiale che li identificano (minuscole, IT + EN)
export const SLOT = {
  pelle:      { parole: ['skin', 'body', 'pelle', 'testa', 'head', 'face', 'mano', 'hand', 'naso', 'orecchio', 'collo', 'neck'], chiave: 'pelle', preset: 'pelle' },
  capelli:    { parole: ['hair', 'capell', 'barba', 'beard', 'brow', 'ricc', 'cresta', 'ciocca'], chiave: 'coloreCapelli', preset: 'capelli' },
  occhi:      { parole: ['eye', 'iris', 'occhi'], chiave: 'occhi', preset: 'smalto' },
  maglia:     { parole: ['shirt', 'top', 'jersey', 'torso', 'torace', 'maglia', 'braccio', 'chest'], chiave: 'colore1', preset: 'tessuto' },
  pantaloni:  { parole: ['pants', 'short', 'trouser', 'bacino', 'pantal', 'coscia', 'hips', 'legs'], chiave: 'pantaloni', preset: 'tessuto' },
  calzettoni: { parole: ['sock', 'stinco', 'calz'], chiave: 'calzettoni', preset: 'tessuto' },
  scarpe:     { parole: ['shoe', 'boot', 'piede', 'scarp', 'suola', 'foot'], chiave: 'scarpe', preset: 'cuoio' },
  metallo:    { parole: ['metal', 'armor', 'armatura', 'spallaccio'], chiave: 'colore2', preset: 'metallo' },
};

// ossa standard Mixamo / Unity Humanoid → giunti GPverse (riconosciute in automatico)
// Nota: con questi scheletri usa preferibilmente le animazioni contenute nel .glb; il passaggio
// delle animazioni procedurali GPverse su ossa con assi diversi è sperimentale.
export const OSSA_MIXAMO = {
  bacino: 'Hips', busto: 'Spine1', collo: 'Neck', testa: 'Head',
  spalla_sx: 'LeftArm', gomito_sx: 'LeftForeArm', polso_sx: 'LeftHand', spalla_dx: 'RightArm', gomito_dx: 'RightForeArm', polso_dx: 'RightHand',
  anca_sx: 'LeftUpLeg', ginocchio_sx: 'LeftLeg', caviglia_sx: 'LeftFoot', anca_dx: 'RightUpLeg', ginocchio_dx: 'RightLeg', caviglia_dx: 'RightFoot',
};

let MANIFEST = null, BASE = '';
const CACHE = new Map();
export function setBase(url) { BASE = url.endsWith('/') ? url : url + '/'; }
export async function manifest() {
  if (MANIFEST) return MANIFEST;
  try { MANIFEST = await (await fetch(BASE + 'templates/manifest.json')).json(); }
  catch { MANIFEST = { modelli: [] }; }
  return MANIFEST;
}
export async function templateInfo(id) {
  const m = await manifest();
  const t = m.modelli.find(x => x.id === id);
  if (!t) throw new Error(`Modello base "${id}" non trovato in templates/manifest.json (disponibili: ${m.modelli.map(x => x.id).join(', ') || 'nessuno'})`);
  return t;
}
async function loadGLB(url) {
  if (CACHE.has(url)) return CACHE.get(url);
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const p = new GLTFLoader().loadAsync(url).catch(e => { CACHE.delete(url); throw new Error(`Modello base non caricato (${url}): ${e.message}`); });
  CACHE.set(url, p);
  return p;
}

// costruisce un modello ibrido (asincrono: deve caricare il .glb)
export async function buildHybrid(recipe, style = 'realistico') {
  const ref = recipe.base || {};
  const info = ref.template ? await templateInfo(ref.template) : { id: 'esterno', file: ref.url, tipo: recipe.tipo };
  if (!info.file) throw new Error('"base" deve indicare "template" (id del manifest) o "url" di un .glb');
  const gltf = await loadGLB(/^(https?:|data:|\/)/.test(info.file) ? info.file : BASE + info.file);
  const { clone } = await import('three/addons/utils/SkeletonUtils.js');
  const scene = clone(gltf.scene);
  const root = new THREE.Group(); root.name = 'radice'; root.add(scene);
  const avvisi = [];

  // ---- materiali per slot ----
  const slotOf = (obj) => {
    const custom = info.slot || {};
    const names = [obj.name, obj.material?.name, obj.parent?.name].filter(Boolean).join(' ').toLowerCase();
    for (const [slot, words] of Object.entries(custom)) if (words.some(w => names.includes(w.toLowerCase()))) return slot;
    for (const [slot, d] of Object.entries(SLOT)) if (d.parole.some(w => names.includes(w))) return slot;
    return null;
  };
  const used = new Set();
  scene.traverse(obj => {
    if (!obj.isMesh) return;
    obj.castShadow = obj.receiveShadow = true;
    const slot = slotOf(obj), d = slot ? SLOT[slot] : null, over = (recipe.materiali || {})[slot] || {};
    if (slot) used.add(slot);
    const old = obj.material;
    const colore = over.colore || (d && recipe[d.chiave]) || (old.color ? '#' + old.color.getHexString() : '#cccccc');
    // la mesh "pelle" del template può essere anche maglia/pantaloni dipinti: se ha una sua texture la teniamo
    const map = over.texture ? null : old.map || null;
    const tinted = map && !over.colore && !(d && recipe[d.chiave]) ? '#ffffff' : colore;
    if (style === 'realistico') obj.material = pbr({ preset: over.preset || d?.preset || 'plastica', colore: tinted, map, texture: over.texture, ripeti: over.ripeti });
    else obj.material = styleMaterial(style === 'pixel' ? 'pixel' : style, { color: tinted, map, metal: d?.preset === 'metallo' ? 0.8 : 0 });
    if (obj.isSkinnedMesh) obj.material.skinning = true;
    obj.material.name = old.name;
  });
  if (recipe.materiali) for (const k of Object.keys(recipe.materiali)) if (!used.has(k)) avvisi.push(`slot "${k}" non presente nel modello base`);

  // ---- proporzioni ----
  const box = new THREE.Box3().setFromObject(scene), size = box.getSize(new THREE.Vector3());
  const baseH = info.altezzaBase || size.y || 1;
  if (recipe.altezza && (recipe.tipo === 'umano' || info.tipo === 'umano')) root.scale.setScalar(recipe.altezza / baseH);
  const bones = {}; scene.traverse(o => { if (o.isBone || o.userData?.joint || o.type === 'Object3D' || o.isGroup) bones[o.name] = bones[o.name] || o; });
  // (le ossa si cercano dopo aver letto il manifest)
  const map = { ...(info.ossa || {}) };
  // scheletro Mixamo (anche con prefisso "mixamorig:" o "mixamorig_")
  const mixName = (n) => Object.keys(bones).find(b => b.replace(/^mixamorig[:_]?/i, '') === n);
  if (!Object.keys(map).length && mixName('Hips')) for (const [j, n] of Object.entries(OSSA_MIXAMO)) { const b = mixName(n); if (b) map[j] = b; }
  for (const j of ['bacino', 'busto', 'collo', 'testa']) if (!map[j] && bones[j]) map[j] = j;
  for (const s of ['sx', 'dx']) for (const j of ['spalla', 'gomito', 'polso', 'anca', 'ginocchio', 'caviglia']) if (!map[`${j}_${s}`] && bones[`${j}_${s}`]) map[`${j}_${s}`] = `${j}_${s}`;
  const c = recipe.corporatura;
  if (typeof c === 'number') {
    let morphed = false;
    scene.traverse(o => {
      if (!o.morphTargetDictionary) return;
      for (const [k, name] of Object.entries(info.morph || { corporatura: 'corporatura', muscoli: 'muscoli' })) {
        const i = o.morphTargetDictionary[name]; if (i === undefined || typeof recipe[k] !== 'number') continue;
        o.morphTargetInfluences[i] = recipe[k]; morphed = true;
      }
    });
    if (!morphed) for (const j of ['busto', 'bacino', 'anca_sx', 'anca_dx', 'spalla_sx', 'spalla_dx']) { const b = bones[map[j]]; if (b) { const k = 1 + (c - 0.45) * 0.28; b.scale.x *= k; b.scale.z *= k; } }
  }
  if (recipe.testa && bones[map.testa]) bones[map.testa].scale.multiplyScalar(recipe.testa);

  // ---- animazioni ----
  const mixer = new THREE.AnimationMixer(scene), clips = {};
  for (const cl of gltf.animations || []) clips[cl.name] = cl;
  const canRetarget = (info.tipo || recipe.tipo) === 'umano' && map.bacino && map.anca_sx;
  const proxies = {}, rest = {};
  if (canRetarget) for (const [j, bn] of Object.entries(map)) { const b = bones[bn]; if (!b) continue; const p = new THREE.Object3D(); p.position.copy(b.position); proxies[j] = p; rest[j] = { q: b.quaternion.clone(), p: b.position.clone() }; }
  const hipY = rest.bacino?.p.y ?? 1, H = baseH;
  const animNames = [...new Set([...Object.keys(clips), ...(canRetarget ? Object.keys(HUMAN_ANIMS) : [])])];
  if (!animNames.includes('fermo')) animNames.unshift('fermo');
  const animInfo = animNames.map(n => ({ nome: n, durata: clips[n]?.duration || HUMAN_ANIMS[n]?.durata || 1, ciclo: HUMAN_ANIMS[n]?.ciclo ?? true }));
  let current = null;
  function pose(name, t) {
    if (clips[name]) {
      if (current?.name !== name) { mixer.stopAllAction(); current = { name, action: mixer.clipAction(clips[name]) }; current.action.play(); }
      mixer.setTime(t * clips[name].duration);
      return;
    }
    if (current) { mixer.stopAllAction(); current = null; }
    if (!canRetarget) return;
    poseHuman(proxies, name, t, { H, hipY });
    for (const [j, p] of Object.entries(proxies)) {
      const b = bones[map[j]]; if (!b) continue;
      b.quaternion.copy(rest[j].q).multiply(p.quaternion);
      if (j === 'bacino') b.position.copy(rest[j].p).add(new THREE.Vector3(p.position.x - rest[j].p.x, p.position.y - hipY, 0));
    }
  }
  if (style === 'cartone') { const b2 = new THREE.Box3().setFromObject(root), s2 = b2.getSize(new THREE.Vector3()); setOutline(root, Math.max(s2.x, s2.y, s2.z) * 0.006); }
  root.userData.gp = { tipo: info.tipo || recipe.tipo, ricetta: recipe, template: info.id };
  const model = { root, rig: proxies, anims: animNames, animInfo, pose, style, recipe, avvisi, template: info };
  pose('fermo', 0);
  return model;
}
