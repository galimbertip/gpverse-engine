// GPverse Engine · Digitalizzazione — dall'immagine acquisita a un asset del motore
//
// Passi (ognuno lascia una riga nel rapporto, così si vede cosa è stato fatto):
//   1. bilanciamento del bianco      → toglie la dominante della luce (lampadine gialle, neon verdi)
//   2. rimozione dello sfondo        → riconosce i colori del bordo e li toglie se toccano il bordo
//   3. ritaglio sul soggetto         → bordo trasparente minimo attorno a ciò che resta
//   4. palette                       → i colori principali del soggetto (k-means)
//   5. lettura per bande             → alto / centro / basso (per un personaggio: capelli, pelle,
//                                      maglia, pantaloncini, calzettoni, scarpe) + motivo della maglia
//   6. uscita scelta:
//        'personaggio' → ricetta "umano" con colori, motivo e corporatura stimata
//        'oggetto' / 'veicolo' / 'creatura' → ricetta con i colori principali
//        'sprite'      → l'immagine ritagliata diventa uno sprite (originale, cartone o pixel art)
//        'texture'     → una piastrella senza cuciture per terreni e materiali
//        'tema-ui'     → colori per interfacce (primario, superficie, testo) con contrasto verificato
//
// Limiti (anche nel rapporto): niente somiglianza del volto; lo sfondo si toglie bene solo se è
// uniforme e diverso dal soggetto; da una foto sola non si ricostruisce il 3D; l'altezza reale non
// è misurabile senza un riferimento; i colori dipendono dalla luce della stanza.
import { sorgente as stamp, FORMATO } from '../forge/recipe.js';
import { pixelate } from '../paint.js';
import { outline } from '../sprites.js';
import { PALETTES, rgb2hsl, hex, parse, mix, darken, luminance } from '../color.js';

export const BERSAGLI = {
  personaggio: 'Personaggio (ricetta)',
  sprite: 'Sprite dall\'immagine',
  oggetto: 'Oggetto (colori)',
  veicolo: 'Veicolo (colori)',
  creatura: 'Creatura (colori)',
  texture: 'Texture senza cuciture',
  'tema-ui': 'Tema per interfacce',
};
export const LIMITI = [
  'Il volto non viene riprodotto: si prendono colori, corporatura e stile, non la somiglianza.',
  'Lo sfondo si toglie bene se è uniforme (muro, lenzuolo, foglio) e di colore diverso dal soggetto.',
  'Da una sola immagine non si ricostruisce il 3D: per personaggi e oggetti si compila la ricetta del modello parametrico.',
  'L\'altezza reale non è misurabile senza un oggetto di riferimento; la corporatura è una stima.',
  'I colori dipendono dalla luce: con luce naturale e diffusa il risultato è più fedele.',
];

const ctxOf = (c) => c.getContext('2d', { willReadFrequently: true });
const newCanvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });
const dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);

