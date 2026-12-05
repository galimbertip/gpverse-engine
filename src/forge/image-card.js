// GPverse Engine · Forge — IMMAGINE DIGITALIZZATA (tipo 'immagine')
// Un'immagine acquisita (webcam, foto, scansione) diventa un asset del motore:
//   uso 'sprite'  → sagoma in piedi (cartonato) che si può fotografare, animare e mettere in scena
//   uso 'texture' → piastrella su un pavimento, per vedere come si ripete
// L'immagine viaggia DENTRO la ricetta (dataURL webp, lato max 512 px), così resta portabile.
import { THREE } from './ref.js';
import { material } from './style.js';
import { mesh, joint } from './shapes.js';

export const SCHEMA = {
  uso:     { tipo: 'scelta', valori: ['sprite', 'texture'], def: 'sprite', gruppo: 'Immagine' },
  altezza: { tipo: 'numero', min: 0.1, max: 20, passo: 0.05, def: 1.8, unita: 'm', gruppo: 'Immagine' },
  ripeti:  { tipo: 'numero', min: 1, max: 8, passo: 1, def: 3, gruppo: 'Immagine' },
  immagine:{ tipo: 'immagine', def: '', gruppo: 'Immagine', nascosto: true },
};
export const ANIM_INFO = { fermo: { durata: 1, ciclo: true }, respiro: { durata: 2.4, ciclo: true }, fluttuare: { durata: 2, ciclo: true }, giro: { durata: 2, ciclo: true } };

// le immagini decodificate restano in memoria: build() è sincrono, il caricamento no
const CACHE = new Map();
export function preloadImage(dataURL) {
  if (!dataURL) return Promise.resolve(null);
  if (CACHE.has(dataURL)) return Promise.resolve(CACHE.get(dataURL));
  return new Promise((ok, ko) => { const im = new Image(); im.onload = () => { CACHE.set(dataURL, im); ok(im); }; im.onerror = () => ko(new Error('Immagine della ricetta non leggibile')); im.src = dataURL; });
}
export function registerImage(dataURL, imgOrCanvas) { CACHE.set(dataURL, imgOrCanvas); }

export function buildImage(rcp, style = 'cartone') {
  const P = { ...Object.fromEntries(Object.entries(SCHEMA).map(([k, v]) => [k, v.def])), ...rcp };
  const root = joint('radice'), card = joint('cartonato'); root.add(card);
  const img = CACHE.get(P.immagine);
  const tex = new THREE.Texture(); tex.colorSpace = THREE.SRGBColorSpace;
  if (img) { tex.image = img; tex.needsUpdate = true; }
  else if (P.immagine) preloadImage(P.immagine).then(im => { tex.image = im; tex.needsUpdate = true; }).catch(() => {});
  const aspect = (P.pxL || img?.width || 1) / (P.pxA || img?.height || 1);
  const pixel = P.stile === 'pixel';
  if (pixel) { tex.magFilter = THREE.NearestFilter; tex.minFilter = THREE.NearestFilter; }
  if (P.uso === 'texture') {
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(P.ripeti, P.ripeti);
    const g = new THREE.PlaneGeometry(P.altezza, P.altezza).rotateX(-Math.PI / 2);
    const m = mesh(g, material(style, { color: '#ffffff', map: tex, rough: 0.9 }), 'piastrella'); m.userData.noOutline = true; card.add(m);
  } else {
    const h = P.altezza, w = h * aspect;
    const g = new THREE.PlaneGeometry(w, h).translate(0, h / 2, 0);
    const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.35, side: THREE.DoubleSide });
    mat.userData.gp = { color: '#ffffff', map: tex };
    const m = mesh(g, mat, 'sagoma'); m.userData.noOutline = true; m.userData.keepMaterial = true; m.castShadow = true;
    card.add(m);
  }
  root.userData.gp = { tipo: 'immagine', ricetta: P };
  return {
    root, rig: { cartonato: card }, anims: P.uso === 'texture' ? ['fermo'] : Object.keys(ANIM_INFO), pose(name, t) {
      card.rotation.set(0, 0, 0); card.position.set(0, 0, 0); card.scale.set(1, 1, 1);
      const ph = t * Math.PI * 2;
      if (name === 'respiro') { const s = Math.sin(ph); card.scale.set(1 - s * 0.012, 1 + s * 0.022, 1); }
      if (name === 'fluttuare') card.position.y = (Math.sin(ph) * 0.5 + 0.5) * P.altezza * 0.08;
      if (name === 'giro') card.rotation.y = ph;
    },
  };
}
