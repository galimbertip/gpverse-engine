"""generate_illustration: illustrazioni complete per giochi e storie: copertine, schermate di apertura, scene con personaggi.

- la scena la disegna il modello, senza scritte; può ricevere fino a tre personaggi già generati, per ritrovarli uguali;
- titolo e sottotitolo li compone il servizio in vettoriale, nella zona più tranquilla dell'immagine: mai lettere sbagliate;
- un'illustrazione già fatta (`immagine`) può ricevere un titolo nuovo senza spendere neuroni.
"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from html import escape
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image, ImageFilter

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _carica_con_alfa, _carica_immagine, _salva, _slug
from .config import CONFIG
from .imaging import palette, pixel_art
from .logo import Colori, _lettere, _png, _svg, componi_scritta, scegli_colori
from .models import FileAsset, RichiestaIllustrazione, RisultatoIllustrazione
from .fedelta import adulto, completa, gia_inglese, luce_senza_candela, senza_persone
from .prompts import SISTEMA_TRADUZIONE_ILLUSTRAZIONE, calcio_non_americano, ora_giusta, prompt_illustrazione, ripiego_traduzione, stile_illustrazione
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_testo
from .scritte import dividi, scegli_carattere, scritta
from .tema import contrasto, esa

# tutti sotto il megapixel: costano quanto un'immagine piccola
FORMATI = {"orizzontale": (1344, 768), "verticale": (768, 1344), "quadrato": (1024, 1024), "copertina": (832, 1248), "panoramica": (1536, 640)}
INGRANDIMENTO = 2            # la versione con il titolo è doppia: le lettere restano nitide anche a schermo intero
MARGINE = .055


def stima_neuroni_illustrazione(r: RichiestaIllustrazione) -> float:
    if r.immagine:
        return 0.0
    refs = [(500, 500)] * (len(r.soggetti or []) + bool(r.riferimento_stile))
    uno = costo_klein4b(*FORMATI[r.formato], refs)
    return round(costo_testo(len(SISTEMA_TRADUZIONE_ILLUSTRAZIONE) + len(r.descrizione or ""), 220) + (r.varianti + 1) * uno, 1)     # margine: una rifatta


def _traduci(fornitore, testo: str, log: list, ritratto: bool = False) -> str:
    if gia_inglese(testo):
        log.append("descrizione già in inglese: usata così com'è")
        return luce_senza_candela(testo, " ".join(testo.split()))
    try:
        t = " ".join(fornitore.testo(SISTEMA_TRADUZIONE_ILLUSTRAZIONE, testo, 220).split()).strip("\"' ")
        if len(t) < 6:
            raise ValueError("traduzione vuota")
        log.append("descrizione tradotta dal modello di testo")
    except QuotaEsaurita:
        raise
    except Exception as e:
        log.append(f"traduzione di ripiego ({type(e).__name__})"); t = ripiego_traduzione(testo)
    t = completa(testo, calcio_non_americano(testo, t), ritratto, log)
    return luce_senza_candela(testo, ora_giusta(testo, t))


# ---- controlli --------------------------------------------------------------------------------
def togli_bande(img: Image.Image) -> tuple[Image.Image, float]:
    """Toglie le bande nere o bianche che il modello a volte lascia ai bordi, e riporta l'immagine alle proporzioni chieste."""
    a = np.asarray(img.convert("RGB")).astype(np.int16)

    def banda(linee):
        n = 0
        for r in linee:
            if r.std(axis=0).max() < 6 and (r.mean() < 14 or r.mean() > 241):
                n += 1
            else:
                break
        return n
    H, W = a.shape[:2]
    s, g = banda(a), banda(a[::-1]); c = a[s:H - g] if s + g < H else a
    x, d = banda(c.transpose(1, 0, 2)), banda(c.transpose(1, 0, 2)[::-1])
    s, g, x, d = (n if n >= m * .012 else 0 for n, m in ((s, H), (g, H), (x, W), (d, W)))
    if not (s or g or x or d):
        return img, 0.0
    q = 1 - max(0, H - s - g) * max(0, W - x - d) / (H * W)
    if q > .45:
        return img, q
    im = img.crop((x + (3 if x else 0), s + (3 if s else 0), W - d - (3 if d else 0), H - g - (3 if g else 0)))
    w, h = im.size; k = min(w / W, h / H); tw, th = round(W * k), round(H * k)
    im = im.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th))
    return im.resize((W, H), Image.LANCZOS), q


