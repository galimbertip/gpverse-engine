// GPverse Engine · Forge — forme di base morbide (arti affusolati, busti, gusci)
import { THREE } from './ref.js';

// solido di rotazione da un profilo [[raggio, y], …] (y dall'alto in basso o viceversa)
export function lathe(profile, { segments = 20, scaleZ = 1, scaleX = 1 } = {}) {
  const pts = profile.map(([r, y]) => new THREE.Vector2(Math.max(0.0001, r), y));
  const g = new THREE.LatheGeometry(pts, segments);
  if (scaleZ !== 1 || scaleX !== 1) g.scale(scaleX, 1, scaleZ);
  g.computeVertexNormals();
  return g;
}

// arto affusolato che "pende" dal giunto: va da y=0 (giunto) a y=-len. r1 in alto, r2 in basso.
// bulge: muscolo (0 = cilindro conico, 0.3 = polpaccio/bicipite evidente), at: dove sta il muscolo (0..1)
export function limb(len, r1, r2, { bulge = 0.12, at = 0.35, segments = 16, rings = 10, scaleZ = 1, capTop = 1 } = {}) {
  const prof = [];
  prof.push([0.0001, -len - r2 * 0.9]);
  for (let i = 0; i <= rings; i++) {
    const t = i / rings;                     // 0 = basso, 1 = alto
    const y = -len + t * len;
    let r = r2 + (r1 - r2) * t;
    r *= 1 + bulge * Math.exp(-Math.pow((t - (1 - at)) / 0.28, 2));
    prof.push([r, y]);
  }
  // calotte arrotondate alle estremità
  prof.unshift([0.0001, -len - r2]);
  prof.splice(1, 0, [r2 * 0.7, -len - r2 * 0.7]);
  prof.push([r1 * 0.7, r1 * 0.7 * capTop], [0.0001, r1 * capTop]);
  return lathe(prof.filter((p, i, a) => i === 0 || p[1] > a[i - 1][1]), { segments, scaleZ });
}

// ellissoide
export function blob(rx, ry, rz, seg = 20) {
  const g = new THREE.SphereGeometry(1, seg, Math.round(seg * 0.75));
  g.scale(rx, ry, rz);
  return g;
}

// calotta (parte superiore di una sfera): capelli, elmi, barbe
export function cap(r, { thetaStart = 0, thetaLength = Math.PI / 2, phiStart = 0, phiLength = Math.PI * 2, seg = 24 } = {}) {
  return new THREE.SphereGeometry(r, seg, Math.round(seg * 0.6), phiStart, phiLength, thetaStart, thetaLength);
}

// deforma i vertici con una funzione (rumore per rocce, chiome, capelli)
export function displace(geo, fn) {
  const p = geo.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); fn(v, i); p.setXYZ(i, v.x, v.y, v.z); }
  geo.computeVertexNormals();
  return geo;
}

// mesh con nome e ombre attive
export function mesh(geo, mat, name = '') {
  const m = new THREE.Mesh(geo, mat);
  m.name = name; m.castShadow = true; m.receiveShadow = true;
  return m;
}
// gruppo-giunto (snodo dello scheletro)
export function joint(name, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.name = name; g.position.set(x, y, z);
  g.userData.joint = true;
  return g;
}