// ---------------------------------------------------------------------------------------------
export function digitize(src, opt = {}) {
  const o = { bersaglio: 'personaggio', sfondo: 'auto', tolleranza: 0.16, bilanciamento: true, stile: 'originale', pixel: { size: 64, palette: 'avventura' }, sorgente: null, ...opt };
  const passi = [], avvisi = [];
  const t0 = performance.now();
  let c = copy(src);
  passi.push({ passo: 'Acquisizione', spiegazione: `immagine ${c.width}×${c.height} px da ${o.sorgente?.modo || 'file'}` });

  // 1. bilanciamento del bianco (grey-world moderato)
  if (o.bilanciamento && o.sorgente?.modo !== 'scansione') {
    const k = whiteBalance(c);
    passi.push({ passo: 'Bilanciamento del bianco', spiegazione: k ? `corretta la dominante (R×${k[0].toFixed(2)} G×${k[1].toFixed(2)} B×${k[2].toFixed(2)})` : 'luce già neutra, nessuna correzione' });
  }

  // 2. sfondo
  let sfondo = 'tenuto';
  const usaSfondo = o.bersaglio !== 'texture' && o.bersaglio !== 'tema-ui';
  if (usaSfondo && o.sfondo === 'auto') {
    const r = removeBackground(c, o.tolleranza);
    if (r.ok) { sfondo = 'rimosso'; passi.push({ passo: 'Sfondo', spiegazione: `rimosso (${Math.round(r.quota * 100)}% dell'immagine); colori di sfondo: ${r.colori.join(', ')}` }); }
    else { avvisi.push(r.motivo); passi.push({ passo: 'Sfondo', spiegazione: 'tenuto: ' + r.motivo }); }
  }

  // 3. ritaglio
  if (sfondo === 'rimosso') { c = cropToContent(c); passi.push({ passo: 'Ritaglio', spiegazione: `soggetto isolato in ${c.width}×${c.height} px` }); }

  // 4. palette
  const palette = kmeansPalette(c, 7);
  passi.push({ passo: 'Palette', spiegazione: palette.slice(0, 5).map(p => `${p.colore} (${Math.round(p.peso * 100)}%)`).join(', ') });

  // 5. bande
  const bande = readBands(c);
  const proporzioni = { larghezza: +(c.width / c.height).toFixed(3), altezza: 1 };

  const riferimento = { palette: palette.map(p => ({ colore: p.colore, peso: +p.peso.toFixed(3) })), bande: bande.sintesi, proporzioni, sfondo, passi: passi.map(p => p.passo) };
  const src2 = o.sorgente || stamp('foto', { dimensioni: { w: src.width, h: src.height } });
  const out = { passi, avvisi, limiti: LIMITI, palette, bande: bande.sintesi, proporzioni, ritaglio: c, ricetta: null, asset: null, anteprima: null };

  // 6. uscita
  switch (o.bersaglio) {
    case 'personaggio': {
      const r = personRecipe(bande, palette, c);
      out.ricetta = { formato: FORMATO, tipo: 'umano', seed: 1, ...r.valori, sorgente: src2, riferimento };
      passi.push({ passo: 'Ricetta personaggio', spiegazione: r.note.join('; ') });
      break;
    }
    case 'oggetto': case 'veicolo': case 'creatura': {
      const sat = palette.filter(p => p.s > 0.18).concat(palette.filter(p => p.s <= 0.18));
      const a = sat[0]?.colore || '#888888', b = sat[1]?.colore || '#dddddd';
      const map = { oggetto: { tipo: 'oggetto', colore: a, colore2: b }, veicolo: { tipo: 'veicolo', colore: a, colore2: b }, creatura: { tipo: 'creatura', pelo: a, ventre: lighter(palette)?.colore || b } }[o.bersaglio];
      out.ricetta = { formato: FORMATO, seed: 1, ...map, sorgente: src2, riferimento };
      passi.push({ passo: 'Ricetta', spiegazione: `colori principali ${a} e ${b}: scegli poi la forma (modello, oggetto o specie) nei cursori` });
      break;
    }
    case 'sprite': {
      const sp = styleSprite(c, o.stile, o.pixel, palette);
      const url = toDataURL(sp, 512);
      out.asset = { canvas: sp, meta: { motore: 'GPverse Engine', tipo: 'sprite', stile: o.stile, w: sp.width, h: sp.height, ancora: { x: Math.round(sp.width / 2), y: sp.height }, sorgente: src2 } };
      out.ricetta = { formato: FORMATO, tipo: 'immagine', seed: 1, uso: 'sprite', immagine: url.data, pxL: url.w, pxA: url.h, altezza: 1.8, stile: o.stile, sorgente: src2, riferimento };
      passi.push({ passo: 'Sprite', spiegazione: `${sp.width}×${sp.height} px, stile ${o.stile}${o.stile === 'pixel' ? ` (${o.pixel.size} px, palette ${o.pixel.palette})` : ''}` });
      break;
    }
    case 'texture': {
      const t = seamless(c, 512);
      const url = toDataURL(t, 512);
      out.asset = { canvas: t, meta: { motore: 'GPverse Engine', tipo: 'texture', w: t.width, h: t.height, piastrellabile: true, sorgente: src2 } };
      out.ricetta = { formato: FORMATO, tipo: 'immagine', seed: 1, uso: 'texture', immagine: url.data, pxL: url.w, pxA: url.h, altezza: 4, stile: 'originale', sorgente: src2, riferimento };
      passi.push({ passo: 'Texture', spiegazione: 'presa la zona centrale quadrata e fusi i bordi a specchio: si ripete senza cuciture' });
      break;
    }
    case 'tema-ui': {
      const tema = uiTheme(palette);
      out.asset = { tema, canvas: themePreview(tema), meta: { motore: 'GPverse Engine', tipo: 'tema-ui', ...tema, sorgente: src2 } };
      passi.push({ passo: 'Tema UI', spiegazione: `primario ${tema.primario}, superficie ${tema.superficie}, testo ${tema.testo} (contrasto ${tema.contrasto.testo}:1)` });
      break;
    }
  }
  out.anteprima = out.asset?.canvas || c;
  passi.push({ passo: 'Fatto', spiegazione: `in ${Math.round(performance.now() - t0)} ms, tutto sul tuo computer` });
  return out;
}

