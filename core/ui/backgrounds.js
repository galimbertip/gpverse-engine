// GPverse Engine · core/ui — SFONDI (SVG puro, qualsiasi risoluzione)
// tipi: gradiente · radiale · aurora · rumore · carta · griglia · punti · esagoni · onde · stelle
import { mix, darken, lighten } from './tokens.js';
import { rng } from '../../src/core.js';

export const TIPI_SFONDO = ['gradiente', 'radiale', 'aurora', 'rumore', 'carta', 'griglia', 'punti', 'esagoni', 'onde', 'stelle'];

export function background(t, { tipo = 'aurora', w = 1920, h = 1080, colori = null, seed = 1, intensita = 1 } = {}) {
  const c = colori?.length ? colori : [t.superficie, t.primario, t.secondario];
  const base = c[0], a = c[1] || t.primario, b = c[2] || t.secondario, r = rng(seed);
  const defs = [], body = [];
  const fillAll = (f, extra = '') => body.push(`<rect width="${w}" height="${h}" fill="${f}"${extra}/>`);
  switch (tipo) {
    case 'gradiente':
      defs.push(`<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`); fillAll('url(#g)'); break;
    case 'radiale':
      defs.push(`<radialGradient id="g" cx=".3" cy=".2" r="1"><stop offset="0" stop-color="${mix(base, a, 0.45 * intensita)}"/><stop offset=".7" stop-color="${base}"/></radialGradient>`); fillAll('url(#g)'); break;
    case 'aurora': {
      fillAll(base);
      defs.push(`<filter id="bl" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="${Math.min(w, h) * 0.09}"/></filter>`);
      const blobs = [[a, 0.2, 0.25], [b, 0.8, 0.3], [mix(a, b, 0.5), 0.55, 0.85], [lighten(a, 0.15), 0.1, 0.9]];
      body.push(`<g filter="url(#bl)" opacity="${0.55 * intensita}">` + blobs.map(([col, x, y]) => `<ellipse cx="${(x + (r() - 0.5) * 0.15) * w}" cy="${(y + (r() - 0.5) * 0.15) * h}" rx="${w * (0.22 + r() * 0.12)}" ry="${h * (0.2 + r() * 0.15)}" fill="${col}"/>`).join('') + '</g>');
      defs.push(noise('n', 0.9, seed)); body.push(`<rect width="${w}" height="${h}" filter="url(#n)" opacity=".06"/>`);
      break;
    }
    case 'rumore': fillAll(base); defs.push(noise('n', 0.65, seed)); body.push(`<rect width="${w}" height="${h}" filter="url(#n)" opacity="${0.18 * intensita}"/>`); break;
    case 'carta': {
      fillAll(mix(base, '#f3ead6', t.schema === 'scuro' ? 0.12 : 0.85));
      defs.push(`<filter id="p"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="4" seed="${seed}"/><feColorMatrix values="0 0 0 0 0.4  0 0 0 0 0.32  0 0 0 0 0.2  0 0 0 .55 0"/></filter>`);
      body.push(`<rect width="${w}" height="${h}" filter="url(#p)" opacity="${0.35 * intensita}"/>`);
      defs.push(`<radialGradient id="v" cx=".5" cy=".5" r=".75"><stop offset=".6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#3a2a10" stop-opacity=".35"/></radialGradient>`); fillAll('url(#v)');
      break;
    }
    case 'griglia': case 'punti': case 'esagoni': {
      fillAll(base);
      const s = Math.round(Math.min(w, h) / 24), col = mix(base, a, 0.35 * intensita);
      if (tipo === 'griglia') defs.push(`<pattern id="pt" width="${s}" height="${s}" patternUnits="userSpaceOnUse"><path d="M${s} 0H0V${s}" fill="none" stroke="${col}" stroke-width="1"/></pattern>`);
      if (tipo === 'punti') defs.push(`<pattern id="pt" width="${s}" height="${s}" patternUnits="userSpaceOnUse"><circle cx="${s / 2}" cy="${s / 2}" r="${s * 0.08}" fill="${col}"/></pattern>`);
      if (tipo === 'esagoni') { const R = s * 0.6, hw = R * Math.sqrt(3); defs.push(`<pattern id="pt" width="${hw}" height="${R * 3}" patternUnits="userSpaceOnUse"><path d="${hex(hw / 2, R, R)} ${hex(0, R * 2.5, R)} ${hex(hw, R * 2.5, R)}" fill="none" stroke="${col}" stroke-width="1"/></pattern>`); }
      fillAll('url(#pt)');
      defs.push(`<radialGradient id="v" cx=".5" cy=".4" r=".8"><stop offset=".3" stop-color="${base}" stop-opacity="0"/><stop offset="1" stop-color="${base}" stop-opacity=".85"/></radialGradient>`); fillAll('url(#v)');
      break;
    }
    case 'onde': {
      fillAll(base);
      for (let i = 0; i < 5; i++) {
        const y0 = h * (0.45 + i * 0.12), amp = h * (0.04 + r() * 0.04), ph = r() * Math.PI * 2;
        let d = `M0 ${h}V${y0}`; for (let x = 0; x <= w; x += w / 24) d += `L${x.toFixed(1)} ${(y0 + Math.sin(x / w * Math.PI * 2 * (1 + i * 0.3) + ph) * amp).toFixed(1)}`;
        body.push(`<path d="${d}V${h}Z" fill="${mix(a, b, i / 4)}" opacity="${(0.18 + i * 0.12) * intensita}"/>`);
      }
      break;
    }
    case 'stelle': {
      defs.push(`<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${darken(base, 0.3)}"/><stop offset="1" stop-color="${mix(base, a, 0.3)}"/></linearGradient>`); fillAll('url(#g)');
      let s = ''; for (let i = 0; i < Math.round(w * h / 5000 * intensita); i++) { const big = r() > 0.95; s += `<circle cx="${(r() * w).toFixed(1)}" cy="${(r() * h * 0.85).toFixed(1)}" r="${big ? 1.6 : 0.4 + r() * 0.8}" fill="#fff" opacity="${(0.35 + r() * 0.65).toFixed(2)}"/>`; }
      body.push(s); break;
    }
    default: throw new Error(`Sfondo "${tipo}" sconosciuto. Disponibili: ${TIPI_SFONDO.join(', ')}`);
  }
  return { svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><defs>${defs.join('')}</defs>${body.join('')}</svg>`, w, h, meta: { componente: 'sfondo', tipo, seed } };
}
const noise = (idn, f, seed) => `<filter id="${idn}" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="${f}" numOctaves="3" seed="${seed}" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/></filter>`;
const hex = (cx, cy, R) => { let d = ''; for (let i = 0; i < 6; i++) { const ang = Math.PI / 6 + i * Math.PI / 3; d += (i ? 'L' : 'M') + (cx + Math.cos(ang) * R).toFixed(1) + ' ' + (cy + Math.sin(ang) * R).toFixed(1); } return d + 'Z'; };
