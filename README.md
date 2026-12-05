# GPverse Engine

Il motore grafico dei giochi **GPverse**. Non disegna "a mano": parte da una **ricetta** (cosa vuoi e com'è fatto), costruisce un **modello 3D con scheletro e animazioni**, e da lì ricava:

- **sprite 2D**: fogli PNG fotografati da 1 a 16 angolazioni, con tutti i fotogrammi dell'animazione, negli stili *morbido*, *cartone*, *low-poly* o *pixel art*, più un JSON con i dati per il gioco;
- **modelli 3D .glb** animati, per i giochi in 3D.

Versione attuale: vedi `src/version.js` (schema **V.major.minor.patch**), storia in `CHANGELOG.md`.

## Usarlo

Apri **GPverse Atelier** → `https://galimbertip.github.io/gpverse-engine/atelier/`

1. scegli cosa creare (Personaggio, Creatura, Veicolo, Albero, Roccia, Edificio, Oggetto, Terreno);
2. regola i cursori, **oppure** descrivilo a parole (*"calciatore alto, pelle olivastra, capelli ricci neri, maglia a strisce bianconere numero 10"*), **oppure** prendi i colori da una foto;
3. guarda il risultato in 3D con le animazioni;
4. **Crea foglio sprite** → scarica PNG + JSON, oppure **Scarica .glb**.

Le ricette sono JSON: si possono copiare, incollare, salvare nella libreria. Claude può scriverle in chat e tu le carichi nell'Atelier.

### Esempio di ricetta
```json
{ "tipo": "umano", "sesso": "uomo", "altezza": 1.9, "corporatura": 0.15, "pelle": "#c08a62",
  "capelli": "ricci", "coloreCapelli": "#141414", "barba": "corta",
  "abito": "calcio", "colore1": "#f4f4f4", "colore2": "#141414", "motivo": "strisce", "numero": 10 }
```

## Come servizio per altri programmi (V.0.2.0, ramo `v0.2.0`)
```bash
npm install && npm run servizio          # API su http://127.0.0.1:7777
npx gpverse genera '{"tipo":"ui-pulsante","testo":"Salva","icona":"salva"}' --uscite png,svg,css
```
Contratto, CLI, SDK, MCP e modelli base: **`docs/SERVIZIO.md`**. Interfacce nell'Atelier: `atelier/interfaccia.html`.

## Acquisizione dal mondo reale (V.0.2.0, ramo `v0.2.0`)
Nell'Atelier: **📷 Acquisisci** → *Webcam*, *Da foto* o *Da scansione* → scegli cosa ricavarne → **Digitalizza** → **Usa nell'Atelier** (o scarica PNG/JSON).
Il pannello mostra ogni passo fatto e i limiti. Tutto avviene nel browser, nessuna immagine viene inviata.

### Provare in locale (serve per la webcam: https o localhost)
```bash
git clone https://github.com/galimbertip/gpverse-engine && cd gpverse-engine
git checkout v0.2.0
python3 -m http.server 8000
```
- test automatici: http://localhost:8000/test/acquisizione.html (tutte le righe devono essere verdi)
- app: http://localhost:8000/atelier/

## Dal codice di un gioco
```js
import * as THREE from 'three';
import { forge } from 'https://galimbertip.github.io/gpverse-engine/src/forge/index.js';
const F = forge(THREE);
const bomber = F.build({ tipo: 'umano', capelli: 'ricci', numero: 9 }, 'cartone');
scene.add(bomber.root);
// ogni fotogramma:
bomber.pose('corsa', (tempo / 0.66) % 1);
```
Serve un *import map* con `three` e `three/addons/` (vedi `atelier/index.html`).

## Struttura
| cartella | cosa c'è |
|---|---|
| `core/` | **porta d'ingresso del motore**: contratto, interfacce (SVG), motore ibrido, materiali PBR |
| `service/`, `sdk/` | servizio HTTP, CLI, MCP, client per i programmi |
| `templates/` | modelli base `.glb` del motore ibrido |
| `atelier/` | l'app GPverse Atelier (solo interfaccia) |
| `src/forge/` | i modelli parametrici (umano, creatura, veicolo, ambienti), animazioni, fotografo sprite, export .glb, descrizione a parole |
| `src/` | cassetta degli attrezzi: colori e rampe, Pittore 2D, texture procedurali, strumenti per immagini Arena, particelle, post-processing, 3D leggero |
| `showcase/` | vetrina degli strumenti (con una scena di Ombra & Corona) |
| `lib/` | Three.js r187 (MIT) e i suoi addon |

---
GPverse — Paolo
