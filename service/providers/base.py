"""Contratto comune dei fornitori di immagini."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image


@dataclass
class ImmagineGenerata:
    immagine: Image.Image
    modello: str
    seed: int
    prompt: str
    larghezza: int
    altezza: int
    neuroni: float
    extra: dict = field(default_factory=dict)


class FornitoreImmagini(Protocol):
    nome: str

    def genera(self, prompt: str, larghezza: int, altezza: int, seed: int,
               riferimenti: list[Image.Image] | None = None) -> ImmagineGenerata: ...

    def testo(self, sistema: str, utente: str, max_token: int = 300) -> str: ...
