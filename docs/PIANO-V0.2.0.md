# GPverse Engine — piano tecnico V.0.2.0

Ramo di lavoro: `v0.2.0`. Su `main` (e su GitHub Pages) resta la V.0.1.0 finché la V.0.2.0 non è completa e approvata.

## 1. Com'è fatto oggi il repo (V.0.1.0)

| Parte | File | Ruolo |
|---|---|---|
| App | `atelier/` | interfaccia: tipi, cursori, descrizione, libreria, fotografo sprite, export .glb |
| Forge | `src/forge/index.js` | registro `MODELS` (tipo → schema + costruttore + animazioni), `build()`, `exportGLB()`, `fromText()` |
| Modelli | `src/forge/human.js`, `creature.js`, `vehicle.js`, `props.js` | modelli parametrici fatti di pezzi (solidi di rotazione, sfere) agganciati a giunti |
| Resa | `src/forge/style.js`, `bake.js` | stili (cartone, morbido, low-poly, pixel), contorni, fotografo sprite |
| Attrezzi | `src/*.js` | colori, Pittore 2D, texture, particelle, post-processing, 3D leggero |

**Punti di aggancio usati per la V.0.2.0, senza rompere nulla:**
- ogni nuova famiglia si aggiunge come voce di `MODELS` (lo fa già `immagine`);
- ogni ricetta passa da `migrate()`: le ricette V.0.1.0 si aprono identiche;
- l'Atelier costruisce i cursori dallo schema, quindi le nuove famiglie hanno subito il loro pannello.

## 2. Formato ricetta 2

```jsonc
{
  "formato": 2,                 // nuovo; assente = formato 1 (V.0.1.0) → migrato in automatico
  "tipo": "umano",              // + "immagine" (V.0.2.0), poi "ui"
  "seed": 1,
  "...": "parametri della famiglia (invariati)",
  "sorgente":   { "modo": "webcam|foto|scansione|descrizione|manuale", "quando": "ISO", "nomeFile": "…", "dimensioni": { "w": 0, "h": 0 } },
  "riferimento":{ "palette": [{ "colore": "#…", "peso": 0.3 }], "bande": { "alto": "#…", "centro": "#…", "basso": "#…" },
                  "proporzioni": { "larghezza": 0.4, "altezza": 1 }, "sfondo": "rimosso|tenuto", "passi": ["…"] }
}
```
- `validate(ricetta, schema)` riporta i valori fuori scala nei limiti e spiega cosa ha corretto.
- Nuovo tipo di campo `immagine` (dataURL webp, lato massimo 512 px): l'immagine viaggia dentro la ricetta.

## 3. Step

