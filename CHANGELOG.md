# Storia delle versioni — GPverse Engine

Schema: **V.major.minor.patch**
- **major**: cambi che stravolgono il motore o le ricette (V.1.0.0 = prima versione completa)
- **minor**: nuove famiglie di grafiche, nuove funzioni
- **patch**: correzioni e ritocchi

La stessa storia si vede nell'Atelier e nella Vetrina (badge della versione) ed è definita in `src/version.js`.
A ogni rilascio aggiorna **entrambi**.

---

## V.0.1.0 — Prima versione: il motore che crea le grafiche · 2026-12-03
- **GPverse Atelier**: app per creare grafiche con cursori, descrizione a parole, colori presi da una foto, ricetta JSON e libreria personale
- **Forge**: modelli 3D parametrici con scheletro per personaggi umani, creature (lupo, cane, cavallo, orso, gatto, drago), veicoli, alberi, rocce, edifici, oggetti e terreni
- Personaggi: sesso, altezza, corporatura, muscoli, età, testa realistica/cartoon; volto dipinto con espressioni; 9 acconciature; barbe; 6 abiti (calcio con numero e motivi, casual, tuta, pilota, armatura, tunica)
- Animazioni procedurali: fermo, camminata, corsa, tiro, esultanza, salto, attacco, saluto, parata (creature e veicoli hanno le loro)
- **Fotografo sprite**: fogli PNG da 1 a 16 angolazioni, fotogrammi d'animazione, visuale da 0° a 90°, stili morbido / cartone / low-poly / pixel art con palette; dati JSON con celle, ancora dei piedi e fps
- Esportazione **.glb** con tutte le animazioni (Three.js, Godot, Blender, Unity)
- Cassetta degli attrezzi 2D/3D (Vetrina): rampe di colore, Pittore 2D, texture procedurali, ricolore e luce sulle grafiche Arena, particelle, post-processing, giorno/notte
