// GPverse Engine · Acquisizione — prende un'immagine dal mondo reale
// Tre ingressi, una sola uscita: un ImageBitmap/canvas "normalizzato" (orientamento corretto,
// lato massimo limitato) più la sua provenienza.
//
//   webcam    → getUserMedia (serve https o localhost, e il permesso della fotocamera)
//   foto      → file, trascinamento o incolla dagli appunti (jpg, png, webp, gif, bmp, avif)
//   scansione → file prodotto dallo scanner (jpg/png/bmp; il TIFF il browser non lo legge)
//               + correzioni da documento: raddrizzamento, ritaglio del foglio, bianco della carta
//
// Nessuna immagine esce dal computer: tutto avviene nel browser.
import { sorgente } from '../forge/recipe.js';

export const MAX_LATO = 1600;

// ---- motivi per cui la webcam può non partire, spiegati in italiano ----------------------
export function webcamDisponibile() {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
    const sicuro = typeof window !== 'undefined' && window.isSecureContext;
    return { ok: false, motivo: sicuro ? 'Questo browser non dà accesso alla fotocamera.' : 'La fotocamera funziona solo su pagine https:// o su localhost. Apri l\'Atelier da GitHub Pages o con un server locale.' };
  }
  return { ok: true };
}
function spiegaErrore(e) {
  const n = e?.name || '';
  if (n === 'NotAllowedError' || n === 'SecurityError') return 'Permesso negato: consenti la fotocamera dall\'icona nella barra dell\'indirizzo e riprova.';
  if (n === 'NotFoundError' || n === 'OverconstrainedError') return 'Nessuna fotocamera trovata (o non supporta la risoluzione chiesta).';
  if (n === 'NotReadableError') return 'La fotocamera è usata da un altro programma (videochiamata?). Chiudilo e riprova.';
  return 'Fotocamera non disponibile: ' + (e?.message || n);
}

// ---- WEBCAM ---------------------------------------------------------------------------------
// const cam = await openWebcam(videoEl, { facingMode: 'environment' });
// const shot = await cam.snap();   cam.stop();
export async function listCameras() {
  try { return (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput'); }
  catch { return []; }
}
export async function openWebcam(video, { deviceId = null, facingMode = 'user', width = 1920, height = 1080 } = {}) {
  const chk = webcamDisponibile();
  if (!chk.ok) throw new Error(chk.motivo);
  let stream;
  const want = { width: { ideal: width }, height: { ideal: height }, ...(deviceId ? { deviceId: { exact: deviceId } } : { facingMode }) };
  try { stream = await navigator.mediaDevices.getUserMedia({ video: want, audio: false }); }
  catch (e) {
    // seconda prova con richiesta minima prima di arrendersi
    try { stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false }); }
    catch (e2) { throw new Error(spiegaErrore(e2 || e)); }
  }
  video.srcObject = stream; video.muted = true; video.playsInline = true;
  await video.play().catch(() => {});
  await new Promise(ok => video.videoWidth ? ok() : video.addEventListener('loadedmetadata', ok, { once: true }));
  const track = stream.getVideoTracks()[0];
  return {
    track, stream,
    impostazioni: () => track.getSettings?.() || {},
    // scatto: usa ImageCapture (foto a piena risoluzione) se c'è, altrimenti il fotogramma video
    async snap({ specchio = facingMode === 'user' && !deviceId } = {}) {
      let bmp = null;
      if (typeof ImageCapture !== 'undefined') { try { bmp = await createImageBitmap(await new ImageCapture(track).takePhoto()); } catch { bmp = null; } }
      if (!bmp) bmp = await createImageBitmap(video);
      const c = toCanvas(bmp, MAX_LATO, specchio);
      bmp.close?.();
      return { canvas: c, sorgente: sorgente('webcam', { dimensioni: { w: c.width, h: c.height }, dispositivo: track.label || 'fotocamera' }) };
    },
    stop() { stream.getTracks().forEach(t => t.stop()); video.srcObject = null; },
  };
}

