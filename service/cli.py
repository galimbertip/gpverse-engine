"""CLI:  python -m service.cli personaggio "descrizione" [--stile cartoon] [--angolazioni 4] [--fotogrammi 4]
                                          [--animazione camminata] [--seed 7] [--palette "#141414,#f4f4f4"]
       python -m service.cli oggetto "pallone da calcio bianco e nero" [--vista frontale] [--formato auto] [--rotazione 12] [--varianti 1] [--lato 256]
       python -m service.cli creatura "cane marrone con collare rosso" [--animazione corsa] [--angolazioni 2] [--fotogrammi 4] [--cella 256]
       python -m service.cli kit "gioco di calcio allegro" [--stile cartoon] [--palette "#1fa34a,#ffc93c"] [--modo scuro] [--icone cuore,moneta]
       python -m service.cli icona cuore [--stile pixel] [--colore "#e23b4a"] [--lato 64]
       python -m service.cli quota"""
from __future__ import annotations

import argparse
import json
import sys

from . import NOME, VERSIONE
from .character import generate_character
from .creature import generate_creature
from .illustrazioni import generate_illustration
from .logo import generate_logo
from .ritratti import generate_portraits
from .models import RichiestaRitratti, RichiestaCreatura, RichiestaIcona, RichiestaIllustrazione, RichiestaKit, RichiestaLogo, RichiestaOggetto, RichiestaPersonaggio
from .oggetti import generate_object
from .quota import REGISTRO, PianoNonGratuito, QuotaEsaurita
from .ui_kit import generate_icon, generate_ui_kit


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gpverse-graphics", description=f"{NOME} {VERSIONE}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("personaggio", help="generate_character")
    p.add_argument("descrizione")
    p.add_argument("--stile", default="cartoon"); p.add_argument("--angolazioni", type=int, default=4, choices=[1, 2, 4, 8])
    p.add_argument("--fotogrammi", type=int, default=4); p.add_argument("--animazione", default="camminata")
    p.add_argument("--seed", type=int); p.add_argument("--palette"); p.add_argument("--riferimento-stile"); p.add_argument("--cella", type=int, default=128)
    p.add_argument("--personaggio", help="riferimento.png di un personaggio già generato"); p.add_argument("--solo-vista", choices=["lato", "fronte"])
    o = sub.add_parser("oggetto", help="generate_object")
    o.add_argument("descrizione"); o.add_argument("--stile", default="cartoon"); o.add_argument("--vista", default="frontale", choices=["frontale", "tre_quarti", "laterale", "dall_alto"])
    o.add_argument("--formato", default="auto", choices=["auto", "quadrato", "largo", "alto"]); o.add_argument("--varianti", type=int, default=1)
    o.add_argument("--rotazione", type=int, default=1, choices=[1, 8, 12, 16]); o.add_argument("--lato", type=int, default=256)
    o.add_argument("--seed", type=int); o.add_argument("--palette"); o.add_argument("--riferimento-stile")
    q = sub.add_parser("creatura", help="generate_creature")
    q.add_argument("descrizione"); q.add_argument("--stile", default="cartoon"); q.add_argument("--animazione", default="corsa", choices=["fermo", "camminata", "corsa", "volo"]); q.add_argument("--colore-ali")
    q.add_argument("--angolazioni", type=int, default=2, choices=[2, 4]); q.add_argument("--fotogrammi", type=int, default=4, choices=[4, 8]); q.add_argument("--cella", type=int, default=256)
    q.add_argument("--seed", type=int); q.add_argument("--palette"); q.add_argument("--riferimento-stile")
    k = sub.add_parser("kit", help="generate_ui_kit (zero neuroni)")
    k.add_argument("descrizione"); k.add_argument("--stile", default="cartoon"); k.add_argument("--palette"); k.add_argument("--icone"); k.add_argument("--seed", type=int)
    k.add_argument("--modo", default="auto", choices=["auto", "chiaro", "scuro"])
    i = sub.add_parser("icona", help="generate_icon (zero neuroni)")
    i.add_argument("nome"); i.add_argument("--stile", default="cartoon"); i.add_argument("--colore"); i.add_argument("--colore-linea"); i.add_argument("--lato", type=int, default=64)
    l = sub.add_parser("logo", help="generate_logo")
    l.add_argument("nome"); l.add_argument("--simbolo"); l.add_argument("--immagine-simbolo"); l.add_argument("--motto"); l.add_argument("--contesto"); l.add_argument("--disposizione", default="auto")
    l.add_argument("--forma", default="scudo"); l.add_argument("--carattere", default="auto"); l.add_argument("--effetto", default="auto"); l.add_argument("--stile", default="cartoon"); l.add_argument("--palette"); l.add_argument("--seed", type=int)
    q = sub.add_parser("illustrazione", help="generate_illustration")
    q.add_argument("descrizione", nargs="?"); q.add_argument("--immagine"); q.add_argument("--titolo"); q.add_argument("--sottotitolo"); q.add_argument("--formato", default="orizzontale"); q.add_argument("--inquadratura", default="auto")
    q.add_argument("--varianti", type=int, default=1); q.add_argument("--soggetto", action="append"); q.add_argument("--posizione-titolo", default="auto"); q.add_argument("--carattere", default="auto"); q.add_argument("--effetto", default="auto")
    q.add_argument("--stile", default="cartoon"); q.add_argument("--palette"); q.add_argument("--seed", type=int); q.add_argument("--riferimento-stile")
    v = sub.add_parser("ritratti", help="generate_portraits")
    v.add_argument("sesso", choices=["uomo", "donna"]); v.add_argument("--eta", default="8,18,42,72")
    for nome, base in (("carnagione", "chiara"), ("capelli", "castani"), ("taglio", "corti"), ("occhi", "scuri"), ("viso", "ovale"), ("naso", "dritto"), ("stile", "fotografico"), ("segni", "")):
        v.add_argument(f"--{nome}", default=base)
    v.add_argument("--origine"); v.add_argument("--lato", type=int, default=256); v.add_argument("--non-rifare", action="store_true"); v.add_argument("--seed", type=int)
    sub.add_parser("quota", help="quota gratuita di oggi")
    a = ap.parse_args(argv)
    if a.cmd == "quota":
        print(json.dumps(REGISTRO.stato(), indent=1, ensure_ascii=False)); return 0
    if a.cmd in ("kit", "icona"):
        try:
            if a.cmd == "kit":
                r = generate_ui_kit(RichiestaKit(descrizione=a.descrizione, stile=a.stile, palette=a.palette.split(",") if a.palette else None, modo=a.modo,
                                                 icone=a.icone.split(",") if a.icone else None, seed=a.seed))
            else:
                r = generate_icon(RichiestaIcona(nome=a.nome, stile=a.stile, colore=a.colore, colore_linea=a.colore_linea, lato=a.lato))
        except ValueError as e:
            print(f"ERRORE — {e}", file=sys.stderr); return 2
        print(json.dumps({n: f.percorso for n, f in r.file.items()}, indent=1, ensure_ascii=False))
        return 0
    if a.cmd in ("oggetto", "creatura", "logo", "illustrazione", "ritratti"):
        try:
            if a.cmd == "ritratti":
                r = generate_portraits(RichiestaRitratti(sesso=a.sesso, eta=[int(e) for e in a.eta.split(",")], carnagione=a.carnagione, origine=a.origine, capelli=a.capelli, taglio=a.taglio, occhi=a.occhi, viso=a.viso, naso=a.naso,
                                                         segni=[s for s in a.segni.split(",") if s], stile=a.stile, lato=a.lato, rifai=not a.non_rifare, seed=a.seed))
            elif a.cmd == "illustrazione":
                r = generate_illustration(RichiestaIllustrazione(descrizione=a.descrizione, immagine=a.immagine, titolo=a.titolo, sottotitolo=a.sottotitolo, formato=a.formato, inquadratura=a.inquadratura, varianti=a.varianti,
                                                                 soggetti=a.soggetto, posizione_titolo=a.posizione_titolo, carattere=a.carattere, effetto=a.effetto, stile=a.stile,
                                                                 palette=a.palette.split(",") if a.palette else None, seed=a.seed, riferimento_stile=a.riferimento_stile))
            elif a.cmd == "logo":
                r = generate_logo(RichiestaLogo(nome=a.nome, simbolo=a.simbolo, immagine_simbolo=a.immagine_simbolo, motto=a.motto, contesto=a.contesto, disposizione=a.disposizione, forma=a.forma,
                                                carattere=a.carattere, effetto=a.effetto, stile=a.stile, palette=a.palette.split(",") if a.palette else None, seed=a.seed))
            elif a.cmd == "creatura":
                r = generate_creature(RichiestaCreatura(colore_ali=a.colore_ali, descrizione=a.descrizione, stile=a.stile, animazione=a.animazione, angolazioni=a.angolazioni, fotogrammi=a.fotogrammi, cella=a.cella,
                                                        seed=a.seed, palette=a.palette.split(",") if a.palette else None, riferimento_stile=a.riferimento_stile))
            else:
                r = generate_object(RichiestaOggetto(descrizione=a.descrizione, stile=a.stile, vista=a.vista, formato=a.formato, varianti=a.varianti, rotazione=a.rotazione,
                                                     lato=a.lato, seed=a.seed, palette=a.palette.split(",") if a.palette else None, riferimento_stile=a.riferimento_stile))
        except (QuotaEsaurita, PianoNonGratuito) as e:
            print(f"STOP — {e}", file=sys.stderr); return 2
        except (RuntimeError, ValueError) as e:
            print(f"ERRORE — {e}", file=sys.stderr); return 2
        print(json.dumps({**{n: f.percorso for n, f in r.file.items()}, "neuroni": r.metadati["generazione"]["neuroni"], "quota_rimasta": r.quota["neuroni_rimasti"]}, indent=1, ensure_ascii=False))
        return 0
    try:
        req = RichiestaPersonaggio(personaggio=a.personaggio, solo_vista=a.solo_vista, descrizione=a.descrizione, stile=a.stile, angolazioni=a.angolazioni, fotogrammi=a.fotogrammi, animazione=a.animazione,
                                   seed=a.seed, palette=a.palette.split(",") if a.palette else None, riferimento_stile=a.riferimento_stile, cella=a.cella)
        r = generate_character(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        print(f"STOP — {e}", file=sys.stderr); return 2
    print(json.dumps({"sprite_sheet": r.sprite_sheet.percorso, "json": r.json_dati.percorso, "anteprima": r.anteprima.percorso, "gif": r.anteprima_gif.percorso,
                      "neuroni": r.metadati["generazione"]["neuroni"], "quota_rimasta": r.quota["neuroni_rimasti"]}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
