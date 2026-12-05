// GPverse Engine · core — MATERIALI PBR (fisicamente credibili)
// Preset: pelle · tessuto · capelli · cuoio · gomma · plastica · metallo · oro · vetro · legno ·
// pietra · fogliame · smalto. Ogni preset ha rugosità, metallicità, "sheen" (velluto dei tessuti),
// trasparenza e una mappa normale procedurale (pori, trama, venature) generata qui, senza file esterni.
// Lo stile "realistico" applica questi preset a tutti i modelli del motore, ricette V.0.1.0 comprese.
import { THREE } from '../src/forge/ref.js';
import { noise2D } from '../src/core.js';

export const PRESET = {
  pelle:    { roughness: 0.55, metalness: 0, sheen: 0.12, sheenColor: '#ff9a8a', sheenRoughness: 0.6, clearcoat: 0.05, normal: 'pori', normalScale: 0.18 },
  tessuto:  { roughness: 0.88, metalness: 0, sheen: 0.3, sheenRoughness: 0.5, normal: 'trama', normalScale: 0.18 },
  capelli:  { roughness: 0.48, metalness: 0, sheen: 0.45, sheenRoughness: 0.3, anisotropy: 0.6, normal: 'fili', normalScale: 0.6 },
  cuoio:    { roughness: 0.55, metalness: 0, clearcoat: 0.25, clearcoatRoughness: 0.5, normal: 'grana', normalScale: 0.3 },
  gomma:    { roughness: 0.9, metalness: 0, normal: 'grana', normalScale: 0.15 },
  plastica: { roughness: 0.38, metalness: 0, clearcoat: 0.35, clearcoatRoughness: 0.25 },
  metallo:  { roughness: 0.3, metalness: 1, normal: 'spazzolato', normalScale: 0.12 },
  oro:      { roughness: 0.22, metalness: 1, colore: '#e8b84a' },
  vetro:    { roughness: 0.04, metalness: 0, transmission: 0.92, thickness: 0.2, ior: 1.5 },
  legno:    { roughness: 0.72, metalness: 0, normal: 'venature', normalScale: 0.45 },
  pietra:   { roughness: 0.92, metalness: 0, normal: 'roccia', normalScale: 0.9 },
  fogliame: { roughness: 0.7, metalness: 0, sheen: 0.4, sheenRoughness: 0.6, normal: 'roccia', normalScale: 0.4 },
  smalto:   { roughness: 0.18, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.08 },
};

// ---- mappe normali procedurali (cache per tipo) ------------------------------------------
const NCACHE = new Map();
export function normalMap(kind, size = 256) {
  const key = kind + size;
  if (NCACHE.has(key)) return NCACHE.get(key);
  const n = noise2D(kind.length * 31 + 7), Hh = new Float32Array(size * size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = x / size, v = y / size; let h = 0;
    switch (kind) {
      case 'pori': h = n.fbm(u * 64, v * 64, { period: 64, octaves: 2 }) * 0.6 + n(u * 160, v * 160, 160) * 0.4; break;
      case 'trama': h = (Math.sin(u * size * 0.9) * 0.5 + 0.5) * ((Math.floor(v * size / 3.5) % 2) ? 1 : 0.4) + (Math.sin(v * size * 0.9) * 0.5 + 0.5) * ((Math.floor(u * size / 3.5) % 2) ? 0.4 : 1) + n(u * 90, v * 90, 90) * 0.3; break;
      case 'fili': h = n.fbm(u * 120, v * 4, { period: 0, octaves: 3 }); break;
      case 'grana': h = n.cells(u * 40, v * 40, 40).edge * 2 + n(u * 120, v * 120, 120) * 0.2; break;
      case 'spazzolato': h = n(u * 300, v * 3) * 0.5 + n(u * 900, v * 8) * 0.5; break;
      case 'venature': h = Math.sin((u * 6 + n.fbm(u * 3, v * 12, { octaves: 4 }) * 3) * Math.PI * 2) * 0.5 + 0.5; break;
      case 'roccia': h = n.fbm(u * 8, v * 8, { period: 8, octaves: 5 }) + n.ridged(u * 6, v * 6, { period: 6, octaves: 3 }) * 0.5; break;
      default: h = 0.5;
    }
    Hh[y * size + x] = h;
  }
  const c = document.createElement('canvas'); c.width = c.height = size;
  const x2 = c.getContext('2d'), im = x2.createImageData(size, size), d = im.data;
  const at = (x, y) => Hh[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const dx = (at(x + 1, y) - at(x - 1, y)) * 2, dy = (at(x, y + 1) - at(x, y - 1)) * 2;
    const l = Math.hypot(dx, dy, 1), k = (y * size + x) * 4;
    d[k] = (-dx / l * 0.5 + 0.5) * 255; d[k + 1] = (-dy / l * 0.5 + 0.5) * 255; d[k + 2] = (1 / l * 0.5 + 0.5) * 255; d[k + 3] = 255;
  }
  x2.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.NoColorSpace;
  NCACHE.set(key, t);
  return t;
}

