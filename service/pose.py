"""Sagome guida: un manichino grigio nella posa giusta per ogni fotogramma di camminata e corsa.

Servono SOLO come esempio di posa per il modello di immagini (come il manichino di legno di chi disegna):
non compaiono mai nel risultato. Lo scheletro è a tre dimensioni, quindi la stessa posa vale per ogni vista.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# (fase del passo, angolo della coscia in avanti, piega del ginocchio) per UNA gamba; l'altra è mezzo ciclo più avanti
_PASSI = {
    "corsa": [(0.0, 34, 18), (0.12, 8, 30), (0.35, -30, 12), (0.48, -18, 75), (0.62, 14, 112), (0.78, 52, 92), (0.88, 54, 62), (1.0, 34, 18)],
    "camminata": [(0.0, 26, 4), (0.12, 14, 14), (0.30, -4, 6), (0.50, -26, 14), (0.62, -14, 52), (0.76, 14, 62), (0.90, 28, 24), (1.0, 26, 4)],
}
# fase del primo fotogramma, busto in avanti, ampiezza delle braccia, piega del gomito
_MODI = {"corsa": (0.35, 10, 48, 95), "camminata": (0.0, 2, 26, 18)}
# Azioni che non si ripetono: una riga per ogni momento, dall'inizio alla fine.
# (busto in avanti, coscia e ginocchio della gamba vicina, della gamba lontana, braccio e gomito vicini, lontani, braccia aperte di lato, salto)
_AZIONI = {
    # si calcia con la gamba vicina alla camera: caricamento, discesa, impatto, accompagnamento
    "tiro": [(14, -42, 78, 24, 12, 48, 35, -48, 30, 0, 0), (8, -12, 66, 8, 16, 14, 25, -20, 30, 0, 0),
             (-6, 34, 10, -6, 12, -34, 25, 36, 30, 0, 0), (-14, 74, 6, -14, 8, -52, 20, 52, 35, 0, 0)],
    # si raccoglie, stacca, è in alto con le ginocchia piegate, atterra a braccia alzate
    "esultanza": [(12, 40, 74, 40, 74, -20, 60, -20, 60, 22, 0), (0, 4, 6, 4, 6, 0, 10, 0, 10, 140, .10),
                  (0, 34, 96, 12, 70, 0, 8, 0, 8, 152, .24), (4, 14, 26, 14, 26, 0, 12, 0, 12, 146, 0)],
    # guardia con il pugno al fianco, passo, pugno a braccio teso in affondo, ritorno in guardia
    "attacco": [(2, -20, 14, 24, 20, -58, 122, 42, 100, 0, 0), (10, -26, 16, 34, 32, -14, 100, 34, 100, 0, 0),
                (16, -36, 6, 46, 44, 86, 3, -28, 108, 0, 0), (5, -20, 14, 26, 24, 36, 92, 44, 92, 0, 0)],
    # in piedi con l'arma alta davanti al petto (tirata dietro la schiena il modello aggiungeva un terzo braccio), fendente che scende, affondo, arma bassa davanti
    "attacco_arma": [(-6, -6, 10, 12, 14, 14, 96, -14, 16, 0, 0), (8, -26, 16, 34, 32, 20, 52, 0, 60, 0, 0),
                     (16, -36, 6, 46, 44, 84, 4, -34, 40, 0, 0), (18, -30, 10, 42, 40, 34, 14, -24, 40, 0, 0)],
    # mani raccolte al petto, tirate indietro, palmi in avanti a braccia tese, si rilassa
    "magia": [(0, -8, 10, 12, 14, 18, 118, 26, 112, 0, 0), (-8, -12, 12, 16, 20, -48, 112, -36, 112, 0, 0),
              (14, -32, 8, 40, 38, 88, 3, 76, 6, 0, 0), (4, -12, 12, 20, 20, 44, 52, 34, 60, 0, 0)],
    # si irrigidisce, sbalzato indietro, barcolla, ritrova l'equilibrio
    "colpito": [(-4, 4, 8, -8, 10, -8, 40, 14, 40, 0, 0), (-24, 26, 14, -18, 16, 58, 26, 74, 20, 0, 0),
                (-14, 12, 24, -30, 10, 34, 46, 44, 46, 0, 0), (6, 14, 28, -14, 18, 10, 60, 22, 60, 0, 0)],
    # ginocchia molli, cede, in ginocchio diritto, in ginocchio piegato in avanti
    "sconfitta": [(8, 16, 30, -8, 22, -6, 20, 12, 20, 0, 0), (18, 34, 76, 10, 62, 4, 24, 16, 24, 0, 0),
                  (6, 4, 92, -4, 86, -2, 14, 8, 14, 0, 0), (44, 6, 94, -2, 88, 8, 8, 16, 8, 0, 0)],
}
# da quale vista ogni azione si capisce, e quindi ha la sagoma guida
_DI_LATO = {"sinistra", "fronte_sinistra", "retro_sinistra"}
# direzione dell'arma nei quattro momenti (0 = in basso, 90 = avanti): mai sopra la testa né sotto i piedi, così l'altezza resta quella del corpo
_ARMA = {"attacco_arma": [160, 124, 88, 48], "colpito_arma": [122, 126, 118, 112], "sconfitta_arma": [68, 74, 82, 88]}
# con l'arma: la tiene davanti la mano vicina, l'altro braccio resta indietro. Due braccia tese in avanti il modello le disegna come due spade
_AZIONI.update(colpito_arma=[(-4, 4, 8, -8, 10, 22, 58, -10, 14, 0, 0), (-24, 26, 14, -18, 16, 52, 38, -22, 12, 0, 0),
                             (-14, 12, 24, -30, 10, 34, 52, -18, 14, 0, 0), (6, 14, 28, -14, 18, 12, 66, -8, 16, 0, 0)], sconfitta_arma=_AZIONI["sconfitta"])
LUNGHEZZA_ARMA = .28
# il momento in cui il colpo arriva, tra 0 (inizio) e 1 (fine)
_IMPATTO = {"tiro": 2 / 3, "attacco": 2 / 3, "attacco_arma": 2 / 3, "attacco_distanza": 2 / 3, "magia": 2 / 3}
_VISTE_AZIONI = {**{k: _DI_LATO for k in ("attacco", "attacco_arma", "magia", "colpito", "colpito_arma", "sconfitta", "sconfitta_arma")}, "tiro": {"sinistra", "fronte_sinistra", "retro_sinistra"}, "esultanza": {"fronte", "retro", "fronte_sinistra", "retro_sinistra"}}
ANGOLO_VISTA = {"fronte": 0, "fronte_sinistra": 45, "sinistra": 90, "retro_sinistra": 135, "retro": 180}


def ha_guida(animazione: str, vista: str, fotogrammi: int) -> bool:
    if animazione in _AZIONI:
        return vista in _VISTE_AZIONI[animazione] and fotogrammi >= 2
    return animazione in _PASSI and vista in ANGOLO_VISTA and fotogrammi >= 2


def ripete(animazione: str) -> bool:
    """Camminata e corsa sono cicli di due passi uguali: solo lì una posa si può ricavare da un'altra."""
    return animazione in _PASSI


