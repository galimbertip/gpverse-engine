// GPverse Atelier — l'app del motore grafico GPverse
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { forge, MODELS } from '../src/forge/index.js';
import { VERSION, HISTORY, STATO } from '../src/version.js';
import { PALETTES } from '../src/color.js';
import { setupAcquire } from './acquire-ui.js';
import { createEngine } from '../core/gpverse.js';
import { studioEnvironment } from '../core/materials.js';

const F = forge(THREE);
// il CORE del motore: la stessa porta usata dal servizio, dalla CLI e dai tuoi programmi
const engine = createEngine(THREE, { base: '../' });
const $ = (s) => document.querySelector(s);
const toast = (t) => { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 2200); };

// ---- versione -----------------------------------------------------------------------
$('#ver').textContent = VERSION + (STATO === 'sviluppo' ? ' · in sviluppo' : '');
$('#ver').onclick = () => { $('#histBody').innerHTML = HISTORY.map(h => `<p><b>${h.version}</b> — ${h.title} · ${new Date(h.date).toLocaleDateString('it-IT')}</p><ul>${h.notes.map(n => `<li>${n}</li>`).join('')}</ul>`).join(''); $('#hist').showModal(); };

// ---- stato --------------------------------------------------------------------------------
const SAVE = 'gpverse-atelier';
const store = (() => { try { return JSON.parse(localStorage.getItem(SAVE)) || {}; } catch { return {}; } })();
const save = () => { try { localStorage.setItem(SAVE, JSON.stringify(store)); return true; } catch { return false; } };
let recipe = store.last ? F.migrate(store.last) : F.defaults('umano');
let style = store.style || 'cartone';
let model = null, anim = 'fermo', playing = true, t0 = performance.now();

// ---- vista 3D -----------------------------------------------------------------------------
const canvas = $('#view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setClearColor(0x000000, 0);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 2000);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
const lights = F.studioLights(scene);
lights.children[0].castShadow = true;
lights.children[0].shadow.mapSize.set(2048, 2048);
const floor = new THREE.Mesh(new THREE.CircleGeometry(1, 64).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.28 }));
floor.receiveShadow = true; scene.add(floor);
const ring = new THREE.Mesh(new THREE.RingGeometry(0.995, 1, 96).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x3a3660 }));
scene.add(ring);
const holder = new THREE.Group(); scene.add(holder);

async function lookFor(st) {
  if (st === 'realistico') { scene.environment = await studioEnvironment(renderer); scene.environmentIntensity = 0.55; renderer.toneMapping = THREE.AgXToneMapping; }
  else { scene.environment = null; renderer.toneMapping = THREE.NoToneMapping; }
}
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  const px = style === 'pixel';
  renderer.setPixelRatio(px ? 0.3 : Math.min(2, devicePixelRatio));
  canvas.classList.toggle('px', px);
  renderer.setSize(w, h, false);
  camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(canvas);

function frameModel(first) {
  const b = new THREE.Box3().setFromObject(model.root), s = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3());
  const R = Math.max(s.x, s.y, s.z);
  const sh = lights.children[0].shadow.camera; Object.assign(sh, { left: -R, right: R, top: R, bottom: -R, near: 0.1, far: R * 10 }); sh.updateProjectionMatrix();
  lights.children[0].position.set(-R * 1.2, R * 2, R * 1.5); lights.children[0].target.position.set(0, 0, 0);
  floor.scale.setScalar(R * 1.1); ring.scale.setScalar(R * 1.1);
  if (first) { controls.target.set(0, c.y, 0); camera.position.set(R * 1.1, c.y + R * 0.45, R * 2.7); camera.near = R / 100; camera.far = R * 100; camera.updateProjectionMatrix(); }
}

