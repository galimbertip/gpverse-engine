"""generate_background: sfondi per giochi 2D.

- parallasse: livelli dal più lontano (opaco) al più vicino (trasparenti), ognuno ripetibile in orizzontale
  senza giunture, con il fattore di velocità consigliato;
- tile: texture quadrata ripetibile in tutte le direzioni (terreno di lato o pavimento dall'alto);
- scena: un'unica immagine di sfondo.
I livelli successivi ricevono il livello lontano come riferimento: stessa luce, stessi colori.
"""
from __future__ import annotations

import json
import math
import random
import re
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _carica_immagine, _salva, _slug
from .config import CONFIG
from .imaging import (altezza_figura, altezza_terreno, alza, anteprima_tile, componi_parallasse, gif_parallasse, palette, pixel_art, prato_pulito, pulisci_orli, rendi_ciclico, rendi_ripetibile, sovrapponi_lati, pali_ai_lati, specchia_sui_pali, togli_appesi, togli_cielo, togli_margini, togli_puntini,
                      ridimensiona_ciclico, scontorna)
from .models import FileAsset, RichiestaSfondo, RisultatoSfondo
from .prompts import (CHIAVI, FOLLA, RIFLETTORI_INTERI, SISTEMA_PIANI, _RIFLETTORI, SISTEMA_TRADUZIONE_SCENA, calcio_non_americano, chiave_sfondo, ora_giusta, prompt_livello, prompt_scena, pubblico_richiesto, prompt_tile,
                      ripiego_traduzione, ruoli_per_livelli, scena_per_livello, stile_sfondo)
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_testo

TILE_GEN = 512                     # una sola tessera 512×512: costa il minimo

CIELO_MAX = 0.12                   # oltre questa quota di cielo il livello vicino viene rifatto o ripulito
MEDIO_MIN = 0.25                   # sotto questa altezza (quota dell'immagine) il livello medio viene rifatto
VICINO_MAX = 0.33                  # sopra questa altezza gli oggetti in primo piano coprono la vista: viene rifatto


def _al16(x: int) -> int:
    return max(256, min(1536, x)) // 16 * 16


_CAMPO = re.compile(r"\b(soccer|calcio)\b", re.I)


