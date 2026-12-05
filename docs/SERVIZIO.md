# GPverse Engine come servizio

GPverse Engine è il **fornitore unico di grafica** dei programmi e dei giochi GPverse. Quando un progetto ha bisogno di un pulsante, un'icona, uno sfondo, un personaggio o un oggetto, **non lo disegna nel proprio codice**: lo chiede al motore con una **ricetta JSON** e riceve i file pronti.

```
            ┌──────────── GPverse Engine ────────────┐
 Atelier ──▶│  core/gpverse.js   generate(richiesta)  │──▶ PNG · SVG · sprite sheet + JSON · .glb · CSS
 servizio ─▶│  core/contract.js  contratto e controlli │
 CLI ──────▶│  core/ui/          interfacce (SVG puro)│
 SDK ──────▶│  core/hybrid.js    modelli base .glb     │
 MCP ──────▶│  src/forge/        modelli procedurali   │
            └─────────────────────────────────────────┘
```

| Parte | Cartella | Cosa fa |
|---|---|---|
| **Core** | `core/` | la porta d'ingresso: contratto, generatori UI, motore ibrido, materiali PBR |
| Motore interno | `src/` | modelli procedurali, fotografo sprite, acquisizione, strumenti 2D/3D (invariato dalla V.0.1.0) |
| Interfaccia | `atelier/` | solo interfaccia: usa `core/` come qualsiasi altro programma |
| Servizio | `service/` | server HTTP locale, CLI, server MCP, renderer senza finestra |
| SDK | `sdk/gpverse-client.js` | client per i tuoi programmi (browser o Node) |

## Avvio

