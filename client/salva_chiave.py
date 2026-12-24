"""Chiede la chiave di accesso senza mostrarla, controlla che funzioni e la salva in un file leggibile solo da te."""
import getpass
import os
import re

from comune import FILE_CHIAVE, chiedi

print("Incolla la GPVERSE_CHIAVE (quella impostata su Render) e premi Invio. Non si vede mentre la incolli: è normale.")
chiave = re.sub(r"^GPVERSE_CHIAVE\s*=\s*", "", getpass.getpass("Chiave: ").strip()).strip("\"' ")
if not chiave or not chiave.isascii() or any(c.isspace() for c in chiave):
    raise SystemExit("Chiave vuota o non valida: non ho salvato niente.")
print("Controllo con il servizio (se dormiva serve circa un minuto)…")
try:
    stato, _ = chiedi("/v1/lavori/controllo.zip", chiave)      # lavoro inesistente: 404 = chiave giusta, 401 = sbagliata. Non costa neuroni
except OSError as e:
    raise SystemExit(f"Il servizio non risponde ({e}): non ho salvato niente. Riprova tra un minuto.")
if stato == 401:
    raise SystemExit("La chiave è sbagliata: non ho salvato niente.")
if stato != 404:
    raise SystemExit(f"Risposta inattesa dal servizio ({stato}): non ho salvato niente.")
FILE_CHIAVE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
prov = FILE_CHIAVE.with_name(FILE_CHIAVE.name + ".nuova")
prov.unlink(missing_ok=True)
with os.fdopen(os.open(prov, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
    f.write(chiave + "\n")
prov.replace(FILE_CHIAVE)
print(f"Fatto: la chiave funziona ed è salvata in {FILE_CHIAVE}, leggibile solo da te.")
