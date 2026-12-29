"""Lavorazione delle immagini generate: scontorno, separazione dei fotogrammi, foglio sprite,
palette, pixel art, anteprime. Solo Pillow e NumPy (rembg facoltativo per lo scontorno AI)."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .config import CONFIG

_SESSIONE_AI = None


def _rembg():
    global _SESSIONE_AI
    try:
        from rembg import new_session, remove  # noqa: F401
    except ImportError:
        return None
    if _SESSIONE_AI is None:
        _SESSIONE_AI = new_session("isnet-general-use")
    return _SESSIONE_AI


# ---- scontorno ------------------------------------------------------------------------------
def scontorna(img: Image.Image, metodo: str | None = None, chiave: tuple[int, int, int] | None = None) -> tuple[Image.Image, str]:
    """RGB su sfondo uniforme → RGBA con sfondo trasparente. Restituisce (immagine, metodo usato).
    Con `chiave` (colore del fondo "green screen") toglie tutto il fondo, anche quello chiuso tra le gambe."""
    metodo = metodo or CONFIG.scontorno
    if chiave is not None and metodo != "ai":
        out = _scontorno_chiave(img, chiave)
        if out is not None:
            return out, f"chiave di colore {'verde' if chiave[1] > chiave[0] else 'magenta'}"
    if metodo in ("auto", "ai"):
        s = _rembg()
        if s is not None:
            from rembg import remove
            out = remove(img.convert("RGB"), session=s, post_process_mask=True)
            return _pulisci_alpha(out), "ai (isnet)"
        if metodo == "ai":
            raise RuntimeError("Scontorno AI richiesto ma rembg non è installato (pip install 'rembg[cpu]')")
    return _scontorno_colore(img), "colore (riempimento dal bordo)"


def _scontorno_chiave(img: Image.Image, chiave: tuple[int, int, int], t0: float = 70, t1: float = 150) -> Image.Image | None:
    """Chroma key: trasparente ciò che è vicino al colore del fondo (stimato dai bordi), bordo morbido,
    e via l'alone colorato sui contorni. None se il modello non ha usato il fondo richiesto."""
    rgb = img.convert("RGB")
    a = np.asarray(rgb).astype(np.int16)
    bordo = np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3), a[:, :3].reshape(-1, 3), a[:, -3:].reshape(-1, 3)])
    fondo = np.median(bordo, axis=0)
    atteso = np.array(chiave, dtype=np.int16)
    if np.abs(fondo - atteso).max() > 110:
        # il bordo non è del colore chiesto (una striscia di cielo in alto, il prato in basso), ma il fondo può esserci lo stesso
        simili = np.abs(a - atteso).max(-1) < 70
        if simili.mean() < 0.15:                # il modello ha disegnato davvero un altro fondo: uso il riempimento dal bordo
            return None
        fondo = np.median(a[simili], axis=0)
    d = np.sqrt(((a - fondo) ** 2).sum(-1).astype(np.float32))
    alpha = np.clip((d - t0) / (t1 - t0), 0, 1)
    # quanto un pixel "sa di fondo": per il verde g - max(r, b), per il magenta min(r, b) - g
    if chiave[1] > chiave[0]:
        altri = np.maximum(a[..., 0], a[..., 2]); tinta = a[..., 1] - altri
    else:
        altri = a[..., 1]; tinta = np.minimum(a[..., 0], a[..., 2]) - altri
    # ombre a terra: il colore del fondo più scuro (tinta forte, pixel scuri) → fondo anche loro
    ombra = np.clip((tinta - 30) / 30.0, 0, 1) * (altri < 90)
    alpha = np.minimum(alpha, 1 - ombra)
    alpha8 = (alpha * 255).astype(np.uint8)
    alpha8 = np.asarray(Image.fromarray(alpha8).filter(ImageFilter.MedianFilter(3)))
    # despill che conserva la luminosità: tolgo la tinta del fondo e la restituisco in grigio,
    # così un bianco con un riflesso verde resta bianco invece di diventare grigio
    spill = np.clip(tinta, 0, None)
    out = a.copy()
    if chiave[1] > chiave[0]:
        out[..., 1] = a[..., 1] - spill
        ritorno = (spill * 0.587).astype(np.int16)
    else:
        out[..., 0] = a[..., 0] - spill; out[..., 2] = a[..., 2] - spill
        ritorno = (spill * (0.299 + 0.114)).astype(np.int16)
    out = out + ritorno[..., None]
    res = np.dstack([np.clip(out, 0, 255).astype(np.uint8), alpha8])
    return _pulisci_alpha(Image.fromarray(res, "RGBA"))