def _sovrapposizione(w: int) -> int:
    return max(48, w // 8) // 16 * 16


def stima_neuroni_sfondo(r: RichiestaSfondo) -> float:
    tot = costo_testo(len(SISTEMA_TRADUZIONE_SCENA) + len(r.descrizione), 160)
    stile_in = [(500, 500)] if r.riferimento_stile else []
    if r.tipo == "tile":
        return round(tot + costo_klein4b(TILE_GEN, TILE_GEN, stile_in), 1)
    w, h = _al16(r.larghezza), _al16(r.altezza)
    if r.tipo == "scena":
        return round(tot + costo_klein4b(w, h, stile_in), 1)
    tot += costo_klein4b(w, h, stile_in)
    if r.livelli > 1:       # margine: un livello rifatto una volta
        tot += r.livelli * costo_klein4b(w, h, stile_in) + 2 * costo_testo(len(SISTEMA_PIANI["vicino"]) + 160, 60)
    return round(tot, 1)


def _traduci(fornitore, testo: str, log: list) -> str:
    try:
        t = fornitore.testo(SISTEMA_TRADUZIONE_SCENA, testo, 160)
        t = t.splitlines()[0].strip().strip('"') if t else ""
        if len(t) < 6:
            raise ValueError("traduzione vuota")
        log.append("descrizione tradotta dal modello di testo")
        return ora_giusta(testo, calcio_non_americano(testo, t))
    except QuotaEsaurita:
        raise
    except Exception as e:
        log.append(f"traduzione di ripiego ({type(e).__name__})")
        return ora_giusta(testo, ripiego_traduzione(testo))


def _piano(fornitore, ruolo: str, scena_en: str, log: list) -> str:
    """Cosa disegnare in un livello di quella scena; stringa vuota = testo generico."""
    if ruolo not in SISTEMA_PIANI:
        return ""
    try:
        t = " ".join(fornitore.testo(SISTEMA_PIANI[ruolo], scena_en, 60).split()).strip("\"' .")
        return t if 8 <= len(t) <= 220 else ""
    except Exception as e:
        log.append(f"livello {ruolo}: descrizione generica ({type(e).__name__})")
        return ""


def generate_background(req: RichiestaSfondo, fornitore=None, cartella: Path | None = None) -> RisultatoSfondo:
    if fornitore is None:
        from .providers import CloudflareWorkersAI
        fornitore = CloudflareWorkersAI()
    t0 = time.time()
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)
    stima = stima_neuroni_sfondo(req)
    st = REGISTRO.stato()
    if st["neuroni_rimasti"] < stima:
        raise QuotaEsaurita(f"Questo sfondo richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. "
                            f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}) o chiedi meno livelli.")

    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_{req.tipo}_{_slug(req.descrizione, 24)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job
    grezzi = out / "grezzi"; grezzi.mkdir(parents=True, exist_ok=True)
    neuroni, log, prompts = 0.0, [], {}
    scena_en = _traduci(fornitore, req.descrizione, log)
    stile_ref = _carica_immagine(req.riferimento_stile) if req.riferimento_stile else None
    refs_stile = [stile_ref] if stile_ref is not None else []
    pixel = req.stile.strip().lower() == "pixel"
    files: dict[str, FileAsset] = {}
    meta_extra: dict = {}

    if req.tipo == "tile":
        p = prompt_tile(scena_en, req.vista, req.stile, req.palette, stile_ref is not None)
        g = fornitore.genera(p, TILE_GEN, TILE_GEN, seed, refs_stile or None)
        neuroni += g.neuroni; prompts["texture"] = p
        g.immagine.save(grezzi / "texture.jpg", quality=92)
        o = _sovrapposizione(TILE_GEN)
        tex = rendi_ciclico(g.immagine, o, orizzontale=True, verticale=True).convert("RGB")
        tex = ridimensiona_ciclico(tex, req.lato, req.lato).convert("RGB")
        if pixel:
            tex = pixel_art(tex.convert("RGBA"), max(16, req.lato // 8), req.palette).convert("RGB")
        files["texture"] = _salva(tex, out / "texture.png")
        files["anteprima"] = _salva(anteprima_tile(tex), out / "anteprima.png")
        principale = tex
        meta_extra = {"texture": {"lato": tex.width, "ripetibile": "orizzontale e verticale", "vista": req.vista}}

    elif req.tipo == "scena":
        w, h = _al16(req.larghezza), _al16(req.altezza)
        p = prompt_scena(scena_en, req.stile, req.palette, stile_ref is not None)
        g = fornitore.genera(p, w, h, seed, refs_stile or None)
        neuroni += g.neuroni; prompts["scena"] = p
        img = g.immagine
        if pixel:
            img = pixel_art(img.convert("RGBA"), max(64, h // 4), req.palette).convert("RGB")
        files["scena"] = _salva(img, out / "scena.png")
        ant = img.copy(); ant.thumbnail((768, 768))
        files["anteprima"] = _salva(ant, out / "anteprima.png")
        principale = img
        meta_extra = {"scena": {"larghezza": img.width, "altezza": img.height}}

    else:  # parallasse
        w, h = _al16(req.larghezza), _al16(req.altezza)
        o = _sovrapposizione(w)
        chiave = chiave_sfondo(req.descrizione, scena_en)
        colore = CHIAVI[chiave][1]
        ruoli = ruoli_per_livelli(req.livelli)
        n = len(ruoli)
        fattori = [round(0.1 + 0.9 * i / max(1, n - 1), 2) if n > 1 else 0.3 for i in range(n)]
        livelli, info_liv = [], []
        lontano_ref = None

        def ritaglia_livello(im):
            r, met = scontorna(im, chiave=colore)
            return togli_appesi(pulisci_orli(r, im, colore) if met.startswith("chiave") else r), met
        for i, ruolo in enumerate(ruoli):
            scena_liv = scena_per_livello(scena_en, ruolo)
            cosa = _piano(fornitore, ruolo, scena_en, log)
            if ruolo == "medio" and pubblico_richiesto(req.descrizione):
                cosa = f"{cosa or 'tiered stands'}, {FOLLA}"      # i piani li decide il modello di testo, che perdeva il pubblico
            if ruolo == "medio" and _RIFLETTORI.search(req.descrizione):
                cosa = f"{cosa or 'tiered stands'}{RIFLETTORI_INTERI}"
            p = prompt_livello(scena_liv, ruolo, req.stile, req.palette, chiave, stile_ref is not None, cosa)
            # i livelli da ritagliare non ricevono il lontano come riferimento: il modello ne ricopia cielo e colline
            refs = refs_stile
            g = fornitore.genera(p, w, h, seed + i, refs or None)
            neuroni += g.neuroni; prompts[f"livello_{i}"] = p
            g.immagine.save(grezzi / f"livello_{i}_{ruolo}.jpg", quality=92)
            if ruolo == "lontano":
                lontano_ref = g.immagine
                liv = g.immagine.convert("RGBA")
                metodo = "opaco"
            else:
                liv, metodo = ritaglia_livello(g.immagine)
            info_cielo, info_alt = None, None
            if ruolo == "medio":
                alt = altezza_figura(liv) / h
                info_alt = {"altezza": round(alt, 2), "rifatto": False}
                if alt < MEDIO_MIN:                 # spalti o palazzi minuscoli: il primo piano li coprirebbe
                    try:
                        g2 = fornitore.genera(p, w, h, seed + 60, refs or None)
                        neuroni += g2.neuroni
                        g2.immagine.save(grezzi / f"livello_{i}_{ruolo}_rifatto.jpg", quality=92)
                        liv2, met2 = ritaglia_livello(g2.immagine)
                        alt2 = altezza_figura(liv2) / h
                        if alt < alt2 < 0.95:
                            liv, metodo = liv2, met2
                            info_alt.update(rifatto=True, altezza_dopo=round(alt2, 2))
                    except Exception as e:
                        log.append(f"livello medio non rifatto ({type(e).__name__})")
            if ruolo == "vicino":
                pulito, quota = togli_cielo(liv, lontano_ref)
                info_cielo = {"cielo_trovato": round(quota, 3), "rifatto": False}
                alt = altezza_figura(pulito, 90) / h
                info_alt = {"altezza": round(alt, 2), "rifatto": False}
                if quota > CIELO_MAX or alt > VICINO_MAX:
                    try:
                        g2 = fornitore.genera(p, w, h, seed + 70, refs or None)
                        neuroni += g2.neuroni
                        g2.immagine.save(grezzi / f"livello_{i}_{ruolo}_rifatto.jpg", quality=92)
                        liv2, met2 = ritaglia_livello(g2.immagine)
                        pul2, quota2 = togli_cielo(liv2, lontano_ref)
                        alt2 = altezza_figura(pul2, 90) / h
                        # difetti rimasti (cielo, altezza): tengo il secondo solo se è davvero meglio del primo
                        if (max(0, quota2 - CIELO_MAX) + max(0, alt2 - VICINO_MAX) < max(0, quota - CIELO_MAX) + max(0, alt - VICINO_MAX)) and alt2 > 0.03:
                            pulito, quota, metodo, liv = pul2, quota2, met2, liv2
                            info_cielo.update(rifatto=True, cielo_dopo=round(quota2, 3))
                            info_alt.update(rifatto=True, altezza_dopo=round(alt2, 2))
                    except Exception as e:      # quota finita o errore: tengo il primo, ripulito
                        log.append(f"livello vicino non rifatto ({type(e).__name__})")
                if quota > CIELO_MAX:
                    liv = pulito
                    info_cielo["cielo_tolto"] = True
            margini = sovrapposti = 0
            if ruolo == "medio":
                liv = togli_puntini(liv)
                pali = pali_ai_lati(liv)            # due riflettori ai lati, affiancati o sovrapposti, diventerebbero una coppia
                if not pali:
                    liv, sovrapposti = sovrapponi_lati(liv)
                if not pali and not sovrapposti:
                    liv, margini = togli_margini(liv)
            # punto di ripetizione scelto dove inizio e fine si somigliano: niente sovrapposizioni "fantasma"
            if ruolo == "medio" and pali:
                liv, ripetizione = specchia_sui_pali(liv, pali), "specchiato sui pali ai lati"
            elif sovrapposti:
                ripetizione = f"lati sovrapposti di {sovrapposti} pixel"
            else:
                liv, ripetizione = rendi_ripetibile(liv, o * 2, proteggi_alti=ruolo == "medio")
            if ruolo == "vicino" and _CAMPO.search(f"{req.descrizione} {scena_en}"):
                liv = prato_pulito(liv)
            if pixel:
                liv = pixel_art(liv, max(64, h // 4), req.palette)
            livelli.append(liv)
            info_liv.append({"indice": i, "ruolo": ruolo, "file": f"livello_{i}_{ruolo}.png", "larghezza_ciclo": liv.width, "altezza": liv.height,
                             "fattore_parallasse": fattori[i], "trasparente": ruolo != "lontano", "scontorno": metodo,
                             "ripetizione": ripetizione, **({"margini_tolti": margini} if margini else {}), **({"controllo_cielo": info_cielo} if info_cielo else {}),
                             **({"controllo_altezza": info_alt} if info_alt else {})})
        if ruoli[-1] == "vicino":       # i livelli di mezzo poggiano sul bordo del terreno in primo piano, non dietro
            suolo = min(altezza_terreno(livelli[-1]), round(h * 0.3))
            for i, ruolo in enumerate(ruoli):
                if ruolo in ("medio", "lontano_medio"):
                    livelli[i], info_liv[i]["alzato_di"] = alza(livelli[i], round(suolo * 0.9))
        for i, (liv, x) in enumerate(zip(livelli, info_liv)):
            files[f"livello_{i}"] = _salva(liv, out / x["file"])
        vista = componi_parallasse(livelli, fattori, 0, livelli[0].width)
        ant = vista.copy(); ant.thumbnail((1024, 1024))
        files["anteprima"] = _salva(ant, out / "anteprima.png")
        gif = gif_parallasse(livelli, fattori)
        gp = out / "anteprima.gif"
        gif[0].save(gp, save_all=True, append_images=gif[1:], duration=60, loop=0)
        files["anteprima_gif"] = FileAsset(percorso=str(gp), url=f"/output/{job}/anteprima.gif", larghezza=gif[0].width, altezza=gif[0].height, byte=gp.stat().st_size, tipo="image/gif")
        principale = vista
        meta_extra = {"parallasse": {"livelli": info_liv, "fondo_scontornato": chiave,
                                     "uso": "Disegna i livelli dal primo all'ultimo; sposta ognuno di (spostamento della camera × fattore_parallasse) "
                                            "e ripetilo ogni larghezza_ciclo pixel. Il livello 0 è opaco, gli altri trasparenti."}}

    st = REGISTRO.stato()
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": f"sfondo_{req.tipo}", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "descrizione": req.descrizione, "descrizione_modello": scena_en, "stile": req.stile, "stile_prompt": stile_sfondo(req.stile),
        "palette_richiesta": req.palette, "palette": palette(principale.convert("RGBA"), 8), "seed": seed, "riferimento_stile": bool(req.riferimento_stile),
        **meta_extra,
        "generazione": {"fornitore": getattr(fornitore, "nome", "?"), "prompt": prompts, "neuroni": round(neuroni, 1),
                        "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "sfondo.json"
    jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/sfondo.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_background", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoSfondo(id=job, file=files, metadati=meta, quota=st)
