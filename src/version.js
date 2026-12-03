// GPverse Engine — versione e storia delle versioni (V.major.minor.patch)
// A ogni rilascio aggiornare: VERSION, HISTORY, CHANGELOG.md
export const VERSION = 'V.0.1.0';
export const BRAND = 'GPverse';
export const NAME = 'GPverse Engine';

export const HISTORY = [
  {
    version: 'V.0.1.0', date: '2026-12-03', title: 'Prima versione: il motore che crea le grafiche',
    notes: [
      'GPverse Atelier: l\'app per creare grafiche con cursori, descrizione a parole, colori da una foto, ricetta JSON e libreria personale',
      'Forge: modelli 3D parametrici con scheletro per personaggi umani, creature (lupo, cane, cavallo, orso, gatto, drago), veicoli, alberi, rocce, edifici, oggetti e terreni',
      'Personaggi: corpo (sesso, altezza, corporatura, muscoli, età, testa realistica/cartoon), volto dipinto, 9 acconciature, barbe, 6 abiti (calcio con numero e motivi, casual, tuta, pilota, armatura, tunica)',
      'Animazioni procedurali: fermo, camminata, corsa, tiro, esultanza, salto, attacco, saluto, parata (e per creature e veicoli le loro)',
      'Fotografo sprite: fogli PNG da 1 a 16 angolazioni, fotogrammi d\'animazione, visuale da 0° a 90°, stili morbido / cartone / low-poly / pixel art con palette, più dati JSON (celle, ancora dei piedi, fps)',
      'Esportazione .glb con tutte le animazioni, pronta per Three.js, Godot, Blender, Unity',
      'Cassetta degli attrezzi 2D/3D: rampe di colore, Pittore 2D, texture procedurali, ricolore e luce sulle grafiche Arena, particelle, post-processing, giorno/notte',
    ],
  },
];

// firma del motore (resta anche nel codice minimizzato)
export const SIGNATURE = Object.freeze({ brand: BRAND, name: NAME, version: VERSION, by: 'GPverse — Paolo' });
if (typeof globalThis !== 'undefined') globalThis.__GPVERSE_ENGINE__ = SIGNATURE;
