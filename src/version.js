// GPverse Engine — versione e storia delle versioni (V.major.minor.patch)
// A ogni rilascio aggiornare: VERSION, HISTORY, CHANGELOG.md
export const VERSION = 'V.0.2.0';
// stato del rilascio: 'sviluppo' finché tutti gli step del piano (docs/PIANO-V0.2.0.md) non sono chiusi
export const STATO = 'sviluppo';
export const BRAND = 'GPverse';
export const NAME = 'GPverse Engine';

export const HISTORY = [
  {
    version: 'V.0.2.0', date: '2026-12-05', title: 'In sviluppo — step A acquisizione · step B core, servizio, interfacce, ibrido',
    notes: [
      'GPverse Engine come servizio: core/ separato dall\'Atelier, contratto richiesta→risposta (ricetta JSON → PNG, SVG, sprite sheet + JSON, .glb, CSS)',
      'Servizio HTTP locale (npm run servizio), CLI (npx gpverse), SDK per i programmi, server MCP per Claude e altri assistenti',
      'Interfacce per qualsiasi software: tema con leggibilità verificata, 59 icone in 5 stili, pulsanti con 5 stati, campi, pannelli con 9-slice, controlli, 10 sfondi, kit completo; materiali piatto, morbido, vetro, metallo, fantasy, pixel',
      'Motore ibrido: modelli base scolpiti (.glb) + ricetta (colori e materiali per slot, proporzioni, animazioni; scheletri Mixamo riconosciuti)',
      'Stile "realistico": materiali PBR (pelle, tessuto, capelli, cuoio, metallo, vetro, legno, pietra…) con mappe normali procedurali e luce d\'ambiente',
      'Atelier: pagina Interfacce; sprite e .glb ora passano dal core come per i programmi esterni',
      'Acquisizione da webcam (scelta fotocamera, autoscatto, scatto a piena risoluzione), da foto (file, trascina, incolla) e da scansione (raddrizza, ritaglia il foglio, carta bianca)',
      'Digitalizzazione con rapporto dei passi: bilanciamento del bianco, rimozione dello sfondo uniforme, ritaglio, palette, lettura per bande, motivo della maglia, corporatura stimata',
      'Uscite: ricetta personaggio, ricetta oggetto/veicolo/creatura, sprite (originale, cartone, pixel art), texture senza cuciture, tema per interfacce con contrasto verificato',
      'Nuovo tipo "immagine" (sagoma o piastrella) fotografabile ed esportabile come gli altri',
      'Formato ricetta 2 (campi "formato", "sorgente", "riferimento") con migrazione automatica delle ricette V.0.1.0 e controllo dei valori',
      'Prossimi step: base grafica per interfacce, figura umana anatomica (corpo unico con scheletro), cavallo e drago rifiniti',
    ],
  },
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
export const SIGNATURE = Object.freeze({ brand: BRAND, name: NAME, version: VERSION, stato: STATO, by: 'GPverse — Paolo' });
if (typeof globalThis !== 'undefined') globalThis.__GPVERSE_ENGINE__ = SIGNATURE;