// ---- costruzione ----------------------------------------------------------------------------
let lastTipo = null, timer = 0;
const readyImgs = new Set();
// nella casella di testo l'immagine (lunga) è abbreviata; resta intera nella ricetta in memoria
const recipeText = (r) => JSON.stringify(r.immagine ? { ...r, immagine: `[immagine ${Math.round(r.immagine.length * 0.75 / 1024)} KB]` } : r, null, 1);
function rebuild(now = false) {
  clearTimeout(timer);
  if (recipe.immagine && !readyImgs.has(recipe.immagine)) {
    // l'immagine viaggia dentro la ricetta: va decodificata prima di costruire
    const url = recipe.immagine;
    F.preloadImage(url).then(() => { readyImgs.add(url); rebuild(true); }).catch(e => toast(e.message));
    return;
  }
  function go() {
    const viewStyle = style === 'pixel' ? 'pixel' : style;
    const m = F.build(recipe, viewStyle);
    m.root.traverse(o => { if (o.isMesh && !o.userData.gpOutline) { o.castShadow = true; } });
    if (model) { holder.remove(model.root); dispose(model.root); }
    model = m; holder.add(model.root);
    const first = lastTipo !== recipe.tipo; lastTipo = recipe.tipo;
    frameModel(first);
    fillAnims();
    $('#recipe').value = recipeText(recipe);
    store.last = recipe; save();
    let tris = 0; model.root.traverse(o => { if (o.isMesh && !o.userData.gpOutline) tris += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3; });
    $('#stats').textContent = `${MODELS[recipe.tipo].nome} · ${Math.round(tris).toLocaleString('it-IT')} triangoli` + (recipe.sorgente ? ` · da ${recipe.sorgente.modo}` : '');
  }
  if (now) go(); else timer = setTimeout(go, 90);
}
function dispose(root) { root.traverse(o => { if (o.isMesh) { if (!o.userData.gpOutline) o.geometry.dispose(); const ms = Array.isArray(o.material) ? o.material : [o.material]; for (const m of ms) { m.map?.dispose(); m.dispose(); } } }); }

function fillAnims() {
  const list = F.animInfo(model);
  const sel = $('#anim'), cur = anim;
  sel.innerHTML = list.map(a => `<option>${a.nome}</option>`).join('');
  anim = list.some(a => a.nome === cur) ? cur : list[0].nome; sel.value = anim;
  const s2 = $('#sAnim'), c2 = s2.value;
  s2.innerHTML = list.map(a => `<option>${a.nome}</option>`).join('') + (list.length > 1 ? '<option value="*">tutte (un foglio)</option>' : '');
  s2.value = [...s2.options].some(o => o.value === c2) ? c2 : list[0].nome;
}

// ---- tipi -------------------------------------------------------------------------------
const types = $('#types');
for (const [k, v] of Object.entries(MODELS)) {
  if (v.acquisita) continue;
  const b = document.createElement('button'); b.textContent = v.nome; b.dataset.k = k;
  b.onclick = () => { recipe = store['last_' + k] || F.defaults(k); paint(); rebuild(true); };
  types.append(b);
}

// ---- pannello dei parametri (generato dallo schema) -----------------------------------------
function paint() {
  for (const b of types.children) b.classList.toggle('on', b.dataset.k === recipe.tipo);
  const S = MODELS[recipe.tipo].schema, groups = {};
  for (const [k, v] of Object.entries(S)) (groups[v.gruppo || 'Altro'] ??= []).push([k, v]);
  const box = $('#params'); box.innerHTML = '';
  let i = 0;
  for (const [g, list] of Object.entries(groups)) {
    const d = document.createElement('details'); d.open = i++ < 3;
    d.innerHTML = `<summary>${g}</summary><div class="params"></div>`;
    const P = d.lastChild;
    for (const [k, v] of list) {
      if (v.nascosto) continue;
      const row = document.createElement('div'); row.className = 'p';
      const val = recipe[k] ?? v.def;
      const lab = k.replace(/([A-Z])/g, ' $1').toLowerCase();
      if (v.tipo === 'numero') {
        row.innerHTML = `<label title="${k}">${lab}</label><input type="range" min="${v.min}" max="${v.max}" step="${v.passo}" value="${val}"><output>${fmt(val, v)}</output>`;
        const inp = row.querySelector('input'), out = row.querySelector('output');
        inp.oninput = () => { recipe = { ...recipe, [k]: +inp.value }; out.textContent = fmt(+inp.value, v); rebuild(); };
      } else if (v.tipo === 'scelta') {
        row.innerHTML = `<label>${lab}</label><select>${v.valori.map(x => `<option ${x === val ? 'selected' : ''}>${x}</option>`).join('')}</select><span></span>`;
        const sel = row.querySelector('select');
        sel.onchange = () => {
          recipe = { ...recipe, [k]: sel.value };
          if (v.preset && MODELS[recipe.tipo].presets) { recipe = { ...recipe, ...MODELS[recipe.tipo].presets[sel.value] }; paint(); }
          rebuild();
        };
      } else if (v.tipo === 'colore') {
        row.innerHTML = `<label>${lab}</label><input type="color" value="${val}"><span></span>` + (v.suggeriti ? `<span></span><div class="sw">${v.suggeriti.map(c => `<i style="background:${c}" data-c="${c}"></i>`).join('')}</div>` : '');
        const inp = row.querySelector('input');
        inp.oninput = () => { recipe = { ...recipe, [k]: inp.value }; rebuild(); };
        row.querySelectorAll('.sw i').forEach(e => e.onclick = () => { inp.value = e.dataset.c; inp.oninput(); });
      }
      P.append(row);
    }
    box.append(d);
  }
  // seme
  const d = document.createElement('div'); d.className = 'p';
  d.innerHTML = `<label>seme</label><input type="range" min="1" max="999" step="1" value="${recipe.seed ?? 1}"><output>${recipe.seed ?? 1}</output>`;
  const inp = d.querySelector('input'); inp.oninput = () => { recipe = { ...recipe, seed: +inp.value }; d.querySelector('output').textContent = inp.value; rebuild(); };
  box.append(d);
  // destinazioni per i colori della foto
  $('#palTarget').innerHTML = Object.entries(S).filter(([, v]) => v.tipo === 'colore').map(([k]) => `<option>${k}</option>`).join('');
  store['last_' + recipe.tipo] = recipe;
}
const fmt = (x, v) => v.unita === 'm' ? x.toFixed(2) + ' m' : v.unita ? `${x} ${v.unita}` : v.passo < 1 ? (+x).toFixed(2) : x;

