"""GPverse Graphics Service — server MCP.

Avvio (stdio, per Claude Code / Claude Desktop):
    python -m mcp_server.server
Configurazione (.mcp.json del progetto che usa il servizio):
    {"mcpServers": {"gpverse-graphics": {"command": "python", "args": ["-m", "mcp_server.server"],
                                          "cwd": "/percorso/gpverse-engine"}}}
Per un server remoto: python -m mcp_server.server --http --porta 8765  (Streamable HTTP su /mcp)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.utilities.types import Image as ImmagineMCP  # noqa: E402

from service import NOME, NOVITA, VERSIONE  # noqa: E402
from service.character import generate_character as _genera_personaggio, stima_neuroni  # noqa: E402
from service.background import generate_background as _genera_sfondo  # noqa: E402
from service.models import RichiestaPersonaggio, RichiestaSfondo  # noqa: E402
from service.quota import REGISTRO, PianoNonGratuito, QuotaEsaurita  # noqa: E402

mcp = MCPServer(
    name="gpverse-graphics",
    title=NOME,
    version=VERSIONE,
    instructions=(
        "Servizio grafico GPverse. Quando un progetto ha bisogno di grafica (personaggi, sprite, sfondi, UI), "
        "chiedila a questi tool invece di disegnarla con forme geometriche nel codice. Ogni tool restituisce metadati JSON, "
        "il foglio sprite e l'anteprima come immagini, e il link allo ZIP completo. Salva subito i file nel progetto: "
        "il servizio online non li conserva. Usa solo la quota gratuita e si ferma quando finisce."
    ),
)


@mcp.tool(description=(
    "Genera un personaggio per un gioco da una descrizione libera (italiano o inglese) con un modello di immagini vero "
    "(niente figure geometriche). Restituisce il foglio sprite PNG (righe = angolazioni, colonne = fotogrammi), il JSON "
    "con celle/ancora/fps, il riferimento a figura intera, un ritratto, l'anteprima PNG e GIF. Stesso stile+palette+seed = "
    "stessa famiglia grafica. Usa neuroni della quota gratuita giornaliera (costo stimato dal tool quota_status)."
))
def generate_character(
    descrizione: str,
    stile: str = "cartoon",
    angolazioni: int = 4,
    fotogrammi: int = 4,
    animazione: str = "camminata",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
    cella: int = 128,
) -> list:
    """descrizione: es. 'calciatore alto e magro, pelle olivastra, capelli ricci neri, barba, maglia a strisce bianconere numero 10'.
    stile: cartoon | semirealistico | pixel | anime | fumetto | dipinto | chibi | testo libero.
    angolazioni: 1, 2, 4 o 8. fotogrammi: 1-8. animazione: fermo | camminata | corsa | salto | attacco | tiro | esultanza.
    palette: colori #rrggbb. seed: per riprodurre. riferimento_stile: immagine di stile (percorso, URL, data URL). cella: lato in px."""
    try:
        req = RichiestaPersonaggio(descrizione=descrizione, stile=stile, angolazioni=angolazioni, fotogrammi=fotogrammi, animazione=animazione,
                                   palette=palette, seed=seed, riferimento_stile=riferimento_stile, cella=cella)
        r = generate_character_impl(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:  # errori leggibili per l'AI che chiama
        return [f"ERRORE — {type(e).__name__}: {e}"]
    m = r.metadati
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {
        "id": r.id,
        "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
        "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso (si spegne dopo 15 minuti senza richieste); serve la stessa chiave di accesso.",
        "percorsi_sul_server": {k: getattr(r, k).percorso for k in ("sprite_sheet", "json_dati", "anteprima", "anteprima_gif", "riferimento", "ritratto")},
        "foglio": m["foglio"], "animazione": m["animazione"], "seed": m["seed"], "stile": m["stile"], "palette": [p["colore"] for p in m["palette"]],
        "neuroni_usati": m["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"],
        "metadati_sprite_sheet": m,
    }
    return [json.dumps(riassunto, ensure_ascii=False, indent=1),
            ImmagineMCP(path=r.sprite_sheet.percorso), ImmagineMCP(path=r.anteprima.percorso)]


@mcp.tool(description=(
    "Genera uno sfondo per un gioco 2D con un modello di immagini vero. tipo='parallasse': livelli dal più lontano (opaco) al più "
    "vicino (trasparenti), ognuno ripetibile in orizzontale senza giunture, con il fattore di velocità consigliato nel JSON. "
    "tipo='tile': texture quadrata ripetibile in tutte le direzioni (vista 'laterale' per i blocchi di terreno, 'dall_alto' per i pavimenti). "
    "tipo='scena': un'unica immagine. Usa lo stesso stile dei personaggi (e riferimento_stile) per una grafica coerente."
))
def generate_background(
    descrizione: str,
    tipo: str = "parallasse",
    livelli: int = 3,
    vista: str = "laterale",
    larghezza: int = 1024,
    altezza: int = 512,
    lato: int = 512,
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
) -> list:
    """descrizione: es. 'stadio di calcio di notte con i riflettori accesi'. tipo: parallasse | tile | scena. livelli: 1-4 (parallasse).
    vista: laterale | dall_alto (tile). larghezza/altezza: pixel (parallasse, scena). lato: pixel della texture (tile)."""
    try:
        req = RichiestaSfondo(descrizione=descrizione, tipo=tipo, livelli=livelli, vista=vista, larghezza=larghezza, altezza=altezza, lato=lato,
                              stile=stile, palette=palette, seed=seed, riferimento_stile=riferimento_stile)
        r = _genera_sfondo(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    m = r.metadati
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
                 "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso; serve la stessa chiave di accesso.",
                 "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": m["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": m}
    immagini = [ImmagineMCP(path=r.file["anteprima"].percorso)]
    if "texture" in r.file:
        immagini.insert(0, ImmagineMCP(path=r.file["texture"].percorso))
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), *immagini]


def generate_character_impl(req: RichiestaPersonaggio):
    return _genera_personaggio(req)


@mcp.tool(description="Quanta quota gratuita resta oggi (neuroni Cloudflare), quando si azzera e quanto costerebbe un personaggio con i parametri indicati.")
def quota_status(angolazioni: int = 4, fotogrammi: int = 4) -> dict:
    s = REGISTRO.stato()
    try:
        s["stima_personaggio"] = stima_neuroni(RichiestaPersonaggio(descrizione="stima", angolazioni=angolazioni, fotogrammi=fotogrammi))
    except Exception:
        pass
    return s


@mcp.tool(description="Versione del servizio, tool disponibili e novità dell'ultima versione.")
def service_info() -> dict:
    return {"servizio": NOME, "versione": VERSIONE, "novita": NOVITA.get(VERSIONE, []), "tool": ["generate_character", "generate_background", "quota_status", "service_info"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} — server MCP")
    ap.add_argument("--http", action="store_true", help="Streamable HTTP invece di stdio")
    ap.add_argument("--porta", type=int, default=8765)
    a = ap.parse_args()
    if a.http:
        mcp.run("streamable-http", host="0.0.0.0", port=a.porta)
    else:
        mcp.run("stdio")


if __name__ == "__main__":
    main()