// ---------------------------------------------------------------------------------------------
function copy(src) { const c = newCanvas(src.width, src.height); ctxOf(c).drawImage(src, 0, 0); return c; }

export function whiteBalance(c) {
  // "punto bianco": le zone più chiare (2%) dovrebbero essere neutre; se sono tinte, la luce era colorata
  const x = ctxOf(c), im = x.getImageData(0, 0, c.width, c.height), d = im.data;
  const hist = new Uint32Array(766); let n = 0;
  for (let i = 0; i < d.length; i += 8) { if (d[i + 3] < 128) continue; hist[d[i] + d[i + 1] + d[i + 2]]++; n++; }
  if (!n) return null;
  let acc = 0, th = 765; for (let v = 765; v >= 0; v--) { acc += hist[v]; if (acc >= n * 0.02) { th = v; break; } }
  if (th < 360) return null;                       // immagine scura: niente bianchi affidabili
  let r = 0, g = 0, b = 0, k0 = 0;
  for (let i = 0; i < d.length; i += 8) { if (d[i + 3] < 128) continue; if (d[i] + d[i + 1] + d[i + 2] >= th) { r += d[i]; g += d[i + 1]; b += d[i + 2]; k0++; } }
  r /= k0; g /= k0; b /= k0; const m = Math.max(r, g, b);
  const k = [r, g, b].map(v => Math.min(1.25, Math.max(0.85, m / v)));
  if (k.every(v => Math.abs(v - 1) < 0.04)) return null;
  for (let i = 0; i < d.length; i += 4) { d[i] = Math.min(255, d[i] * k[0]); d[i + 1] = Math.min(255, d[i + 1] * k[1]); d[i + 2] = Math.min(255, d[i + 2] * k[2]); }
  x.putImageData(im, 0, 0);
  return k;
}

// sfondo: colori del bordo (fino a 3 gruppi) + riempimento dal bordo verso l'interno
export function removeBackground(c, tol = 0.16) {
  const w = c.width, h = c.height, x = ctxOf(c), im = x.getImageData(0, 0, w, h), d = im.data;
  const ring = [], step = Math.max(1, Math.round((w + h) / 400)), m = Math.max(2, Math.round(Math.min(w, h) * 0.02));
  for (let xx = 0; xx < w; xx += step) for (const yy of [0, m, h - 1, h - 1 - m]) { const i = (yy * w + xx) * 4; ring.push([d[i], d[i + 1], d[i + 2]]); }
  for (let yy = 0; yy < h; yy += step) for (const xx of [0, m, w - 1, w - 1 - m]) { const i = (yy * w + xx) * 4; ring.push([d[i], d[i + 1], d[i + 2]]); }
  const bg = kmeans(ring, 3).filter(g => g.peso > 0.08).map(g => g.c);
  const lim = tol * 255 * 3;
  const isBg = (i) => bg.some(b => dist([d[i], d[i + 1], d[i + 2]], b) < lim);
  // riempimento a partire dai pixel di bordo che sono "sfondo"
  const seen = new Uint8Array(w * h), stack = [];
  const push = (p) => { if (!seen[p] && isBg(p * 4)) { seen[p] = 1; stack.push(p); } };
  for (let xx = 0; xx < w; xx++) { push(xx); push((h - 1) * w + xx); }
  for (let yy = 0; yy < h; yy++) { push(yy * w); push(yy * w + w - 1); }
  while (stack.length) {
    const p = stack.pop(), px = p % w, py = (p / w) | 0;
    if (px > 0) push(p - 1); if (px < w - 1) push(p + 1); if (py > 0) push(p - w); if (py < h - 1) push(p + w);
  }
  let cnt = 0; for (let p = 0; p < w * h; p++) cnt += seen[p];
  const quota = cnt / (w * h);
  if (quota < 0.03) return { ok: false, motivo: 'non ho trovato uno sfondo uniforme ai bordi (il soggetto tocca i bordi o lo sfondo è a disegni)' };
  if (quota > 0.97) return { ok: false, motivo: 'lo sfondo e il soggetto hanno colori troppo simili: prova a ridurre la tolleranza o a cambiare sfondo' };
  // bordo morbido: alpha intermedia sui pixel di confine
  for (let p = 0; p < w * h; p++) {
    if (seen[p]) { d[p * 4 + 3] = 0; continue; }
    const px = p % w, py = (p / w) | 0;
    let nb = 0; if (px > 0 && seen[p - 1]) nb++; if (px < w - 1 && seen[p + 1]) nb++; if (py > 0 && seen[p - w]) nb++; if (py < h - 1 && seen[p + w]) nb++;
    if (nb) d[p * 4 + 3] = 255 - nb * 45;
  }
  x.putImageData(im, 0, 0);
  return { ok: true, quota, colori: bg.map(b => hex({ r: b[0], g: b[1], b: b[2] })) };
}

