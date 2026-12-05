// GPverse Engine · core/ui — COMPONENTI D'INTERFACCIA (SVG puro)
// pulsante · campo · pannello · interruttore · casella · cursore · barra
// Ogni componente rispetta il tema (core/ui/tokens.js) e il suo "materiale":
//   piatto · morbido (luce dall'alto, ombra morbida) · vetro · metallo (spazzolato, smussato)
//   fantasy (cornice dorata) · pixel (bordi a gradini, niente sfumature)
// Uscita: { svg, w, h, nineSlice, meta }. nineSlice = margini da non stirare (per i giochi).
import { mix, darken, lighten, ensure } from './tokens.js';
import { iconFragment } from './icons.js';

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let uid = 0; const id = (p) => `${p}${(++uid).toString(36)}`;
const wrap = (w, h, body, defs = '', pad = 0) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w + pad * 2}" height="${h + pad * 2}" viewBox="${-pad} ${-pad} ${w + pad * 2} ${h + pad * 2}"><defs>${defs}</defs>${body}</svg>`;
const textW = (s, size, t) => String(s || '').length * size * (t.materiale === 'pixel' ? 0.82 : 0.56);

// forma con angoli arrotondati o "a gradini" (pixel)
function shapePath(x, y, w, h, r, pixel) {
  if (pixel) { const s = Math.max(2, Math.round(Math.min(w, h) * 0.08)); return `M${x + s} ${y}H${x + w - s}V${y + s}H${x + w}V${y + h - s}H${x + w - s}V${y + h}H${x + s}V${y + h - s}H${x}V${y + s}H${x + s}Z`; }
  r = Math.min(r, w / 2, h / 2);
  return `M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z`;
}

