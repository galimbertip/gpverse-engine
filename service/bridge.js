// GPverse Engine · servizio — RENDERER SENZA FINESTRA
// Il motore disegna con WebGL e Canvas: per avere in Node esattamente gli stessi risultati
// dell'Atelier, il servizio apre un Chrome/Chromium/Edge invisibile che carica service/worker.html
// e gli passa le richieste. Nessuna finestra, nessun clic.
import { chromium } from 'playwright-core';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// dove cercare un browser compatibile (Linux Mint, Windows 11, macOS)
function candidates() {
  const env = process.env.GPVERSE_CHROME ? [process.env.GPVERSE_CHROME] : [];
  const home = os.homedir();
  const pw = [];
  // browser scaricato con: npx playwright install chromium
  for (const dir of [path.join(home, '.cache', 'ms-playwright'), path.join(home, 'AppData', 'Local', 'ms-playwright'), path.join(home, 'Library', 'Caches', 'ms-playwright')]) {
    try { for (const d of fs.readdirSync(dir).filter(d => d.startsWith('chromium')).sort().reverse()) pw.push(path.join(dir, d, 'chrome-linux', 'chrome'), path.join(dir, d, 'chrome-linux64', 'chrome'), path.join(dir, d, 'chrome-win', 'chrome.exe'), path.join(dir, d, 'chrome-win64', 'chrome.exe')); } catch { }
  }
  return [...env,
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium', '/usr/bin/microsoft-edge',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe', 'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ...pw];
}
export function findBrowser() {
  for (const c of candidates()) { try { if (c && fs.existsSync(c)) return c; } catch { } }
  return null;
}

export class Renderer {
  constructor(baseUrl, { log = () => {} } = {}) { this.baseUrl = baseUrl; this.log = log; this.queue = Promise.resolve(); this.page = null; this.browser = null; }
  async start() {
    if (this.page) return this;
    const exe = findBrowser();
    if (!exe) throw new Error('Nessun browser Chrome/Chromium/Edge trovato. Installane uno, oppure esegui "npx playwright install chromium", oppure indica il percorso con GPVERSE_CHROME=/percorso/chrome');
    this.log(`renderer: ${exe}`);
    // WebGL anche su macchine senza GPU (SwiftShader); con GPU Chrome usa quella
    this.browser = await chromium.launch({ executablePath: exe, headless: true, args: process.env.GPVERSE_GPU === '1' ? ['--ignore-gpu-blocklist', '--enable-gpu'] : ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--use-angle=swiftshader-webgl', '--disable-dev-shm-usage'] });
    this.page = await this.browser.newPage({ viewport: { width: 800, height: 600 } });
    this.page.on('pageerror', e => this.log('errore pagina: ' + e.message));
    this.page.on('console', m => { if (m.type() === 'error' && !/favicon/.test(m.text())) this.log('console: ' + m.text()); });
    await this.page.goto(this.baseUrl + '/service/worker.html');
    await this.page.waitForFunction('window.pronto === true', null, { timeout: 30000 });
    this.log('renderer pronto');
    return this;
  }
  // le richieste passano una alla volta (WebGL condiviso)
  generate(req) {
    const job = this.queue.then(async () => { await this.start(); return this.page.evaluate((r) => window.gpverse.generate(r), req); });
    this.queue = job.catch(() => {});
    return job;
  }
  async info() { await this.start(); return this.page.evaluate(() => window.gpverse.info()); }
  async stop() { await this.browser?.close(); this.page = null; this.browser = null; }
}
