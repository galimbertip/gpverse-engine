// GPverse Engine · Forge — il laboratorio delle grafiche
// Una RICETTA (JSON) descrive cosa costruire; il motore costruisce il modello 3D e da lì
// ricava sprite 2D (Baker) o un file .glb animato (exportGLB).
//
//   import * as THREE from 'three';
//   import { forge } from '…/src/forge/index.js';
//   const F = forge(THREE);
//   const m = F.build({ tipo: 'umano', capelli: 'ricci', colore1: '#c00' }, 'cartone');
//   const { canvas, meta } = new F.Baker().bake(m, { angles: 8, anim: 'corsa', frames: 8 });
import { THREE, useThree } from './ref.js';
import * as human from './human.js';
import * as creature from './creature.js';
import * as vehicle from './vehicle.js';
import * as props from './props.js';
import { Baker, downloadCanvas, download } from './bake.js';
import * as image from './image-card.js';
import { migrate, validate, FORMATO } from './recipe.js';
import { restyle, setOutline, studioLights, material, applyRealistic } from './style.js';
import { rng } from '../core.js';
import { parse, rgb2hsl, hex } from '../color.js';

export const MODELS = {
  umano:    { nome: 'Personaggio', schema: human.SCHEMA, build: human.buildHuman, anims: human.ANIM_INFO },
  creatura: { nome: 'Creatura', schema: creature.SCHEMA, build: creature.buildCreature, anims: creature.ANIM_INFO, presets: creature.PRESETS },
  veicolo:  { nome: 'Veicolo', schema: vehicle.SCHEMA, build: vehicle.buildVehicle, anims: vehicle.ANIM_INFO },
  albero:   { nome: 'Albero', schema: props.TREE_SCHEMA, build: props.buildTree, anims: { fermo: { durata: 1, ciclo: true }, vento: { durata: 3, ciclo: true } } },
  roccia:   { nome: 'Roccia', schema: props.ROCK_SCHEMA, build: props.buildRock, anims: { fermo: { durata: 1, ciclo: true } } },
  edificio: { nome: 'Edificio', schema: props.BUILDING_SCHEMA, build: props.buildBuilding, anims: { fermo: { durata: 1, ciclo: true } } },
  oggetto:  { nome: 'Oggetto', schema: props.PROP_SCHEMA, build: props.buildProp, anims: { fermo: { durata: 1, ciclo: true }, rotola: { durata: 1, ciclo: true }, rimbalzo: { durata: 1, ciclo: true }, vento: { durata: 2, ciclo: true }, fiamma: { durata: 1, ciclo: true }, giro: { durata: 1.5, ciclo: true } } },
  terreno:  { nome: 'Terreno', schema: props.GROUND_SCHEMA, build: props.buildGround, anims: { fermo: { durata: 1, ciclo: true } } },
  // V.0.2.0: immagini acquisite da webcam, foto o scansione
  immagine: { nome: 'Immagine', schema: image.SCHEMA, build: image.buildImage, anims: image.ANIM_INFO, acquisita: true },
};

export function forge(T) {
  useThree(T);
  return { MODELS, build, Baker, exportGLB, randomRecipe, fromText, paletteFromImage, defaults, restyle, setOutline, studioLights, material, downloadCanvas, download, animInfo, migrate, validate, FORMATO, preloadImage: image.preloadImage, registerImage: image.registerImage };
}

export function defaults(tipo) {
  const M = MODELS[tipo];
  return { formato: FORMATO, tipo, seed: 1, ...Object.fromEntries(Object.entries(M.schema).map(([k, v]) => [k, v.def])) };
}
export function animInfo(model) {
  if (model.animInfo) return model.animInfo;
  const t = model.root.userData.gp?.tipo; const info = MODELS[t]?.anims || {};
  return model.anims.map(n => ({ nome: n, ...(info[n] || { durata: 1, ciclo: true }) }));
}

// costruisce un modello dalla ricetta
export function build(recipe, style = 'cartone') {
  recipe = migrate(recipe);                       // le ricette V.0.1.0 restano valide
  const tipo = recipe.tipo || 'umano', M = MODELS[tipo];
  if (!M) throw new Error('GPverse Forge: tipo sconosciuto ' + tipo);
  const model = M.build(recipe, style);
  model.style = style;
  model.recipe = { tipo, ...recipe };
  if (style === 'cartone') setOutline(model.root, outlineFor(model.root));
  if (style === 'realistico') applyRealistic(model.root);
  if (model.pose) model.pose('fermo', 0);
  return model;
}
function outlineFor(root) {
  const b = new THREE.Box3().setFromObject(root), s = b.getSize(new THREE.Vector3());
  return Math.max(s.x, s.y, s.z) * 0.006;
}

