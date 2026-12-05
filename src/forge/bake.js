// GPverse Engine · Forge — FOTOGRAFO: trasforma un modello 3D in sprite 2D
// Ogni sprite è "fotografato" dal modello con la stessa luce e la stessa inquadratura: angoli
// (1, 2, 4, 8), fotogrammi d'animazione, stile (morbido, cartone, pixel) → foglio PNG + dati JSON.
import { THREE } from './ref.js';
import { studioLights, restyle, setOutline } from './style.js';
import { pixelate } from '../paint.js';
import { PALETTES } from '../color.js';
import { makeCanvas, ctx2d } from '../core.js';
import { blobShadow } from '../sprites.js';

export class Baker {
  constructor({ max = 1024 } = {}) {
    this.canvas = makeCanvas(max, max);
    this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.setClearColor(0x000000, 0);
    this.scene = new THREE.Scene();
    this.lights = studioLights(this.scene);
    this.turn = new THREE.Group(); this.scene.add(this.turn);
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 200);
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(blobShadow(64, 0.8)), transparent: true, depthWrite: false }));
    sh.renderOrder = -1; this.shadow = sh; this.scene.add(sh);
  }

  // da chiamare prima di bake() con lo stile realistico: prepara l'ambiente di luce (riflessi)
  async ready(style) {
    if (style === 'realistico') {
      const { studioEnvironment } = await import('../../core/materials.js');
      this.scene.environment = await studioEnvironment(this.renderer);
      this.scene.environmentIntensity = 0.55;
      this.renderer.toneMapping = THREE.AgXToneMapping; this.renderer.toneMappingExposure = 1.0;
      this.lights.children.forEach(l => { if (!l.isLight) return; l.userData.i0 ??= l.intensity; l.intensity = l.userData.i0 * 0.7; });
    } else {
      this.scene.environment = null; this.renderer.toneMapping = THREE.NoToneMapping;
      this.lights.children.forEach(l => { if (l.isLight && l.userData.i0 != null) l.intensity = l.userData.i0; });
    }
    return this;
  }

  // inquadratura che contiene il modello in tutti i fotogrammi e da tutti gli angoli
  frameBox(model, anim, samples = 8) {
    const box = new THREE.Box3(), tmp = new THREE.Box3();
    const fr = (anim && model.pose) ? samples : 1;
    for (let i = 0; i < fr; i++) {
      if (anim && model.pose) model.pose(anim, i / fr);
      model.root.updateMatrixWorld(true);
      tmp.setFromObject(model.root, true); box.union(tmp);
    }
    // ruotando attorno all'asse verticale serve il raggio orizzontale massimo
    const rad = Math.max(Math.abs(box.min.x), Math.abs(box.max.x), Math.abs(box.min.z), Math.abs(box.max.z));
    return { minY: Math.min(0, box.min.y), maxY: box.max.y, rad };
  }

  // o: { angles, anim, frames, cell, elevation (gradi), style, pixel:{ size, palette, dither }, shadow, padding }
  bake(model, o = {}) {
    const opt = { angles: 1, anim: null, frames: 1, cell: 128, elevation: 15, style: 'cartone', shadow: true, padding: 0.06, startAngle: 0, ...o };
    if (model.style !== opt.style) { restyle(model.root, opt.style === 'pixel' ? 'pixel' : opt.style); model.style = opt.style; }
    if (opt.style === 'realistico' && !this.scene.environment) console.warn('GPverse: chiama await baker.ready("realistico") prima di bake() per i riflessi');
    if (opt.style === 'pixel') setOutline(model.root, 0);
    this.turn.add(model.root);
    const fb = this.frameBox(model, opt.anim, 10);
    const el = opt.elevation * Math.PI / 180;
    // dimensione proiettata
    const h = (fb.maxY - fb.minY) * Math.cos(el) + fb.rad * 2 * Math.sin(el);
    const w = fb.rad * 2;
    const half = Math.max(h, w) / 2 * (1 + opt.padding * 2);
    const cy = (fb.maxY + fb.minY) / 2;
    const cam = this.camera;
    Object.assign(cam, { left: -half, right: half, top: half, bottom: -half }); cam.updateProjectionMatrix();
    const d = 50;
    cam.position.set(0, cy + Math.sin(el) * d, Math.cos(el) * d); cam.lookAt(0, cy, 0);
    // ombra a terra
    this.shadow.visible = !!opt.shadow;
    this.shadow.scale.set(fb.rad * 1.5, 1, fb.rad * 0.9);
    this.shadow.position.y = 0.002;

    const pixel = opt.style === 'pixel';
    const px = pixel ? (opt.pixel?.size || 48) : opt.cell;
    const renderSize = pixel ? px * 4 : opt.cell * 2;          // supercampionamento
    this.renderer.setPixelRatio(1);
    this.renderer.setSize(renderSize, renderSize, false);

    const cols = opt.frames, rows = opt.angles, cell = pixel ? px : opt.cell;
    const sheet = makeCanvas(cols * cell, rows * cell), sc = ctx2d(sheet);
    sc.imageSmoothingEnabled = !pixel; sc.imageSmoothingQuality = 'high';
    const frames = [];
    for (let a = 0; a < rows; a++) {
      const ang = opt.startAngle + a / rows * Math.PI * 2;
      for (let f = 0; f < cols; f++) {
        const t = cols > 1 ? f / cols : 0;
        if (model.pose) model.pose(opt.anim || 'fermo', opt.anim ? t : 0);
        this.turn.rotation.y = ang;
        this.renderer.render(this.scene, cam);
        let img = this.canvas;
        if (pixel) {
          const tmp = makeCanvas(renderSize, renderSize); ctx2d(tmp).drawImage(this.canvas, 0, 0, renderSize, renderSize, 0, 0, renderSize, renderSize);
          img = pixelate(tmp, { width: px, height: px, palette: opt.pixel?.palette === null ? null : (opt.pixel?.palette || PALETTES.avventura), dither: opt.pixel?.dither ?? 0.15, outline: 'auto', alphaCut: 0.5 });
          sc.drawImage(img, f * cell, a * cell);
        } else sc.drawImage(img, 0, 0, renderSize, renderSize, f * cell, a * cell, cell, cell);
        frames.push({ angolo: Math.round(ang * 180 / Math.PI) % 360, fotogramma: f, x: f * cell, y: a * cell, w: cell, h: cell });
      }
    }
    this.turn.remove(model.root);
    // punto dei piedi (ancora) dentro la cella, in pixel
    const footV = new THREE.Vector3(0, 0, 0).project(cam);
    const anchor = { x: Math.round((footV.x + 1) / 2 * cell), y: Math.round((1 - footV.y) / 2 * cell) };
    const meta = {
      motore: 'GPverse Engine', tipo: model.root.userData.gp?.tipo, animazione: opt.anim || 'fermo', stile: opt.style,
      cella: { w: cell, h: cell }, colonne: cols, righe: rows, angoli: rows, fotogrammi: cols,
      fps: opt.fps || Math.round(cols / (opt.durata || 1)), ancora: anchor, elevazione: opt.elevation,
      unitaPerPixel: +(half * 2 / cell).toFixed(5), frames,
    };
    return { canvas: sheet, meta };
  }
}

// salva un canvas come PNG (nel browser)
export function downloadCanvas(canvas, name = 'sprite.png') {
  return new Promise(ok => canvas.toBlob(b => { download(b, name); ok(); }, 'image/png'));
}
export function download(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
