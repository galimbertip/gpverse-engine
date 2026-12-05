// GPverse Engine · core/ui — ICONE GPverse (disegno proprio, griglia 24×24)
// Ogni icona è una sequenza di forme: P = tracciato, C = cerchio, R = rettangolo, L = linea,
// D = punto pieno. La "F" finale (PF, CF, RF) indica le parti che si riempiono negli stili
// "pieno" e "duotono". Stili: linea · pieno · duotono · badge · pixel.
const star = (cx, cy, R, r, n = 5) => { let d = ''; for (let i = 0; i < n * 2; i++) { const a = -Math.PI / 2 + i * Math.PI / n, k = i % 2 ? r : R; d += (i ? 'L' : 'M') + (cx + Math.cos(a) * k).toFixed(2) + ' ' + (cy + Math.sin(a) * k).toFixed(2); } return d + 'Z'; };
const gear = () => { let s = 'CF:12,12,6.2|C:12,12,2.6'; for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, c = Math.cos(a), n = Math.sin(a); s += `|L:${(12 + c * 6.2).toFixed(2)},${(12 + n * 6.2).toFixed(2)},${(12 + c * 9.3).toFixed(2)},${(12 + n * 9.3).toFixed(2)}`; } return s; };
const ball = () => { const p = []; for (let i = 0; i < 5; i++) { const a = -Math.PI / 2 + i * 2 * Math.PI / 5; p.push([12 + Math.cos(a) * 3.2, 12 + Math.sin(a) * 3.2, 12 + Math.cos(a) * 9, 12 + Math.sin(a) * 9]); } return 'C:12,12,9|PF:' + 'M' + p.map(q => q[0].toFixed(2) + ' ' + q[1].toFixed(2)).join('L') + 'Z|' + p.map(q => `L:${q[0].toFixed(2)},${q[1].toFixed(2)},${q[2].toFixed(2)},${q[3].toFixed(2)}`).join('|'); };

