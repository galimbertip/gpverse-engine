"""Consumo vero di oggi, letto da Cloudflare (GraphQL Analytics): sopravvive ai riavvii del server.

Serve una chiave con il permesso "Account Analytics: Read": quella di sempre (CF_API_TOKEN) se lo ha, oppure una separata
in CF_API_TOKEN_CONSUMO. Leggere il consumo non costa neuroni.
"""
from __future__ import annotations

import os
import re

import httpx

from .config import CONFIG

URL = "https://api.cloudflare.com/client/v4/graphql"
DOMANDA = """query Consumo($conto: string!, $giorno: Date!) { viewer { accounts(filter: {accountTag: $conto}) {
  aiInferenceAdaptiveGroups(limit: 1, filter: {date_geq: $giorno, date_leq: $giorno}) { sum { totalNeurons } } } } }"""


class ConsumoNonLeggibile(RuntimeError):
    """Il messaggio è mostrato a chi usa il servizio: il testo di Cloudflare passa sempre da _ripulito."""


def _ripulito(testo: str, *segreti: str) -> str:
    """Il motivo dato da Cloudflare, senza chiave, identificativo del conto o altri codici lunghi."""
    for s in segreti:
        if s:
            testo = re.sub(re.escape(s), "…", testo, flags=re.I)
    testo = re.sub(r"[A-Za-z0-9_\-]{20,}", lambda m: m.group() if m.group() in ("aiInferenceAdaptiveGroups", "aiinferenceadaptivegroups") else "…", testo)
    return " ".join(testo.split())[:160]


def leggi_consumo(giorno: str, cfg=CONFIG, http=httpx) -> float:
    """Neuroni usati nel giorno UTC indicato, da tutto il conto Cloudflare."""
    chiave = os.getenv("CF_API_TOKEN_CONSUMO", "").strip() or cfg.cf_api_token
    if not (cfg.cf_account_id and chiave):
        raise ConsumoNonLeggibile("credenziali Cloudflare assenti")
    try:
        r = http.post(URL, headers={"Authorization": f"Bearer {chiave}"}, timeout=6,
                      json={"query": DOMANDA, "variables": {"conto": cfg.cf_account_id, "giorno": giorno}})
        corpo = r.json()
    except httpx.HTTPError as e:
        raise ConsumoNonLeggibile(f"Cloudflare non raggiungibile ({type(e).__name__})")
    except ValueError:
        raise ConsumoNonLeggibile(f"risposta non valida (codice {r.status_code})")
    grezzi = " ".join(str(e.get("message", "") if isinstance(e, dict) else e) for e in (corpo.get("errors") or [])) if isinstance(corpo, dict) else "?"
    errori, motivo = grezzi.lower(), f" (Cloudflare, codice {r.status_code}: «{_ripulito(grezzi, cfg.cf_account_id, chiave)}»)"
    if r.status_code in (401, 403) or any(k in errori for k in ("not authorized", "authz", "authentication", "permission", "does not have access")):
        raise ConsumoNonLeggibile("la chiave Cloudflare non può leggere i consumi: di solito manca il permesso Account Analytics: Read" + motivo)
    if errori or r.status_code >= 400:
        raise ConsumoNonLeggibile("Cloudflare ha rifiutato la domanda" + motivo)
    try:
        conti = corpo["data"]["viewer"]["accounts"]
        if not conti:                                       # un elenco vuoto vuol dire conto non visibile, non zero neuroni
            raise ConsumoNonLeggibile("la chiave Cloudflare non vede questo conto")
        return float(sum(g["sum"]["totalNeurons"] or 0 for g in conti[0]["aiInferenceAdaptiveGroups"]))
    except (KeyError, TypeError, ValueError, IndexError):
        raise ConsumoNonLeggibile("risposta di Cloudflare in un formato inatteso")
