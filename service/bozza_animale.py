"""Bozza di posa fatta con l'animale vero: testa, corpo e coda ritagliati dal riferimento, zampe ridisegnate nella posa che serve.

Serve al modello come punto di partenza. Con un manichino grigio il modello ne ricopia anche le giunture; con il solo animale fermo
ne ricopia le zampe ferme (prove vere del 26/12). Così invece parte già dall'aspetto giusto e dalla posa giusta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .ali import Ali, disegna_ala
from .pose_animali import _SFASA, _ciclo, andatura, fase_di


LATO = 600


@dataclass
class Pezzi:
    corpo: Image.Image                 # riferimento senza zampe
    spalla: tuple[float, float]        # attacco delle zampe davanti
    anca: tuple[float, float]
    terra: float                       # riga del suolo
    larghe: tuple[float, float]        # spessore di una zampa davanti e dietro
    colori: tuple[np.ndarray, np.ndarray]   # colore lungo la zampa, dall'attacco al piede
    bordo: tuple[int, int, int]
    tratto: int
    dorso: float = 0.0                 # riga della schiena
    coda: Image.Image | None = None    # coda bassa, che scende dietro alle zampe: sta sotto alla coscia


def _gruppi(v: np.ndarray, buco: int) -> list[np.ndarray]:
    i = np.flatnonzero(v)
    return np.split(i, np.flatnonzero(np.diff(i) > buco) + 1) if len(i) else []


def _pezzo_piu_grande(m: np.ndarray) -> np.ndarray:
    im = Image.fromarray((m * 255).astype(np.uint8)); meglio, quanti = np.zeros_like(m), 0
    im = im.copy()
    for n in range(1, 40):
        a = np.asarray(im); y, x = np.unravel_index(int((a == 255).argmax()), a.shape)
        if a[y, x] != 255:
            break
        ImageDraw.floodfill(im, (int(x), int(y)), n)
        p = np.asarray(im) == n
        if p.sum() > quanti:
            meglio, quanti = p, p.sum()
    return meglio


def _trova_zampe(m: np.ndarray, fondo: np.ndarray, alto: np.ndarray) -> tuple[int, int, int, int] | None:
    """Prima e ultima colonna delle zampe davanti e di quelle dietro. Non conta dove cadono nel disegno: con coda o collo lunghi il corpo non sta al centro."""
    H, W = m.shape
    gruppi = [g for g in _gruppi(fondo > H * .82, max(2, W // 60)) if len(g) > W * .012 and fondo[g].max() > H * .86]
    # sopra a una zampa c'è il corpo; una coda che tocca terra è bassa e sottile
    gruppi = [g for g in gruppi if np.percentile(fondo[g] - alto[g], 75) > H * .34]
    if len(gruppi) < 2:
        return None
    vuoti = [(int(b[0] - a[-1]), k) for k, (a, b) in enumerate(zip(gruppi, gruppi[1:]))]
    k = max(vuoti)[1]                                                            # il vuoto più largo è la pancia
    dav, die = gruppi[:k + 1], gruppi[k + 1:]
    f0, f1, h0, h1 = int(dav[0][0]), int(dav[-1][-1]), int(die[0][0]), int(die[-1][-1])
    pancia = float(np.median(fondo[f1 + (h0 - f1) // 4:max(f1 + (h0 - f1) * 3 // 4, f1 + (h0 - f1) // 4 + 1)]))
    alte = [g for g in _gruppi(fondo > pancia + (H - pancia) * .45, max(2, W // 40)) if len(g) > W * .02]      # la zampa intera, non solo il piede
    for g in alte:
        if g[0] <= f1 and g[-1] >= f0 and g[-1] < h0:
            f0, f1 = min(f0, int(g[0])), max(f1, int(g[-1]))
        if g[0] <= h1 and g[-1] >= h0 and g[0] > f1:
            h0 = min(h0, int(g[0]))
    return f0, f1, h0, h1


def smonta(rif: Image.Image) -> Pezzi | None:
    """Separa le zampe dal corpo sul riferimento (animale fermo che guarda a sinistra). None se le zampe non si distinguono."""
    k = min(1.0, LATO / max(rif.size))           # la bozza è solo un punto di partenza: piccola è più veloce
    a = np.array(rif.convert("RGBA").resize((max(1, round(rif.width * k)), max(1, round(rif.height * k))), Image.LANCZOS)); m = a[..., 3] > 100
    ys, xs = np.nonzero(m)
    if not len(ys):
        return None
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; m = a[..., 3] > 100
    H, W = m.shape
    fondo = np.where(m.any(0), H - 1 - m[::-1].argmax(0), 0)                    # contorno di sotto, colonna per colonna
    alto = np.where(m.any(0), m.argmax(0), H)
    zampe = _trova_zampe(m, fondo, alto)
    if zampe is None:
        return None
    f0, f1, h0, h1 = zampe
    if h0 - f1 < W * .08:
        return None
    mezzo = slice(f1 + int((h0 - f1) * .25), max(f1 + int((h0 - f1) * .75), f1 + int((h0 - f1) * .25) + 1))
    pancia = float(np.median(fondo[mezzo]))
    if not H * .3 < pancia < H * .92:
        return None
    # righe a cui tagliare: dove la pancia incontra le zampe
    scarto = max(2, W // 60)
    taglio_d = float(np.median(fondo[min(W - 1, f1 + scarto):min(W, f1 + 4 * scarto)]))
    libere = fondo[f1 + scarto:h0]
    taglio_p = float(min(np.percentile(libere, 8), pancia)) if len(libere) else pancia
    taglio_d = min(taglio_d, pancia + H * .08)
    dorso = float(np.median(alto[mezzo]))
    spesso = pancia - dorso
    riga = int(pancia + (H - pancia) * .55)
    tratti = [t for t in _gruppi(m[riga], 1) if len(t) > W * .015]
    meta = (f1 + h0) / 2
    td = [t for t in tratti if t.mean() < meta and t[-1] >= f0 - W * .03]; tp = [t for t in tratti if t.mean() >= meta and t[0] <= h1 + W * .01]
    if not td or not tp:
        return None
    dietro = np.flatnonzero(m[int(min(H - 1, taglio_p + spesso * .1))])[-1]     # la natica, sotto la coda
    # coda bassa (lupo, volpe): oltre il retro delle zampe c'è ancora figura. La natica è lì, non sulla punta della coda
    retro = int(np.flatnonzero(m[int(H - (H - pancia) * .30):].any(0) & (np.arange(W) <= h1))[-1])
    sotto = m[int(max(0, taglio_p - spesso * .18)):].any(0)
    coda_bassa = dietro > retro + W * .06 or bool(sotto[int(retro + W * .06):].any())      # anche una coda che scende e poi risale
    if coda_bassa:
        dietro = retro
    sx = float(np.mean([t.mean() for t in td])) if len(td) > 1 else float((td[0][0] + td[0][-1]) / 2)
    U = (dietro - sx) / 1.24
    if U < W * .14:
        return None
    # una sola macchia può contenere due zampe affiancate
    largo = lambda t: min(min(len(x) for x in t), U * .17)
    lum = a[..., :3] @ [0.299, 0.587, 0.114]
    bordo_m = m & ~(np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))) > 0)
    bordo = np.median(a[..., :3][bordo_m], axis=0)
    scuro = float(bordo @ [0.299, 0.587, 0.114])

    def colori(x0, x1, y0):
        """Colore mediano a ogni altezza della zampa, senza contare le linee di contorno: così i calzini bianchi restano al loro posto."""
        out = []
        for q in range(24):
            r = slice(int(y0 + (H - y0) * q / 24), max(int(y0 + (H - y0) * (q + 1) / 24), int(y0 + (H - y0) * q / 24) + 1))
            z = m[r, x0:x1] & (lum[r, x0:x1] > scuro + 28)
            out.append(np.median(a[r, x0:x1, :3][z], axis=0) if z.sum() > 6 else (out[-1] if out else np.median(a[int(dorso + spesso * .5), f1:h0, :3], axis=0)))
        # l'ultima fetta è quasi tutta unghie e contorno: il piede prende il colore appena sopra
        out[22:] = [out[21]] * 2
        q = np.array(out); lisci = q.copy()                      # via le fasce sottili (ombre, linee dei muscoli); i calzini, che arrivano al piede, restano
        for i in range(24):
            lisci[i] = np.median(q[max(0, i - 3):min(24, i + 4)], axis=0)
        return lisci
    ys_ = np.arange(H)[:, None]; xs_ = np.arange(W)[None, :]
    c = a.copy(); coda = None
    if coda_bassa:
        t = a.copy(); t[..., 3][:, :max(0, int(retro - .10 * U))] = 0
        t[..., 3][(xs_ <= retro + 1) & (ys_ > taglio_p + spesso * .10)] = 0
        t[..., 3][~_pezzo_piu_grande(t[..., 3] > 100)] = 0             # via le schegge del tallone
        coda = Image.fromarray(t); c[..., 3][:, retro + 2:] = 0
    c[..., 3][(ys_ > taglio_d) & (xs_ >= f0 - scarto) & (xs_ <= f1 + scarto)] = 0
    c[..., 3][(ys_ > taglio_p + spesso * .10) & (xs_ >= h0 - scarto)] = 0
    # la natica finisce tonda, non ad angolo
    ax, ay = dietro - .24 * U, taglio_p - spesso * .18
    c[..., 3][(ys_ > ay) & (xs_ > ax) & (((xs_ - ax) / (.24 * U + 2)) ** 2 + ((ys_ - ay) / (.26 * U)) ** 2 > 1)] = 0
    # via le spine di contorno rimaste sotto la pancia dove c'era il gomito
    o = Image.fromarray(((c[..., 3] > 100) * 255).astype(np.uint8)); n = 2 * max(1, round(W / 150)) + 1
    o = np.asarray(o.filter(ImageFilter.MinFilter(n)).filter(ImageFilter.MaxFilter(n))) > 0
    c[..., 3][~o & (ys_ > min(taglio_d, taglio_p) - spesso * .05)] = 0
    ld, lp = largo(td), largo(tp)
    sy, ay = taglio_d - spesso * .30, taglio_p - spesso * .18
    return Pezzi(Image.fromarray(c), (sx, sy), (float(ax), ay), float(H), (float(min(ld, 1.2 * lp)), float(min(lp, 1.3 * ld))),
                 (colori(max(0, f0 - scarto), f1 + scarto, sy), colori(h0, retro + 2 if coda_bassa else W, ay)), tuple(int(x) for x in bordo), max(2, round(H / 120)), dorso, coda)


def _piega(im: Image.Image, x0: float, x1: float, dy: float) -> Image.Image:
    """Inarca (dy > 0) o distende la schiena: le colonne tra spalla e anca salgono al massimo di dy, testa e coda restano dove sono."""
    a = np.array(im); out = np.zeros_like(a)
    for x in range(a.shape[1]):
        t = (2 * x - x0 - x1) / (x1 - x0)
        s = round(dy * max(0.0, 1 - t * t) ** 1.5)
        out[:, x] = np.roll(a[:, x], -s, axis=0)
    return Image.fromarray(out)


def bozza(p: Pezzi, animazione: str, indice: int, totale: int, ali: Ali | None = None) -> tuple[Image.Image, dict]:
    """L'animale nella posa richiesta, di profilo verso sinistra. Stessi valori di ritorno del manichino."""
    passo = andatura(animazione, "sinistra"); fase = fase_di(animazione, "sinistra", indice, totale)
    onda = math.tau * fase
    inclina = 7 * math.sin(onda) if passo == "galoppo" else 4 + 3 * math.sin(onda) if passo == "volo" else 0.0
    volo = .10 * max(0.0, math.cos(2 * onda)) if passo == "galoppo" else 0.0
    U = math.dist(p.spalla, p.anca)
    W, H = p.corpo.size
    Ua = max(U, min(1.6 * U, .40 * W))                                   # apertura delle ali: conta la lunghezza di tutto l'animale, non solo del busto
    mg = int(max(max(W, H) * .5, Ua * 1.75 if ali else 0))
    tela = Image.new("RGBA", (W + 2 * mg, H + 2 * mg)); tela.paste(p.corpo, (mg, mg))
    coda = None
    if p.coda is not None:
        coda = Image.new("RGBA", tela.size); coda.paste(p.coda, (mg, mg))
    if passo == "galoppo":
        tela = _piega(tela, p.spalla[0] + mg, p.anca[0] + mg, .06 * U * math.cos(onda))
    cx, cy = (p.spalla[0] + p.anca[0]) / 2 + mg, (p.spalla[1] + p.anca[1]) / 2 + mg
    # guarda a sinistra: per alzare il davanti si gira in senso orario
    tela = tela.rotate(-inclina, Image.BICUBIC, center=(cx, cy))
    if coda is not None:
        coda = coda.rotate(-inclina, Image.BICUBIC, center=(cx, cy))
    r = math.radians(inclina)

    def gira(q):
        x, y = q[0] + mg - cx, q[1] + mg - cy
        return np.array([cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)])

    def verso(q, gradi, lungo):                      # in avanti = verso sinistra
        g = math.radians(gradi)
        return q + np.array([-math.sin(g), math.cos(g)]) * lungo
    sp, an = gira(p.spalla), gira(p.anca)
    dv, dl, fv, fl = _SFASA.get(passo, (0, 0, 0, 0))
    ld, lp = p.larghe
    zampe = {}
    for vicina, sd, sf in ((False, dl, fl), (True, dv, fv)):
        sposta = np.array([0, 0]) if vicina else np.array([-.05 * U, -.03 * U])
        L = p.terra - p.spalla[1]
        a, piega = _ciclo(passo, "davanti", fase + sf)
        go = verso(sp + sposta, a, L * .50); po = verso(go, a - piega, L * .43); pu = verso(po, a - piega + 76, ld * .55)
        dav = [(sp + sposta, ld * .80), (go, ld * .56), (po, ld * .46), (pu, ld * .44)]
        L = p.terra - p.anca[1]
        a, piega = _ciclo(passo, "dietro", fase + sd)
        gi = verso(an + sposta, a, L * .40); ga = verso(gi, a - piega, L * .39)
        d3 = a - piega + (piega * .75 if piega < 70 else 40)
        pi = verso(ga, d3, L * .27); pu = verso(pi, d3 + 78, lp * .55)
        die = [(an + sposta, U * .22), (gi, lp * .92), (ga, lp * .48), (pi, lp * .44), (pu, lp * .44)]
        zampe[vicina] = [(dav, p.colori[0]), (die, p.colori[1])]
    k = 2
    S = (tela.width * k, tela.height * k)

    def dischi(punti):
        lunghi = [float(np.linalg.norm(b[0] - a_[0])) for a_, b in zip(punti, punti[1:])]
        tot, fatto = sum(lunghi) or 1, 0.0
        for (q0, r0), (q1, r1), l in zip(punti, punti[1:], lunghi):
            for t in np.linspace(0, 1, max(2, int(l / 2.5))):
                yield q0 + (q1 - q0) * t, r0 + (r1 - r0) * t, (fatto + l * t) / tot
            fatto += l

    def disegna(gruppo, scurisci, solo_bordo=False, senza_bordo=False):
        im = Image.new("RGBA", S); d = ImageDraw.Draw(im)
        for punti, col in gruppo:
            if not senza_bordo:
                for (x, y), rr, _ in dischi(punti):
                    rr += p.tratto * .5; d.ellipse(((x - rr) * k, (y - rr) * k, (x + rr) * k, (y + rr) * k), fill=(*p.bordo, 255))
            if not solo_bordo:
                for (x, y), rr, t in dischi(punti):
                    rr -= p.tratto * .5; c = tuple(int(v * scurisci) for v in col[min(23, int(t * 24))])
                    d.ellipse(((x - rr) * k, (y - rr) * k, (x + rr) * k, (y + rr) * k), fill=(*c, 255))
        return im.resize(tela.size, Image.LANCZOS)
    if ali:
        aperte = fase if passo == "volo" else None
        dorso = p.dorso + .05 * (p.spalla[1] - p.dorso)
        attacco, fine = gira((p.spalla[0] + .14 * U, dorso + .10 * U)), gira((p.spalla[0] + .82 * U, dorso + .07 * U))
        out = Image.new("RGBA", tela.size)
        if aperte is not None:                                          # chiusa, l'ala lontana è nascosta dal corpo
            out = disegna_ala(tela.size, attacco + [-.06 * U, -.02 * U], fine, Ua, ali, aperte, False, p.bordo, p.tratto, r)
        out.alpha_composite(disegna(zampe[False], .74))
    else:
        out = disegna(zampe[False], .74)
    if coda is not None:
        out.alpha_composite(coda)
    out.alpha_composite(disegna(zampe[True], 1, solo_bordo=True))       # il contorno sta sotto al corpo, il pelo sopra: nessun cerchio all'attacco
    out.alpha_composite(tela)
    out.alpha_composite(disegna(zampe[True], 1, senza_bordo=True))
    if ali:
        out.alpha_composite(disegna_ala(tela.size, attacco, fine, Ua, ali, aperte, True, p.bordo, p.tratto, r))
    # contorno unico attorno a tutta la figura, anche dove il corpo è stato tagliato
    al = out.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    dentro = al.filter(ImageFilter.MinFilter(2 * (p.tratto // 2) + 1 if p.tratto > 2 else 3))
    b = np.array(out); orlo = (np.asarray(al) > 0) & ~(np.asarray(dentro) > 0)
    b[orlo] = (*p.bordo, 255); b[np.asarray(al) == 0] = 0
    out = Image.fromarray(b)
    bb = out.getbbox(); fig = out.crop(bb)
    if passo == "volo":                                                  # in aria: il corpo resta alla sua quota anche quando le ali scendono sotto i piedi
        terra = cy + 1.15 * Ua + .07 * U * math.sin(onda - .6)
        return fig, {"unita": U, "sollevato": max(0.0, terra - bb[3]) / fig.height, "centro_x": (cx - bb[0]) / fig.width}
    return fig, {"unita": U, "sollevato": volo * U / fig.height, "centro_x": (cx - bb[0]) / fig.width}


def fedelta(p: Pezzi, rif: Image.Image) -> float:
    """Quanto la bozza rimessa in piedi coincide con l'animale di partenza (0-1), dalla pancia in su: lì si vedono coda e natica scambiate, le zampe cambiano comunque."""
    k = p.corpo.width / max(1, rif.getbbox()[2] - rif.getbbox()[0])
    r = rif.crop(rif.getbbox()); r = r.resize((max(1, round(r.width * k)), max(1, round(r.height * k))), Image.LANCZOS)
    b, _ = bozza(p, "camminata", 0, 1)
    h = int((p.spalla[1] + p.anca[1]) / 2 + .10 * math.dist(p.spalla, p.anca)); W = max(r.width, b.width)
    x, y = (np.asarray(q.crop((0, 0, W, h)).getchannel("A")) > 100 for q in (r, b))
    return float((x & y).sum() / max(1, (x | y).sum()))
