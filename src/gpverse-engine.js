// ╔══════════════════════════════════════════════════════════════════╗
// ║  GPverse Engine — motore grafico dei giochi GPverse               ║
// ║  Schema versioni: V.major.minor.patch (vedi version.js)           ║
// ╚══════════════════════════════════════════════════════════════════╝
// Uso:
//   import * as GP from 'https://galimbertip.github.io/gpverse-engine/v/V.0.1.0/gpverse-engine.js';
//   const p = GP.painter(ctx, { light: [-0.6, -0.8] });
//   p.sphere(100, 100, 30, '#c04a30');
// Per il 3D:   const G3 = GP.gp3d(THREE);
export { VERSION, NAME, BRAND, HISTORY, SIGNATURE } from './version.js';
export * from './core.js';
export * as color from './color.js';
export { PALETTES, ramp, shader, mix, shift, lighten, darken, hex, css } from './color.js';
export { painter, pixelate, upscale, quantize } from './paint.js';
export { TEXTURES, texture, splat, scatter } from './textures.js';
export { loadImage, toCanvas, recolor, tint, silhouette, outline, relight, castShadow, blobShadow, sheet, animation, MOTION, drawSprite } from './sprites.js';
export { PRESETS, Emitter, ParticleSystem, drawParticles } from './particles.js';
export * as post from './post2d.js';
export { gp3d } from './three.js';
