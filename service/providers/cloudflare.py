"""Cloudflare Workers AI — FLUX.2 klein 4B (immagini) e un piccolo modello di testo.

Regole di spesa: ogni chiamata passa da REGISTRO.prenota() prima di partire e da
REGISTRO.registra() dopo. Se Cloudflare risponde che la quota è finita o che serve il piano a
pagamento, il servizio si ferma (QuotaEsaurita / PianoNonGratuito). Nessun ripiego.
Il codice 429 da solo NON vuol dire quota finita: 3036 è la quota, 3040 sono i server momentaneamente pieni.
"""
from __future__ import annotations

import base64
import io
import json
import time

import httpx
from PIL import Image

from ..config import CONFIG
from ..quota import REGISTRO, PianoNonGratuito, QuotaEsaurita, costo_klein4b, costo_schnell, costo_testo
from .base import ImmagineGenerata

API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"


class ErroreFornitore(RuntimeError):
    pass


class FornitoreOccupato(ErroreFornitore):
    """Cloudflare ha i server pieni o riceve troppe richieste: la quota non c'entra, basta riprovare."""


ATTESE_OCCUPATO = (3, 8, 20)      # secondi prima di ogni nuovo tentativo; un rifiuto non consuma neuroni


def _png(img: Image.Image, lato_max: int = 500) -> bytes:
    """Le immagini di riferimento devono stare sotto 512×512."""
    im = img.convert("RGB")
    im.thumbnail((lato_max, lato_max), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class CloudflareWorkersAI:
    nome = "cloudflare-workers-ai"

    def __init__(self, cfg=CONFIG, registro=REGISTRO):
        if not cfg.pronta():
            raise ErroreFornitore("Mancano CF_ACCOUNT_ID e CF_API_TOKEN (file .env o variabili d'ambiente).")
        self.cfg, self.reg = cfg, registro
        self.http = httpx.Client(timeout=cfg.timeout_s, headers={"Authorization": f"Bearer {cfg.cf_api_token}"})

    def _url(self, model: str) -> str:
        return API.format(account=self.cfg.cf_account_id, model=model)

    def _controlla(self, r: httpx.Response) -> dict:
        try:
            body = r.json()
        except json.JSONDecodeError:
            body = {"errors": [{"message": r.text[:300]}]}
        errs = body.get("errors") or []
        testo = " ".join(f"{e.get('code', '')} {e.get('message', '')}" for e in errs).lower()
        if any(k in testo for k in ("3036", "neurons", "daily free")):
            self.reg.blocca(testo.strip())
            raise QuotaEsaurita("Cloudflare segnala la quota gratuita di oggi esaurita. Il servizio si ferma per 20 minuti, poi riprova; la quota si azzera alle 00:00 UTC (subito dopo può servire qualche minuto). " + testo.strip())
        if r.status_code == 429:
            raise FornitoreOccupato("Cloudflare è momentaneamente occupato (non è la quota gratuita). Riprova tra qualche minuto. " + testo.strip())
        if r.status_code == 403 and ("5035" in testo or "paid" in testo or "upgrade" in testo):
            raise PianoNonGratuito("Cloudflare chiede il piano Workers Paid per questo modello. Il servizio non passa al piano a pagamento: serve scegliere un altro modello gratuito. " + testo.strip())
        if r.status_code >= 400 or body.get("success") is False:
            raise ErroreFornitore(f"Cloudflare {r.status_code}: {testo.strip() or r.text[:300]}")
        return body.get("result", body)

    def _chiama(self, model: str, **corpo) -> dict:
        for attesa in (*ATTESE_OCCUPATO, None):
            try:
                return self._controlla(self.http.post(self._url(model), **corpo))
            except FornitoreOccupato:
                if attesa is None:
                    raise
                time.sleep(attesa)

    # ---- immagini --------------------------------------------------------------------------
    def genera(self, prompt: str, larghezza: int, altezza: int, seed: int,
               riferimenti: list[Image.Image] | None = None) -> ImmagineGenerata:
        model = self.cfg.modello_immagini
        larghezza, altezza = (max(256, min(1536, x)) // 16 * 16 for x in (larghezza, altezza))
        riferimenti = riferimenti or []
        refs = [_png(r) for r in riferimenti[:4]]
        dims = [Image.open(io.BytesIO(b)).size for b in refs]
        if "klein" in model or "flux-2" in model:
            costo = costo_klein4b(larghezza, altezza, dims)
            self.reg.prenota(costo, "un'immagine")
            # FLUX.2 su Workers AI vuole sempre multipart/form-data, anche senza immagini
            parti = {"prompt": (None, prompt), "width": (None, str(larghezza)), "height": (None, str(altezza)), "seed": (None, str(seed))}
            parti.update({f"input_image_{i}": (f"ref{i}.png", b, "image/png") for i, b in enumerate(refs)})
            res = self._chiama(model, files=parti)
        else:  # flux-1-schnell (solo testo, quadrato)
            costo = costo_schnell(1024, 1024, 4)
            self.reg.prenota(costo, "un'immagine")
            res = self._chiama(model, json={"prompt": prompt, "steps": 4, "seed": seed})
        self.reg.registra(costo)
        raw = base64.b64decode(res["image"])
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        return ImmagineGenerata(img, model, seed, prompt, img.width, img.height, round(costo, 1))

    # ---- testo (traduzione e precisazione della descrizione) -------------------------------
    def testo(self, sistema: str, utente: str, max_token: int = 300) -> str:
        costo = costo_testo(len(sistema) + len(utente), max_token)
        self.reg.prenota(costo, "la traduzione della descrizione")
        res = self._chiama(self.cfg.modello_testo, json={"messages": [{"role": "system", "content": sistema}, {"role": "user", "content": utente}], "max_tokens": max_token, "temperature": 0.2})
        self.reg.registra(costo)
        out = res.get("response")
        if isinstance(out, dict):
            out = json.dumps(out)
        return (out or "").strip()
