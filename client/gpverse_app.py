"""Da copiare nella tua app Python: chiede la grafica al servizio e salva i file. Solo libreria standard.

    from gpverse_app import crea
    crea("ui_kit", "grafica/kit", descrizione="app gestionale blu")                                  # zero neuroni
    crea("logo", "grafica/logo", nome="Conti Facili", simbolo="salvadanaio sorridente")              # logo e icona dell'app

La chiave si legge dalla variabile d'ambiente GPVERSE_CHIAVE o da ~/.config/gpverse/chiave (la salva client/salva_chiave.py).
Non va scritta nel codice né in una pagina web o in un'app da distribuire: chiunque potrebbe leggerla.
"""
import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

SERVIZIO = os.getenv("GPVERSE_SERVIZIO", "https://gpverse-graphics.onrender.com").rstrip("/")


class ErroreGrafica(RuntimeError):
    """`codice`: 401 chiave, 422 parametri, 429 quota gratuita finita, 503 occupato (riprovare), 0 non raggiungibile."""
    def __init__(self, codice, messaggio):
        super().__init__(messaggio); self.codice = codice


def _chiave():
    f = Path("~/.config/gpverse/chiave").expanduser()
    k = os.getenv("GPVERSE_CHIAVE", "").strip() or (f.read_text(encoding="utf-8").strip() if f.exists() else "")
    if not k:
        raise ErroreGrafica(401, "Manca la chiave: imposta GPVERSE_CHIAVE oppure esegui client/salva_chiave.py")
    return k


def crea(cosa, cartella, attesa=600, **parametri):
    """cosa: ui_kit, icon, logo, illustration, portraits, character, creature, object, background. Restituisce {nome: percorso del file salvato}."""
    r = urllib.request.Request(f"{SERVIZIO}/v1/generate_{cosa}", data=json.dumps(parametri).encode(), method="POST",
                               headers={"Content-Type": "application/json", "X-GPverse-Chiave": _chiave(), "User-Agent": "gpverse-app"})
    try:
        with urllib.request.urlopen(r, timeout=attesa) as x:
            dati = json.load(x)
    except urllib.error.HTTPError as e:
        testo = e.read().decode("utf-8", "replace")
        try:
            testo = json.loads(testo)["detail"]
        except (ValueError, KeyError, TypeError):
            pass
        raise ErroreGrafica(e.code, testo if isinstance(testo, str) else json.dumps(testo, ensure_ascii=False)) from None
    except OSError as e:
        raise ErroreGrafica(0, f"Servizio non raggiungibile: {e}") from None
    gruppi = [g for g in (dati, dati.get("file"), dati.get("svg")) if isinstance(g, dict)]
    cart, salvati = Path(cartella), {}
    cart.mkdir(parents=True, exist_ok=True)
    for nome, f in (v for g in gruppi for v in g.items()):
        if isinstance(f, dict) and f.get("dati_base64"):
            p = cart / re.split(r"[/\\]", f["percorso"])[-1]
            p.write_bytes(base64.b64decode(f["dati_base64"])); salvati[nome] = str(p)
    return salvati
