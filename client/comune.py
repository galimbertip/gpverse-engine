"""Parti comuni ai comandi per chi usa il servizio. Solo libreria standard di Python.

La chiave di accesso sta in un file personale, leggibile solo dal proprietario, fuori da ogni progetto.
"""
import os
import urllib.error
import urllib.request
from pathlib import Path

SERVIZIO = os.getenv("GPVERSE_SERVIZIO", "https://gpverse-graphics.onrender.com").rstrip("/")
FILE_CHIAVE = Path(os.getenv("GPVERSE_FILE_CHIAVE", "~/.config/gpverse/chiave")).expanduser()


def leggi_chiave() -> str:
    try:
        return FILE_CHIAVE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def chiedi(percorso: str, chiave: str, attesa: float = 90) -> tuple[int, bytes]:
    r = urllib.request.Request(SERVIZIO + percorso, headers={"X-GPverse-Chiave": chiave, "User-Agent": "gpverse-client"})
    try:
        with urllib.request.urlopen(r, timeout=attesa) as x:
            return x.status, x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