def togli_bordo_carta(img: Image.Image) -> tuple[Image.Image, bool]:
    """Nello stile dipinto restano a volte bordi e angoli di carta bianca sfrangiati: si taglia il giro esterno.
    Neve e cielo chiaro non contano: lì è bianco anche poco più dentro."""
    a = np.asarray(img.convert("RGB")).min(-1).astype(float); H, W = a.shape; s = max(3, min(H, W) // 200)

    def angoli(q):
        y, x = int(H * q), int(W * q)
        return [float(p.mean()) for p in (a[y:y + s, x:x + s], a[y:y + s, W - x - s:W - x], a[H - y - s:H - y, x:x + s], a[H - y - s:H - y, W - x - s:W - x])]
    if sum(f > 200 and f - d > 50 for f, d in zip(angoli(0), angoli(.04))) < 3:       # la carta spunta sempre dagli angoli
        return img, False
    x, y = round(W * .035), round(H * .035)
    return img.crop((x, y, W - x, H - y)).resize((W, H), Image.LANCZOS), True


def difetti_illustrazione(img: Image.Image, bande: float = 0.0) -> list[str]:
    g = np.asarray(img.convert("L").resize((128, 128), Image.BILINEAR)).astype(float); out = []
    if g.std() < 9:
        out.append("immagine vuota")
    if bande > .25:
        out.append("cornice troppo larga")
    return out


# ---- titolo -----------------------------------------------------------------------------------
def _dettaglio(img: Image.Image) -> np.ndarray:
    """Mappa di quanto disegno c'è in ogni punto: lì il titolo coprirebbe qualcosa."""
    g = np.asarray(img.convert("L").resize((192, max(16, round(192 * img.height / img.width))), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1))).astype(float)
    dy, dx = np.gradient(g)
    return np.hypot(dx, dy)


def _figure(img: Image.Image) -> np.ndarray:
    """Quanto pesa coprire ogni punto, in piccolo: pelle e forme grandi. Coriandoli, pioggia e folla minuta spariscono con la mediana."""
    p = img.convert("RGB").resize((128, max(16, round(128 * img.height / img.width))), Image.BOX).filter(ImageFilter.MedianFilter(5))
    a = np.asarray(p).astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    pelle = (r > 95) & (r > g * 1.12) & (g > b * 1.08) & (r - b > 38) & (r - b < 175) & (g > r * .42)
    righe = np.median(a, axis=1, keepdims=True)                                       # il fondo di ogni riga: cielo, spalti, prato
    diverso = np.clip((np.sqrt(((a - righe) ** 2).sum(-1)) - 45) / 90, 0, 1)
    peso = np.linspace(1.7, .45, a.shape[0])[:, None]                                 # visi e mani stanno in alto, piedi e scarpe in basso
    return np.maximum(pelle * peso, diverso * .45)


