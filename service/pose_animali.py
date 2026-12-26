"""Sagome guida per animali a quattro zampe: un manichino grigio nella posa giusta per ogni fotogramma.

Come per le persone (pose.py) serve solo da esempio di posa al modello e per i controlli: non compare mai nel risultato.
Lo scheletro è a tre dimensioni, con le proporzioni misurate sul disegno di riferimento dell'animale.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .pose import ANGOLO_VISTA

# Angoli in gradi: 0 = verso il basso, positivo = in avanti. Per ogni zampa (fase, coscia o braccio, piega).
_CICLI = {
    "camminata": {"davanti": [(0, 26, 2), (.30, 4, 3), (.60, -24, 6), (.72, -14, 48), (.86, 18, 50), (1, 26, 2)],
                  "dietro": [(0, 44, 52), (.30, 20, 56), (.60, -8, 46), (.72, 2, 82), (.86, 36, 86), (1, 44, 52)]},
    "trotto": {"davanti": [(0, 34, 4), (.22, 4, 3), (.45, -32, 10), (.60, -14, 92), (.80, 24, 98), (1, 34, 4)],
               "dietro": [(0, 50, 54), (.22, 18, 56), (.45, -20, 34), (.60, -6, 88), (.80, 40, 96), (1, 50, 54)]},
    # galoppo: 0 raccolto in volo, .25 spinta delle zampe dietro, .5 disteso in volo, .75 appoggio davanti
    "galoppo": {"davanti": [(0, -34, 44), (.14, 8, 84), (.25, 42, 48), (.5, 62, 6), (.75, 4, 3), (.88, -30, 12), (1, -34, 44)],
                "dietro": [(0, 66, 58), (.14, 42, 52), (.25, 14, 48), (.5, -46, 16), (.62, -26, 60), (.75, 16, 96), (.88, 52, 84), (1, 66, 58)]},
    # volo: zampe raccolte sotto al petto davanti, distese indietro dietro; oscillano appena
    "volo": {"davanti": [(0, 26, 92), (.5, 16, 104), (1, 26, 92)], "dietro": [(0, -22, 34), (.5, -32, 46), (1, -22, 34)]},
}
# sfasamento di ogni zampa: dietro vicina, dietro lontana, davanti vicina, davanti lontana (vicina = quella dal lato della camera)
_SFASA = {"camminata": (0, .5, .75, .25), "trotto": (0, .5, .5, 0), "galoppo": (.03, -.05, .03, -.06), "volo": (0, -.12, 0, -.12)}
_FERMO = {"davanti": (3, 2), "dietro": (22, 58)}
ANDATURA = {"camminata": "camminata", "corsa": "galoppo", "volo": "volo", "fermo": "fermo"}


@dataclass(frozen=True)
class Corpo:
    """Proporzioni rispetto alla distanza spalla-anca (= 1)."""
    zampa: float = 0.78          # altezza della spalla da terra
    torace: float = 0.42         # spessore del torace


def andatura(animazione: str, vista: str) -> str:
    """Di fronte e di spalle il galoppo non si legge e non è simmetrico: si usa il trotto, che a metà ciclo è lo specchio di sé stesso."""
    a = ANDATURA[animazione]
    return "trotto" if a == "galoppo" and vista in ("fronte", "retro") else a


def _ciclo(passo: str, quale: str, fase: float) -> tuple[float, float]:
    if passo == "fermo":
        return _FERMO[quale]
    f, a, b = zip(*_CICLI[passo][quale])
    return float(np.interp(fase % 1, f, a)), float(np.interp(fase % 1, f, b))


def _scheletro(passo: str, fase: float, c: Corpo) -> tuple[list, float]:
    """Palline (parte, centro, raggio, grigio) in coordinate avanti, sinistra, alto; e quanto l'animale è sollevato da terra."""
    onda = math.tau * fase
    inclina = math.radians({"galoppo": 9 * math.sin(onda), "fermo": 0}.get(passo, 0))
    volo = 0.10 * max(0.0, math.cos(2 * onda)) if passo == "galoppo" else 0.02 * abs(math.sin(2 * onda)) if passo == "trotto" else 0.0
    schiena = 0.07 * math.cos(onda) if passo == "galoppo" else 0.0     # raccolto = schiena curva, disteso = schiena piatta

    def gira(x, y, z):
        return np.array([x * math.cos(inclina) - z * math.sin(inclina), y, x * math.sin(inclina) + z * math.cos(inclina)])

    def verso(p, gradi, lungo):
        g = math.radians(gradi)
        return p + np.array([math.sin(g), 0, -math.cos(g)]) * lungo
    pal: list = []

    def tratto(parte, p, q, r0, r1, grigio):
        for k in np.linspace(0, 1, max(2, int(np.linalg.norm(q - p) / 0.02))):
            pal.append((parte, p + (q - p) * k, r0 + (r1 - r0) * k, grigio))
    stretto = 1 - abs(schiena) * 1.2
    anca, spalla = gira(-.5 * stretto, 0, 0), gira(.5 * stretto, 0, 0)
    mezzo = gira(0, 0, schiena + .02)
    t = c.torace / 2
    tratto("busto", anca, mezzo, t * .80, t * .78, 165); tratto("busto", mezzo, spalla, t * .78, t, 165)
    base = spalla + gira(.02, 0, t * .35)
    nuca = base + gira(.27, 0, .30 if passo != "galoppo" else .20)
    tratto("collo", base, nuca, t * .72, .135, 175)
    pal.append(("testa", nuca + gira(.05, 0, .03), .165, 205))
    tratto("muso", nuca + gira(.10, 0, 0), nuca + gira(.33, 0, -.05), .10, .07, 205)
    for s in (1, -1):
        tratto("orecchio", nuca + gira(0, .09 * s, .14), nuca + gira(-.05, .11 * s, .27), .05, .02, 150)
    dondola = .06 * math.sin(onda)
    coda = anca + gira(-.12, 0, t * .5)
    meta = coda + gira(-.22, dondola, .06)
    tratto("coda", coda, meta, .06, .05, 185); tratto("coda", meta, meta + gira(-.17, dondola, .15), .05, .03, 185)

    dv, dl, fv, fl = _SFASA.get(passo, (0, 0, 0, 0))
    L = c.zampa
    punte = []
    for lato, sd, sf, g in ((1, dv, fv, 220), (-1, dl, fl, 115)):
        y = t * .52 * lato
        a, piega = _ciclo(passo, "davanti", fase + sf)
        sp = spalla + np.array([0, y, -t * .25]); lungo = L - t * .25
        go = verso(sp, a, lungo * .52); po = verso(go, a - piega, lungo * .44)
        tratto("zampa", sp, go, .085, .058, g); tratto("zampa", go, po, .055, .042, g)
        tratto("zampa", po, verso(po, a - piega + 78, .07), .042, .038, g); punte.append(po[2] - .042)
        a, piega = _ciclo(passo, "dietro", fase + sd)
        an = anca + np.array([0, y, -t * .15]); lungo = L - t * .15
        gi = verso(an, a, lungo * .42); ga = verso(gi, a - piega, lungo * .40)
        pi = verso(ga, a - piega + (piega * .75 if piega < 70 else 40), lungo * .31)
        tratto("zampa", an, gi, .125, .075, g); tratto("zampa", gi, ga, .068, .046, g); tratto("zampa", ga, pi, .044, .040, g)
        tratto("zampa", pi, pi + np.array([.07, 0, 0]) if piega < 70 else verso(pi, a - piega + 90, .06), .042, .038, g); punte.append(pi[2] - .042)
    giu = min(punte)
    return [(n, p - [0, 0, giu - volo], r, g) for n, p, r, g in pal], volo


