"""generate_ui_kit e generate_icon: grafica per interfacce, procedurale (SVG/CSS) su un design system.

Il kit contiene: CSS con i token, pagina HTML dimostrativa, pezzi SVG e PNG dei componenti (senza testo, con
i margini 9-slice nel JSON per usarli in un motore di gioco), icone, anteprima e metadati. Zero neuroni.
"""
from __future__ import annotations

import html
import io
import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

import resvg_py
from PIL import Image, ImageDraw, ImageFont

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _slug
from .config import CONFIG
from .icone import ICONE, disegno_icona, trova_icona
from .models import FileAsset, RichiestaIcona, RichiestaKit, RisultatoIcona, RisultatoKit
from .quota import REGISTRO
from .tema import contrasto, costruisci_colori, mescola, stile_ui, testo_su

STATI = ("normale", "sopra", "premuto", "spento")
VARIANTI = ("primario", "secondario", "accento", "pericolo")
TIPI_FILE = {".svg": "image/svg+xml", ".png": "image/png", ".css": "text/css", ".html": "text/html", ".json": "application/json"}


def rasterizza(svg: str, zoom: float = 1) -> Image.Image:
    # i nostri SVG non contengono testo: niente caratteri di sistema, quindi stesso risultato su ogni computer
    return Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, zoom=zoom, skip_system_fonts=True)))).convert("RGBA")


def _svg(w: float, h: float, corpo: str, extra: str = "") -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}"{extra}>{corpo}</svg>'


# ---- forme -------------------------------------------------------------------------------------
def _forma(x: float, y: float, w: float, h: float, r: float, pixel: bool, attr: str) -> str:
    if pixel:   # angoli a gradino di 4 px
        g = 4
        return (f'<path d="M{x + g:g} {y:g}H{x + w - g:g}V{y + g:g}H{x + w:g}V{y + h - g:g}H{x + w - g:g}V{y + h:g}H{x + g:g}V{y + h - g:g}'
                f'H{x:g}V{y + g:g}H{x + g:g}Z" shape-rendering="crispEdges" {attr}/>')
    r = max(0, min(r, w / 2, h / 2))
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" {attr}/>'


def _sfumatura(base: str, S: dict) -> tuple[str, str]:
    """Colore in alto e in basso, senza mai rendere illeggibile il testo scelto sopra."""
    q = S["sfuma"]
    while True:
        alto, basso = mescola(base, "#ffffff", q * 0.8), mescola(base, "#000000", q)
        t = testo_su(base)
        if q <= 0.01 or min(contrasto(t, alto), contrasto(t, basso)) >= min(4.5, contrasto(t, base)):
            return (alto, basso) if q > 0.01 else (base, base)
        q -= 0.02


def _colore_stato(base: str, stato: str, C: dict) -> str:
    t = testo_su(base)
    if stato == "sopra":    # si allontana dal colore del testo: il contrasto può solo crescere
        return mescola(base, "#000000" if t == "#ffffff" else "#ffffff", 0.12)
    if stato == "premuto":
        return mescola(base, "#000000" if t == "#ffffff" else "#ffffff", 0.2)
    if stato == "spento":
        return mescola(base, C["superficie_2"], 0.72)
    return base


def margine(S: dict) -> int:
    return {"morbida": 10, "netta": 8}.get(S["ombra"], 4)