def posizione_titolo(img: Image.Image, w: float, h: float, richiesta: str = "auto") -> tuple[str, float, float]:
    """Zona e angolo in alto a sinistra del titolo (quote dell'immagine), scegliendo il punto che copre meno disegno.

    In alto ci sono di solito cielo e sfondo, in basso i corpi: a parità vince l'alto. Di lato ci si sposta solo se conviene davvero."""
    m = MARGINE * min(1.0, img.width / img.height); mx = MARGINE * min(1.0, img.height / img.width)
    ys = {"alto": m, "centro": (1 - h) / 2, "basso": 1 - m - h}
    d = _dettaglio(img); H, W = d.shape; medio = float(d.mean()) + 1e-6; fig = _figure(img); Hf, Wf = fig.shape
    xs = [(1 - w) / 2]
    if 1 - w - 2 * mx > .12:
        xs += [mx, 1 - mx - w]
    prove = []
    for zona in ("alto", "basso") if richiesta == "auto" else (richiesta,):
        for x in xs:
            y = ys[zona]; r = d[int(H * y):max(int(H * y) + 1, int(np.ceil(H * (y + h)))), int(W * x):int(np.ceil(W * (x + w)))]
            q = fig[int(Hf * y):max(int(Hf * y) + 1, int(np.ceil(Hf * (y + h)))), int(Wf * x):int(np.ceil(Wf * (x + w)))]
            # coprire un viso o un corpo è molto peggio che coprire coriandoli o pubblico
            costo = min(1.2, float(r.mean()) / medio) * .5 + float(q.mean()) * 6 + (.12 if zona == "basso" else 0) + (.12 if x != xs[0] else 0)
            prove.append((costo, zona, x, y))
    _, zona, x, y = min(prove, key=lambda p: p[0])
    return zona, x, y


def _coperto(img: Image.Image, x: float, y: float, w: float, h: float) -> float:
    """Quanta parte del riquadro del titolo cade su qualcosa di disegnato (0 = fondo libero)."""
    d, f = _dettaglio(img) > 7, _figure(img)
    q = lambda m: float(m[int(m.shape[0] * y):int(np.ceil(m.shape[0] * (y + h))), int(m.shape[1] * x):int(np.ceil(m.shape[1] * (x + w)))].mean())
    return q(d) * .3 + q(f)


def _ombra(im: Image.Image, dove: str, x: float, y: float, w: float, h: float, scuro: tuple[int, int, int], forza: float) -> Image.Image:
    """Velo sfumato dietro alle scritte piatte: dal bordo verso il centro, o a fascia."""
    r = np.linspace(0, 1, im.height)
    if dove == "alto":
        t = np.clip((y + h * 1.9 - r) / max(h * .9, .01), 0, 1)
    elif dove == "basso":
        t = np.clip((r - (y - h * .9)) / max(h * .9, .01), 0, 1)
    else:
        t = np.clip(1 - np.maximum(np.abs(r - (y + h / 2)) - h * .6, 0) / (h * .8), 0, 1)
    t = t * t * (3 - 2 * t)
    m = np.repeat(t[:, None], im.width, 1)
    if abs(x + w / 2 - .5) > .03:                                                      # titolo di lato: il velo sfuma prima di arrivare ai personaggi
        c = np.linspace(0, 1, im.width); o = np.clip((c - (x - .14)) / .13 if x + w / 2 > .5 else ((x + w + .14) - c) / .13, 0, 1)
        m = m * (o * o * (3 - 2 * o))[None, :]
    return Image.composite(Image.new("RGB", im.size, scuro), im, Image.fromarray((m * 255 * forza).astype(np.uint8)))


def colori_titolo(img: Image.Image, palette_richiesta: list[str] | None, zona: tuple[float, float, float, float]) -> Colori:
    """Colori del titolo: quelli chiesti, oppure il più vivo dell'immagine che si stacca dal punto in cui il titolo si appoggia."""
    if palette_richiesta:
        return scegli_colori(None, palette_richiesta)
    x, y, w, h = zona; W, H = img.size
    sotto = np.asarray(img.convert("RGB").crop((int(x * W), int(y * H), int((x + w) * W) + 1, int((y + h) * H) + 1)).resize((24, 12), Image.BOX)).reshape(-1, 3).astype(float)

    def stacca(c):
        v = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)
        return float(np.percentile(np.sqrt(((sotto - v) ** 2).sum(1)), 25))

    def vivo(c):
        r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5)); return (max(r, g, b) - min(r, g, b)) / 255 * (max(r, g, b) / 255)
    trovati = [p["colore"] for p in palette(img.convert("RGBA"), 10)]
    buoni = sorted((c for c in trovati if vivo(c) > .45 and stacca(c) > 140), key=lambda c: -vivo(c))
    return scegli_colori(None, [(buoni or [max(("#ffc53d", "#e5484d", "#2f7bff"), key=stacca)])[0]])


