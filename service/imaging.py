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
def scontorna(img: Image.Image, metodo: str | None = None) -> tuple[Image.Image, str]:
    """RGB su sfondo uniforme → RGBA con sfondo trasparente. Restituisce (immagine, metodo usato)."""
    metodo = metodo or CONFIG.scontorno
    if metodo in ("auto", "ai"):
        s = _rembg()
        if s is not None:
            from rembg import remove
            out = remove(img.convert("RGB"), session=s, post_process_mask=True)
            return _pulisci_alpha(out), "ai (isnet)"
        if metodo == "ai":
            raise RuntimeError("Scontorno AI richiesto ma rembg non è installato (pip install 'rembg[cpu]')")
    return _scontorno_colore(img), "colore (riempimento dal bordo)"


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
def separa_fotogrammi(riga: Image.Image, n: int) -> tuple[list[Image.Image], str]:
    """Divide una riga di pose (RGBA) in n fotogrammi seguendo gli spazi vuoti tra le figure."""
    a = np.array(riga.getchannel("A")) > 40
    col = a.sum(axis=0) > max(1, a.shape[0] * 0.004)
    runs, start = [], None
    for x, v in enumerate(list(col) + [False]):
        if v and start is None:
            start = x
        elif not v and start is not None:
            runs.append([start, x]); start = None
    # unisco i pezzetti (mani, pallone staccato…) al vicino più prossimo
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
    # troppe figure: unisco quelle separate dagli spazi più stretti; troppo poche: divisione uniforme
    while len(runs) > n:
        gaps = [runs[i + 1][0] - runs[i][1] for i in range(len(runs) - 1)]
        i = int(np.argmin(gaps)); runs[i] = [runs[i][0], runs[i + 1][1]]; del runs[i + 1]
    metodo = "spazi tra le figure"
    if len(runs) < n:
        w = riga.width / n
        runs = [[int(i * w), int((i + 1) * w)] for i in range(n)]
        metodo = "divisione uniforme (figure attaccate)"
    frames = []
    for a_, b in runs:
        pezzo = riga.crop((a_, 0, b, riga.height))
        frames.append(ritaglia(pezzo))
    return frames, metodo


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
