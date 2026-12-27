"""GPverse Graphics Service — servizio online unico: API REST (OpenAPI su /docs), MCP (/mcp) e pagina di prova (/debug).

Avvio locale:  uvicorn api.main:app --port 8000
Su Render:     uvicorn api.main:app --host 0.0.0.0 --port $PORT   (vedi render.yaml)

Accesso: per generare serve la chiave GPVERSE_CHIAVE, nell'intestazione
    Authorization: Bearer <chiave>     oppure     X-GPverse-Chiave: <chiave>
Senza chiave configurata sul server, la generazione resta spenta (nessuno può consumare la quota).
"""
from __future__ import annotations

import contextlib
import os
import secrets
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, Response  # noqa: E402

from mcp_server.server import mcp  # noqa: E402
from service import FIRMA, FIRMA_CODIFICATA, NOME, NOVITA, VERSIONE  # noqa: E402
from service.background import generate_background, stima_neuroni_sfondo  # noqa: E402
from service.character import generate_character, stima_neuroni  # noqa: E402
from service.config import CONFIG  # noqa: E402
from service.creature import generate_creature, stima_neuroni_creatura  # noqa: E402
from service.consegna import con_dati, zip_lavoro  # noqa: E402
from service.icone import ICONE  # noqa: E402
from service.illustrazioni import generate_illustration, stima_neuroni_illustrazione  # noqa: E402
from service.logo import generate_logo, stima_neuroni_logo  # noqa: E402
from service.ritratti import generate_portraits, stima_neuroni_ritratti  # noqa: E402
from service.models import (RichiestaRitratti, RisultatoRitratti, RichiestaCreatura, RichiestaIcona, RichiestaIllustrazione, RichiestaKit, RichiestaLogo, RichiestaOggetto, RichiestaPersonaggio, RichiestaSfondo, RisultatoCreatura, RisultatoIcona, RisultatoIllustrazione, RisultatoKit, RisultatoLogo,  # noqa: E402
                            RisultatoOggetto, RisultatoPersonaggio, RisultatoSfondo)
from service.oggetti import generate_object, stima_neuroni_oggetto  # noqa: E402
from service.quota import REGISTRO, PianoNonGratuito, QuotaEsaurita  # noqa: E402
from service.providers.cloudflare import FornitoreOccupato  # noqa: E402
from service.ui_kit import generate_icon, generate_ui_kit  # noqa: E402

CONFIG.cartella_output.mkdir(parents=True, exist_ok=True)
PROTETTI = ("/v1/generate_character", "/v1/generate_background", "/v1/generate_object", "/v1/generate_creature", "/v1/generate_logo", "/v1/generate_illustration", "/v1/generate_portraits", "/v1/generate_ui_kit", "/v1/generate_icon", "/v1/lavori", "/mcp")

# MCP in modalità senza sessioni: adatta a un server gratuito che si spegne e si riaccende
_app_mcp = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True, host="0.0.0.0")


@contextlib.asynccontextmanager
async def _ciclo(_app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title=NOME, version=VERSIONE, lifespan=_ciclo,
    description=(f"Servizio grafico headless per AI e programmi. {FIRMA}. Usa solo la quota gratuita di Cloudflare Workers AI "
                 "e si ferma quando finisce (HTTP 429). I file tornano nella risposta: il server online non li conserva."),
)


def _chiave_valida(req: Request) -> bool:
    attesa = os.getenv("GPVERSE_CHIAVE", "")
    data = (req.headers.get("x-gpverse-chiave") or req.headers.get("authorization", "").removeprefix("Bearer ")).strip().strip('"').strip("'")
    attesa = attesa.strip()
    return bool(attesa) and bool(data) and secrets.compare_digest(data.encode(), attesa.encode())


@app.middleware("http")
async def _accesso(req: Request, call_next):
    if req.url.path.startswith(PROTETTI) and req.method != "OPTIONS":
        if not os.getenv("GPVERSE_CHIAVE"):
            return JSONResponse({"detail": "Generazione spenta: sul server manca GPVERSE_CHIAVE."}, status_code=503)
        if not _chiave_valida(req):
            return JSONResponse({"detail": "Chiave di accesso mancante o errata."}, status_code=401)
    r = await call_next(req)
    r.headers["X-GPverse-Firma"] = FIRMA_CODIFICATA
    return r