def metti_titolo(img: Image.Image, titolo: str, sottotitolo: str | None, carattere: str, effetto: str, colori: list[str] | None = None, dove: str = "auto") -> tuple[Image.Image, Image.Image, str, dict]:
    """Restituisce l'immagine grande con il titolo, il titolo da solo (trasparente, stessa misura), il suo SVG e i dati di posizione."""
    W, H = img.width * INGRANDIMENTO, img.height * INGRANDIMENTO
    largo = W / H
    righe = dividi(titolo, 26 if largo > 1.9 else 18 if largo > 1.2 else 11)
    b = componi_scritta(titolo, sottotitolo, carattere, True, 200, righe)
    orlo = 34 if effetto == "rilievo" else 4                                           # contorno e spessore stanno fuori dalle lettere
    bw, bh = b.w + 2 * orlo, b.h + 2 * orlo + (14 if effetto == "rilievo" else 0)
    k = min(W * (.62 if largo > 1.2 else .86) / bw, H * (.30 if largo > 1.2 else .24) / bh)
    prove = []
    for f in (1, .9, .8, .7):                                                          # un po' più piccolo, se così non tocca niente
        z = posizione_titolo(img, bw * k * f / W, bh * k * f / H, dove); c = _coperto(img, z[1], z[2], bw * k * f / W, bh * k * f / H)
        prove.append((c + (1 - f) * .12, f, z))
        if c < .012:
            break
    _, f, (zona, qx, qy) = min(prove, key=lambda p: p[0]); k *= f
    x, y = qx * W, qy * H; C = colori_titolo(img, colori, (qx, qy, bw * k / W, bh * k / H))
    base = img.resize((W, H), Image.NEAREST if carattere == "pixel" else Image.LANCZOS).convert("RGB")
    dati = {"zona": zona, "x": round(x), "y": round(y), "larghezza": round(bw * k), "altezza": round(bh * k), "colori": {"primo": C.primo, "scuro": C.scuro}}
    if effetto == "piatto":
        box = tuple(round(v) for v in (x, y, x + bw * k, y + bh * k)); scuro = tuple(int(C.scuro[i:i + 2], 16) for i in (1, 3, 5))
        for forza in (0, .25, .4, .55, .7, .85):                                       # il velo più leggero che basta a leggere il bianco
            prova = _ombra(base, zona, qx, qy, bw * k / W, bh * k / H, scuro, forza) if forza else base
            p = np.asarray(prova.crop(box).resize((96, 40), Image.BOX)).astype(int); r = p.reshape(8, -1, 3)               # a fasce: basta una riga su un fondo confuso per non leggere
            chiaro = lambda c: ((c / 255.0) ** 2.2) @ [.2126, .7152, .0722]
            punti = [f[np.argsort(chiaro(f))[int(len(f) * .92)]] for f in r]; v = max(punti, key=chiaro)
            if contrasto("#ffffff", esa(*v)) >= 4.5:
                break
        base = prova; dati.update(velo=forza, contrasto=round(contrasto("#ffffff", esa(*v)), 1))
        lettere = _lettere(b, orlo, orlo, effetto, C, tinta="#ffffff")
    else:
        lettere = _lettere(b, orlo, orlo, "rilievo", C)
    svg = _svg(W, H, f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4f})">{lettere}</g>')
    sopra = _png(svg, W, H, max(W, H))
    if sopra.size != (W, H):
        sopra = sopra.resize((W, H), Image.LANCZOS)
    base.paste(sopra, (0, 0), sopra)
    return base, sopra, svg, dati


