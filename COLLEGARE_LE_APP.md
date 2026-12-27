# Collegare le proprie app al servizio grafico
Servizio: `https://gpverse-graphics.onrender.com`. Ci sono due modi, e si possono usare insieme.

## 1. Mentre l'app si costruisce con Claude Code (consigliato)
Claude chiede la grafica al servizio e mette i file nel progetto. L'app finita non ha bisogno né del servizio né della chiave.

1. Una volta sola su ogni computer: `python3 client/salva_chiave.py` (chiede la chiave senza mostrarla).
2. In ogni app, un file `.mcp.json` nella cartella principale:
```json
{ "mcpServers": { "gpverse-graphics": { "type": "http", "url": "https://gpverse-graphics.onrender.com/mcp",
  "headersHelper": "python3 /percorso/gpverse-engine/client/intestazione.py", "timeout": 600000 } } }
```
3. Nel `CLAUDE.md` dell'app:
```
Per icone, logo, interfaccia e disegni usa gli strumenti gpverse-graphics.
Prima di spendere neuroni controlla quota_status e dimmi il costo. Salva i file in grafica/ con client/scarica.py.
Colori dell'app: #1f5fd0, #ffc93c. Stile: cartoon.
```
4. Poi basta chiedere: "Crea l'icona e l'interfaccia di questa app".

## 2. Mentre l'app funziona
Serve solo se è l'app a creare grafica nuova, per esempio un logo per ogni cliente.

- Python: copiare `client/gpverse_app.py`. Node (server): copiare `client/gpverse_app.mjs`.
```python
from gpverse_app import crea
crea("ui_kit", "grafica/kit", descrizione="app gestionale", palette=["#1f5fd0", "#ffc93c"])
crea("logo", "grafica/logo", nome="Conti Facili", simbolo="salvadanaio sorridente", palette=["#1f5fd0", "#ffc93c"])
```
- Altri linguaggi: `POST /v1/generate_...` con l'intestazione `X-GPverse-Chiave`; elenco completo su `/docs`.

**La chiave sta solo sul server**, nella variabile d'ambiente `GPVERSE_CHIAVE`. Mai nel codice di una pagina web o di un'app da distribuire:
chiunque potrebbe leggerla. Una pagina web chiede al proprio server, e il server chiede al servizio.

## Che cosa chiedere
| Serve | Richiesta | Neuroni |
|---|---|---|
| Interfaccia: colori, pulsanti, finestre, CSS, icone dei menu | `ui_kit` | 0 |
| Una singola icona di menu | `icon` | 0 |
| Icona dell'app e logo di sola scritta | `logo` senza `simbolo` | 0 |
| Icona dell'app e logo con un disegno | `logo` con `simbolo` | circa 105 |
| Foto profilo: la stessa persona a quattro età | `portraits` | circa 105 a persona |
| Copertina, schermata di apertura | `illustration` | circa 110 |
| Oggetto, sfondo, animale, personaggio | `object`, `background`, `creature`, `character` | vedi `/v1/stima_...` e `/v1/quota` |

L'icona dell'app arriva in quattro misure: `icona_1024.png`, `icona_512.png`, `icona_192.png`, `icona_32.png`.
Per una famiglia grafica unica usare sempre gli stessi `palette`, `stile` e `seed`.

## Da sapere
- La quota gratuita (9.000 neuroni al giorno) è una sola per tutte le app. Finita, il servizio risponde 429 e riprende dopo la mezzanotte UTC. Non passa mai a pagamento.
- Dopo 15 minuti senza richieste il server dorme: la prima risposta può richiedere circa un minuto. Un disegno può richiederne anche di più: far attendere l'app fino a 10 minuti.
- I file vanno salvati subito: il servizio non li conserva.
