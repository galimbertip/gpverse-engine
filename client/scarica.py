"""Scarica nel progetto tutti i file di un lavoro appena generato.

    python3 scarica.py <id del lavoro> <cartella di destinazione>
Il servizio non conserva i file: va usato subito dopo la generazione.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

from comune import chiedi, leggi_chiave

if len(sys.argv) != 3:
    raise SystemExit(__doc__)
lavoro, dove = sys.argv[1].removesuffix(".zip"), Path(sys.argv[2]).expanduser()
if not re.fullmatch(r"[A-Za-z0-9_-]+", lavoro):
    raise SystemExit("Id del lavoro non valido.")
stato, dati = chiedi(f"/v1/lavori/{lavoro}.zip", leggi_chiave())
if stato == 401:
    raise SystemExit("Chiave mancante o sbagliata: esegui salva_chiave.py")
if stato == 404:
    raise SystemExit("Il lavoro non c'è più: il server si è riavviato. Va generato di nuovo.")
if stato != 200:
    raise SystemExit(f"Il servizio ha risposto {stato}.")
base = dove.resolve()
with zipfile.ZipFile(io.BytesIO(dati)) as z:
    for v in z.infolist():
        if v.is_dir():
            continue
        f = (base / v.filename).resolve()
        if not f.is_relative_to(base):
            raise SystemExit(f"Percorso non ammesso nello ZIP: {v.filename}")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(z.read(v))
        print(f)
