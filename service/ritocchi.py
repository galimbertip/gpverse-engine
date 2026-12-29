"""Ritocchi senza neuroni alle righe di corsa e camminata: ciò che il modello di immagini sbaglia spesso e il codice può garantire.

- di fronte e di spalle la seconda metà del passo è lo specchio della prima, e un piede è sempre sollevato;
- di profilo la gamba lontana è un po' in ombra: senza, le due metà del passo sembrano lo stesso disegno;
- il numero di maglia lo disegna il servizio: il modello lo dimentica, lo storpia o ci aggiunge un nome.
"""
from __future__ import annotations

import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .imaging import _tieni_figura_principale, ritaglia
from .pose import manichino, sagoma_gambe

OMBRA = 0.84                       # luminosità della gamba lontana
TAGLIO_GAMBE = 0.66                # sotto questa altezza (quota della figura) ci sono solo le gambe


def _pieno(f: Image.Image) -> np.ndarray:
    return np.array(f.getchannel("A")) > 100


# ---- piedi ----------------------------------------------------------------------------------
def _asse(a: np.ndarray) -> int:
    """Colonna che divide le due gambe, presa all'altezza del bacino."""
    H = len(a)
    xs = np.nonzero(a[int(H * .52):max(int(H * .52) + 1, int(H * .62))].any(0))[0]
    c = int((xs.min() + xs.max()) / 2) if len(xs) else a.shape[1] // 2
    # lì intorno, la colonna più vuota dal ginocchio in giù: le scarpe possono sconfinare oltre il centro
    r = max(1, int(H * .035))
    pieni = a[int(H * .77):, max(0, c - r):c + r + 1].sum(0) if H > 20 else np.array([])
    if not len(pieni):
        return c
    x = max(0, c - r) + np.arange(len(pieni))
    return int(x[np.lexsort((abs(x - c), pieni))[0]])


def piede_sollevato(f: Image.Image) -> float:
    """Di fronte e di spalle: quanto un piede è più in alto dell'altro (quota della figura). Positivo = quello a sinistra nell'immagine."""
    a = _pieno(f)
    if not a.any():
        return 0.0
    x = _asse(a)
    fondo = [int(np.nonzero(p.any(1))[0].max()) if p.any() else 0 for p in (a[:, :x], a[:, x + 1:])]
    return (fondo[1] - fondo[0]) / len(a)


def alza_piede(f: Image.Image, quanto: float) -> Image.Image:
    """Accorcia dal ginocchio in giù la gamba a sinistra (quanto > 0) o a destra (< 0): visto di fronte o di spalle, uno stinco piegato
    all'indietro si vede proprio così, più corto e con il piede più in alto."""
    a = np.array(f); H, W = a.shape[:2]
    x, y0 = _asse(_pieno(f)), int(H * .77)
    x0, x1 = (0, x) if quanto > 0 else (x, W)
    pezzo = a[y0:, x0:x1]
    m = pezzo[..., 3] > 100
    if not m.any():
        return f
    attuale = piede_sollevato(f) * (1 if quanto > 0 else -1)
    fondo = int(np.nonzero(m.any(1))[0].max()) + 1
    nuovo = max(round(fondo * 0.45), fondo - round((abs(quanto) - attuale) * H))      # più corto di così non sembra una gamba
    if nuovo >= fondo:
        return f
    corto = Image.fromarray(pezzo[:fondo]).resize((x1 - x0, nuovo), Image.LANCZOS)
    pezzo[:] = 0
    pezzo[:nuovo] = np.array(corto)
    return _tieni_figura_principale(Image.fromarray(a, "RGBA"))


# ---- specchio -------------------------------------------------------------------------------
def simmetrico(rif: Image.Image) -> bool:
    """Il personaggio è uguale a destra e a sinistra? Se tiene una spada in una mano, specchiarlo la sposterebbe nell'altra."""
    a = np.array(ritaglia(rif).convert("RGBA").resize((12, 30), Image.BOX)).astype(float)
    a[..., :3] *= a[..., 3:] / 255
    d = np.sqrt(((a - a[:, ::-1]) ** 2).sum(-1))
    return float(np.sort(d.ravel())[-24:].mean()) < 110


def specchia_passo(f: Image.Image, tutto: bool) -> Image.Image:
    """Lo stesso momento del passo con l'altra gamba: tutta la figura specchiata, o solo le gambe se il personaggio non è simmetrico."""
    if tutto:
        return ImageOps.mirror(f)
    a = np.array(f); H, W = a.shape[:2]
    x, y = _asse(_pieno(f)), int(H * TAGLIO_GAMBE)
    sotto = np.zeros_like(a[y:])
    xs = 2 * x - np.arange(W)
    ok = (xs >= 0) & (xs < W)
    sotto[:, ok] = a[y:, xs[ok]]
    a[y:] = sotto
    return Image.fromarray(a, "RGBA")