// ricetta casuale (stesso seme = stesso risultato)
export function randomRecipe(tipo, seed = Math.random() * 1e6 | 0) {
  const r = rng(seed), out = { formato: FORMATO, tipo, seed };
  for (const [k, v] of Object.entries(MODELS[tipo].schema)) {
    if (v.tipo === 'scelta') out[k] = r.pick(v.valori);
    else if (v.tipo === 'numero') { const x = v.min + r() * (v.max - v.min); out[k] = +(Math.round(x / v.passo) * v.passo).toFixed(3); if (v.etichette === undefined && (k === 'altezza' || k === 'lunghezza' || k === 'grandezza')) out[k] = +(v.def * (0.85 + r() * 0.3)).toFixed(2); }
    else if (v.tipo === 'immagine') continue;
    else if (v.tipo === 'colore') out[k] = v.suggeriti ? r.pick(v.suggeriti) : hex({ r: r() * 255, g: r() * 255, b: r() * 255 });
  }
  if (tipo === 'umano') { out.eta = 18 + Math.floor(r() * 22); out.testa = 1; if (out.sesso === 'donna') out.barba = 'nessuna'; }
  if (tipo === 'creatura') Object.assign(out, creature.PRESETS[out.preset]);
  if (tipo === 'edificio') { out.piani = 1 + Math.floor(r() * 3); out.larghezza = 4 + Math.round(r() * 6); out.profondita = 4 + Math.round(r() * 5); }
  if (tipo === 'terreno') { out.larghezza = out.profondita = 4; }
  return out;
}