def _azione(animazione: str, indice: int, totale: int) -> list[float]:
    r = _AZIONI[animazione]; t = indice / max(1, totale - 1) * (len(r) - 1)
    return [float(np.interp(t, range(len(r)), v)) for v in zip(*r)]


def salti(animazione: str, totale: int) -> list[float]:
    """Quanto è sollevato da terra ogni fotogramma, rispetto all'altezza del personaggio: nel foglio i piedi stanno tutti sulla stessa linea."""
    return [round(_azione(animazione, i, totale)[-1], 3) for i in range(totale)] if animazione in _AZIONI else [0.0] * totale


def impatto(animazione: str, totale: int) -> int | None:
    """Il fotogramma del colpo: è lì che il gioco fa partire il danno, il suono o l'effetto."""
    return round(_IMPATTO[animazione] * (totale - 1)) if animazione in _IMPATTO and totale > 1 else None


def _gamba(animazione: str, fase: float) -> tuple[float, float]:
    f, c, g = zip(*_PASSI[animazione])
    return float(np.interp(fase % 1, f, c)), float(np.interp(fase % 1, f, g))


# di fronte e di spalle la falcata non si vede: si parte un po' più avanti nel passo, dove un piede è sempre ben sollevato
_ANTICIPO_FRONTALE = 0.12


