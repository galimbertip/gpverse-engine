// GPverse Engine · core/ui — famiglie di ricette per INTERFACCE
// Ogni famiglia ha uno schema (come quelle 3D, così l'Atelier fa i cursori da sé) e un render()
// che restituisce SVG puro. La conversione in PNG avviene nel browser o nel servizio.
import { theme, cssVars, MATERIALI } from './tokens.js';
import { button, field, panel, toggle, checkbox, slider, progress } from './widgets.js';
import { iconSVG, ICON_NAMES, STILI_ICONA, iconFragment } from './icons.js';
import { background, TIPI_SFONDO } from './backgrounds.js';

const TEMA = {
  materiale: { tipo: 'scelta', valori: MATERIALI, def: 'morbido', gruppo: 'Tema' },
  schema:    { tipo: 'scelta', valori: ['scuro', 'chiaro'], def: 'scuro', gruppo: 'Tema' },
  primario:  { tipo: 'colore', def: '#5b6cff', gruppo: 'Tema' },
  secondario:{ tipo: 'colore', def: '#8a7cff', gruppo: 'Tema' },
  raggio:    { tipo: 'numero', min: 0, max: 30, passo: 1, def: 10, gruppo: 'Tema' },
  densita:   { tipo: 'numero', min: 0.7, max: 1.6, passo: 0.05, def: 1, gruppo: 'Tema' },
};
const STATI = ['normale', 'sopra', 'premuto', 'disattivo', 'focus'];

export const UI_FAMILIES = {
  'ui-tema':     { nome: 'Tema UI', schema: { ...TEMA } },
  'ui-pulsante': { nome: 'Pulsante', schema: { ...TEMA, testo: { tipo: 'testo', def: 'Gioca', gruppo: 'Pulsante' }, variante: { tipo: 'scelta', valori: ['primario', 'secondario', 'fantasma', 'pericolo'], def: 'primario', gruppo: 'Pulsante' }, stato: { tipo: 'scelta', valori: [...STATI, 'tutti'], def: 'tutti', gruppo: 'Pulsante' }, icona: { tipo: 'scelta', valori: ['nessuna', ...ICON_NAMES], def: 'gioca', gruppo: 'Pulsante' }, dimensione: { tipo: 'scelta', valori: ['piccola', 'media', 'grande'], def: 'media', gruppo: 'Pulsante' } } },
  'ui-campo':    { nome: 'Campo di testo', schema: { ...TEMA, etichetta: { tipo: 'testo', def: 'Nome giocatore', gruppo: 'Campo' }, valore: { tipo: 'testo', def: '', gruppo: 'Campo' }, segnaposto: { tipo: 'testo', def: 'Scrivi qui…', gruppo: 'Campo' }, stato: { tipo: 'scelta', valori: ['normale', 'focus', 'errore', 'disattivo', 'tutti'], def: 'tutti', gruppo: 'Campo' }, icona: { tipo: 'scelta', valori: ['nessuna', ...ICON_NAMES], def: 'utente', gruppo: 'Campo' }, larghezza: { tipo: 'numero', min: 120, max: 800, passo: 10, def: 300, gruppo: 'Campo' } } },
  'ui-pannello': { nome: 'Pannello', schema: { ...TEMA, titolo: { tipo: 'testo', def: 'Inventario', gruppo: 'Pannello' }, icona: { tipo: 'scelta', valori: ['nessuna', ...ICON_NAMES], def: 'nessuna', gruppo: 'Pannello' }, larghezza: { tipo: 'numero', min: 120, max: 1600, passo: 10, def: 420, gruppo: 'Pannello' }, altezza: { tipo: 'numero', min: 80, max: 1200, passo: 10, def: 280, gruppo: 'Pannello' } } },
  'ui-icona':    { nome: 'Icone', schema: { ...TEMA, nomi: { tipo: 'testo', def: 'tutte', gruppo: 'Icone' }, stile: { tipo: 'scelta', valori: STILI_ICONA, def: 'linea', gruppo: 'Icone' }, dimensione: { tipo: 'numero', min: 16, max: 512, passo: 8, def: 64, gruppo: 'Icone' }, tratto: { tipo: 'numero', min: 1, max: 3.5, passo: 0.25, def: 2, gruppo: 'Icone' } } },
  'ui-sfondo':   { nome: 'Sfondo', schema: { ...TEMA, tipoSfondo: { tipo: 'scelta', valori: TIPI_SFONDO, def: 'aurora', gruppo: 'Sfondo' }, larghezza: { tipo: 'numero', min: 64, max: 7680, passo: 16, def: 1920, gruppo: 'Sfondo' }, altezza: { tipo: 'numero', min: 64, max: 4320, passo: 16, def: 1080, gruppo: 'Sfondo' }, intensita: { tipo: 'numero', min: 0, max: 2, passo: 0.05, def: 1, gruppo: 'Sfondo' } } },
  'ui-controlli':{ nome: 'Controlli', schema: { ...TEMA } },
  'ui-kit':      { nome: 'Kit completo', schema: { ...TEMA, titolo: { tipo: 'testo', def: 'GPverse', gruppo: 'Kit' } } },
};