// ---- dalla descrizione a parole (italiano) alla ricetta ----------------------------------------
const COLORI = {
  bianco: '#f4f4f4', bianca: '#f4f4f4', bianchi: '#f4f4f4', bianche: '#f4f4f4', nero: '#141414', nera: '#141414', neri: '#141414', nere: '#141414',
  rosso: '#c8202a', rossa: '#c8202a', rossi: '#b04a20', rosse: '#c8202a', blu: '#1e3c9a', azzurro: '#5aa8e0', azzurra: '#5aa8e0', celeste: '#8ac8f0',
  verde: '#2f8a3a', verdi: '#2f8a3a', giallo: '#f0c820', gialla: '#f0c820', arancione: '#f07a20', viola: '#6a2a9a', rosa: '#f08ab0', grigio: '#8a8a90', grigia: '#8a8a90', grigi: '#b8b4b0',
  marrone: '#6a4024', marroni: '#5a3a20', castani: '#5a3a20', castano: '#5a3a20', biondi: '#d8b060', biondo: '#d8b060', bionda: '#d8b060', oro: '#e8b830', dorato: '#e8b830', dorata: '#e8b830', argento: '#c8ccd4', granata: '#7a1a2a', bordeaux: '#6a1a2a', amaranto: '#8a1a3a', corvini: '#0e0a08', ramati: '#b04a20', rossicci: '#b04a20',
};
const PELLE = { chiarissima: '#f3d2bd', chiara: '#e8b896', rosea: '#f0c0a8', olivastra: '#c08a62', ambrata: '#c08a62', abbronzata: '#c08a62', scura: '#6e4a32', nera: '#4a3022', mulatta: '#9a6844', media: '#d9a27c' };
export function fromText(text, base = {}) {
  const t = ' ' + text.toLowerCase().replace(/[,.;]/g, ' ') + ' ';
  const has = (w) => t.includes(' ' + w);
  const find = (re) => { const m = t.match(re); return m ? m[1] : null; };
  const out = { ...base };
  // tipo
  if (/\b(lupo|cane|cavallo|orso|gatto|drago)\b/.test(t)) { out.tipo = 'creatura'; out.preset = t.match(/\b(lupo|cane|cavallo|orso|gatto|drago)\b/)[1]; Object.assign(out, creature.PRESETS[out.preset]); }
  else if (/\b(auto|macchina|macchinina|formula|kart|furgone|fuoristrada|jeep)\b/.test(t)) { out.tipo = 'veicolo'; out.modello = has('formula') ? 'formula' : has('kart') ? 'kart' : has('furgone') ? 'furgone' : /fuoristrada|jeep/.test(t) ? 'fuoristrada' : has('utilitaria') ? 'utilitaria' : 'sportiva'; }
  else if (/\b(albero|abete|pino|palma|betulla|salice|ciliegio|quercia)\b/.test(t)) { out.tipo = 'albero'; const s = t.match(/\b(abete|pino|palma|betulla|salice|ciliegio)\b/); out.specie = s ? s[1] : /secc/.test(t) ? 'secco' : 'latifoglia'; for (const st of ['autunno', 'inverno', 'primavera']) if (has(st)) out.stagione = st; }
  else if (/\b(roccia|masso|sasso|cristall)/.test(t)) { out.tipo = 'roccia'; out.forma = /cristall/.test(t) ? 'cristalli' : /gruppo|sassi|rocce/.test(t) ? 'gruppo' : 'masso'; }
  else if (/\b(casa|torre|capanna|tempio|palazzo|grattacielo|villa|stadio|edificio)\b/.test(t)) { out.tipo = 'edificio'; out.stile = has('torre') ? 'torre' : has('capanna') ? 'capanna' : has('tempio') ? 'tempio' : has('stadio') ? 'stadio' : /palazzo|grattacielo|moderno/.test(t) ? 'moderno' : has('villa') ? 'villa' : 'casa'; const p = find(/(\d+)\s*piani/); if (p) out.piani = +p; if (/pietra/.test(t)) out.materiale = 'pietra'; if (/mattoni/.test(t)) out.materiale = 'mattoni'; if (/legno/.test(t)) out.materiale = 'legno'; if (/vetro/.test(t)) out.materiale = 'vetro'; }
  else if (/\b(pallone|porta|panchina|cassa|barile|forziere|staccionata|lampione|cartello|falò|spada|scudo|pozione|moneta|cono|bandierina)\b/.test(t)) { out.tipo = 'oggetto'; const o = t.match(/\b(pallone|panchina|cassa|barile|forziere|staccionata|lampione|cartello|falò|spada|scudo|pozione|moneta|cono|bandierina)\b/); out.oggetto = /porta/.test(t) ? 'porta da calcio' : o ? o[1] : 'pallone'; }
  else if (/\b(campo|prato|terreno|sabbia|neve|lava|pavimento)\b/.test(t)) { out.tipo = 'terreno'; out.superficie = /calcio/.test(t) ? 'campo da calcio' : (t.match(/\b(erba|terra|ciottolato|roccia|sabbia|neve|cenere|acqua|legno|marmo|lava)\b/) || [, 'erba'])[1]; }
  else out.tipo = out.tipo || 'umano';

  if (out.tipo === 'umano') {
    if (/\b(donna|ragazza|calciatrice|signora|lei|femmina)\b/.test(t)) out.sesso = 'donna';
    if (/\b(uomo|ragazzo|calciatore|signore|maschio)\b/.test(t)) out.sesso = 'uomo';
    const h = find(/(\d[.,]\d{1,2})\s*m/) || find(/alto\s+(\d[.,]\d{1,2})/); if (h) out.altezza = parseFloat(h.replace(',', '.'));
    if (/molto alt[oa]|altissim/.test(t)) out.altezza = 1.98; else if (/\balt[oa]\b/.test(t) && !h) out.altezza = 1.90;
    if (/bass[oa]/.test(t)) out.altezza = 1.65;
    if (/magr|esile|snell/.test(t)) out.corporatura = 0.15; if (/robust|grosso|massicci|corpulent/.test(t)) out.corporatura = 0.85; if (/grass|sovrappeso/.test(t)) out.corporatura = 1;
    if (/muscol|palestrat|potente/.test(t)) out.muscoli = 0.9;
    const age = find(/(\d{2})\s*anni/); if (age) out.eta = +age; if (/anzian|vecchi/.test(t)) out.eta = 70; if (/giovan|ragazz/.test(t)) out.eta = 20;
    const pelle = find(/pelle\s+(\w+)/); if (pelle && PELLE[pelle]) out.pelle = PELLE[pelle];
    if (/carnagione (scura|nera)|di colore\b/.test(t)) out.pelle = PELLE.scura;
    const hs = t.match(/capelli\s+((?:\w+\s*){1,3})/);
    if (hs) { const w = hs[1]; for (const k of ['ricci', 'afro', 'lunghi', 'rasati', 'mossi', 'corti']) if (w.includes(k)) out.capelli = k; for (const [k, v] of Object.entries(COLORI)) if (w.split(' ').includes(k)) out.coloreCapelli = v; if (/bianchi|grigi/.test(w)) out.coloreCapelli = '#d0ccc8'; }
    if (/codino|coda di cavallo/.test(t)) out.capelli = 'coda'; if (/cresta/.test(t)) out.capelli = 'cresta'; if (/calvo|pelato/.test(t)) out.capelli = 'calvo'; if (/rasat/.test(t)) out.capelli = 'rasati';
    if (/barba folta|barbone/.test(t)) out.barba = 'folta'; else if (/barba/.test(t)) out.barba = 'corta'; if (/pizzetto/.test(t)) out.barba = 'pizzetto'; if (/baffi/.test(t)) out.barba = 'baffi';
    const eyes = find(/occhi\s+(\w+)/); if (eyes && COLORI[eyes]) out.occhi = { azzurri: '#3a6a9a' }[eyes] || COLORI[eyes];
    if (/occhi (azzurri|celesti|chiari)/.test(t)) out.occhi = '#3a7ab0'; if (/occhi verdi/.test(t)) out.occhi = '#4a7a4a';
    if (/sorrid/.test(t)) out.espressione = 'sorriso'; if (/grint|arrabbiat|deciso/.test(t)) out.espressione = 'grinta'; if (/urla|esult/.test(t)) out.espressione = 'urlo';
    if (/calci|maglia|divisa/.test(t)) out.abito = 'calcio';
    if (/armatura|cavaliere|saint|guerriero/.test(t)) out.abito = 'armatura'; if (/tunica|elf|medieval|fantasy/.test(t)) out.abito = 'tunica';
    if (/pilota|tuta di volo/.test(t)) out.abito = 'pilota'; if (/tuta(?! di volo)|ginnastica/.test(t)) out.abito = 'tuta'; if (/jeans|maglietta|casual/.test(t)) out.abito = 'casual';
    // colori della maglia: "maglia a strisce bianconere", "maglia rossa", "divisa giallorossa"
    const combos = { bianconer: ['#f4f4f4', '#141414'], rossoner: ['#c8202a', '#141414'], nerazzurr: ['#1e3c9a', '#141414'], gialloross: ['#8a1a2a', '#f0b020'], biancocelest: ['#8ac8f0', '#f4f4f4'], gialloblu: ['#1e3c9a', '#f0c820'], biancoross: ['#f4f4f4', '#c8202a'], rossoblu: ['#c8202a', '#1e3c9a'], granat: ['#7a1a2a', '#f4f4f4'], viol: ['#6a2a9a', '#f4f4f4'], azzurr: ['#3a7ae0', '#f4f4f4'] };
    for (const [k, [a, b]] of Object.entries(combos)) if (t.includes(k)) { out.colore1 = a; out.colore2 = b; out.calzettoni = a; break; }
    const shirt = t.match(/(?:maglia|divisa|maglietta|tunica|armatura|tuta)\s+((?:\w+\s*){1,4})/);
    if (shirt) { const ws = shirt[1].split(' '); const cols = ws.filter(w => COLORI[w]).map(w => COLORI[w]); if (cols[0] && !Object.keys(combos).some(k => t.includes(k))) { out.colore1 = cols[0]; out.calzettoni = cols[0]; if (cols[1]) out.colore2 = cols[1]; } }
    if (/strisce|righe verticali/.test(t)) out.motivo = 'strisce'; if (/cerchi|righe orizzontali|bande orizzontali/.test(t)) out.motivo = 'cerchi'; if (/metà|a meta/.test(t)) out.motivo = 'metà'; if (/diagonale|fascia/.test(t)) out.motivo = 'diagonale'; if (/mimetic/.test(t)) out.motivo = 'mimetico';
    const pant = t.match(/(?:pantaloncini|pantaloni|calzoncini|jeans)\s+(\w+)/); if (pant && COLORI[pant[1]]) out.pantaloni = COLORI[pant[1]];
    const sock = t.match(/calzettoni\s+(\w+)/); if (sock && COLORI[sock[1]]) out.calzettoni = COLORI[sock[1]];
    const shoe = t.match(/scarpe\s+(\w+)/); if (shoe && COLORI[shoe[1]]) out.scarpe = COLORI[shoe[1]];
    const num = find(/numero\s+(\d{1,2})/) || find(/\bn[°.]?\s?(\d{1,2})\b/); if (num) out.numero = +num;
    if (/maniche lunghe/.test(t)) out.maniche = 'lunghe'; if (/guanti|portiere/.test(t)) out.guanti = 'sì';
    if (/cartoon|testone|chibi|caricatura/.test(t)) out.testa = 1.3;
  } else {
    // colore principale per gli altri tipi
    const words = t.split(/\s+/).filter(w => COLORI[w]);
    if (words[0]) { const c = COLORI[words[0]]; if (out.tipo === 'veicolo' || out.tipo === 'oggetto' || out.tipo === 'roccia') out.colore = c; if (out.tipo === 'creatura') out.pelo = c; if (out.tipo === 'albero') out.foglie = c; if (out.tipo === 'edificio') out.muro = c; }
    if (words[1]) { const c = COLORI[words[1]]; if (out.tipo === 'veicolo' || out.tipo === 'oggetto') out.colore2 = c; if (out.tipo === 'edificio') out.coloreTetto = c; }
    const num = find(/numero\s+(\d{1,2})/); if (num && out.tipo === 'veicolo') out.numero = +num;
  }
  return out;
}