# ---- capelli e colori estranei --------------------------------------------------------------
def _increspatura(f: Image.Image) -> float:
    """Quanto è mosso il contorno dei capelli: circa 0,6 per una testa liscia o rasata, da 1,1 in su per i ricci."""
    f = ritaglia(f)
    a = np.array(f.resize((max(1, round(f.width * 900 / f.height)), 900), Image.LANCZOS).getchannel("A")) > 128
    xs = np.nonzero(a[60])[0]
    if not len(xs):
        return 0.0
    cx, k, raggi = (xs.min() + xs.max()) / 2, np.arange(110), []
    for g in np.radians(np.linspace(-170, -10, 120)):
        x, y = np.clip((cx + np.cos(g) * k).astype(int), 0, a.shape[1] - 1), (62 + np.sin(g) * k).astype(int)
        v = np.flatnonzero(a[y.clip(0), x] & (y >= 0))
        raggi.append(int(v.max()) if len(v) else 0)
    r = np.array(raggi, float)
    return float((r - np.convolve(np.pad(r, 10, mode="edge"), np.ones(21) / 21, "valid"))[8:-8].std())


def capelli_diversi(frames: list[Image.Image]) -> list[int]:
    """Fotogrammi con i capelli molto più lisci del resto della riga (ricci diventati capelli rasati)."""
    v = [_increspatura(f) for f in frames]
    return [i for i, x in enumerate(v) if max(v) > 0.9 and x < max(v) * 0.65] if len(v) > 1 else []


def _barba(f: Image.Image, in_piedi: float | None = None) -> float:
    """Quota di scuro nella metà bassa del viso. `in_piedi`: altezza della figura in piedi, quando la posa è più bassa (in ginocchio)."""
    a = np.array(ritaglia(f)); H = in_piedi or len(a)
    z = a[int(H * .085):max(int(H * .085) + 1, int(H * .135))]
    m = z[..., 3] > 128
    return float(((z[..., :3] @ [0.299, 0.587, 0.114])[m] < 70).mean()) if m.any() else 0.0


def _mento_scoperto(f: Image.Image) -> float | None:
    """Quanta pelle si vede sul mento, di fronte: quasi niente con la barba. La testa si cerca sopra il busto, così vale anche a braccia alzate."""
    f = ritaglia(f); a = np.array(f.getchannel("A")) > 128; H = len(a)
    xs = np.nonzero(a[int(H * .45):int(H * .58)])[1]
    if not len(xs):
        return None

    def cima(x, l):
        ys = np.flatnonzero(a[:, max(0, int(x - l)):int(x + l) + 1].mean(1) > .5)
        return int(ys[0]) if len(ys) else None
    x = int(np.median(xs)); y = cima(x, max(1, H * .015))
    if y is None:
        return None
    tratti, h = [], H - y
    for q in range(y + int(h * .03), y + int(h * .09)):          # larghezza e centro della testa
        if a[q, x]:
            s, d = np.flatnonzero(~a[q, :x]), np.flatnonzero(~a[q, x:])
            s, d = (s[-1] + 1 if len(s) else 0), (x + d[0] if len(d) else a.shape[1])
            tratti.append((d - s, (s + d) / 2))
    if not tratti:
        return None
    w, cx = np.median(np.array(tratti), axis=0); y = cima(cx, w * .1)
    if y is None or w < 12:
        return None
    r, g, b = np.moveaxis(np.array(f)[..., :3].astype(int), -1, 0)
    pelle = (r > g + 18) & (g > b + 8) & (r > 110) & a
    z = lambda k: pelle[int(y + w * k):int(y + w * (k + .08)) + 1, max(0, int(cx - w * .32)):int(cx + w * .32)]
    if not z(.72).size or z(.72).mean() < .5:                    # il viso non è dove dovrebbe: meglio non giudicare
        return None
    return float(min(z(k).mean() if z(k).size else 0 for k in (.96, 1.04, 1.12, 1.20)))


def barba_mancante(frames: list[Image.Image], rif: Image.Image) -> list[int]:
    """Di fronte: il riferimento ha la barba e il fotogramma no."""
    vero = _mento_scoperto(rif)
    if vero is None or vero > .12:
        return []
    return [i for i, m in enumerate(map(_mento_scoperto, frames)) if m is not None and m > .32]