def tavola(immagini: list[Image.Image], lato: int = 1600) -> Image.Image:
    if len(immagini) == 1:
        im = immagini[0].copy(); im.thumbnail((lato, lato), Image.LANCZOS); return im
    col = 2 if immagini[0].width >= immagini[0].height or len(immagini) == 4 else len(immagini)
    w = lato // col; h = round(w * immagini[0].height / immagini[0].width); rig = -(-len(immagini) // col)
    out = Image.new("RGB", (w * col, h * rig), "#15141c")
    for i, im in enumerate(immagini):
        out.paste(im.resize((w - 8, h - 8), Image.LANCZOS), (i % col * w + 4, i // col * h + 4))
    return out


# ---- percorso completo ------------------------------------------------------------------------
def generate_illustration(req: RichiestaIllustrazione, fornitore=None, cartella: Path | None = None) -> RisultatoIllustrazione:
    t0 = time.time()
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)
    pixel = req.stile.strip().lower() == "pixel"
    carattere = scegli_carattere(req.carattere, "pixel" if pixel else "", req.descrizione, req.titolo, req.sottotitolo)
    for t in (req.titolo, req.sottotitolo):          # un segno che manca nel carattere si scopre prima di spendere
        if t:
            scritta(t, carattere, 10); scritta(t.upper(), carattere if carattere in ("pixel", "elegante", "fantasy") else "moderno", 10)
    if not req.immagine:
        stima, st = stima_neuroni_illustrazione(req), REGISTRO.stato()
        if st["neuroni_rimasti"] < stima:
            raise QuotaEsaurita(f"Questa illustrazione richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. "
                                f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}) o chiedi meno varianti.")
    neuroni, log, prompt, descr_en, difetti = 0.0, [], None, None, []
    if req.immagine:
        quadri = [_carica_immagine(req.immagine)]
        if max(quadri[0].size) > 1600:
            quadri[0].thumbnail((1600, 1600), Image.LANCZOS)
        if min(quadri[0].size) < 200:
            raise ValueError("l'immagine è troppo piccola: servono almeno 200 pixel per lato")
    # le immagini in ingresso si leggono prima di chiamare il modello: un indirizzo sbagliato non deve costare nulla
    refs = [_su_grigio(_carica_con_alfa(s)) for s in req.soggetti or []] if not req.immagine else []
    n_sog = len(refs)
    if req.riferimento_stile and not req.immagine:
        refs.append(_carica_immagine(req.riferimento_stile))
    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_illustrazione_{_slug(req.titolo or req.descrizione or 'immagine', 24)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job; out.mkdir(parents=True, exist_ok=True)
    if not req.immagine:
        if fornitore is None:
            from .providers import CloudflareWorkersAI
            fornitore = CloudflareWorkersAI()
        descr_en = _traduci(fornitore, req.descrizione, log, req.inquadratura == "ravvicinata")
        prompt = prompt_illustrazione(descr_en, req.stile, req.palette, req.inquadratura, n_sog, len(refs) > n_sog, req.posizione_titolo if req.titolo else None, FORMATI[req.formato],
                                     vuota=not n_sog and senza_persone(req.descrizione), adulto=adulto(req.descrizione))
        w, h = FORMATI[req.formato]; grezzi = out / "grezzi"; grezzi.mkdir(exist_ok=True); quadri = []; rifatta = False

        def disegna(s, nome):
            nonlocal neuroni
            g = fornitore.genera(prompt, w, h, s, refs or None); neuroni += g.neuroni
            g.immagine.save(grezzi / f"{nome}.jpg", quality=95)
            im, q = togli_bande(g.immagine)
            im, carta = togli_bordo_carta(im)
            if carta:
                log.append(f"{nome}: bordo bianco del foglio tolto")
            if 0 < q <= .45:
                log.append(f"{nome}: bande ai bordi tolte ({q:.0%})")
            return im, difetti_illustrazione(im, q)
        for i in range(req.varianti):
            try:
                im, dif = disegna(seed + i, f"illustrazione_{i + 1}")
                if dif and not rifatta:
                    rifatta = True
                    im2, dif2 = disegna(seed + 50 + i, f"illustrazione_{i + 1}_rifatta")
                    if len(dif2) < len(dif):
                        im, dif = im2, dif2; log.append(f"illustrazione {i + 1} rifatta")
            except Exception as e:                    # le varianti già pagate si consegnano comunque
                if not quadri:
                    raise
                log.append(f"variante {i + 1} non riuscita ({type(e).__name__})"); break
            if "immagine vuota" in dif:
                log.append(f"variante {i + 1} scartata: immagine vuota"); continue
            quadri.append(im); difetti.append(dif)
        if not quadri:
            raise RuntimeError("Il modello ha restituito un'immagine vuota: riprova con un altro seed o una descrizione più semplice.")
        if pixel:
            quadri = [pixel_art(q.convert("RGBA"), max(96, h // 4), req.palette).convert("RGB") for q in quadri]
    files: dict[str, FileAsset] = {}
    effetto = req.effetto if req.effetto != "auto" else "piatto" if carattere in ("moderno", "elegante") else "rilievo"
    finali, titoli = [], []
    for i, q in enumerate(quadri):
        c = "" if i == 0 else f"_{i + 1}"
        files[f"illustrazione{c}"] = _salva(q, out / f"illustrazione{c}.png")
        if req.titolo:
            con, solo, svg, dati = metti_titolo(q, req.titolo, req.sottotitolo, carattere, effetto, req.palette, req.posizione_titolo)
            files[f"con_titolo{c}"] = _salva(con, out / f"con_titolo{c}.jpg", quality=93, subsampling=0); files[f"con_titolo{c}"].tipo = "image/jpeg"
            files[f"titolo{c}"] = _salva(solo, out / f"titolo{c}.png")
            sp = out / f"titolo{c}.svg"; sp.write_text(svg.replace("<svg ", f'<svg role="img" aria-label="{escape(req.titolo, quote=True)}" ', 1), encoding="utf-8")
            files[f"titolo{c}_svg"] = FileAsset(percorso=str(sp), url=f"/output/{job}/{sp.name}", larghezza=solo.width, altezza=solo.height, byte=sp.stat().st_size, tipo="image/svg+xml")
            titoli.append(dati); finali.append(con)
        else:
            finali.append(q)
    files["anteprima"] = _salva(tavola(finali), out / "anteprima.png")
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": "illustrazione", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "descrizione": req.descrizione, "descrizione_modello": descr_en, "formato": req.formato if not req.immagine else "immagine data", "stile": req.stile,
        "titolo": req.titolo, "sottotitolo": req.sottotitolo, "carattere": carattere if req.titolo else None, "effetto": effetto if req.titolo else None, "titoli": titoli,
        "varianti": len(quadri), "soggetti": n_sog, "seed": seed, "palette": palette(quadri[0].convert("RGBA"), 8),
        "uso": "illustrazione: immagine pulita senza scritte; con_titolo: pronta all'uso, a misura doppia; titolo: scritta trasparente della stessa misura di con_titolo, da animare o tradurre nel gioco.",
        "generazione": {"fornitore": getattr(fornitore, "nome", None) if not req.immagine else None, "prompt": prompt, "difetti": difetti, "neuroni": round(neuroni, 1), "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "illustrazione.json"; jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/illustrazione.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    ric = req.model_dump(); ric["immagine"] = (ric["immagine"] or "")[:200] or None; ric["soggetti"] = [s[:200] for s in ric["soggetti"] or []] or None
    ric["riferimento_stile"] = (ric["riferimento_stile"] or "")[:200] or None
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_illustration", **ric, "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoIllustrazione(id=job, file=files, metadati=meta, quota=REGISTRO.stato())


def _su_grigio(im: Image.Image) -> Image.Image:
    """Personaggio su fondo neutro e ritagliato: il modello guarda lui, non il vuoto intorno."""
    if im.mode == "RGBA":
        b = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        if b:
            im = im.crop(b); m = max(8, max(im.size) // 16); q = Image.new("RGB", (im.width + 2 * m, im.height + 2 * m), (214, 214, 214)); q.paste(im, (m, m), im)
            return q
    return im.convert("RGB")
