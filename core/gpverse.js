// ╔══════════════════════════════════════════════════════════════════════════╗
// ║  GPverse Engine · CORE — l'unica porta d'ingresso del motore                ║
// ║  generate(richiesta) → risposta con i file pronti (PNG, SVG, sprite, .glb) ║
// ╚══════════════════════════════════════════════════════════════════════════╝
// La usano tutti allo stesso modo:
//   · l'Atelier (interfaccia web)                → import { createEngine } from '../core/gpverse.js'
//   · il servizio locale (HTTP) e la CLI          → la caricano in un browser senza finestra
//   · i tuoi programmi web (software di disegno…) → import diretto o SDK (sdk/gpverse-client.js)
//
//   import * as THREE from 'three';
//   const gp = createEngine(THREE);
//   const res = await gp.generate({ ricetta: { tipo: 'ui-pulsante', testo: 'Gioca' }, uscite: ['png', 'svg'] });
//
// Contratto completo: core/contract.js e docs/SERVIZIO.md
import { forge, MODELS } from '../src/forge/index.js';
import { normalizza, risposta, elencoTipi, famiglia, CONTRATTO } from './contract.js';
import { renderUI } from './ui/index.js';
import { buildHybrid, setBase, manifest } from './hybrid.js';
import { digitize } from '../src/acquire/digitize.js';
import { PALETTES } from '../src/color.js';
import { VERSION, STATO } from '../src/version.js';