export const ICONS = {
  casa: 'P:M3 11 12 4l9 7|PF:M5 10v10h5v-6h4v6h5V10',
  impostazioni: gear(),
  gioca: 'PF:M8 5v14l11-7z',
  pausa: 'RF:6,5,4,14,1|RF:14,5,4,14,1',
  stop: 'RF:6,6,12,12,2',
  salva: 'PF:M5 4h11l3 3v13H5z|P:M8 4v5h7V4|R:8,13,8,7,0',
  cartella: 'PF:M3 6h6l2 2h10v11H3z',
  cerca: 'CF:11,11,6|L:15.5,15.5,20,20',
  utente: 'CF:12,8,4|PF:M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6',
  cuore: 'PF:M12 20s-7-4.5-8.5-9A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8.5 4C19 15.5 12 20 12 20z',
  stella: 'PF:' + star(12, 12.5, 9, 3.8),
  moneta: 'CF:12,12,8.5|C:12,12,5|L:12,9,12,15',
  spada: 'L:19,5,8.5,15.5|P:M19 5h-3M19 5v3|L:6,13,11,18|L:8.3,15.7,4.5,19.5',
  scudo: 'PF:M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z',
  chiudi: 'L:6,6,18,18|L:18,6,6,18',
  conferma: 'P:M5 12.5l4.5 4.5L19 7',
  aggiungi: 'L:12,5,12,19|L:5,12,19,12',
  rimuovi: 'L:5,12,19,12',
  sinistra: 'P:M15 5l-7 7 7 7', destra: 'P:M9 5l7 7-7 7', su: 'P:M5 15l7-7 7 7', giu: 'P:M5 9l7 7 7-7',
  menu: 'L:4,6,20,6|L:4,12,20,12|L:4,18,20,18',
  cestino: 'L:4,7,20,7|P:M9 7V4h6v3|PF:M6 7l1 13h10l1-13|L:10,11,10,17|L:14,11,14,17',
  matita: 'PF:M4 20l1-4L16 5l3 3L8 19z|L:14,7,17,10',
  pennello: 'PF:M20 4c-3 1-8 5-10 8l2 2c3-2 7-7 8-10z|PF:M9 13c-2 0-4 1-4 4 0 1-1 2-2 3 3 0 7-1 7-5z',
  gomma: 'PF:M4 16l8-8 6 6-6 6H8z|L:9,11,15,17|L:12,20,20,20',
  livelli: 'PF:M12 4l9 5-9 5-9-5z|P:M3 14l9 5 9-5',
  occhio: 'PF:M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z|C:12,12,3',
  lucchetto: 'RF:5,11,14,10,2|P:M8 11V8a4 4 0 0 1 8 0v3',
  campana: 'PF:M6 16V11a6 6 0 0 1 12 0v5l2 2H4z|P:M10 20a2 2 0 0 0 4 0',
  posta: 'RF:3,5,18,14,2|P:M3 7l9 6 9-6',
  calendario: 'RF:3,5,18,16,2|L:3,10,21,10|L:8,3,8,7|L:16,3,16,7',
  info: 'CF:12,12,9|L:12,11,12,17|D:12,7.6,1.2',
  avviso: 'PF:M12 3l10 18H2z|L:12,10,12,14|D:12,17.4,1.2',
  mappa: 'PF:M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z|L:9,4,9,18|L:15,6,15,20',
  trofeo: 'PF:M7 4h10v5a5 5 0 0 1-10 0z|P:M7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4|L:12,14,12,18|PF:M8 21h8l-1-3H9z',
  pallone: ball(),
  fotocamera: 'PF:M3 8h4l2-3h6l2 3h4v11H3z|C:12,13,4',
  immagine: 'RF:3,4,18,16,2|C:9,9.5,1.8|P:M3 17l5-5 4 4 3-3 6 6',
  musica: 'P:M9 18V6l10-2v12|CF:7,18,2.2|CF:17,16,2.2',
  volume: 'PF:M4 9h4l5-4v14l-5-4H4z|P:M16 9a4 4 0 0 1 0 6M18.5 6.5a7.5 7.5 0 0 1 0 11',
  scarica: 'L:12,4,12,15|P:M7 10l5 5 5-5|L:4,20,20,20',
  carica: 'L:12,15,12,4|P:M7 9l5-5 5 5|L:4,20,20,20',
  condividi: 'CF:18,6,2.5|CF:6,12,2.5|CF:18,18,2.5|L:8.2,10.8,15.8,7.2|L:8.2,13.2,15.8,16.8',
  orologio: 'CF:12,12,9|P:M12 7v5l3 2',
  fulmine: 'PF:M13 3L5 14h6l-1 7 8-11h-6z',
  globo: 'CF:12,12,9|P:M12 3c-3 3-4 6-4 9s1 6 4 9c3-3 4-6 4-9s-1-6-4-9z|L:3,12,21,12',
  tavolozza: 'PF:M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5 1-1.5 2-1.5h2a4 4 0 0 0 4-4c0-4.5-4-8-9-8z|D:7.5,11,1.2|D:9.5,7,1.2|D:14.5,7,1.2|D:17,11,1.2',
  annulla: 'P:M9 14L4 9l5-5|P:M4 9h10a6 6 0 0 1 0 12h-3', ripeti: 'P:M15 14l5-5-5-5|P:M20 9H10a6 6 0 0 0 0 12h3',
  ingrandisci: 'CF:11,11,6|L:15.5,15.5,20,20|L:11,8.5,11,13.5|L:8.5,11,13.5,11',
  griglia: 'RF:4,4,7,7,1|RF:13,4,7,7,1|RF:4,13,7,7,1|RF:13,13,7,7,1',
  forme: 'CF:8,8,4|RF:12,12,8,8,1|P:M5 20l3-6 3 6z',
  testo: 'P:M5 6V4h14v2|L:12,4,12,20|L:9,20,15,20',
  secchiello: 'PF:M4 11l7-7 8 8-7 7z|P:M19 13s2 2.5 2 4a2 2 0 0 1-4 0c0-1.5 2-4 2-4z',
  contagocce: 'P:M14 6l4 4|PF:M16 8l-9 9-3 1 1-3 9-9z|P:M15 3a2.8 2.8 0 0 1 4 0l2 2a2.8 2.8 0 0 1 0 4l-2 2',
  mano: 'PF:M8 13V6a1.5 1.5 0 0 1 3 0v5V4.5a1.5 1.5 0 0 1 3 0V11V6a1.5 1.5 0 0 1 3 0v8c0 4-2.5 6.5-6 6.5-2.5 0-4-1.2-5.5-3.5L4 13.5a1.5 1.5 0 0 1 2.5-1.5z',
  esci: 'P:M14 4H5v16h9|L:10,12,21,12|P:M17 8l4 4-4 4',
};
export const ICON_NAMES = Object.keys(ICONS);
export const STILI_ICONA = ['linea', 'pieno', 'duotono', 'badge', 'pixel'];