def altra_persona(nuovo: Image.Image, altri: list[Image.Image], altezze: list[float] | None = None) -> bool:
    """Un fotogramma rifatto che ha perso (o preso) barba e capigliatura rispetto a quelli buoni della riga.
    `altezze` (del nuovo, poi degli altri): le altezze in piedi nelle azioni. In ginocchio il viso occupa più spazio e senza questa misura
    venivano scartati disegni perfetti; la forma dei capelli lì non si confronta, elmi e teste chinate la cambiano."""
    if not altri:
        return False
    if altezze:
        return abs(_barba(nuovo, altezze[0]) - float(np.median([_barba(f, h) for f, h in zip(altri, altezze[1:])]))) > 0.15
    return abs(_barba(nuovo) - float(np.median([_barba(f) for f in altri]))) > 0.10 or 0 in capelli_diversi([nuovo, *altri])


def colori_estranei(frames: list[Image.Image], minimo: float = 0.006, rif: Image.Image | None = None, tinte: int = 0) -> list[int]:
    """Fotogrammi con una macchia di colore vivo che nel resto della riga non c'è (un pezzo di braccio arancione sulla maglia).
    Con `rif`, nelle azioni, si guardano macchie più grandi e un colore che il personaggio ha già non è estraneo: un'altra posa scopre altre parti."""
    if rif is not None:
        n = len(frames); return [i for i in colori_estranei([*frames, rif], .02, tinte=12) if i < n]
    if len(frames) < 3:
        return []
    quote = []
    for f in frames:
        a = np.array(f.getchannel("A")) > 200
        h = np.array(f.convert("RGB").convert("HSV")).astype(int)[a]
        vivi = h[(h[:, 1] > 120) & (h[:, 2] > 90)][:, 0]
        q = np.bincount(vivi, minlength=256) / max(1, len(h))
        quote.append(np.convolve(np.concatenate([q[-2:], q, q[:2]]), np.ones(5), "valid"))
    q = np.array(quote)
    # `tinte`: anche una tinta vicina vale come già vista (lo stesso rosso appena più chiaro non è un colore nuovo)
    vicine = np.max([np.roll(q, k, 1) for k in range(-tinte, tinte + 1)], 0)
    return [i for i in range(len(q)) if ((q[i] > minimo) & (np.delete(vicine, i, 0).max(0) < q[i] * 0.2)).any()]


# ---- passo completo -------------------------------------------------------------------------
def passo_frontale(frames: list[Image.Image], rif: Image.Image, animazione: str, vista: str, scartati: set[int]) -> tuple[list[Image.Image], dict]:
    """Riga di fronte o di spalle: per ogni posa della prima metà del ciclo sceglie il disegno migliore, garantisce il piede sollevato
    e ricava la seconda metà specchiando. Così le gambe si alternano sempre."""
    n = len(frames)
    if n < 2 or n % 2:
        return frames, {}
    tutto, m = simmetrico(rif), n // 2
    attesi = [piede_sollevato(manichino(animazione, vista, i, n, 460)) for i in range(n)]
    buoni = [i for i in range(n) if i not in scartati] or list(range(n))
    out, usati, alzati = [None] * n, {}, []
    for i in range(m):
        def adatto(j):             # meglio lo stesso momento del passo, e un piede già sollevato
            dist = min((j - i) % m, (i - j) % m)
            return dist * 0.05 + (j != i) * 0.01 + abs(abs(piede_sollevato(frames[j])) - abs(attesi[i]))
        j = min(buoni, key=adatto)
        f, su = ritaglia(frames[j]), piede_sollevato(frames[j])
        if su * attesi[i] < 0 and abs(su) > 0.02:
            f = specchia_passo(f, tutto)
        if abs(piede_sollevato(f)) < abs(attesi[i]) * 0.75:
            f = alza_piede(f, attesi[i]); alzati.append(i)
        out[i], out[i + m] = f, specchia_passo(f, tutto)
        usati[str(i)] = j
    return out, {"passo": {"disegni_usati": usati, "piede_alzato": alzati, "seconda_meta": "specchiata" if tutto else "gambe specchiate"}}


def _regioni(m: np.ndarray) -> np.ndarray:
    """Etichetta le zone collegate (4 vicini) di una maschera: tratti orizzontali uniti da una riga all'altra."""
    et = np.zeros(m.shape, int); padre = [0]

    def radice(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]; i = padre[i]
        return i
    for y, r in enumerate(m):
        b = np.flatnonzero(np.diff(np.concatenate(([0], r.astype(int), [0]))))
        for x0, x1 in zip(b[::2], b[1::2]):
            sopra = {radice(v) for v in np.unique(et[y - 1, x0:x1]) if v} if y else set()
            k = min(sopra) if sopra else len(padre)
            if not sopra:
                padre.append(k)
            for v in sopra:
                padre[v] = k
            et[y, x0:x1] = k
    return np.array([radice(i) for i in range(len(padre))])[et]


