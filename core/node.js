// GPverse Engine · core per Node — la parte del motore che non ha bisogno del browser
// (interfacce in SVG/CSS/JSON, controllo delle ricette, elenco tipi). Per PNG, sprite e .glb il
// servizio passa la richiesta al renderer senza finestra (service/bridge.js).
import { normalizza, risposta, elencoTipi, famiglia } from './contract.js';
import { renderUI } from './ui/index.js';

export function generaPuro(req) {
  const t0 = performance.now(), norm = normalizza(req);
  if (!norm.ok) return risposta(norm, { ms: performance.now() - t0 });
  if (!norm.richiesta.pura) return risposta(norm, { errori: ['Questa richiesta ha bisogno del renderer (PNG, sprite, .glb o acquisizione): usa il servizio'], ms: performance.now() - t0 });
  const r = renderUI(norm.richiesta.ricetta), file = [];
  for (const u of norm.richiesta.uscite) file.push(...r.file.filter(f => f.formato === u.formato));
  return risposta(norm, { file, ms: performance.now() - t0 });
}
export { normalizza, elencoTipi, famiglia };
