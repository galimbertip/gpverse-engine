"""generate_portraits: la stessa persona inventata ritratta a più età, in una sola immagine da ritagliare.

- le caratteristiche si scelgono da elenchi e il testo per il modello lo scrive il servizio: nessuna traduzione che riassuma o confonda le età;
- una tavola = una persona, quattro riquadri uguali: disegnandoli insieme il modello conserva il viso;
- ogni riquadro diventa un quadrato con la testa alla stessa misura; il JSON dice dove cominciano le spalle, per metterci sopra una maglia.
"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _salva
from .config import CONFIG
from .models import FileAsset, RichiestaRitratti, RisultatoRitratti
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b

LATO = 1024                                   # sotto il megapixel: costa quanto un'immagine piccola
GRIGLIE = {1: (1, 1), 2: (2, 1), 3: (3, 1), 4: (2, 2)}
_POSTI = {1: ["The only panel"], 2: ["Left panel", "Right panel"], 3: ["Left panel", "Middle panel", "Right panel"],
          4: ["Top left panel", "Top right panel", "Bottom left panel", "Bottom right panel"]}

CARNAGIONI = {"molto_chiara": "very fair porcelain skin", "chiara": "fair skin", "olivastra": "light olive Mediterranean skin", "ambrata": "warm tan skin",
              "bruna": "medium brown skin", "scura": "dark brown skin", "molto_scura": "very dark ebony skin"}
ORIGINI = {"africana": "Black African", "asia_orientale": "East Asian", "asia_meridionale": "South Asian", "mediorientale": "Middle Eastern", "mediterranea": "Southern European",
           "nordica": "Northern European", "latinoamericana": "Latin American"}
SCURE = {"bruna", "scura", "molto_scura"}      # qui il modello, da solo, schiarisce ragazzi e anziani: la pelle si ripete in ogni riquadro
CHIARA_OLTRE = {"scura": 176, "molto_scura": 168}   # luminosità del viso (0-255) tarata su 49 tavole vere
CAPELLI = {"neri": "black", "castano_scuro": "dark brown", "castani": "chestnut brown", "castano_chiaro": "light brown", "biondi": "blond", "rossi": "ginger red"}
TAGLI = {"corti": "short neat", "cortissimi": "very short buzzed", "mossi": "wavy medium-length", "ricci": "curly", "afro": "short natural afro", "lisci_lunghi": "long straight",
         "mossi_lunghi": "long wavy", "raccolti": "tied-back", "caschetto": "chin-length bob"}
OCCHI = {"scuri": "dark brown", "nocciola": "hazel", "verdi": "green", "azzurri": "blue", "grigi": "gray"}
VISI = {"ovale": "oval face", "tondo": "round face", "lungo": "long narrow face", "quadrato": "square face with a strong jaw", "triangolare": "heart-shaped face with a pointed chin"}
NASI = {"dritto": "straight nose", "piccolo": "small button nose", "largo": "broad nose", "aquilino": "prominent aquiline nose"}
SEGNI = {"lentiggini": "freckles", "fossetta": "a cleft chin", "neo": "a small mole on the left cheek", "sopracciglia_folte": "thick eyebrows", "orecchie_a_sventola": "protruding ears"}
ADULTI = {"barba": "a full short beard", "barba_corta": "light stubble", "baffi": "a mustache", "occhiali": "thin-framed glasses"}
STILI_RITRATTO = {
    "fotografico": "Photorealistic color portrait photography, natural skin texture, natural warm skin tones, soft even studio daylight",
    "semirealistico": "Semi-realistic digital painting portrait, detailed natural skin, natural colors, soft even light",
    "cartoon": "Polished 2D cartoon game portrait, clean bold outlines, cel shading, natural skin colors",
}


def stima_neuroni_ritratti(r: RichiestaRitratti) -> float:
    return round(costo_klein4b(LATO, LATO) * (2 if r.rifai else 1), 1)


# ---- testo per il modello ----------------------------------------------------------------------
def descrivi_eta(eta: int, donna: bool, colore: str, taglio: str, adulti: list[str], pelle: str = "", origine: str = "") -> str:
    """Un'età si riconosce da più segni insieme: proporzioni, pelle, capelli. Il solo numero il modello lo ignora."""
    figlio, giovane, chi = ("girl", "young woman", "woman") if donna else ("boy", "young man", "man")
    piu = f", with {' and '.join(ADULTI[a] for a in adulti)}" if adulti and eta >= 25 else ""
    capelli = f"{TAGLI[taglio]} {CAPELLI[colore]} hair"
    if origine:
        figlio, giovane, chi = f"{origine} {figlio}", f"{origine} {giovane}", f"{origine} {chi}"
    if pelle:
        piu += f", the same {pelle}"
    if eta < 4:
        return f"a {max(eta, 1)} year old toddler {figlio}, baby face, chubby cheeks, tiny nose, big eyes, thin soft {CAPELLI[colore]} hair{piu}"
    if eta < 13:
        return f"a {eta} year old little {figlio}, small child face with round soft cheeks, big eyes, small nose, thin neck and narrow shoulders, perfectly smooth skin, {capelli}{piu}, clearly a child"
    if eta < 18:
        return f"a {eta} year old teenage {figlio}, slim youthful face, smooth skin, {capelli}{piu}, clearly a teenager"
    if eta < 30:
        return f"a {eta} year old {giovane}, fresh youthful face, smooth firm skin without wrinkles, {capelli}{piu}"
    if eta < 45:
        return f"a {eta} year old {chi}, mature adult face, light forehead lines and small crow's feet, {capelli}{piu}"
    if eta < 62:
        return f"a {eta} year old middle-aged {chi}, clear wrinkles on the forehead and around eyes and mouth, slightly sagging cheeks, {TAGLI[taglio]} {CAPELLI[colore]} hair with a lot of gray{piu}"
    if donna:
        taglio = "corti" if taglio not in ("raccolti", "caschetto") else taglio
    return (f"a {eta} year old elderly {origine + ' ' if origine else ''}{'grandmother' if donna else 'grandfather'}, deep wrinkles all over the face, sagging skin, {'' if pelle else 'age spots, thin lips, '}"
            f"{TAGLI[taglio]} {'white hair' if donna else 'thinning white hair with a receding hairline'}{piu}")