// ---- FOTO / SCANSIONE da file ---------------------------------------------------------------
const OK_TIPI = /^image\/(jpeg|png|webp|gif|bmp|avif|x-ms-bmp)$/;
export async function fromFile(file, modo = 'foto') {
  if (!file) throw new Error('Nessun file scelto');
  if (/tiff?$/i.test(file.name) || file.type === 'image/tiff') throw new Error('Il formato TIFF non è leggibile dal browser: dallo scanner salva in JPG o PNG.');
  if (/pdf$/i.test(file.name) || file.type === 'application/pdf') throw new Error('Il PDF non è ancora supportato: dallo scanner salva in JPG o PNG (o fai uno screenshot della pagina).');
  if (file.type && !OK_TIPI.test(file.type)) throw new Error(`Formato non riconosciuto (${file.type}). Usa JPG, PNG o WEBP.`);
  if (file.size > 40 * 1024 * 1024) throw new Error('File troppo grande (oltre 40 MB).');
  let bmp;
  // imageOrientation 'from-image' applica la rotazione EXIF delle foto da telefono
  try { bmp = await createImageBitmap(file, { imageOrientation: 'from-image' }); }
  catch { throw new Error('Impossibile leggere l\'immagine: il file è danneggiato o in un formato non supportato.'); }
  const c = toCanvas(bmp, modo === 'scansione' ? 2400 : MAX_LATO, false);
  bmp.close?.();
  return { canvas: c, sorgente: sorgente(modo, { nomeFile: file.name, dimensioni: { w: c.width, h: c.height } }) };
}
// immagine incollata dagli appunti (Ctrl+V)
export async function fromClipboardEvent(ev, modo = 'foto') {
  const it = [...(ev.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
  if (!it) return null;
  return fromFile(it.getAsFile(), modo);
}

// ---- normalizzazione --------------------------------------------------------------------------
export function toCanvas(src, maxLato = MAX_LATO, specchio = false) {
  const w = src.width || src.videoWidth, h = src.height || src.videoHeight;
  const k = Math.min(1, maxLato / Math.max(w, h));
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
  const x = c.getContext('2d', { willReadFrequently: true });
  if (specchio) { x.translate(c.width, 0); x.scale(-1, 1); }
  x.imageSmoothingQuality = 'high';
  x.drawImage(src, 0, 0, c.width, c.height);
  return c;
}

// ---- correzioni da SCANSIONE (documento) ------------------------------------------------------
// Trova il foglio (zona chiara più grande), lo ritaglia, lo raddrizza e rende bianca la carta.
// Restituisce { canvas, passi: [...] }.
export function documentFix(src, { soglia = 0.12 } = {}) {
  const passi = [];
  const w = src.width, h = src.height, x = src.getContext('2d', { willReadFrequently: true });
  const d = x.getImageData(0, 0, w, h).data;
  const lum = (i) => (d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114) / 255;
  // 1. colore della carta: il 90° percentile di luminosità
  const hist = new Uint32Array(256);
  for (let i = 0; i < d.length; i += 16) hist[Math.round(lum(i) * 255)]++;
  let tot = 0, n = d.length / 16, p90 = 255; for (let v = 0; v < 256; v++) { tot += hist[v]; if (tot >= n * 0.9) { p90 = v; break; } }
  let pr = 0, pg = 0, pb = 0, pc = 0;
  for (let i = 0; i < d.length; i += 16) if (lum(i) * 255 >= p90 - 4) { pr += d[i]; pg += d[i + 1]; pb += d[i + 2]; pc++; }
  pr /= pc || 1; pg /= pc || 1; pb /= pc || 1;
  const isPaperAt = (dd, ww, xx, yy) => { const i = (yy * ww + xx) * 4; return Math.abs(dd[i] - pr) + Math.abs(dd[i + 1] - pg) + Math.abs(dd[i + 2] - pb) < 255 * soglia * 3; };
  // 2. inclinazione: il bordo superiore del foglio a 25% e 75% della larghezza
  const topEdge = (xx) => { for (let y = 0; y < h * 0.4; y++) if (isPaperAt(d, w, xx, y)) return y; return null; };
  const leftEdge = (yy) => { for (let xx = 0; xx < w * 0.4; xx++) if (isPaperAt(d, w, xx, yy)) return xx; return null; };
  let angle = 0;
  const a = topEdge(Math.round(w * 0.25)), b = topEdge(Math.round(w * 0.75));
  if (a !== null && b !== null && a > 1 && b > 1) angle = Math.atan2(b - a, w * 0.5);
  else { const l1 = leftEdge(Math.round(h * 0.25)), l2 = leftEdge(Math.round(h * 0.75)); if (l1 !== null && l2 !== null && l1 > 1 && l2 > 1) angle = -Math.atan2(l2 - l1, h * 0.5); }
  if (Math.abs(angle) > 0.2 || Math.abs(angle) < 0.003) angle = 0;
  // 3. raddrizzo tutta l'immagine (gli angoli scoperti restano "non carta")
  const rot = document.createElement('canvas'); rot.width = w; rot.height = h;
  const rx = rot.getContext('2d', { willReadFrequently: true });
  rx.fillStyle = '#000'; rx.fillRect(0, 0, w, h);
  rx.translate(w / 2, h / 2); rx.rotate(-angle); rx.translate(-w / 2, -h / 2); rx.drawImage(src, 0, 0);
  if (angle) passi.push(`raddrizzato di ${(angle * 180 / Math.PI).toFixed(1)}°`);
  const rd = rx.getImageData(0, 0, w, h).data;
  // 4. ritaglio del foglio: righe e colonne fatte quasi tutte di carta
  const rowOk = (y) => { let c = 0; for (let xx = 0; xx < w; xx += 3) if (isPaperAt(rd, w, xx, y)) c++; return c / (w / 3) > 0.55; };
  const colOk = (xx) => { let c = 0; for (let y = 0; y < h; y += 3) if (isPaperAt(rd, w, xx, y)) c++; return c / (h / 3) > 0.55; };
  let y0 = 0, y1 = h - 1, x0 = 0, x1 = w - 1;
  while (y0 < h / 3 && !rowOk(y0)) y0++; while (y1 > h * 2 / 3 && !rowOk(y1)) y1--;
  while (x0 < w / 3 && !colOk(x0)) x0++; while (x1 > w * 2 / 3 && !colOk(x1)) x1--;
  // margine di sicurezza per non tenere bordi scuri
  const m = Math.ceil(Math.min(w, h) * 0.006) + 1;
  if (x0 > 2 || y0 > 2 || x1 < w - 3 || y1 < h - 3) { x0 += m; y0 += m; x1 -= m; y1 -= m; passi.push(`foglio trovato e ritagliato (${x1 - x0 + 1}×${y1 - y0 + 1} px)`); }
  const out = document.createElement('canvas'); out.width = x1 - x0 + 1; out.height = y1 - y0 + 1;
  const o = out.getContext('2d', { willReadFrequently: true });
  o.drawImage(rot, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
  // 4. carta bianca: divido ogni canale per il colore della carta
  const im = o.getImageData(0, 0, out.width, out.height), q = im.data;
  const kr = 255 / Math.max(40, pr), kg = 255 / Math.max(40, pg), kb = 255 / Math.max(40, pb);
  for (let i = 0; i < q.length; i += 4) { q[i] = Math.min(255, q[i] * kr); q[i + 1] = Math.min(255, q[i + 1] * kg); q[i + 2] = Math.min(255, q[i + 2] * kb); }
  o.putImageData(im, 0, 0);
  passi.push('carta riportata a bianco (tolta la dominante dello scanner)');
  return { canvas: out, passi, carta: [pr | 0, pg | 0, pb | 0] };
}
