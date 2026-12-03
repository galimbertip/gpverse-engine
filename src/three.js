// GPverse Engine — 3D leggero (sopra Three.js)
// Three.js NON è incluso: ogni gioco passa il proprio (stessa istanza, niente doppioni):
//   import * as THREE from './lib/three.module.js';
//   const G3 = gp3d(THREE);
// Contiene: atmosfera con ciclo giorno/notte, cielo, ombre sotto gli sprite, vento sugli
// sprite (alberi, bandiere), acqua animata, particelle 3D, terreno illuminato, oggetti low-poly
// e un post-processing leggero (bloom, colore, vignetta) senza librerie esterne.
import { Emitter } from './particles.js';
import { parse, mix, shader as rampShader } from './color.js';
import { noise2D, rng, clamp, lerp } from './core.js';
import { blobShadow } from './sprites.js';

export function gp3d(THREE) {
  const time = { value: 0 };          // orologio condiviso dagli shader del motore
  const C = (c) => new THREE.Color(typeof c === 'number' ? c : mix(c, c, 0));

  // ---------------------------------------------------------------------------------
  // ATMOSFERA: ora del giorno → sole, luce ambiente, cielo, nebbia, tinta per gli sprite
  // ---------------------------------------------------------------------------------
  // tappe della giornata (ora: 0-24). Il motore interpola tra una e l'altra.
  const KEYS = [
    { h: 0,  sun: '#5a6aa8', sunI: 0.25, amb: '#1a2246', ambI: 0.55, skyTop: '#060a1c', skyHor: '#1a2448', fog: '#141a34', tint: '#5a6a9a' },
    { h: 5,  sun: '#6a6aa0', sunI: 0.3,  amb: '#2a2a50', ambI: 0.6,  skyTop: '#121838', skyHor: '#3a3458', fog: '#2a2a48', tint: '#6a6e9a' },
    { h: 6.5,sun: '#ffa060', sunI: 0.9,  amb: '#6a5a78', ambI: 0.7,  skyTop: '#4a6aa0', skyHor: '#f8a870', fog: '#c89a8a', tint: '#e8b8a0' },
    { h: 9,  sun: '#fff0d0', sunI: 1.25, amb: '#8a9ab8', ambI: 0.85, skyTop: '#4a88c8', skyHor: '#c8e0f0', fog: '#b8cce0', tint: '#ffffff' },
    { h: 15, sun: '#fff4e0', sunI: 1.3,  amb: '#8aa0c0', ambI: 0.9,  skyTop: '#3a80c8', skyHor: '#d0e4f4', fog: '#c0d4e8', tint: '#ffffff' },
    { h: 18, sun: '#ffb070', sunI: 1.0,  amb: '#7a6a88', ambI: 0.75, skyTop: '#4a5a9a', skyHor: '#f8a060', fog: '#d09880', tint: '#f8d0b0' },
    { h: 19.5,sun:'#e06050', sunI: 0.55, amb: '#4a3a68', ambI: 0.65, skyTop: '#2a2a60', skyHor: '#c05a5a', fog: '#6a4a68', tint: '#b89ab8' },
    { h: 21, sun: '#5a6aa8', sunI: 0.3,  amb: '#1e2650', ambI: 0.58, skyTop: '#0a1028', skyHor: '#242c58', fog: '#1a2040', tint: '#6a74a8' },
    { h: 24, sun: '#5a6aa8', sunI: 0.25, amb: '#1a2246', ambI: 0.55, skyTop: '#060a1c', skyHor: '#1a2448', fog: '#141a34', tint: '#5a6a9a' },
  ];
  function sampleDay(hour) {
    hour = ((hour % 24) + 24) % 24;
    let i = 0; while (KEYS[i + 1].h < hour) i++;
    const a = KEYS[i], b = KEYS[i + 1], t = (hour - a.h) / (b.h - a.h);
    const o = {};
    for (const k of Object.keys(a)) if (k !== 'h') o[k] = typeof a[k] === 'number' ? lerp(a[k], b[k], t) : mix(a[k], b[k], t);
    return o;
  }

  class Atmosphere {
    // scene: la scena; opts.hour ora iniziale, opts.dayLength secondi per 24 ore (0 = ferma)
    constructor(scene, { hour = 10, dayLength = 0, fog = true, fogNear = 30, fogFar = 140, sky = true, lights = true, mood = null } = {}) {
      this.scene = scene; this.hour = hour; this.dayLength = dayLength; this.mood = mood;
      this.tint = new THREE.Color(1, 1, 1);            // da applicare ai materiali non illuminati (sprite)
      this.sunDir = new THREE.Vector3(-0.5, 1, 0.3).normalize();
      if (lights) {
        this.sun = new THREE.DirectionalLight(0xffffff, 1);
        this.hemi = new THREE.HemisphereLight(0xffffff, 0x404040, 0.8);
        scene.add(this.sun, this.sun.target, this.hemi);
      }
      if (fog) scene.fog = new THREE.Fog(0x000000, fogNear, fogFar);
      if (sky) { this.sky = new SkyDome(); scene.add(this.sky.mesh); }
      this.update(0);
    }
    // mood: sovrascrive il tempo (es. { fog: '#80a080', tint: '#c0ffc0' } per una palude)
    update(dt, center = null) {
      if (this.dayLength) this.hour = (this.hour + dt * 24 / this.dayLength) % 24;
      const d = { ...sampleDay(this.hour), ...(this.mood || {}) };
      this.state = d;
      // il sole gira da est a ovest; di notte la "luna" fa da sole debole
      const dayT = (this.hour - 6) / 12;                     // 0 alba … 1 tramonto
      const night = this.hour < 6 || this.hour > 18;
      const a = night ? ((this.hour + 6) % 12) / 12 * Math.PI : dayT * Math.PI;
      this.sunDir.set(-Math.cos(a), Math.max(0.15, Math.sin(a)), 0.35).normalize();
      if (this.sun) {
        this.sun.color.set(d.sun); this.sun.intensity = d.sunI * Math.PI * 0.7;
        const c = center || new THREE.Vector3();
        this.sun.position.copy(c).addScaledVector(this.sunDir, 60); this.sun.target.position.copy(c);
        this.hemi.color.set(d.amb); this.hemi.groundColor.set(mix(d.amb, '#201810', 0.5)); this.hemi.intensity = d.ambI * Math.PI * 0.6;
      }
      if (this.scene.fog) this.scene.fog.color.set(d.fog);
      if (this.sky) this.sky.set(d.skyTop, d.skyHor, this.sunDir, night ? 0 : 1, night ? 1 : 0);
      this.tint.set(d.tint);
      this.isNight = night;
      return this;
    }
    // direzione dell'ombra a terra (per ombre proiettate): opposta al sole, sul piano XZ
    get shadowDir() { return new THREE.Vector2(-this.sunDir.x, -this.sunDir.z).normalize(); }
    // quanto è lunga l'ombra (sole basso = ombra lunga)
    get shadowLength() { return clamp(0.6 / Math.max(0.2, this.sunDir.y), 0.4, 2.5); }
  }

  // cielo a cupola con sole e stelle (shader)
  class SkyDome {
    constructor(radius = 400) {
      this.uniforms = { top: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, sun: { value: new THREE.Vector3(0, 1, 0) }, sunA: { value: 1 }, stars: { value: 0 }, uTime: time };
      this.mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 32, 16), new THREE.ShaderMaterial({
        uniforms: this.uniforms, side: THREE.BackSide, depthWrite: false, fog: false,
        vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); vec4 p = modelViewMatrix * vec4(position,1.); gl_Position = projectionMatrix * p; }`,
        fragmentShader: `uniform vec3 top, hor, sun; uniform float sunA, stars, uTime; varying vec3 vDir;
          float h(vec3 p){ return fract(sin(dot(p, vec3(12.9898,78.233,45.164)))*43758.5453); }
          void main(){
            float y = clamp(vDir.y, 0., 1.);
            vec3 c = mix(hor, top, pow(y, .55));
            float s = max(dot(normalize(vDir), normalize(sun)), 0.);
            c += vec3(1.,.9,.7) * (pow(s, 600.) * 2. + pow(s, 12.) * .25) * sunA;
            vec3 g = floor(vDir * 180.);
            float st = step(.996, h(g)) * stars * smoothstep(.05, .3, y) * (.6 + .4 * sin(uTime * 2. + h(g) * 40.));
            c += st;
            gl_FragColor = vec4(c, 1.);
          }`,
      }));
      this.mesh.renderOrder = -10;
      this.mesh.frustumCulled = false;
    }
    set(top, hor, sunDir, sunA, stars) {
      this.uniforms.top.value.set(top); this.uniforms.hor.value.set(hor);
      this.uniforms.sun.value.copy(sunDir); this.uniforms.sunA.value = sunA; this.uniforms.stars.value = stars;
    }
  }

  // ---------------------------------------------------------------------------------
  // SPRITE VIVI: vento, ondeggio, ombre a terra
  // ---------------------------------------------------------------------------------
  // Rende "al vento" un SpriteMaterial (alberi, cespugli, bandiere, fuochi). Funziona anche
  // con materiali condivisi: ogni sprite ondeggia sfasato in base alla sua posizione.
  function windify(material, { strength = 0.06, speed = 1.3 } = {}) {
    if (material.userData.gpWind) { material.userData.gpWind.strength.value = strength; return material; }
    const u = { uTime: time, uWind: { value: strength }, uWindSpeed: { value: speed } };
    material.userData.gpWind = { strength: u.uWind };
    material.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, u);
      sh.vertexShader = 'uniform float uTime, uWind, uWindSpeed;\n' + sh.vertexShader.replace(
        'vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;',
        `vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;
         float gpH = clamp(position.y + 0.5, 0.0, 1.0);
         float gpPh = modelMatrix[3].x * 0.73 + modelMatrix[3].z * 1.31;
         float gpW = sin(uTime * uWindSpeed + gpPh) + 0.35 * sin(uTime * uWindSpeed * 2.3 + gpPh * 1.7);
         alignedPosition.x += gpW * uWind * gpH * gpH * scale.y;`);
    };
    material.customProgramCacheKey = () => 'gpWind';
    material.needsUpdate = true;
    return material;
  }

  // movimento "senza fotogrammi" per unità (respiro, camminata, ecc.) applicato a uno Sprite
  // base: { w, h } dimensioni a riposo. Chiamare ogni fotogramma.
  function animateSprite(sprite, kind, t, { phase = 0, k = 1, base = sprite.userData.size } = {}) {
    if (!base) return;
    let sx = 1, sy = 1, dy = 0, rot = 0;
    if (kind === 'respiro') { const s = Math.sin(t * 2.2 + phase); sx = 1 - s * 0.012 * k; sy = 1 + s * 0.022 * k; }
    else if (kind === 'camminata') { const s = Math.sin(t * 10 + phase); dy = Math.abs(s) * 0.06 * k * base.h; rot = s * 0.05 * k; }
    else if (kind === 'corsa') { const s = Math.sin(t * 15 + phase); dy = Math.abs(s) * 0.1 * k * base.h; rot = -0.06 * k + s * 0.03; }
    else if (kind === 'attacco') { const c = (t * 2.5 + phase) % 1; const p = c < 0.3 ? -c / 0.3 * 0.4 : c < 0.42 ? -0.4 + (c - 0.3) / 0.12 * 1.4 : Math.max(0, 1 - (c - 0.42) / 0.5); sx = 1 + Math.max(0, p) * 0.06; sy = 1 - Math.max(0, p) * 0.04; rot = -p * 0.12 * k; }
    else if (kind === 'volo') { const s = Math.sin(t * 6 + phase); dy = (0.4 + s * 0.08) * base.h * k; sx = 1 + s * 0.04; sy = 1 - s * 0.06; }
    else if (kind === 'fluttuare') { dy = (Math.sin(t * 1.6 + phase) * 0.5 + 0.5) * 0.12 * base.h * k; }
    sprite.scale.set(base.w * sx, base.h * sy, 1);
    sprite.material.rotation = rot;
    sprite.userData.gpLift = dy;
    return dy;
  }

  // ombre morbide sotto tanti oggetti con UN solo disegno (InstancedMesh)
  class ShadowLayer {
    constructor(scene, { max = 2000, alpha = 0.55, y = 0.02 } = {}) {
      const tex = new THREE.CanvasTexture(blobShadow(64, 1));
      tex.colorSpace = THREE.SRGBColorSpace;
      this.mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: alpha, depthWrite: false, color: 0xffffff });
      this.mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), this.mat, max);
      this.mesh.count = 0; this.mesh.renderOrder = 1; this.mesh.frustumCulled = false;
      this.y = y; this.m = new THREE.Matrix4(); this.q = new THREE.Quaternion(); this.s = new THREE.Vector3(); this.p = new THREE.Vector3();
      scene.add(this.mesh);
    }
    // items: [{ x, z, w, lift? }] — w larghezza dell'oggetto; lift alza l'oggetto (ombra più piccola)
    // atmo: se passata, l'ombra si allunga e si sposta col sole
    update(items, atmo = null) {
      let i = 0;
      const sd = atmo ? atmo.shadowDir : null, sl = atmo ? atmo.shadowLength : 1;
      const night = atmo?.isNight ? 0.55 : 1;
      for (const it of items) {
        if (i >= this.mesh.instanceMatrix.count) break;
        const lift = it.lift || 0, k = 1 / (1 + lift * 0.6);
        const w = it.w * 0.9 * k, len = (0.35 + (sl - 0.4) * 0.12) * it.w * k;
        const off = sd ? 0.18 * sl * it.w : 0;
        this.p.set(it.x + (sd ? sd.x * off : 0), this.y, it.z + (sd ? sd.y * off : 0));
        this.q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), sd ? -Math.atan2(sd.y, sd.x) : 0);
        this.s.set(sd ? Math.max(w, len * 2.2) : w, 1, sd ? w * 0.42 : w * 0.4);
        this.m.compose(this.p, this.q, this.s);
        this.mesh.setMatrixAt(i++, this.m);
      }
      this.mesh.count = i;
      this.mat.opacity = 0.55 * night;
      this.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  // ---------------------------------------------------------------------------------
  // ACQUA animata (laghi, fiumi, mare): onde, riflesso del cielo, luccichii, schiuma a riva
  // ---------------------------------------------------------------------------------
  function water({ width = 20, depth = 20, deep = '#123a5a', shallow = '#3f8fb0', sky = '#a8d0f0', foam = '#e8f4f8', shoreMask = null } = {}) {
    const u = {
      uTime: time, uDeep: { value: C(deep) }, uShallow: { value: C(shallow) }, uSky: { value: C(sky) }, uFoam: { value: C(foam) },
      uTint: { value: new THREE.Color(1, 1, 1) }, uMask: { value: shoreMask }, uHasMask: { value: shoreMask ? 1 : 0 },
    };
    const mat = new THREE.ShaderMaterial({
      uniforms: u, transparent: true, depthWrite: false,
      vertexShader: `varying vec2 vUv; varying vec3 vW; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `uniform float uTime, uHasMask; uniform vec3 uDeep, uShallow, uSky, uFoam, uTint; uniform sampler2D uMask; varying vec2 vUv; varying vec3 vW;
        float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); }
        float n(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
        void main(){
          vec2 p = vW.xz;
          float w1 = n(p * 0.8 + vec2(uTime * 0.25, uTime * 0.1));
          float w2 = n(p * 1.7 - vec2(uTime * 0.18, -uTime * 0.22));
          float waves = (w1 + w2) * 0.5;
          float shore = uHasMask > 0.5 ? texture2D(uMask, vUv).r : 0.0;   // 1 = vicino a riva
          vec3 c = mix(uDeep, uShallow, clamp(waves * 0.6 + shore * 0.7, 0., 1.));
          c = mix(c, uSky, smoothstep(0.55, 0.85, waves) * 0.35);
          float sparkle = step(0.86, n(p * 6. + uTime * 0.9)) * step(0.6, waves);
          c += sparkle * 0.5;
          float foamLine = smoothstep(0.55, 0.9, shore + sin(uTime * 2. + (w1 - w2) * 8.) * 0.08) ;
          c = mix(c, uFoam, foamLine * 0.8);
          // con la maschera, oltre la riva l'acqua sfuma via (forma libera del lago)
          float alpha = uHasMask > 0.5 ? 0.92 * (1.0 - smoothstep(0.9, 1.0, shore)) : 0.9;
          gl_FragColor = vec4(c * uTint, alpha);
        }`,
    });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(width, depth).rotateX(-Math.PI / 2), mat);
    m.userData.gpTint = u.uTint.value;
    return m;
  }

  // ---------------------------------------------------------------------------------
  // PARTICELLE 3D: stesse ricette del 2D (fuoco, fumo, magia…) in mondo 3D
  // ---------------------------------------------------------------------------------
  class ParticleLayer {
    // unit: quanti metri vale "1 pixel" delle ricette (default 0.02 → fuoco alto ~1 unità)
    constructor(scene, { max = 4000, unit = 0.02 } = {}) {
      this.unit = unit; this.emitters = []; this.max = max;
      this.layers = [true, false].map(additive => {
        const g = new THREE.BufferGeometry();
        const pos = new Float32Array(max * 3), col = new Float32Array(max * 4), size = new Float32Array(max);
        g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
        g.setAttribute('pcolor', new THREE.BufferAttribute(col, 4).setUsage(THREE.DynamicDrawUsage));
        g.setAttribute('size', new THREE.BufferAttribute(size, 1).setUsage(THREE.DynamicDrawUsage));
        const mat = new THREE.ShaderMaterial({
          uniforms: { uScale: { value: 300 } }, transparent: true, depthWrite: false, depthTest: false,
          blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
          vertexShader: `attribute float size; attribute vec4 pcolor; varying vec4 vC; uniform float uScale;
            void main(){ vC = pcolor; vec4 mv = modelViewMatrix * vec4(position,1.); gl_Position = projectionMatrix * mv;
              float persp = projectionMatrix[3][3] < 0.5 ? -mv.z : 1.0;
              gl_PointSize = size * uScale * projectionMatrix[1][1] / persp; }`,
          fragmentShader: `varying vec4 vC; void main(){ float d = length(gl_PointCoord - .5) * 2.; float a = smoothstep(1., 0., d); a *= a; gl_FragColor = vec4(vC.rgb, vC.a * a); }`,
        });
        const pts = new THREE.Points(g, mat);
        pts.frustumCulled = false; pts.renderOrder = 30;
        scene.add(pts);
        return { additive, g, pts, mat };
      });
    }
    // position: THREE.Vector3 o {x,y,z}; scale: grandezza della ricetta
    add(preset, position, opts = {}) {
      const e = new Emitter(preset, { x: 0, y: 0, seed: Math.random() * 1e6 | 0, ...opts });
      e.origin = new THREE.Vector3(position.x, position.y, position.z);
      this.emitters.push(e);
      return e;
    }
    update(dt, renderer) {
      for (let i = this.emitters.length - 1; i >= 0; i--) { const e = this.emitters[i].update(dt); if (!e.alive) this.emitters.splice(i, 1); }
      const h = renderer ? renderer.domElement.height : 800;
      for (const L of this.layers) {
        const P = L.g.attributes.position.array, Cc = L.g.attributes.pcolor.array, S = L.g.attributes.size.array;
        let n = 0;
        for (const e of this.emitters) {
          if (!!e.p.additive !== L.additive) continue;
          for (const q of e.list) {
            if (n >= this.max) break;
            const lk = e.look(q);
            P[n * 3] = e.origin.x + q.x * this.unit; P[n * 3 + 1] = e.origin.y - q.y * this.unit; P[n * 3 + 2] = e.origin.z + (q.seed - 50) * 0.002;
            Cc[n * 4] = lk.r / 255; Cc[n * 4 + 1] = lk.g / 255; Cc[n * 4 + 2] = lk.b / 255; Cc[n * 4 + 3] = lk.a;
            S[n] = lk.size * this.unit * 2.2;
            n++;
          }
        }
        L.g.setDrawRange(0, n);
        for (const k of ['position', 'pcolor', 'size']) L.g.attributes[k].needsUpdate = true;
        L.mat.uniforms.uScale.value = h * 0.5;
      }
    }
  }

  // ---------------------------------------------------------------------------------
  // TERRENO illuminato (riceve sole e notte) con colline opzionali
  // ---------------------------------------------------------------------------------
  function terrain({ size = 64, segments = 64, texture = null, repeat = 1, height = 0, seed = 1, flat = null } = {}) {
    const g = new THREE.PlaneGeometry(size, size, segments, segments).rotateX(-Math.PI / 2);
    if (height) {
      const n = noise2D(seed), p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), z = p.getZ(i);
        let hgt = n.fbm(x / size * 4 + 10, z / size * 4 + 10, { octaves: 4 }) - 0.45;
        if (flat) hgt *= flat(x + size / 2, z + size / 2);     // zone piatte (basi, città)
        p.setY(i, Math.max(0, hgt) * height);
      }
      g.computeVertexNormals();
    }
    let map = null;
    if (texture) { map = new THREE.CanvasTexture(texture); map.colorSpace = THREE.SRGBColorSpace; map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(repeat, repeat); map.anisotropy = 8; }
    const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ map, color: 0xffffff }));
    m.receiveShadow = true;
    return m;
  }

  // ---------------------------------------------------------------------------------
  // OGGETTI LOW-POLY procedurali (quando non c'è una grafica Arena): rocce, alberi, cristalli
  // Colori dalle rampe: ombre fredde e luci calde automatiche (shading piatto).
  // ---------------------------------------------------------------------------------
  function colorize(geo, base, { seed = 1, vary = 0.12, light = new THREE.Vector3(-0.5, 1, 0.3) } = {}) {
    geo = geo.index ? geo.toNonIndexed() : geo;
    geo.computeVertexNormals();
    const sh = rampShader(base), r = rng(seed), n = geo.attributes.normal, cols = new Float32Array(n.count * 3);
    const L = light.clone().normalize(), v = new THREE.Vector3();
    for (let i = 0; i < n.count; i += 3) {
      v.set(n.getX(i), n.getY(i), n.getZ(i));
      const t = clamp(v.dot(L) * 1.2 - 0.2 + (r() - 0.5) * vary * 2, -1, 1);
      const c = parse(sh(t));
      for (let k = 0; k < 3; k++) { cols[(i + k) * 3] = c.r / 255; cols[(i + k) * 3 + 1] = c.g / 255; cols[(i + k) * 3 + 2] = c.b / 255; }
    }
    geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    return geo;
  }
  const lowMat = () => new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true });
  function jitter(geo, amt, seed) {
    const r = rng(seed), p = geo.attributes.position, map = new Map();
    for (let i = 0; i < p.count; i++) {
      const key = `${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`;
      if (!map.has(key)) map.set(key, [(r() - 0.5) * amt, (r() - 0.5) * amt, (r() - 0.5) * amt]);
      const d = map.get(key); p.setXYZ(i, p.getX(i) + d[0], p.getY(i) + d[1], p.getZ(i) + d[2]);
    }
    return geo;
  }
  const lowpoly = {
    roccia({ size = 1, color = '#8a8680', seed = 1 } = {}) {
      const g = jitter(new THREE.IcosahedronGeometry(size, 0), size * 0.45, seed);
      g.scale(1, 0.65, 1); g.translate(0, size * 0.35, 0);
      return new THREE.Mesh(colorize(g, color, { seed }), lowMat());
    },
    albero({ height = 2.4, color = '#4a8a3a', trunk = '#6a4a2a', seed = 1, kind = 'abete' } = {}) {
      const grp = new THREE.Group(), r = rng(seed);
      const tr = new THREE.Mesh(colorize(new THREE.CylinderGeometry(height * 0.05, height * 0.08, height * 0.35, 6).translate(0, height * 0.17, 0), trunk, { seed }), lowMat());
      grp.add(tr);
      if (kind === 'abete') for (let i = 0; i < 3; i++) {
        const rr = height * (0.32 - i * 0.07), hh = height * 0.38;
        const c = jitter(new THREE.ConeGeometry(rr, hh, 7).translate(0, height * (0.38 + i * 0.2), 0), height * 0.04, seed + i);
        grp.add(new THREE.Mesh(colorize(c, mix(color, '#203a20', i * 0.08), { seed: seed + i }), lowMat()));
      } else {
        for (let i = 0; i < 4; i++) {
          const s = height * (0.22 + r() * 0.1);
          const b = jitter(new THREE.IcosahedronGeometry(s, 0), s * 0.3, seed + i).translate((r() - 0.5) * height * 0.3, height * (0.55 + r() * 0.25), (r() - 0.5) * height * 0.3);
          grp.add(new THREE.Mesh(colorize(b, color, { seed: seed + i }), lowMat()));
        }
      }
      return grp;
    },
    cristallo({ size = 1, color = '#80c0ff', seed = 1 } = {}) {
      const grp = new THREE.Group(), r = rng(seed);
      for (let i = 0; i < 5; i++) {
        const h = size * (0.6 + r() * 0.8);
        const g = new THREE.OctahedronGeometry(size * 0.25, 0); g.scale(1, h / (size * 0.25) * 0.5, 1);
        const m = new THREE.Mesh(colorize(g, color, { seed: seed + i }), new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true, emissive: C(color), emissiveIntensity: 0.25 }));
        m.position.set((r() - 0.5) * size * 0.5, h * 0.4, (r() - 0.5) * size * 0.5); m.rotation.set((r() - 0.5) * 0.6, r() * 3, (r() - 0.5) * 0.6);
        grp.add(m);
      }
      return grp;
    },
  };

  // ---------------------------------------------------------------------------------
  // POST-PROCESSING leggero: bloom, colore, vignetta, (opz.) pixel art e foschia d'altezza
  // ---------------------------------------------------------------------------------
  class PostFX {
    constructor(renderer, { bloom = 0.55, threshold = 0.72, saturation = 1.12, contrast = 1.06, vignette = 0.35, tint = '#ffffff', pixel = 0, quality = 'alta' } = {}) {
      this.renderer = renderer;
      const sz = renderer.getDrawingBufferSize(new THREE.Vector2());
      const opt = { type: THREE.HalfFloatType, colorSpace: THREE.LinearSRGBColorSpace };
      this.rt = new THREE.WebGLRenderTarget(sz.x, sz.y, { ...opt, samples: quality === 'alta' ? 4 : 0 });
      const q = quality === 'alta' ? 2 : 4;
      this.rtA = new THREE.WebGLRenderTarget(Math.max(1, sz.x / q | 0), Math.max(1, sz.y / q | 0), opt);
      this.rtB = this.rtA.clone();
      this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
      this.scene = new THREE.Scene(); this.scene.add(this.quad);
      const vs = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
      this.bright = new THREE.ShaderMaterial({ uniforms: { tex: { value: null }, th: { value: threshold } }, vertexShader: vs,
        fragmentShader: 'uniform sampler2D tex; uniform float th; varying vec2 vUv; void main(){ vec3 c = texture2D(tex, vUv).rgb; float l = dot(c, vec3(.2126,.7152,.0722)); gl_FragColor = vec4(c * smoothstep(th, th + .25, l), 1.); }' });
      this.blur = new THREE.ShaderMaterial({ uniforms: { tex: { value: null }, dir: { value: new THREE.Vector2() } }, vertexShader: vs,
        fragmentShader: `uniform sampler2D tex; uniform vec2 dir; varying vec2 vUv; void main(){ vec3 c = vec3(0.);
          float w[5]; w[0]=.227; w[1]=.195; w[2]=.122; w[3]=.054; w[4]=.016;
          c += texture2D(tex, vUv).rgb * w[0];
          for(int i=1;i<5;i++){ c += texture2D(tex, vUv + dir * float(i) * 1.5).rgb * w[i]; c += texture2D(tex, vUv - dir * float(i) * 1.5).rgb * w[i]; }
          gl_FragColor = vec4(c, 1.); }` });
      this.final = new THREE.ShaderMaterial({
        uniforms: { tex: { value: null }, bloomTex: { value: null }, bloom: { value: bloom }, sat: { value: saturation }, con: { value: contrast }, vig: { value: vignette }, tint: { value: C(tint) }, pixel: { value: pixel }, res: { value: new THREE.Vector2(sz.x, sz.y) } },
        vertexShader: vs,
        fragmentShader: `uniform sampler2D tex, bloomTex; uniform float bloom, sat, con, vig, pixel; uniform vec3 tint; uniform vec2 res; varying vec2 vUv;
          void main(){
            vec2 uv = vUv;
            if (pixel > 0.) { vec2 g = res / pixel; uv = (floor(uv * g) + .5) / g; }
            vec3 c = texture2D(tex, uv).rgb + texture2D(bloomTex, uv).rgb * bloom;
            float l = dot(c, vec3(.2126,.7152,.0722));
            c = mix(vec3(l), c, sat);
            c = (c - .5) * con + .5;
            c *= tint;
            float d = distance(vUv, vec2(.5));
            c *= 1. - smoothstep(.35, .85, d) * vig;
            gl_FragColor = vec4(clamp(c, 0., 1.), 1.);
            #include <colorspace_fragment>
          }` });
    }
    setSize(w, h) {
      const pr = this.renderer.getPixelRatio(), q = this.rtA.width / this.rt.width;
      this.rt.setSize(w * pr, h * pr); this.rtA.setSize(Math.max(1, w * pr * q | 0), Math.max(1, h * pr * q | 0)); this.rtB.setSize(this.rtA.width, this.rtA.height);
      this.final.uniforms.res.value.set(w * pr, h * pr);
    }
    pass(mat, target) { this.quad.material = mat; this.renderer.setRenderTarget(target); this.renderer.render(this.scene, this.cam); }
    render(scene, camera) {
      const r = this.renderer;
      r.setRenderTarget(this.rt); r.render(scene, camera);
      if (this.final.uniforms.bloom.value > 0) {
        this.bright.uniforms.tex.value = this.rt.texture; this.pass(this.bright, this.rtA);
        for (let i = 0; i < 2; i++) {
          this.blur.uniforms.tex.value = this.rtA.texture; this.blur.uniforms.dir.value.set(1 / this.rtA.width, 0); this.pass(this.blur, this.rtB);
          this.blur.uniforms.tex.value = this.rtB.texture; this.blur.uniforms.dir.value.set(0, 1 / this.rtA.height); this.pass(this.blur, this.rtA);
        }
      }
      this.final.uniforms.tex.value = this.rt.texture; this.final.uniforms.bloomTex.value = this.rtA.texture;
      this.pass(this.final, null);
    }
    set(opts) { const u = this.final.uniforms; for (const [k, v] of Object.entries(opts)) { const key = { saturation: 'sat', contrast: 'con', vignette: 'vig' }[k] || k; if (key === 'tint') u.tint.value.set(v); else if (key === 'threshold') this.bright.uniforms.th.value = v; else if (u[key]) u[key].value = v; } }
  }

  // da chiamare una volta per fotogramma: fa avanzare il tempo degli shader del motore
  function tick(dt) { time.value += dt; }

  return { Atmosphere, SkyDome, sampleDay, windify, animateSprite, ShadowLayer, water, ParticleLayer, terrain, lowpoly, colorize, PostFX, tick, time };
}