def prompt_ritratti(r: RichiestaRitratti, insisti: bool = False) -> str:
    n = len(r.eta); donna = r.sesso == "donna"; cx, cy = GRIGLIE[n]
    tratti = [CARNAGIONI[r.carnagione], f"{OCCHI[r.occhi]} eyes", VISI[r.viso], NASI[r.naso]] + [SEGNI[s] for s in r.segni if s in SEGNI]
    adulti = [s for s in r.segni if s in ADULTI and not (donna and s != "occhiali")]
    pelle = CARNAGIONI[r.carnagione] if r.carnagione in SCURE else ""; origine = ORIGINI.get(r.origine, "")
    pannelli = " ".join(f"{p}: {descrivi_eta(e, donna, r.capelli, r.taglio, adulti, pelle, origine)}." for p, e in zip(_POSTI[n], r.eta))
    return " ".join(x for x in [
        f"{STILI_RITRATTO[r.stile]}.",
        (f"A square image divided into exactly {n} equal panels, {cy} row{'s' if cy > 1 else ''} and {cx} columns, each panel one separate front-facing head and shoulders portrait. "
         f"All {n} panels show the same single fictional {origine + ' ' if origine else ''}{'woman' if donna else 'man'} photographed at {n} different ages of {'her' if donna else 'his'} life."
         if n > 1 else f"One front-facing head and shoulders portrait of a fictional {origine + ' ' if origine else ''}{'woman' if donna else 'man'}."),
        f"Identical in every panel: {', '.join(tratti)}.",
        pannelli,
        f"The skin tone is exactly the same {pelle} in every panel, from childhood to old age: it never gets lighter." if pelle and n > 1 else "",
        "The ages are very different from panel to panel: nobody looks the same age twice." if n > 1 else "",
        "The child must look like a real child and the elderly person must look really old, not the same adult repeated." if insisti and n > 1 else "",
        "In every panel the head is centered and entirely visible with some space above the hair, the face has the same size, eyes look at the camera, calm friendly expression, mouth closed.",
        "Everyone wears the same plain light gray crew-neck t-shirt. The background is one flat uniform slate blue-gray color, the same in all panels.",
        "No text, no letters, no numbers, no captions, no logo, no watermark, no frame, no border, no hands.",
    ] if x)