def fase_di(animazione: str, vista: str, indice: int, totale: int) -> float:
    p = andatura(animazione, vista)
    return indice / totale + {"camminata": .08, "trotto": .10}.get(p, 0)


def manichino(animazione: str, vista: str, indice: int, totale: int, unita: int = 200, corpo: Corpo = Corpo(), grande: bool = True,
              pelo: tuple[int, int, int] | None = None) -> tuple[Image.Image, dict]:
    """Manichino RGBA ritagliato e i suoi riferimenti: quanto sta sollevato da terra e dove cade il centro del busto (in frazione di altezza e larghezza).
    Con `pelo` la sagoma è liscia e del colore dell'animale: niente giunture né grigio che il modello possa ricopiare."""
    a = math.radians(ANGOLO_VISTA[vista])
    k = 2 if grande else 1
    U, W = unita * k, unita * k * 4
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pal, volo = _scheletro(andatura(animazione, vista), fase_di(animazione, vista, indice, totale), corpo)

    def schermo(p):
        vicino = p[0] * math.cos(a) + p[1] * math.sin(a)
        return W / 2 + (-p[0] * math.sin(a) + p[1] * math.cos(a)) * U, W * .75 - (p[2] - vicino * .12) * U, vicino
    parti: dict = {}
    for n, p, r, g in pal:
        if n == "zampa" and vista != "sinistra":   # la zampa lontana è scura solo di lato: di fronte il modello la dipingerebbe di un altro colore
            g = 200
        if pelo:
            g = tuple(int(v * (.80 if n == "orecchio" else 1)) for v in pelo)
        # ogni parte ha il suo contorno, così le zampe incrociate restano leggibili
        parti.setdefault((n, g, n in ("zampa", "orecchio") and p[1] > 0), []).append((*schermo(p), r * U, g))
    strati = sorted(parti.values(), key=lambda q: np.mean([x[2] for x in q]))
    if pelo:
        strati = [[x for s in strati for x in s]]
    for punti in strati:
        for b, scuro in ((.022 * U, True), (0, False)):
            for x, y, _, r, g in punti:
                d.ellipse((x - r - b, y - r - b, x + r + b, y + r + b), fill=(30, 30, 30, 255) if scuro else (*(g if pelo else (g, g, g)), 255))
    if k > 1:
        im = im.resize((W // k, W // k), Image.LANCZOS)
    bb = im.getbbox(); fig = im.crop(bb)
    centro = (W / k / 2 - bb[0]) / fig.width
    return fig, {"unita": unita, "sollevato": volo * unita / fig.height, "centro_x": centro}


def misura_corpo(rif: Image.Image) -> Corpo:
    """Zampe lunghe o corte, corpo snello o tozzo: lette sul profilo del riferimento (animale fermo, di lato)."""
    a = np.asarray(rif.getchannel("A")) > 100
    ys, xs = np.nonzero(a)
    if not len(ys):
        return Corpo()
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    H, W = a.shape
    pancia, dorso = [], []
    for x in range(int(W * .42), int(W * .66), max(1, W // 60)):       # tra le zampe davanti e quelle dietro
        c = np.flatnonzero(a[:, x])
        if len(c):
            pancia.append(c[-1]); dorso.append(c[0])
    if not pancia:
        return Corpo()
    base, _ = manichino("fermo", "sinistra", 0, 1, 200, grande=False)
    unita = W / (base.width / 200)              # distanza spalla-anca stimata dalla lunghezza totale
    spesso = float(np.median(pancia) - np.median(dorso)) / unita
    sotto = float(H - np.percentile(pancia, 40)) / unita
    torace = min(.75, max(.28, spesso * 1.12))
    return Corpo(zampa=round(min(1.15, max(.32, sotto + torace * .42 - .10)), 3), torace=round(torace, 3))


def griglia(n: int) -> tuple[int, int]:
    """Colonne e righe: le celle restano quadrate, così un animale lungo è disegnato grande."""
    return {1: (1, 1), 2: (2, 1), 4: (2, 2)}[n]


def foglio_guida(animazione: str, vista: str, indici: list[int], totale: int, colore: tuple[int, int, int], corpo: Corpo, cella: int = 512) -> Image.Image:
    return disponi([manichino(animazione, vista, i, totale, 200, corpo) for i in indici], colore, cella)


def disponi(fig: list[tuple[Image.Image, dict]], colore: tuple[int, int, int], cella: int = 512) -> Image.Image:
    """Le pose richieste in griglia (da sinistra a destra, dall'alto in basso) sul fondo da togliere, tutte alla stessa scala."""
    col, rig = griglia(len(fig))
    s = min(cella * .84 / max(f.width for f, _ in fig), cella * .80 / max(f.height * (1 + i["sollevato"]) for f, i in fig))
    out = Image.new("RGB", (col * cella, rig * cella), colore)
    for n, (f, i) in enumerate(fig):
        f = f.resize((round(f.width * s), round(f.height * s)), Image.LANCZOS)
        x, y = (n % col) * cella, (n // col) * cella
        out.paste(f, (x + (cella - f.width) // 2, y + round(cella * .92 - f.height * (1 + i["sollevato"]))), f)
    return out


# ---- controlli e allineamento -----------------------------------------------------------------
def _maschera(f: Image.Image, lato: int = 96) -> np.ndarray:
    """Sagoma portata in un quadrato senza deformarla, appoggiata in basso e centrata."""
    a = f.getchannel("A").point(lambda v: 255 if v > 100 else 0)
    bb = a.getbbox()
    if not bb:
        return np.zeros((lato, lato), bool)
    a = a.crop(bb); s = lato / max(a.size)
    a = a.resize((max(1, round(a.width * s)), max(1, round(a.height * s))))
    q = Image.new("L", (lato, lato)); q.paste(a, ((lato - a.width) // 2, lato - a.height))
    return np.asarray(q) > 127


def somiglianza(a: Image.Image, b: Image.Image) -> float:
    """Quanto due sagome si sovrappongono (0-1)."""
    x, y = _maschera(a), _maschera(b)
    u = (x | y).sum()
    return float((x & y).sum() / u) if u else 0.0


def guarda_a_destra(f: Image.Image, guida: Image.Image, margine: float = .03) -> bool:
    return somiglianza(ImageOps.mirror(f), guida) > somiglianza(f, guida) + margine


def troppe_zampe(f: Image.Image) -> bool:
    """Più di quattro zampe: vicino a terra la sagoma si divide in cinque o più pezzi per un buon tratto."""
    a = np.asarray(f.getchannel("A")) > 100
    ys = np.flatnonzero(a.any(1))
    if not len(ys):
        return False
    y0, H = int(ys[0]), int(ys[-1] - ys[0] + 1)
    righe = 0
    for r in a[y0 + int(H * .74):y0 + int(H * .97)]:
        b = np.flatnonzero(np.diff(np.concatenate(([0], r.astype(np.int8), [0]))))
        righe += int(((b[1::2] - b[::2]) >= max(2, H * .02)).sum() >= 5)
    return righe >= H * .04


def fotogrammi_fermi(frames: list[Image.Image], guide: list[Image.Image], soglia: float = .90) -> list[int]:
    """Due pose che dovrebbero essere diverse e invece sono uguali: segnala quella più lontana dalla sua guida."""
    out: set[int] = set()
    n = len(frames)
    for i in range(n):
        for j in range(i + 1, n):
            # nel passo, a mezzo ciclo la sagoma è quasi la stessa (cambiano solo zampa vicina e lontana): lì non è un errore
            if i in out or j in out or somiglianza(guide[i], guide[j]) > .80:
                continue
            if somiglianza(frames[i], frames[j]) > soglia:
                out.add(min((i, j), key=lambda k: somiglianza(frames[k], guide[k])))
    return sorted(out)


def _profilo_zampe(f: Image.Image, guida: Image.Image, info: dict, unita: int) -> np.ndarray:
    """Dove stanno le zampe lungo il corpo: quanta figura c'è, colonna per colonna, nel terzo più basso."""
    a = np.asarray(allinea(f, guida, info, guida.height).getchannel("A")) > 100
    ys = np.flatnonzero(a.any(1)); h = np.zeros(40)
    if not len(ys):
        return h
    zona = a[:ys[-1] + 1][-max(1, int((ys[-1] - ys[0] + 1) * .36)):]
    x = ((np.arange(a.shape[1]) - a.shape[1] / 2) / unita + 1.6) / 3.2 * 40
    np.add.at(h, np.clip(x.astype(int), 0, 39), zona.sum(0))
    return h / max(1, h.sum())


def zampe_da_fermo(frames: list[Image.Image], guide: list[tuple[Image.Image, dict]], rif: Image.Image, corpo: Corpo, unita: int = 200) -> list[int]:
    """Pose in cui il modello ha ricopiato le zampe dell'animale fermo invece di quelle della guida.
    Soglie tarate sulla prima prova vera (cane, V.0.7.0): lì le pose sbagliate stavano a 3-3,7 volte, quelle accettabili sotto 2."""
    fermo = manichino("fermo", "sinistra", 0, 1, unita, corpo)
    base = _profilo_zampe(rif, *fermo, unita)
    lontano = lambda a, b: float(np.abs(np.cumsum(a - b)).sum() * .08)
    out = []
    for i, (f, g) in enumerate(zip(frames, guide)):
        p = _profilo_zampe(f, *g, unita)
        dalla_guida = lontano(p, _profilo_zampe(g[0], *g, unita))
        if dalla_guida > .20 and dalla_guida > 2.5 * lontano(p, base):
            out.append(i)
    return out


def allinea(f: Image.Image, guida: Image.Image, info: dict, altezza_guida: int) -> Image.Image:
    """Stessa grandezza del corpo in tutti i fotogrammi, busto sempre al centro della cella, sollevato da terra quando la posa è in volo.
    `altezza_guida` è l'altezza della guida nella scala finale."""
    pieni = lambda im: int((np.asarray(im.getchannel("A")) > 100).sum())
    s_guida = altezza_guida / guida.height
    s = s_guida * math.sqrt(pieni(guida) / max(1, pieni(f)))
    f = f.resize((max(1, round(f.width * s)), max(1, round(f.height * s))), Image.LANCZOS)
    cx = f.width * info["centro_x"]
    mezza = math.ceil(max(cx, f.width - cx))
    out = Image.new("RGBA", (2 * mezza, f.height + round(info["sollevato"] * altezza_guida)))
    out.paste(f, (round(mezza - cx), 0))
    return out


def respiro(f: Image.Image, n: int, quanto: float = .024) -> list[Image.Image]:
    """Animale fermo che respira: il corpo si alza appena, le zampe restano ferme. Gratis, dal solo riferimento."""
    W, H = f.size
    taglio = round(H * .62)
    su, giu = f.crop((0, 0, W, taglio)), f.crop((0, taglio, W, H))
    out = []
    for i in range(n):
        d = round(H * quanto * (1 - math.cos(math.tau * i / n)) / 2)
        q = Image.new("RGBA", (W, H + round(H * quanto)))
        base = q.height - H
        q.paste(su.resize((W, taglio + d), Image.LANCZOS), (0, base - d)); q.paste(giu, (0, base + taglio))
        out.append(q)
    return out
