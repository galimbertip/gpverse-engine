# GPverse Graphics Service (Asset Factory)

Servizio grafico **headless** per AI e programmi: riceve una descrizione e restituisce asset pronti
(file + metadati JSON + anteprima). Non è un'app da usare a mano. Versione: vedi `CHANGELOG.md`.

```
Claude / altre AI ──MCP──┐
programmi, script ──REST─┼──▶ service/ ──▶ Cloudflare Workers AI (FLUX.2 klein 4B, quota gratuita)
terminale ─────────CLI───┘          └──▶ output/<id>/ sprite_sheet.png · sprite_sheet.json · anteprima.png/.gif · riferimento.png · ritratto.png
```

## Configurazione
```bash
pip install -r requirements.txt          # facoltativo: pip install "rembg[cpu]" per lo scontorno AI
```
Credenziali (mai nel repository): variabili d'ambiente `CF_ACCOUNT_ID` e `CF_API_TOKEN` impostate dall'hosting
come segreti, oppure in locale il file personale `~/.config/gpverse/cloudflare.env` (permessi 600), fuori dal progetto.
Prova minima con una sola immagine: `prova/LEGGIMI.md`.
```
```
**Costo zero**: l'account Cloudflare deve restare sul piano **Workers Free**. Il servizio stima i neuroni prima di
ogni lavoro, non supera 9.000 al giorno (la quota gratuita è 10.000, azzerata alle 00:00 UTC) e, se Cloudflare
segnala quota finita o piano a pagamento, si ferma con un messaggio (per la quota: 20 minuti, poi riprova). Non esiste ripiego su fornitori a pagamento.

## Uso
**MCP** (Claude Code / Claude Desktop) — `.mcp.json` nel progetto che usa il servizio:
```json
{ "mcpServers": { "gpverse-graphics": { "command": "python", "args": ["-m", "mcp_server.server"], "cwd": "/percorso/gpverse-engine" } } }
```
Tool: `generate_character`, `generate_background`, `generate_object`, `generate_creature`, `generate_logo`, `generate_illustration`, `generate_portraits`, `generate_ui_kit`, `generate_icon`, `quota_status`, `service_info`. Server remoto: `python -m mcp_server.server --http --porta 8765` (endpoint `/mcp`).

**Collegare un progetto al servizio online** (Claude Code):
1. una volta sola: `python3 client/salva_chiave.py` chiede la chiave senza mostrarla e la salva in `~/.config/gpverse/chiave` (permessi 600);
2. nel progetto, `.mcp.json`:
```json
{ "mcpServers": { "gpverse-graphics": { "type": "http", "url": "https://gpverse-graphics.onrender.com/mcp",
  "headersHelper": "python3 /percorso/gpverse-engine/client/intestazione.py", "timeout": 600000 } } }
```
3. dopo ogni generazione: `python3 client/scarica.py <id> <cartella>` salva i file nel progetto.

**Collegare le proprie app**: vedi [COLLEGARE_LE_APP.md](COLLEGARE_LE_APP.md).

**REST**: `uvicorn api.main:app --port 8000` → OpenAPI su `/docs`, pagina di prova minima su `/debug`.
```bash
curl -X POST localhost:8000/v1/generate_character -H 'Content-Type: application/json' \
  -d '{"descrizione":"calciatore alto e magro, pelle olivastra, capelli ricci neri, barba, maglia a strisce bianconere numero 10","angolazioni":4,"fotogrammi":4}'
```
**CLI**: `python -m service.cli personaggio "…descrizione…" --angolazioni 4 --fotogrammi 4 --stile cartoon` · `python -m service.cli quota`

### generate_character
| parametro | valori |
|---|---|
| `descrizione` | testo libero, italiano o inglese |
| `stile` | `cartoon` · `semirealistico` · `pixel` · `anime` · `fumetto` · `dipinto` · `chibi` · testo libero |
| `angolazioni` | 1 · 2 · 4 · 8 (le viste destre sono specchiate dalle sinistre) |
| `fotogrammi` | 1–8 |
| `qualita` | `normale` · `alta` (azioni guidate: una posa per disegno, circa 110 neuroni a fotogramma) |
| `animazione` | `fermo` · `camminata` · `corsa` · `salto` · `attacco` · `magia` · `colpito` · `sconfitta` · `tiro` · `esultanza` |
| `personaggio` | il file `riferimento` di un personaggio già generato: nuova animazione, stessa persona, costo minore |
| `solo_vista` | `lato` · `fronte`: solo quella vista, al posto di `angolazioni` |
| `palette`, `seed`, `riferimento_stile`, `cella` | coerenza tra asset: stessi valori = stessa famiglia grafica |

