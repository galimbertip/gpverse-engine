// GPverse Engine · Forge — stili di resa e materiali
// Tutti i modelli usano materiali "nominati" (pelle, capelli, maglia…): lo stile decide come
// vengono dipinti. Stili: 'morbido' (luce realistica morbida), 'cartone' (cel a 3 toni + contorno),
// 'pixel' (cartone a bassa risoluzione, poi palette e contorno 1px nel baker), 'lowpoly' (sfaccettato).
import { THREE } from './ref.js';
import { parse } from '../color.js';
import { pbr, presetFor } from '../../core/materials.js';

let toonRamp = null;
function ramp() {
  if (toonRamp) return toonRamp;
  const data = new Uint8Array([70, 70, 70, 255, 160, 160, 160, 255, 255, 255, 255, 255]);
  toonRamp = new THREE.DataTexture(data, 3, 1, THREE.RGBAFormat);
  toonRamp.minFilter = toonRamp.magFilter = THREE.NearestFilter;
  toonRamp.needsUpdate = true;
  return toonRamp;
}

// materiale per stile. o: { color, map, metal, rough, emissive, transparent }
export function material(style, o = {}) {
  const base = { color: new THREE.Color(o.color ?? '#ffffff') };
  if (o.map) base.map = o.map;
  if (o.emissive) { base.emissive = new THREE.Color(o.emissive); base.emissiveIntensity = o.emissiveIntensity ?? 1; }
  if (o.transparent) { base.transparent = true; base.opacity = o.opacity ?? 1; }
  if (o.side) base.side = o.side;
  let m;
  if (style === 'realistico') { m = pbr({ preset: o.preset || 'plastica', colore: o.color, map: o.map, emissive: o.emissive, emissiveIntensity: o.emissiveIntensity, transparent: o.transparent, opacity: o.opacity, side: o.side }); m.userData.gp = { ...o, realistico: true, pbr: o.preset || 'plastica' }; return m; }
  if (style === 'cartone' || style === 'pixel') m = new THREE.MeshToonMaterial({ ...base, gradientMap: ramp() });
  else m = new THREE.MeshStandardMaterial({ ...base, roughness: o.rough ?? 0.75, metalness: o.metal ?? 0, flatShading: style === 'lowpoly' });
  m.userData.gp = { ...o };
  return m;
}

// converte i materiali di un modello in un altro stile (stessa forma, resa diversa)
export function restyle(root, style) {
  root.traverse(obj => {
    if (!obj.isMesh || obj.userData.gpOutline || obj.userData.keepMaterial) return;
    const old = obj.material;
    const o = old.userData.gp || { color: '#' + old.color.getHexString(), map: old.map };
    obj.material = material(style, style === 'realistico' ? { ...o, preset: presetFor(obj.name, o) } : o);
    old.dispose();
  });
  setOutline(root, style === 'cartone' ? outlineWidth(root) : 0);
}

// stile realistico: ogni pezzo prende il preset PBR adatto al suo nome (pelle, tessuto, metallo…)
export function applyRealistic(root) {
  root.traverse(obj => {
    if (!obj.isMesh || obj.userData.gpOutline || obj.userData.keepMaterial) return;
    const o = obj.material.userData.gp || {};
    if (!o.realistico) return;
    const preset = o.preset && o.preset !== 'plastica' ? o.preset : presetFor(obj.name, o);
    if (preset !== (obj.material.userData.gp.pbr)) { const old = obj.material; obj.material = material('realistico', { ...o, preset }); if (!NOSHARE.has(old)) old.dispose(); }
  });
}
const NOSHARE = new WeakSet();

// ---- contorno "a guscio rovesciato" (stile cartone) ----------------------------------------
const outlineMat = (color, width) => {
  const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(color), side: THREE.BackSide });
  m.userData.width = { value: width };
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uOutline = m.userData.width;
    sh.vertexShader = 'uniform float uOutline;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n transformed += normalize(normal) * uOutline;');
  };
  return m;
};
function outlineWidth(root) {
  const b = new THREE.Box3().setFromObject(root), s = b.getSize(new THREE.Vector3());
  return Math.max(s.x, s.y, s.z) * 0.009;
}
export function setOutline(root, width = 0, color = '#1a1222') {
  const remove = [];
  root.traverse(o => { if (o.userData.gpOutline) remove.push(o); });
  for (const o of remove) o.parent.remove(o);
  if (!width) return;
  const add = [];
  root.traverse(o => { if (o.isMesh && !o.isSkinnedMesh && !o.userData.gpOutline && !o.userData.noOutline) add.push(o); });
  for (const o of add) {
    // spessore in coordinate locali: compenso la scala del pezzo
    const sc = o.getWorldScale(new THREE.Vector3()), k = 3 / (sc.x + sc.y + sc.z);
    const c = parse(o.material.color ? '#' + o.material.color.getHexString() : '#000');
    const dark = `rgb(${c.r * 0.22 | 0},${c.g * 0.18 | 0},${c.b * 0.25 + 8 | 0})`;
    const hull = new THREE.Mesh(o.geometry, outlineMat(color === 'selettivo' ? dark : color, width * k));
    hull.userData.gpOutline = true;
    hull.castShadow = false;
    o.add(hull);
  }
}

// luci "da studio" per vedere e fotografare i modelli
export function studioLights(scene, { key = '#fff4e4', fill = '#8aa0d8', rim = '#ffffff', intensity = 1 } = {}) {
  const g = new THREE.Group(); g.name = 'luci-studio';
  const k = new THREE.DirectionalLight(key, 2.4 * intensity); k.position.set(-2.5, 4, 3.5);
  const f = new THREE.HemisphereLight(fill, '#3a2e28', 1.1 * intensity);
  const r = new THREE.DirectionalLight(rim, 1.6 * intensity); r.position.set(2.5, 2.5, -4);
  g.add(k, k.target, f, r);
  scene.add(g);
  return g;
}

// texture da canvas (colori sRGB, niente sfocature sui dettagli piccoli)
export function canvasTex(canvas, { repeat = null, nearest = false } = {}) {
  const t = new THREE.CanvasTexture(canvas);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]); }
  if (nearest) t.magFilter = THREE.NearestFilter;
  return t;
}
