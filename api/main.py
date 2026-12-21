"""GPverse Graphics Service — API REST (FastAPI, OpenAPI su /docs e /openapi.json).

Avvio:  uvicorn api.main:app --port 8000
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from service import FIRMA, NOME, NOVITA, VERSIONE  # noqa: E402
from service.character import generate_character, stima_neuroni  # noqa: E402
from service.config import CONFIG  # noqa: E402
from service.models import RichiestaPersonaggio, RisultatoPersonaggio  # noqa: E402
from service.quota import REGISTRO, PianoNonGratuito, QuotaEsaurita  # noqa: E402

app = FastAPI(
    title=NOME, version=VERSIONE,
    description=f"Servizio grafico headless per AI e programmi. {FIRMA}. Usa solo la quota gratuita di Cloudflare Workers AI e si ferma quando finisce (HTTP 429).",
)
CONFIG.cartella_output.mkdir(parents=True, exist_ok=True)
app.mount("/output", StaticFiles(directory=CONFIG.cartella_output), name="output")


@app.get("/v1/info", summary="Versione, novità e stato")
def info():
    return {"servizio": NOME, "versione": VERSIONE, "novita": NOVITA.get(VERSIONE, []), "configurato": CONFIG.pronta(), "quota": REGISTRO.stato()}


@app.get("/v1/quota", summary="Quota gratuita di oggi")
def quota(angolazioni: int = 4, fotogrammi: int = 4):
    s = REGISTRO.stato()
    s["stima_personaggio"] = stima_neuroni(RichiestaPersonaggio(descrizione="stima", angolazioni=angolazioni, fotogrammi=fotogrammi))
    return s


@app.post("/v1/generate_character", response_model=RisultatoPersonaggio, summary="Genera un personaggio (foglio sprite + JSON + anteprime)",
          responses={429: {"description": "Quota gratuita esaurita: il servizio si ferma"}, 402: {"description": "Il modello richiederebbe un piano a pagamento"}})
async def api_generate_character(req: RichiestaPersonaggio):
    try:
        return await run_in_threadpool(generate_character, req)
    except QuotaEsaurita as e:
        raise HTTPException(429, str(e))
    except PianoNonGratuito as e:
        raise HTTPException(402, str(e))


@app.get("/debug", include_in_schema=False)
def debug():
    return FileResponse(Path(__file__).with_name("debug.html"))