### Step A — Acquisizione e digitalizzazione ✅ (fatto in questo ramo)
- `src/acquire/capture.js`: webcam (permessi e messaggi d'errore in italiano, scelta della fotocamera, scatto a piena risoluzione con ImageCapture, autoscatto, specchio), foto (file, trascina, incolla), scansione (JPG/PNG dello scanner; TIFF e PDF rifiutati con spiegazione) con correzione da documento: raddrizza, ritaglia il foglio, rende bianca la carta.
- `src/acquire/digitize.js`: bilanciamento del bianco, rimozione dello sfondo uniforme, ritaglio, palette, lettura per bande, motivo della maglia, corporatura stimata. Uscite: ricetta personaggio, ricetta oggetto/veicolo/creatura, sprite (originale, cartone o pixel art), texture senza cuciture, tema per interfacce.
- `src/forge/image-card.js`: tipo `immagine` (sagoma o piastrella), fotografabile e esportabile come gli altri.
- Atelier: pannello "Acquisisci" con rapporto dei passi e dei limiti.
- Test: `test/acquisizione.html`, 22 controlli automatici.

### Step B — Core, servizio, interfacce, ibrido ✅ (fatto in questo ramo)
Architettura e contratto in `docs/SERVIZIO.md`. Riassunto delle scelte:
- **Un solo motore, tante porte**: `core/gpverse.js` espone `generate(richiesta)`. L'Atelier, il servizio HTTP, la CLI, l'SDK e il server MCP usano tutti quella funzione, quindi danno gli stessi risultati.
- **Node quando basta, browser invisibile quando serve**: le interfacce (SVG/CSS/JSON) si generano in Node puro. PNG, sprite e `.glb` passano a un Chrome/Edge invisibile che carica lo stesso core, così niente codice duplicato e nessuna differenza fra Atelier e servizio.
- **Ibrido**: `ricetta.base` sceglie un modello `.glb` scolpito; il resto della ricetta lo personalizza. Senza `base` il modello resta procedurale come nella V.0.1.0.

### Step B (dettaglio originale) — Base grafica per interfacce (UI)
- `src/ui/tokens.js`: tema (colori, raggi, ombre, tipografia, spaziature), dalla palette o dal tema digitalizzato, con controllo del contrasto (WCAG AA).
- `src/ui/widgets.js`: generatori parametrici per pannello, pulsante (normale, sopra, premuto, disattivo), campo di testo, interruttore, cursore, casella, scheda, barra di avanzamento, finestra.
- `src/ui/icons.js`: set di icone vettoriali generate da ricetta (tratto, riempimento, angoli): almeno 40 icone di base (casa, impostazioni, gioca, pausa, salva, cerca, utente, cuore, stella, moneta, spada, scudo…).
- `src/ui/backgrounds.js`: sfondi (gradiente, rumore, motivo, scena procedurale) in qualsiasi risoluzione.
- Esportazioni: **PNG + 9-slice JSON** (per i giochi), **SVG**, **variabili CSS + componenti web** `<gp-button>`, `<gp-panel>` (per i programmi), atlante unico con mappa JSON.
- Ricetta: `tipo: "ui"`, con `famiglia: tema | pulsante | pannello | campo | icona | sfondo | kit`.
- Atelier: famiglia "Interfaccia" con anteprima di una schermata d'esempio.

### Piano di upgrade grafico (senza rompere le ricette V.0.1.0)
1. **Subito, con l'ibrido**: un modello base scolpito con scheletro (MakeHuman/MPFB CC0, Blender) in `templates/` dà il salto di forma su volto, mani, giunture e pieghe. Le ricette esistenti lo usano aggiungendo solo `"base": { "template": "…" }`.
2. **Materiali e luci**: stile "realistico" già attivo (PBR, mappe normali, luce d'ambiente). Prossimi passi: occlusione d'ambiente cotta, ombre di contatto morbide nel fotografo, texture acquisite sugli slot (maglia vera dalla foto).
3. **Forma procedurale** (step C qui sotto): il corpo unico continuo con scheletro sostituisce i pezzi; stessi parametri di ricetta, quindi le ricette V.0.1.0 producono la versione migliorata dello stesso personaggio. Per chi vuole il vecchio aspetto, `"qualita": "v1"` lo conserva.
4. **Interfacce**: aggiungere l'atlante unico con impacchettamento, i componenti web `<gp-button>` e l'esportazione del tema per Godot.
5. **Garanzie**: test con immagini di riferimento ("golden") per ogni famiglia e stile, così ogni miglioramento è misurato e nessuna regressione passa inosservata.

### Step C — Figura umana anatomica
Obiettivo: niente più "pezzi sovrapposti", ma un corpo unico, continuo e articolato.
- **Mesh unica a sezioni** (`src/forge/anatomy/body.js`): il corpo come superficie continua generata da anelli lungo le ossa, con profili muscolari per gruppo (deltoide, pettorali, bicipite, quadricipite, polpaccio, glutei) e giunture raccordate.
- **Scheletro vero** (`THREE.Skeleton` + `SkinnedMesh`): circa 22 ossa con pesi distribuiti in modo morbido; l'export .glb diventa skinned, standard per Godot, Blender e Unity.
- **Testa scolpita** con morph target: struttura ossea (zigomi, mascella, arcate), naso, labbra, palpebre; espressioni come blendshape.
- **Abiti come gusci** ricavati dalla stessa superficie (maglia, pantaloncini, calzettoni con spessore reale), texture di stoffa e numeri.
- **Capelli a ciocche** (cards) invece delle calotte.
- **Materiali PBR**: pelle con sheen e finta sottosuperficie, mappe normali procedurali (pori, cuciture, pieghe).
- **Animazioni dati** (JSON a fotogrammi chiave) + IK dei piedi, al posto di quelle scritte nel codice.
- **Cavallo**: scheletro equino vero (stinco, nodello, zoccolo), proporzioni da riferimento, criniera e coda a ciocche. **Drago**: ali con catena di ossa e membrana che si piega e batte.
- **Qualità controllata**: immagini di riferimento ("golden") in `test/golden/` e confronto automatico a ogni modifica.

Nota onesta: il livello di un FIFA si raggiunge con scansioni 3D di persone vere e un team di artisti. Qui l'obiettivo realistico è uno stile **stilizzato-realistico** curato (proporzioni corrette, superfici morbide, materiali credibili), coerente in tutti i giochi.

### Step D — Acquisizione avanzata
- Lettura della posa e delle proporzioni dalla foto (rilevamento dei punti del corpo con un modello locale, nessun invio a server): spalle, gambe e altezza relativa. Con un foglio A4 nell'inquadratura, anche l'altezza reale.
- Procedura guidata fronte/fianco per personaggi e oggetti.
- Proiezione della foto della maglia vera sulla texture della divisa.
- PDF dello scanner con pdf.js; correzione prospettica con i 4 angoli trascinabili.

### Step E — Rilascio V.0.2.0
- `src/version.js` e `CHANGELOG.md` aggiornati (storia visibile nell'app e nel codice).
- Tutti i test verdi: `test/acquisizione.html`, `test/ui.html`, `test/anatomia.html`.
- Merge di `v0.2.0` su `main` **dopo la tua approvazione**, poi GitHub Pages si aggiorna da solo.