def _scheletro_azione(animazione: str, indice: int, totale: int) -> list[tuple[str, np.ndarray, np.ndarray, float, int]]:
    busto, cv, gv, cl, gl, bv, ev, bl, el, aperte, _ = _azione(animazione, indice, totale)

    def lungo(p, gradi, lunghezza, lato=0, apri=0.0):      # apri: 0 = nel piano del passo, 90 = di lato, 180 = in alto
        a, o = math.radians(gradi), math.radians(apri)
        return p + np.array([math.sin(a) * math.cos(o), math.sin(o) * lato, -math.cos(a) * math.cos(o)]) * lunghezza

    def disteso(stinco):       # in ginocchio il piede si stende a terra, sulla linea dello stinco
        return 1 - min(1.0, max(0.0, (-stinco - 45) / 30)) if animazione.startswith("sconfitta") else 1
    bacino = np.array([0.0, 0, 0]); collo = lungo(bacino, 180 - busto, 0.30); testa = lungo(collo, 180 - busto * .5, 0.11)
    seg = [("busto", bacino + [0, 0, 0.02], collo - [0, 0, 0.05], 0.15, 170), ("testa", testa, testa, 0.135, 205), ("naso", testa + [.05, 0, 0], testa + [.082, 0, -.012], 0.03, 205)]       # il naso dice da che parte si guarda
    for lato, coscia, ginocchio, b, gomito, grigio in ((1, cv, gv, bv, ev, 215), (-1, cl, gl, bl, el, 120)):
        anca = bacino + [0, 0.055 * lato, 0]
        gin = lungo(anca, coscia, 0.24); cav = lungo(gin, coscia - ginocchio, 0.23)
        seg += [("coscia", anca, gin, 0.085, grigio), ("stinco", gin, cav, 0.06, grigio), ("piede", cav, lungo(cav, coscia - ginocchio + 90 * disteso(coscia - ginocchio), 0.085), 0.05, grigio)]
        spalla = collo + [0, 0.105 * lato, -0.045]; go = lungo(spalla, b, 0.155, lato, aperte)
        mano = lungo(go, b + (0 if aperte > 60 else gomito), 0.15, lato, aperte + (gomito if aperte > 60 else 0))
        seg += [("braccio", spalla, go, 0.055, grigio), ("avambraccio", go, mano, 0.045, grigio)]
        if lato == 1 and animazione in _ARMA:
            g = float(np.interp(indice / max(1, totale - 1) * 3, range(4), _ARMA[animazione]))
            seg.append(("arma", mano, lungo(mano, g, LUNGHEZZA_ARMA), 0.022, 70))
    return seg


def _scheletro_di(animazione: str, vista: str, indice: int, totale: int, anticipo: bool = True):
    if animazione in _AZIONI:
        return _scheletro_azione(animazione, indice, totale)
    return _scheletro(animazione, indice / totale + (_ANTICIPO_FRONTALE if anticipo and vista in ("fronte", "retro") else 0))