def _scontorno_colore(img: Image.Image, soglia: int = 38) -> Image.Image:
    rgb = img.convert("RGB")
    w, h = rgb.size
    work = rgb.copy()
    MARK = (255, 0, 255)
    for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]:
        if work.getpixel((x, y)) != MARK:
            ImageDraw.floodfill(work, (x, y), MARK, thresh=soglia)
    a = np.array(work)
    sfondo = (a[..., 0] == 255) & (a[..., 1] == 0) & (a[..., 2] == 255)
    alpha = Image.fromarray(np.where(sfondo, 0, 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def _pulisci_alpha(img: Image.Image) -> Image.Image:
    a = np.array(img)
    a[..., 3] = np.where(a[..., 3] < 24, 0, a[..., 3])
    return Image.fromarray(a)


def ritaglia(img: Image.Image, margine: float = 0.0) -> Image.Image:
    bb = img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    if not bb:
        return img
    if margine:
        m = int(max(bb[2] - bb[0], bb[3] - bb[1]) * margine)
        bb = (max(0, bb[0] - m), max(0, bb[1] - m), min(img.width, bb[2] + m), min(img.height, bb[3] + m))
    return img.crop(bb)


# ---- separazione dei fotogrammi di una riga ---------------------------------------------------
def _corse(col: np.ndarray) -> list[list[int]]:
    runs, start = [], None
    for x, v in enumerate(list(col) + [False]):
        if v and start is None:
            start = x
        elif not v and start is not None:
            runs.append([start, x]); start = None
    return runs


def _tagli_minimi(prof: np.ndarray, n: int) -> list[int]:
    """n-1 tagli: ognuno nella colonna con meno figura vicino alla posizione attesa."""
    xs = np.nonzero(prof)[0]
    x0, x1 = (int(xs[0]), int(xs[-1]) + 1) if len(xs) else (0, len(prof))
    passo = (x1 - x0) / n
    tagli = []
    for k in range(1, n):
        e = x0 + k * passo
        lo, hi = int(max(x0 + 1, e - passo * 0.45)), int(min(x1 - 1, e + passo * 0.45))
        fin = prof[lo:hi].astype(np.float64)
        # a parità di vuoto preferisco il punto più vicino a quello atteso
        pen = fin + np.abs(np.arange(lo, hi) - e) * 1e-3
        tagli.append(lo + int(np.argmin(pen)))
    return tagli


def _tieni_figura_principale(f: Image.Image) -> Image.Image:
    """Toglie dai bordi del ritaglio i pezzetti staccati (mani o piedi della figura accanto)."""
    a = np.array(f.getchannel("A")) > 40
    runs = _corse(a.sum(axis=0) > 0)
    if len(runs) <= 1:
        return f
    princ = max(runs, key=lambda r: a[:, r[0]:r[1]].sum())
    tieni = np.zeros(a.shape[1], bool)
    for r in runs:
        piccolo = a[:, r[0]:r[1]].sum() < a[:, princ[0]:princ[1]].sum() * 0.12
        al_bordo = r[0] == 0 or r[1] == a.shape[1]
        if r is princ or not (piccolo and al_bordo):
            tieni[r[0]:r[1]] = True
    arr = np.array(f)
    arr[:, ~tieni, 3] = 0
    return Image.fromarray(arr)


def solo_figura(f: Image.Image) -> Image.Image:
    """Toglie i segni staccati dal corpo (linee di movimento, strisce a terra). Se il corpo stesso è in più pezzi lascia tutto com'è."""
    a = np.array(f.getchannel("A")) > 90
    if not a.any():
        return f
    im = Image.fromarray((a * 100).astype(np.uint8)).copy(); meglio = None
    for quota in (.5, .35, .2, .7):                       # si parte dal busto
        y = int(np.nonzero(a.any(1))[0][0] + np.ptp(np.nonzero(a.any(1))[0]) * quota); xs = np.flatnonzero(a[y])
        if not len(xs):
            continue
        prova = im.copy(); ImageDraw.floodfill(prova, (int(xs[np.abs(xs - np.median(xs)).argmin()]), y), 255); m = np.array(prova) == 255
        if meglio is None or m.sum() > meglio.sum():
            meglio = m
    if meglio is None or meglio.sum() < a.sum() * .85:
        return f
    vicino = np.array(Image.fromarray((meglio * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0      # compresi i bordi sfumati
    arr = np.array(f); arr[~vicino, 3] = 0
    return ritaglia(Image.fromarray(arr))


def separa_fotogrammi(riga: Image.Image, n: int) -> tuple[list[Image.Image], str]:
    """Divide una riga di pose (RGBA) in n fotogrammi: prima segue gli spazi vuoti tra le figure;
    se non bastano, taglia dove c'è meno figura. Poi toglie i pezzi delle figure vicine."""
    a = np.array(riga.getchannel("A")) > 40
    prof = a.sum(axis=0)
    soglia = max(1, a.shape[0] * 0.004)
    runs = _corse(prof > soglia)
    # pezzetti piccoli (mani, pallone staccato…) uniti al vicino più prossimo
    if runs:
        media = np.mean([b - a_ for a_, b in runs])
        changed = True
        while changed and len(runs) > 1:
            changed = False
            for i, (a_, b) in enumerate(runs):
                if b - a_ < media * 0.35:
                    j = i - 1 if i > 0 and (i == len(runs) - 1 or a_ - runs[i - 1][1] < runs[i + 1][0] - b) else i + 1
                    lo, hi = min(i, j), max(i, j)
                    runs[lo] = [runs[lo][0], runs[hi][1]]; del runs[hi]; changed = True
                    break
    while len(runs) > n:
        gaps = [runs[i + 1][0] - runs[i][1] for i in range(len(runs) - 1)]
        i = int(np.argmin(gaps)); runs[i] = [runs[i][0], runs[i + 1][1]]; del runs[i + 1]
    larghezze = [b - a_ for a_, b in runs]
    if len(runs) == n and min(larghezze) >= 0.45 * np.mean(larghezze):
        metodo = "spazi tra le figure"
        tagli = [(runs[i][1] + runs[i + 1][0]) // 2 for i in range(n - 1)]
    else:
        metodo = "taglio dove c'è meno figura (figure vicine)"
        tagli = _tagli_minimi(prof, n)
    bordi = [0] + tagli + [riga.width]
    frames = [ritaglia(_tieni_figura_principale(riga.crop((bordi[i], 0, bordi[i + 1], riga.height)))) for i in range(n)]
    return frames, metodo


# ---- direzione dei profili ---------------------------------------------------------------------
def _testa(f: Image.Image, quota: float = 0.2) -> np.ndarray:
    a = np.array(f.convert("RGBA"))
    ys = np.nonzero(a[..., 3].max(axis=1) > 40)[0]
    if len(ys) == 0:
        return a[:1]
    y0 = ys[0]
    return a[y0:y0 + max(4, int((ys[-1] - y0) * quota))]


def direzione_viso(f: Image.Image) -> float:
    """< 0: il viso guarda a sinistra, > 0: a destra (zona della testa: parte chiara = viso, scura = capelli)."""
    t = _testa(f)
    m = t[..., 3] > 128
    if m.sum() < 20:
        return 0.0
    lum = (0.299 * t[..., 0] + 0.587 * t[..., 1] + 0.114 * t[..., 2])
    soglia = np.median(lum[m])
    yy, xx = np.nonzero(m)
    chiari, scuri = lum[yy, xx] > soglia, lum[yy, xx] <= soglia
    if chiari.sum() < 5 or scuri.sum() < 5:
        return 0.0
    return float((xx[chiari].mean() - xx[scuri].mean()) / max(1, t.shape[1]))


def _forma(f: Image.Image) -> tuple[float, float]:
    """(simmetria sinistra/destra della sagoma, larghezza massima all'altezza delle spalle / altezza)."""
    m = np.array(ritaglia(f).getchannel("A")) > 128
    if m.sum() == 0:
        return 0.0, 0.0
    sim = (m & m[:, ::-1]).sum() / max(1, (m | m[:, ::-1]).sum())
    h = m.shape[0]
    return float(sim), float(m[int(h * .22):int(h * .40)].sum(1).max() / h)


def fotogrammi_frontali(frames: list[Image.Image], guide: list[Image.Image] | None = None) -> list[int]:
    """In una riga di profilo, i fotogrammi che il modello ha girato verso la camera:
    sagoma molto più simmetrica e spalle molto più larghe della media della riga. `guide`: le pose previste; braccia
    lanciate in avanti allargano la sagoma, e se la posa lo prevede non è un errore."""
    if len(frames) < 3:
        return []
    forme = [_forma(f) for f in frames]
    ms = float(np.median([f[0] for f in forme])); ml = float(np.median([f[1] for f in forme]))
    # un braccio teso in avanti allarga la sagoma quanto le spalle viste di fronte: decide il viso, che di profilo sta tutto da una parte
    visi = [abs(direzione_viso(f)) for f in frames]
    mv = float(np.median(visi))
    previste = [_forma(g)[1] for g in guide] if guide and len(guide) == len(frames) else [0.0] * len(frames)
    return [i for i, (sv, lv) in enumerate(forme) if sv > ms + 0.03 and lv > ml * 1.15 and lv > previste[i] * 1.2 and not (mv > 0.02 and visi[i] > mv * 0.5)]


def fotogrammi_di_profilo(frames: list[Image.Image], rif: Image.Image) -> list[int]:
    """In una riga di fronte o di spalle, i fotogrammi disegnati di profilo: all'altezza delle spalle
    la sagoma è molto più stretta della riga e del riferimento (di fronte le spalle si vedono intere)."""
    if not frames:
        return []
    larg = [_forma(f)[1] for f in frames]
    base = max(float(np.median(larg)), _forma(rif)[1])
    return [i for i, v in enumerate(larg) if v < base * 0.6]


def fotogrammi_girati(frames: list[Image.Image]) -> list[int]:
    """In una riga di fronte o di spalle, i fotogrammi girati dalla parte opposta (di spalle nella riga
    frontale o viceversa): la testa è molto più scura o più chiara (capelli contro viso) del resto della riga."""
    if len(frames) < 3:
        return []
    lum = []
    for f in frames:
        t = _testa(f, 0.12)
        m = t[..., 3] > 128
        lum.append(float((0.299 * t[..., 0] + 0.587 * t[..., 1] + 0.114 * t[..., 2])[m].mean()) if m.sum() >= 10 else None)
    valide = [v for v in lum if v is not None]
    if len(valide) < 3:
        return []
    med = float(np.median(valide))
    return [i for i, v in enumerate(lum) if v is not None and abs(v - med) > max(12.0, 0.3 * med)]


def _bande(f: Image.Image) -> list[float | None]:
    """Luminosità media di tre fasce della figura: busto basso, pantaloncini/vita, gambe."""
    t = np.array(ritaglia(f)).astype(np.float32)
    h = t.shape[0]
    m = t[..., 3] > 128
    lum = 0.299 * t[..., 0] + 0.587 * t[..., 1] + 0.114 * t[..., 2]
    out = []
    for y0, y1 in ((.40, .50), (.50, .62), (.62, .80)):
        mm, ll = m[int(h * y0):int(h * y1)], lum[int(h * y0):int(h * y1)]
        out.append(float(ll[mm].mean()) if mm.sum() >= 10 else None)
    return out


def fotogrammi_incoerenti(frames: list[Image.Image], rif: Image.Image, soglia: float = 60.0, attese: list[float] | None = None, controlla_forma: bool = True) -> list[int]:
    """`attese`: quanto è larga la posa prevista rispetto all'altezza (una gamba tesa allarga la figura, ed è giusto così).
    Fotogrammi che non somigliano al riferimento: vestiti di colore diverso (es. pantaloncini neri
    invece di bianchi) oppure sagoma molto più larga delle altre (posa strana, braccio teso)."""
    br = _bande(rif)
    larg = [ritaglia(f).width / max(1, ritaglia(f).height) for f in frames]
    if attese and len(attese) == len(larg):
        larg = [v / max(.05, w) for v, w in zip(larg, attese)]
    med = float(np.median(larg)) if larg else 0
    out = []
    for i, f in enumerate(frames):
        b = _bande(f)
        # con una gamba alzata, all'altezza delle gambe si vede quasi solo il calzettone: nelle azioni si guardano solo i pantaloncini
        fasce = slice(1, 2) if attese else slice(1, None)
        colore = any(x is not None and y is not None and abs(x - y) > soglia for x, y in zip(b[fasce], br[fasce]))
        forma = controlla_forma and len(frames) >= 3 and larg[i] > med * 1.35
        if colore or forma:
            out.append(i)
    return out


def riga_guida(frames: list[Image.Image], colore: tuple[int, int, int], h: int = 256) -> Image.Image:
    """Ricompone dei fotogrammi in una riga su fondo pieno (guida delle pose per un'altra vista)."""
    scalati = [f.resize((max(1, round(f.width * h * 0.9 / f.height)), round(h * 0.9))) for f in frames]
    slot = max(s.width for s in scalati) + 16
    riga = Image.new("RGB", (slot * len(frames), h), colore)
    for i, s in enumerate(scalati):
        riga.paste(s, (i * slot + (slot - s.width) // 2, h - s.height - 4), s)
    return riga


def orienta_profilo(frames: list[Image.Image], minimo: float = 0.01) -> tuple[list[Image.Image], dict]:
    """Riga di profilo che deve guardare a sinistra: ogni fotogramma il cui viso guarda a destra viene
    specchiato. Se un fotogramma è incerto (punteggio quasi zero) segue la maggioranza della riga."""
    from PIL import ImageOps
    punti = [direzione_viso(f) for f in frames]
    riga = sum(punti)
    out, girati = [], 0
    for f, p in zip(frames, punti):
        verso = p if abs(p) >= minimo else riga
        if verso > 0:
            out.append(ImageOps.mirror(f)); girati += 1
        else:
            out.append(f)
    return out, {"punteggi_direzione": [round(p, 3) for p in punti], "fotogrammi_specchiati": girati}


# ---- foglio sprite ----------------------------------------------------------------------------
def componi_foglio(righe: list[list[Image.Image]], cella: tuple[int, int]) -> tuple[Image.Image, dict]:
    """righe[angolo][fotogramma] → foglio unico. Stessa scala per tutti i fotogrammi, piedi sulla
    stessa linea di base (ancora), figura centrata."""
    cw, ch = cella
    alto_max = max(f.height for r in righe for f in r)
    largo_max = max(f.width for r in righe for f in r)
    scala = min(ch * 0.9 / alto_max, cw * 0.94 / largo_max)
    base = int(ch * 0.96)
    cols, rows = max(len(r) for r in righe), len(righe)
    foglio = Image.new("RGBA", (cols * cw, rows * ch), (0, 0, 0, 0))
    for ri, r in enumerate(righe):
        for fi, f in enumerate(r):
            fw, fh = max(1, round(f.width * scala)), max(1, round(f.height * scala))
            ff = f.resize((fw, fh), Image.LANCZOS)
            foglio.alpha_composite(ff, (fi * cw + (cw - fw) // 2, ri * ch + base - fh))
    return foglio, {"scala": round(scala, 4), "ancora": {"x": cw // 2, "y": base}}


# ---- palette e pixel art ----------------------------------------------------------------------
def palette(img: Image.Image, k: int = 8) -> list[dict]:
    a = np.array(img.convert("RGBA")).reshape(-1, 4)
    px = a[a[:, 3] > 128][:, :3].astype(np.float32)
    if len(px) == 0:
        return []
    rng = np.random.default_rng(0)
    if len(px) > 20000:
        px = px[rng.choice(len(px), 20000, replace=False)]
    c = px[rng.choice(len(px), k, replace=False)] if len(px) >= k else px
    for _ in range(12):
        d = ((px[:, None, :] - c[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        c = np.array([px[lab == i].mean(0) if np.any(lab == i) else c[i] for i in range(len(c))])
    cnt = np.bincount(lab, minlength=len(c))
    ordine = np.argsort(-cnt)
    return [{"colore": "#%02x%02x%02x" % tuple(int(v) for v in c[i]), "peso": round(float(cnt[i] / cnt.sum()), 3)} for i in ordine if cnt[i] > 0]


def pixel_art(img: Image.Image, altezza_px: int, colori: list[str] | None = None, n_colori: int = 24) -> Image.Image:
    """Riduce a vera pixel art: risoluzione bassa, palette limitata, bordi netti."""
    k = altezza_px / img.height
    small = img.resize((max(1, round(img.width * k)), altezza_px), Image.LANCZOS)
    alpha = small.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    rgb = small.convert("RGB")
    if colori:
        pal = Image.new("P", (1, 1))
        flat = [int(c[i:i + 2], 16) for c in colori for i in (1, 3, 5)]
        pal.putpalette((flat * (256 // max(1, len(colori)) + 1))[:768])
        q = rgb.quantize(palette=pal, dither=Image.Dither.NONE)
    else:
        q = rgb.quantize(colors=n_colori, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = q.convert("RGBA")
    out.putalpha(alpha)
    return out


# ---- anteprime ----------------------------------------------------------------------------------
def scacchiera(w: int, h: int, lato: int = 12) -> Image.Image:
    a = (np.indices((h, w)) // lato).sum(0) % 2
    v = np.where(a[..., None] == 1, [62, 60, 82], [48, 46, 66]).astype(np.uint8)
    return Image.fromarray(v, "RGB").convert("RGBA")


def anteprima(riferimento: Image.Image, foglio: Image.Image, titolo: str = "") -> Image.Image:
    h = 640
    r = riferimento.copy(); r.thumbnail((h, h))
    f = foglio.copy(); f.thumbnail((1400, h), Image.NEAREST if foglio.width < 600 else Image.LANCZOS)
    W = r.width + f.width + 60
    out = scacchiera(W, h + 40)
    out.alpha_composite(r, (20, 20 + (h - r.height) // 2))
    out.alpha_composite(f, (r.width + 40, 20 + (h - f.height) // 2))
    if titolo:
        ImageDraw.Draw(out).text((20, 4), titolo, fill=(230, 226, 245, 255))
    return out


def gif_animata(foglio: Image.Image, cella: tuple[int, int], fotogrammi: int, righe: int, fps: int, scala: int = 1) -> list[Image.Image]:
    cw, ch = cella
    frames = []
    for r in range(righe):
        for f in range(fotogrammi):
            fr = foglio.crop((f * cw, r * ch, (f + 1) * cw, (r + 1) * ch))
            bg = scacchiera(cw, ch, 8); bg.alpha_composite(fr)
            if scala != 1:
                bg = bg.resize((cw * scala, ch * scala), Image.NEAREST)
            frames.append(bg.convert("P", palette=Image.Palette.ADAPTIVE))
    return frames


# ---- sfondi: ripetizione senza giunture e anteprime --------------------------------------------
def rendi_ciclico(img: Image.Image, sovrapposizione: int, orizzontale: bool = True, verticale: bool = False) -> Image.Image:
    """Toglie `sovrapposizione` pixel fondendo l'inizio con la fine: l'immagine risultante si ripete
    senza giunture (l'ultima colonna continua nella prima)."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    if orizzontale and sovrapposizione > 0:
        o = sovrapposizione; w = a.shape[1] - o
        t = np.linspace(0, 1, o, endpoint=False)[None, :, None]
        testa = a[:, :o] * t + a[:, w:w + o] * (1 - t)
        a = np.concatenate([testa, a[:, o:w]], axis=1)
    if verticale and sovrapposizione > 0:
        o = sovrapposizione; h = a.shape[0] - o
        t = np.linspace(0, 1, o, endpoint=False)[:, None, None]
        testa = a[:o] * t + a[h:h + o] * (1 - t)
        a = np.concatenate([testa, a[o:h]], axis=0)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def ciclo_miglior_taglio(img: Image.Image, cerca: int, fusione: int = 8) -> Image.Image:
    """Ripetibile in orizzontale senza fantasmi: sceglie una colonna vicino all'inizio e una vicino alla
    fine il più simili possibile, tiene ciò che sta in mezzo e fonde solo pochi pixel. Adatto ai livelli
    trasparenti, dove una dissolvenza larga lascerebbe oggetti semitrasparenti."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    W = a.shape[1]
    cerca = max(8, min(cerca, W // 3))
    v = a.copy(); v[..., :3] *= v[..., 3:] / 255.0          # colore pesato per l'opacità
    # ogni colonna diventa un vettore (righe raggruppate a blocchi di 8): confronto tutte le coppie con un prodotto di matrici
    H = v.shape[0] // 8 * 8
    blocchi = v[:H].reshape(H // 8, 8, W, 4).mean(axis=1)                 # (H/8, W, 4)
    col = blocchi.transpose(1, 0, 2).reshape(W, -1)                       # (W, H/8*4)
    sx = col[:cerca]
    dx = col[W - cerca - fusione:W - fusione]
    costi = (sx ** 2).sum(1)[:, None] + (dx ** 2).sum(1)[None, :] - 2 * sx @ dx.T
    i, j = np.unravel_index(int(np.argmin(costi)), costi.shape)
    x1, x2 = int(i), int(W - cerca - fusione + j)
    out = a[:, x1:x2].copy()
    t = np.linspace(0, 1, fusione, endpoint=False)[None, :, None]
    out[:, :fusione] = a[:, x1:x1 + fusione] * t + a[:, x2:x2 + fusione] * (1 - t)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def pulisci_orli(liv: Image.Image, originale: Image.Image, chiave: tuple[int, int, int], fascia: int = 6) -> Image.Image:
    """Toglie il colore del fondo rimasto su orli e punte sottili (fili d'erba rosati). Vicino al bordo trasparente, un pixel che è
    una via di mezzo tra il fondo e il colore pulito lì accanto prende quel colore e la giusta trasparenza."""
    a = np.array(liv.convert("RGBA"))
    p = np.asarray(originale.convert("RGB")).astype(np.float32)
    k = np.array(chiave, np.float32)
    alfa = a[..., 3]
    if not (alfa < 40).any() or not (alfa > 200).any():
        return liv
    dist = np.sqrt(((p - k) ** 2).sum(-1))
    vicino = np.asarray(Image.fromarray(((alfa < 40) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * fascia + 1))) > 0
    # vicino all'orlo un colore è pulito solo se è molto lontano dal fondo; all'interno basta meno (grigi, azzurri)
    pulito = (alfa > 200) & ((dist > 245) | ((dist > 200) & ~vicino))
    sporco = vicino & (alfa > 0) & ~pulito
    if not sporco.any():
        return liv
    # colore pulito dei dintorni: prima quello vicinissimo, poi via via più largo
    F, fatto = np.zeros_like(p), np.zeros(alfa.shape, bool)

    def media(m, r):
        m = m.astype(np.float32)
        for asse in (0, 1):     # media mobile con le somme cumulate
            c = np.cumsum(np.pad(m, [(r + 1, r) if x == asse else (0, 0) for x in (0, 1)]), axis=asse, dtype=np.float64)
            n = c.shape[asse]
            m = ((c.take(range(2 * r + 1, n), asse) - c.take(range(0, n - 2 * r - 1), asse)) / (2 * r + 1)).astype(np.float32)
        return m
    for r in (3, 8, 18):
        peso = media(pulito, r)
        ok = (peso > 0.012) & ~fatto
        if ok.any():
            for c in range(3):
                F[..., c][ok] = (media(p[..., c] * pulito, r)[ok] / peso[ok])
            fatto |= ok
    v = F - k
    q = np.clip(((p - k) * v).sum(-1) / np.maximum((v ** 2).sum(-1), 1), 0, 1)
    lontano = np.sqrt((((k + q[..., None] * v) - p) ** 2).sum(-1))     # quanto NON è una via di mezzo: i colori veri restano
    cambia = sporco & fatto & (lontano < 75)
    a[..., :3][cambia] = np.clip(F[cambia], 0, 255).astype(np.uint8)
    a[..., 3][cambia] = np.minimum(alfa[cambia], (np.clip(q[cambia] * 1.15, 0, 1) * 255).astype(np.uint8))
    return Image.fromarray(a, "RGBA")


def salto_giunzione(liv: Image.Image, bordo: int = 8) -> float:
    """Quanto si vede il punto in cui l'immagine ricomincia (0 = per niente; sopra 45 è un taglio netto)."""
    a = np.asarray(liv.convert("RGBA")).astype(np.float32)
    v = a.copy(); v[..., :3] *= v[..., 3:] / 255.0
    s, d = v[:, bordo:bordo + 4].mean(1), v[:, -5:].mean(1)
    r = (s[:, 3] > 40) | (d[:, 3] > 40)
    return float(np.sqrt(((s - d)[r] ** 2).mean())) if r.any() else 0.0


def stacco_nel_cielo(liv: Image.Image, soglia: float = 28, quota: float = 0.04) -> bool:
    """Livello opaco (cielo): alla ripetizione una nuvola finisce di netto? Occupa poche righe, e nella media di salto_giunzione non si nota."""
    a = np.asarray(liv.convert("RGBA")).astype(np.float32)
    if (a[..., 3] < 250).any():
        return False
    d = np.sqrt(((a[:, 8:12, :3].mean(1) - a[:, -5:, :3].mean(1)) ** 2).sum(-1))
    return bool((d > soglia).mean() > quota)


def rendi_ripetibile(img: Image.Image, cerca: int, massimo: float = 45, proteggi_alti: bool = False) -> tuple[Image.Image, str]:
    """Miglior taglio; se inizio e fine sono comunque troppo diversi (un cespuglio contro un muro) l'immagine viene
    affiancata alla sua copia specchiata: larga il doppio, ma senza nessun taglio.
    Con `proteggi_alti` il taglio non attraversa e non scarta ciò che spicca in altezza vicino ai lati (riflettori, torri)."""
    orlo = 6                                            # via gli orli estremi, dove il modello sbava
    if proteggi_alti:
        alt = (np.asarray(img.convert("RGBA"))[..., 3] > 40).sum(0)
        spicca = np.flatnonzero(alt > 1.15 * np.median(alt[alt > 0])) if alt.any() else np.array([], int)
        if len(spicca):
            libero = int(min(spicca[0], img.width - 1 - spicca[-1])) - 10
            cerca = min(cerca, libero)
            orlo = max(0, min(orlo, libero))
    if cerca >= 8:
        t = ciclo_miglior_taglio(img, cerca)
        if salto_giunzione(t) <= massimo and not stacco_nel_cielo(t):
            return t, "miglior taglio"
    pali = pali_ai_lati(img) if proteggi_alti else None
    if pali:
        return specchia_sui_pali(img, pali), "specchiato"
    x0, x1 = orlo, img.width - orlo
    a = np.asarray(img.convert("RGBA"))[:, x0:x1]
    return Image.fromarray(np.concatenate([a, a[:, ::-1]], axis=1), "RGBA"), "specchiato"


def prato_pulito(liv: Image.Image, fasce: int = 4) -> Image.Image:
    """Campo da calcio in primo piano: ogni riga prende il suo colore prevalente (via aloni, ciuffi e righe di traverso; la linea laterale
    resta) e il prato torna a fasce tagliate chiare e scure, che fanno vedere lo scorrimento. Se non è un prato non tocca niente."""
    a = np.array(liv.convert("RGBA"))
    piene = np.flatnonzero((a[..., 3] > 200).mean(1) > 0.9)
    if len(piene) < 8:
        return liv
    righe = np.median(a[piene][..., :3], axis=1)
    verdi = (righe[:, 1] > righe[:, 0] * 1.15) & (righe[:, 1] > righe[:, 2] * 1.15)
    if verdi.mean() < 0.6:
        return liv
    tono = np.median(righe[verdi], axis=0)
    verdi |= (righe[:, 1] > righe[:, 0] * 0.9) & (righe[:, 1] > righe[:, 2] * 1.5)       # fasce ingiallite da un alone: sono prato anche loro
    # la luce cambia da una riga all'altra, la tinta no: niente fasce giallastre
    lum = righe[verdi].sum(1, keepdims=True) / tono.sum()
    righe[verdi] = tono * np.clip(lum, 0.8, 1.15)
    W = a.shape[1]
    chiaro = np.where((np.arange(W) * fasce // W) % 2 == 0, 1.05, 0.95)[None, :, None]
    nuovo = np.repeat(righe[:, None], W, axis=1)
    nuovo[verdi] = nuovo[verdi] * chiaro
    a[piene, :, :3] = np.clip(nuovo, 0, 255).astype(np.uint8)
    a[piene, :, 3] = 255
    # sopra il bordo del prato via i ciuffi e i resti; ciò che è davvero alto (una bandierina) resta
    sopra = a[:piene[0]]
    basse = (sopra[..., 3] > 40).sum(0) < a.shape[0] * 0.05
    sopra[:, basse] = 0
    return Image.fromarray(a, "RGBA")


def togli_appesi(liv: Image.Image) -> Image.Image:
    """Livelli che poggiano in basso: toglie i blocchi attaccati al bordo superiore e separati dal resto (un riquadro di cielo avanzato)."""
    a = np.array(liv.convert("RGBA"))
    pieno = a[..., 3] > 40
    su = np.where(pieno.all(0), len(a), (~pieno).argmax(0))         # per ogni colonna, quanto è lunga la parte piena che parte dall'alto
    su[su == len(a)] = 0
    a[np.arange(len(a))[:, None] < (su + 3 * (su > 0))[None, :]] = 0
    return Image.fromarray(a, "RGBA")


def pali_ai_lati(liv: Image.Image, quota: float = 0.18) -> tuple[int, int] | None:
    """Centri dei due pali (riflettori, torri) vicini ai lati, se ci sono da tutte e due le parti."""
    alt = (np.asarray(liv.convert("RGBA"))[..., 3] > 40).sum(0)
    spicca = np.flatnonzero(alt > 1.15 * np.median(alt[alt > 0])) if alt.any() else np.array([], int)
    if not len(spicca):
        return None
    gruppi = np.split(spicca, np.flatnonzero(np.diff(spicca) > 10) + 1)
    W, (s, d) = liv.width, (gruppi[0], gruppi[-1])
    if len(gruppi) < 2 or s[0] > W * quota or W - 1 - d[-1] > W * quota or max(len(s), len(d)) > W * 0.2:
        return None
    return int(round((s[0] + s[-1]) / 2)), int(round((d[0] + d[-1]) / 2))


def specchia_sui_pali(liv: Image.Image, pali: tuple[int, int]) -> Image.Image:
    """Da un palo all'altro e ritorno: alla ripetizione ogni palo resta uno solo, intero."""
    a = np.asarray(liv.convert("RGBA"))[:, pali[0]:pali[1] + 1]
    return Image.fromarray(np.concatenate([a, a[:, ::-1]], axis=1), "RGBA")


def altezza_figura(liv: Image.Image, percentile: float = 50) -> int:
    """Altezza della parte disegnata, colonna per colonna (mediana, o un altro percentile)."""
    return int(np.percentile((np.asarray(liv.convert("RGBA"))[..., 3] > 40).sum(0), percentile))


def altezza_terreno(liv: Image.Image) -> int:
    """Altezza della fascia piena in basso, senza buchi, che copre comunque ciò che sta dietro."""
    pieno = np.asarray(liv.convert("RGBA"))[::-1, :, 3] > 200
    alto = np.where(pieno.all(0), pieno.shape[0], (~pieno).argmax(0))
    return int(np.percentile(alto, 25))


def alza(liv: Image.Image, dy: int) -> tuple[Image.Image, int]:
    """Porta la base della figura a dy pixel dal fondo (senza tagliare la cima) e prolunga in basso l'ultima riga, così non resta
    un vuoto. Se il modello ha disegnato la figura sospesa, la fa scendere. Restituisce anche lo spostamento (negativo = scesa)."""
    a = np.asarray(liv.convert("RGBA"))
    H = a.shape[0]
    pieno = a[..., 3] > 200
    righe = np.flatnonzero((a[..., 3] > 40).any(1))
    larghe = np.flatnonzero(pieno.sum(1) >= 0.3 * max(1, pieno.any(0).sum()))
    if not len(righe) or not len(larghe):
        return liv, 0
    base = int(larghe[-1]) + 1                  # la prima riga vuota (o quasi) sotto la figura
    su = min(dy - (H - base), int(righe[0]))
    corpo = a[max(0, su):base]
    if su < 0:
        corpo = np.concatenate([np.zeros((-su, *a.shape[1:]), np.uint8), corpo])
    manca = H - corpo.shape[0]
    return Image.fromarray(np.concatenate([corpo, np.repeat(corpo[-1:], manca, axis=0)]), "RGBA"), su


def _mediana_mobile(v: np.ndarray, r: int) -> np.ndarray:
    return np.median(np.lib.stride_tricks.sliding_window_view(np.pad(v, r, mode="reflect"), 2 * r + 1), axis=1)


def togli_margini(liv: Image.Image, quota: float = 0.25) -> tuple[Image.Image, int]:
    """Se la figura è isolata al centro, toglie ai lati le colonne vuote o quasi (più basse di `quota` × la mediana), così le copie
    affiancate si toccano. Restituisce anche i pixel tolti; non scende sotto metà larghezza."""
    # mediana mobile: una colonna sporca isolata sull'orlo non deve contare come figura
    alt = _mediana_mobile((np.asarray(liv.convert("RGBA"))[..., 3] > 40).sum(0), 5)
    if not alt.any():
        return liv, 0
    alte = np.flatnonzero(alt >= quota * np.median(alt[alt > 0]))
    x0, x1 = int(alte[0]), int(alte[-1]) + 1
    tolti = liv.width - (x1 - x0)
    if tolti < liv.width * 0.02 or x1 - x0 < liv.width * 0.5:
        return liv, 0
    return liv.crop((x0, 0, x1, liv.height)), tolti


def togli_puntini(liv: Image.Image, stacco: int = 16, massimo: float = 0.0008) -> Image.Image:
    """Toglie i resti minuscoli sospesi nel cielo, staccati da tutto (le punte di pali che il modello ha interrotto)."""
    a = np.array(liv.convert("RGBA"))
    righe = (a[..., 3] > 40).sum(1)
    vuote = 0
    for y in range(len(righe) - 1, -1, -1):
        vuote = 0 if righe[y] else vuote + 1
        if vuote >= stacco and righe[y + stacco:].any() and 0 < righe[:y].sum() <= massimo * a[..., 3].size:
            a[:y] = 0
            break
    return Image.fromarray(a, "RGBA")


def altezza_corpo(liv: Image.Image, vuoto: int = 6) -> np.ndarray:
    """Per ogni colonna l'altezza della figura salendo dalla base fino al primo vuoto; pali e torri sottili non contano."""
    pieno = np.asarray(liv.convert("RGBA"))[::-1, :, 3] > 40
    righe = np.flatnonzero(pieno.sum(1) >= 0.3 * max(1, pieno.any(0).sum()))
    if not len(righe):
        return np.zeros(liv.width)
    pieno = np.pad(pieno[righe[0]:], ((0, vuoto), (0, 0)))
    c = np.cumsum(np.pad(pieno, ((1, 0), (0, 0))), axis=0)
    buco = (c[vuoto:] - c[:-vuoto]) == 0                # `vuoto` pixel trasparenti di fila
    return _mediana_mobile(buco.argmax(0), max(5, liv.width // 60))


def sovrapponi_lati(liv: Image.Image, quota: float = 0.93, massimo: float = 0.34) -> tuple[Image.Image, int]:
    """Lati inclinati (tribune, colline): ogni copia comincia sopra la fine della precedente, così una riempie l'incavo a V dell'altra
    e non si perde niente, nemmeno i riflettori sui lati. Il risultato si ripete da solo. Restituisce anche i pixel sovrapposti
    (0 = non serviva, o i lati bassi sono più di `massimo` della larghezza)."""
    a = np.asarray(liv.convert("RGBA"))[:, 3:-3]        # via gli orli estremi, dove il modello sbava
    base = Image.fromarray(a, "RGBA")
    alt = altezza_corpo(base)
    if not alt.any():
        return liv, 0
    alte = np.flatnonzero(alt >= quota * np.median(alt[alt > 0]))
    W = a.shape[1]
    d = int(alte[0]) + W - 1 - int(alte[-1])
    if d < W * 0.02 or d > W * massimo:
        return liv, 0
    testa = base.crop((0, 0, d, liv.height))
    testa.alpha_composite(base.crop((W - d, 0, W, liv.height)))
    fuori = base.crop((0, 0, W - d, liv.height))
    fuori.paste(testa, (0, 0))
    return fuori, d


def togli_cielo(liv: Image.Image, lontano: Image.Image, tolleranza: float = 34, stacco: int = 4) -> tuple[Image.Image, float]:
    """Livello vicino: trova il cielo o le colline che il modello ha ridisegnato sopra gli oggetti.

    In ogni colonna scende dal bordo superiore finché incontra pixel uniformi con i colori del livello lontano, e si
    ferma al primo oggetto (almeno `stacco` pixel diversi di fila). Restituisce il livello ripulito e la quota di
    figura che era cielo (0 = nessuna). Prato, muretti e pali restano."""
    tutto = np.array(liv.convert("RGBA"))
    righe_piene = np.flatnonzero((tutto[..., 3] > 40).any(1))
    if len(righe_piene) < 16:
        return liv, 0.0
    a = tutto[righe_piene[0]:]              # solo la parte disegnata: di solito è un terzo dell'immagine
    H, W = a.shape[:2]
    pieno = a[..., 3] > 40
    colori = np.asarray(lontano.convert("RGB").resize((48, 48), Image.BILINEAR).quantize(12).convert("RGB")).reshape(-1, 3)
    colori = np.unique(colori, axis=0).astype(np.float32)
    rgb = np.asarray(Image.fromarray(a[..., :3]).filter(ImageFilter.BoxBlur(1))).astype(np.float32)
    dist = np.full((H, W), 1e9, np.float32)
    for c in colori:
        dist = np.minimum(dist, ((rgb - c) ** 2).sum(-1))
    lum = rgb.mean(-1)
    gy, gx = np.gradient(lum)
    cielo = (dist < tolleranza ** 2) & (np.hypot(gx, gy) < 7)
    oggetto = pieno & ~cielo
    # un oggetto conta solo se continua per `stacco` pixel verso il basso: granelli e rumore no
    lungo = oggetto.copy()
    for k in range(1, stacco):
        lungo[:-k] &= oggetto[k:]
        lungo[-k:] = False
    # l'orlo superiore dello scontorno è sempre un bordo netto: non è un oggetto
    cima = np.where(pieno.any(0), pieno.argmax(0), H)
    righe = np.arange(H)[:, None]
    lungo &= righe >= cima[None, :] + 6
    inizio = np.where(lungo.any(0), lungo.argmax(0), H)
    via = pieno & (righe < inizio[None, :])
    if (inizio >= H).mean() > 0.15:
        return liv, 0.0                     # il terreno stesso ha i colori dello sfondo (prato davanti a colline verdi): non si può distinguere, non tocco niente
    alte = (inizio - cima) > max(8, tutto.shape[0] * 0.02)           # pochi pixel di orlo non sono cielo
    via &= alte[None, :]
    quota = float(via.sum() / pieno.sum())
    a[..., 3] = np.where(via, 0, a[..., 3])     # a è una finestra su tutto
    return Image.fromarray(tutto, "RGBA"), quota


def ridimensiona_ciclico(img: Image.Image, w: int, h: int, margine: int = 8) -> Image.Image:
    """Ridimensiona un'immagine ripetibile senza rovinare la ripetizione (bordi presi dal lato opposto)."""
    a = np.asarray(img.convert("RGBA"))
    pad = np.pad(a, ((margine, margine), (margine, margine), (0, 0)), mode="wrap")
    kx, ky = w / img.width, h / img.height
    grande = Image.fromarray(pad).resize((round(pad.shape[1] * kx), round(pad.shape[0] * ky)), Image.LANCZOS)
    mx, my = round(margine * kx), round(margine * ky)
    return grande.crop((mx, my, mx + w, my + h))


def anteprima_tile(t: Image.Image, n: int = 3, lato_max: int = 768) -> Image.Image:
    g = Image.new("RGBA", (t.width * n, t.height * n))
    for y in range(n):
        for x in range(n):
            g.paste(t, (x * t.width, y * t.height))
    g.thumbnail((lato_max, lato_max))
    return g


def componi_parallasse(livelli: list[Image.Image], fattori: list[float], spostamento: float, larghezza_vista: int) -> Image.Image:
    """Una vista della scena: ogni livello spostato di `spostamento × fattore` e ripetuto."""
    h = livelli[0].height
    vista = Image.new("RGBA", (larghezza_vista, h), (0, 0, 0, 255))
    for liv, f in zip(livelli, fattori):
        lw = liv.width
        x = -int(spostamento * f) % lw - lw
        while x < larghezza_vista:
            vista.alpha_composite(liv, (x, h - liv.height)) if x >= 0 else vista.alpha_composite(liv.crop((-x, 0, lw, liv.height)), (0, h - liv.height))
            x += lw
    return vista


def gif_parallasse(livelli: list[Image.Image], fattori: list[float], fotogrammi: int = 32, larghezza_max: int = 640) -> list[Image.Image]:
    # rimpicciolisco prima i livelli (molto più veloce su un server con poca CPU)
    k = min(1.0, larghezza_max / livelli[0].width, larghezza_max / livelli[0].height)
    piccoli = [l.resize((max(1, round(l.width * k)), max(1, round(l.height * k))), Image.BILINEAR) for l in livelli]
    lw = piccoli[-1].width
    out = []
    for i in range(fotogrammi):
        v = componi_parallasse(piccoli, fattori, lw * i / fotogrammi, piccoli[0].width)
        out.append(v.convert("RGB"))
    # una sola tavolozza per tutti i fotogrammi, con retino: senza, il cielo sfumato diventava a blocchi e tremava
    campione = Image.new("RGB", (out[0].width, out[0].height * 4))
    for k in range(4):
        campione.paste(out[k * fotogrammi // 4], (0, k * out[0].height))
    tavolozza = campione.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    return [v.quantize(palette=tavolozza, dither=Image.Dither.FLOYDSTEINBERG) for v in out]


# ---- oggetti --------------------------------------------------------------------------------
def _premoltiplica(img: Image.Image, avanti: bool = True) -> Image.Image:
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    al = a[..., 3:] / 255.0
    rgb = a[..., :3] * al if avanti else a[..., :3] / np.maximum(al, 1 / 255.0)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).round().astype(np.uint8), "RGBA")


def scala_a(img: Image.Image, lato: int) -> Image.Image:
    """Porta il lato più lungo a `lato` pixel senza aloni sui bordi trasparenti."""
    k = lato / max(img.size)
    return _premoltiplica(_premoltiplica(img).resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS), False)


def ruota_oggetto(img: Image.Image, fotogrammi: int, lato: int) -> list[Image.Image]:
    """Un giro completo in senso orario (rotola verso destra) attorno al centro. Celle quadrate; l'oggetto non cambia misura."""
    diagonale = float(np.hypot(*img.size))
    tondo = abs(img.width - img.height) <= 0.06 * max(img.size)
    q = max(img.size) if tondo else int(np.ceil(diagonale))      # un oggetto non tondo ha bisogno di posto per gli angoli
    q += 4
    base = Image.new("RGBA", (q, q))
    base.paste(img, ((q - img.width) // 2, (q - img.height) // 2))
    base = _premoltiplica(base)
    out = []
    for i in range(fotogrammi):
        f = base if i == 0 else base.rotate(-360 * i / fotogrammi, resample=Image.BICUBIC)
        out.append(_premoltiplica(f.resize((lato, lato), Image.LANCZOS), False))
    return out


def _purezza(p: np.ndarray, chiave: tuple[int, int, int]) -> np.ndarray:
    """Quanto un pixel è fatto solo del colore del fondo, anche scuro: 1 = fondo o ombra sul fondo, 0 = colore dell'oggetto."""
    if chiave[1] > chiave[0]:
        forte, altri = p[..., 1], np.maximum(p[..., 0], p[..., 2])
    else:
        forte, altri = np.minimum(p[..., 0], p[..., 2]), p[..., 1]
    return np.clip((forte - altri) / np.maximum(forte, 1), 0, 1)


def trova_cerchio(m: np.ndarray, tolleranza: float = 0.012) -> tuple[float, float, float] | None:
    """Cerchio che segue il contorno della figura (cx, cy, r), anche se sotto c'è attaccata un'ombra. None se non è tonda."""
    H, W = m.shape
    righe, col = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
    if len(righe) < 24 or len(col) < 24:
        return None
    pt = np.concatenate([
        np.stack([m[righe].argmax(1), righe], 1), np.stack([W - 1 - m[righe, ::-1].argmax(1), righe], 1),
        np.stack([col, m[:, col].argmax(0)], 1), np.stack([col, H - 1 - m[::-1, col].argmax(0)], 1)]).astype(np.float64)
    rng = np.random.default_rng(0)
    t = pt[rng.integers(0, len(pt), (400, 3))]
    (x1, y1), (x2, y2), (x3, y3) = t[:, 0].T, t[:, 1].T, t[:, 2].T
    det = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ok = np.abs(det) > 1e-6
    det = np.where(ok, det, 1)
    q1, q2, q3 = x1 ** 2 + y1 ** 2, x2 ** 2 + y2 ** 2, x3 ** 2 + y3 ** 2
    cx = (q1 * (y2 - y3) + q2 * (y3 - y1) + q3 * (y1 - y2)) / det
    cy = (q1 * (x3 - x2) + q2 * (x1 - x3) + q3 * (x2 - x1)) / det
    r = np.hypot(x1 - cx, y1 - cy)
    ok &= (r > 0.3 * min(len(righe), len(col))) & (r < 0.7 * max(len(righe), len(col)))
    if not ok.any():
        return None
    scarto = np.abs(np.hypot(pt[None, :, 0] - cx[:, None], pt[None, :, 1] - cy[:, None]) - r[:, None]) < tolleranza * r[:, None] + 1
    k = int(np.where(ok, scarto.sum(1), -1).argmax())
    dentro = pt[scarto[k]]
    # affino con i minimi quadrati sui punti buoni
    sol = np.linalg.lstsq(np.column_stack([2 * dentro, np.ones(len(dentro))]), (dentro ** 2).sum(1), rcond=None)[0]
    cx, cy = float(sol[0]), float(sol[1])
    r = float(np.sqrt(max(0.0, sol[2] + cx ** 2 + cy ** 2)))
    angoli = np.floor((np.arctan2(dentro[:, 1] - cy, dentro[:, 0] - cx) + np.pi) / (2 * np.pi) * 36).astype(int) % 36
    if len(dentro) < 0.6 * len(pt) or len(np.unique(angoli)) < 26:
        return None
    return cx, cy, r


def rifinisci_oggetto(rgba: Image.Image, originale: Image.Image, chiave: tuple[int, int, int]) -> tuple[Image.Image, bool]:
    """Dopo lo scontorno a chiave di un oggetto: riempie le parti scure bucate per errore, toglie i riflessi del fondo e, se
    l'oggetto è tondo, segue il cerchio esatto (via l'ombra attaccata sotto). Restituisce anche se è tondo."""
    a = np.array(rgba.convert("RGBA"))
    p = np.asarray(originale.convert("RGB")).astype(np.float32)
    verde = chiave[1] > chiave[0]
    dist = np.sqrt(((p - np.array(chiave, np.float32)) ** 2).sum(-1))
    puro = _purezza(p, chiave)
    oggetto = (dist > 150) & (puro < 0.8)               # scuro ma non "ombra sul fondo": è l'oggetto
    pieno = oggetto.copy()
    cerchio = trova_cerchio((a[..., 3] > 60) | oggetto)
    if cerchio:
        cx, cy, r = cerchio
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        d = np.hypot(xx - cx, yy - cy)
        fuori = (d > r + 2) & (a[..., 3] > 60)
        vero = fuori & (puro < 0.4) & (p.max(-1) > 70)  # qualcosa di colorato fuori dal cerchio: un nastro, un manico…
        if vero.sum() > 0.01 * np.pi * r * r:
            cerchio = None
        else:
            pieno |= (d < r - 1) & (dist > 120)
            a[..., 3] = np.where(pieno, 255, a[..., 3])
            a[..., 3] = np.minimum(a[..., 3], (np.clip(r - 0.5 - d, 0, 1) * 255).astype(np.uint8))
    if not cerchio:
        a[..., 3] = np.where(pieno, 255, a[..., 3])
    rgb = np.where(pieno[..., None], p, a[..., :3].astype(np.float32))
    # niente tinta del fondo: nell'oggetto quel colore non c'è (il fondo è scelto apposta)
    if verde:
        alto, basso = np.maximum(rgb[..., 0], rgb[..., 2]), np.minimum(rgb[..., 0], rgb[..., 2])
        ecc = rgb[..., 1] - alto
        rgb[..., 1] = np.minimum(rgb[..., 1], alto)
        # dove c'era un riflesso su bianco, grigio o nero, tolto il verde resta un velo oliva: torna grigio.
        # I colori veri (oro, giallo, rosso) hanno meno verde che rosso oppure sono molto saturi: non li tocco
        neutro = (basso > 0.55 * alto) | (alto < 70)
        forza = (np.clip(ecc / 8, 0, 1) * neutro)[..., None]
        rgb = rgb * (1 - forza) + rgb.mean(-1, keepdims=True) * forza
    else:
        ecc = np.clip(np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1], 0, None)
        vuoto = Image.fromarray(((a[..., 3] < 40) * 255).astype(np.uint8))
        largo = max(9, min(a.shape[:2]) // 10)          # fin qui può arrivare un riflesso
        lontano = np.asarray(vuoto.resize((a.shape[1] // 4, a.shape[0] // 4)).filter(ImageFilter.MaxFilter(largo // 4 * 2 + 1)).resize(vuoto.size)) == 0
        if (ecc[lontano] > 40).mean() > 0.02 if lontano.any() else False:   # rosa o viola anche al centro: è il colore dell'oggetto
            ecc = ecc * (np.asarray(vuoto.filter(ImageFilter.MaxFilter(21))) > 0)
        rgb[..., 0] -= ecc; rgb[..., 2] -= ecc
    a[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA"), bool(cerchio)


def difetti_oggetto(rgba: Image.Image, fondo_giusto: bool = True) -> list[str]:
    """Che cosa non va nell'oggetto scontornato (elenco vuoto = tutto bene)."""
    a = np.asarray(rgba)[..., 3] > 128
    out = [] if fondo_giusto else ["sfondo non uniforme"]
    if a.mean() < 0.01:
        return out + ["oggetto assente"]
    if a.mean() > 0.93:
        out.append("sfondo non tolto")
    H, W = a.shape
    if max(a[:2].any(0).sum() / W, a[-2:].any(0).sum() / W, a[:, :2].any(1).sum() / H, a[:, -2:].any(1).sum() / H) > 0.03:
        out.append("oggetto tagliato dal bordo")
    return out


def anteprima_oggetti(sprite: list[Image.Image], foglio: Image.Image | None = None) -> Image.Image:
    h, m = 256, 16
    pezzi = []
    for s in sprite:
        k = min(h / s.height, 512 / s.width)
        pezzi.append(s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.NEAREST if k >= 2 else Image.LANCZOS))
    w = sum(p.width for p in pezzi) + m * (len(pezzi) + 1)
    f = None
    if foglio is not None:
        w = max(w, 640)
        f = foglio.copy(); f.thumbnail((w - 2 * m, 200), Image.LANCZOS)
    out = scacchiera(w, h + 2 * m + (f.height + m if f else 0))
    x = (w - sum(p.width for p in pezzi) - m * (len(pezzi) - 1)) // 2
    for p in pezzi:
        out.alpha_composite(p, (x, m + (h - p.height) // 2)); x += p.width + m
    if f:
        out.alpha_composite(f, ((w - f.width) // 2, h + 2 * m))
    return out


def gif_oggetto(fotogrammi: list[Image.Image]) -> list[Image.Image]:
    out = []
    for f in fotogrammi:
        b = scacchiera(*f.size); b.alpha_composite(f); out.append(b.convert("RGB").quantize(255, dither=Image.Dither.NONE))
    return out
