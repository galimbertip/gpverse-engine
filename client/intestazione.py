"""Per Claude Code (headersHelper in .mcp.json): scrive l'intestazione con la chiave, che così non compare in nessun file di progetto."""
import json
import sys

from comune import FILE_CHIAVE, leggi_chiave

chiave = leggi_chiave()
if not chiave:
    print(f"Manca la chiave in {FILE_CHIAVE}: esegui salva_chiave.py", file=sys.stderr)
    raise SystemExit(1)
print(json.dumps({"X-GPverse-Chiave": chiave}))
