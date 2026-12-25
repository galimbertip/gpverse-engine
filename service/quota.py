"""Tetto di spesa ZERO.

Cloudflare Workers AI regala 10.000 neuroni al giorno (azzeramento alle 00:00 UTC). Il servizio
stima il costo di ogni chiamata PRIMA di farla, lo somma a quanto già usato oggi e si ferma se
supererebbe il tetto (9.000 per default). Non esiste alcun ripiego su fornitori a pagamento.
"""
from __future__ import annotations

import json
import os
import math
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import CONFIG


# Un rifiuto di Cloudflare non vale per tutta la giornata: subito dopo la mezzanotte UTC il suo contatore può
# essere ancora quello del giorno prima. Dopo la pausa si riprova; un tentativo rifiutato non costa nulla.
PAUSA_BLOCCO = timedelta(minutes=20)

ITALIA = ZoneInfo("Europe/Rome")      # il server online usa l'ora di Greenwich


class QuotaEsaurita(RuntimeError):
    """La quota gratuita di oggi è finita (o lo sarebbe con questa richiesta)."""


class PianoNonGratuito(RuntimeError):
    """Cloudflare chiede il piano a pagamento per questo modello: ci fermiamo."""


# ---- stime dei costi (listino Cloudflare, neuroni) ---------------------------------------
def tessere(w: int, h: int) -> int:
    return math.ceil(w / 512) * math.ceil(h / 512)


# FLUX.2 klein 4B, listino Cloudflare: 104,20 neuroni per megapixel in uscita, con un MINIMO di 1 megapixel per
# immagine (anche una 512×512 si paga intera), e 21,48 per megapixel delle immagini di riferimento.
# https://developers.cloudflare.com/workers-ai/platform/pricing/
MEGAPIXEL = 1024 * 1024
FATTORE_KLEIN = float(os.getenv("GPVERSE_FATTORE_COSTO", "1.0"))      # per tarare la stima, se la dashboard segna altro


def costo_riferimento(w: int, h: int) -> float:
    return FATTORE_KLEIN * 21.48 * w * h / MEGAPIXEL


def costo_klein4b(w: int, h: int, riferimenti: list[tuple[int, int]] = ()) -> float:
    return FATTORE_KLEIN * 104.20 * max(1.0, w * h / MEGAPIXEL) + sum(costo_riferimento(a, b) for a, b in riferimenti)


def costo_schnell(w: int, h: int, passi: int = 4) -> float:
    return 4.80 * tessere(w, h) + 9.60 * passi


def costo_testo(caratteri_in: int, token_out: int) -> float:
    # llama-3.1-8b fp8-fast: 4119 neuroni / M token in, 34868 / M token out (≈ 4 caratteri per token)
    return 4119e-6 * (caratteri_in / 4) + 34868e-6 * token_out


# ---- registro giornaliero ------------------------------------------------------------------
class Registro:
    def __init__(self, file: Path | None = None, tetto: float | None = None):
        self.file = file or (CONFIG.cartella_output / ".quota.json")
        self.tetto = CONFIG.tetto_neuroni if tetto is None else tetto
        self._lock = threading.Lock()

    @staticmethod
    def oggi() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    @staticmethod
    def prossimo_azzeramento() -> datetime:
        n = datetime.now(timezone.utc)
        return (n + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

    def _leggi(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            d = {}
        if d.get("giorno") != self.oggi():
            d = {"giorno": self.oggi(), "neuroni": 0.0, "chiamate": 0, "bloccato_fino": None, "ultimo_rifiuto": None}
        return d

    def _scrivi(self, d: dict) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(d, indent=1), encoding="utf-8")

    @staticmethod
    def _pausa(d: dict) -> datetime | None:
        """Fine della pausa in corso dopo un rifiuto di Cloudflare; None se si può generare."""
        fino = datetime.fromisoformat(d["bloccato_fino"]) if d.get("bloccato_fino") else None
        return fino if fino and datetime.now(timezone.utc) < fino else None

    def stato(self) -> dict:
        with self._lock:
            d = self._leggi()
        az, pausa = self.prossimo_azzeramento(), self._pausa(d)
        return {
            "giorno_utc": d["giorno"], "neuroni_usati": round(d["neuroni"], 1), "tetto": self.tetto,
            "neuroni_rimasti": round(max(0.0, self.tetto - d["neuroni"]), 1), "chiamate": d["chiamate"],
            "bloccato_da_cloudflare": pausa is not None,
            "riprova_dalle_ora_italiana": pausa.astimezone(ITALIA).strftime("%d/%m %H:%M") if pausa else None,
            "ultimo_rifiuto": d.get("ultimo_rifiuto"),
            "azzeramento": az.isoformat(), "azzeramento_ora_italiana": az.astimezone(ITALIA).strftime("%d/%m %H:%M"),
        }

    def prenota(self, costo: float, cosa: str) -> None:
        """Controlla PRIMA della chiamata. Solleva QuotaEsaurita se non c'è spazio."""
        with self._lock:
            d = self._leggi()
            pausa = self._pausa(d)
            if pausa:
                raise QuotaEsaurita(
                    f"Cloudflare ha appena segnalato la quota gratuita esaurita. Il servizio riprova dalle "
                    f"{pausa.astimezone(ITALIA):%H:%M}; se la quota è davvero finita, si azzera il "
                    f"{self.prossimo_azzeramento().astimezone(ITALIA):%d/%m alle %H:%M}. "
                    f"Nessun fornitore a pagamento viene usato al suo posto.")
            if d["neuroni"] + costo > self.tetto:
                raise QuotaEsaurita(self._messaggio(d, f"servirebbero ~{costo:.0f} neuroni per {cosa}"))

    def registra(self, costo: float) -> None:
        with self._lock:
            d = self._leggi()
            d["neuroni"] += costo
            d["chiamate"] += 1
            self._scrivi(d)

    def blocca(self, motivo: str = "") -> None:
        """Cloudflare ha rifiutato per quota: ferma tutto per PAUSA_BLOCCO (al massimo fino all'azzeramento)."""
        with self._lock:
            d = self._leggi()
            d["bloccato_fino"] = min(datetime.now(timezone.utc) + PAUSA_BLOCCO, self.prossimo_azzeramento()).isoformat()
            d["ultimo_rifiuto"] = f"{datetime.now(ITALIA):%d/%m %H:%M} {motivo}".strip()
            self._scrivi(d)

    def _messaggio(self, d: dict, motivo: str) -> str:
        az = self.prossimo_azzeramento().astimezone(ITALIA)
        return (f"Quota gratuita di oggi esaurita: {motivo}. Usati {d['neuroni']:.0f} di {self.tetto:.0f} neuroni. "
                f"Il servizio riparte da solo il {az:%d/%m alle %H:%M}. Nessun fornitore a pagamento viene usato al suo posto.")


REGISTRO = Registro()