export function cropToContent(c, pad = 0.04) {
  const w = c.width, h = c.height, d = ctxOf(c).getImageData(0, 0, w, h).data;
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[(y * w + x) * 4 + 3] > 40) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  if (x1 < 0) return c;
  const p = Math.round(Math.max(x1 - x0, y1 - y0) * pad);
  x0 = Math.max(0, x0 - p); y0 = Math.max(0, y0 - p); x1 = Math.min(w - 1, x1 + p); y1 = Math.min(h - 1, y1 + p);
  const out = newCanvas(x1 - x0 + 1, y1 - y0 + 1);
  ctxOf(out).drawImage(c, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
  return out;
}

// k-means su un elenco di [r,g,b]
function kmeans(px, k, iter = 10) {
  if (!px.length) return [];
  let cent = Array.from({ length: k }, (_, i) => px[Math.floor((i + 0.5) / k * px.length)].slice());
  let counts = new Array(k).fill(0);
  for (let it = 0; it < iter; it++) {
    const sum = cent.map(() => [0, 0, 0]); counts = new Array(k).fill(0);
    for (const p of px) { let b = 0, bd = 1e9; for (let j = 0; j < k; j++) { const dd = (p[0] - cent[j][0]) ** 2 + (p[1] - cent[j][1]) ** 2 + (p[2] - cent[j][2]) ** 2; if (dd < bd) { bd = dd; b = j; } } sum[b][0] += p[0]; sum[b][1] += p[1]; sum[b][2] += p[2]; counts[b]++; }
    cent = cent.map((c, j) => counts[j] ? [sum[j][0] / counts[j], sum[j][1] / counts[j], sum[j][2] / counts[j]] : c);
  }
  return cent.map((c, j) => ({ c, peso: counts[j] / px.length }));
}
function samples(c, rect = null, maxN = 6000) {
  const w = c.width, h = c.height, d = ctxOf(c).getImageData(0, 0, w, h).data;
  const [rx, ry, rw, rh] = rect || [0, 0, w, h], px = [];
  const step = Math.max(1, Math.floor(Math.sqrt((rw * rh) / maxN)));
  for (let y = Math.max(0, ry | 0); y < Math.min(h, ry + rh); y += step) for (let x = Math.max(0, rx | 0); x < Math.min(w, rx + rw); x += step) { const i = (y * w + x) * 4; if (d[i + 3] > 128) px.push([d[i], d[i + 1], d[i + 2]]); }
  return px;
}
export function kmeansPalette(c, k = 6, rect = null) {
  return kmeans(samples(c, rect), k).filter(g => g.peso > 0.005).map(g => { const col = hex({ r: g.c[0], g: g.c[1], b: g.c[2] }); return { colore: col, peso: g.peso, ...rgb2hsl(parse(col)) }; }).sort((a, b) => b.peso - a.peso);
}
const lighter = (pal) => [...pal].sort((a, b) => b.l - a.l)[0];