def ombra_gamba_lontana(f: Image.Image, animazione: str, vista: str, indice: int, totale: int) -> Image.Image:
    """Scurisce la gamba più lontana dalla camera, zona di colore per zona di colore (calza, pelle), seguendo la posa prevista."""
    a = np.array(f); H, W = a.shape[:2]
    y0 = int(H * 0.60)
    guida = np.array(sagoma_gambe(animazione, vista, indice, totale).resize((W, H), Image.NEAREST))[y0:]
    vicina, lontana = np.argwhere(guida == 1), np.argwhere(guida == 2)
    if not len(vicina) or not len(lontana):
        return f
    sotto = a[y0:]
    lum = sotto[..., :3].astype(int) @ [299, 587, 114] / 1000
    et = _regioni((sotto[..., 3] > 150) & (lum > 75))
    for k in np.unique(et)[1:]:
        p = np.argwhere(et == k)
        if len(p) < H * W * 0.0008 or p[:, 0].min() == 0 and lum[tuple(p.T)].mean() < 90:
            continue
        c = p[::max(1, len(p) // 60)]
        dv = ((c[:, None] - vicina[None, ::7]) ** 2).sum(-1).min(1)
        dl = ((c[:, None] - lontana[None, ::7]) ** 2).sum(-1).min(1)
        if (dl < dv).mean() > 0.6:
            zona = et == k
            sotto[..., :3][zona] = (sotto[..., :3][zona] * OMBRA).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


# ---- numero di maglia -----------------------------------------------------------------------
_COLORI = {"white": (250, 250, 250), "black": (24, 24, 26), "red": (214, 32, 38), "yellow": (250, 208, 40), "gold": (226, 178, 58), "golden": (226, 178, 58),
           "blue": (32, 74, 190), "green": (24, 140, 62), "orange": (240, 128, 32)}
_NUMERO = re.compile(rf"(?:,?\s*\b(?:with|and|wearing|bearing|featuring|displaying)\s+)?(?:\b(?:the|a|an)\s+)?(?:\b(?:large|big|bold|printed)\s+)*(?:\b({'|'.join(_COLORI)})\s+)?"
                     r"(?:\b(?:jersey |shirt )?number|\bno\.|#)\s*#?(\d{1,2})\b(?:\s+(?:printed\s+)?on\s+(?:the|his|her|its)\s+(?:front|back|chest|shirt|jersey)(?:\s+and\s+(?:back|front))?)?", re.I)


def numero_ritrovato(testo_it: str, descr_en: str) -> str:
    """Il modello di testo a volte dimentica il numero di maglia nella traduzione: lo si rimette."""
    m = re.search(r"\b(?:numero|number|n[°.])\s*#?(\d{1,2})\b|#(\d{1,2})\b", testo_it, re.I)
    n = m and (m.group(1) or m.group(2))
    return descr_en if not n or _NUMERO.search(descr_en) else f"{descr_en.rstrip(' .,;')}, number {n} on the shirt"


def separa_numero(descr_en: str) -> tuple[str, str | None, tuple[int, int, int] | None]:
    """Toglie il numero di maglia dalla descrizione per il modello. Restituisce (descrizione, numero, colore richiesto)."""
    m = _NUMERO.search(descr_en)
    if not m:
        return descr_en, None, None
    t = _NUMERO.sub("", descr_en)
    t = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", t))
    return re.sub(r"([,;])(\s*[,;])+", r"\1", t).strip(" ,;"), m.group(2), _COLORI.get((m.group(1) or "").lower())


# vista → (larghezza del numero, spostamento verso il lato visibile, altezza del numero, centro), in quote del corpo sotto il collo
_POSTI = {"fronte": (1.0, 0.0, 0.085, 0.150), "retro": (1.0, 0.0, 0.150, 0.190),
          "fronte_sinistra": (0.72, -0.045, 0.085, 0.150), "fronte_destra": (0.72, 0.045, 0.085, 0.150),
          "retro_sinistra": (0.72, 0.035, 0.150, 0.190), "retro_destra": (0.72, -0.035, 0.150, 0.190)}


def cancella_numero(f: Image.Image, numero: str, vista: str = "fronte") -> Image.Image:
    """Toglie il numero stampato da stampa_numero, continuando la stoffa (anche a strisce) che c'è sopra e sotto."""
    a = np.array(f).astype(float); m = a[..., 3] > 100
    if vista not in _POSTI or m.sum() < 50:
        return f
    largo, dx, alto, centro = _POSTI[vista]
    y, x = _collo(m); corpo = len(a) - y
    h, cy, cx = alto * corpo * 1.16, y + centro * corpo, x + dx * corpo
    l = h * largo * (.34 * len(numero) + .1)
    y0, y1, x0, x1 = int(cy - h / 2), int(cy + h / 2) + 1, max(0, int(cx - l)), min(a.shape[1], int(cx + l) + 1)
    if y0 < 1 or y1 >= len(a) or x1 - x0 < 3:
        return f
    t = ((np.arange(y0, y1) - y0 + 1) / (y1 - y0 + 1))[:, None, None]
    nuovo = a[y0 - 1, x0:x1][None] * (1 - t) + a[y1, x0:x1][None] * t
    dentro = (a[y0:y1, x0:x1, 3] > 200)[..., None]
    a[y0:y1, x0:x1, :3] = np.where(dentro, nuovo[..., :3], a[y0:y1, x0:x1, :3])
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def _collo(a: np.ndarray) -> tuple[int, int]:
    """(riga, colonna) del punto più stretto tra testa e spalle."""
    H = len(a)
    larg = a.sum(1).astype(float)
    y0 = int(H * .03) + int(larg[int(H * .03):int(H * .30)].argmax())      # parte dalle spalle o dalla testa, la più larga
    testa = int(larg[:max(2, int(H * .12))].argmax())
    fine = max(testa + 2, y0 if y0 > testa + H * .04 else int(H * .5))
    y = testa + int(larg[testa:fine].argmin())
    xs = np.nonzero(a[y])[0]
    return y, int((xs.min() + xs.max()) / 2) if len(xs) else a.shape[1] // 2


def stampa_numero(f: Image.Image, numero: str, vista: str, colore: tuple[int, int, int] | None = None) -> Image.Image:
    """Disegna il numero sulla maglia, dritto e leggibile: bianco bordato di scuro, o scuro su una maglia chiara."""
    if vista not in _POSTI:
        return f
    largo, dx, alto, centro = _POSTI[vista]
    a = np.array(f); m = a[..., 3] > 100
    if m.sum() < 50:
        return f
    y, x = _collo(m)
    corpo = len(a) - y
    h, cy, cx = alto * corpo, y + centro * corpo, x + dx * corpo
    zona = a[int(cy - h / 2):int(cy + h / 2) + 1, max(0, int(cx - h * .6)):int(cx + h * .6) + 1]
    chiara = float(zona[zona[..., 3] > 100][:, :3].mean()) > 170 if (zona[..., 3] > 100).any() else False
    dentro = colore or ((24, 24, 26) if chiara else (250, 250, 250))
    fuori = (250, 250, 250) if sum(dentro) < 260 else (24, 24, 26)
    k = 480
    font = ImageFont.load_default(k)
    b = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), numero, font=font, stroke_width=k // 7)
    t = Image.new("RGBA", (b[2] - b[0], b[3] - b[1]), (*fuori, 0))
    d = ImageDraw.Draw(t)
    d.text((-b[0], -b[1]), numero, font=font, fill=(*fuori, 255), stroke_width=k // 7, stroke_fill=(*fuori, 255))
    d.text((-b[0], -b[1]), numero, font=font, fill=(*dentro, 255), stroke_width=k // 20, stroke_fill=(*dentro, 255))
    s = h / t.height
    t = t.resize((max(1, round(t.width * s * largo)), max(1, round(h))), Image.LANCZOS)
    out = f.copy()
    strato = Image.new("RGBA", f.size, (0, 0, 0, 0))
    strato.paste(t, (round(cx - t.width / 2), round(cy - t.height / 2)))
    out.alpha_composite(strato)
    if vista.startswith("fronte"):          # un pugno alzato davanti al petto resta davanti al numero
        viso = a[int(y * .55):max(int(y * .55) + 1, int(y * .8)), max(0, x - 3):x + 4, :3].reshape(-1, 3)
        r, o = a[..., :3].astype(int), np.array(out)
        pelle = np.median(viso, axis=0)
        mano = (np.abs(r - pelle).sum(-1) < 70) & (pelle.max() - pelle.min() > 40)
        mano[:y + 2] = False
        o[mano] = a[mano]
        out = Image.fromarray(o, "RGBA")
    out.putalpha(f.getchannel("A"))         # il numero non esce mai dalla sagoma
    return out
