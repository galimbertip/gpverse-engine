#!/usr/bin/env node
// GPverse Engine · CLI
//   npx gpverse tipi
//   npx gpverse schema ui-pulsante
//   npx gpverse genera ricetta.json [--uscite png,svg,glb] [--cartella ./asset] [--stile realistico]
//   npx gpverse genera '{"tipo":"ui-icona","nomi":"casa,cerca","stile":"badge"}' --uscite svg,png
//   npx gpverse acquisisci foto.jpg --bersaglio personaggio [--modo scansione]
//   npx gpverse servizio [--porta 7777]
//   npx gpverse mcp
// Senza "--cartella" i file vanno in ./gpverse-asset
import fs from 'node:fs';
import path from 'node:path';
import { createServer } from './server.js';
import { generaPuro, normalizza, elencoTipi, famiglia } from '../core/node.js';
import { VERSION } from '../src/version.js';

const [, , cmd, ...rest] = process.argv;
const opt = {}, pos = [];
for (let i = 0; i < rest.length; i++) { if (rest[i].startsWith('--')) { const k = rest[i].slice(2); opt[k] = rest[i + 1] && !rest[i + 1].startsWith('--') ? rest[++i] : true; } else pos.push(rest[i]); }
const out = (s) => process.stdout.write(s + '\n');
const fail = (s) => { process.stderr.write('✘ ' + s + '\n'); process.exit(1); };

function leggiRicetta(arg) {
  if (!arg) fail('Indica una ricetta: file .json oppure JSON tra apici');
  if (arg === '-') return JSON.parse(fs.readFileSync(0, 'utf8'));
  if (arg.trim().startsWith('{')) return JSON.parse(arg);
  if (!fs.existsSync(arg)) fail('File non trovato: ' + arg);
  return JSON.parse(fs.readFileSync(arg, 'utf8'));
}
function uscite(def) {
  if (!opt.uscite) return def;
  return String(opt.uscite).split(',').map(f => ({ formato: f.trim(), ...(opt.stile ? { stile: opt.stile } : {}), ...(opt.angoli ? { angoli: +opt.angoli } : {}), ...(opt.animazione ? { animazione: opt.animazione } : {}), ...(opt.dimensione ? { dimensione: +opt.dimensione } : {}), ...(opt.cella ? { cella: +opt.cella } : {}), ...(opt.visuale ? { visuale: +opt.visuale } : {}) }));
}
async function esegui(req) {
  const n = normalizza(req);
  let res;
  if (n.ok && n.richiesta.pura) res = generaPuro(req);
  else if (!n.ok) res = generaPuro(req);
  else {
    const s = await createServer({ porta: 0, log: () => {} });          // server interno temporaneo per il renderer
    try { res = await s.renderer().generate(req); } finally { await s.chiudi(); }
  }
  for (const a of res.avvisi || []) out('⚠ ' + a);
  if (!res.ok) fail((res.errori || []).join('\n'));
  const dir = opt.cartella || './gpverse-asset';
  fs.mkdirSync(dir, { recursive: true });
  for (const f of res.file) { const p = path.join(dir, f.nome); fs.writeFileSync(p, f.base64 ? Buffer.from(f.base64, 'base64') : f.testo); out(`✔ ${p}  (${Math.round(f.byte / 1024 * 10) / 10} KB)`); }
  if (res.rapporto) { out('\nPassi:'); for (const p of res.rapporto.passi) out(`  · ${p.passo}: ${p.spiegazione}`); }
  out(`\nGPverse Engine ${VERSION} · ${res.file.length} file in ${res.ms} ms`);
}

switch (cmd) {
  case 'tipi': for (const t of elencoTipi()) out(`${t.tipo.padEnd(14)} ${t.nome.padEnd(24)} ${t.uscite.join(', ')}`); break;
  case 'schema': { const f = famiglia(pos[0]); if (!f) fail('Tipo sconosciuto: ' + pos[0]); out(JSON.stringify(f.schema, null, 1)); break; }
  case 'genera': { const r = leggiRicetta(pos[0]); const req = r.ricetta ? r : { gpverse: 1, ricetta: r }; if (opt.uscite) req.uscite = uscite(); await esegui(req); break; }
  case 'acquisisci': {
    const f = pos[0]; if (!f || !fs.existsSync(f)) fail('Indica un\'immagine esistente');
    const ext = path.extname(f).slice(1).toLowerCase().replace('jpg', 'jpeg');
    const data = `data:image/${ext};base64,` + fs.readFileSync(f).toString('base64');
    await esegui({ gpverse: 1, ricetta: { tipo: 'acquisizione', immagine: data, bersaglio: opt.bersaglio || 'personaggio', modo: opt.modo || 'foto', stile: opt.stile || 'originale' }, uscite: uscite([{ formato: 'json' }, { formato: 'png' }]) });
    break;
  }
  case 'servizio': { const s = await createServer({ porta: +(opt.porta || 7777) }); out(`GPverse Engine ${VERSION} — servizio su http://127.0.0.1:${s.address().port}`); s.renderer().start().catch(e => out('⚠ ' + e.message)); break; }
  case 'mcp': await import('./mcp.js'); break;
  default:
    out(`GPverse Engine ${VERSION} — comandi:
  tipi                              famiglie di asset disponibili
  schema <tipo>                     parametri di una famiglia
  genera <ricetta.json|JSON> [--uscite png,svg,spritesheet,glb,css,json] [--stile cartone|morbido|realistico|pixel]
                                    [--angoli 8] [--animazione corsa] [--cella 128] [--dimensione 512] [--cartella ./asset]
  acquisisci <immagine> [--bersaglio personaggio|sprite|oggetto|texture|tema-ui] [--modo foto|scansione]
  servizio [--porta 7777]           avvia l'API HTTP locale
  mcp                               server MCP (per Claude Code e altri assistenti)`);
}
