// GPverse Engine · CONTRATTO del servizio (richiesta → risposta)
// Puro JavaScript: lo usano il browser (Atelier), il servizio Node, la CLI e l'SDK.
//
// RICHIESTA
// {
//   "gpverse": 1,                         // versione del contratto
//   "id": "facoltativo, torna uguale nella risposta",
//   "ricetta": { "tipo": "umano", … },    // ricetta formato 2 (accetta anche le V.0.1.0)
//   "uscite": [                           // cosa vuoi indietro (facoltativo: c'è un default per tipo)
//     { "formato": "png", "dimensione": 512, "stile": "cartone", "visuale": 20 },
//     { "formato": "spritesheet", "angoli": 8, "animazione": "corsa", "fotogrammi": 8, "cella": 128 },
//     { "formato": "glb" }, { "formato": "svg" }, { "formato": "css" }, { "formato": "json" }
//   ]
// }
// RISPOSTA
// { "gpverse": 1, "id", "ok": true, "motore": "V.0.2.0", "ms": 812,
//   "ricetta": { …normalizzata… }, "avvisi": [], "errori": [],
//   "file": [ { "nome": "umano_corsa.png", "formato": "png", "mime": "image/png", "base64": "…", "byte": 12345, "w": 1024, "h": 1024, "meta": {…} },
//             { "nome": "tema.css", "formato": "css", "mime": "text/css", "testo": "…" } ] }
import { MODELS } from '../src/forge/index.js';
import { validate, FORMATO } from '../src/forge/recipe.js';
import { UI_FAMILIES, UI_ALIAS } from './ui/index.js';
import { VERSION } from '../src/version.js';

export const CONTRATTO = 1;

// nomi accettati anche in inglese, per i software esterni
export const ALIAS = {
  character: 'umano', personaggio: 'umano', human: 'umano', creature: 'creatura', animal: 'creatura', vehicle: 'veicolo', car: 'veicolo',
  tree: 'albero', rock: 'roccia', building: 'edificio', prop: 'oggetto', object: 'oggetto', terrain: 'terreno', ground: 'terreno', image: 'immagine',
  capture: 'acquisizione', acquire: 'acquisizione', digitize: 'acquisizione', ...UI_ALIAS,
};
export const ACQUISIZIONE = {
  nome: 'Digitalizza un\'immagine',
  schema: {
    immagine: { tipo: 'immagine', def: '', gruppo: 'Acquisizione' },
    bersaglio: { tipo: 'scelta', valori: ['personaggio', 'sprite', 'oggetto', 'veicolo', 'creatura', 'texture', 'tema-ui'], def: 'personaggio', gruppo: 'Acquisizione' },
    modo: { tipo: 'scelta', valori: ['foto', 'scansione', 'webcam'], def: 'foto', gruppo: 'Acquisizione' },
    sfondo: { tipo: 'scelta', valori: ['auto', 'tieni'], def: 'auto', gruppo: 'Acquisizione' },
    tolleranza: { tipo: 'numero', min: 0.04, max: 0.4, passo: 0.01, def: 0.16, gruppo: 'Acquisizione' },
    stile: { tipo: 'scelta', valori: ['originale', 'cartone', 'pixel'], def: 'originale', gruppo: 'Acquisizione' },
  },
};

// formati: chi li può produrre
export const FORMATI = {
  svg: { mime: 'image/svg+xml', testo: true, puro: true },
  css: { mime: 'text/css', testo: true, puro: true },
  json: { mime: 'application/json', testo: true, puro: true },
  png: { mime: 'image/png', puro: false },            // serve il renderer (browser o servizio headless)
  spritesheet: { mime: 'image/png', puro: false },
  glb: { mime: 'model/gltf-binary', puro: false },
};

export function famiglia(tipo) {
  if (UI_FAMILIES[tipo]) return { categoria: 'ui', ...UI_FAMILIES[tipo], uscite: ['svg', 'png', 'css', 'json'], predefinite: [{ formato: 'svg' }, { formato: 'png' }, { formato: 'css' }] };
  if (tipo === 'acquisizione') return { categoria: 'acquisizione', ...ACQUISIZIONE, uscite: ['json', 'png'], predefinite: [{ formato: 'json' }, { formato: 'png' }] };
  const M = MODELS[tipo];
  if (M) return { categoria: '3d', nome: M.nome, schema: M.schema, animazioni: Object.keys(M.anims || {}), uscite: ['png', 'spritesheet', 'glb', 'json'], predefinite: [{ formato: 'png' }, { formato: 'json' }] };
  return null;
}
export function elencoTipi() {
  const tipi = [...Object.keys(MODELS), ...Object.keys(UI_FAMILIES), 'acquisizione'];
  return tipi.map(t => { const f = famiglia(t); return { tipo: t, nome: f.nome, categoria: f.categoria, uscite: f.uscite, animazioni: f.animazioni || [] }; });
}