// superficie "materiale": restituisce { defs, body }
export function surface(t, { x = 0, y = 0, w, h, r = t.raggio, base, stato = 'normale', materiale = t.materiale, bordo = null, ombra = true }) {
  let b = base;
  if (stato === 'sopra') b = t.schema === 'scuro' ? lighten(b, 0.06) : darken(b, 0.04);
  if (stato === 'premuto') b = darken(b, 0.08);
  if (stato === 'disattivo') b = mix(b, t.superficie, 0.55);
  const pressed = stato === 'premuto', off = pressed ? 1 : 0, d = shapePath(x, y + off, w, h, r, materiale === 'pixel');
  const defs = [], body = [];
  const sh = id('o');
  if (ombra && !pressed && stato !== 'disattivo' && materiale !== 'piatto' && materiale !== 'pixel') {
    const big = materiale === 'vetro' ? 8 : 3, dy = materiale === 'vetro' ? 6 : 2;
    defs.push(`<filter id="${sh}" x="-30%" y="-30%" width="160%" height="180%"><feDropShadow dx="0" dy="${dy * t.densita}" stdDeviation="${big}" flood-color="${t.schema === 'scuro' ? '#000' : '#141228'}" flood-opacity="${t.schema === 'scuro' ? 0.5 : 0.22}"/></filter>`);
  }
  const filt = defs.length ? ` filter="url(#${sh})"` : '';
  const g = id('g');
  switch (materiale) {
    case 'piatto':
      body.push(`<path d="${d}" fill="${b}" stroke="${bordo || darken(b, 0.12)}" stroke-width="1"/>`); break;
    case 'morbido':
      defs.push(`<linearGradient id="${g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${pressed ? darken(b, 0.05) : lighten(b, 0.07)}"/><stop offset="1" stop-color="${pressed ? lighten(b, 0.02) : darken(b, 0.07)}"/></linearGradient>`);
      body.push(`<path d="${d}" fill="url(#${g})"${filt} stroke="${bordo || darken(b, 0.18)}" stroke-width="1"/>`);
      if (!pressed) body.push(`<path d="${shapePath(x + 1, y + 1, w - 2, h - 2, Math.max(0, r - 1), false)}" fill="none" stroke="#ffffff" stroke-opacity=".22" stroke-width="1" stroke-dasharray="${w * 2} 9999"/>`);
      break;
    case 'vetro': {
      const g2 = id('v');
      defs.push(`<linearGradient id="${g2}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity=".38"/><stop offset=".5" stop-color="#ffffff" stop-opacity=".06"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>`);
      body.push(`<path d="${d}" fill="${b}" fill-opacity=".62"${filt}/>`, `<path d="${d}" fill="url(#${g2})" stroke="#ffffff" stroke-opacity=".45" stroke-width="1"/>`);
      break;
    }
    case 'metallo': {
      defs.push(`<linearGradient id="${g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${lighten(b, 0.3)}"/><stop offset=".42" stop-color="${b}"/><stop offset=".55" stop-color="${darken(b, 0.12)}"/><stop offset="1" stop-color="${lighten(b, 0.08)}"/></linearGradient>`);
      const br = id('b');
      defs.push(`<pattern id="${br}" width="4" height="${h}" patternUnits="userSpaceOnUse"><rect width="1" height="${h}" fill="#ffffff" opacity=".05"/><rect x="2" width="1" height="${h}" fill="#000" opacity=".05"/></pattern>`);
      body.push(`<path d="${d}" fill="url(#${g})"${filt}/>`, `<path d="${d}" fill="url(#${br})"/>`);
      body.push(`<path d="${d}" fill="none" stroke="${darken(b, 0.45)}" stroke-width="1.5"/>`, `<path d="${shapePath(x + 1.5, y + 1.5 + off, w - 3, h - 3, Math.max(0, r - 1.5), false)}" fill="none" stroke="${lighten(b, 0.45)}" stroke-opacity=".7" stroke-width="1"/>`);
      break;
    }
    case 'fantasy': {
      const gold = t.metallo, fg = id('f');
      defs.push(`<linearGradient id="${fg}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${lighten(gold, 0.3)}"/><stop offset=".5" stop-color="${gold}"/><stop offset="1" stop-color="${darken(gold, 0.35)}"/></linearGradient>`);
      defs.push(`<linearGradient id="${g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${lighten(b, 0.06)}"/><stop offset="1" stop-color="${darken(b, 0.18)}"/></linearGradient>`);
      body.push(`<path d="${d}" fill="url(#${g})"${filt} stroke="url(#${fg})" stroke-width="3"/>`);
      body.push(`<path d="${shapePath(x + 4, y + 4 + off, w - 8, h - 8, Math.max(0, r - 2), false)}" fill="none" stroke="${darken(gold, 0.2)}" stroke-opacity=".7" stroke-width="1"/>`);
      for (const [cx, cy] of [[x, y + off], [x + w, y + off], [x, y + h + off], [x + w, y + h + off]]) body.push(`<path d="M${cx} ${cy - 4.5}L${cx + 4.5} ${cy}L${cx} ${cy + 4.5}L${cx - 4.5} ${cy}Z" fill="url(#${fg})" stroke="${darken(gold, 0.5)}" stroke-width=".8"/>`);
      break;
    }
    case 'pixel': {
      const s = Math.max(2, Math.round(Math.min(w, h) * 0.08));
      body.push(`<path d="${d}" fill="${b}" stroke="${darken(b, 0.55)}" stroke-width="${s}" shape-rendering="crispEdges" paint-order="stroke"/>`);
      if (!pressed) body.push(`<rect x="${x + s}" y="${y + s}" width="${w - s * 2}" height="${s}" fill="${lighten(b, 0.2)}" shape-rendering="crispEdges"/>`, `<rect x="${x + s}" y="${y + h - s * 2}" width="${w - s * 2}" height="${s}" fill="${darken(b, 0.18)}" shape-rendering="crispEdges"/>`);
      break;
    }
  }
  if (stato === 'focus') body.push(`<path d="${shapePath(x - 3, y - 3, w + 6, h + 6, r + 3, materiale === 'pixel')}" fill="none" stroke="${t.focus}" stroke-width="2"/>`);
  return { defs: defs.join(''), body: body.join('') };
}

