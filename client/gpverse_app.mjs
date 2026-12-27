// Da copiare nel SERVER della tua app (Node 18 o più recente): chiede la grafica al servizio e salva i file.
//   import { crea } from './gpverse_app.mjs';
//   await crea('logo', 'grafica/logo', { nome: 'Conti Facili', simbolo: 'salvadanaio sorridente' });
// La chiave sta nella variabile d'ambiente GPVERSE_CHIAVE. Mai nel codice di una pagina web: chiunque potrebbe leggerla.
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const SERVIZIO = (process.env.GPVERSE_SERVIZIO || 'https://gpverse-graphics.onrender.com').replace(/\/+$/, '');

/** cosa: ui_kit, icon, logo, illustration, portraits, character, creature, object, background. Restituisce { nome: percorso salvato }. */
export async function crea(cosa, cartella, parametri = {}, attesa = 600000) {
  const chiave = (process.env.GPVERSE_CHIAVE || '').trim();
  if (!chiave) throw Object.assign(new Error('Manca la variabile d\'ambiente GPVERSE_CHIAVE'), { codice: 401 });
  const r = await fetch(`${SERVIZIO}/v1/generate_${cosa}`, {
    method: 'POST', signal: AbortSignal.timeout(attesa),
    headers: { 'Content-Type': 'application/json', 'X-GPverse-Chiave': chiave }, body: JSON.stringify(parametri),
  });
  const testo = await r.text();
  let dati; try { dati = JSON.parse(testo); } catch { dati = { detail: testo.slice(0, 300) }; }
  if (!r.ok) throw Object.assign(new Error(typeof dati.detail === 'string' ? dati.detail : JSON.stringify(dati.detail)), { codice: r.status });
  await mkdir(cartella, { recursive: true });
  const salvati = {};
  for (const gruppo of [dati, dati.file || {}, dati.svg || {}]) {
    for (const [nome, f] of Object.entries(gruppo)) {
      if (!f || !f.dati_base64) continue;
      const p = join(cartella, f.percorso.split(/[/\\]/).pop());
      await writeFile(p, Buffer.from(f.dati_base64, 'base64')); salvati[nome] = p;
    }
  }
  return salvati;
}