// crea un materiale fisico. o: { preset, colore, map, texture(dataURL), ripeti, emissive }
export function pbr(o = {}) {
  const P = PRESET[o.preset] || PRESET.plastica;
  const m = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(o.colore || P.colore || '#ffffff'),
    roughness: o.roughness ?? P.roughness, metalness: o.metalness ?? P.metalness,
    sheen: P.sheen || 0, sheenRoughness: P.sheenRoughness ?? 0.5, sheenColor: new THREE.Color(P.sheenColor || o.colore || '#ffffff'),
    clearcoat: P.clearcoat || 0, clearcoatRoughness: P.clearcoatRoughness ?? 0.2,
    transmission: P.transmission || 0, thickness: P.thickness || 0, ior: P.ior ?? 1.5,
    anisotropy: P.anisotropy || 0,
  });
  if (o.map) m.map = o.map;
  if (o.texture) { const t = new THREE.TextureLoader().load(o.texture); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; if (o.ripeti) t.repeat.set(o.ripeti, o.ripeti); m.map = t; }
  if (P.normal) { m.normalMap = normalMap(P.normal); const s = (o.normalScale ?? P.normalScale ?? 0.3); m.normalScale = new THREE.Vector2(s, s); }
  if (o.emissive) { m.emissive = new THREE.Color(o.emissive); m.emissiveIntensity = o.emissiveIntensity ?? 1; }
  if (o.transparent) { m.transparent = true; m.opacity = o.opacity ?? 1; }
  if (o.side) m.side = o.side;
  m.userData.gp = { ...o, pbr: o.preset };
  return m;
}

// quale preset per un pezzo di modello V.0.1.0 (dal nome del pezzo e dalle sue proprietà)
export function presetFor(name = '', gp = {}) {
  const n = name.toLowerCase();
  if (gp.metal > 0.5) return gp.color && /#(e|f|d)[89a-f]/i.test(gp.color) ? 'oro' : 'metallo';
  if (/capell|barba|ricc|cresta|ciocca|criniera/.test(n)) return 'capelli';
  if (/testa|naso|orecchio|mano|pollice|cranio|muso/.test(n)) return n.includes('cranio') || n.includes('muso') ? 'tessuto' : 'pelle';
  if (/torace|bacino|braccio|avambraccio|coscia|stinco|collo|gonna|petto/.test(n)) return 'tessuto';
  if (/piede|suola|zoccolo|scarp/.test(n)) return 'cuoio';
  if (/gomma/.test(n)) return 'gomma';
  if (/vetri|visiera|faro|stop/.test(n)) return n.includes('vetri') || n.includes('visiera') ? 'vetro' : 'smalto';
  if (/cerchio|raggio|palo|traversa|traliccio|serratura|fascia|umbone|elsa|lama|punta/.test(n)) return 'metallo';
  if (/tronco|ramo|radice|legna|asse|schienale|cassa|coperchio|barile|paletto|tavola|cartello/.test(n)) return 'legno';
  if (/fogliame|rami|fronda|erba/.test(n)) return 'fogliame';
  if (/roccia|spuntone|pietra|muro|merlo|colonna|basamento|gradino/.test(n)) return 'pietra';
  if (/scocca|casco|alettone|pance/.test(n)) return 'smalto';
  if (/occhio|pupilla|cristallo/.test(n)) return 'smalto';
  return 'plastica';
}

// ambiente di luce (riflessi morbidi) per lo stile realistico
let ENV = null;
export async function studioEnvironment(renderer) {
  if (ENV) return ENV;
  const { RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js');
  const pm = new THREE.PMREMGenerator(renderer);
  ENV = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  pm.dispose();
  return ENV;
}