const label = (t, x, y, s, size, color, anchor = 'middle', weight = 600) => `<text x="${x}" y="${y}" font-family='${t.font}' font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}" dominant-baseline="central"${t.materiale === 'pixel' ? ' style="font-smooth:never"' : ''}>${esc(s)}</text>`;

// ---- PULSANTE ------------------------------------------------------------------------------
export function button(t, { testo = 'Conferma', variante = 'primario', stato = 'normale', icona = null, w = null, h = null, dimensione = 'media' } = {}) {
  const k = { piccola: 0.8, media: 1, grande: 1.25 }[dimensione] * t.densita;
  const fs = Math.round((t.materiale === 'pixel' ? 11 : 15) * k), H = h || Math.round(44 * k), ic = icona ? Math.round(20 * k) : 0;
  const W = w || Math.round(textW(testo, fs, t) + ic + (icona && testo ? 8 : 0) + 36 * k);
  let base = t.primario, fg = t.suPrimario, bordo = null;
  if (variante === 'secondario') { base = t.superficie3; fg = t.testo; }
  if (variante === 'pericolo') { base = t.errore; fg = '#ffffff'; }
  if (variante === 'fantasma') { base = t.superficie; fg = ensure(t.primario, t.superficie, 4.5); bordo = fg; }
  if (stato === 'disattivo') fg = mix(fg, t.superficie, 0.45);
  const pad = 10;
  const s = variante === 'fantasma' && t.materiale !== 'pixel'
    ? { defs: '', body: `<path d="${shapePath(0, stato === 'premuto' ? 1 : 0, W, H, t.raggio, false)}" fill="${stato === 'sopra' ? mix(t.superficie, t.primario, 0.12) : 'none'}" stroke="${bordo}" stroke-width="1.5"/>` + (stato === 'focus' ? `<path d="${shapePath(-3, -3, W + 6, H + 6, t.raggio + 3, false)}" fill="none" stroke="${t.focus}" stroke-width="2"/>` : '') }
    : surface(t, { w: W, h: H, base, stato, bordo });
  const off = stato === 'premuto' ? 1 : 0, cx = W / 2 + (icona && testo ? (ic + 8) / 2 : 0);
  let body = s.body;
  if (icona) body += iconFragment(icona, { x: (testo ? W / 2 - (textW(testo, fs, t) + ic + 8) / 2 : W / 2 - ic / 2), y: H / 2 - ic / 2 + off, size: ic, colore: fg, tratto: 2.2 });
  if (testo) body += label(t, cx, H / 2 + off + 0.5, testo, fs, fg);
  return { svg: wrap(W, H, body, s.defs, pad), w: W + pad * 2, h: H + pad * 2, nineSlice: nine(t, pad), meta: { componente: 'pulsante', variante, stato, testo, padding: pad } };
}
const nine = (t, pad) => { const m = Math.max(6, t.raggio + 4) + pad; return { sinistra: m, destra: m, alto: m, basso: m }; };