export function createEngine(THREE, { base = '' } = {}) {
  const F = forge(THREE);
  if (base) setBase(base);
  let baker = null;
  const getBaker = () => (baker ??= new F.Baker());

  // ---- costruzione del modello: procedurale o ibrido (template .glb) ----
  async function buildModel(ricetta, stile) {
    if (ricetta.base) return buildHybrid(ricetta, stile);
    if (ricetta.immagine) await F.preloadImage(ricetta.immagine);
    return F.build(ricetta, stile);
  }

  // ---- uscite 3D ----
  async function render3D(ricetta, u, nomeBase) {
    const stile = u.stile || ricetta.stile3d || 'cartone';
    const bk = getBaker(); await bk.ready(stile);
    const pixel = { size: u.pixel || 48, palette: u.palette === 'libera' ? null : PALETTES[u.palette || 'avventura'] };
    if (u.formato === 'png') {
      const m = await buildModel(ricetta, stile);
      const { canvas, meta } = bk.bake(m, { angles: 1, frames: 1, cell: u.dimensione || 512, elevation: u.visuale ?? 15, style: stile, startAngle: (u.angolo ?? 30) * Math.PI / 180, shadow: u.ombra ?? true, pixel, anim: u.animazione || null });
      return [await pngFile(canvas, `${nomeBase}.png`, { ...meta, frames: undefined })];
    }
    if (u.formato === 'spritesheet') {
      const probe = await buildModel(ricetta, stile);
      const tutte = F.animInfo(probe), want = !u.animazione || u.animazione === 'tutte' ? tutte : tutte.filter(a => a.nome === u.animazione);
      if (!want.length) throw new Error(`Animazione "${u.animazione}" non disponibile (possibili: ${tutte.map(a => a.nome).join(', ')})`);
      const parts = [];
      for (const a of want) {
        const m = await buildModel(ricetta, stile);
        const fr = u.fotogrammi || 8;
        parts.push({ a, ...bk.bake(m, { angles: u.angoli || 8, frames: a.nome === 'fermo' && want.length > 1 ? Math.min(4, fr) : fr, cell: u.cella || 128, elevation: u.visuale ?? 20, style: stile, shadow: u.ombra ?? true, pixel, anim: a.nome, durata: a.durata }) });
      }
      const W = Math.max(...parts.map(p => p.canvas.width)), H = parts.reduce((s, p) => s + p.canvas.height, 0);
      const sheet = document.createElement('canvas'); sheet.width = W; sheet.height = H;
      const x = sheet.getContext('2d'); let y = 0;
      const meta = { motore: 'GPverse Engine ' + VERSION, stile, cella: parts[0].meta.cella, ancora: parts[0].meta.ancora, angoli: u.angoli || 8, elevazione: u.visuale ?? 20, animazioni: [] };
      for (const p of parts) { x.drawImage(p.canvas, 0, y); meta.animazioni.push({ nome: p.a.nome, y, righe: p.meta.righe, fotogrammi: p.meta.fotogrammi, fps: Math.round(p.meta.fotogrammi / p.a.durata), ciclo: p.a.ciclo, angoli: p.meta.frames.filter(f => f.fotogramma === 0).map(f => f.angolo) }); y += p.canvas.height; }
      return [await pngFile(sheet, `${nomeBase}_sprite.png`, meta), { nome: `${nomeBase}_sprite.json`, formato: 'json', testo: JSON.stringify({ ...meta, ricetta }, null, 1) }];
    }
    if (u.formato === 'glb') {
      let blob;
      if (ricetta.base) {
        const m = await buildModel(ricetta, 'realistico');
        const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
        const clips = []; // le animazioni del template restano quelle del .glb originale
        const buf = await new GLTFExporter().parseAsync(m.root, { binary: true, animations: clips });
        blob = new Blob([buf], { type: 'model/gltf-binary' });
      } else blob = await F.exportGLB({ recipe: ricetta, root: (await buildModel(ricetta, 'morbido')).root, anims: u.animazioni || null });
      return [{ nome: `${nomeBase}.glb`, formato: 'glb', base64: await blobToBase64(blob), byte: blob.size }];
    }
    if (u.formato === 'json') return [{ nome: `${nomeBase}.json`, formato: 'json', testo: JSON.stringify(ricetta, null, 1) }];
    return [];
  }

  // ---- uscite UI ----
  async function renderUIOut(ricetta, uscite) {
    const r = renderUI(ricetta), out = [];
    for (const u of uscite) {
      if (u.formato === 'svg') out.push(...r.file.filter(f => f.formato === 'svg'));
      if (u.formato === 'css') out.push(...r.file.filter(f => f.formato === 'css'));
      if (u.formato === 'json') out.push(...r.file.filter(f => f.formato === 'json'));
      if (u.formato === 'png') for (const f of r.file.filter(f => f.formato === 'svg')) out.push(await svgToPng(f, u.scala || (ricetta.tipo === 'ui-sfondo' ? 1 : 2)));
    }
    return out;
  }

  // ---- acquisizione via servizio: immagine (dataURL) → ricetta/asset ----
  async function renderAcq(ricetta, uscite) {
    const img = await loadImage(ricetta.immagine);
    const c = document.createElement('canvas'); const k = Math.min(1, 1600 / Math.max(img.width, img.height));
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    let src = c, passiScan = [];
    if (ricetta.modo === 'scansione') { const { documentFix } = await import('../src/acquire/capture.js'); const fx = documentFix(c); src = fx.canvas; passiScan = fx.passi; }
    const res = digitize(src, { bersaglio: ricetta.bersaglio, sfondo: ricetta.sfondo, tolleranza: ricetta.tolleranza, stile: ricetta.stile, sorgente: { modo: ricetta.modo, quando: new Date().toISOString(), dimensioni: { w: c.width, h: c.height } } });
    const out = [];
    const report = { passi: [...passiScan.map(p => ({ passo: 'Scansione', spiegazione: p })), ...res.passi], avvisi: res.avvisi, limiti: res.limiti, palette: res.palette.map(p => ({ colore: p.colore, peso: +p.peso.toFixed(3) })) };
    for (const u of uscite) {
      if (u.formato === 'json') out.push({ nome: `acquisizione_${ricetta.bersaglio}.json`, formato: 'json', testo: JSON.stringify({ ricetta: res.ricetta, tema: res.asset?.tema || null, rapporto: report }, null, 1) });
      if (u.formato === 'png') out.push(await pngFile(res.anteprima, `acquisizione_${ricetta.bersaglio}.png`, res.asset?.meta || {}));
    }
    return { out, report, nuovaRicetta: res.ricetta };
  }

  // ---- porta d'ingresso unica ----
  async function generate(req) {
    const t0 = performance.now(), norm = normalizza(req);
    if (!norm.ok) return risposta(norm, { ms: performance.now() - t0 });
    const { ricetta, uscite, categoria } = norm.richiesta;
    const nomeBase = [ricetta.tipo, ricetta.preset || ricetta.specie || ricetta.modello || ricetta.oggetto || ricetta.stile || ricetta.abito || ricetta.variante || ricetta.tipoSfondo || '', ricetta.seed].filter(x => x !== '' && x != null).join('_').replace(/[^\w-]+/g, '_');
    try {
      let file = [], extra = {};
      if (categoria === 'ui') file = await renderUIOut(ricetta, uscite);
      else if (categoria === 'acquisizione') { const a = await renderAcq(ricetta, uscite); file = a.out; extra = { rapporto: a.report, ricettaGenerata: a.nuovaRicetta }; }
      else for (const u of uscite) file.push(...await render3D(ricetta, u, nomeBase));
      return risposta(norm, { file, ms: performance.now() - t0, extra });
    } catch (e) {
      return risposta(norm, { errori: [e.message], ms: performance.now() - t0 });
    }
  }

  return {
    generate, buildModel, forge: F, MODELS,
    info: async () => ({ motore: 'GPverse Engine', versione: VERSION, stato: STATO, contratto: CONTRATTO, tipi: elencoTipi(), modelliBase: (await manifest()).modelli }),
    schema: (tipo) => famiglia(tipo),
  };
}

// ---- utilità browser ----------------------------------------------------------------------
function blobToBase64(blob) { return new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.readAsDataURL(blob); }); }
function canvasBlob(c) { return new Promise(ok => c.toBlob(ok, 'image/png')); }
async function pngFile(canvas, nome, meta = {}) { const b = await canvasBlob(canvas); return { nome, formato: 'png', base64: await blobToBase64(b), byte: b.size, w: canvas.width, h: canvas.height, meta }; }
function loadImage(src) { return new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ko(new Error('Immagine non leggibile')); i.src = src; }); }
export async function svgToPng(f, scala = 2) {
  const url = URL.createObjectURL(new Blob([f.testo], { type: 'image/svg+xml;charset=utf-8' }));
  try {
    const img = await loadImage(url);
    const c = document.createElement('canvas'); c.width = Math.round((f.w || img.width) * scala); c.height = Math.round((f.h || img.height) * scala);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    const ns = f.nineSlice ? Object.fromEntries(Object.entries(f.nineSlice).map(([k, v]) => [k, Math.round(v * scala)])) : null;
    return await pngFile(c, f.nome.replace(/\.svg$/, '.png'), { ...(f.meta || {}), scala, nineSlice: ns });
  } finally { URL.revokeObjectURL(url); }
}
export { CONTRATTO, VERSION };
