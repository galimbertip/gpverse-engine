// Test del CORE senza browser:  node --test test/core.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizza, elencoTipi, famiglia, ALIAS } from '../core/contract.js';
import { generaPuro } from '../core/node.js';
import { theme, contrast } from '../core/ui/tokens.js';
import { renderUI, UI_FAMILIES } from '../core/ui/index.js';
import { ICON_NAMES, iconSVG } from '../core/ui/icons.js';
import { migrate, validate } from '../src/forge/recipe.js';
import { MODELS } from '../src/forge/index.js';

test('tutte le famiglie sono elencate (3D, UI, acquisizione)', () => {
  const t = elencoTipi().map(x => x.tipo);
  for (const k of [...Object.keys(MODELS), ...Object.keys(UI_FAMILIES), 'acquisizione']) assert.ok(t.includes(k), k);
});

test('ricetta V.0.1.0 (senza "formato") resta valida', () => {
  const v1 = { tipo: 'umano', capelli: 'ricci', colore1: '#c8202a', numero: 9 };
  const n = normalizza({ ricetta: v1, uscite: ['json'] });
  assert.equal(n.ok, true); assert.equal(n.richiesta.ricetta.formato, 2); assert.equal(n.richiesta.ricetta.capelli, 'ricci');
  assert.equal(migrate(v1).formato, 2);
});

test('nomi inglesi accettati (character, ui-button, prop…)', () => {
  for (const [en, it] of Object.entries({ character: 'umano', 'ui-button': 'ui-pulsante', 'ui-input': 'ui-campo', 'ui-background': 'ui-sfondo', prop: 'oggetto', terrain: 'terreno' })) {
    assert.equal(ALIAS[en], it);
    assert.equal(normalizza({ ricetta: { tipo: en } }).richiesta.ricetta.tipo, it);
  }
});

test('errori e avvisi chiari', () => {
  assert.equal(normalizza({ ricetta: { tipo: 'astronave' } }).ok, false);
  const n = normalizza({ ricetta: { tipo: 'umano', altezza: 9, capelli: 'boh' }, uscite: ['svg', 'png'] });
  assert.equal(n.ok, true);
  assert.equal(n.richiesta.ricetta.altezza, 2.1);
  assert.ok(n.avvisi.some(a => a.includes('svg')), 'formato svg non disponibile per umano');
  assert.equal(normalizza({ ricetta: { tipo: 'acquisizione' } }).ok, false);
});

test('preset delle creature applicati (cavallo ≠ lupo)', () => {
  const r = normalizza({ ricetta: { tipo: 'creatura', preset: 'cavallo' } }).richiesta.ricetta;
  assert.equal(r.lunghezza, 2.0); assert.equal(r.coda, 'crine');
});

test('richiesta pura (UI in SVG/CSS) generata in Node', () => {
  const res = generaPuro({ ricetta: { tipo: 'ui-pulsante', testo: 'Salva', icona: 'salva', materiale: 'metallo' }, uscite: ['svg', 'css'] });
  assert.equal(res.ok, true);
  assert.equal(res.file.filter(f => f.formato === 'svg').length, 5, 'cinque stati');
  assert.ok(res.file.every(f => f.byte > 0 && f.mime));
  assert.match(res.file.find(f => f.formato === 'css').testo, /--gp-primario/);
});

test('ogni famiglia UI, in ogni materiale, produce SVG ben formati', () => {
  for (const tipo of Object.keys(UI_FAMILIES)) for (const materiale of ['piatto', 'morbido', 'vetro', 'metallo', 'fantasy', 'pixel']) {
    const r = renderUI(normalizza({ ricetta: { tipo, materiale, larghezza: tipo === 'ui-sfondo' ? 320 : undefined, altezza: tipo === 'ui-sfondo' ? 200 : undefined } }).richiesta.ricetta);
    for (const f of r.file.filter(f => f.formato === 'svg')) {
      assert.match(f.testo, /^<svg [^>]*xmlns="http:\/\/www.w3.org\/2000\/svg"/, `${tipo}/${materiale}/${f.nome}`);
      assert.ok(!/NaN|undefined/.test(f.testo), `valori non validi in ${tipo}/${materiale}/${f.nome}`);
      const open = (f.testo.match(/<svg\b/g) || []).length, close = (f.testo.match(/<\/svg>/g) || []).length;
      assert.equal(open, close, `svg chiusi in ${f.nome}`);
    }
  }
});

test('temi leggibili (WCAG AA) anche da palette qualsiasi', () => {
  for (const p of ['#5b6cff', '#f0c820', '#2bb3a0', '#ff77a8', '#7a2a9a', '#c8202a', '#888888']) for (const schema of ['scuro', 'chiaro']) {
    const t = theme({ primario: p, schema });
    assert.ok(contrast(t.testo, t.superficie) >= 4.5, `testo ${p} ${schema}`);
    assert.ok(contrast(t.suPrimario, t.primario) >= 4.5, `pulsante ${p} ${schema}: ${contrast(t.suPrimario, t.primario).toFixed(2)}`);
  }
  const t = theme({ palette: ['#141414', '#f4f4f4', '#c8202a'] });
  assert.equal(t.schema, 'scuro');
});

test(`${ICON_NAMES.length} icone in 5 stili`, () => {
  assert.ok(ICON_NAMES.length >= 50);
  for (const n of ICON_NAMES) for (const s of ['linea', 'pieno', 'duotono', 'badge', 'pixel']) assert.ok(!/NaN|undefined/.test(iconSVG(n, { stile: s })), n + ' ' + s);
});

test('schema delle famiglie per i software esterni', () => {
  const f = famiglia('ui-campo');
  assert.ok(f.schema.stato.valori.includes('errore'));
  assert.deepEqual(famiglia('umano').uscite, ['png', 'spritesheet', 'glb', 'json']);
  assert.equal(validate({ tipo: 'umano', pelle: 'rosa' }, MODELS.umano.schema).avvisi.length, 1);
});
