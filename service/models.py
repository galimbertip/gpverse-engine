"""Tipi di ingresso e uscita dei tool (usati da MCP, REST e CLI: un solo contratto)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Animazione = Literal["fermo", "camminata", "corsa", "salto", "attacco", "tiro", "esultanza"]


class RichiestaPersonaggio(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=1500, description="Descrizione libera del personaggio (italiano o inglese)")
    stile: str = Field("cartoon", description="Preset (cartoon, semirealistico, pixel, anime, fumetto, dipinto, chibi) o testo libero")
    angolazioni: Literal[1, 2, 4, 8] = Field(4, description="Direzioni nel foglio: 1 fronte, 2 fronte/retro, 4 fronte/sinistra/destra/retro, 8 anche le diagonali")
    fotogrammi: int = Field(4, ge=1, le=8, description="Fotogrammi per ogni angolazione")
    animazione: Animazione = Field("camminata", description="Animazione del foglio")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali da rispettare, es. ['#141414','#f4f4f4']")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1, description="Stesso seed + stessi parametri = stessa famiglia grafica")
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile: percorso, URL https o data URL")
    cella: int = Field(128, ge=32, le=512, description="Lato in pixel di ogni cella del foglio sprite")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        if v:
            for c in v:
                if not (isinstance(c, str) and len(c) == 7 and c.startswith("#")):
                    raise ValueError(f"colore non valido: {c} (usa #rrggbb)")
        return v


class FileAsset(BaseModel):
    percorso: str
    url: Optional[str] = None
    larghezza: int
    altezza: int
    byte: int
    tipo: str = "image/png"
    dati_base64: Optional[str] = Field(None, description="Contenuto del file in base64: il servizio online non conserva i file, chi chiama li salva")


class RisultatoPersonaggio(BaseModel):
    ok: bool = True
    id: str
    sprite_sheet: FileAsset
    json_dati: FileAsset
    anteprima: FileAsset
    anteprima_gif: FileAsset
    riferimento: FileAsset
    ritratto: FileAsset
    metadati: dict
    quota: dict