Costo: stima dal listino Cloudflare (104,20 neuroni per megapixel, minimo 1 megapixel per immagine; 21,48 per megapixel di riferimento).

### generate_creature
Animali a quattro zampe e creature con le ali (drago, grifone, cavallo alato) come foglio sprite animato.

| Parametro | Valori |
|---|---|
| `descrizione` | un animale: `cane marrone con muso bianco e collare rosso` |
| `animazione` | `fermo` (respira), `camminata`, `corsa` (galoppo di lato, trotto di fronte e di spalle), `volo` (solo con le ali) |
| `ali`, `colore_ali` | si capiscono dalla descrizione (`drago rosso con ali arancioni`) o si indicano a mano |
| `angolazioni` | 2 (sinistra/destra) o 4 (fronte/sinistra/destra/retro; non con le ali) |
| `fotogrammi` | 4 o 8 |
| `stile`, `palette`, `seed`, `riferimento_stile`, `cella` | come per i personaggi |

Nel JSON `animazione.pixel_per_ciclo` dice di quanto far avanzare l'animale a ogni ciclo, così le zampe non pattinano.
`python -m service.cli creatura "cane marrone con collare rosso" --animazione corsa`

### generate_illustration
Illustrazione completa: copertina, schermata di apertura, scena di una storia. Il titolo è composto con caratteri veri.

| Parametro | Valori |
|---|---|
| `descrizione` | chi c'è, cosa fa, dove, che luce |
| `soggetti` | fino a 3 personaggi già generati, da ritrovare nella scena (percorso, URL https o data URL) |
| `immagine` | illustrazione già fatta: aggiunge solo il titolo, costa zero |
| `titolo`, `sottotitolo`, `posizione_titolo` | testo esatto; `auto` · `alto` · `centro` · `basso` |
| `formato` | `orizzontale` · `verticale` · `quadrato` · `copertina` · `panoramica`: stesso costo |
| `inquadratura` | `auto` · `ravvicinata` · `media` · `ampia` |
| `varianti` | da 1 a 4 |
| `carattere`, `effetto`, `stile`, `palette`, `seed`, `riferimento_stile` | come per i loghi |

`python -m service.cli illustrazione "un calciatore esulta sotto la curva di notte" --titolo "Notte allo stadio"`

### generate_portraits
La stessa persona inventata a una o più età: foto profilo per giochi e app. Una tavola per persona, circa 105 neuroni, il doppio se va rifatta.

| Parametro | Valori |
|---|---|
| `sesso` | `uomo` · `donna` |
| `eta` | da una a quattro, crescenti; di partenza 8, 18, 42, 72 |
| `origine` | facoltativa: `africana`, `asia_orientale`, `asia_meridionale`, `mediorientale`, `mediterranea`, `nordica`, `latinoamericana` |
| `carnagione`, `capelli`, `taglio`, `occhi`, `viso`, `naso`, `segni` | elenchi chiusi, vedi `/docs`: niente testo libero, quindi niente traduzioni |
| `stile` | `fotografico` · `semirealistico` · `cartoon` |
| `lato` | da 64 a 512 pixel |
| `rifai` | `false`: mai più di un disegno |

Nel JSON `spalle` dice da che altezza disegnare sopra una maglia.

### generate_logo
Logo completo: PNG e SVG, versioni bianca e nera, icona per app. Il nome è composto con caratteri veri, mai disegnato dal modello.

| Parametro | Valori |
|---|---|
| `nome`, `motto` | testo esatto da scrivere |
| `simbolo` | cosa disegnare: `testa di leone dorata`. Senza simbolo il logo è di sola scritta e costa zero |
| `immagine_simbolo` | simbolo già pronto (percorso, URL https o data URL): costa zero |
| `contesto` | `squadra di calcio`, `gioco fantasy`: guida carattere e disposizione |
| `disposizione`, `forma` | `auto` · `verticale` · `orizzontale` · `stemma` (`scudo` o `cerchio`) · `scritta` |
| `carattere` | `auto` · `gioioso` · `sportivo` · `arcade` · `moderno` · `fantasy` · `pixel` · `morbido` · `elegante` |
| `effetto` | `auto` · `rilievo` · `piatto` |
| `stile`, `palette`, `seed`, `riferimento_stile` | come per gli oggetti; il primo colore è il principale |

`python -m service.cli logo "Leoni FC" --simbolo "testa di leone dorata" --contesto "squadra di calcio"`

