#!/usr/bin/env node
// GPverse Engine · SERVIZIO LOCALE (HTTP)
//   npm run servizio                 → http://127.0.0.1:7777
//   GPVERSE_PORTA=8080 npm run servizio
//
// API (versione 1)
//   GET  /v1/salute               stato del servizio e del renderer
//   GET  /v1/tipi                 famiglie disponibili (umano, creatura, …, ui-pulsante, …, acquisizione)
//   GET  /v1/schema/:tipo         parametri di una famiglia (tipo, min, max, valori, predefiniti)
//   GET  /v1/modelli-base         modelli .glb del motore ibrido (templates/manifest.json)
//   POST /v1/genera               richiesta → risposta (vedi core/contract.js e docs/SERVIZIO.md)
//   POST /v1/genera?file=NOME     come sopra ma restituisce direttamente quel file (es. per <img src>)
// Serve anche l'Atelier e la Vetrina: http://127.0.0.1:7777/atelier/
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Renderer } from './bridge.js';
import { generaPuro, normalizza, elencoTipi, famiglia } from '../core/node.js';
import { VERSION, STATO } from '../src/version.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.md': 'text/markdown; charset=utf-8', '.ico': 'image/x-icon' };

export function createServer({ porta = 7777, host = '127.0.0.1', log = console.log, renderer = null } = {}) {
  let R = renderer;
  const getR = () => (R ??= new Renderer(`http://${host === '0.0.0.0' ? '127.0.0.1' : host}:${server.address().port}`, { log }));
  const send = (res, code, body, type = 'application/json; charset=utf-8') => {
    res.writeHead(code, { 'Content-Type': type, 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'X-GPverse-Engine': VERSION });
    res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
  };
  const readBody = (req) => new Promise((ok, ko) => { let n = 0; const ch = []; req.on('data', c => { n += c.length; if (n > 40 * 1024 * 1024) { ko(new Error('Richiesta troppo grande (oltre 40 MB)')); req.destroy(); } else ch.push(c); }); req.on('end', () => ok(Buffer.concat(ch).toString('utf8'))); req.on('error', ko); });

  async function genera(body) {
    const norm = normalizza(body);
    if (norm.ok && norm.richiesta.pura) return generaPuro(body);        // interfacce in SVG/CSS/JSON: subito, in Node
    if (!norm.ok) return generaPuro(body);                             // risposta con gli errori
    return getR().generate(body);                                      // PNG, sprite, .glb, acquisizione: renderer
  }

  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://x');
    try {
      if (req.method === 'OPTIONS') return send(res, 204, '');
      if (url.pathname === '/v1/salute') return send(res, 200, { ok: true, motore: 'GPverse Engine', versione: VERSION, stato: STATO, renderer: R?.page ? 'pronto' : 'si avvia alla prima richiesta' });
      if (url.pathname === '/v1/tipi') return send(res, 200, { tipi: elencoTipi() });
      if (url.pathname.startsWith('/v1/schema/')) { const f = famiglia(decodeURIComponent(url.pathname.slice(11))); return f ? send(res, 200, f) : send(res, 404, { errore: 'tipo sconosciuto' }); }
      if (url.pathname === '/v1/modelli-base') return send(res, 200, JSON.parse(fs.readFileSync(path.join(ROOT, 'templates', 'manifest.json'), 'utf8')));
      if (url.pathname === '/v1/genera' && req.method === 'POST') {
        let body; try { body = JSON.parse(await readBody(req)); } catch (e) { return send(res, 400, { ok: false, errori: ['JSON non valido: ' + e.message] }); }
        const out = await genera(body);
        log(`${new Date().toLocaleTimeString('it-IT')} genera ${body?.ricetta?.tipo} → ${out.ok ? out.file.length + ' file' : 'ERRORE ' + out.errori.join('; ')} (${out.ms} ms)`);
        const want = url.searchParams.get('file');
        if (want) { const f = out.file.find(x => x.nome === want) || out.file[0]; if (!f) return send(res, 422, out); return send(res, 200, f.base64 ? Buffer.from(f.base64, 'base64') : f.testo, f.mime); }
        return send(res, out.ok ? 200 : 422, out);
      }
      // file statici (Atelier, Vetrina, motore per il renderer)
      if (req.method !== 'GET') return send(res, 405, { errore: 'metodo non ammesso' });
      let p = path.normalize(decodeURIComponent(url.pathname)).replace(/^([/\\])+/, '');
      if (p.includes('..') || p.startsWith('node_modules')) return send(res, 403, { errore: 'vietato' });
      let fp = path.join(ROOT, p);
      if (fs.existsSync(fp) && fs.statSync(fp).isDirectory()) fp = path.join(fp, 'index.html');
      if (!fs.existsSync(fp)) return send(res, 404, { errore: 'non trovato: ' + p });
      return send(res, 200, fs.readFileSync(fp), MIME[path.extname(fp).toLowerCase()] || 'application/octet-stream');
    } catch (e) { log('errore: ' + e.stack); return send(res, 500, { ok: false, errori: [e.message] }); }
  });
  server.chiudi = async () => { await R?.stop(); await new Promise(ok => server.close(ok)); };
  server.renderer = () => getR();
  return new Promise(ok => server.listen(porta, host, () => ok(server)));
}

// avvio diretto: node service/server.js
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const porta = +(process.env.GPVERSE_PORTA || process.argv.find(a => /^\d+$/.test(a)) || 7777);
  const host = process.env.GPVERSE_HOST || '127.0.0.1';
  const s = await createServer({ porta, host });
  console.log(`GPverse Engine ${VERSION} — servizio attivo su http://${host}:${porta}`);
  console.log(`  API:     POST http://${host}:${porta}/v1/genera   ·   GET /v1/tipi`);
  console.log(`  Atelier: http://${host}:${porta}/atelier/`);
  if (process.env.GPVERSE_PRECARICA !== '0') s.renderer().start().catch(e => console.log('⚠ renderer: ' + e.message + '\n  (le interfacce SVG funzionano lo stesso)'));
  process.on('SIGINT', async () => { await s.chiudi(); process.exit(0); });
}