$('#rand').onclick = () => { if (MODELS[recipe.tipo].acquisita) return toast('Un\'immagine acquisita non ha varianti casuali'); recipe = F.randomRecipe(recipe.tipo); paint(); rebuild(true); };
$('#reset').onclick = () => { if (MODELS[recipe.tipo].acquisita) return; recipe = F.defaults(recipe.tipo); paint(); rebuild(true); };
$('#descGo').onclick = () => {
  const txt = $('#desc').value.trim(); if (!txt) return;
  const r = F.fromText(txt, {});
  recipe = { ...F.defaults(r.tipo), ...r }; paint(); rebuild(true); toast('Creato dalla descrizione');
};

// ---- stile e animazione -------------------------------------------------------------------
$('#style').value = style;
$('#style').onchange = async () => { style = $('#style').value; store.style = style; save(); await lookFor(style); resize(); rebuild(true); };
$('#anim').onchange = () => { anim = $('#anim').value; t0 = performance.now(); };
$('#play').onclick = () => { playing = !playing; $('#play').textContent = playing ? '⏸' : '▶'; };

// ---- foto di riferimento --------------------------------------------------------------------
let palSel = null;
$('#photoIn').onchange = (e) => {
  const f = e.target.files[0]; if (!f) return;
  const img = $('#photo'); img.src = URL.createObjectURL(f); img.style.display = 'block';
  img.onload = () => {
    const pal = F.paletteFromImage(img, 7);
    const box = $('#pal'); box.innerHTML = '';
    for (const p of pal) { const i = document.createElement('i'); i.style.background = p.colore; i.title = `${p.colore} · ${Math.round(p.peso * 100)}%`; i.onclick = () => { palSel = p.colore; box.querySelectorAll('i').forEach(x => x.classList.toggle('sel', x === i)); }; box.append(i); }
    box.dataset.pal = JSON.stringify(pal);
  };
};
$('#photo').onclick = (e) => {
  const img = e.target, c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
  const x = c.getContext('2d'); x.drawImage(img, 0, 0);
  const R = img.getBoundingClientRect(), px = (e.clientX - R.left) / R.width * c.width, py = (e.clientY - R.top) / R.height * c.height;
  const d = x.getImageData(Math.max(0, px - 2), Math.max(0, py - 2), 5, 5).data; let r = 0, g = 0, b = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
  const n = d.length / 4; palSel = '#' + [r / n, g / n, b / n].map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
  toast('Colore preso: ' + palSel + ' → scegli dove usarlo e premi Usa');
};
$('#palApply').onclick = () => { if (!palSel) return toast('Prima scegli un colore'); recipe = { ...recipe, [$('#palTarget').value]: palSel }; paint(); rebuild(); };
$('#palAuto').onclick = () => {
  const pal = JSON.parse($('#pal').dataset.pal || '[]'); if (!pal.length) return toast('Carica prima una foto');
  const sat = pal.filter(p => p.s > 0.25 && p.l > 0.12 && p.l < 0.9).sort((a, b) => b.peso - a.peso);
  const skin = pal.find(p => p.h > 8 && p.h < 45 && p.s > 0.2 && p.s < 0.75 && p.l > 0.3 && p.l < 0.85);
  const dark = pal.filter(p => p.l < 0.3).sort((a, b) => b.peso - a.peso)[0];
  const upd = {};
  if (recipe.tipo === 'umano') { if (sat[0]) { upd.colore1 = sat[0].colore; upd.calzettoni = sat[0].colore; } if (sat[1]) upd.colore2 = sat[1].colore; if (skin) upd.pelle = skin.colore; if (dark) upd.coloreCapelli = dark.colore; }
  else { const keys = Object.entries(MODELS[recipe.tipo].schema).filter(([, v]) => v.tipo === 'colore').map(([k]) => k); keys.forEach((k, i) => { if (sat[i] || pal[i]) upd[k] = (sat[i] || pal[i]).colore; }); }
  recipe = { ...recipe, ...upd }; paint(); rebuild(); toast('Colori della foto applicati');
};

