// GPverse Engine · Forge — riferimento a Three.js (passato dal gioco/app, nessuna copia doppia)
export const THREE = {};
export function useThree(T) {
  if (THREE.REVISION) return;
  for (const k of Object.keys(T)) THREE[k] = T[k];
}