// ---- colori da una foto: palette dominante (k-means) ----------------------------------------
export function paletteFromImage(img, k = 6) {
  const c = document.createElement('canvas'), s = 64; c.width = s; c.height = Math.round(s * img.height / img.width);
  const x = c.getContext('2d'); x.drawImage(img, 0, 0, c.width, c.height);
  const d = x.getImageData(0, 0, c.width, c.height).data, px = [];
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) px.push([d[i], d[i + 1], d[i + 2]]);
  let cent = Array.from({ length: k }, (_, i) => px[Math.floor((i + 0.5) / k * px.length)]);
  for (let it = 0; it < 10; it++) {
    const sum = cent.map(() => [0, 0, 0, 0]);
    for (const p of px) { let b = 0, bd = 1e9; cent.forEach((q, j) => { const dd = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2; if (dd < bd) { bd = dd; b = j; } }); sum[b][0] += p[0]; sum[b][1] += p[1]; sum[b][2] += p[2]; sum[b][3]++; }
    cent = sum.map((q, j) => q[3] ? [q[0] / q[3], q[1] / q[3], q[2] / q[3]] : cent[j]);
    cent.counts = sum.map(q => q[3]);
  }
  return cent.map((q, j) => ({ colore: hex({ r: q[0], g: q[1], b: q[2] }), peso: (cent.counts?.[j] || 0) / px.length, ...rgb2hsl({ r: q[0], g: q[1], b: q[2] }) })).sort((a, b) => b.peso - a.peso);
}