def _scheletro(animazione: str, fase: float) -> list[tuple[str, np.ndarray, np.ndarray, float, int]]:
    """Segmenti (parte, inizio, fine, spessore, grigio); coordinate: avanti, sinistra del personaggio, alto."""
    inizio, busto, ampiezza, gomito = _MODI[animazione]
    fase += inizio

    def lungo(p, gradi, lunghezza):          # 0 = verso il basso, positivo = in avanti
        a = math.radians(gradi)
        return p + np.array([math.sin(a), 0, -math.cos(a)]) * lunghezza
    bacino = np.array([0.0, 0, 0])
    collo = lungo(bacino, 180 - busto, 0.30)
    testa = lungo(collo, 180 - busto * 0.5, 0.11)
    seg = [("busto", bacino + [0, 0, 0.02], collo - [0, 0, 0.05], 0.15, 170), ("testa", testa, testa, 0.135, 205)]
    for lato, sfasa, grigio in ((1, 0.0, 215), (-1, 0.5, 120)):
        coscia, ginocchio = _gamba(animazione, fase + sfasa)
        anca = bacino + [0, 0.055 * lato, 0]
        gin = lungo(anca, coscia, 0.24)
        cav = lungo(gin, coscia - ginocchio, 0.23)
        seg += [("coscia", anca, gin, 0.085, grigio), ("stinco", gin, cav, 0.06, grigio),
                ("piede", cav, lungo(cav, coscia - ginocchio + 90, 0.085), 0.05, grigio)]
        # il braccio va all'opposto della gamba dello stesso lato
        b = -ampiezza * math.cos(2 * math.pi * (fase + sfasa - (0.88 if animazione == "corsa" else 0.0)))
        spalla = collo + [0, 0.105 * lato, -0.045]
        go = lungo(spalla, b, 0.155)
        seg += [("braccio", spalla, go, 0.055, grigio), ("avambraccio", go, lungo(go, b + gomito, 0.15), 0.045, grigio)]
    return seg


