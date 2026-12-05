# Storia delle versioni — GPverse Engine

Schema: **V.major.minor.patch**
- **major**: cambi che stravolgono il motore o le ricette (V.1.0.0 = prima versione completa)
- **minor**: nuove famiglie di grafiche, nuove funzioni
- **patch**: correzioni e ritocchi

La stessa storia si vede nell'Atelier e nella Vetrina (badge della versione) ed è definita in `src/version.js`.
A ogni rilascio aggiorna **entrambi**.

---

## V.0.2.0 — in sviluppo (ramo `v0.2.0`) · piano in `docs/PIANO-V0.2.0.md`
### Step B — Core, servizio, interfacce, motore ibrido · 2026-12-05
- **Separazione core / Atelier**: `core/` è l'unica porta d'ingresso del motore (`generate(richiesta)`); l'Atelier lo usa come qualsiasi altro programma
- **Contratto v1** richiesta → risposta (`core/contract.js`, `docs/SERVIZIO.md`): ricetta JSON → PNG, SVG, sprite sheet + JSON, `.glb`, CSS; alias inglesi (`character`, `ui-button`, `ui-input`…); avvisi ed errori spiegati
- **Servizio locale HTTP** (`npm run servizio`), **CLI** (`npx gpverse`), **SDK** (`sdk/gpverse-client.js`), **server MCP** (`service/mcp.js`)
- **Interfacce**: tema con leggibilità AA verificata, 59 icone GPverse in 5 stili, pulsanti (4 varianti × 5 stati), campi (normale, focus, errore, disattivo), pannelli con dati 9-slice, interruttore, casella, cursore, barra, 10 sfondi, kit completo con atlante; materiali piatto · morbido · vetro · metallo · fantasy · pixel. Funziona anche in Node, senza browser
- **Motore ibrido**: modelli base `.glb` (`templates/manifest.json`) + ricetta: colori/materiali/texture per slot, altezza, corporatura (morph o ossa), animazioni del file o procedurali; riconoscimento degli scheletri Mixamo
- **Stile "realistico"**: materiali PBR con mappe normali procedurali e luce d'ambiente, applicabili a tutti i modelli (ricette V.0.1.0 comprese)
- Atelier: pagina **Interfacce**; fogli sprite e `.glb` generati tramite il core
- Correzione: il preset delle creature (es. "cavallo") ora prevale sui valori predefiniti quando la ricetta arriva dal servizio
- Test: `npm test` (10 test del core + 13 controlli end-to-end del servizio)

### Step A — Acquisizione dal mondo reale · 2026-12-05
- **Webcam**: scelta della fotocamera, autoscatto, scatto a piena risoluzione, messaggi chiari se manca il permesso o la pagina non è https/localhost
- **Da foto**: file, trascina e rilascia, incolla con Ctrl+V; rotazione EXIF delle foto da telefono applicata
- **Da scansione**: JPG/PNG dello scanner con raddrizzamento, ritaglio del foglio e carta riportata a bianco; TIFF e PDF rifiutati con spiegazione
- **Digitalizzazione** con rapporto dei passi e dei limiti: bilanciamento del bianco, sfondo uniforme rimosso, ritaglio, palette, bande, motivo della maglia, corporatura stimata
- **Uscite**: ricetta personaggio · ricetta oggetto/veicolo/creatura · sprite (originale, cartone, pixel art) · texture senza cuciture · tema per interfacce
- Nuovo tipo **immagine** (sagoma o piastrella) nella Forge
- **Formato ricetta 2** (`formato`, `sorgente`, `riferimento`), migrazione automatica delle ricette V.0.1.0, controllo dei valori con avvisi
- Test automatici: `test/acquisizione.html`

---

## V.0.1.0 — Prima versione: il motore che crea le grafiche · 2026-12-03
- **GPverse Atelier**: app per creare grafiche con cursori, descrizione a parole, colori presi da una foto, ricetta JSON e libreria personale
- **Forge**: modelli 3D parametrici con scheletro per personaggi umani, creature (lupo, cane, cavallo, orso, gatto, drago), veicoli, alberi, rocce, edifici, oggetti e terreni
- Personaggi: sesso, altezza, corporatura, muscoli, età, testa realistica/cartoon; volto dipinto con espressioni; 9 acconciature; barbe; 6 abiti (calcio con numero e motivi, casual, tuta, pilota, armatura, tunica)
- Animazioni procedurali: fermo, camminata, corsa, tiro, esultanza, salto, attacco, saluto, parata (creature e veicoli hanno le loro)
- **Fotografo sprite**: fogli PNG da 1 a 16 angolazioni, fotogrammi d'animazione, visuale da 0° a 90°, stili morbido / cartone / low-poly / pixel art con palette; dati JSON con celle, ancora dei piedi e fps
- Esportazione **.glb** con tutte le animazioni (Three.js, Godot, Blender, Unity)
- Cassetta degli attrezzi 2D/3D (Vetrina): rampe di colore, Pittore 2D, texture procedurali, ricolore e luce sulle grafiche Arena, particelle, post-processing, giorno/notte