Serve **Node 18 o più recente** e un browser **Chrome, Chromium o Edge** installato (il servizio lo usa in modo invisibile per disegnare con WebGL, quindi i risultati sono identici a quelli dell'Atelier).

```bash
cd gpverse-engine
npm install                    # installa playwright-core (piccolo, senza browser)
npm run servizio               # → http://127.0.0.1:7777
```
- Linux Mint: va bene `chromium` o `google-chrome`. Se non ne trova uno: `npx playwright install chromium`, oppure indica il percorso con `GPVERSE_CHROME=/percorso/chrome npm run servizio`.
- Windows 11: usa Edge, che è già installato.
- `GPVERSE_PORTA=8080` cambia la porta; `GPVERSE_GPU=1` usa la scheda video invece di SwiftShader (più veloce).
- Il servizio ascolta solo su `127.0.0.1` (il tuo computer). Per renderlo raggiungibile da altri dispositivi (es. via Tailscale) avvialo con `GPVERSE_HOST=0.0.0.0`.

## Contratto (versione 1)

**Richiesta** → `POST /v1/genera`
```json
{
  "gpverse": 1,
  "id": "facoltativo",
  "ricetta": { "tipo": "ui-pulsante", "testo": "Salva", "icona": "salva", "materiale": "vetro", "primario": "#2bb3a0" },
  "uscite": [ { "formato": "png" }, { "formato": "svg" }, { "formato": "css" } ]
}
```
**Risposta**
```json
{
  "gpverse": 1, "id": "facoltativo", "ok": true, "motore": "V.0.2.0", "ms": 38,
  "ricetta": { "…": "ricetta completa e normalizzata" },
  "avvisi": [], "errori": [],
  "file": [
    { "nome": "pulsante_primario_normale.png", "formato": "png", "mime": "image/png", "base64": "…", "byte": 13359, "w": 504, "h": 256,
      "meta": { "componente": "pulsante", "stato": "normale", "nineSlice": { "sinistra": 96, "destra": 96, "alto": 96, "basso": 96 } } },
    { "nome": "tema.css", "formato": "css", "mime": "text/css", "testo": ":root { --gp-primario: #2bb3a0; … }" }
  ]
}
```
- I file binari (PNG, `.glb`) arrivano in `base64`, quelli di testo (SVG, CSS, JSON) in `testo`.
- `POST /v1/genera?file=NOME` restituisce direttamente un file (utile per `<img src>` o per scaricare).
- Le ricette della V.0.1.0 vanno bene così come sono.
- Valori fuori scala vengono corretti e segnalati in `avvisi`. I tipi sconosciuti restituiscono un errore che elenca quelli disponibili.

### Tipi e uscite
| `tipo` (alias inglesi accettati) | uscite |
|---|---|
| `umano` (`character`), `creatura` (`creature`), `veicolo` (`vehicle`), `albero` (`tree`), `roccia` (`rock`), `edificio` (`building`), `oggetto` (`prop`), `terreno` (`terrain`), `immagine` | `png`, `spritesheet`, `glb`, `json` |
| `ui-tema`, `ui-pulsante` (`ui-button`), `ui-campo` (`ui-input`), `ui-pannello` (`ui-panel`), `ui-icona` (`ui-icon`), `ui-sfondo` (`ui-background`), `ui-controlli`, `ui-kit` | `svg`, `png`, `css`, `json` |
| `acquisizione` (immagine in dataURL → ricetta o asset) | `json`, `png` |

Opzioni delle uscite 3D: `stile` (`cartone`, `morbido`, `lowpoly`, `realistico`, `pixel`), `dimensione`, `angolo`, `visuale` (0–90°), `animazione` (o `tutte`), `angoli` (1–16), `fotogrammi`, `cella`, `pixel`, `palette`, `ombra`.

`GET /v1/tipi` elenca le famiglie, `GET /v1/schema/:tipo` i parametri di ciascuna (tipo, minimo, massimo, valori ammessi, predefinito), `GET /v1/modelli-base` i modelli del motore ibrido.

## CLI
```bash
npx gpverse tipi
npx gpverse schema ui-campo
npx gpverse genera '{"tipo":"ui-kit","materiale":"fantasy","primario":"#7a2a9a"}' --uscite svg,png,css --cartella ./asset
npx gpverse genera bomber.json --uscite spritesheet,glb --stile cartone --angoli 8 --animazione corsa
npx gpverse acquisisci maglia.jpg --bersaglio personaggio
npx gpverse acquisisci schizzo.png --modo scansione --bersaglio sprite --stile cartone
```
Le interfacce (SVG/CSS) si generano in Node, senza aprire nessun browser. PNG, sprite e `.glb` usano il renderer invisibile.

## SDK (nei tuoi programmi)
```js
import { GPverse } from './gpverse-client.js';
const gp = new GPverse('http://127.0.0.1:7777');
const res = await gp.genera({ tipo: 'ui-icona', nomi: 'pennello,gomma,secchiello,contagocce', stile: 'duotono' }, ['svg']);
document.querySelector('#toolbar').innerHTML = res.file.map(f => f.testo).join('');

// in un'app web senza servizio: stesso codice, motore incorporato
import * as THREE from 'three';
const locale = await GPverse.locale(THREE);
```
In Node: `await gp.salva(res, './asset')` scrive i file su disco.

## MCP (Claude e altri assistenti)
Quando sviluppiamo un altro progetto con Claude Code, il motore si collega come strumento: invece di "disegnare" grafica nel codice, Claude chiede l'asset a GPverse Engine. Nel progetto che usa il motore crea `.mcp.json`:
```json
{ "mcpServers": { "gpverse": { "command": "node", "args": ["/home/paolo/gpverse-engine/service/mcp.js"], "env": { "GPVERSE_CARTELLA": "./asset" } } } }
```
Strumenti esposti: `gpverse_tipi`, `gpverse_schema`, `gpverse_genera` (salva i file nella cartella del progetto e mostra un'anteprima PNG).

## Modelli base (motore ibrido)
Un modello scolpito `.glb` si aggiunge in `templates/` e si descrive in `templates/manifest.json`:
```json
{ "id": "atleta-uomo", "nome": "Atleta uomo", "tipo": "umano", "file": "templates/atleta-uomo.glb", "altezzaBase": 1.82,
  "licenza": "CC0", "autore": "…",
  "slot": { "maglia": ["Shirt"], "pantaloni": ["Shorts"], "pelle": ["Body"], "capelli": ["Hair"], "scarpe": ["Shoes"] },
  "morph": { "corporatura": "Fat", "muscoli": "Muscle" } }
```
Ricetta: `{ "tipo": "umano", "base": { "template": "atleta-uomo" }, "colore1": "#c8202a", "pelle": "#c08a62", "materiali": { "maglia": { "preset": "tessuto", "texture": "data:image/webp;base64,…" } } }`

- **Slot**: parti del nome di mesh o materiale; se mancano valgono quelle standard (`skin/pelle`, `hair/capelli`, `shirt/maglia`, …).
- **Ossa**: gli scheletri Mixamo / Unity Humanoid (`Hips`, `LeftUpLeg`…) si riconoscono da soli. Per altri, `"ossa": { "bacino": "pelvis", … }`.
- **Animazioni**: se il `.glb` contiene animazioni, si usano quelle (per nome: `corsa`, `tiro`…). Le animazioni procedurali GPverse funzionano sugli scheletri con la convenzione GPverse. Su Mixamo sono sperimentali.
- **Fonti consigliate** (controlla sempre la licenza del singolo file prima di metterlo nel repo): MakeHuman/MPFB per Blender (i modelli esportati sono CC0), pacchetti CC0 di Quaternius e Kenney, sculture tue in Blender.
- Il modello `gpverse-umano-base` incluso è solo **dimostrativo**: è generato dal motore e serve a collaudare la catena.

## Limiti attuali
- PNG, sprite e `.glb` richiedono un browser installato (usato in modo invisibile). Le interfacce SVG/CSS no.
- Le richieste al renderer passano una alla volta. La prima dopo l'avvio impiega qualche secondo.
- La resa "realistico" migliora materiali e luci, ma la forma dei modelli procedurali resta quella della V.0.1.0 finché non arriva lo step C del piano (corpo anatomico continuo). Il salto di forma immediato si ottiene con un modello base scolpito.

## Test
```bash
npm test     # core in Node (10 test) + servizio end-to-end (13 controlli: UI, PNG, sprite, glb, ibrido, acquisizione, MCP)
```
Test del browser: `http://127.0.0.1:7777/test/acquisizione.html` (22 controlli).
