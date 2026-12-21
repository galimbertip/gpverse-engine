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
cp .env.example .env                     # inserisci CF_ACCOUNT_ID e CF_API_TOKEN (token con solo il permesso "Workers AI")
```
**Costo zero**: l'account Cloudflare deve restare sul piano **Workers Free**. Il servizio stima i neuroni prima di
ogni lavoro, non supera 9.000 al giorno (la quota gratuita è 10.000, azzerata alle 00:00 UTC) e, se Cloudflare
segnala quota finita o piano a pagamento, si ferma con un messaggio. Non esiste ripiego su fornitori a pagamento.

## Uso
**MCP** (Claude Code / Claude Desktop) — `.mcp.json` nel progetto che usa il servizio:
```json
{ "mcpServers": { "gpverse-graphics": { "command": "python", "args": ["-m", "mcp_server.server"], "cwd": "/percorso/gpverse-engine" } } }
```
Tool: `generate_character`, `quota_status`, `service_info`. Server remoto: `python -m mcp_server.server --http --porta 8765` (endpoint `/mcp`).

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
| `animazione` | `fermo` · `camminata` · `corsa` · `salto` · `attacco` · `tiro` · `esultanza` |
| `palette`, `seed`, `riferimento_stile`, `cella` | coerenza tra asset: stessi valori = stessa famiglia grafica |

Costo indicativo: ~450 neuroni per 4 angolazioni × 4 fotogrammi (circa 20 personaggi al giorno gratis).

## Test
```bash
python -m pytest -q tests/test_offline.py          # catena, quota, errori Cloudflare, MCP, REST (senza rete)
python -m pytest -q -s tests/test_accettazione.py  # il calciatore con il modello vero
```

---
GPverse — Paolo
