"""Ali per le creature volanti (draghi, grifoni, cavalli alati): forma, battito e disegno sulla bozza.

Il riferimento si chiede senza ali, così il corpo si smonta bene; le ali le aggiunge la bozza in ogni posa, e il modello le rifinisce.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

_PAROLE = re.compile(r"\b(drag(o|hi|on|ons)|grifon[ei]|griffins?|gryphons?|pegas[oi]|pegasus|viverna|wyverns?|alat[oaie]|winged|ali|wings?)\b", re.I)
_SENZA = re.compile(r"\b(senza ali|wingless|without wings|no wings|drag(o|hi) di komodo|komodo dragons?)\b", re.I)
_PENNE = re.compile(r"\b(grifon[ei]|griffins?|gryphons?|pegas[oi]|pegasus|cavall[oi]|horses?|unicorn\w*|piume|penne|feather\w*|angel\w*)\b", re.I)
_SQUAME = re.compile(r"\b(drag(o|hi|on|ons)|vivern[ae]|wyverns?|lucertol\w+|lizards?|dinosaur\w*|coccodrill\w+|crocodiles?|squam\w+|scales|scaly)\b", re.I)
_COLORI = {"ross": (190, 45, 35), "red": (190, 45, 35), "aranci": (230, 130, 45), "orange": (230, 130, 45), "giall": (235, 195, 60), "yellow": (235, 195, 60), "dorat": (220, 170, 50), "gold": (220, 170, 50),
           "verd": (70, 150, 70), "green": (70, 150, 70), "azzurr": (90, 170, 220), "blu": (55, 90, 190), "blue": (55, 90, 190), "viola": (125, 70, 165), "purple": (125, 70, 165), "ner": (52, 50, 58), "black": (52, 50, 58),
           "bianc": (238, 236, 232), "white": (238, 236, 232), "grig": (130, 132, 138), "grey": (130, 132, 138), "gray": (130, 132, 138), "marron": (125, 80, 45), "brown": (125, 80, 45), "ros": (235, 150, 170), "pink": (235, 150, 170)}


def ha_ali(testo: str) -> bool:
    return bool(_PAROLE.search(testo)) and not _SENZA.search(testo)


def ha_squame(testo: str) -> bool:
    return bool(_SQUAME.search(testo))


def togli_ali(testo: str) -> str:
    """La descrizione inglese senza la parte sulle ali: nominarle, anche per escluderle, le farebbe disegnare."""
    pezzi = re.split(r"\s*(?:,|\band\b|\bwith\b)\s*", testo)
    tenuti = [p for p in pezzi if p and not re.search(r"\bwings?\b", p, re.I)]
    t = tenuti[0] if tenuti else "dragon"
    if len(tenuti) > 1:
        t += " with " + ", ".join(tenuti[1:-1] + [""])[:-2] + (" and " if len(tenuti) > 2 else "") + tenuti[-1]
    return re.sub(r"\bwinged\s+", "", t, flags=re.I)


@dataclass(frozen=True)
class Ali:
    membrana: tuple[int, int, int]
    osso: tuple[int, int, int]
    piume: bool = False


def scegli_ali(testo: str, pelo: tuple[int, int, int], colore: str | None = None) -> Ali:
    c = tuple(int(colore[i:i + 2], 16) for i in (1, 3, 5)) if colore else None
    if c is None:
        m = re.search(r"\bali\s+(\w+)|(\w+)\s+wings?\b", testo, re.I); w = ((m.group(1) or m.group(2)) if m else "").lower()
        c = next((v for k, v in sorted(_COLORI.items(), key=lambda x: -len(x[0])) if w.startswith(k)), None)
    piume = bool(_PENNE.search(testo)) and not re.search(r"\bdrag", testo, re.I)
    return Ali(c or (pelo if piume else tuple(int(v * .72) for v in pelo)), pelo, piume)


# Punti in unità spalla-anca dall'attacco sul dorso: x verso la coda, y in alto. Gomito, polso, quattro punte.
_ALA = {
    0.0: [(.12, .42), (-.10, .92), (.06, 1.52), (.60, 1.36), (.96, .98), (.98, .46)],         # alte
    .25: [(.04, .24), (-.30, .46), (-.16, .84), (.46, .80), (.98, .56), (1.02, .24)],         # scendono aperte
    .50: [(.06, -.20), (-.14, -.54), (.02, -1.04), (.48, -.98), (.84, -.70), (.92, -.28)],    # basse
    .75: [(.20, .32), (-.02, .60), (.50, .88), (.86, .64), (1.02, .36), (.96, .12)],          # risalgono raccolte
}
_CHIUSA = [(.24, .12), (-.10, .26), (1.10, -.02), (1.02, -.12), (.90, -.20), (.74, -.24)]


def _punti(fase: float | None) -> np.ndarray:
    if fase is None:
        return np.array(_CHIUSA, float)
    k = np.array([_ALA[q] for q in (0.0, .25, .5, .75)], float)
    f = fase % 1 * 4; i = int(f); t = f - i
    p = [k[(i + j) % 4] for j in (-1, 0, 1, 2)]                       # curva morbida tra le quattro pose chiave
    return .5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t ** 2 + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3)


def disegna_ala(misura: tuple[int, int], attacco: np.ndarray, coda: np.ndarray, U: float, ali: Ali, fase: float | None, vicina: bool, bordo: tuple[int, int, int], tratto: int, inclina: float = 0.0) -> Image.Image:
    """Un'ala su una tela trasparente. `attacco` e `coda` sono i punti sul dorso dove comincia e finisce."""
    k = 2
    im = Image.new("RGBA", (misura[0] * k, misura[1] * k)); d = ImageDraw.Draw(im)
    q = _punti(fase) * U
    if not vicina:
        q = q * [1, .95] + [-.20 * U, .04 * U]
    c, s = np.cos(inclina), np.sin(inclina)
    q = np.stack([q[:, 0], -q[:, 1]], 1); q = np.stack([q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c], 1) + attacco
    gomito, polso, punte = q[0], q[1], q[2:]
    buio = 1 if vicina else .74
    tinta = lambda v, m=1.0: tuple(int(min(255, x * buio * m)) for x in v) + (255,)
    P = lambda v: [tuple(x * k for x in p) for p in v]

    def curva(a, m, b, n=14):
        t = np.linspace(0, 1, n)[:, None]
        return list((1 - t) ** 2 * a + 2 * (1 - t) * t * m + t ** 2 * b)
    fine = [*punte, coda]
    orlo: list = []
    for a, b in zip(fine, fine[1:]):
        m = (a + b) / 2
        orlo += curva(a, m + (m - polso) * .10 if ali.piume else m + (polso - m) * .26, b)          # piume bombate, membrana incavata
    sagoma = [attacco, *curva(attacco, gomito, polso), *orlo]
    d.polygon(P(sagoma), fill=tinta(ali.membrana)); d.line(P([*sagoma, attacco]), fill=(*bordo, 255), width=tratto * k + 1, joint="curve")
    if ali.piume:
        for t in np.linspace(.12, .92, 9):                             # solchi delle penne
            i = int(t * (len(orlo) - 1)); a = polso + (coda - polso) * t * .55
            d.line(P([a + (orlo[i] - a) * .35, orlo[i]]), fill=(*bordo, 255), width=max(1, tratto * k // 2))
    else:
        for p in punte[1:]:
            d.line(P(curva(polso, (polso + p) / 2 + (p - polso)[::-1] * [.05, -.05], p)), fill=(*bordo, 255), width=int(.030 * U * k) + tratto * k)
            d.line(P(curva(polso, (polso + p) / 2 + (p - polso)[::-1] * [.05, -.05], p)), fill=tinta(ali.osso, .92), width=max(1, int(.030 * U * k)))
    # braccio dell'ala: più spesso all'attacco
    braccio = [(attacco, .075), (gomito, .055), (polso, .040), (punte[0], .012)]
    for giro in (0, 1):
        for (a, r0), (b, r1) in zip(braccio, braccio[1:]):
            for t in np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 2))):
                if giro == 0 and r0 == braccio[0][1] and t < .30:
                    continue                                       # niente contorno all'attacco: l'ala nasce dalla spalla, non è appoggiata sopra
                x, y = a + (b - a) * t; r = (r0 + (r1 - r0) * t) * U + (tratto * .5 if giro == 0 else -tratto * .5)
                if r > 0:
                    d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=(*bordo, 255) if giro == 0 else tinta(ali.osso))
    return im.resize(misura, Image.LANCZOS)