@app.exception_handler(FornitoreOccupato)
async def _occupato(_: Request, e: FornitoreOccupato):
    return JSONResponse({"detail": str(e)}, status_code=503, headers={"Retry-After": "120"})


@app.get("/", include_in_schema=False)
def radice():
    return {"servizio": NOME, "versione": VERSIONE, "docs": "/docs", "mcp": "/mcp", "prova": "/debug"}


@app.get("/v1/info", summary="Versione, novità e stato")
def info():
    return {"servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "novita": NOVITA.get(VERSIONE, []),
            "configurato": CONFIG.pronta(), "accesso_protetto": bool(os.getenv("GPVERSE_CHIAVE")), "quota": REGISTRO.stato(attendi=False)}


@app.get("/v1/quota", summary="Quota gratuita di oggi")
def quota(angolazioni: int = 4, fotogrammi: int = 4):
    s = REGISTRO.stato()
    s["stima_personaggio"] = stima_neuroni(RichiestaPersonaggio(descrizione="stima", angolazioni=angolazioni, fotogrammi=fotogrammi))
    s["nota"] = s["conteggio"]["nota"]
    return s


@app.post("/v1/generate_character", response_model=RisultatoPersonaggio, summary="Genera un personaggio (foglio sprite + JSON + anteprime)",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}})
async def api_generate_character(req: RichiestaPersonaggio, file_inclusi: bool = True):
    """Con `file_inclusi=true` (predefinito) ogni file arriva in `dati_base64`. Lo ZIP completo è su
    `/v1/lavori/{id}.zip` finché il server resta acceso (si spegne dopo 15 minuti di inattività)."""
    try:
        r = await run_in_threadpool(generate_character, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    return con_dati(r) if file_inclusi else r


@app.post("/v1/generate_background", response_model=RisultatoSfondo, summary="Genera uno sfondo: livelli a parallasse, texture ripetibile o scena",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}})
async def api_generate_background(req: RichiestaSfondo, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_background, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/stima_sfondo", summary="Neuroni stimati per uno sfondo")
def stima_sfondo(tipo: str = "parallasse", livelli: int = 3, larghezza: int = 1024, altezza: int = 512):
    return {"stima": stima_neuroni_sfondo(RichiestaSfondo(descrizione="stima", tipo=tipo, livelli=livelli, larghezza=larghezza, altezza=altezza))}


@app.post("/v1/generate_object", response_model=RisultatoOggetto, summary="Genera un oggetto di gioco con sfondo trasparente, fermo o che rotola",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}, 502: {"description": "Il modello non ha disegnato l'oggetto"}})
async def api_generate_object(req: RichiestaOggetto, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_object, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/stima_oggetto", summary="Neuroni stimati per un oggetto")
def stima_oggetto(descrizione: str = "pallone", formato: str = "auto", varianti: int = 1):
    return {"stima": stima_neuroni_oggetto(RichiestaOggetto(descrizione=descrizione, formato=formato, varianti=varianti))}


@app.post("/v1/generate_creature", response_model=RisultatoCreatura, summary="Genera un animale a quattro zampe animato (foglio sprite + JSON + anteprime)",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}, 502: {"description": "Il modello non ha disegnato l'animale"}})
async def api_generate_creature(req: RichiestaCreatura, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_creature, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    except FornitoreOccupato:
        raise
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/stima_creatura", summary="Neuroni stimati per una creatura")
def stima_creatura(animazione: Literal["fermo", "camminata", "corsa", "volo"] = "corsa", angolazioni: Literal["2", "4"] = "2", fotogrammi: Literal["4", "8"] = "4", ali: bool = False):
    ali = ali or animazione == "volo"
    return {"stima": stima_neuroni_creatura(RichiestaCreatura(descrizione="stima", animazione=animazione, ali=ali, angolazioni=2 if ali else int(angolazioni), fotogrammi=int(fotogrammi)))}


@app.post("/v1/generate_illustration", response_model=RisultatoIllustrazione, summary="Genera un'illustrazione completa: copertina, schermata di apertura o scena con personaggi, con titolo facoltativo",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 422: {"description": "Richiesta incompleta, o un segno del titolo manca nel carattere scelto"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}, 502: {"description": "Il modello ha restituito un'immagine vuota"}})
async def api_generate_illustration(req: RichiestaIllustrazione, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_illustration, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    except FornitoreOccupato:
        raise
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return con_dati(r) if file_inclusi else r


@app.post("/v1/generate_portraits", response_model=RisultatoRitratti, summary="Ritratti della stessa persona inventata a una o più età (fino a quattro), già ritagliati",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 422: {"description": "Richiesta incompleta"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}, 502: {"description": "Il modello non ha restituito un'immagine"}})
async def api_generate_portraits(req: RichiestaRitratti, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_portraits, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    except FornitoreOccupato:
        raise
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/stima_ritratti", summary="Neuroni stimati per una persona, a una o più età")
def stima_ritratti(rifai: bool = True):
    return {"stima": stima_neuroni_ritratti(RichiestaRitratti(sesso="uomo", rifai=rifai))}


@app.get("/v1/stima_illustrazione", summary="Neuroni stimati per un'illustrazione, compreso il margine per un rifacimento")
def stima_illustrazione(formato: str = "orizzontale", varianti: int = 1, soggetti: int = 0):
    try:
        r = RichiestaIllustrazione(descrizione="stima della scena", formato=formato, varianti=varianti, soggetti=["x"] * soggetti or None)
    except ValueError:
        raise HTTPException(422, "Valori possibili: formato orizzontale, verticale, quadrato, copertina o panoramica; varianti da 1 a 4; soggetti da 0 a 3")
    return {"stima": stima_neuroni_illustrazione(r)}


@app.post("/v1/generate_logo", response_model=RisultatoLogo, summary="Genera un logo completo: simbolo, scritta vettoriale, versioni a un colore e icona per app",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 422: {"description": "Un segno del nome manca nel carattere scelto"}, 429: {"description": "Quota gratuita esaurita: il servizio si ferma"},
                     402: {"description": "Il modello richiederebbe un piano a pagamento"}, 502: {"description": "Il modello non ha disegnato il simbolo"}})
