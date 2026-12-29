"""generate_logo: logo completo per un gioco, una squadra o un'app.

Il simbolo lo disegna il modello (o è un'immagine già fatta: zero neuroni). Nome e motto li compone il servizio con caratteri veri,
in vettoriale: un modello di immagini sbaglierebbe le lettere. Poi versioni per fondi chiari e scuri, icona per app e SVG.
"""
from __future__ import annotations

import base64
import colorsys
import io
import json
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path
from uuid import uuid4

import numpy as np
import resvg_py
from PIL import Image, ImageFilter

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _carica_con_alfa, _carica_immagine, _salva, _slug
from .config import CONFIG
from .imaging import difetti_oggetto, palette, pulisci_orli, rifinisci_oggetto, ritaglia, scontorna
from .models import FileAsset, RichiestaLogo, RisultatoLogo
from .prompts import CHIAVI, SISTEMA_TRADUZIONE_OGGETTO, chiave_oggetto, prompt_simbolo
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_testo
from .scritte import Scritta, dividi, scegli_carattere, scritta
from .tema import colori_nominati, contrasto, leggibile, luminanza, mescola, rgb, testo_su

LATO_SIMBOLO = 1024
# un colore scritto nella descrizione del simbolo vince sulla palette: "leone dorato" non deve diventare blu
COLORI_PROPRI = re.compile(r"\b(?:ross[oaie]|blu|azzurr[oaie]|celest[ei]|verd[ei]|giall[oaie]|arancion[ei]|viola|rosa|ner[oaie]|bianc(?:o|a|hi|he)|grig(?:io|ia|i|ie)|marron[ei]|dorat[oaie]|d'oro|argentat[oaie]|d'argento|bronz\w+|"
                           r"red|blue|green|yellow|orange|purple|pink|black|white|gr[ae]y|brown|gold(?:en)?|silver|bronze)\b")
LARGO = 2048                # lato lungo dei PNG finali
FORMA = {
    "scudo": "M500 20C640 90 800 110 940 100C960 480 930 860 500 1120C70 860 40 480 60 100C200 110 360 90 500 20Z",
    "cerchio": "M500 60A510 510 0 1 1 499.9 60Z",
}


@dataclass(frozen=True)
class Colori:
    primo: str
    accento: str
    scuro: str
    chiaro: str = "#ffffff"


def stima_neuroni_logo(r: RichiestaLogo) -> float:
    if not r.simbolo or r.immagine_simbolo:
        return 0.0
    uno = costo_klein4b(LATO_SIMBOLO, LATO_SIMBOLO, [(500, 500)] if r.riferimento_stile else [])
    return round(costo_testo(len(SISTEMA_TRADUZIONE_OGGETTO) + len(r.simbolo), 120) + 2 * uno, 1)      # margine: un rifacimento


def _svg(w: float, h: float, dentro: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}">{dentro}</svg>'


def _png(svg: str, w: float, h: float, lungo: int = LARGO) -> Image.Image:
    im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, zoom=lungo / max(w, h), skip_system_fonts=True)))).convert("RGBA")
    return im


def _dato(im: Image.Image) -> str:
    b = io.BytesIO(); im.save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _immagine(im: Image.Image, x: float, y: float, w: float, h: float, dato: str | None = None) -> str:
    return f'<image x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" xlink:href="{dato or _dato(im)}"/>'


