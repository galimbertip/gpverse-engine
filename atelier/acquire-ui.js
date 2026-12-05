// GPverse Atelier — pannello "Acquisisci dal mondo reale" (webcam · foto · scansione)
import { openWebcam, listCameras, webcamDisponibile, fromFile, fromClipboardEvent, documentFix } from '../src/acquire/capture.js';
import { digitize, BERSAGLI, LIMITI } from '../src/acquire/digitize.js';

export function setupAcquire({ F, onRecipe, toast }) {
  const $ = (s) => document.querySelector(s);
  const dlg = $('#acq'), video = $('#acqVideo'), prev = $('#acqPrev'), out = $('#acqOut');
  let modo = 'webcam', cam = null, shot = null, result = null;

  $('#acqTarget').innerHTML = Object.entries(BERSAGLI).map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
  $('#acqLimits').innerHTML = LIMITI.map(l => `<li>${l}</li>`).join('');

  $('#acqOpen').onclick = () => { dlg.showModal(); setMode(modo); };
  $('#acqClose').onclick = () => { stopCam(); dlg.close(); };
  dlg.addEventListener('close', stopCam);
  for (const b of document.querySelectorAll('#acqTabs button')) b.onclick = () => setMode(b.dataset.m);

  function setMode(m) {
    modo = m;
    for (const b of document.querySelectorAll('#acqTabs button')) b.classList.toggle('on', b.dataset.m === m);
    $('#acqCamBox').style.display = m === 'webcam' ? 'block' : 'none';
    $('#acqFileBox').style.display = m === 'webcam' ? 'none' : 'block';
    $('#acqScanOpts').style.display = m === 'scansione' ? 'flex' : 'none';
    $('#acqFileHint').textContent = m === 'scansione'
      ? 'Dallo scanner salva in JPG o PNG (300 dpi bastano). Il motore trova il foglio, lo raddrizza e rende bianca la carta. Va bene anche la foto di un foglio fatta col telefono.'
      : 'Scegli un file, trascinalo qui o incollalo con Ctrl+V. Meglio: soggetto intero, sfondo uniforme, luce diffusa.';
    if (m === 'webcam') startCam(); else stopCam();
  }

  // ---- webcam ----
  async function startCam() {
    const chk = webcamDisponibile();
    if (!chk.ok) { $('#acqCamMsg').textContent = chk.motivo + ' In alternativa usa "Da foto".'; return; }
    $('#acqCamMsg').textContent = 'Avvio la fotocamera…';
    try {
      stopCam();
      cam = await openWebcam(video, { deviceId: $('#acqCams').value || null });
      const s = cam.impostazioni();
      $('#acqCamMsg').textContent = `Fotocamera pronta${s.width ? ` (${s.width}×${s.height})` : ''}. Inquadra il soggetto intero su uno sfondo uniforme.`;
      const cams = await listCameras();
      if (cams.length > 1 && $('#acqCams').options.length !== cams.length) $('#acqCams').innerHTML = cams.map((c, i) => `<option value="${c.deviceId}">${c.label || 'Fotocamera ' + (i + 1)}</option>`).join('');
      $('#acqCams').style.display = cams.length > 1 ? 'block' : 'none';
    } catch (e) { $('#acqCamMsg').textContent = e.message + ' In alternativa usa "Da foto".'; }
  }
  function stopCam() { cam?.stop(); cam = null; }
  $('#acqCams').onchange = startCam;
  $('#acqSnap').onclick = async () => {
    if (!cam) return toast('La fotocamera non è attiva');
    let n = +$('#acqTimer').value;
    while (n > 0) { $('#acqCamMsg').textContent = `Scatto tra ${n}…`; await new Promise(r => setTimeout(r, 1000)); n--; }
    shot = await cam.snap({ specchio: $('#acqMirror').checked });
    $('#acqCamMsg').textContent = 'Scattata. Ora scegli cosa ricavarne e premi "Digitalizza".';
    showPreview();
  };

  // ---- foto e scansione ----
  const load = async (file) => {
    try {
      shot = await fromFile(file, modo === 'scansione' ? 'scansione' : 'foto');
      if (modo === 'scansione' && $('#acqDoc').checked) { const fx = documentFix(shot.canvas); shot.canvas = fx.canvas; shot.passiScan = fx.passi; }
      showPreview();
    } catch (e) { toast(e.message); }
  };
  $('#acqFile').onchange = (e) => load(e.target.files[0]);
  const drop = $('#acqFileBox');
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove('over'); load(e.dataTransfer.files[0]); };
  window.addEventListener('paste', async (e) => {
    if (!dlg.open || modo === 'webcam') return;
    try { const r = await fromClipboardEvent(e, modo === 'scansione' ? 'scansione' : 'foto'); if (r) { shot = r; showPreview(); } } catch (err) { toast(err.message); }
  });

  function showPreview() {
    const c = shot.canvas, x = prev.getContext('2d'), k = Math.min(prev.width / c.width, prev.height / c.height);
    x.clearRect(0, 0, prev.width, prev.height);
    x.drawImage(c, (prev.width - c.width * k) / 2, (prev.height - c.height * k) / 2, c.width * k, c.height * k);
    $('#acqGo').disabled = false;
  }

  // ---- digitalizzazione ----
  $('#acqTol').oninput = () => { $('#acqTolV').textContent = $('#acqTol').value; };
  $('#acqGo').onclick = async () => {
    if (!shot) return toast('Prima acquisisci un\'immagine');
    $('#acqGo').disabled = true; $('#acqGo').textContent = 'Digitalizzo…';
    await new Promise(r => setTimeout(r, 20));
    try {
      result = digitize(shot.canvas, {
        bersaglio: $('#acqTarget').value, sfondo: $('#acqBg').value, tolleranza: +$('#acqTol').value,
        stile: $('#acqStyle').value, pixel: { size: +$('#acqPx').value, palette: $('#acqPal').value }, sorgente: shot.sorgente,
      });
      if (shot.passiScan) result.passi.splice(1, 0, ...shot.passiScan.map(p => ({ passo: 'Scansione', spiegazione: p })));
      $('#acqSteps').innerHTML = result.passi.map(p => `<li><b>${p.passo}</b> — ${p.spiegazione}</li>`).join('') + result.avvisi.map(a => `<li class="warn">⚠ ${a}</li>`).join('');
      const c = result.anteprima, x = out.getContext('2d'), k = Math.min(out.width / c.width, out.height / c.height);
      x.clearRect(0, 0, out.width, out.height); x.imageSmoothingEnabled = $('#acqStyle').value !== 'pixel';
      x.drawImage(c, (out.width - c.width * k) / 2, (out.height - c.height * k) / 2, c.width * k, c.height * k);
      $('#acqPal2').innerHTML = result.palette.slice(0, 7).map(p => `<i style="background:${p.colore}" title="${p.colore}"></i>`).join('');
      $('#acqUse').disabled = !result.ricetta; $('#acqPng').disabled = !result.asset; $('#acqJson').disabled = false;
    } catch (e) { console.error(e); toast('Errore: ' + e.message); }
    $('#acqGo').disabled = false; $('#acqGo').textContent = 'Digitalizza';
  };
  $('#acqUse').onclick = async () => {
    if (!result?.ricetta) return;
    if (result.ricetta.immagine) F.registerImage(result.ricetta.immagine, await F.preloadImage(result.ricetta.immagine));
    onRecipe(result.ricetta); stopCam(); dlg.close();
    toast('Asset digitalizzato caricato nell\'Atelier');
  };
  const base = () => `gpverse_${$('#acqTarget').value}_${shot?.sorgente?.modo || 'img'}`;
  $('#acqPng').onclick = () => result?.asset && F.downloadCanvas(result.asset.canvas, base() + '.png');
  $('#acqJson').onclick = () => {
    if (!result) return;
    const data = result.asset?.meta?.tipo === 'tema-ui' ? result.asset.meta : (result.ricetta || result.asset?.meta);
    F.download(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }), base() + '.json');
  };
}