// ---- CAMPO DI TESTO -------------------------------------------------------------------------
export function field(t, { etichetta = 'Nome', valore = '', segnaposto = 'Scrivi qui…', stato = 'normale', icona = null, messaggio = '', w = 280 } = {}) {
  const k = t.densita, fs = Math.round((t.materiale === 'pixel' ? 10 : 14) * k), H = Math.round(42 * k), lab = etichetta ? Math.round(22 * k) : 0, msg = messaggio || stato === 'errore' ? Math.round(20 * k) : 0, pad = 10;
  const bordo = stato === 'errore' ? t.errore : stato === 'focus' ? t.focus : t.bordo;
  const mat = t.materiale === 'metallo' || t.materiale === 'fantasy' ? 'morbido' : t.materiale;
  const s = surface(t, { y: lab, w, h: H, base: stato === 'disattivo' ? t.superficie2 : mix(t.superficie, '#000000', t.schema === 'scuro' ? 0.15 : 0), stato: stato === 'focus' ? 'normale' : stato === 'errore' ? 'normale' : stato, materiale: mat, bordo, ombra: false });
  let body = '';
  if (etichetta) body += label(t, 2, lab / 2 - 2, etichetta, Math.round(fs * 0.9), t.testoTenue, 'start', 600);
  body += s.body;
  body += `<path d="${shapePath(0, lab, w, H, t.raggio, t.materiale === 'pixel')}" fill="none" stroke="${bordo}" stroke-width="${stato === 'focus' || stato === 'errore' ? 2 : 1}"/>`;
  if (stato === 'focus') body += `<path d="${shapePath(-3, lab - 3, w + 6, H + 6, t.raggio + 3, t.materiale === 'pixel')}" fill="none" stroke="${t.focus}" stroke-opacity=".35" stroke-width="3"/>`;
  const ic = icona ? Math.round(18 * k) : 0;
  if (icona) body += iconFragment(icona, { x: 12, y: lab + H / 2 - ic / 2, size: ic, colore: t.testoTenue, tratto: 2 });
  const tx = 12 + (icona ? ic + 8 : 0);
  body += label(t, tx, lab + H / 2, valore || segnaposto, fs, valore ? t.testo : t.testoTenue, 'start', 400);
  if (stato === 'focus') body += `<rect x="${tx + textW(valore, fs, t) + 2}" y="${lab + H / 2 - fs * 0.6}" width="1.6" height="${fs * 1.2}" fill="${t.focus}"/>`;
  if (msg) body += label(t, 2, lab + H + msg / 2 + 2, messaggio || 'Campo obbligatorio', Math.round(fs * 0.85), stato === 'errore' ? t.errore : t.testoTenue, 'start', 500);
  return { svg: wrap(w, lab + H + msg, body, s.defs, pad), w: w + pad * 2, h: lab + H + msg + pad * 2, nineSlice: { sinistra: pad + 12, destra: pad + 12, alto: pad + lab + 8, basso: pad + 8 + msg }, meta: { componente: 'campo', stato, etichetta } };
}

// ---- PANNELLO / FINESTRA ----------------------------------------------------------------------
export function panel(t, { titolo = 'Pannello', w = 360, h = 220, icona = null, chiudi = true } = {}) {
  const pad = 14, bar = titolo ? Math.round(40 * t.densita) : 0;
  const s = surface(t, { w, h, base: t.superficie2, stato: 'normale' });
  let body = s.body;
  if (titolo) {
    body += `<line x1="${t.materiale === 'fantasy' ? 8 : 1}" y1="${bar}" x2="${w - (t.materiale === 'fantasy' ? 8 : 1)}" y2="${bar}" stroke="${t.materiale === 'fantasy' ? t.metallo : t.bordo}" stroke-width="${t.materiale === 'pixel' ? 2 : 1}"/>`;
    if (icona) body += iconFragment(icona, { x: 14, y: bar / 2 - 9, size: 18, colore: t.primario });
    body += label(t, icona ? 40 : 16, bar / 2, titolo, Math.round((t.materiale === 'pixel' ? 11 : 15) * t.densita), t.testo, 'start', 700);
    if (chiudi) body += iconFragment('chiudi', { x: w - 30, y: bar / 2 - 8, size: 16, colore: t.testoTenue });
  }
  const m = Math.max(12, t.raggio + 6) + pad;
  return { svg: wrap(w, h, body, s.defs, pad), w: w + pad * 2, h: h + pad * 2, nineSlice: { sinistra: m, destra: m, alto: m + bar, basso: m }, meta: { componente: 'pannello', titolo, barraTitolo: bar } };
}