# ---- colori -----------------------------------------------------------------------------------
def scegli_colori(simbolo: Image.Image | None, palette_richiesta: list[str] | None, *testi: str) -> Colori:
    """Dalla palette chiesta, dai colori scritti nella descrizione o da quelli del simbolo."""
    def vivo(c):
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb(c)))
        return s * (1 - abs(2 * l - 1)), h
    trovati = list(palette_richiesta or [])
    if not trovati and simbolo is not None:
        trovati = [p["colore"] for p in sorted(palette(simbolo, 8), key=lambda p: -vivo(p["colore"])[0] * p["peso"] ** .5)]
    if not trovati:
        trovati = colori_nominati(" ".join(t for t in testi if t))[0]
    vivi = [c for c in trovati if vivo(c)[0] > .15] or trovati or ["#2563eb"]
    primo = vivi[0]
    diverso = lambda c: min(abs(vivo(c)[1] - vivo(primo)[1]), 1 - abs(vivo(c)[1] - vivo(primo)[1])) > .04
    accento = next((c for c in vivi[1:] if diverso(c)), None) or ("#ffc53d" if diverso("#ffc53d") else "#e5484d")
    return Colori(primo, accento, mescola(primo, "#0b0a12", .80))


# ---- simbolo ----------------------------------------------------------------------------------
def adesivo(im: Image.Image, colore: str, quanto: float = .022) -> Image.Image:
    """Bordo pieno attorno al simbolo: così si stacca da qualsiasi fondo."""
    r = max(2, round(max(im.size) * quanto)); m = r + 3
    q = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m)); q.paste(im, (m, m))
    a = q.getchannel("A").point(lambda v: 255 if v > 90 else 0)
    k = 2                                       # contorno tondo e veloce: distanza calcolata a metà misura
    p = np.asarray(a.resize((q.width // k, q.height // k))) > 127
    d = _dilata(p, r / k)
    b = Image.fromarray((d * 255).astype(np.uint8)).resize(q.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: max(0, min(255, (v - 96) * 4)))
    out = Image.new("RGBA", q.size, (*rgb(colore), 0)); out.putalpha(b)
    out.alpha_composite(q)
    return out


def _dilata(m: np.ndarray, r: float) -> np.ndarray:
    out = m.copy(); n = int(np.ceil(r))
    q = np.pad(m, n)
    H, W = m.shape
    for dy in range(-n, n + 1):
        dx = int((max(0.0, r * r - dy * dy)) ** .5)
        riga = q[n + dy:n + dy + H]
        s = np.cumsum(np.pad(riga, ((0, 0), (1, 0))).astype(np.int32), axis=1)
        out |= (s[:, n + dx + 1:n + dx + 1 + W] - s[:, n - dx:n - dx + W]) > 0
    return out


def monocromo(im: Image.Image, colore: str) -> Image.Image:
    """Un solo colore, da stampa o timbro: ogni punto è pieno o vuoto, mai grigio.

    Di solito restano piene le zone colorate e diventano vuoti contorni e ombre. Se però una parte grande del simbolo è scura
    (una criniera blu notte), sparirebbe: allora in nero si stampano le parti scure, in bianco quelle chiare più il bordo della sagoma."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32); al = a[..., 3]
    y = np.asarray(Image.fromarray((a[..., :3] @ [.299, .587, .114]).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(im.size) / 900))).astype(np.float32)
    v = y[al > 200]
    if not len(v):
        return im
    taglio = _separa(v)
    scure = float((v < taglio).mean())
    netto = lambda t: np.asarray(Image.fromarray(((t > .5) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6))) / 255.0      # niente sfumature: solo bordi levigati
    if float(np.percentile(v, 95) - np.percentile(v, 5)) < 40:                       # tutto dello stesso tono: sagoma piena
        t = np.ones_like(y)
    elif scure > .40 and float(np.median(v[v < taglio])) < 80:
        if luminanza(colore) < .2:
            t = netto(np.clip((taglio - y + 6) / 12, 0, 1))
        else:
            dentro = ~_dilata(np.pad(al < 128, 1, constant_values=True), max(im.size) * .016)[1:-1, 1:-1]
            bordo = np.asarray(Image.fromarray((dentro * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))) / 255
            t = np.maximum(netto(np.clip((y - taglio + 6) / 12, 0, 1)), 1 - bordo)
    else:
        soglia = max(28.0, float(np.percentile(v, 50)) * .55)
        t = np.clip((y - soglia + 6) / 12, 0, 1)
        if (t[al > 200]).mean() < .35:
            t = np.ones_like(t)
    out = np.zeros_like(a); out[..., :3] = rgb(colore); out[..., 3] = al * t
    return Image.fromarray(out.astype(np.uint8))


def _separa(v: np.ndarray) -> float:
    """Luminosità che divide meglio le parti scure dalle chiare (metodo di Otsu)."""
    h = np.bincount(v.astype(int), minlength=256).astype(float); n = np.cumsum(h); m = np.cumsum(h * np.arange(256))
    tra = (m[-1] * n / n[-1] - m) ** 2 / np.maximum(n * (n[-1] - n), 1)
    k = np.flatnonzero(tra >= tra.max() * .93)                                       # fra i tagli quasi equivalenti, quello dove cadono meno punti: niente sfumature a metà
    vicini = np.convolve(h, np.ones(15), "same")[k]
    return float(k[vicini <= vicini.min() * 1.02].mean()) + .5


# ---- scritta ----------------------------------------------------------------------------------
@dataclass
class Blocco:
    """Una o due righe di nome più il motto, centrate o allineate a sinistra, con l'angolo in alto a sinistra in (0, 0)."""
    righe: list[tuple[Scritta, float, float]]
    motto: tuple[Scritta, float, float] | None
    w: float
    h: float
    corpo: float


def componi_scritta(nome: str, motto: str | None, carattere: str, centrata: bool, corpo: float = 200, righe: list[str] | None = None) -> Blocco:
    s = [scritta(r, carattere, corpo) for r in (righe or dividi(nome))]
    largo = max(x.larghezza for x in s)
    if len(s) == 2:                                   # la riga più corta cresce un po', per un blocco compatto
        s = [scritta(r, carattere, corpo * min(1.45, largo / x.larghezza)) for r, x in zip(righe or dividi(nome), s)]
        largo = max(x.larghezza for x in s)
    y, out = 0.0, []
    for x in s:
        out.append((x, (largo - x.larghezza) / 2 if centrata else 0, y)); y += x.altezza + corpo * .20
    y -= corpo * .20
    m = None
    if motto:
        car = "moderno" if carattere not in ("pixel", "elegante", "fantasy") else carattere
        t = scritta(motto.upper(), car, corpo * .26, .14 if car != "pixel" else .02)
        k = min(1.0, largo * .98 / t.larghezza)
        if k < 1:
            t = scritta(motto.upper(), car, corpo * .26 * k, .14 if car != "pixel" else .02)
        y += corpo * .24
        m = (t, (largo - t.larghezza) / 2 if centrata else corpo * .02, y); y += t.altezza
    return Blocco(out, m, largo, y, corpo)


def _lettere(b: Blocco, x: float, y: float, effetto: str, C: Colori, tinta: str | None = None, su: str | None = None) -> str:
    """Nome e motto disegnati. `tinta` = un solo colore, senza effetti. `su` = colore del fondo su cui poggiano."""
    e = b.corpo
    pos = [(s, x + dx, y + dy) for s, dx, dy in b.righe]
    usa = lambda attr, dy=0.0: "".join(f'<path transform="translate({px:.1f} {py + dy:.1f})" d="{s.tracciato}" {attr}/>' for s, px, py in pos)
    motto = ""
    if b.motto:
        s, dx, dy = b.motto
        motto = lambda attr: f'<path transform="translate({x + dx:.1f} {y + dy:.1f})" d="{s.tracciato}" {attr}/>'
    if tinta:
        return usa(f'fill="{tinta}"') + (motto(f'fill="{tinta}"') if motto else "")
    if effetto == "piatto":
        c = leggibile(C.primo, su or "#ffffff", 4.5 if su else 3.2)
        return usa(f'fill="{c}"') + (motto(f'fill="{leggibile(C.scuro, su or "#ffffff", 4.5)}"') if motto else "")
    giro = lambda c, w: f'fill="{c}" stroke="{c}" stroke-width="{w:.1f}" stroke-linejoin="round"'
    alto = f'<linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{mescola(C.primo, "#ffffff", .30)}"/><stop offset=".52" stop-color="{mescola(C.primo, "#ffffff", .10)}"/>' \
           f'<stop offset=".53" stop-color="{C.primo}"/><stop offset="1" stop-color="{mescola(C.primo, C.scuro, .22)}"/></linearGradient>'
    base = f"<defs>{alto}</defs>" + "".join(usa(giro(C.chiaro, e * .25), e * .07 * t) for t in (0, 1))
    base += "".join(usa(giro(C.scuro, e * .13), e * .07 * t) for t in (1, .5, 0)) + usa('fill="url(#t)"')
    if motto:
        base += motto(giro(C.chiaro, e * .11)) + motto(f'fill="{C.scuro}"')
    return base


# ---- disposizioni -----------------------------------------------------------------------------
@dataclass
class Tela:
    svg: str
    w: float
    h: float


def disponi_logo(disposizione: str, simbolo: Image.Image | None, nome: str, motto: str | None, carattere: str, effetto: str, C: Colori, forma: str = "scudo", tinta: str | None = None, su: str | None = None) -> Tela:
    if disposizione == "stemma":
        return _stemma(simbolo, nome, motto, carattere, C, forma, tinta)
    im = simbolo
    if im is not None:
        im = monocromo(im, tinta) if tinta else adesivo(im, C.chiaro) if effetto == "rilievo" else im
        d = _dato(im)
    mg = 40 if effetto == "rilievo" and not tinta else 12
    if im is None or disposizione == "scritta":
        b = componi_scritta(nome, motto, carattere, True)
        return Tela(_svg(b.w + 2 * mg, b.h + 2 * mg, _lettere(b, mg, mg, effetto, C, tinta, su)), b.w + 2 * mg, b.h + 2 * mg)
    if disposizione == "orizzontale":
        b = componi_scritta(nome, motto, carattere, False)
        h = max(b.h * 1.25, 330.0); w = h * im.width / im.height
        if w > h * 1.5:
            w, h = h * 1.5, h * 1.5 * im.height / im.width
        H = max(h, b.h); spazio = 46
        s = _immagine(im, mg, mg + (H - h) / 2, w, h, d) + _lettere(b, mg + w + spazio, mg + (H - b.h) / 2, effetto, C, tinta, su)
        W = w + spazio + b.w
    else:                                             # verticale
        b = componi_scritta(nome, motto, carattere, True)
        h = max(420.0, min(b.w * .80, 760.0)); w = h * im.width / im.height
        if w > max(b.w * 1.05, 640):
            w, h = max(b.w * 1.05, 640), max(b.w * 1.05, 640) * im.height / im.width
        W = max(w, b.w); sopra = 30 if effetto != "rilievo" or tinta else -h * .05    # la scritta in rilievo morde appena il simbolo: un pezzo solo
        s = _immagine(im, mg + (W - w) / 2, mg, w, h, d) + _lettere(b, mg + (W - b.w) / 2, mg + h + sopra, effetto, C, tinta, su)
        H = h + sopra + b.h
    return Tela(_svg(W + 2 * mg, H + 2 * mg, s), W + 2 * mg, H + 2 * mg)


def _stemma(simbolo: Image.Image | None, nome: str, motto: str | None, carattere: str, C: Colori, forma: str, tinta: str | None) -> Tela:
    W, H, ox, oy = 1200, 1200, 100, 30
    d = FORMA[forma]
    # nome sul nastro: una riga sola, larga al massimo 900
    s = scritta(nome, carattere, 130)
    k = min(1.0, 880 / s.larghezza, 96 / s.altezza if s.altezza else 1); s = scritta(nome, carattere, 130 * k)
    ny, nh = (742 if forma == "scudo" else 760), 176
    tx, ty = (W - s.larghezza) / 2, ny + (nh - s.altezza) / 2
    nastro = f"M60 {ny}H{W - 60}V{ny + nh}H60Z"
    code = f"M4 {ny + 46}H150V{ny + nh + 46}H4L56 {ny + nh / 2 + 46}ZM{W - 4} {ny + 46}H{W - 150}V{ny + nh + 46}H{W - 4}L{W - 56} {ny + nh / 2 + 46}Z"
    pieghe = f"M60 {ny + nh}L150 {ny + nh + 46}V{ny + nh}ZM{W - 60} {ny + nh}L{W - 150} {ny + nh + 46}V{ny + nh}Z"
    m = ""
    if motto:
        t = scritta(motto.upper(), "moderno" if carattere != "pixel" else "pixel", 44, .12); q = min(1.0, (430 if forma == "scudo" else 480) / t.larghezza)
        t = scritta(motto.upper(), "moderno" if carattere != "pixel" else "pixel", 44 * q, .12)
        m = f'<path transform="translate({(W - t.larghezza) / 2:.1f} {ny + nh + 44:.1f})" d="{t.tracciato}" '
    fig = ""
    if simbolo is not None:
        im = monocromo(simbolo, tinta) if tinta else adesivo(simbolo, C.chiaro, .018)
        bw, bh, y0 = (740, 560, 150) if forma == "scudo" else (700, 560, 165)
        q = min(bw / im.width, bh / im.height); w, h = im.width * q, im.height * q
        fig = _immagine(im, (W - w) / 2, y0 + (bh - h) / 2, w, h)
    else:                                             # senza simbolo: l'iniziale
        t = scritta(nome.strip()[0], carattere, 470)
        fig = f'<path transform="translate({(W - t.larghezza) / 2:.1f} {430 - t.altezza / 2:.1f})" d="{t.tracciato}" fill="{tinta or C.chiaro}"/>'
    g = f'transform="translate({ox} {oy})"'
    if tinta:
        buco = f'<mask id="n"><rect width="{W}" height="{H}" fill="#fff"/><path transform="translate({tx:.1f} {ty:.1f})" d="{s.tracciato}" fill="#000"/></mask>' \
               f'<mask id="f"><rect width="{W}" height="{H}" fill="#fff"/><path d="{nastro}{code}" fill="#000" stroke="#000" stroke-width="26"/></mask>'
        x = f"<defs>{buco}</defs><g mask=\"url(#f)\"><path {g} d=\"{d}\" fill=\"none\" stroke=\"{tinta}\" stroke-width=\"30\"/>{fig}</g>"
        x += f'<path d="{code}" fill="{tinta}" opacity="1"/><path d="{nastro}" fill="{tinta}" stroke="none" mask="url(#n)"/>' + (m + f'fill="{tinta}"/>' if m else "")
        return Tela(_svg(W + 60, H + 20, f'<g transform="translate(30 10)">{x}</g>'), W + 60, H + 20)
    fondo = C.primo if simbolo is None or _distanza(simbolo, C.primo) > 95 else C.scuro if _distanza(simbolo, C.scuro) > 95 else C.accento
    chiaro_f, lin = mescola(fondo, "#ffffff", .16), 'stroke-linejoin="round"'
    col_n = C.accento if fondo != C.accento else C.primo
    x = f'<defs><linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{chiaro_f}"/><stop offset="1" stop-color="{mescola(fondo, "#000000", .22)}"/></linearGradient></defs>'
    x += f'<path {g} d="{d}" fill="{C.scuro}" stroke="{C.chiaro}" stroke-width="44" {lin}/><path {g} d="{d}" fill="url(#f)" stroke="{C.scuro}" stroke-width="22" {lin}/>'
    x += f'<path transform="translate({ox + 500} {oy + 570}) scale(.925) translate(-500 -570)" d="{d}" fill="none" stroke="{C.accento if fondo != C.accento else C.chiaro}" stroke-width="13"/>{fig}'
    contorno = f'stroke="{C.chiaro}" stroke-width="40" {lin}'
    x += f'<path d="{code}{nastro}" fill="{C.chiaro}" {contorno}/>'
    for p, c in ((code, mescola(col_n, C.scuro, .35)), (pieghe, C.scuro), (nastro, col_n)):
        x += f'<path d="{p}" fill="{c}" stroke="{C.scuro}" stroke-width="14" {lin}/>'
    x += f'<path transform="translate({tx:.1f} {ty:.1f})" d="{s.tracciato}" fill="{max((C.scuro, C.chiaro), key=lambda t: contrasto(t, col_n))}"/>'
    if m:
        x += m + f'fill="{testo_su(fondo)}"/>'
    return Tela(_svg(W + 60, H + 20, f'<g transform="translate(30 10)">{x}</g>'), W + 60, H + 20)


def _distanza(im: Image.Image, c: str) -> float:
    """Quanto il colore del fondo si stacca dalla massa del simbolo."""
    a = np.asarray(im.convert("RGBA")).reshape(-1, 4); a = a[a[:, 3] > 200][:, :3].astype(float)
    if not len(a):
        return 999.0
    return float(np.percentile(np.sqrt(((a - rgb(c)) ** 2).sum(-1)), 30))


def icona_app(simbolo: Image.Image | None, nome: str, carattere: str, C: Colori, lato: int = 1024) -> Image.Image:
    """Icona quadrata a fondo pieno (gli store arrotondano da soli gli angoli)."""
    fondo = max((C.primo, C.accento, C.scuro), key=lambda c: _distanza(simbolo, c)) if simbolo is not None else C.primo
    x = f'<defs><radialGradient id="i" cx=".5" cy=".38" r=".8"><stop offset="0" stop-color="{mescola(fondo, "#ffffff", .28)}"/><stop offset="1" stop-color="{mescola(fondo, "#000000", .18)}"/></radialGradient></defs><rect width="1000" height="1000" fill="url(#i)"/>'
    if simbolo is not None:
        im = adesivo(simbolo, C.chiaro, .02); q = min(820 / im.width, 820 / im.height); w, h = im.width * q, im.height * q
        x += _immagine(im, (1000 - w) / 2, (1000 - h) / 2, w, h)
    else:
        t = scritta(nome.strip()[0].upper(), carattere, 700)
        x += f'<path transform="translate({(1000 - t.larghezza) / 2:.1f} {(1000 - t.altezza) / 2:.1f})" d="{t.tracciato}" fill="{testo_su(fondo)}"/>'
    return _png(_svg(1000, 1000, x), 1000, 1000, lato).convert("RGB")


def tavola(logo: Image.Image, chiaro: Image.Image, scuro: Image.Image, icona: Image.Image, C: Colori, su_scuro: Image.Image | None = None) -> Image.Image:
    """Anteprima: il logo come si vedrà davvero, su fondo chiaro, scuro e colorato, a un colore e piccolo."""
    W, H = 1600, 1200
    out = Image.new("RGB", (W, H), "#ffffff")
    def metti(im, x, y, w, h, fondo, quota=.80):
        out.paste(Image.new("RGB", (w, h), fondo), (x, y)); q = min(w * quota / im.width, h * quota / im.height)
        p = im.resize((max(1, round(im.width * q)), max(1, round(im.height * q))), Image.LANCZOS)
        out.paste(p, (x + (w - p.width) // 2, y + (h - p.height) // 2), p if p.mode == "RGBA" else None)
    metti(logo, 0, 0, 800, 600, "#f4f4f1"); metti(su_scuro or logo, 800, 0, 800, 600, "#15141c")
    metti(chiaro, 0, 600, 533, 400, C.primo if contrasto(C.primo, "#ffffff") > 2.4 else C.scuro, .74); metti(scuro, 533, 600, 533, 400, "#ffffff", .74)
    metti(icona, 1066, 600, 534, 400, "#dcdbd5", .72)
    x = 60
    out.paste(Image.new("RGB", (W, 200), "#f4f4f1"), (0, 1000))
    for l in (128, 64, 32, 16):
        out.paste(icona.resize((l, l), Image.LANCZOS), (x, 1100 - l // 2)); x += l + 40
    q = logo.resize((max(1, round(logo.width * 110 / logo.height)), 110), Image.LANCZOS)
    if q.width > 900:
        q = logo.resize((900, max(1, round(logo.height * 900 / logo.width))), Image.LANCZOS)
    out.paste(q, (x + 60, 1100 - q.height // 2), q)
    return out


# ---- percorso completo ------------------------------------------------------------------------
def generate_logo(req: RichiestaLogo, fornitore=None, cartella: Path | None = None) -> RisultatoLogo:
    from .oggetti import _traduci
    t0 = time.time()
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)
    carattere = scegli_carattere(req.carattere, "pixel" if req.stile.strip().lower() == "pixel" else "", req.contesto, req.simbolo, req.nome, req.motto)
    for t in (req.nome, req.motto):                   # un segno che manca nel carattere si scopre prima di spendere
        if t:
            scritta(t, carattere, 10)
    if req.motto:
        scritta(req.motto.upper(), "moderno", 10)
    con_modello = bool(req.simbolo) and not req.immagine_simbolo
    if con_modello:
        stima, st = stima_neuroni_logo(req), REGISTRO.stato()
        if st["neuroni_rimasti"] < stima:
            raise QuotaEsaurita(f"Questo logo richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. "
                                f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}), oppure dai un simbolo già pronto: non costa nulla.")
    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_logo_{_slug(req.nome, 24)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job; out.mkdir(parents=True, exist_ok=True)
    neuroni, log, simbolo, p, descr_en, difetti = 0.0, [], None, None, None, []
    if req.immagine_simbolo:
        simbolo = _carica_con_alfa(req.immagine_simbolo).convert("RGBA")
        if (np.asarray(simbolo.getchannel("A")) > 250).mean() > .97:
            simbolo, _ = scontorna(simbolo); log.append("fondo del simbolo tolto")
        simbolo = ritaglia(simbolo)
    elif con_modello:
        if fornitore is None:
            from .providers import CloudflareWorkersAI
            fornitore = CloudflareWorkersAI()
        descr_en = _traduci(fornitore, req.simbolo, log)
        stile_ref = _carica_immagine(req.riferimento_stile) if req.riferimento_stile else None
        chiave = chiave_oggetto(req.simbolo, descr_en); colore = CHIAVI[chiave][1]
        propri = bool(COLORI_PROPRI.search(f"{req.simbolo} {descr_en}".lower()))
        if propri and req.palette:
            log.append("il simbolo tiene i colori scritti nella sua descrizione; la palette vale per scritta e stemma")
        p = prompt_simbolo(descr_en, req.stile, None if propri else req.palette, chiave, stile_ref is not None)
        grezzi = out / "grezzi"; grezzi.mkdir(exist_ok=True)

        def disegna(s, nome):
            nonlocal neuroni
            g = fornitore.genera(p, LATO_SIMBOLO, LATO_SIMBOLO, s, [stile_ref] if stile_ref is not None else None); neuroni += g.neuroni
            g.immagine.save(grezzi / f"{nome}.jpg", quality=92)
            im, metodo = scontorna(g.immagine, chiave=colore)
            if metodo.startswith("chiave"):
                im, _ = rifinisci_oggetto(pulisci_orli(im, g.immagine, colore), g.immagine, colore)
            return im, difetti_oggetto(im, metodo.startswith(("chiave", "ai")))
        simbolo, difetti = disegna(seed, "simbolo")
        if difetti:
            try:
                n = disegna(seed + 50, "simbolo_rifatto")
                if len(n[1]) < len(difetti):
                    simbolo, difetti = n; log.append("simbolo rifatto")
            except Exception as e:
                log.append(f"simbolo non rifatto ({type(e).__name__})")
        if "oggetto assente" in difetti:
            raise RuntimeError("Il modello non ha disegnato il simbolo: riprova con un altro seed o una descrizione più semplice.")
        simbolo = ritaglia(simbolo)
    C = scegli_colori(simbolo, req.palette, req.contesto, req.nome)
    disp = req.disposizione
    if disp == "auto":
        disp = "scritta" if simbolo is None else "stemma" if carattere == "sportivo" else "verticale"
    effetto = req.effetto if req.effetto != "auto" else "piatto" if carattere in ("moderno", "elegante") else "rilievo"
    if disp == "stemma" and len(req.nome) > 22:
        disp = "verticale"; log.append("nome troppo lungo per il nastro dello stemma: usata la disposizione verticale")
    monta = lambda **k: disponi_logo(disp, simbolo, req.nome, req.motto, carattere, effetto, C, req.forma, **k)
    files: dict[str, FileAsset] = {}
    varianti = {"logo": monta(), "logo_bianco": monta(tinta="#ffffff"), "logo_nero": monta(tinta="#111016")}
    if effetto == "piatto" and disp != "stemma":      # i colori piatti si adattano al fondo scuro; il rilievo ha già il suo bordo
        varianti["logo_su_scuro"] = monta(su="#15141c")
    png = {}
    for n, t in varianti.items():
        png[n] = ritaglia(_png(t.svg, t.w, t.h)); files[n] = _salva(png[n], out / f"{n}.png")
        sp = out / f"{n}.svg"; sp.write_text(t.svg.replace("<svg ", f'<svg role="img" aria-label="{escape(req.nome, quote=True)}" ', 1), encoding="utf-8")
        files[f"{n}_svg"] = FileAsset(percorso=str(sp), url=f"/output/{job}/{n}.svg", larghezza=round(t.w), altezza=round(t.h), byte=sp.stat().st_size, tipo="image/svg+xml")
    if simbolo is not None:
        files["simbolo"] = _salva(simbolo, out / "simbolo.png")
    ic = icona_app(simbolo, req.nome, carattere, C)
    files["icona"] = _salva(ic, out / "icona_1024.png")
    for l in (512, 192, 32):
        files[f"icona_{l}"] = _salva(ic.resize((l, l), Image.LANCZOS), out / f"icona_{l}.png")
    files["anteprima"] = _salva(tavola(png["logo"], png["logo_bianco"], png["logo_nero"], ic, C, png.get("logo_su_scuro")), out / "anteprima.png")
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": "logo", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "nome": req.nome, "motto": req.motto, "simbolo": req.simbolo, "simbolo_modello": descr_en, "disposizione": disp, "forma": req.forma if disp == "stemma" else None,
        "carattere": carattere, "effetto": effetto if disp != "stemma" else None, "stile": req.stile, "seed": seed,
        "colori": {"primo": C.primo, "accento": C.accento, "scuro": C.scuro, "chiaro": C.chiaro},
        "uso": "logo per l'uso normale; logo_bianco e logo_nero per stampe a un colore; icona_1024 per gli store. Negli SVG le scritte sono tracciati veri, nitidi a ogni misura; il simbolo è un'immagine.",
        "licenza_carattere": "SIL Open Font License 1.1: uso commerciale permesso",
        "generazione": {"fornitore": getattr(fornitore, "nome", None) if con_modello else None, "prompt": p, "difetti": difetti, "neuroni": round(neuroni, 1), "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "logo.json"; jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/logo.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    ric = req.model_dump(); ric["immagine_simbolo"] = (ric["immagine_simbolo"] or "")[:200] or None
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_logo", **ric, "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoLogo(id=job, file=files, metadati=meta, quota=REGISTRO.stato())
