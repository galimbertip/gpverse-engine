"""CLI:  python -m service.cli personaggio "descrizione" [--stile cartoon] [--angolazioni 4] [--fotogrammi 4]
                                          [--animazione camminata] [--seed 7] [--palette "#141414,#f4f4f4"]
       python -m service.cli quota"""
from __future__ import annotations

import argparse
import json
import sys

from . import NOME, VERSIONE
from .character import generate_character
from .models import RichiestaPersonaggio
from .quota import REGISTRO, PianoNonGratuito, QuotaEsaurita


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gpverse-graphics", description=f"{NOME} {VERSIONE}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("personaggio", help="generate_character")
    p.add_argument("descrizione")
    p.add_argument("--stile", default="cartoon"); p.add_argument("--angolazioni", type=int, default=4, choices=[1, 2, 4, 8])
    p.add_argument("--fotogrammi", type=int, default=4); p.add_argument("--animazione", default="camminata")
    p.add_argument("--seed", type=int); p.add_argument("--palette"); p.add_argument("--riferimento-stile"); p.add_argument("--cella", type=int, default=128)
    sub.add_parser("quota", help="quota gratuita di oggi")
    a = ap.parse_args(argv)
    if a.cmd == "quota":
        print(json.dumps(REGISTRO.stato(), indent=1, ensure_ascii=False)); return 0
    try:
        req = RichiestaPersonaggio(descrizione=a.descrizione, stile=a.stile, angolazioni=a.angolazioni, fotogrammi=a.fotogrammi, animazione=a.animazione,
                                   seed=a.seed, palette=a.palette.split(",") if a.palette else None, riferimento_stile=a.riferimento_stile, cella=a.cella)
        r = generate_character(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        print(f"STOP — {e}", file=sys.stderr); return 2
    print(json.dumps({"sprite_sheet": r.sprite_sheet.percorso, "json": r.json_dati.percorso, "anteprima": r.anteprima.percorso, "gif": r.anteprima_gif.percorso,
                      "neuroni": r.metadati["generazione"]["neuroni"], "quota_rimasta": r.quota["neuroni_rimasti"]}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