# ---- ritaglio ----------------------------------------------------------------------------------
def _figura(c: Image.Image) -> np.ndarray:
    """Dov'è la persona nel riquadro: tutto ciò che non somiglia al fondo (preso in alto ai lati) né a una cornice."""
    a = np.asarray(c.convert("RGB")).astype(np.float32); H, W = a.shape[:2]
    fondi = [np.median(a[y0:y1, x0:x1].reshape(-1, 3), axis=0) for x0, x1 in ((0, max(2, W // 50)), (W // 9, W // 6), (W - W // 6, W - W // 9), (W - max(2, W // 50), W)) for y0, y1 in ((H // 12, H // 4),)]
    d = np.min([np.sqrt(((a - f) ** 2).sum(axis=2)) for f in fondi], axis=0)
    return d > 34


def _colletto(c: Image.Image, inizio: int) -> int | None:
    """Dove comincia la maglietta grigia, al centro: si risale dal basso finché il colore resta spento. Così i capelli lunghi non ingannano."""
    W, H = c.size; s = np.median(np.asarray(c.convert("HSV").crop((round(W * .46), 0, round(W * .54), H)))[:, :, 1], axis=1)
    y = H - 1
    while y > 0 and np.median(s[max(0, y - 5):y + 1]) < 42:
        y -= 1
    return y if inizio + H * .4 < y < H * .97 else None


def inquadra(c: Image.Image) -> dict | None:
    """Cima della testa, centro e inizio delle spalle di un riquadro. None se non c'è una persona sola e intera."""
    m = _figura(c); H, W = m.shape
    centro = m[:, W // 4:W - W // 4]
    righe = centro.mean(axis=1) > .10
    inizio = next((y for y in range(H - 8) if righe[y:y + 8].all()), None)
    if inizio is None:
        return None
    larghe = [y for y in range(inizio + H // 5, H) if m[y].mean() > .72]
    spalle = larghe[0] if larghe else H
    collo = _colletto(c, inizio)
    alta = collo - inizio if collo else min(max(spalle - inizio, H * .5), H * .84)
    fascia = m[int(inizio + alta * .1):int(inizio + alta * .5)]
    xs = np.nonzero(fascia.mean(axis=0) > .5)[0]
    if len(xs) < W * .15:
        return None
    return {"cima": inizio, "spalle": int(inizio + alta), "centro": float((xs[0] + xs[-1]) / 2), "larghezza": int(xs[-1] - xs[0] + 1)}


def ritaglia_ritratto(c: Image.Image, lato: int) -> tuple[Image.Image, dict]:
    """Quadrato con la testa sempre alla stessa misura; quel che manca ai bordi si riempie con il colore del fondo."""
    q = inquadra(c); W, H = c.size
    if q is None:
        s = min(W, H); return c.crop(((W - s) // 2, 0, (W - s) // 2 + s, s)).resize((lato, lato), Image.LANCZOS), {"trovata": False, "spalle": .85, "centro": .5}
    alta = q["spalle"] - q["cima"]; s = alta * 1.2; x0, y0 = q["centro"] - s / 2, q["cima"] - alta * .09
    a = np.asarray(c.convert("RGB")); fondo = tuple(int(v) for v in np.median(a[H // 12:H // 4, W // 9:W // 6].reshape(-1, 3), axis=0))
    y0 = min(y0, H - s) if q["cima"] >= H - s + alta * .03 else max(0, min(y0, H - s))          # in basso non deve restare vuoto
    tela = Image.new("RGB", (round(s), round(s)), fondo); tela.paste(c.convert("RGB"), (-round(x0), -round(y0)))
    return tela.resize((lato, lato), Image.LANCZOS), {"trovata": True, "spalle": round(min(1.0, (q["spalle"] - y0) / s), 3), "centro": .5}


# ---- controlli ---------------------------------------------------------------------------------
def _viso(q: Image.Image) -> np.ndarray:
    n = q.width; a = np.asarray(q.convert("L").crop((round(n * .28), round(n * .12), round(n * .72), round(n * .78))).resize((44, 66), Image.BILINEAR)).astype(np.float32)
    return (a - a.mean()) / (a.std() + 1e-3)


def somiglianza(a: Image.Image, b: Image.Image) -> float:
    """Da 0 a 1: due visi quasi uguali pixel per pixel sono la stessa età ripetuta. Si prova anche qualche piccolo spostamento."""
    x, y = _viso(a), _viso(b); meglio = -1.0
    for dy in range(-4, 5, 2):
        for dx in range(-3, 4):
            p = x[max(0, dy):66 + min(0, dy), max(0, dx):44 + min(0, dx)]; q = y[max(0, -dy):66 + min(0, -dy), max(0, -dx):44 + min(0, -dx)]
            meglio = max(meglio, float((p * q).mean()))
    return round(meglio, 3)


def capelli_chiari(q: Image.Image) -> tuple[float, float]:
    """Luminosità e saturazione dei capelli, nella fascia appena sotto la cima della testa."""
    n = q.width; a = np.asarray(q.convert("HSV").crop((round(n * .42), round(n * .09), round(n * .58), round(n * .15)))).reshape(-1, 3).astype(np.float32)
    return round(float(np.median(a[:, 2])), 1), round(float(np.median(a[:, 1])), 1)


def luce_pelle(q: Image.Image) -> float:
    """Luminosità del viso tra occhi e bocca. Si guarda la parte più chiara, così barba e baffi non contano."""
    n = q.width; a = np.asarray(q.convert("L").crop((round(n * .35), round(n * .375), round(n * .65), round(n * .65))))
    return round(float(np.percentile(a, 70)), 1)


SOGLIA_UGUALI = .93


def difetti_ritratti(quadri: list[Image.Image], dati: list[dict], eta: list[int], carnagione: str = "") -> list[str]:
    out = [f"{e} anni: viso non trovato" for d, e in zip(dati, eta) if not d["trovata"]]
    for i in range(len(eta)):
        for j in range(i + 1, len(eta)):
            if abs(eta[i] - eta[j]) >= 8 and somiglianza(quadri[i], quadri[j]) > SOGLIA_UGUALI:
                out.append(f"{eta[i]} e {eta[j]} anni: stesso viso ripetuto")
    for q, e, d in zip(quadri, eta, dati):
        if e >= 65 and d["trovata"] and capelli_chiari(q)[0] < 95:
            out.append(f"{e} anni: capelli troppo scuri per l'età")
        if carnagione in CHIARA_OLTRE and d["trovata"] and luce_pelle(q) > CHIARA_OLTRE[carnagione]:
            out.append(f"{e} anni: pelle troppo chiara rispetto alla richiesta")
    return out


# ---- percorso completo -------------------------------------------------------------------------
def generate_portraits(req: RichiestaRitratti, fornitore=None, cartella: Path | None = None) -> RisultatoRitratti:
    t0 = time.time(); seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 200)
    stima, st = stima_neuroni_ritratti(req), REGISTRO.stato()
    if st["neuroni_rimasti"] < stima:
        raise QuotaEsaurita(f"Questi ritratti richiedono ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}).")
    if fornitore is None:
        from .providers import CloudflareWorkersAI
        fornitore = CloudflareWorkersAI()
    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_ritratti_{req.sesso}_{req.carnagione}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job; grezzi = out / "grezzi"; grezzi.mkdir(parents=True, exist_ok=True)
    cx, cy = GRIGLIE[len(req.eta)]; neuroni, log = 0.0, []

    def disegna(s: int, insisti: bool):
        nonlocal neuroni
        p = prompt_ritratti(req, insisti); g = fornitore.genera(p, LATO, LATO, s, None); neuroni += g.neuroni
        g.immagine.save(grezzi / f"tavola_{s}.jpg", quality=95)
        w, h = g.immagine.width // cx, g.immagine.height // cy
        coppie = [ritaglia_ritratto(g.immagine.crop((i % cx * w, i // cx * h, (i % cx + 1) * w, (i // cx + 1) * h)), req.lato) for i in range(len(req.eta))]
        quadri, dati = [c[0] for c in coppie], [c[1] for c in coppie]
        return p, g.immagine, quadri, dati, difetti_ritratti(quadri, dati, req.eta, req.carnagione), s
    scelta = disegna(seed, False)
    if scelta[4] and req.rifai:
        try:
            seconda = disegna(seed + 50, True)
            log.append("tavola rifatta: " + "; ".join(scelta[4]))
            if len(seconda[4]) < len(scelta[4]):
                scelta = seconda
        except Exception as e:                        # la prima è già pagata: si consegna comunque
            log.append(f"rifacimento non riuscito ({type(e).__name__})")
    prompt, tavola, quadri, dati, difetti, seme = scelta
    files: dict[str, FileAsset] = {}
    for q, e in zip(quadri, req.eta):
        files[f"eta_{e}"] = _salva(q, out / f"eta_{e}.png")
        files[f"eta_{e}_webp"] = _salva(q, out / f"eta_{e}.webp", quality=84, method=6); files[f"eta_{e}_webp"].tipo = "image/webp"
    foglio = Image.new("RGB", (req.lato * len(quadri), req.lato))
    for i, q in enumerate(quadri):
        foglio.paste(q, (i * req.lato, 0))
    files["foglio"] = _salva(foglio, out / "foglio.png"); files["anteprima"] = _salva(foglio, out / "anteprima.png")
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA, "tipo": "ritratti", "id": job,
        "creato": datetime.now().astimezone().isoformat(timespec="seconds"), "persona": req.model_dump(exclude={"seed", "rifai", "lato", "eta"}), "seed": seme, "lato": req.lato,
        "ritratti": [{"eta": e, "file": f"eta_{e}.png", "spalle": d["spalle"], "centro": d["centro"]} for e, d in zip(req.eta, dati)],
        "uso": "eta_N: quadrato con la testa sempre alla stessa misura. spalle: altezza (da 0 a 1) da cui disegnare sopra una maglia. Persona inventata.",
        "generazione": {"fornitore": getattr(fornitore, "nome", None), "prompt": prompt, "difetti": difetti, "neuroni": round(neuroni, 1), "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "ritratti.json"; jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/ritratti.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_portraits", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoRitratti(id=job, file=files, metadati=meta, quota=REGISTRO.stato())