// colore dominante di una fascia orizzontale (frazioni dell'altezza del soggetto)
function band(c, y0, y1, k = 3, x0 = 0, x1 = 1) {
  const p = kmeansPalette(c, k, [c.width * x0, c.height * y0, c.width * (x1 - x0), Math.max(1, c.height * (y1 - y0))]);
  return p;
}
// larghezza piena del soggetto a una certa altezza (frazione)
function widthAt(c, f) {
  const y = Math.min(c.height - 1, Math.round(c.height * f)), d = ctxOf(c).getImageData(0, y, c.width, 1).data;
  let a = -1, b = -1; for (let x = 0; x < c.width; x++) if (d[x * 4 + 3] > 100) { if (a < 0) a = x; b = x; }
  return a < 0 ? 0 : (b - a + 1) / c.height;
}
export function readBands(c) {
  const B = {
    alto: band(c, 0, 0.06, 2), testa: band(c, 0.05, 0.13, 3, 0.25, 0.75), busto: band(c, 0.18, 0.44, 3, 0.15, 0.85),
    vita: band(c, 0.46, 0.57, 2, 0.2, 0.8), gambe: band(c, 0.62, 0.86, 3), piedi: band(c, 0.9, 1, 2),
  };
  const top = (k) => B[k][0]?.colore;
  return { B, sintesi: { alto: top('alto'), centro: top('busto'), basso: top('gambe') }, spalle: widthAt(c, 0.22) };
}

// motivo della maglia: righe verticali (strisce), orizzontali (cerchi) o metà
function shirtPattern(c, cols) {
  if (cols.length < 2 || cols[1].peso < 0.18) return 'tinta unita';
  const A = parse(cols[0].colore), Bc = parse(cols[1].colore);
  const w = c.width, h = c.height, d = ctxOf(c).getImageData(0, 0, w, h).data;
  const lab = (x, y) => { const i = (y * w + x) * 4; if (d[i + 3] < 120) return -1; const p = [d[i], d[i + 1], d[i + 2]]; return dist(p, [A.r, A.g, A.b]) < dist(p, [Bc.r, Bc.g, Bc.b]) ? 0 : 1; };
  const run = (pts) => { let tr = 0, prev = -1; for (const [x, y] of pts) { const v = lab(x, y); if (v < 0) continue; if (prev >= 0 && v !== prev) tr++; prev = v; } return tr; };
  const yMid = Math.round(h * 0.3), xMid = Math.round(w * 0.5);
  const hor = [], ver = []; for (let x = Math.round(w * 0.2); x < w * 0.8; x++) hor.push([x, yMid]); for (let y = Math.round(h * 0.18); y < h * 0.44; y++) ver.push([xMid, y]);
  const th = run(hor), tv = run(ver);
  if (th >= 4 && th > tv * 1.5) return 'strisce';
  if (tv >= 4 && tv > th * 1.5) return 'cerchi';
  // metà: sinistra e destra diverse
  const L = run([[Math.round(w * 0.3), yMid]]), left = lab(Math.round(w * 0.32), yMid), right = lab(Math.round(w * 0.68), yMid);
  void L; if (left >= 0 && right >= 0 && left !== right && th <= 3) return 'metà';
  return 'tinta unita';
}
function isSkin(p) { return p.h >= 5 && p.h <= 50 && p.s >= 0.15 && p.s <= 0.75 && p.l >= 0.2 && p.l <= 0.88; }

