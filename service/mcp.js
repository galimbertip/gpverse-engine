#!/usr/bin/env node
// GPverse Engine · server MCP (Model Context Protocol) su stdio
// Permette a un assistente (es. Claude Code sul tuo PC) di chiedere asset al motore invece di
// disegnarli a mano nel codice. Configurazione tipica (.mcp.json del progetto che usa il motore):
//   { "mcpServers": { "gpverse": { "command": "node", "args": ["/percorso/gpverse-engine/service/mcp.js"],
//                                  "env": { "GPVERSE_CARTELLA": "./asset" } } } }
// Strumenti: gpverse_tipi · gpverse_schema · gpverse_genera
import path from 'node:path';
import fs from 'node:fs';
import { createServer } from './server.js';
import { generaPuro, normalizza, elencoTipi, famiglia } from '../core/node.js';
import { VERSION } from '../src/version.js';

const CARTELLA = process.env.GPVERSE_CARTELLA || './gpverse-asset';
let server = null;
const renderer = async () => { server ??= await createServer({ porta: 0, log: (m) => process.stderr.write('[gpverse] ' + m + '\n') }); return server.renderer(); };

const TOOLS = [
  { name: 'gpverse_tipi', description: 'Elenca le famiglie di asset che GPverse Engine sa generare (personaggi, creature, veicoli, ambienti, oggetti, componenti UI, acquisizione da immagine).', inputSchema: { type: 'object', properties: {} } },
  { name: 'gpverse_schema', description: 'Parametri accettati da una famiglia di asset (nomi, valori ammessi, minimi/massimi, predefiniti).', inputSchema: { type: 'object', properties: { tipo: { type: 'string' } }, required: ['tipo'] } },
  { name: 'gpverse_genera', description: 'Genera un asset grafico con GPverse Engine da una ricetta JSON e salva i file (PNG, SVG, sprite sheet + JSON, .glb, CSS) nella cartella indicata. Usalo invece di disegnare grafica a mano nel codice.', inputSchema: { type: 'object', properties: { ricetta: { type: 'object', description: 'ricetta GPverse, es. {"tipo":"ui-pulsante","testo":"Salva","icona":"salva","materiale":"vetro"}' }, uscite: { type: 'array', items: { type: 'object' }, description: 'es. [{"formato":"png"},{"formato":"svg"}] oppure [{"formato":"spritesheet","angoli":8,"animazione":"corsa"}]' }, cartella: { type: 'string' } }, required: ['ricetta'] } },
];

async function call(name, args) {
  if (name === 'gpverse_tipi') return { content: [{ type: 'text', text: elencoTipi().map(t => `${t.tipo} — ${t.nome} (${t.uscite.join(', ')})`).join('\n') }] };
  if (name === 'gpverse_schema') { const f = famiglia(args.tipo); return { content: [{ type: 'text', text: f ? JSON.stringify(f.schema, null, 1) : 'Tipo sconosciuto' }], isError: !f }; }
  if (name === 'gpverse_genera') {
    const req = { gpverse: 1, ricetta: args.ricetta, ...(args.uscite ? { uscite: args.uscite } : {}) };
    const n = normalizza(req);
    const res = n.ok && n.richiesta.pura ? generaPuro(req) : !n.ok ? generaPuro(req) : await (await renderer()).generate(req);
    if (!res.ok) return { content: [{ type: 'text', text: 'Errore: ' + res.errori.join('; ') }], isError: true };
    const dir = path.resolve(args.cartella || CARTELLA); fs.mkdirSync(dir, { recursive: true });
    const paths = res.file.map(f => { const p = path.join(dir, f.nome); fs.writeFileSync(p, f.base64 ? Buffer.from(f.base64, 'base64') : f.testo); return p; });
    const content = [{ type: 'text', text: `GPverse Engine ${VERSION}: ${paths.length} file salvati\n${paths.join('\n')}${res.avvisi.length ? '\nAvvisi: ' + res.avvisi.join('; ') : ''}` }];
    const png = res.file.find(f => f.formato === 'png' && f.byte < 900000);
    if (png) content.push({ type: 'image', data: png.base64, mimeType: 'image/png' });
    return { content };
  }
  return { content: [{ type: 'text', text: 'Strumento sconosciuto' }], isError: true };
}

// JSON-RPC 2.0, un messaggio per riga
const send = (m) => process.stdout.write(JSON.stringify(m) + '\n');
let buf = '';
process.stdin.on('data', async (chunk) => {
  buf += chunk; let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
    if (!line) continue;
    let msg; try { msg = JSON.parse(line); } catch { continue; }
    const { id, method, params } = msg;
    try {
      if (method === 'initialize') send({ jsonrpc: '2.0', id, result: { protocolVersion: params?.protocolVersion || '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'gpverse-engine', version: VERSION } } });
      else if (method === 'tools/list') send({ jsonrpc: '2.0', id, result: { tools: TOOLS } });
      else if (method === 'tools/call') send({ jsonrpc: '2.0', id, result: await call(params.name, params.arguments || {}) });
      else if (method === 'ping') send({ jsonrpc: '2.0', id, result: {} });
      else if (id !== undefined) send({ jsonrpc: '2.0', id, error: { code: -32601, message: 'Metodo non supportato: ' + method } });
    } catch (e) { if (id !== undefined) send({ jsonrpc: '2.0', id, error: { code: -32000, message: e.message } }); }
  }
});
process.stdin.on('end', async () => { await server?.chiudi(); process.exit(0); });