### generate_object
| parametro | valori |
|---|---|
| `descrizione` | un solo oggetto: `pallone da calcio bianco e nero`, `porta da calcio con la rete` |
| `vista` | `frontale` · `tre_quarti` · `laterale` · `dall_alto` |
| `formato` | `auto` · `quadrato` (512×512) · `largo` · `alto` (costano il doppio) |
| `rotazione` | 1 fermo · 8 · 12 · 16 fotogrammi di un giro completo (senza neuroni in più) |
| `varianti`, `lato` | 1–4 versioni · lato più lungo dello sprite, 32–512 pixel |

`python -m service.cli oggetto "pallone da calcio bianco e nero" --rotazione 12`

## Test
```bash
python -m pytest -q tests/test_offline.py          # catena, quota, errori Cloudflare, MCP, REST (senza rete)
python -m pytest -q -s tests/test_accettazione.py  # il calciatore con il modello vero
```

---
GPverse — Paolo

## Online su Render (gratis)
Il file `render.yaml` descrive il servizio: piano free, nessuna carta, branch `graphics-service`.
Un solo indirizzo offre `/debug` (pagina di prova), `/docs` (OpenAPI), `/v1/...` (REST) e `/mcp` (MCP Streamable HTTP).

- **Contatore dei neuroni**: per non ripartire da zero a ogni riavvio il servizio legge il consumo da Cloudflare. Serve il permesso
  `Account → Account Analytics → Read` sulla chiave `CF_API_TOKEN`, oppure una seconda chiave con quel solo permesso in `CF_API_TOKEN_CONSUMO`.
  `/v1/quota` dice in `conteggio` se il numero è completo;
- **Segreti** (mai nel repository): `CF_ACCOUNT_ID` e `CF_API_TOKEN` si inseriscono nella dashboard di Render;
  `GPVERSE_CHIAVE` la genera Render a caso. Senza chiave la generazione resta spenta.
- **Chiave nelle richieste:** `Authorization: Bearer <chiave>` oppure `X-GPverse-Chiave: <chiave>`.
- **File:** il disco di Render è temporaneo, quindi i file tornano nella risposta (`dati_base64`, immagini MCP).
  Lo ZIP `/v1/lavori/{id}.zip` resta scaricabile solo finché il server è acceso.
- **Sospensione:** dopo 15 minuti senza richieste il server si spegne; la richiesta successiva aspetta circa un minuto.
- **RAM:** con lo scontorno a colore il picco misurato è di circa 135 MB (limite free 512 MB). Non installare rembg su Render.

MCP remoto per Claude Code (`.mcp.json` del progetto che usa il servizio; la chiave sta in una variabile d'ambiente, non nel file):
```json
{"mcpServers": {"gpverse-graphics": {"type": "http", "url": "https://<tuo-servizio>.onrender.com/mcp",
  "headers": {"Authorization": "Bearer ${GPVERSE_CHIAVE}"}}}}
```

## generate_background
| tipo | cosa restituisce |
|---|---|
| `parallasse` | `livello_0` (lontano, opaco) … `livello_N` (vicino, trasparente), ognuno ripetibile in orizzontale; nel JSON il `fattore_parallasse` e la `larghezza_ciclo` di ogni livello |
| `tile` | `texture.png` quadrata, ripetibile in tutte le direzioni (`vista`: `laterale` o `dall_alto`); anteprima 3×3 |
| `scena` | `scena.png`, un'unica immagine |

Uso dei livelli: disegnali in ordine, sposta ciascuno di `spostamento_camera × fattore_parallasse` e ripetilo ogni `larghezza_ciclo` pixel.

## generate_ui_kit e generate_icon (zero neuroni)
Procedurali (SVG/CSS): non chiamano Cloudflare e funzionano anche a quota finita.

| parametro | valori |
|---|---|
| `descrizione` | es. `gioco di calcio allegro`, `app gestionale blu`: temi e colori si ricavano dalle parole riconosciute; il JSON dice quali |
| `stile` | gli stessi preset dei personaggi; un testo libero non riconosciuto usa `cartoon` e lo segnala |
| `palette` | colori `#rrggbb`: ha la precedenza sulla descrizione |
| `modo` | `auto` · `chiaro` · `scuro` |
| `icone` | solo le icone indicate; vuoto = tutte |

- **Web:** `kit.css` + `icone.svg` (da incollare una volta nel `<body>`), `class="gp"` sul contenitore; `kit.html` mostra tutto.
- **Giochi:** `svg/` e `png/` (@2x), senza testo. In `kit.json` `nove_fette` = margini sinistra, alto, destra, basso da tenere fissi quando si allunga il pezzo.
- **Icona singola:** `generate_icon(nome, stile, colore, colore_linea, lato)`; nomi su `/v1/icone`. Un nome sconosciuto dà errore con l'elenco.

```bash
python -m service.cli kit "gioco di calcio allegro" --stile cartoon
python -m service.cli icona cuore --stile pixel
```
