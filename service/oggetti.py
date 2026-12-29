"""generate_object: un oggetto di gioco (pallone, porta, accessori) da una descrizione, con sfondo trasparente.

L'immagine viene dal modello; ritaglio, misura, ancora, foglio di rotazione e controlli li fa il servizio senza spendere neuroni.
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
from .character import _carica_immagine, _salva, _slug
from .config import CONFIG
from .imaging import (anteprima_oggetti, difetti_oggetto, gif_oggetto, palette, pixel_art, pulisci_orli, rifinisci_oggetto, ritaglia, ruota_oggetto, scala_a, scontorna)
from .models import FileAsset, RichiestaOggetto, RisultatoOggetto
from .prompts import (CHIAVI, SISTEMA_TRADUZIONE_OGGETTO, calcio_non_americano, chiave_oggetto, dettagli_oggetto, formato_oggetto, prompt_oggetto, ripiego_traduzione_oggetto, togli_usura,
                      stile_oggetto)
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_testo

MISURE = {"quadrato": (512, 512), "largo": (1024, 512), "alto": (512, 1024)}
FPS_ROTAZIONE = 12


def stima_neuroni_oggetto(r: RichiestaOggetto) -> float:
    w, h = MISURE[formato_oggetto(r.formato, r.descrizione)]
    uno = costo_klein4b(w, h, [(500, 500)] if r.riferimento_stile else [])
    # margine: una versione rifatta
    return round(costo_testo(len(SISTEMA_TRADUZIONE_OGGETTO) + len(r.descrizione), 120) + (r.varianti + 1) * uno, 1)


def _traduci(fornitore, testo: str, log: list) -> str:
    try:
        t = fornitore.testo(SISTEMA_TRADUZIONE_OGGETTO, testo, 120)
        t = t.splitlines()[0].strip().strip('"').rstrip(".") if t else ""
        if len(t) < 4:
            raise ValueError("traduzione vuota")
        log.append("descrizione tradotta dal modello di testo")
        return togli_usura(testo, calcio_non_americano(testo, t))
    except QuotaEsaurita:
        raise
    except Exception as e:
        log.append(f"traduzione di ripiego ({type(e).__name__})")
        return ripiego_traduzione_oggetto(testo)


def _ancora(img: Image.Image) -> dict:
    """Punto d'appoggio: il centro di ciò che tocca terra (ultimo 3% in basso), in pixel e in frazione."""
    a = np.asarray(img.convert("RGBA"))[..., 3] > 128
    righe = np.flatnonzero(a.any(1))
    if not len(righe):
        return {"x": img.width // 2, "y": img.height, "x_rel": 0.5, "y_rel": 1.0}
    y = int(righe[-1]) + 1
    col = np.flatnonzero(a[max(0, y - max(2, round(a.shape[0] * 0.03))):y].any(0))
    x = (int(col[0]) + int(col[-1]) + 1) / 2
    return {"x": round(x), "y": y, "x_rel": round(x / img.width, 3), "y_rel": round(y / img.height, 3)}


def generate_object(req: RichiestaOggetto, fornitore=None, cartella: Path | None = None) -> RisultatoOggetto:
    if fornitore is None:
        from .providers import CloudflareWorkersAI
        fornitore = CloudflareWorkersAI()
    t0 = time.time()
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)
    stima = stima_neuroni_oggetto(req)
    st = REGISTRO.stato()
    if st["neuroni_rimasti"] < stima:
        raise QuotaEsaurita(f"Questo oggetto richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. "
                            f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}) o chiedi meno varianti.")

    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_oggetto_{_slug(req.descrizione, 24)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job
    grezzi = out / "grezzi"; grezzi.mkdir(parents=True, exist_ok=True)
    neuroni, log = 0.0, []
    descr_en = _traduci(fornitore, req.descrizione, log)
    stile_ref = _carica_immagine(req.riferimento_stile) if req.riferimento_stile else None
    refs = [stile_ref] if stile_ref is not None else None
    formato = formato_oggetto(req.formato, req.descrizione)
    w, h = MISURE[formato]
    chiave = chiave_oggetto(req.descrizione, descr_en)
    colore = CHIAVI[chiave][1]
    pixel = req.stile.strip().lower() == "pixel"
    p = prompt_oggetto(descr_en, req.vista, req.stile, req.palette, chiave, stile_ref is not None, req.rotazione > 1, dettagli_oggetto(req.descrizione, descr_en))

    def genera(s: int, nome: str):
        nonlocal neuroni
        g = fornitore.genera(p, w, h, s, refs)
        neuroni += g.neuroni
        g.immagine.save(grezzi / f"{nome}.jpg", quality=92)
        rgba, metodo = scontorna(g.immagine, chiave=colore)
        giusto = metodo.startswith(("chiave", "ai"))
        if metodo.startswith("chiave"):
            rgba, tondo = rifinisci_oggetto(pulisci_orli(rgba, g.immagine, colore), g.immagine, colore)
            metodo += ", cerchio esatto" if tondo else ""
        return rgba, metodo, difetti_oggetto(rgba, giusto)

    files: dict[str, FileAsset] = {}
    versioni, sprite, foglio1, gif = [], [], None, None
    rifatto = False
    for v in range(req.varianti):
        suff = "" if v == 0 else f"_{v + 1}"
        try:
            rgba, metodo, difetti = genera(seed + v, f"oggetto{suff}")
        except QuotaEsaurita:
            if v == 0:
                raise
            log.append(f"quota finita: consegnate {v} varianti su {req.varianti}")
            break
        info = {"indice": v + 1, "seed": seed + v, "rifatto": False}
        if difetti and not rifatto:                 # un solo rifacimento per richiesta, per non bruciare la quota
            rifatto = True
            try:
                nuovo = genera(seed + 50 + v, f"oggetto{suff}_rifatto")
                if len(nuovo[2]) < len(difetti):
                    info.update(rifatto=True, seed=seed + 50 + v, difetti_prima=difetti)
                    rgba, metodo, difetti = nuovo
            except Exception as e:
                log.append(f"oggetto{suff} non rifatto ({type(e).__name__})")
        if "oggetto assente" in difetti:
            log.append(f"variante {v + 1}: il modello non ha disegnato l'oggetto")
            if v == req.varianti - 1 and not sprite:
                raise RuntimeError("Il modello non ha disegnato l'oggetto: riprova con un altro seed o una descrizione più semplice.")
            continue
        intero = ritaglia(rgba)
        files[f"oggetto{suff}"] = _salva(intero, out / f"oggetto{suff}.png")
        px = max(16, req.lato // 4)
        if pixel:                                   # vera pixel art: griglia bassa, poi ingrandita a pixel interi
            k = px / max(intero.size)
            piccolo = pixel_art(intero, max(1, round(intero.height * k)), req.palette)
            sp = piccolo.resize((piccolo.width * (req.lato // px), piccolo.height * (req.lato // px)), Image.NEAREST)
        else:
            sp = scala_a(intero, req.lato)
        sprite.append(sp)
        files[f"sprite{suff}"] = _salva(sp, out / f"sprite{suff}.png")
        info.update(sprite=f"sprite{suff}.png", larghezza=sp.width, altezza=sp.height, ancora=_ancora(sp), centro={"x": sp.width // 2, "y": sp.height // 2},
                    scontorno=metodo, difetti=difetti)
        if req.rotazione > 1:
            if pixel:
                fot = [pixel_art(f, px, req.palette).resize((px * (req.lato // px),) * 2, Image.NEAREST) for f in ruota_oggetto(intero, req.rotazione, px * 4)]
            else:
                fot = ruota_oggetto(intero, req.rotazione, req.lato)
            c = fot[0].width
            foglio = Image.new("RGBA", (c * len(fot), c))
            for i, f in enumerate(fot):
                foglio.paste(f, (i * c, 0))
            files[f"foglio{suff}"] = _salva(foglio, out / f"foglio{suff}.png")
            info["foglio"] = {"file": f"foglio{suff}.png", "cella": c, "fotogrammi": len(fot), "fps": FPS_ROTAZIONE, "verso": "orario (rotola verso destra); al contrario per andare a sinistra",
                              "ancora": {"x": c // 2, "y": c // 2}, "tondo": abs(intero.width - intero.height) <= 0.06 * max(intero.size)}
            if foglio1 is None:
                foglio1, gif = foglio, gif_oggetto(fot)
        versioni.append(info)
    if not sprite:
        raise RuntimeError("Il modello non ha disegnato l'oggetto: riprova con un altro seed o una descrizione più semplice.")

    files["anteprima"] = _salva(anteprima_oggetti(sprite, foglio1), out / "anteprima.png")
    if gif:
        gp = out / "anteprima.gif"
        gif[0].save(gp, save_all=True, append_images=gif[1:], duration=round(1000 / FPS_ROTAZIONE), loop=0)
        files["anteprima_gif"] = FileAsset(percorso=str(gp), url=f"/output/{job}/anteprima.gif", larghezza=gif[0].width, altezza=gif[0].height, byte=gp.stat().st_size, tipo="image/gif")

    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": "oggetto", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "descrizione": req.descrizione, "descrizione_modello": descr_en, "stile": req.stile, "stile_prompt": stile_oggetto(req.stile),
        "vista": req.vista, "formato": formato, "palette_richiesta": req.palette, "palette": palette(sprite[0], 8), "seed": seed,
        "riferimento_stile": bool(req.riferimento_stile), "versioni": versioni,
        "uso": "Appoggia lo sprite a terra facendo coincidere `ancora` con il punto del suolo. Per un oggetto che rotola usa il foglio, centrato su `foglio.ancora`.",
        "generazione": {"fornitore": getattr(fornitore, "nome", "?"), "prompt": p, "fondo_scontornato": chiave, "neuroni": round(neuroni, 1),
                        "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "oggetto.json"
    jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/oggetto.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_object", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoOggetto(id=job, file=files, metadati=meta, quota=REGISTRO.stato())
