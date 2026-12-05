// GPverse Engine · Forge — RICETTA: formato, versioni e controllo
// Una ricetta descrive un asset. Dalla V.0.2.0 ha un numero di formato (`formato: 2`) e due
// blocchi facoltativi che raccontano da dove viene l'asset:
//
//   {
//     formato: 2,                         // versione del formato ricetta (le V.0.1.0 non lo hanno = 1)
//     tipo: 'umano',                      // famiglia (umano, creatura, veicolo, …, immagine)
//     seed: 1,
//     …parametri della famiglia…,
//     sorgente: {                         // FACOLTATIVO: da dove arriva
//       modo: 'webcam' | 'foto' | 'scansione' | 'descrizione' | 'manuale',
//       quando: '2026-12-05T09:00:00Z',
//       nomeFile: 'maglia.jpg',           // solo foto/scansione
//       dimensioni: { w: 1280, h: 720 }
//     },
//     riferimento: {                      // FACOLTATIVO: cosa ha capito il motore dall'immagine
//       palette: [{ colore: '#c8202a', peso: 0.31 }, …],
//       bande: { alto: '#…', centro: '#…', basso: '#…' },
//       proporzioni: { larghezza: 0.42, altezza: 1 },  // del soggetto ritagliato
//       sfondo: 'rimosso' | 'tenuto',
//       passi: [ 'bilanciamento del bianco', 'sfondo rimosso', … ]
//     }
//   }
//
// Le ricette V.0.1.0 restano valide: migrate() le porta al formato 2 senza cambiare il risultato.
export const FORMATO = 2;

const MODI = ['webcam', 'foto', 'scansione', 'descrizione', 'manuale'];

// porta qualsiasi ricetta (anche vecchia) al formato attuale
export function migrate(r) {
  if (!r || typeof r !== 'object') throw new Error('Ricetta vuota');
  const out = { ...r };
  const f = out.formato ?? 1;
  if (f > FORMATO) throw new Error(`Ricetta fatta con un motore più nuovo (formato ${f}): aggiorna GPverse Engine`);
  if (f < 2) {
    // formato 1 → 2: nessun parametro cambia significato; si aggiunge solo il numero di formato
    out.formato = 2;
  }
  return out;
}

// controlla una ricetta rispetto allo schema della sua famiglia.
// Restituisce { ok, errori: [], avvisi: [], ricetta } con i valori fuori scala riportati nei limiti.
export function validate(r, schema) {
  const errori = [], avvisi = [];
  let ric;
  try { ric = migrate(r); } catch (e) { return { ok: false, errori: [e.message], avvisi, ricetta: r }; }
  if (!ric.tipo) errori.push('Manca il campo "tipo"');
  if (schema) for (const [k, v] of Object.entries(schema)) {
    if (!(k in ric)) continue;
    const x = ric[k];
    if (v.tipo === 'numero') {
      if (typeof x !== 'number' || Number.isNaN(x)) { avvisi.push(`${k}: non è un numero, uso ${v.def}`); ric[k] = v.def; }
      else if (x < v.min || x > v.max) { const c = Math.min(v.max, Math.max(v.min, x)); avvisi.push(`${k}: ${x} fuori scala, portato a ${c}`); ric[k] = c; }
    } else if (v.tipo === 'scelta' && !v.valori.includes(x)) { avvisi.push(`${k}: "${x}" non previsto, uso "${v.def}"`); ric[k] = v.def; }
    else if (v.tipo === 'colore' && !/^#[0-9a-f]{6}$/i.test(x)) { avvisi.push(`${k}: colore "${x}" non valido, uso ${v.def}`); ric[k] = v.def; }
    else if (v.tipo === 'immagine' && x && !/^data:image\//.test(x)) { errori.push(`${k}: immagine non valida`); }
  }
  if (ric.sorgente) {
    if (!MODI.includes(ric.sorgente.modo)) avvisi.push(`sorgente.modo "${ric.sorgente.modo}" sconosciuto`);
  }
  return { ok: errori.length === 0, errori, avvisi, ricetta: ric };
}

// timbro della sorgente (chi chiama aggiunge nomeFile/dimensioni)
export function sorgente(modo, extra = {}) {
  return { modo, quando: new Date().toISOString(), ...extra };
}
