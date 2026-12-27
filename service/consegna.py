"""Consegna dei file a chi chiama.

Online (Render Free) il disco è temporaneo: i file non restano. Per questo ogni risultato può
portare con sé il contenuto dei file (base64) e lo ZIP del lavoro, così chi chiama li salva.
"""
from __future__ import annotations

import base64
import io
import zipfile
from pathlib import Path

from . import FIRMA
from .models import FileAsset, RisultatoCreatura, RisultatoIcona, RisultatoIllustrazione, RisultatoKit, RisultatoLogo, RisultatoOggetto, RisultatoPersonaggio, RisultatoRitratti, RisultatoSfondo

TIPI = {".png": "image/png", ".gif": "image/gif", ".json": "application/json", ".jpg": "image/jpeg", ".webp": "image/webp",
        ".svg": "image/svg+xml", ".css": "text/css", ".html": "text/html"}
CAMPI_FILE = ("sprite_sheet", "json_dati", "anteprima", "anteprima_gif", "riferimento", "ritratto")


def _riempi(f: FileAsset) -> FileAsset:
    p = Path(f.percorso)
    return f.model_copy(update={"tipo": TIPI.get(p.suffix, "application/octet-stream"), "dati_base64": base64.b64encode(p.read_bytes()).decode()})


def con_dati(r):
    """Copia del risultato con il contenuto di ogni file in base64."""
    if isinstance(r, RisultatoKit):
        return r.model_copy(update={"file": {k: _riempi(v) for k, v in r.file.items()}, "svg": {k: _riempi(v) for k, v in r.svg.items()}})
    if isinstance(r, (RisultatoSfondo, RisultatoIcona, RisultatoOggetto, RisultatoCreatura, RisultatoLogo, RisultatoIllustrazione, RisultatoRitratti)):
        return r.model_copy(update={"file": {k: _riempi(v) for k, v in r.file.items()}})
    nuovi = {}
    for campo in CAMPI_FILE:
        f: FileAsset = getattr(r, campo)
        p = Path(f.percorso)
        nuovi[campo] = f.model_copy(update={"tipo": TIPI.get(p.suffix, "application/octet-stream"),
                                            "dati_base64": base64.b64encode(p.read_bytes()).decode()})
    return r.model_copy(update=nuovi)


def zip_lavoro(cartella: Path) -> bytes:
    """ZIP di tutto il lavoro (file finali, ricetta, immagini grezze)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.comment = FIRMA.encode()
        for f in sorted(cartella.rglob("*")):
            if f.is_file():
                z.write(f, f"{cartella.name}/{f.relative_to(cartella)}")
    return buf.getvalue()