function personRecipe(bands, palette, c) {
  const { B } = bands, note = [], v = {};
  const skin = [...B.testa, ...palette].find(isSkin);
  if (skin) { v.pelle = skin.colore; note.push(`pelle ${skin.colore}`); } else note.push('pelle non riconosciuta (volto coperto o luce colorata): resta quella di base');
  const hair = B.alto.find(p => !isSkin(p)) || B.alto[0];
  if (hair) { v.coloreCapelli = hair.l > 0.82 ? '#d0ccc8' : hair.colore; note.push(`capelli ${v.coloreCapelli}`); }
  const shirt = B.busto.filter(p => !(skin && dist3(p.colore, skin.colore) < 60));
  if (shirt[0]) { v.colore1 = shirt[0].colore; v.calzettoni = shirt[0].colore; v.colore2 = shirt[1] && shirt[1].peso > 0.15 ? shirt[1].colore : (shirt[0].l > 0.6 ? darken(shirt[0].colore, 0.5) : '#f4f4f4'); }
  v.motivo = shirtPattern(c, shirt.length ? shirt : B.busto);
  note.push(`maglia ${v.colore1 || '?'} / ${v.colore2 || '?'}, motivo "${v.motivo}"`);
  const pants = B.vita.find(p => !(skin && dist3(p.colore, skin.colore) < 60)); if (pants) { v.pantaloni = pants.colore; note.push(`pantaloni ${pants.colore}`); }
  const legs = B.gambe.find(p => !(skin && dist3(p.colore, skin.colore) < 60)); if (legs && legs.peso > 0.25) v.calzettoni = legs.colore;
  const feet = B.piedi[0]; if (feet) v.scarpe = feet.colore;
  // corporatura dalla larghezza delle spalle rispetto all'altezza (persona intera, in piedi)
  const r = bands.spalle;
  if (r > 0.12 && r < 0.6) { v.corporatura = +Math.min(1, Math.max(0, (r - 0.2) / 0.16)).toFixed(2); note.push(`corporatura stimata ${v.corporatura} (spalle ${Math.round(r * 100)}% dell'altezza)`); }
  else note.push('corporatura non stimabile (serve la figura intera, in piedi)');
  // capelli lunghi: il colore dei capelli scende ai lati del collo (sotto la testa, sopra le spalle)
  if (hair) {
    const sx = band(c, 0.12, 0.2, 2, 0.3, 0.42)[0], dx = band(c, 0.12, 0.2, 2, 0.58, 0.7)[0];
    if (sx && dx && dist3(sx.colore, hair.colore) < 50 && dist3(dx.colore, hair.colore) < 50) { v.capelli = 'lunghi'; note.push('capelli lunghi (scendono ai lati del collo)'); }
  }
  v.abito = 'calcio';
  return { valori: v, note };
}
const dist3 = (a, b) => { const A = parse(a), B = parse(b); return Math.abs(A.r - B.r) + Math.abs(A.g - B.g) + Math.abs(A.b - B.b); };

// sprite nello stile chiesto
function styleSprite(c, stile, px, palette) {
  if (stile === 'pixel') {
    const pal = px.palette === 'propria' ? palette.map(p => p.colore).concat(['#141018', '#f4f0e8']) : (PALETTES[px.palette] || PALETTES.avventura);
    const k = px.size / Math.max(c.width, c.height);
    return pixelate(c, { width: Math.max(4, Math.round(c.width * k)), height: Math.max(4, Math.round(c.height * k)), palette: pal, dither: 0.2, outline: 'auto' });
  }
  if (stile === 'cartone') {
    // posterizzazione sulla palette propria (8 colori) + contorno scuro
    const pal = palette.slice(0, 8).map(p => p.colore);
    const q = pixelate(c, { width: c.width, height: c.height, palette: pal, dither: 0, outline: null, alphaCut: 0.4 });
    return outline(q, '#1a1222', Math.max(2, Math.round(Math.max(c.width, c.height) / 180)));
  }
  return c;
}

// piastrella senza cuciture: quadrato centrale + fusione a specchio dei bordi
export function seamless(c, size = 512) {
  const s = Math.min(c.width, c.height), sq = newCanvas(size, size), q = ctxOf(sq);
  q.drawImage(c, (c.width - s) / 2, (c.height - s) / 2, s, s, 0, 0, size, size);
  const out = newCanvas(size, size), o = ctxOf(out);
  // sposto di mezza piastrella: le cuciture finiscono al centro, dove le copro sfumando
  for (const [dx, dy] of [[0, 0], [-1, 0], [0, -1], [-1, -1]]) o.drawImage(sq, size / 2 + dx * size, size / 2 + dy * size);
  const g = o.createRadialGradient(size / 2, size / 2, size * 0.1, size / 2, size / 2, size * 0.5);
  g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
  const mask = newCanvas(size, size), m = ctxOf(mask); m.drawImage(sq, 0, 0); m.globalCompositeOperation = 'destination-in'; m.fillStyle = g; m.fillRect(0, 0, size, size);
  o.drawImage(mask, 0, 0);
  return out;
}