// disegno di un'icona → SVG (stringa). o: { stile, colore, sfondo, dimensione, tratto, forma: 'cerchio'|'quadrato' }
export function iconSVG(nome, o = {}) {
  const def = ICONS[nome];
  if (!def) throw new Error(`Icona "${nome}" sconosciuta. Disponibili: ${ICON_NAMES.join(', ')}`);
  const stile = o.stile || 'linea', col = o.colore || '#f4f2f8', size = o.dimensione || 64, tr = o.tratto ?? 2;
  const inner = shapes(def, stile === 'badge' ? (o.suColore || '#ffffff') : col, stile, tr);
  let body = inner, vb = '0 0 24 24';
  if (stile === 'badge') {
    const bg = o.sfondo || '#5b6cff';
    const shape = o.forma === 'cerchio' ? `<circle cx="16" cy="16" r="16" fill="${bg}"/>` : `<rect x="0" y="0" width="32" height="32" rx="8" fill="${bg}"/>`;
    body = `${shape}<rect x="0" y="0" width="32" height="16" rx="8" fill="#ffffff" opacity=".12"/><g transform="translate(4 4)">${inner}</g>`; vb = '0 0 32 32';
  }
  const crisp = stile === 'pixel' ? ' shape-rendering="crispEdges"' : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="${vb}"${crisp}><title>${nome}</title>${body}</svg>`;
}
function shapes(def, col, stile, tr) {
  const fillPart = stile === 'pieno' ? col : stile === 'duotono' ? col : 'none';
  const fillOp = stile === 'duotono' ? ' fill-opacity=".28"' : '';
  const sw = stile === 'pixel' ? Math.max(2, Math.round(tr)) : tr;
  const cap = stile === 'pixel' ? 'square' : 'round', join = stile === 'pixel' ? 'miter' : 'round';
  const st = `stroke="${col}" stroke-width="${sw}" stroke-linecap="${cap}" stroke-linejoin="${join}"`;
  return def.split('|').map(part => {
    const i = part.indexOf(':'), tag = part.slice(0, i), v = part.slice(i + 1), F = tag.endsWith('F'), T = F ? tag.slice(0, -1) : tag;
    const fill = F ? `fill="${fillPart}"${fillPart === 'none' ? '' : fillOp}` : 'fill="none"';
    const n = v.split(',').map(Number);
    if (T === 'P') return `<path d="${v}" ${fill} ${st}/>`;
    if (T === 'C') return `<circle cx="${n[0]}" cy="${n[1]}" r="${n[2]}" ${fill} ${st}/>`;
    if (T === 'R') return `<rect x="${n[0]}" y="${n[1]}" width="${n[2]}" height="${n[3]}" rx="${stile === 'pixel' ? 0 : n[4] || 0}" ${fill} ${st}/>`;
    if (T === 'L') return `<line x1="${n[0]}" y1="${n[1]}" x2="${n[2]}" y2="${n[3]}" ${st}/>`;
    if (T === 'D') return `<circle cx="${n[0]}" cy="${n[1]}" r="${n[2]}" fill="${col}"/>`;
    return '';
  }).join('');
}
// frammento senza <svg> (per incorporare le icone dentro pulsanti, campi, kit)
export function iconFragment(nome, { x = 0, y = 0, size = 24, colore = '#fff', stile = 'linea', tratto = 2 } = {}) {
  if (!ICONS[nome]) return '';
  const k = size / 24;
  return `<g transform="translate(${x} ${y}) scale(${k})">${shapes(ICONS[nome], colore, stile === 'badge' ? 'linea' : stile, tratto)}</g>`;
}
