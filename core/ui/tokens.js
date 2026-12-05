// GPverse Engine · core/ui — TEMA (design token)
// Un solo oggetto "tema" decide l'aspetto di TUTTI i componenti: colori, materiale, raggi, ombre,
// spaziature, carattere. Puro JavaScript: funziona nel browser e in Node (servizio, CLI).
import { parse, hex, mix, darken, lighten, rgb2hsl, hsl2rgb } from '../../src/color.js';

export const MATERIALI = ['piatto', 'morbido', 'vetro', 'metallo', 'fantasy', 'pixel'];

// contrasto WCAG 2.x
export function relLum(c) { const { r, g, b } = parse(c); const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); }
export function contrast(a, b) { const la = relLum(a), lb = relLum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); }
const best = (bg, a = '#ffffff', b = '#14121c') => contrast(a, bg) >= contrast(b, bg) ? a : b;
// schiarisce o scurisce finché il contrasto con lo sfondo non raggiunge il minimo
export function ensure(c, bg, min = 4.5) {
  let x = c; const up = relLum(bg) < 0.4;
  for (let i = 0; i < 20 && contrast(x, bg) < min; i++) x = up ? lighten(x, 0.05) : darken(x, 0.05);
  return x;
}
const sat = (c, k) => { const h = rgb2hsl(parse(c)); return hex(hsl2rgb(h.h, Math.min(1, h.s * k), h.l)); };

// tema completo da pochi valori. Tutti i campi sono facoltativi.
// { primario, secondario, superficie, schema: 'scuro'|'chiaro', materiale, raggio, densita, font, palette:[…] }
export function theme(input = {}) {
  let { primario, secondario, superficie, schema } = input;
  // da una palette (es. digitalizzata da foto): il colore più vivo diventa primario
  if (input.palette?.length && !primario) {
    const pal = input.palette.map(p => (typeof p === 'string' ? { colore: p } : p)).map(p => ({ ...p, ...rgb2hsl(parse(p.colore)) }));
    const vivid = [...pal].sort((a, b) => (b.s * (1 - Math.abs(b.l - 0.5))) - (a.s * (1 - Math.abs(a.l - 0.5))));
    primario = vivid[0].colore; secondario = secondario || vivid[1]?.colore;
    if (!schema) schema = relLum(pal[0].colore) < 0.3 ? 'scuro' : 'chiaro';
  }
  primario = primario || '#5b6cff';
  schema = schema || (superficie ? (relLum(superficie) < 0.35 ? 'scuro' : 'chiaro') : 'scuro');
  const scuro = schema === 'scuro';
  superficie = superficie || (scuro ? mix(darken(primario, 0.42), '#0d0c14', 0.78) : mix(primario, '#ffffff', 0.94));
  secondario = secondario || mix(primario, scuro ? '#ffffff' : '#000000', 0.35);
  const testo = best(superficie, '#f4f2f8', '#16141e');
  const materiale = MATERIALI.includes(input.materiale) ? input.materiale : 'morbido';
  const raggio = input.raggio ?? (materiale === 'pixel' ? 0 : materiale === 'fantasy' ? 4 : 10);
  const densita = input.densita ?? 1;
  const t = {
    schema, materiale, raggio, densita,
    font: input.font || (materiale === 'pixel' ? '"Press Start 2P", "Courier New", monospace' : materiale === 'fantasy' ? 'Georgia, "Times New Roman", serif' : 'system-ui, "Segoe UI", Roboto, sans-serif'),
    primario, secondario: ensure(secondario, superficie, 3),
    suPrimario: best(primario),
    superficie, superficie2: mix(superficie, testo, scuro ? 0.06 : 0.035), superficie3: mix(superficie, testo, scuro ? 0.12 : 0.07),
    bordo: mix(superficie, testo, scuro ? 0.2 : 0.16), testo, testoTenue: ensure(mix(testo, superficie, 0.38), superficie, 4.5),
    successo: ensure('#2fa84f', superficie, 3), avviso: ensure('#e8a317', superficie, 3), errore: ensure('#e0413a', superficie, 3),
    focus: ensure(sat(primario, 1.2), superficie, 3),
    ombra: scuro ? 'rgba(0,0,0,0.45)' : 'rgba(20,18,40,0.18)',
    metallo: input.metallo || (materiale === 'fantasy' ? '#c9a23a' : '#a9b0bc'),
  };
  // il testo sui pulsanti primari deve essere leggibile (AA 4.5:1): se serve, scurisco/schiarisco il primario
  for (let i = 0; i < 10 && contrast(t.suPrimario, t.primario) < 4.5; i++) { t.primario = t.suPrimario === '#ffffff' ? darken(t.primario, 0.03) : lighten(t.primario, 0.03); t.suPrimario = best(t.primario); }
  t.contrasto = { testo: +contrast(t.testo, t.superficie).toFixed(2), pulsante: +contrast(t.suPrimario, t.primario).toFixed(2), secondario: +contrast(t.secondario, t.superficie).toFixed(2), tenue: +contrast(t.testoTenue, t.superficie).toFixed(2) };
  t.accessibile = t.contrasto.testo >= 4.5 && t.contrasto.pulsante >= 4.5 && t.contrasto.tenue >= 4.5;
  return t;
}

// variabili CSS per usare il tema in un programma web (es. il software di disegno)
export function cssVars(t, prefix = '--gp') {
  const keys = ['primario', 'secondario', 'suPrimario', 'superficie', 'superficie2', 'superficie3', 'bordo', 'testo', 'testoTenue', 'successo', 'avviso', 'errore', 'focus', 'ombra', 'metallo'];
  const kebab = (k) => k.replace(/[A-Z0-9]/g, m => '-' + m.toLowerCase());
  return `/* GPverse Engine — tema "${t.materiale}" ${t.schema} */\n:root {\n` + keys.map(k => `  ${prefix}-${kebab(k)}: ${t[k]};`).join('\n') + `\n  ${prefix}-raggio: ${t.raggio}px;\n  ${prefix}-font: ${t.font};\n  ${prefix}-densita: ${t.densita};\n}\n`;
}

// valori derivati utili ai disegnatori di componenti
export function shade(t, base, k) { return k >= 0 ? lighten(base, k) : darken(base, -k); }
export { mix, darken, lighten };