// ---- tema per interfacce (base del blocco UI della V.0.2.0) -----------------------------
function contrast(a, b) { const la = relLum(a), lb = relLum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); }
function relLum(c) { const { r, g, b } = parse(c); const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); }
export function uiTheme(palette) {
  const vivid = [...palette].sort((a, b) => (b.s * (1 - Math.abs(b.l - 0.5))) - (a.s * (1 - Math.abs(a.l - 0.5))));
  const primario = vivid[0]?.colore || '#3a6ae0', secondario = vivid[1]?.colore || mix(primario, '#ffffff', 0.4);
  const scuro = luminance(palette[0]?.colore || '#202020') < 0.5;
  const superficie = scuro ? mix(darken(palette[0]?.colore || '#181820', 0.25), '#0e0d16', 0.6) : mix(palette[0]?.colore || '#f4f4f4', '#ffffff', 0.85);
  const testo = contrast('#ffffff', superficie) > contrast('#14121c', superficie) ? '#f4f2f8' : '#14121c';
  // il secondario deve staccarsi dalla superficie (almeno 3:1, regola per bordi e icone)
  let sec = secondario; for (let i = 0; i < 12 && contrast(sec, superficie) < 3; i++) sec = scuro ? mix(sec, '#ffffff', 0.18) : darken(sec, 0.08);
  const suPrimario = contrast('#ffffff', primario) >= contrast('#14121c', primario) ? '#ffffff' : '#14121c';
  const t = { schema: scuro ? 'scuro' : 'chiaro', primario, secondario: sec, superficie, superficie2: mix(superficie, testo, 0.07), bordo: mix(superficie, testo, 0.18), testo, testoTenue: mix(testo, superficie, 0.4), suPrimario, raggio: 10 };
  t.contrasto = { testo: +contrast(t.testo, superficie).toFixed(1), pulsante: +contrast(suPrimario, primario).toFixed(1), secondario: +contrast(sec, superficie).toFixed(1) };
  t.accessibile = t.contrasto.testo >= 4.5 && t.contrasto.pulsante >= 4.5;
  return t;
}
export function themePreview(t) {
  const c = newCanvas(360, 220), x = ctxOf(c);
  x.fillStyle = t.superficie; x.fillRect(0, 0, 360, 220);
  x.fillStyle = t.superficie2; roundRect(x, 16, 16, 328, 188, t.raggio); x.fill(); x.strokeStyle = t.bordo; x.lineWidth = 1.5; x.stroke();
  x.fillStyle = t.testo; x.font = '700 18px system-ui, sans-serif'; x.fillText('Titolo del pannello', 32, 50);
  x.fillStyle = t.testoTenue; x.font = '13px system-ui, sans-serif'; x.fillText('Testo secondario e descrizioni', 32, 74);
  x.fillStyle = t.superficie; roundRect(x, 32, 92, 296, 34, 8); x.fill(); x.strokeStyle = t.bordo; x.stroke(); x.fillStyle = t.testoTenue; x.fillText('Campo di testo…', 44, 114);
  x.fillStyle = t.primario; roundRect(x, 32, 144, 130, 38, 9); x.fill(); x.fillStyle = t.suPrimario; x.font = '700 14px system-ui, sans-serif'; x.fillText('Conferma', 63, 168);
  x.strokeStyle = t.secondario; x.lineWidth = 2; roundRect(x, 176, 144, 130, 38, 9); x.stroke(); x.fillStyle = t.secondario; x.fillText('Annulla', 213, 168);
  return c;
}
function roundRect(x, a, b, w, h, r) { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); }

// immagine → dataURL compatto (webp, lato massimo)
export function toDataURL(c, max = 512) {
  const k = Math.min(1, max / Math.max(c.width, c.height));
  const o = newCanvas(Math.max(1, Math.round(c.width * k)), Math.max(1, Math.round(c.height * k)));
  const x = ctxOf(o); x.imageSmoothingEnabled = k < 1; x.drawImage(c, 0, 0, o.width, o.height);
  let data = o.toDataURL('image/webp', 0.88);
  if (!data.startsWith('data:image/webp')) data = o.toDataURL('image/png');
  return { data, w: o.width, h: o.height };
}