// ---- sprite 2D -----------------------------------------------------------------------------
for (const [id, out] of [['sFrames', 'oFrames'], ['sCell', 'oCell'], ['sElev', 'oElev'], ['sPx', 'oPx']]) $('#' + id).oninput = () => { $('#' + out).textContent = $('#' + id).value; };
let baker = null, lastSheet = null, preview = null;
$('#bake').onclick = async () => {
  $('#bake').disabled = true; $('#bake').textContent = 'Fotografo…';
  await new Promise(r => setTimeout(r, 30));
  try {
    const sAnim = $('#sAnim').value, palName = $('#sPal').value;
    // stessa richiesta che manderebbe un programma esterno al servizio
    const res = await engine.generate({ gpverse: 1, ricetta: recipe, uscite: [{ formato: 'spritesheet', stile: style, angoli: +$('#sAngles').value, animazione: sAnim === '*' ? 'tutte' : sAnim, fotogrammi: +$('#sFrames').value, cella: +$('#sCell').value, visuale: +$('#sElev').value, ombra: $('#sShadow').value === '1', pixel: +$('#sPx').value, palette: palName }] });
    if (!res.ok) throw new Error(res.errori.join('; '));
    const png = res.file.find(f => f.formato === 'png'), js = res.file.find(f => f.formato === 'json');
    const img = new Image(); img.src = 'data:image/png;base64,' + png.base64; await img.decode();
    const sheet = document.createElement('canvas'); sheet.width = img.width; sheet.height = img.height; sheet.getContext('2d').drawImage(img, 0, 0);
    const meta = { ...JSON.parse(js.testo), stile: style };
    lastSheet = { canvas: sheet, meta };
    const box = $('#sheetBox'); box.innerHTML = ''; box.append(sheet); box.style.display = 'block';
    $('#dlPng').disabled = $('#dlJson').disabled = false;
    startPreview(lastSheet);
    toast(`Foglio pronto: ${sheet.width}×${sheet.height} px (${res.ms} ms)`);
  } catch (e) { console.error(e); toast('Errore: ' + e.message); }
  $('#bake').disabled = false; $('#bake').textContent = 'Crea foglio sprite';
};
function startPreview({ canvas: sh, meta }) {
  const c = $('#anim2d'), x = c.getContext('2d'); c.style.display = 'block';
  cancelAnimationFrame(preview);
  const a = meta.animazioni[0], cw = meta.cella.w, ch = meta.cella.h, start = performance.now();
  const loop = (now) => {
    const t = (now - start) / 1000, f = Math.floor(t * a.fps) % a.fotogrammi, row = Math.floor(t / 2) % a.righe;
    x.imageSmoothingEnabled = meta.stile !== 'pixel';
    x.clearRect(0, 0, 120, 120); x.drawImage(sh, f * cw, a.y + row * ch, cw, ch, 0, 0, 120, 120);
    preview = requestAnimationFrame(loop);
  };
  preview = requestAnimationFrame(loop);
}
const fileBase = () => (recipe.tipo + '_' + (recipe.preset || recipe.specie || recipe.stile || recipe.modello || recipe.oggetto || recipe.superficie || recipe.abito || '') + '_' + (recipe.seed ?? 1)).replace(/[^\w-]+/g, '_');
$('#dlPng').onclick = () => lastSheet && F.downloadCanvas(lastSheet.canvas, `gpverse_${fileBase()}.png`);
$('#dlJson').onclick = () => lastSheet && F.download(new Blob([JSON.stringify(lastSheet.meta, null, 1)], { type: 'application/json' }), `gpverse_${fileBase()}.json`);