// alias in inglese (per software esterni) → nome GPverse
export const UI_ALIAS = { 'ui-theme': 'ui-tema', 'ui-button': 'ui-pulsante', 'ui-input': 'ui-campo', 'ui-field': 'ui-campo', 'ui-panel': 'ui-pannello', 'ui-icon': 'ui-icona', 'ui-icons': 'ui-icona', 'ui-background': 'ui-sfondo', 'ui-controls': 'ui-controlli', 'ui-kit': 'ui-kit' };

export const themeOf = (r) => theme({ primario: r.primario, secondario: r.secondario, superficie: r.superficie, schema: r.schema, materiale: r.materiale, raggio: r.raggio, densita: r.densita, palette: r.palette, font: r.font });

// render di una ricetta UI → { file: [{ nome, formato, testo }], anteprima: svg, meta }
export function renderUI(r) {
  const t = themeOf(r), out = [], nm = (s) => `${r.tipo.replace('ui-', '')}_${s}`.replace(/[^\w-]+/g, '_');
  const add = (nome, res, extra = {}) => out.push({ nome: nome + '.svg', formato: 'svg', testo: res.svg, w: res.w, h: res.h, nineSlice: res.nineSlice, meta: res.meta, ...extra });
  const icon = (v) => (v && v !== 'nessuna' ? v : null);
  const statiDi = (v, all) => (v === 'tutti' ? all : [v]);
  switch (r.tipo) {
    case 'ui-tema': break;
    case 'ui-pulsante': for (const s of statiDi(r.stato, ['normale', 'sopra', 'premuto', 'disattivo', 'focus'])) add(nm(`${r.variante}_${s}`), button(t, { testo: r.testo, variante: r.variante, stato: s, icona: icon(r.icona), dimensione: r.dimensione }), { stato: s }); break;
    case 'ui-campo': for (const s of statiDi(r.stato, ['normale', 'focus', 'errore', 'disattivo'])) add(nm(s), field(t, { etichetta: r.etichetta, valore: s === 'focus' || s === 'errore' ? (r.valore || 'Paolo') : r.valore, segnaposto: r.segnaposto, stato: s, icona: icon(r.icona), w: r.larghezza, messaggio: s === 'errore' ? 'Nome già in uso' : '' }), { stato: s }); break;
    case 'ui-pannello': add(nm('pannello'), panel(t, { titolo: r.titolo, w: r.larghezza, h: r.altezza, icona: icon(r.icona) })); break;
    case 'ui-icona': {
      const list = !r.nomi || r.nomi === 'tutte' ? ICON_NAMES : String(r.nomi).split(/[,\s]+/).filter(Boolean);
      for (const n of list) out.push({ nome: `icona_${n}.svg`, formato: 'svg', testo: iconSVG(n, { stile: r.stile, colore: r.stile === 'badge' ? t.suPrimario : (r.coloreIcona || t.testo), suColore: t.suPrimario, sfondo: t.primario, dimensione: r.dimensione, tratto: r.tratto }), w: r.dimensione, h: r.dimensione, meta: { componente: 'icona', nome: n, stile: r.stile } });
      break;
    }
    case 'ui-sfondo': add(nm(r.tipoSfondo), background(t, { tipo: r.tipoSfondo, w: r.larghezza, h: r.altezza, seed: r.seed ?? 1, intensita: r.intensita, colori: r.colori })); break;
    case 'ui-controlli':
      add('interruttore_acceso', toggle(t, { acceso: true })); add('interruttore_spento', toggle(t, { acceso: false }));
      add('casella_spuntata', checkbox(t, { spuntata: true })); add('casella_vuota', checkbox(t, { spuntata: false }));
      add('cursore', slider(t, { valore: 0.6 })); add('barra', progress(t, { valore: 0.45 })); break;
    case 'ui-kit': { const k = kit(t, r); out.push(...k.file); break; }
    default: throw new Error('Famiglia UI sconosciuta: ' + r.tipo);
  }
  out.push({ nome: 'tema.css', formato: 'css', testo: cssVars(t) });
  out.push({ nome: 'tema.json', formato: 'json', testo: JSON.stringify(t, null, 1) });
  const first = out.find(f => f.formato === 'svg');
  return { file: out, anteprima: first?.testo || kit(t, r).anteprima, tema: t };
}