def scatola(w: float, h: float, base: str, C: dict, stile: str, S: dict, stato: str = "normale", rilievo: bool = True, punti: bool | None = None,
            raggio: float | None = None, incavo: bool = False) -> str:
    """Una superficie dello stile (bottone, pannello, casella…) grande w×h compreso il rilievo, da mettere in (0,0)."""
    px = stile == "pixel"
    b, r = S["bordo"], S["raggio"] if raggio is None else raggio
    d = S["spessore"] if rilievo and not incavo else 0
    giu = d - 1 if stato == "premuto" and d else 0
    if px and giu:
        giu = 4
    base = _colore_stato(base, stato, C)
    alto, basso = (base, base) if incavo else _sfumatura(base, S)
    fh = h - d
    uid = "g" + uuid.uuid5(uuid.NAMESPACE_OID, f"{w}{h}{base}{stato}{r}{rilievo}{punti}{incavo}{stile}").hex[:8]
    o, defs = [], []
    cont = C["contorno"] if stato != "spento" else mescola(C["contorno"], C["superficie"], 0.45)
    if not incavo and stato != "spento":
        if S["ombra"] == "netta":
            k = 1.5 if stato == "premuto" else 5
            o.append(_forma(k, k, w, h, r, px, f'fill="{cont}"'))
        elif S["ombra"] == "morbida" and stato != "premuto":
            for i, op in ((6, 0.06), (4, 0.09), (2, 0.13)):
                o.append(_forma(-i / 2, 2, w + i, h + i / 2, r + i / 2, px, f'fill="#000" fill-opacity="{op}"'))
    if d:   # fianco: contorno + versione scura del colore
        o.append(_forma(0, giu, w, h - giu, r, px, f'fill="{cont}"'))
        o.append(_forma(b, giu + b, w - 2 * b, h - giu - 2 * b, r - b, px, f'fill="{mescola(base, "#000000", 0.38)}"'))
    if alto != basso:
        defs.append(f'<linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{alto}"/><stop offset="1" stop-color="{basso}"/></linearGradient>')
    pieno = f"url(#{uid})" if alto != basso else base
    # contorno come forma esterna + interno: niente bordi a cavallo dei pixel
    o.append(_forma(0, giu, w, fh, r, px, f'fill="{cont}"'))
    o.append(_forma(b, giu + b, w - 2 * b, fh - 2 * b, r - b, px, f'fill="{pieno}"'))
    iw, ih, ir = w - 2 * b, fh - 2 * b, max(0, r - b)
    if S["punti"] if punti is None else punti:
        defs.append(f'<pattern id="{uid}p" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3"/><circle cx="6" cy="6" r="1.3"/></pattern>'
                    f'<linearGradient id="{uid}q" x1="0" y1="0" x2="0" y2="1"><stop offset=".45" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>'
                    f'<mask id="{uid}m"><rect x="{b}" y="{giu + b}" width="{iw:g}" height="{ih:g}" fill="url(#{uid}q)"/></mask>')
        o.append(f'<g fill="{cont}" fill-opacity=".16" mask="url(#{uid}m)">' + _forma(b, giu + b, iw, ih, ir, px, f'style="fill:url(#{uid}p)"') + "</g>")
    if px and not incavo:   # luce in alto e ombra in basso, a blocchi
        o.append(f'<path d="M{b + 4} {giu + b}H{w - b - 4:g}v4H{b + 4}Z" fill="#fff" fill-opacity=".34" shape-rendering="crispEdges"/>'
                 f'<path d="M{b + 4} {giu + fh - b - 4:g}H{w - b - 4:g}v4H{b + 4}Z" fill="#000" fill-opacity=".2" shape-rendering="crispEdges"/>')
    if S["lucido"] and not incavo and stato != "spento" and rilievo:
        # riflesso solo nella fascia alta, sopra il testo: non ne cambia il contrasto
        hh = min(ih * 0.2, 9)
        o.append(_forma(b + max(4, ir * 0.55), giu + b + 3, iw - 2 * max(4, ir * 0.55), hh, hh / 2, False, f'fill="#fff" fill-opacity="{S["lucido"] + .12:g}"'))
    if S["luce"] and not incavo:
        o.append(f'<path d="M{b + ir:g} {giu + b + .75:g}H{w - b - ir:g}" stroke="#fff" stroke-opacity=".5" stroke-width="1.5"/>')
    if S["filo"] and not incavo:
        i = b + 3
        o.append(_forma(i, giu + i, w - 2 * i, fh - 2 * i, r - i, px, f'fill="none" stroke="{C["accento"]}" stroke-opacity=".75" stroke-width="1.2"'))
    if incavo:
        o.append(_forma(b, b, iw, min(5, ih / 2), min(ir, 2.5), px, 'fill="#000" fill-opacity=".18"'))
    return (f"<defs>{''.join(defs)}</defs>" if defs else "") + "".join(o)


# ---- icone -------------------------------------------------------------------------------------
def icona_corpo(nome: str, corpo: str, linea: str, stile: str, S: dict, spessore: float | None = None) -> str:
    """Contenuto 24×24. Nello stile pixel l'icona è ridisegnata su una griglia di 16 quadretti."""
    if stile != "pixel":
        return disegno_icona(nome, corpo, linea, spessore or S["icona"], S["tondo"])
    d = disegno_icona(nome, "#ff0000", "#0000ff", 2.1, False)
    im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=_svg(24, 24, d), width=16, height=16, skip_system_fonts=True)))).convert("RGBA")
    p, u, tr = im.load(), 1.5, {"f": [], "l": []}
    for y in range(16):
        x = 0
        while x < 16:
            r, _, b, a = p[x, y]
            tipo = None if a < 110 else "l" if b >= r * 0.8 else "f"
            x0 = x
            while x < 16 and (None if p[x, y][3] < 110 else "l" if p[x, y][2] >= p[x, y][0] * 0.8 else "f") == tipo:
                x += 1
            if tipo:
                tr[tipo].append(f"M{x0 * u:g} {y * u:g}h{(x - x0) * u:g}v{u}h{-(x - x0) * u:g}Z")
    return '<g shape-rendering="crispEdges">' + "".join(f'<path d="{"".join(v)}" fill="{c}"/>' for v, c in ((tr["f"], corpo), (tr["l"], linea)) if v) + "</g>"


def _icona_in(nome: str, x: float, y: float, lato: float, corpo: str, linea: str, stile: str, S: dict) -> str:
    return f'<g transform="translate({x:g} {y:g}) scale({lato / 24:g})">{icona_corpo(nome, corpo, linea, stile, S)}</g>'


