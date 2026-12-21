"""Configurazione da variabili d'ambiente (o file .env nella cartella del progetto)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent


def _carica_env() -> None:
    """Credenziali SOLO da variabili d'ambiente (hosting) o da un file personale FUORI dal repository:
    ~/.config/gpverse/cloudflare.env (permessi 600). Nessun file di credenziali dentro il progetto."""
    f = Path(os.getenv("GPVERSE_CREDENZIALI", str(Path.home() / ".config" / "gpverse" / "cloudflare.env")))
    if not f.exists() or RADICE in f.resolve().parents:
        return
    for riga in f.read_text(encoding="utf-8").splitlines():
        riga = riga.strip()
        if not riga or riga.startswith("#") or "=" not in riga:
            continue
        k, v = riga.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_carica_env()


@dataclass(frozen=True)
class Config:
    cf_account_id: str = os.getenv("CF_ACCOUNT_ID", "")
    cf_api_token: str = os.getenv("CF_API_TOKEN", "")
    # modello immagini: FLUX.2 klein 4B (Apache 2.0, accetta immagini di riferimento)
    modello_immagini: str = os.getenv("GPVERSE_MODELLO_IMMAGINI", "@cf/black-forest-labs/flux-2-klein-4b")
    # modello di testo per tradurre/precisare la descrizione (pochi neuroni)
    modello_testo: str = os.getenv("GPVERSE_MODELLO_TESTO", "@cf/meta/llama-3.1-8b-instruct-fp8-fast")
    # tetto giornaliero di neuroni: la quota gratuita è 10.000, teniamo un margine
    tetto_neuroni: float = float(os.getenv("GPVERSE_TETTO_NEURONI", "9000"))
    cartella_output: Path = Path(os.getenv("GPVERSE_OUTPUT", str(RADICE / "output")))
    # scontorno: "auto" (modello AI se installato, altrimenti a colore), "ai", "colore"
    scontorno: str = os.getenv("GPVERSE_SCONTORNO", "auto")
    timeout_s: float = float(os.getenv("GPVERSE_TIMEOUT", "120"))

    def pronta(self) -> bool:
        return bool(self.cf_account_id and self.cf_api_token)


CONFIG = Config()