// KIT: una schermata d'esempio + tutti i pezzi separati + atlante JSON
export function kit(t, r = {}) {
  const parts = [
    ['pulsante_primario', button(t, { testo: 'Gioca', icona: 'gioca' })],
    ['pulsante_primario_sopra', button(t, { testo: 'Gioca', icona: 'gioca', stato: 'sopra' })],
    ['pulsante_primario_premuto', button(t, { testo: 'Gioca', icona: 'gioca', stato: 'premuto' })],
    ['pulsante_secondario', button(t, { testo: 'Opzioni', variante: 'secondario', icona: 'impostazioni' })],
    ['pulsante_fantasma', button(t, { testo: 'Esci', variante: 'fantasma', icona: 'esci' })],
    ['pulsante_disattivo', button(t, { testo: 'Bloccato', icona: 'lucchetto', stato: 'disattivo' })],
    ['campo', field(t, { etichetta: 'Nome giocatore', segnaposto: 'Scrivi qui…', icona: 'utente', w: 300 })],
    ['campo_focus', field(t, { etichetta: 'Ricerca', valore: 'Spada di fuoco', icona: 'cerca', stato: 'focus', w: 300 })],
    ['campo_errore', field(t, { etichetta: 'Email', valore: 'paolo@', icona: 'posta', stato: 'errore', messaggio: 'Indirizzo non valido', w: 300 })],
    ['interruttore', toggle(t, { acceso: true })], ['casella', checkbox(t, { spuntata: true, testo: 'Sottotitoli' })],
    ['cursore', slider(t, { valore: 0.65, w: 220 })], ['barra', progress(t, { valore: 0.72, w: 220 })],
    ['pannello', panel(t, { titolo: r.titolo || 'Inventario', w: 300, h: 150, icona: 'trofeo' })],
  ];
  const W = 1000, H = 640, bg = background(t, { tipo: t.materiale === 'fantasy' ? 'carta' : t.materiale === 'pixel' ? 'griglia' : 'aurora', w: W, h: H, seed: 3, intensita: 0.8 });
  const place = { pulsante_primario: [40, 120], pulsante_primario_sopra: [40, 190], pulsante_primario_premuto: [40, 260], pulsante_secondario: [200, 120], pulsante_fantasma: [200, 190], pulsante_disattivo: [200, 260],
    campo: [400, 100], campo_focus: [400, 200], campo_errore: [400, 300], interruttore: [760, 110], casella: [760, 170], cursore: [740, 230], barra: [740, 290], pannello: [40, 400] };
  const atlas = {};
  let body = bg.svg.replace(/^<svg[^>]*>/, '').replace(/<\/svg>$/, '');
  body += `<text x="40" y="70" font-family='${t.font}' font-size="${t.materiale === 'pixel' ? 22 : 34}" font-weight="800" fill="${t.testo}">${r.titolo || 'GPverse'}</text>`;
  const titolo = r.titolo || 'GPverse', tw = titolo.length * (t.materiale === 'pixel' ? 22 * 0.95 : 34 * 0.6);
  body += `<text x="${Math.round(40 + tw + 18)}" y="70" font-family='${t.font}' font-size="${t.materiale === 'pixel' ? 10 : 15}" fill="${t.testoTenue}">tema ${t.materiale} · ${t.schema}</text>`;
  for (const [nome, res] of parts) { const [x, y] = place[nome]; atlas[nome] = { x, y, w: res.w, h: res.h, nineSlice: res.nineSlice || null }; body += `<svg x="${x}" y="${y}" width="${res.w}" height="${res.h}"${res.svg.slice(4).replace(/^[^>]*?viewBox/, ' viewBox')}`.replace(/xmlns="[^"]+"/, ''); }
  const icons = ['casa', 'cerca', 'utente', 'impostazioni', 'stella', 'cuore', 'moneta', 'scudo', 'spada', 'mappa', 'trofeo', 'pallone', 'pennello', 'livelli', 'salva', 'cestino'];
  icons.forEach((n, i) => { body += iconFragment(n, { x: 400 + (i % 8) * 72, y: 420 + Math.floor(i / 8) * 72, size: 36, colore: i % 3 === 0 ? t.primario : t.testo }); });
  const anteprima = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${body}</svg>`;
  const file = [{ nome: 'kit_schermata.svg', formato: 'svg', testo: anteprima, w: W, h: H, meta: { componente: 'kit' } }];
  for (const [nome, res] of parts) file.push({ nome: `${nome}.svg`, formato: 'svg', testo: res.svg, w: res.w, h: res.h, nineSlice: res.nineSlice, meta: res.meta });
  file.push({ nome: 'kit_atlante.json', formato: 'json', testo: JSON.stringify({ motore: 'GPverse Engine', schermata: { w: W, h: H }, pezzi: atlas }, null, 1) });
  return { file, anteprima };
}
export { theme, cssVars, iconSVG, ICON_NAMES, background };