// ---- modello 3D -----------------------------------------------------------------------------
$('#dlGlb').onclick = async () => {
  $('#dlGlb').disabled = true; toast('Preparo il modello 3D…');
  try {
    const res = await engine.generate({ gpverse: 1, ricetta: recipe, uscite: [{ formato: 'glb' }] });
    if (!res.ok) throw new Error(res.errori.join('; '));
    const f = res.file[0], bin = atob(f.base64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    F.download(new Blob([u], { type: f.mime }), `gpverse_${fileBase()}.glb`); toast(`.glb pronto (${Math.round(f.byte / 1024)} KB)`);
  }
  catch (e) { console.error(e); toast('Errore: ' + e.message); }
  $('#dlGlb').disabled = false;
};

// ---- ricetta e libreria ------------------------------------------------------------------------
$('#rLoad').onclick = () => {
  try {
    const r = JSON.parse($('#recipe').value);
    if (typeof r.immagine === 'string' && r.immagine.startsWith('[immagine')) r.immagine = recipe.immagine;
    if (!MODELS[r.tipo]) throw new Error('tipo mancante o sconosciuto');
    const v = F.validate({ ...F.defaults(r.tipo), ...r }, MODELS[r.tipo].schema);
    if (!v.ok) throw new Error(v.errori.join('; '));
    recipe = v.ricetta; paint(); rebuild(true);
    toast(v.avvisi.length ? 'Caricata con correzioni: ' + v.avvisi.join('; ') : 'Ricetta caricata');
  }
  catch (e) { toast('Ricetta non valida: ' + e.message); }
};
$('#rCopy').onclick = () => { navigator.clipboard?.writeText(JSON.stringify(recipe)); toast('Ricetta copiata (immagine compresa)'); };
function thumb() { renderer.render(scene, camera); const c = document.createElement('canvas'); c.width = c.height = 96; const s = Math.min(canvas.width, canvas.height); c.getContext('2d').drawImage(canvas, (canvas.width - s) / 2, (canvas.height - s) / 2, s, s, 0, 0, 96, 96); return c.toDataURL('image/webp', 0.8); }
function paintLib() {
  const box = $('#lib'); box.innerHTML = '';
  (store.lib || []).forEach((it, i) => {
    const d = document.createElement('div'); d.innerHTML = `<img src="${it.img}" alt=""><span>${it.nome}</span><b title="Elimina">×</b>`;
    d.onclick = (e) => { if (e.target.tagName === 'B') { store.lib.splice(i, 1); save(); paintLib(); return; } recipe = F.migrate(it.ricetta); paint(); rebuild(true); };
    box.append(d);
  });
}
$('#libSave').onclick = () => { (store.lib ??= []).unshift({ nome: $('#libName').value || MODELS[recipe.tipo].nome, ricetta: recipe, img: thumb() }); store.lib = store.lib.slice(0, 60); if (!save()) { store.lib.shift(); save(); return toast('Libreria piena: lo spazio del browser è finito (le immagini acquisite occupano molto). Elimina qualche elemento.'); } paintLib(); $('#libName').value = ''; toast('Salvato nella libreria'); };

// ---- acquisizione dal mondo reale (V.0.2.0) ----
setupAcquire({ F, toast, onRecipe: (r) => { recipe = { ...F.defaults(r.tipo), ...r }; paint(); rebuild(true); } });

// ---- avvio -----------------------------------------------------------------------------------
paint(); rebuild(true); paintLib(); resize(); lookFor(style);
const loop = (now) => {
  requestAnimationFrame(loop);
  controls.update();
  if (model && playing) {
    const info = F.animInfo(model).find(a => a.nome === anim) || { durata: 1 };
    const t = ((now - t0) / 1000 / info.durata);
    model.pose?.(anim, info.ciclo === false ? Math.min(t % 1.6, 1) : t % 1);
  }
  if ($('#turn').checked) holder.rotation.y += 0.008;
  renderer.render(scene, camera);
};
requestAnimationFrame(loop);
window.__atelier = { F, get recipe() { return recipe; }, get model() { return model; } };