// ---- piccoli controlli -------------------------------------------------------------------------
export function toggle(t, { acceso = true, stato = 'normale' } = {}) {
  const W = Math.round(52 * t.densita), H = Math.round(30 * t.densita), pad = 8, px = t.materiale === 'pixel';
  const tr = surface(t, { w: W, h: H, r: px ? 0 : H / 2, base: acceso ? t.primario : t.superficie3, stato, ombra: false });
  const kr = H / 2 - 3, kx = acceso ? W - H / 2 : H / 2;
  const knob = px ? `<rect x="${kx - kr}" y="${3}" width="${kr * 2}" height="${kr * 2}" fill="#f4f4f4" stroke="#222" stroke-width="2" shape-rendering="crispEdges"/>` : `<circle cx="${kx}" cy="${H / 2}" r="${kr}" fill="#ffffff" stroke="${darken(acceso ? t.primario : t.superficie3, 0.25)}" stroke-width="1"/><circle cx="${kx}" cy="${H / 2 - kr * 0.35}" r="${kr * 0.55}" fill="#ffffff" opacity=".6"/>`;
  return { svg: wrap(W, H, tr.body + knob, tr.defs, pad), w: W + pad * 2, h: H + pad * 2, meta: { componente: 'interruttore', acceso } };
}
export function checkbox(t, { spuntata = true, stato = 'normale', testo = 'Ricordami' } = {}) {
  const S = Math.round(22 * t.densita), pad = 8, fs = Math.round(14 * t.densita), W = S + (testo ? 10 + textW(testo, fs, t) : 0);
  const b = surface(t, { w: S, h: S, r: Math.min(5, t.raggio), base: spuntata ? t.primario : t.superficie, stato, bordo: spuntata ? null : t.bordo, ombra: false });
  let body = b.body; if (!spuntata) body += `<path d="${shapePath(0, 0, S, S, Math.min(5, t.raggio), t.materiale === 'pixel')}" fill="none" stroke="${t.bordo}" stroke-width="1.5"/>`;
  if (spuntata) body += iconFragment('conferma', { x: 2, y: 2, size: S - 4, colore: t.suPrimario, tratto: 3 });
  if (testo) body += label(t, S + 10, S / 2, testo, fs, t.testo, 'start', 400);
  return { svg: wrap(W, S, body, b.defs, pad), w: W + pad * 2, h: S + pad * 2, meta: { componente: 'casella', spuntata } };
}
export function slider(t, { valore = 0.6, w = 240 } = {}) {
  const H = Math.round(28 * t.densita), pad = 8, th = 6, y = H / 2 - th / 2;
  const tr = surface(t, { y, w, h: th, r: th / 2, base: t.superficie3, ombra: false });
  const fl = surface(t, { y, w: Math.max(th, w * valore), h: th, r: th / 2, base: t.primario, ombra: false });
  const kx = w * valore, kr = H / 2 - 3;
  const knob = t.materiale === 'pixel' ? `<rect x="${kx - kr}" y="3" width="${kr * 2}" height="${kr * 2}" fill="#f4f4f4" stroke="#222" stroke-width="2"/>` : `<circle cx="${kx}" cy="${H / 2}" r="${kr}" fill="#ffffff" stroke="${t.primario}" stroke-width="2"/>`;
  return { svg: wrap(w, H, tr.body + fl.body + knob, tr.defs + fl.defs, pad), w: w + pad * 2, h: H + pad * 2, meta: { componente: 'cursore', valore } };
}
export function progress(t, { valore = 0.45, w = 260, testo = true } = {}) {
  const H = Math.round(18 * t.densita), pad = 8;
  const tr = surface(t, { w, h: H, r: H / 2, base: t.superficie3, ombra: false });
  const fl = surface(t, { w: Math.max(H, w * valore), h: H, r: H / 2, base: t.successo, ombra: false });
  const txt = testo ? label(t, w / 2, H / 2, Math.round(valore * 100) + '%', Math.round(11 * t.densita), t.testo, 'middle', 700) : '';
  return { svg: wrap(w, H, tr.body + fl.body + txt, tr.defs + fl.defs, pad), w: w + pad * 2, h: H + pad * 2, meta: { componente: 'barra', valore } };
}