# ---- pezzi del kit -----------------------------------------------------------------------------
def pezzi(C: dict, stile: str, S: dict) -> dict[str, dict]:
    """Ogni pezzo: svg, misure e margini 9-slice (sinistra, alto, destra, basso) per allungarlo senza deformare gli angoli."""
    m = margine(S)
    b, r, d = S["bordo"], S["raggio"], S["spessore"]

    def pezzo(w, h, dentro, taglio=None, mg=m):
        W, H = w + 2 * mg, h + 2 * mg
        k = int(mg + max(r, b + 4) + 3)
        kx = min(k, W // 2 - 2)
        t = taglio or [kx, min(k, H // 2 - 2), kx, min(k + d, H // 2 - 2)]
        return {"svg": _svg(W, H, f'<g transform="translate({mg} {mg})">{dentro}</g>'), "larghezza": W, "altezza": H, "margine_trasparente": mg, "nove_fette": [int(x) for x in t]}
    P: dict[str, dict] = {}
    for v in VARIANTI:
        for s in STATI:
            P[f"bottone_{v}_{s}"] = pezzo(192, 56, scatola(192, 56, C[v], C, stile, S, s))
    for s in STATI:
        P[f"bottone_icona_{s}"] = pezzo(56, 56, scatola(56, 56, C["primario"], C, stile, S, s))
    P["pannello"] = pezzo(320, 220, scatola(320, 220, C["superficie"], C, stile, {**S, "sfuma": min(S["sfuma"], 0.06), "lucido": 0}, rilievo=False, punti=False))
    # finestra: pannello con la testata colorata
    th = 52
    corpo = scatola(320, 240, C["superficie"], C, stile, {**S, "sfuma": min(S["sfuma"], 0.06), "lucido": 0, "filo": False}, rilievo=False, punti=False)
    a, z = _sfumatura(C["primario"], S)
    dentro = _forma(b, b, 320 - 2 * b, 240 - 2 * b, r - b, stile == "pixel", "")
    testa = (f'<defs><clipPath id="ft">{dentro}</clipPath><linearGradient id="fg" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{z}"/></linearGradient></defs>'
             f'<g clip-path="url(#ft)"><rect width="320" height="{th}" fill="url(#fg)"/><rect y="{th - b:g}" width="320" height="{b:g}" fill="{C["contorno"]}"/></g>')
    P["finestra"] = pezzo(320, 240, corpo + testa, [m + r + b + 4, m + th + 4, m + r + b + 4, m + r + b + 4])
    P["finestra"]["altezza_testata"] = th
    P["casella"] = pezzo(72, 72, scatola(72, 72, C["incavo"], C, stile, S, incavo=True, raggio=min(r, 14)))
    P["casella_scelta"] = pezzo(72, 72, scatola(72, 72, C["incavo"], {**C, "contorno": C["accento"]}, stile, S, incavo=True, raggio=min(r, 14)))
    rb = min(r, 14)
    P["barra_fondo"] = pezzo(240, 28, scatola(240, 28, C["incavo"], C, stile, S, incavo=True, raggio=rb))
    for n in ("pericolo", "primario", "accento", "successo"):
        # riempimento: va dentro barra_fondo, rientrato del bordo; la larghezza segue il valore
        a, z = _sfumatura(C[n], {**S, "sfuma": max(S["sfuma"], 0.12) if stile not in ("pixel", "fumetto") else 0})
        W, H = 240 - 2 * b, 28 - 2 * b
        g = f'<defs><linearGradient id="r" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{z}"/></linearGradient></defs>'
        luce = _forma(3, 3, W - 6, max(2, H * 0.2), 2, False, 'fill="#fff" fill-opacity=".32"' + (' shape-rendering="crispEdges"' if stile == "pixel" else ""))
        k = int(min(rb, H / 2)) + 1
        P[f"barra_{n}"] = pezzo(W, H, g + _forma(0, 0, W, H, rb - b, False, 'fill="url(#r)"') + luce, [k, int(H // 2 - 1), k, int(H // 2 - 1)], 0)
        P[f"barra_{n}"]["rientro"] = b
    P["etichetta"] = pezzo(96, 32, scatola(96, 32, C["accento"], C, stile, {**S, "ombra": "", "lucido": 0, "filo": False, "luce": False}, rilievo=False, punti=False, raggio=min(r, 16)))
    for acceso in (False, True):
        fondo = scatola(68, 36, C["successo"] if acceso else C["incavo"], C, stile, S, incavo=True, raggio=0 if stile == "pixel" else 18)
        q = 68 - 36 if acceso else 0
        man = _forma(q + b + 2, b + 2, 36 - 2 * b - 4, 36 - 2 * b - 4, 99, stile == "pixel", f'fill="#ffffff" stroke="{C["contorno"]}" stroke-width="1"')
        P["interruttore_acceso" if acceso else "interruttore_spento"] = pezzo(68, 36, fondo + man)
        P["interruttore_acceso" if acceso else "interruttore_spento"]["nove_fette"] = None
    return P


# ---- CSS ---------------------------------------------------------------------------------------
def crea_css(C: dict, stile: str, S: dict) -> str:
    px, d, b = stile == "pixel", S["spessore"], S["bordo"]
    sf = {v: _sfumatura(C[v], S) for v in VARIANTI}
    st = {v: {s: _colore_stato(C[v], s, C) for s in STATI} for v in VARIANTI}
    var = "\n".join(f"  --gp-{k.replace('_', '-')}: {v};" for k, v in C.items())
    # rilievo e ombra come liste di box-shadow, così lo stato "premuto" li riduce davvero
    ombra = {"morbida": "0 6px 14px rgb(0 0 0 / .28)", "netta": "5px 5px 0 var(--gp-contorno)"}.get(S["ombra"], "")
    luci = []
    if px:
        luci += ["inset 0 4px 0 rgb(255 255 255 / .34)", "inset 0 -4px 0 rgb(0 0 0 / .2)"]
    if S["luce"]:
        luci.append("inset 0 1.5px 0 rgb(255 255 255 / .5)")
    if S["filo"]:
        luci += ["inset 0 0 0 3px var(--gp-f)", "inset 0 0 0 4.2px color-mix(in srgb, var(--gp-accento) 75%, transparent)"]
    fianco = []
    if px:   # contorno a gradini fatto di ombre: bordo CSS nullo
        fianco = ["0 -4px 0 var(--gp-contorno)", "0 4px 0 var(--gp-contorno)", "-4px 0 0 var(--gp-contorno)", "4px 0 0 var(--gp-contorno)", "0 8px 0 var(--gp-contorno)"]
    elif d:
        fianco = [f"0 {d:g}px 0 var(--gp-contorno)"]
    norm = ", ".join(luci + fianco + ([ombra] if ombra else [])) or "none"
    prem = ", ".join(luci + (fianco[:4] if px else ["0 1px 0 var(--gp-contorno)"] if d else []) + (["1.5px 1.5px 0 var(--gp-contorno)"] if S["ombra"] == "netta" else [])) or "none"
    spos = 4 if px else d - 1 if d else 3.5 if S["ombra"] == "netta" else 1
    pann = ", ".join((fianco[:4] if px else []) + ([ombra] if ombra else [])) or "none"
    if S["filo"]:
        pann = "inset 0 0 0 3px var(--gp-superficie), inset 0 0 0 4.2px color-mix(in srgb, var(--gp-accento) 75%, transparent)" + (f", {ombra}" if ombra else "")
    bordo = "0" if px else f"{b:g}px solid var(--gp-contorno)"
    marg = "margin: 4px;" if px else ""
    punti = ("background-image: radial-gradient(circle at 2px 2px, rgb(0 0 0 / .16) 1.3px, transparent 1.6px), radial-gradient(circle at 6px 6px, rgb(0 0 0 / .16) 1.3px, transparent 1.6px); "
             "background-size: 8px 8px;") if S["punti"] else ""
    varianti = "\n".join(
        f".gp-bottone--{v} {{ --gp-f: {C[v]}; --gp-a: {sf[v][0]}; --gp-z: {sf[v][1]}; --gp-sopra: {st[v]['sopra']}; --gp-premuto: {st[v]['premuto']}; "
        f"--gp-spento: {st[v]['spento']}; --gp-t: {testo_su(C[v])}; --gp-ts: {testo_su(st[v]['spento'])}; }}" for v in VARIANTI)
    lucido = (f".gp-bottone::before {{ content: \"\"; position: absolute; top: 3px; left: 10px; right: 10px; height: min(18%, 9px); border-radius: 9px; "
              f"background: rgb(255 255 255 / {S['lucido'] + .12:g}); pointer-events: none; }}\n.gp-bottone:disabled::before {{ display: none; }}\n") if S["lucido"] else ""
    ri = "0" if px else f"{min(S['raggio'], 14):g}px"
    return f"""/* {FIRMA}
   Firma: {FIRMA_CODIFICATA}
   Stile: {stile}. Cambia i token qui sotto per ritoccare tutto il kit. I caratteri citati sono facoltativi: se mancano si usa il successivo. */
:root, .gp {{
{var}
  --gp-raggio: {S['raggio']}px;
  --gp-raggio-piccolo: {ri};
  --gp-bordo: {b:g}px;
  --gp-spazio: 8px;
  --gp-font: {S['font']};
}}
.gp {{ font-family: var(--gp-font); font-size: 16px; line-height: 1.45; color: var(--gp-testo); background: var(--gp-sfondo); }}
.gp *, .gp *::before {{ box-sizing: border-box; }}
.gp-icona {{ width: 1.5em; height: 1.5em; flex: none; vertical-align: middle; overflow: visible; --gp-corpo: var(--gp-accento); }}

/* bottoni */
.gp-bottone {{ position: relative; display: inline-flex; align-items: center; justify-content: center; gap: var(--gp-spazio); min-height: 48px; {marg}
  padding: 10px 22px; border: {bordo}; border-radius: var(--gp-raggio); font: {S['peso']} 1rem/1.1 var(--gp-font); {'text-transform: uppercase; letter-spacing: .03em; ' if S['maiuscole'] else ''}
  color: var(--gp-t); background-color: var(--gp-f); {punti or 'background-image: linear-gradient(var(--gp-a), var(--gp-z));'} box-shadow: {norm};
  cursor: pointer; text-decoration: none; -webkit-tap-highlight-color: transparent; transition: transform .07s, box-shadow .07s, background-color .12s; }}
{varianti}
.gp-bottone:not([class*="gp-bottone--"]) {{ --gp-f: {C['primario']}; --gp-a: {sf['primario'][0]}; --gp-z: {sf['primario'][1]}; --gp-sopra: {st['primario']['sopra']}; --gp-premuto: {st['primario']['premuto']}; --gp-spento: {st['primario']['spento']}; --gp-t: {testo_su(C['primario'])}; --gp-ts: {testo_su(st['primario']['spento'])}; }}
.gp-bottone .gp-icona {{ --gp-corpo: transparent; }}
.gp-bottone--icona {{ width: 48px; padding: 0; }}
@media (hover: hover) {{ .gp-bottone:hover {{ background-color: var(--gp-sopra); --gp-a: var(--gp-sopra); --gp-z: var(--gp-sopra); }} }}
.gp-bottone:active {{ background-color: var(--gp-premuto); --gp-a: var(--gp-premuto); --gp-z: var(--gp-premuto); transform: translate({spos if S['ombra'] == 'netta' else 0:g}px, {spos:g}px); box-shadow: {prem}; }}
.gp-bottone:disabled {{ background: var(--gp-spento); color: var(--gp-ts); opacity: .75; cursor: not-allowed; transform: none; box-shadow: {', '.join(fianco[:4]) if px else 'none'}; }}
{lucido}.gp :focus-visible {{ outline: 3px solid var(--gp-accento); outline-offset: {6 if px else 3}px; }}

/* superfici */
.gp-pannello, .gp-finestra {{ {marg} background: var(--gp-superficie); color: var(--gp-testo); border: {bordo}; border-radius: var(--gp-raggio); box-shadow: {pann}; }}
.gp-pannello {{ padding: 18px; }}
.gp-finestra {{ overflow: hidden; }}
.gp-finestra__testata {{ display: flex; align-items: center; gap: var(--gp-spazio); padding: 12px 16px; font-weight: {S['peso']}; {'text-transform: uppercase; ' if S['maiuscole'] else ''}
  background: var(--gp-primario); color: var(--gp-su-primario); border-bottom: {'4px' if px else f'{b:g}px'} solid var(--gp-contorno); }}
.gp-finestra__testata .gp-icona {{ --gp-corpo: transparent; }}
.gp-finestra__corpo {{ padding: 16px; }}
.gp-tenue {{ color: var(--gp-testo-tenue); }}

/* barre, caselle, etichette */
.gp-barra {{ {marg} height: 26px; background: var(--gp-incavo); border: {bordo}; border-radius: var(--gp-raggio-piccolo); overflow: hidden; {'box-shadow: ' + ', '.join(fianco[:4]) + ';' if px else ''} }}
.gp-barra > span {{ display: block; height: 100%; width: calc(var(--valore, 100) * 1%); background: var(--gp-colore, var(--gp-pericolo)); box-shadow: inset 0 4px 0 rgb(255 255 255 / .28); transition: width .25s; }}
.gp-casella {{ {marg} position: relative; display: grid; place-items: center; width: 64px; height: 64px; padding: 0; color: var(--gp-testo); background: var(--gp-incavo); border: {bordo}; border-radius: var(--gp-raggio-piccolo); font: inherit; {'box-shadow: ' + ', '.join(fianco[:4]) + ';' if px else ''} }}
.gp-casella .gp-icona {{ width: 34px; height: 34px; }}
.gp-casella[aria-pressed="true"] {{ {'--gp-contorno: var(--gp-accento);' if px else 'border-color: var(--gp-accento);'} }}
.gp-casella__numero {{ position: absolute; right: 4px; bottom: 1px; font-size: .8rem; font-weight: 700; }}
.gp-etichetta {{ display: inline-flex; align-items: center; gap: 4px; padding: 3px 12px; font-size: .85rem; font-weight: 700; background: var(--gp-accento); color: var(--gp-su-accento); border: {'2px' if px else f'{min(b, 2):g}px'} solid var(--gp-contorno); border-radius: {'0' if px else '99px' if S['raggio'] > 8 else 'var(--gp-raggio-piccolo)'}; }}
.gp-etichetta .gp-icona {{ --gp-corpo: transparent; width: 1.2em; height: 1.2em; }}

/* campi */
.gp-campo {{ width: 100%; min-height: 46px; padding: 8px 14px; font: inherit; color: var(--gp-testo); background: var(--gp-incavo); border: {'4px' if px else f'{min(b, 3):g}px'} solid var(--gp-contorno); border-radius: var(--gp-raggio-piccolo); }}
.gp-campo::placeholder {{ color: var(--gp-testo); opacity: .75; }}
.gp-interruttore {{ appearance: none; -webkit-appearance: none; position: relative; flex: none; width: 64px; height: 34px; margin: 0; background: var(--gp-incavo); border: {'4px' if px else f'{b:g}px'} solid var(--gp-contorno); border-radius: {'0' if px else '99px'}; cursor: pointer; transition: background .15s; }}
.gp-interruttore::before {{ content: ""; position: absolute; top: 2px; bottom: 2px; left: 2px; aspect-ratio: 1; background: #fff; border: 1px solid var(--gp-contorno); border-radius: {'0' if px else '50%'}; transition: left .15s, transform .15s; }}
.gp-interruttore:checked {{ background: var(--gp-successo); }}
.gp-interruttore:checked::before {{ left: calc(100% - 2px); transform: translateX(-100%); }}
.gp-cursore {{ width: 100%; min-height: 32px; accent-color: var(--gp-primario); }}
.gp-schede {{ display: flex; gap: 4px; flex-wrap: wrap; border-bottom: {b:g}px solid var(--gp-linea); }}
.gp-schede button {{ min-height: 44px; padding: 8px 16px; font: 700 1rem/1.1 var(--gp-font); color: var(--gp-testo-tenue); background: none; border: 0; border-bottom: 4px solid transparent; cursor: pointer; }}
.gp-schede button[aria-selected="true"] {{ color: var(--gp-testo); border-bottom-color: var(--gp-accento); }}
@media (prefers-reduced-motion: reduce) {{ .gp *, .gp *::before {{ transition: none !important; }} }}
"""


# ---- icone per il web e pagina dimostrativa ----------------------------------------------------
def sprite_icone(nomi: list[str], stile: str, S: dict) -> str:
    """Un solo SVG con tutte le icone come <symbol>: linea = currentColor, corpo = --gp-corpo."""
    s = "".join(f'<symbol id="gp-{n}" viewBox="0 0 24 24">{icona_corpo(n, "var(--gp-corpo, none)", "currentColor", stile, S)}</symbol>' for n in nomi)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" style="position:absolute" aria-hidden="true">{s}</svg>'


def _ic(n: str) -> str:
    return f'<svg class="gp-icona" aria-hidden="true"><use href="#gp-{n}"/></svg>'


ESEMPI = {
    "bottone": f'<button class="gp-bottone gp-bottone--primario">{_ic("gioca")} Gioca</button>',
    "bottone_icona": f'<button class="gp-bottone gp-bottone--secondario gp-bottone--icona" aria-label="Impostazioni">{_ic("impostazioni")}</button>',
    "finestra": f'<section class="gp-finestra"><header class="gp-finestra__testata">{_ic("trofeo")} Titolo</header><div class="gp-finestra__corpo">…</div></section>',
    "barra": '<div class="gp-barra" role="meter" aria-label="Vita" aria-valuenow="70" aria-valuemin="0" aria-valuemax="100" style="--valore:70;--gp-colore:var(--gp-pericolo)"><span></span></div>',
    "casella": f'<button class="gp-casella" aria-pressed="false" aria-label="Pozioni, 3">{_ic("pozione")}<span class="gp-casella__numero">3</span></button>',
    "etichetta": f'<span class="gp-etichetta">{_ic("stella")} Nuovo</span>',
    "interruttore": '<label><input type="checkbox" class="gp-interruttore" checked> Musica</label>',
}
NOTE_CSS = "Metti class=\"gp\" sul contenitore, incolla lo sprite delle icone una volta nel <body> e usa <use href=\"#gp-nome\">."


def crea_html(titolo: str, css: str, sprite: str, nomi: list[str]) -> str:
    def barra(n, v, c):
        return (f'<p class="riga"><span>{n}</span></p><div class="gp-barra" role="meter" aria-label="{n}" aria-valuenow="{v}" aria-valuemin="0" aria-valuemax="100" '
                f'style="--valore:{v};--gp-colore:var(--gp-{c})"><span></span></div>')
    inv = [("spada", 1), ("scudo", 1), ("pozione", 3), ("gemma", 12), ("chiave", 2), ("mappa", 1)]
    inv = [x for x in inv if x[0] in nomi] or [(n, 1) for n in nomi[:6]]

    def se(n):   # icone d'esempio solo se fanno parte del kit
        return _ic(n) + " " if n in nomi else ""
    return f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titolo)}</title>
<!-- {FIRMA} · {FIRMA_CODIFICATA} -->
<style>
{css}
body {{ margin: 0; }} main {{ max-width: 1060px; margin: auto; padding: 24px 16px 48px; }}
h1 {{ font-size: clamp(1.4rem, 4vw, 2.2rem); line-height: 1.15; margin: 0 0 4px; overflow-wrap: anywhere; }} h2 {{ font-size: 1.1rem; margin: 28px 0 12px; }}
.fila {{ display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }} .griglia {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 22px; align-items: start; }}
.riga {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin: 10px 0 4px; }}
.icone {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 14px 6px; }} .icone div {{ text-align: center; font-size: .75rem; overflow-wrap: anywhere; }} .icone .gp-icona {{ width: 36px; height: 36px; display: block; margin: 0 auto 4px; }}
</style></head>
<body class="gp">{sprite}<main>
<h1>{html.escape(titolo)}</h1><p class="gp-tenue">Kit di interfaccia · {NOME} {VERSIONE}</p>
<h2>Bottoni</h2>
<div class="fila">
<button class="gp-bottone gp-bottone--primario">{se("gioca")}Gioca</button>
<button class="gp-bottone gp-bottone--secondario">{se("impostazioni")}Opzioni</button>
<button class="gp-bottone gp-bottone--accento">{se("trofeo")}Premi</button>
<button class="gp-bottone gp-bottone--pericolo">{se("chiudi")}Esci</button>
<button class="gp-bottone gp-bottone--primario" disabled>{se("lucchetto")}Bloccato</button>
</div>
<div class="griglia" style="margin-top:28px">
<section class="gp-finestra"><header class="gp-finestra__testata">{se("trofeo")}Livello completato</header><div class="gp-finestra__corpo">
<p style="margin-top:0">Hai raccolto 120 monete. <span class="gp-tenue">Record: 150</span></p>
<p><span class="gp-etichetta">{se("stella")}Nuovo</span></p>
<div class="fila"><button class="gp-bottone gp-bottone--primario">Avanti</button><button class="gp-bottone gp-bottone--secondario">Riprova</button></div></div></section>
<section class="gp-pannello"><strong>Stato</strong>{barra("Vita", 72, "pericolo")}{barra("Energia", 45, "accento")}{barra("Esperienza", 88, "successo")}</section>
<section class="gp-pannello"><strong>Opzioni</strong>
<label class="riga">Musica <input type="checkbox" class="gp-interruttore" checked></label>
<label class="riga">Vibrazione <input type="checkbox" class="gp-interruttore"></label>
<label>Volume <input type="range" class="gp-cursore" value="60"></label>
<label>Nome <input class="gp-campo" placeholder="Il tuo nome"></label></section>
</div>
<h2>Inventario</h2>
<div class="fila">{"".join(f'<button class="gp-casella" aria-pressed="{"true" if i == 0 else "false"}" aria-label="{n}, {q}">{_ic(n)}<span class="gp-casella__numero">{q}</span></button>' for i, (n, q) in enumerate(inv))}</div>
<h2>Icone</h2>
<div class="icone">{"".join(f"<div>{_ic(n)}{n}</div>" for n in nomi)}</div>
</main></body></html>
"""


# ---- anteprima ---------------------------------------------------------------------------------
def crea_anteprima(C: dict, stile: str, S: dict, P: dict, nomi: list[str]) -> Image.Image:
    """Tavola PNG con i pezzi veri del kit. I testi li scrive Pillow col carattere incorporato (niente font di sistema)."""
    vis = nomi
    passo = 84
    col = 1056 // passo
    W, H = 1120, 476 + -(-len(vis) // col) * 64 + 24
    o = [f'<rect width="{W}" height="{H}" fill="{C["sfondo"]}"/>']
    t: list[tuple] = []     # x, y, testo, misura, colore, ancora

    def metti(n, x, y):     # x,y = angolo visibile del pezzo (senza margine trasparente)
        mg = P[n]["margine_trasparente"]
        dentro = P[n]["svg"].split(">", 1)[1].rsplit("</svg>", 1)[0]
        # identificatori unici: lo stesso pezzo può comparire più volte
        k = f"_{len(o)}"
        dentro = re.sub(r'id="(\w+)"', rf'id="\1{k}"', dentro)
        dentro = re.sub(r"url\(#(\w+)\)", rf"url(#\1{k})", dentro)
        o.append(f'<g transform="translate({x - mg:g} {y - mg:g})">{dentro}</g>')
    d = S["spessore"]
    for i, (v, nome, ic) in enumerate((("primario", "Gioca", "gioca"), ("secondario", "Opzioni", "impostazioni"), ("accento", "Premi", "trofeo"), ("pericolo", "Esci", "chiudi"))):
        x = 32 + i * 212
        metti(f"bottone_{v}_normale", x, 32)
        su = testo_su(C[v])
        o.append(_icona_in(ic, x + 30, 32 + (56 - d) / 2 - 12, 24, "none", su, stile, S))
        t.append((x + 64, 32 + (56 - d) / 2, nome, 20, su, "lm"))
    for i, s in enumerate(STATI):
        x = 32 + i * 212
        metti(f"bottone_primario_{s}", x, 112)
        giu = (4 if stile == "pixel" else d - 1) if s == "premuto" and d else 0
        t.append((x + 96, 112 + giu + (56 - d) / 2, s, 17, testo_su(_colore_stato(C["primario"], s, C)), "mm"))
    for i, ic in enumerate(("menu", "audio")):
        metti("bottone_icona_normale", 896 + i * 76, 32)
        o.append(_icona_in(ic, 896 + i * 76 + 15, 32 + (56 - d) / 2 - 13, 26, "none", testo_su(C["primario"]), stile, S))
    metti("interruttore_acceso", 896, 122); metti("interruttore_spento", 978, 122)
    # finestra
    metti("finestra", 32, 204)
    su = testo_su(C["primario"])
    o.append(_icona_in("trofeo", 50, 218, 24, "none", su, stile, S))
    t += [(84, 230, "Livello completato", 19, su, "lm"), (54, 284, "Hai raccolto 120 monete", 17, C["testo"], "lm"), (54, 312, "Record: 150", 15, C["testo_tenue"], "lm")]
    for i in range(3):
        o.append(_icona_in("stella", 54 + i * 52, 334, 44, C["accento"] if i < 2 else C["incavo"], C["testo"], stile, S))
    metti("etichetta", 224, 392); t.append((272, 408, "Nuovo", 15, testo_su(C["accento"]), "mm"))
    # pannello con le barre
    metti("pannello", 384, 204)
    for i, (n, c, v) in enumerate((("Vita", "pericolo", 0.72), ("Energia", "accento", 0.45), ("Esperienza", "successo", 0.88))):
        y = 226 + i * 62
        t.append((424, y + 8, n, 16, C["testo"], "lm"))
        metti("barra_fondo", 424, y + 22)
        q, w = P[f"barra_{c}"], P[f"barra_{c}"]["larghezza"]
        dentro = q["svg"].split(">", 1)[1].rsplit("</svg>", 1)[0].replace('id="r"', f'id="r{i}"').replace("url(#r)", f"url(#r{i})")
        o.append(f'<clipPath id="cb{i}"><rect width="{w * v:g}" height="40"/></clipPath><g transform="translate({424 + S["bordo"]} {y + 22 + S["bordo"]})"><g clip-path="url(#cb{i})">{dentro}</g></g>')
    # inventario
    for i, (n, q) in enumerate((("spada", 1), ("scudo", 1), ("pozione", 3), ("gemma", 12), ("chiave", 2), ("cuore", 5))):
        x, y = 744 + (i % 4) * 88, 204 + (i // 4) * 88
        metti("casella_scelta" if i == 0 else "casella", x, y)
        o.append(_icona_in(n, x + 16, y + 14, 40, C["accento"], C["testo"], stile, S))
        t.append((x + 64, y + 60, str(q), 14, C["testo"], "rm"))
    ruoli = ("primario", "secondario", "accento", "successo", "avviso", "pericolo")
    for i, r in enumerate(ruoli):
        o.append(f'<rect x="{744 + i * 56}" y="388" width="48" height="36" rx="{min(S["raggio"], 8)}" fill="{C[r]}" stroke="{C["contorno"]}" stroke-width="2"/>')
    # icone
    for i, n in enumerate(vis):
        o.append(_icona_in(n, 32 + (i % col) * passo + (passo - 38) / 2, 476 + (i // col) * 64, 38, C["accento"], C["testo"], stile, S))
    im = rasterizza(_svg(W, H, "".join(o)))
    g = ImageDraw.Draw(im)
    for x, y, s, dim, c, anc in t:
        g.text((x, y), s, font=ImageFont.load_default(dim), fill=c, anchor=anc)
    t0 = f"{NOME} {VERSIONE}"
    g.text((W - 12, H - 10), t0, font=ImageFont.load_default(11), fill=C["testo_tenue"], anchor="rs")
    return im.convert("RGB")


# ---- funzioni pubbliche ------------------------------------------------------------------------
def _file(p: Path, job: str, radice: Path, w: int = 0, h: int = 0) -> FileAsset:
    return FileAsset(percorso=str(p), url=f"/output/{job}/{p.relative_to(radice).as_posix()}", larghezza=w, altezza=h, byte=p.stat().st_size, tipo=TIPI_FILE[p.suffix])


def _nuova_cartella(cartella: Path | None, nome: str) -> tuple[str, Path]:
    job = f"{datetime.now():%Y%m%d-%H%M%S}_{nome}_{uuid.uuid4().hex[:6]}"
    out = (cartella or CONFIG.cartella_output) / job
    out.mkdir(parents=True)
    return job, out


def generate_ui_kit(req: RichiestaKit, cartella: Path | None = None) -> RisultatoKit:
    t0 = time.time()
    nomi = list(dict.fromkeys(trova_icona(n) for n in req.icone)) if req.icone else list(ICONE)
    seed = req.seed if req.seed is not None else 0      # 0 = nessuna variazione: il kit è sempre ripetibile
    stile, S = stile_ui(req.stile)
    C, scelta = costruisci_colori(req.descrizione, req.palette, req.modo, seed)
    P = pezzi(C, stile, S)
    job, out = _nuova_cartella(cartella, f"kit_{_slug(req.descrizione, 24)}")
    for x in ("svg", "png", "icone"):
        (out / x).mkdir()
    css, sprite = crea_css(C, stile, S), sprite_icone(nomi, stile, S)
    file: dict[str, FileAsset] = {}

    def scrivi(chiave: str, rel: str, testo: str, w: int = 0, h: int = 0):
        p = out / rel
        p.write_text(testo, encoding="utf-8")
        file[chiave] = _file(p, job, out, w, h)
    scrivi("html", "kit.html", crea_html(req.descrizione, css, sprite, nomi), 0, 0)
    scrivi("css", "kit.css", css)
    scrivi("icone_sprite", "icone.svg", sprite)
    p = out / "anteprima.png"
    ant = crea_anteprima(C, stile, S, P, nomi)
    ant.save(p)
    file["anteprima"] = _file(p, job, out, *ant.size)
    svg: dict[str, FileAsset] = {}
    for n, q in P.items():
        f = out / "svg" / f"{n}.svg"
        f.write_text(q["svg"], encoding="utf-8")
        svg[n] = _file(f, job, out, q["larghezza"], q["altezza"])
        rasterizza(q["svg"], 2).save(out / "png" / f"{n}@2x.png")
    for n in nomi:
        f = out / "icone" / f"{n}.svg"
        f.write_text(_svg(24, 24, icona_corpo(n, C["accento"], C["testo"], stile, S)), encoding="utf-8")
        svg[f"icona_{n}"] = _file(f, job, out, 24, 24)
    note = []
    if stile not in req.stile.lower():
        note.append(f"stile '{req.stile}' non tra i preset: usato '{stile}'")
    if scelta["tema"] == "gpverse" and scelta["colori_da"] == "tema":
        note.append("nessun tema o colore riconosciuto nella descrizione: usati i colori predefiniti GPverse. Per colori precisi passa 'palette'.")
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA, "tipo": "kit_ui", "id": job,
        "creato": datetime.now().astimezone().isoformat(timespec="seconds"), "descrizione": req.descrizione, "stile": stile, "stile_richiesto": req.stile,
        **scelta, "palette_richiesta": req.palette, "seed": seed, "colori": C,
        "token": {k: S[k] for k in ("raggio", "bordo", "spessore", "font", "peso", "maiuscole")},
        "contrasti": {f"testo_su_{r}": round(contrasto(C[f"su_{r}"], C[r]), 2) for r in VARIANTI} | {
            "testo": round(contrasto(C["testo"], C["superficie"]), 2), "testo_tenue": round(contrasto(C["testo_tenue"], C["superficie"]), 2)},
        "componenti": {n: {k: v for k, v in q.items() if k != "svg"} | {"svg": f"svg/{n}.svg", "png_2x": f"png/{n}@2x.png"} for n, q in P.items()},
        "icone": nomi, "esempi_html": ESEMPI,
        "uso": {"web": NOTE_CSS,
                "gioco": "I pezzi non contengono testo. nove_fette = margini [sinistra, alto, destra, basso] in pixel del file SVG (nei PNG @2x raddoppiali): "
                         "gli angoli restano fissi e il centro si allunga. null = non allungare."},
        "generazione": {"fornitore": "procedurale (SVG/CSS)", "neuroni": 0, "secondi": round(time.time() - t0, 2), "note": note},
    }
    scrivi("json", "kit.json", json.dumps(meta, indent=1, ensure_ascii=False))
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_ui_kit", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoKit(id=job, file=file, svg=svg, metadati=meta, quota=REGISTRO.stato())


def generate_icon(req: RichiestaIcona, cartella: Path | None = None) -> RisultatoIcona:
    nome = trova_icona(req.nome)
    stile, S = stile_ui(req.stile)
    corpo = req.colore or "#ffc93c"
    linea = req.colore_linea or "#1c1830"
    svg = _svg(24, 24, icona_corpo(nome, corpo, linea, stile, S)).replace('width="24" height="24"', f'width="{req.lato}" height="{req.lato}"', 1)
    job, out = _nuova_cartella(cartella, f"icona_{nome}")
    p = out / f"{nome}.svg"
    p.write_text(svg, encoding="utf-8")
    file = {"svg": _file(p, job, out, req.lato, req.lato)}
    p = out / f"{nome}.png"
    im = rasterizza(svg, max(1, 256 / req.lato))
    im.save(p)
    file["anteprima"] = _file(p, job, out, *im.size)
    meta = {"servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA, "tipo": "icona", "id": job, "nome": nome, "nome_richiesto": req.nome,
            "stile": stile, "colore": corpo, "colore_linea": linea, "lato": req.lato, "seed": 0,
            "generazione": {"fornitore": "procedurale (SVG)", "neuroni": 0, "note": []}}
    p = out / "icona.json"
    p.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    file["json"] = _file(p, job, out)
    return RisultatoIcona(id=job, svg=svg, file=file, metadati=meta, quota=REGISTRO.stato())
