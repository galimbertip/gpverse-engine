// GPverse Engine · SDK — client per i tuoi programmi (browser o Node ≥ 18)
//
//   import { GPverse } from './gpverse-client.js';          // oppure da GitHub Pages
//   const gp = new GPverse('http://127.0.0.1:7777');
//   const res = await gp.genera({ tipo: 'ui-pulsante', testo: 'Salva', icona: 'salva' }, ['png', 'svg']);
//   const png = gp.blob(res, /normale\.png$/);              // Blob da usare in <img> o canvas
//   await gp.salva(res, './asset');                          // solo in Node: scrive i file su disco
//
// Se il servizio non è attivo e sei nel browser, puoi usare il motore direttamente:
//   const gp = await GPverse.locale(THREE);                  // stessa API, nessun server
export class GPverse {
  constructor(url = 'http://127.0.0.1:7777', { timeout = 120000 } = {}) { this.url = url.replace(/\/$/, ''); this.timeout = timeout; }

  // motore incorporato (browser): nessun servizio da avviare
  static async locale(THREE, base = '') {
    const { createEngine } = await import('../core/gpverse.js');
    const e = createEngine(THREE, { base });
    const c = new GPverse('locale');
    c._e = e;
    return c;
  }

  async _req(p, body) {
    if (this._e) throw new Error('metodo non disponibile in modalità locale');
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), this.timeout);
    try {
      const r = await fetch(this.url + p, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: ctl.signal } : { signal: ctl.signal });
      return await r.json();
    } catch (e) {
      throw new Error(e.name === 'AbortError' ? 'GPverse: tempo scaduto' : `GPverse: servizio non raggiungibile su ${this.url} (avvialo con "npm run servizio")`);
    } finally { clearTimeout(t); }
  }
  salute() { return this._e ? this._e.info() : this._req('/v1/salute'); }
  tipi() { return this._e ? this._e.info().then(i => ({ tipi: i.tipi })) : this._req('/v1/tipi'); }
  schema(tipo) { return this._e ? Promise.resolve(this._e.schema(tipo)) : this._req('/v1/schema/' + encodeURIComponent(tipo)); }

  // genera(ricetta, uscite?) oppure genera({ ricetta, uscite, id })
  async genera(ricettaORichiesta, uscite) {
    const req = ricettaORichiesta.ricetta ? ricettaORichiesta : { gpverse: 1, ricetta: ricettaORichiesta, ...(uscite ? { uscite } : {}) };
    const res = this._e ? await this._e.generate(req) : await this._req('/v1/genera', req);
    if (!res.ok) { const e = new Error('GPverse: ' + (res.errori || []).join('; ')); e.risposta = res; throw e; }
    return res;
  }

  // ---- lavorare con i file della risposta ----
  trova(res, nome) { return res.file.find(f => (nome instanceof RegExp ? nome.test(f.nome) : f.nome === nome)) || null; }
  bytes(f) {
    if (f.testo != null) return new TextEncoder().encode(f.testo);
    if (typeof Buffer !== 'undefined') return Buffer.from(f.base64, 'base64');
    const bin = atob(f.base64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u;
  }
  blob(res, nome) { const f = typeof nome === 'object' && nome?.nome ? nome : this.trova(res, nome ?? /./); return f ? new Blob([this.bytes(f)], { type: f.mime }) : null; }
  url(res, nome) { const b = this.blob(res, nome); return b ? URL.createObjectURL(b) : null; }
  async salva(res, cartella = './gpverse-asset') {
    const fs = await import('node:fs'), path = await import('node:path');
    fs.mkdirSync(cartella, { recursive: true });
    return res.file.map(f => { const p = path.join(cartella, f.nome); fs.writeFileSync(p, this.bytes(f)); return p; });
  }
}
export default GPverse;