// controlla e completa una richiesta. Non genera nulla.
export function normalizza(req) {
  const errori = [], avvisi = [];
  if (!req || typeof req !== 'object') return { ok: false, errori: ['Richiesta vuota o non JSON'], avvisi, richiesta: null };
  if (req.gpverse && req.gpverse > CONTRATTO) errori.push(`Contratto ${req.gpverse} più nuovo di questo motore (${CONTRATTO})`);
  let r = req.ricetta;
  if (!r || typeof r !== 'object') return { ok: false, errori: ['Manca "ricetta"'], avvisi, richiesta: null };
  const tipo = ALIAS[r.tipo] || r.tipo;
  const fam = famiglia(tipo);
  if (!fam) return { ok: false, errori: [`Tipo "${r.tipo}" sconosciuto. Tipi disponibili: ${elencoTipi().map(t => t.tipo).join(', ')}`], avvisi, richiesta: null };
  if (tipo !== r.tipo) avvisi.push(`tipo "${r.tipo}" interpretato come "${tipo}"`);
  // valori predefiniti + controllo dei campi
  const def = Object.fromEntries(Object.entries(fam.schema).map(([k, v]) => [k, v.def]));
  // famiglie con preset (es. creatura "cavallo"): i valori del preset vengono prima dei predefiniti
  const pres = MODELS[tipo]?.presets?.[r.preset];
  if (pres) Object.assign(def, pres);
  const v = validate({ formato: FORMATO, seed: 1, ...def, ...r, tipo }, fam.schema);
  errori.push(...v.errori); avvisi.push(...v.avvisi);
  for (const k of Object.keys(r)) if (!(k in fam.schema) && !['tipo', 'formato', 'seed', 'sorgente', 'riferimento', 'base', 'materiali', 'qualita', 'palette', 'colori', 'superficie', 'coloreIcona', 'pxL', 'pxA', 'stile', 'uso', 'font'].includes(k)) avvisi.push(`campo "${k}" ignorato: non fa parte di "${tipo}"`);
  if (tipo === 'acquisizione' && !/^data:image\//.test(r.immagine || '')) errori.push('Per "acquisizione" serve "immagine" come dataURL (data:image/png;base64,…)');
  // uscite
  let uscite = Array.isArray(req.uscite) && req.uscite.length ? req.uscite : fam.predefinite;
  uscite = uscite.map(u => (typeof u === 'string' ? { formato: u } : u)).filter(u => {
    if (!fam.uscite.includes(u.formato)) { avvisi.push(`formato "${u.formato}" non disponibile per "${tipo}" (possibili: ${fam.uscite.join(', ')})`); return false; }
    return true;
  });
  if (!uscite.length) errori.push('Nessuna uscita valida richiesta');
  const pura = uscite.every(u => FORMATI[u.formato].puro) && fam.categoria !== 'acquisizione';
  return { ok: errori.length === 0, errori, avvisi, richiesta: { gpverse: CONTRATTO, id: req.id ?? null, ricetta: v.ricetta, uscite, categoria: fam.categoria, pura } };
}

export function risposta(norm, { file = [], errori = [], avvisi = [], ms = 0, extra = {} } = {}) {
  return {
    gpverse: CONTRATTO, id: norm?.richiesta?.id ?? null, ok: (norm?.ok ?? false) && errori.length === 0, motore: VERSION, ms: Math.round(ms),
    ricetta: norm?.richiesta?.ricetta ?? null, avvisi: [...(norm?.avvisi || []), ...avvisi], errori: [...(norm?.errori || []), ...errori],
    file: file.map(f => ({ ...f, mime: f.mime || FORMATI[f.formato === 'spritesheet' ? 'png' : f.formato]?.mime || 'application/octet-stream', byte: f.byte ?? (f.testo ? new TextEncoder().encode(f.testo).length : f.base64 ? Math.floor(f.base64.length * 3 / 4) : 0) })),
    ...extra,
  };
}
