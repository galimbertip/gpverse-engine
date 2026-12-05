// Test END-TO-END del servizio:  node test/servizio.test.mjs
// Avvia il servizio su una porta libera, fa le richieste come farebbe un programma esterno,
// controlla i file restituiti. Serve un Chrome/Chromium/Edge (vedi docs/SERVIZIO.md).
import fs from 'node:fs';
import { spawn } from 'node:child_process';
import { createServer } from '../service/server.js';
import { GPverse } from '../sdk/gpverse-client.js';

const results = []; let fail = 0;
const ok = (cond, msg) => { results.push(`${cond ? '✔' : '✘'} ${msg}`); if (!cond) fail++; console.log(results.at(-1)); };
const server = await createServer({ porta: 0, log: () => {} });
const url = `http://127.0.0.1:${server.address().port}`;
const gp = new GPverse(url, { timeout: 180000 });
const outDir = new URL('./_uscite/', import.meta.url).pathname; fs.mkdirSync(outDir, { recursive: true });
try {
  const s = await gp.salute(); ok(s.ok && /^V\.\d+\.\d+\.\d+$/.test(s.versione), `salute: ${s.versione} (${s.stato})`);
  const t = await gp.tipi(); ok(t.tipi.length >= 18, `${t.tipi.length} tipi disponibili`);

  // UI: SVG + PNG con 9-slice
  let r = await gp.genera({ tipo: 'ui-button', testo: 'Salva', icona: 'salva', materiale: 'vetro', stato: 'normale' }, [{ formato: 'svg' }, { formato: 'png' }, { formato: 'css' }]);
  const png = gp.trova(r, /\.png$/);
  ok(png && gp.bytes(png).subarray(1, 4).toString() === 'PNG', `pulsante PNG ${png?.w}×${png?.h}, 9-slice ${JSON.stringify(png?.meta?.nineSlice)}`);
  ok(r.avvisi.some(a => a.includes('ui-pulsante')), 'alias "ui-button" segnalato');
  await gp.salva(r, outDir + 'ui');

  // 3D: PNG realistico, sprite sheet, glb
  r = await gp.genera({ ricetta: { tipo: 'character', capelli: 'ricci', colore1: '#c8202a', numero: 7 }, uscite: [{ formato: 'png', stile: 'realistico', dimensione: 384 }, { formato: 'spritesheet', animazione: 'corsa', angoli: 4, fotogrammi: 6, cella: 96 }, { formato: 'glb' }] });
  const sheet = gp.trova(r, /_sprite\.png$/), meta = JSON.parse(gp.trova(r, /_sprite\.json$/).testo), glb = gp.trova(r, /\.glb$/);
  ok(sheet.w === 576 && sheet.h === 384, `sprite sheet ${sheet.w}×${sheet.h} (6 fotogrammi × 4 angoli)`);
  ok(meta.animazioni[0].nome === 'corsa' && meta.ancora, `dati sprite: fps ${meta.animazioni[0].fps}, ancora ${JSON.stringify(meta.ancora)}`);
  ok(gp.bytes(glb).subarray(0, 4).toString() === 'glTF', `.glb valido (${Math.round(glb.byte / 1024)} KB)`);
  await gp.salva(r, outDir + 'umano');

  // ibrido: modello base .glb + ricetta
  r = await gp.genera({ ricetta: { tipo: 'umano', base: { template: 'gpverse-umano-base' }, colore1: '#1e3c9a', altezza: 1.95 }, uscite: [{ formato: 'png', stile: 'realistico', dimensione: 384 }, { formato: 'spritesheet', animazione: 'esultanza', angoli: 2, fotogrammi: 4, cella: 96 }] });
  ok(r.ok && r.file.length === 3, 'motore ibrido: modello base caricato, ricolorato e animato');
  await gp.salva(r, outDir + 'ibrido');

  // acquisizione: foto → ricetta personaggio
  const foto = 'data:image/jpeg;base64,' + fs.readFileSync(new URL('./immagini/calciatore.jpg', import.meta.url)).toString('base64');
  r = await gp.genera({ tipo: 'acquisizione', immagine: foto, bersaglio: 'personaggio' });
  const acq = JSON.parse(gp.trova(r, /\.json$/).testo);
  ok(acq.ricetta.tipo === 'umano' && acq.ricetta.motivo === 'strisce', `acquisizione: ricetta umano, motivo "${acq.ricetta.motivo}", ${acq.rapporto.passi.length} passi`);
  const scan = 'data:image/jpeg;base64,' + fs.readFileSync(new URL('./immagini/scansione.jpg', import.meta.url)).toString('base64');
  r = await gp.genera({ tipo: 'acquisizione', immagine: scan, modo: 'scansione', bersaglio: 'tema-ui' });
  ok(r.ok && r.rapporto.passi.some(p => p.passo === 'Scansione'), 'scansione → tema UI con correzione del documento');

  // errore leggibile
  r = await fetch(url + '/v1/genera', { method: 'POST', body: JSON.stringify({ ricetta: { tipo: 'astronave' } }) }).then(x => x.json());
  ok(!r.ok && /sconosciuto/.test(r.errori[0]), 'tipo sconosciuto → errore spiegato');

  // file diretto (per <img src> nei programmi)
  const raw = await fetch(url + '/v1/genera?file=icona_casa.svg', { method: 'POST', body: JSON.stringify({ ricetta: { tipo: 'ui-icon', nomi: 'casa,cerca', stile: 'badge' }, uscite: ['svg'] }) });
  ok(raw.headers.get('content-type') === 'image/svg+xml' && (await raw.text()).startsWith('<svg'), 'file singolo restituito direttamente');

  // MCP
  const mcp = spawn(process.execPath, [new URL('../service/mcp.js', import.meta.url).pathname], { env: { ...process.env, GPVERSE_CARTELLA: outDir + 'mcp' } });
  const replies = []; let buf = '';
  mcp.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { replies.push(JSON.parse(buf.slice(0, i))); buf = buf.slice(i + 1); } });
  const rpc = (id, method, params) => mcp.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  rpc(1, 'initialize', { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '1' } });
  rpc(2, 'tools/list', {});
  rpc(3, 'tools/call', { name: 'gpverse_genera', arguments: { ricetta: { tipo: 'ui-icona', nomi: 'stella', stile: 'pieno' }, uscite: [{ formato: 'svg' }] } });
  for (let i = 0; i < 100 && replies.length < 3; i++) await new Promise(o => setTimeout(o, 100));
  ok(replies[1]?.result?.tools?.length === 3 && replies[2]?.result?.content?.[0]?.text.includes('icona_stella.svg'), 'MCP: strumenti elencati e asset generato');
  mcp.stdin.end();
} catch (e) { ok(false, 'ERRORE: ' + e.stack); }
await server.chiudi();
console.log(`\n${results.length - fail}/${results.length} superati · file in ${outDir}`);
process.exit(fail ? 1 : 0);