def manichino(animazione: str, vista: str, indice: int, totale: int, altezza: int = 460, spada: bool = False) -> Image.Image:
    """Un manichino RGBA ritagliato sulla figura, posa `indice` di `totale`. `spada`: l'arma è disegnata come una spada d'acciaio, non come un'asta."""
    a = math.radians(ANGOLO_VISTA[vista])
    k, lato = 2, altezza * 2
    im = Image.new("RGBA", (lato * k, lato * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im)

    def schermo(p):
        x, vicino = -p[0] * math.sin(a) + p[1] * math.cos(a), p[0] * math.cos(a) + p[1] * math.sin(a)
        # camera appena sollevata: ciò che è più vicino sta un po' più in basso (non di fronte: nasconderebbe il piede sollevato)
        return (lato / 2 + x * altezza) * k, (lato / 2 - (p[2] - vicino * (0 if vista == "fronte" else 0.12)) * altezza) * k, vicino
    seg = [(schermo(p), schermo(q), s, g, parte) for parte, p, q, s, g in _scheletro_di(animazione, vista, indice, totale)]
    for (x0, y0, _), (x1, y1, _), s, g, parte in sorted(seg, key=lambda t: t[0][2] + t[1][2]):
        if parte == "arma" and spada:                 # un'asta scura il modello a volte la ricopia com'è
            o = np.array([x0, y0]); v = np.array([x1, y1]) - o; n = np.array([-v[1], v[0]]) / max(1e-6, np.hypot(*v)); r = s * altezza * k * .62
            forma = lambda q, e: [tuple(o + v * t + n * z) for t, z in ((.10 - e, q), (.86, q), (1 + e * 1.6, 0), (.86, -q), (.10 - e, -q))]
            d.polygon(forma(r + 5 * k, .02), fill=(30, 30, 30, 255)); d.polygon(forma(r, 0), fill=(196, 202, 210, 255))
            for a0, b0, w0, col in ((-.10, .10, r * 1.5, (96, 60, 34, 255)),):
                d.line((*(o + v * a0), *(o + v * b0)), fill=col, width=round(w0))
            for w0, col in ((r * 1.3 + 8 * k, (30, 30, 30, 255)), (r * 1.3, (150, 156, 165, 255))):
                e = 4 * k if w0 > r * 1.3 else 0; d.line((*(o + v * .10 - n * (r * 3 + e)), *(o + v * .10 + n * (r * 3 + e))), fill=col, width=round(w0))
            continue
        for bordo, col in ((5 * k, (30, 30, 30, 255)), (0, (g, g, g, 255))):
            r = s * altezza * k / 2 + bordo
            d.line((x0, y0, x1, y1), fill=col, width=round(2 * r))
            for x, y in ((x0, y0), (x1, y1)):
                d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    im = im.resize((lato, lato), Image.LANCZOS)
    return im.crop(im.getbbox())


def sagoma_gambe(animazione: str, vista: str, indice: int, totale: int, altezza: int = 300) -> Image.Image:
    """Dove sono le gambe nella posa prevista: 1 = quella vicina alla camera, 2 = quella lontana. Stesso ritaglio del manichino."""
    a = math.radians(ANGOLO_VISTA[vista])
    lato = altezza * 2
    tutto, gambe = Image.new("L", (lato, lato), 0), Image.new("L", (lato, lato), 0)
    da, dg = ImageDraw.Draw(tutto), ImageDraw.Draw(gambe)

    def schermo(p):
        vicino = p[0] * math.cos(a) + p[1] * math.sin(a)
        return lato / 2 + (-p[0] * math.sin(a) + p[1] * math.cos(a)) * altezza, lato / 2 - (p[2] - vicino * 0.12) * altezza
    for parte, p, q, s, grigio in _scheletro_di(animazione, vista, indice, totale, anticipo=False):
        p, q, r = schermo(p), schermo(q), s * altezza / 2 + 2.5
        da.line((*p, *q), fill=255, width=round(2 * r))
        for x, y in (p, q):
            da.ellipse((x - r, y - r, x + r, y + r), fill=255)
        if parte in ("coscia", "stinco", "piede"):
            dg.line((*p, *q), fill=1 if grigio > 200 else 2, width=5)
    return gambe.crop(tutto.getbbox())


def riga_manichini(animazione: str, vista: str, indici: list[int], totale: int, colore: tuple[int, int, int], w: int, h: int = 512, spada: bool = False) -> Image.Image:
    """Le pose richieste in fila, una per spazio uguale, sul fondo da togliere e con i piedi sulla stessa linea."""
    figure = [manichino(animazione, vista, i, totale, altezza=round(h * 0.86), spada=spada) for i in indici]
    spazio = w / len(figure)
    scala = min(1.0, h * 0.86 / max(f.height for f in figure), spazio * 0.82 / max(f.width for f in figure))
    riga = Image.new("RGB", (w, h), colore)
    for i, f in enumerate(figure):
        f = f.resize((max(1, round(f.width * scala)), max(1, round(f.height * scala))), Image.LANCZOS)
        riga.paste(f, (round((i + 0.5) * spazio - f.width / 2), round(h * 0.94) - f.height), f)
    return riga


def larghezze_attese(animazione: str, vista: str, totale: int) -> list[float] | None:
    """Per le azioni: larghezza della posa prevista rispetto all'altezza, fotogramma per fotogramma."""
    if animazione not in _AZIONI or not ha_guida(animazione, vista, totale):
        return None
    return [f.width / f.height for f in (manichino(animazione, vista, i, totale, 240) for i in range(totale))]


# ---- controlli ------------------------------------------------------------------------------
def larghezza_passo(f: Image.Image) -> float:
    """Quanto sono lontani i piedi A TERRA, rispetto all'altezza della figura (un piede sollevato all'indietro non conta)."""
    a = np.array(f.getchannel("A")) > 100
    a = a[a.any(1)]
    if not len(a):
        return 0.0
    xs = np.flatnonzero(a[int(len(a) * 0.87):].any(0))
    return float((xs.max() - xs.min()) / len(a)) if len(xs) else 0.0


def stessa_misura(frames: list[Image.Image], animazione: str, vista: str) -> list[Image.Image]:
    """Porta tutti i fotogrammi alla stessa grandezza del corpo: ogni figura diventa alta quanto prevede la sua posa (in falcata si è
    un po' più bassi che in passaggio). Il modello disegna alcune righe, e i fotogrammi rifatti, più grandi o più piccoli."""
    n = len(frames)
    altezze = [manichino(animazione, vista, i, n, 480).height for i in range(n)]
    if vista in ("fronte", "retro") and ripete(animazione):         # qui il corpo resta dritto: altezza unica
        altezze = [max(altezze)] * n
    out = []
    for f, h in zip(frames, altezze):
        out.append(f.resize((max(1, round(f.width * h / f.height)), h), Image.LANCZOS) if f.height != h else f)
    return out


def fotogrammi_uguali(frames: list[Image.Image], animazione: str, vista: str) -> list[int]:
    """Di profilo la falcata (gambe aperte) si alterna al passaggio (gambe raccolte), a un quarto di ciclo di distanza.
    Se due fotogrammi così hanno le gambe aperte uguali il personaggio scivola invece di correre: segnala quello più lontano dalla sua posa."""
    n = len(frames)
    if n < 4 or vista != "sinistra" or not ripete(animazione) or not ha_guida(animazione, vista, n):
        return []
    q = round(n / 4)
    vere = [larghezza_passo(f) for f in frames]
    attese = [larghezza_passo(manichino(animazione, vista, i, n, 240)) for i in range(n)]
    out: set[int] = set()
    for i in range(n):
        j = (i + q) % n
        largo, stretto = (i, j) if attese[i] > attese[j] else (j, i)
        if i in out or j in out or attese[largo] - attese[stretto] < 0.18:
            continue
        if vere[largo] - vere[stretto] < 0.06:
            out.add(max((i, j), key=lambda k: abs(vere[k] - attese[k])))
    return sorted(out)


def _lame(f: Image.Image) -> tuple[list[tuple], np.ndarray]:
    """Pezzi di metallo lunghi e stretti (lama, asta): centro, direzione, lunghezza e larghezza su una figura alta 400, più la loro maschera."""
    h = 400; g = f.resize((max(1, round(f.width * h / f.height)), h), Image.LANCZOS); c = np.asarray(g.convert("RGB").convert("HSV")).astype(int)
    metallo = (np.asarray(g.getchannel("A")) > 200) & (c[..., 1] < 70) & (c[..., 2] > 105) & (c[..., 2] < 245)
    im = Image.fromarray((metallo * 100).astype(np.uint8)); trovate, maschera = [], np.zeros(metallo.shape, bool)
    for y, x in zip(*np.nonzero(metallo[::3, ::3])):
        p = (int(x) * 3, int(y) * 3)
        if im.getpixel(p) != 100:
            continue
        ImageDraw.floodfill(im, p, 200); pezzo = np.asarray(im) == 200; im.paste(1, mask=Image.fromarray(pezzo))
        q = np.argwhere(pezzo)[:, ::-1].astype(float)
        if len(q) < 60:
            continue
        m = q.mean(0); d = np.linalg.eigh(np.cov((q - m).T))[1][:, 1]; lungo = float(np.ptp((q - m) @ d)); largo = len(q) / max(1, lungo)
        if lungo > 36 and lungo > largo * 4.5:
            trovate.append((m, d, lungo, largo)); maschera |= pezzo
    return trovate, maschera


def arma_doppia(f: Image.Image) -> bool:
    """Due lame lunghe che non sono sulla stessa retta: il modello ha disegnato la sua spada e anche quella della sagoma."""
    v = [x for x in _lame(f)[0] if x[2] >= 88 and 8 <= x[3] <= 17]
    return any(abs(a[1] @ b[1]) < .95 or abs((b[0] - a[0]) @ np.array([-a[1][1], a[1][0]])) >= 18 for i, a in enumerate(v) for b in v[i + 1:])


def asta_nera(f: Image.Image) -> bool:
    """Un'asta scura e piena al posto della spada: il modello ha ricopiato l'arma della sagoma."""
    h = 400; g = f.resize((max(1, round(f.width * h / f.height)), h), Image.LANCZOS); c = np.asarray(g.convert("RGB").convert("HSV")).astype(int)
    buio = (np.asarray(g.getchannel("A")) > 200) & (c[..., 2] < 95) & ((c[..., 1] < 80) | (c[..., 2] < 45))
    im = Image.fromarray((buio * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).point(lambda v: 100 if v else 0)
    while (p := np.argwhere(np.asarray(im) == 100)).size:
        ImageDraw.floodfill(im, (int(p[0][1]), int(p[0][0])), 200, thresh=0); pezzo = np.asarray(im) == 200; im.paste(1, mask=Image.fromarray(pezzo))
        q = np.argwhere(pezzo).astype(float)
        if len(q) < 60:
            continue
        m = q.mean(0); d = np.linalg.eigh(np.cov((q - m).T))[1][:, 1]; lungo = float(np.ptp((q - m) @ d))
        largo = len(q) / max(1, lungo)
        if 60 < lungo < 150 and 3 < largo < 8 and lungo > largo * 6 and m[0] < h * .62:      # più in basso ci sono gli stivali scuri
            return True
    return False


def _inclinazione(f: Image.Image) -> float:
    """Di quanti gradi la testa sta dietro il punto a metà tra i piedi, per chi guarda a sinistra (positivo = sbilanciato indietro)."""
    h = 300; a = np.asarray(f.getchannel("A").resize((max(1, round(f.width * h / f.height)), h))) > 128
    testa, piedi = (np.flatnonzero(a[int(h * y0):int(h * y1)].any(0)) for y0, y1 in ((.02, .12), (.90, 1)))
    if not len(testa) or not len(piedi):
        return 0.0
    return math.degrees(math.atan2((testa.min() + testa.max() - piedi.min() - piedi.max()) / 2, h * .88))


# gradi di sbilanciamento all'indietro nei quattro momenti di chi viene colpito
_SBILANCIO = (0, 14, 8, 0)


def piega_indietro(frames: list[Image.Image], massimo: float = 12) -> tuple[list[Image.Image], list[float]]:
    """Chi viene colpito si sbilancia: il modello lo disegna quasi dritto, qui la figura si inclina quanto basta perché il colpo si veda."""
    out, gradi = [], []
    for i, f in enumerate(frames):
        voluta = float(np.interp(i / max(1, len(frames) - 1) * 3, range(4), _SBILANCIO)); manca = voluta - _inclinazione(f)
        g = min(massimo, manca) if voluta > 1 and manca > 2 else 0.0; gradi.append(round(g, 1))
        if g:
            f = f.rotate(-g, Image.BICUBIC, expand=True); f = f.crop(f.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox())
        out.append(f)
    return out, gradi


def gambe_in_piu(f: Image.Image, arma: bool = False) -> bool:
    """Tre o più gambe: all'altezza degli stinchi la sagoma si divide in almeno tre pezzi, per un buon tratto. Con `arma` la lama abbassata non conta."""
    a = np.array(f.getchannel("A")) > 100
    if arma:                             # con un margine per il contorno scuro della lama
        a &= ~(np.asarray(Image.fromarray((_lame(f)[1] * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(13)).resize(f.size)) > 100)
    ys = np.nonzero(a.any(1))[0]
    if not len(ys):
        return False
    y0, H = int(ys.min()), int(ys.max() - ys.min() + 1)
    minimo = max(2, H * 0.02)
    righe = 0
    for r in a[y0 + int(H * 0.72):y0 + int(H * 0.92)]:
        b = np.flatnonzero(np.diff(np.concatenate(([0], r.astype(int), [0]))))
        righe += int(((b[1::2] - b[::2]) >= minimo).sum() >= 3)
    return righe >= H * 0.035


def orienta_sagoma(frames: list[Image.Image], animazione: str, vista: str) -> tuple[list[Image.Image], list[int]]:
    """Azioni di lato: un fotogramma si specchia solo se così ricalca meglio la sua sagoma. Luci e ombre del viso ingannano con elmi,
    cappucci e teste calve. Restituisce anche gli indici specchiati."""
    def maschere(f, h=160):          # allineata sul centro della figura e sul busto: un'arma tesa sposta il primo ma non il secondo
        a = f.getchannel("A").resize((max(1, round(f.width * h / f.height)), h)); xs = np.nonzero(np.asarray(a)[int(h * .02):int(h * .45)] > 100)[1]
        for centro in (a.width // 2, int(np.median(xs)) if len(xs) else a.width // 2):
            q = Image.new("L", (500, h)); q.paste(a, (250 - centro, 0)); yield np.asarray(q) > 100
    out, girati = [], []
    for i, f in enumerate(frames):
        altro = f.transpose(Image.FLIP_LEFT_RIGHT)
        guida, dritta, specchio = (list(maschere(x)) for x in (manichino(animazione, vista, i, len(frames), 200), f, altro))
        d = [float((g & s).sum() / max(1, (g | s).sum()) - (g & m).sum() / max(1, (g | m).sum())) for g, m, s in zip(guida, dritta, specchio)]
        viso = _verso_viso(f, altezza_in_piedi(f, animazione, vista, i, len(frames))) if vista == "sinistra" else None
        if min(d) > .05 or (max(d) >= -.05 and (viso > .13 if viso is not None else sum(d) / 2 > .05)):          # misure discordi: decide il viso
            f = altro; girati.append(i)
        out.append(f)
    return out, girati


def altezza_in_piedi(f: Image.Image, animazione: str, vista: str, i: int, n: int) -> float:
    """Altezza che la figura avrebbe in piedi: in ginocchio la testa occupa una parte più grande del disegno."""
    return f.height * manichino("camminata", vista, 1, 4, 240).height / manichino(animazione, vista, i, n, 240).height


def _verso_viso(f: Image.Image, h: float) -> float | None:
    """Dove sta la pelle del viso nella testa: negativo a sinistra, positivo a destra; None se non se ne vede."""
    a = np.asarray(f.convert("RGBA")).astype(int); r, g, b, al = (a[..., k] for k in range(4)); xs = np.flatnonzero((al[:int(h * .10)] > 128).any(0))
    if not len(xs):
        return None
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    p = ((al > 128) & (r > 90) & (r > g * 1.1) & (g > b * 1.03) & (r - b > 25) & (g > r * .5))[:int(h * .17), x0:x1]
    return float(np.nonzero(p)[1].mean() / (x1 - x0) - .5) if p.sum() > h * h * .0006 else None


def viso_al_contrario(frames: list[Image.Image], animazione: str, vista: str) -> list[int]:
    """Di profilo verso sinistra la pelle del viso sta a sinistra nella testa: qui sta chiaramente a destra."""
    v = [_verso_viso(f, altezza_in_piedi(f, animazione, vista, i, len(frames))) for i, f in enumerate(frames)]
    return [i for i, x in enumerate(v) if x is not None and x > .13]


def posa_sbagliata(frames: list[Image.Image], animazione: str, vista: str, minimo: float = .42) -> list[int]:
    """Fotogrammi che non seguono la loro sagoma (il personaggio è rimasto fermo). Sui disegni veri: giusti da 0,44 in su, il personaggio rimasto fermo sotto 0,41."""
    def m(f, h=160):                 # allineati sul busto
        a = np.asarray(f.getchannel("A").resize((max(1, round(f.width * h / f.height)), h))) > 100; xs = np.nonzero(a[int(h * .02):int(h * .45)])[1]
        q = np.zeros((h, 2000), bool); c = 1000 - (int(np.median(xs)) if len(xs) else a.shape[1] // 2); q[:, c:c + a.shape[1]] = a[:, :900]
        return q
    out = []
    for i, f in enumerate(frames):
        a, b = m(f), m(manichino(animazione, vista, i, len(frames), 200))
        if (a & b).sum() / max(1, (a | b).sum()) < minimo:
            out.append(i)
    return out


def testa_diversa(frames: list[Image.Image], rif: Image.Image, animazione: str, vista: str, soglia: float = 75) -> list[int]:
    """La cima della testa (capelli, elmo, cappuccio) ha lo stesso colore da ogni lato: se cambia, il modello ha ricopiato la testa liscia della sagoma."""
    def cima(f, h):
        a = np.asarray(f.convert("RGBA")).astype(float); y0 = int(np.flatnonzero((a[..., 3] > 128).any(1))[0]); t = a[y0 + int(h * .012):y0 + int(h * .05)]; m = t[..., 3] > 200
        return np.median(t[m][:, :3], 0) if m.sum() >= 8 else None
    base = cima(rif, rif.height); out = []
    for i, f in enumerate(frames):
        c = cima(f, altezza_in_piedi(f, animazione, vista, i, len(frames)))
        if base is not None and c is not None and float(np.linalg.norm(c - base)) > soglia:
            out.append(i)
    return out