async def api_generate_logo(req: RichiestaLogo, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_logo, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))
    except FornitoreOccupato:
        raise
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/stima_logo", summary="Neuroni stimati per un logo (zero senza simbolo da disegnare)")
def stima_logo(simbolo: str | None = None):
    return {"stima": stima_neuroni_logo(RichiestaLogo(nome="stima", simbolo=simbolo))}


@app.post("/v1/generate_ui_kit", response_model=RisultatoKit, summary="Genera un kit di interfaccia: HTML, CSS, componenti SVG/PNG e icone (zero neuroni)",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 422: {"description": "Parametri o nome di icona non validi"}})
async def api_generate_ui_kit(req: RichiestaKit, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_ui_kit, req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return con_dati(r) if file_inclusi else r


@app.post("/v1/generate_icon", response_model=RisultatoIcona, summary="Genera una singola icona SVG (zero neuroni)",
          responses={401: {"description": "Chiave di accesso mancante o errata"}, 422: {"description": "Icona non disponibile: il messaggio elenca i nomi"}})
async def api_generate_icon(req: RichiestaIcona, file_inclusi: bool = True):
    try:
        r = await run_in_threadpool(generate_icon, req)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return con_dati(r) if file_inclusi else r


@app.get("/v1/icone", summary="Nomi delle icone disponibili, con i sinonimi")
def icone():
    return {n: d["s"].split() for n, d in ICONE.items()}


@app.get("/v1/lavori/{lavoro}.zip", summary="ZIP di un lavoro appena generato (solo finché il server resta acceso)")
def scarica_zip(lavoro: str):
    cart = (CONFIG.cartella_output / lavoro).resolve()
    if cart.parent != CONFIG.cartella_output.resolve() or not cart.is_dir():
        raise HTTPException(404, "Lavoro non trovato: il server si è riavviato e i file temporanei sono stati cancellati.")
    return Response(zip_lavoro(cart), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{lavoro}.zip"'})


@app.get("/debug", include_in_schema=False)
def debug():
    return FileResponse(Path(__file__).with_name("debug.html"))


# Endpoint MCP (Streamable HTTP) nello stesso servizio
app.router.routes.extend(_app_mcp.routes)