// ---- esportazione .glb con le animazioni campionate ---------------------------------------------
export async function exportGLB(model, { anims = null, fps = 24 } = {}) {
  const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
  // copia "pulita": niente contorni, materiali standard (il formato glTF non conosce il cel)
  const tipo = model.recipe?.tipo || model.root.userData.gp?.tipo;
  const clean = build(model.recipe || { tipo }, 'morbido');
  clean.root.name = (tipo || 'modello') + '_gpverse';
  // nomi unici (glTF collega le animazioni ai nodi per nome)
  const seen = {}; clean.root.traverse(o => { const n = o.name || 'nodo'; seen[n] = (seen[n] || 0) + 1; o.name = seen[n] > 1 ? n + '_' + seen[n] : n; });
  const clips = [];
  const list = (anims || clean.anims).filter(n => n);
  const info = MODELS[tipo]?.anims || {};
  const nodes = []; clean.root.traverse(o => { if (o.userData.joint || o === clean.root || o.isMesh) nodes.push(o); });
  for (const name of list) {
    const dur = info[name]?.durata || 1, frames = Math.max(2, Math.round(dur * fps));
    const tracks = new Map();
    for (let f = 0; f <= frames; f++) {
      clean.pose?.(name, (f % frames) / frames);
      for (const o of nodes) {
        const k = o.uuid;
        if (!tracks.has(k)) tracks.set(k, { o, t: [], q: [], p: [], s: [] });
        const tr = tracks.get(k); tr.t.push(f / fps); tr.q.push(...o.quaternion.toArray()); tr.p.push(...o.position.toArray()); tr.s.push(...o.scale.toArray());
      }
    }
    const kt = [];
    for (const { o, t, q, p, s } of tracks.values()) {
      const moves = (arr, n) => { for (let i = n; i < arr.length; i++) if (Math.abs(arr[i] - arr[i % n]) > 1e-5) return true; return false; };
      if (!o.name) o.name = 'nodo_' + o.id;
      if (moves(q, 4)) kt.push(new THREE.QuaternionKeyframeTrack(o.name + '.quaternion', t, q));
      if (moves(p, 3)) kt.push(new THREE.VectorKeyframeTrack(o.name + '.position', t, p));
      if (moves(s, 3)) kt.push(new THREE.VectorKeyframeTrack(o.name + '.scale', t, s));
    }
    if (kt.length) clips.push(new THREE.AnimationClip(name, frames / fps, kt));
  }
  clean.pose?.('fermo', 0);
  clean.root.userData = { gpverse: { motore: 'GPverse Engine', ricetta: model.recipe } };
  const exp = new GLTFExporter();
  const buf = await exp.parseAsync(clean.root, { binary: true, animations: clips, onlyVisible: true });
  return new Blob([buf], { type: 'model/gltf-binary' });
}

export { THREE };
