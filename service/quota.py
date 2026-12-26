"""Tetto di spesa ZERO.

Cloudflare Workers AI regala 10.000 neuroni al giorno (azzeramento alle 00:00 UTC). Il servizio
stima il costo di ogni chiamata PRIMA di farla, lo somma a quanto già usato oggi e si ferma se
supererebbe il tetto (9.000 per default). Il disco del server si svuota a ogni riavvio: per questo il conto si
riallinea al consumo vero letto da Cloudflare (service/consumo.py), quando la chiave lo permette. Non esiste alcun ripiego su fornitori a pagamento.
"""
from __future__ import annotations

import json
import os
import math
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from .config import CONFIG


# Un rifiuto di Cloudflare non vale per tutta la giornata: subito dopo la mezzanotte UTC il suo contatore può
# essere ancora quello del giorno prima. Dopo la pausa si riprova; un tentativo rifiutato non costa nulla.
PAUSA_BLOCCO = timedelta(minutes=20)

OGNI_QUANTO = 300                     # secondi fra due letture del consumo vero
DOPO_ERRORE = 900                     # attesa dopo una lettura non riuscita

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
    def __init__(self, file: Path | None = None, tetto: float | None = None, fonte: Callable[[str], float] | None = None):
        self.file = file or (CONFIG.cartella_output / ".quota.json")
        self.tetto = CONFIG.tetto_neuroni if tetto is None else tetto
        self._lock = threading.Lock()
        self.fonte = fonte                              # legge i neuroni usati oggi secondo Cloudflare
        self._lettura = threading.Lock()                # una lettura per volta
        self._prossima = 0.0
        self._letto: tuple[str, datetime] | None = None  # giorno UTC e ora dell'ultima lettura riuscita
        self._errore: str | None = None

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

    # ---- allineamento con Cloudflare -------------------------------------------------------
    def allinea(self, attendi: bool = True) -> None:
        """Riporta il conto al consumo vero, se è ora di rileggerlo. Non solleva mai errori: al peggio vale il conto locale.

        Il dato di Cloudflare arriva con qualche minuto di ritardo e il conto locale parte da zero a ogni riavvio: vale il più alto."""
        if self.fonte is None or time.monotonic() < self._prossima:
            return
        if attendi:
            self._leggi_fonte()
        elif not self._lettura.locked():
            threading.Thread(target=self._leggi_fonte, daemon=True).start()

    def _leggi_fonte(self) -> None:
        with self._lettura:
            if time.monotonic() < self._prossima:         # l'ha appena fatto un'altra richiesta
                return
            giorno = self.oggi()
            try:
                veri = float(self.fonte(giorno))
                with self._lock:
                    d = self._leggi()
                    if d["giorno"] == giorno and veri > d["neuroni"]:
                        d["neuroni"] = veri; self._scrivi(d)
                self._letto, self._errore = (giorno, datetime.now(timezone.utc)), None
                self._prossima = time.monotonic() + OGNI_QUANTO
            except Exception as e:
                from .consumo import ConsumoNonLeggibile
                self._errore = str(e) if isinstance(e, ConsumoNonLeggibile) else type(e).__name__
                self._prossima = time.monotonic() + DOPO_ERRORE

    def stato(self, attendi: bool = True) -> dict:
        """`attendi=False` risponde subito e aggiorna in sottofondo: per il controllo di salute del server."""
        self.allinea(attendi)
        with self._lock:
            d = self._leggi()
        az, pausa = self.prossimo_azzeramento(), self._pausa(d)
        return {
            "giorno_utc": d["giorno"], "neuroni_usati": round(d["neuroni"], 1), "tetto": self.tetto,
            "neuroni_rimasti": round(max(0.0, self.tetto - d["neuroni"]), 1), "chiamate": d["chiamate"],
            "bloccato_da_cloudflare": pausa is not None,
            "riprova_dalle_ora_italiana": pausa.astimezone(ITALIA).strftime("%d/%m %H:%M") if pausa else None,
            "ultimo_rifiuto": d.get("ultimo_rifiuto"),
            "conteggio": self._conteggio(d["giorno"]),
            "azzeramento": az.isoformat(), "azzeramento_ora_italiana": az.astimezone(ITALIA).strftime("%d/%m %H:%M"),
        }

    def _conteggio(self, giorno: str) -> dict:
        """Da dove viene il numero, detto chiaramente: un conto parziale non deve sembrare completo."""
        if self._letto and self._letto[0] == giorno:
            ora = self._letto[1].astimezone(ITALIA).strftime("%d/%m %H:%M")
            nota = f"Consumo vero letto da Cloudflare alle {ora[-5:]}, più i lavori fatti dopo." + (f" Ultima rilettura non riuscita: {self._errore}." if self._errore else "")
            return {"completo": True, "letto_ora_italiana": ora, "nota": nota}
        motivo = f" Motivo: {self._errore}." if self._errore else ""
        return {"completo": False, "letto_ora_italiana": None,
                "nota": f"Conta solo i lavori fatti dall'ultimo riavvio del server: il consumo vero può essere più alto.{motivo} Il limite lo applica comunque Cloudflare (10.000 neuroni al giorno)."}

    def prenota(self, costo: float, cosa: str) -> None:
        """Controlla PRIMA della chiamata. Solleva QuotaEsaurita se non c'è spazio."""
        self.allinea()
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


def _da_cloudflare(giorno: str) -> float:
    from .consumo import leggi_consumo
    return leggi_consumo(giorno)


REGISTRO = Registro(fonte=_da_cloudflare if CONFIG.pronta() else None)
