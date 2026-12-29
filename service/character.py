"""generate_character — dal testo a un foglio sprite di un personaggio vero (non geometrico).

Passi:
 1. descrizione → inglese visivo (piccolo modello di testo; ripiego a dizionario)
 2. immagine di RIFERIMENTO del personaggio intero (FLUX.2 klein 4B)
 3. per ogni angolazione: una riga di pose generata usando il riferimento come immagine 0
    (stesso volto, capelli, divisa), le viste destre sono specchiate da quelle sinistre
 4. scontorno, separazione dei fotogrammi, stessa scala e piedi sulla stessa linea
 5. foglio PNG + JSON, riferimento, ritratto, anteprima PNG e GIF, grezzi del modello, ricetta
"""
from __future__ import annotations

import base64
import io
import json
import math
import random
import re
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
from PIL import Image, ImageOps

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .config import CONFIG
from .imaging import fotogrammi_di_profilo, fotogrammi_frontali, fotogrammi_girati, fotogrammi_incoerenti, riga_guida, orienta_profilo, anteprima, componi_foglio, gif_animata, palette, pixel_art, ritaglia, scontorna, separa_fotogrammi, solo_figura
from .pose import impatto, larghezze_attese, manichino, orienta_sagoma, testa_diversa, viso_al_contrario, altezza_in_piedi, posa_sbagliata, arma_doppia, asta_nera, piega_indietro, fotogrammi_uguali, gambe_in_piu, ha_guida, ripete, salti, riga_manichini, stessa_misura
from .ritocchi import barba_mancante, numero_ritrovato, cancella_numero, altra_persona, capelli_diversi, colori_estranei, ombra_gamba_lontana, passo_frontale, separa_numero, stampa_numero
from .models import FileAsset, RichiestaPersonaggio, RisultatoPersonaggio
from .fedelta import completa
from .prompts import ANIMAZIONI, azione_per, con_spada, MOMENTI, CHIAVI, GUARDA_A_SINISTRA, PROFILI, SISTEMA_TRADUZIONE, calcio_non_americano, maglia_liscia, viste_richieste, vista_per, scegli_chiave, prompt_fotogramma, prompt_riferimento, prompt_riga, ripiego_traduzione, stile_testo
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_riferimento, costo_testo

RIF_W, RIF_H = 768, 1024          # immagine di riferimento (verticale, figura intera)
RIGA_H = 512                       # altezza di una riga di pose
FOTO_PER_CHIAMATA = 6              # oltre, la riga si divide in due chiamate
MAX_RIFACIMENTI = 4                # chiamate extra al massimo per personaggio (controllo qualità), per non bruciare la quota


RIFACIMENTI_ALTA = 2               # con le pose disegnate una per volta ne servono meno
COMBATTIMENTO = {"attacco", "attacco_arma", "magia", "colpito", "colpito_arma", "sconfitta", "sconfitta_arma"}


def _pose_singole(r) -> bool:
    """Qualità alta: vale solo se tutte le viste richieste hanno la sagoma guida e l'azione non è un ciclo."""
    a = azione_per(r.animazione, r.descrizione)
    return r.qualita == "alta" and not ripete(a) and all(ha_guida(a, v[0], r.fotogrammi) for v in viste_richieste(r.angolazioni, r.solo_vista) if v[2] is None)


def _slug(s: str, n: int = 32) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower())[:n].strip("-") or "personaggio"


def _carica_immagine(src: str) -> Image.Image:
    if src.startswith("data:image"):
        return Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))).convert("RGB")
    if src.startswith("http"):
        r = httpx.get(src, timeout=30, follow_redirects=True); r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    return Image.open(Path(src).expanduser()).convert("RGB")


def _carica_con_alfa(src: str) -> Image.Image:
    """Come _carica_immagine, ma conserva la trasparenza."""
    if src.startswith("data:image"):
        b = io.BytesIO(base64.b64decode(src.split(",", 1)[1]))
    elif src.startswith("http"):
        r = httpx.get(src, timeout=30, follow_redirects=True); r.raise_for_status(); b = io.BytesIO(r.content)
    else:
        b = Path(src).expanduser()
    im = Image.open(b)
    return im.convert("RGBA" if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info else "RGB")


def _su_fondo(img: Image.Image, colore: tuple[int, int, int]) -> Image.Image:
    bg = Image.new("RGB", img.size, colore)
    bg.paste(img, mask=img.getchannel("A") if img.mode == "RGBA" else None)
    return bg


LARGHE = {"attacco", "attacco_arma", "attacco_distanza", "magia"}         # braccia e armi tese: più spazio per figura, allo stesso costo (sotto il megapixel)


def _riga_w(n: int, anim: str = "") -> int:
    return max(512, min(1536, n * (384 if anim in LARGHE else 256))) // 16 * 16


def stima_neuroni(r: RichiestaPersonaggio) -> float:
    uniche = [v for v in viste_richieste(r.angolazioni, r.solo_vista) if v[2] is None]
    chiamate_riga = math.ceil(r.fotogrammi / FOTO_PER_CHIAMATA)
    per_riga = r.fotogrammi / chiamate_riga
    refs = [(375, 500)] + ([(500, 500)] if r.riferimento_stile else [])
    tot = costo_testo(len(SISTEMA_TRADUZIONE) + len(r.descrizione), 200)
    if not r.personaggio:
        tot += costo_klein4b(RIF_W, RIF_H, refs[1:])
    tot += len(uniche) * chiamate_riga * costo_klein4b(_riga_w(math.ceil(per_riga)), RIGA_H, refs)
    alta = _pose_singole(r)
    if alta:                                                   # una chiamata per posa, più i rifacimenti
        singola = costo_klein4b(512, RIGA_H, [(375, 500), (256, 512)])
        return round(tot - len(uniche) * chiamate_riga * costo_klein4b(_riga_w(math.ceil(per_riga)), RIGA_H, refs) + (len(uniche) * r.fotogrammi + RIFACIMENTI_ALTA) * singola, 1)
    guidate = sum(ha_guida(azione_per(r.animazione, r.descrizione), v[0], r.fotogrammi) for v in uniche)
    if guidate:
        tot += guidate * chiamate_riga * costo_riferimento(500, 500)  # le sagome guida come immagine in più
    elif any(v[0] == "retro" for v in uniche) and r.fotogrammi > 1:
        tot += chiamate_riga * costo_riferimento(500, 500)  # la riga frontale come guida delle pose
    # margine: un fotogramma rifatto (se il modello ne gira uno dalla parte sbagliata)
    if r.fotogrammi >= 3:
        tot += costo_klein4b(512, RIGA_H, [(375, 500), (256, 512)]) * (MAX_RIFACIMENTI if guidate and azione_per(r.animazione, r.descrizione) in COMBATTIMENTO else 2 if guidate else 1)  # margine per i fotogrammi rifatti
    return round(tot, 1)


def _salva(img: Image.Image, p: Path, **kw) -> FileAsset:
    img.save(p, **kw)
    return FileAsset(percorso=str(p), url=f"/output/{p.parent.name}/{p.name}", larghezza=img.width, altezza=img.height, byte=p.stat().st_size)


def generate_character(req: RichiestaPersonaggio, fornitore=None, cartella: Path | None = None) -> RisultatoPersonaggio:
    if fornitore is None:
        from .providers import CloudflareWorkersAI
        fornitore = CloudflareWorkersAI()
    t0 = time.time()
    anim = azione_per(req.animazione, req.descrizione)          # un attacco con la spada non ha le pose di un pugno
    viste = viste_richieste(req.angolazioni, req.solo_vista)
    gia_pronto = _carica_con_alfa(req.personaggio) if req.personaggio else None       # prima di spendere: un file sbagliato si scopre subito
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)

    # il lavoro si fa solo se la quota basta per TUTTO (niente fogli a metà)
    stima = stima_neuroni(req)
    st = REGISTRO.stato()
    if st["neuroni_rimasti"] < stima:
        raise QuotaEsaurita(f"Questo personaggio richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f} su {st['tetto']:.0f}. "
                            f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}) o chiedi meno angolazioni/fotogrammi.")

    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_{_slug(req.descrizione)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job
    grezzi = out / "grezzi"; grezzi.mkdir(parents=True, exist_ok=True)
    neuroni, log = 0.0, []

    # 1. descrizione in inglese visivo
    try:
        descr_en = fornitore.testo(SISTEMA_TRADUZIONE, req.descrizione, 200)
        descr_en = descr_en.splitlines()[0].strip().strip('"') if descr_en else ""
        if len(descr_en) < 8:
            raise ValueError("traduzione vuota")
        descr_en = completa(req.descrizione, calcio_non_americano(req.descrizione, descr_en), note=log)
        log.append("descrizione tradotta dal modello di testo")
    except QuotaEsaurita:
        raise
    except Exception as e:  # il modello di testo non è indispensabile
        descr_en = ripiego_traduzione(req.descrizione)
        log.append(f"traduzione di ripiego ({type(e).__name__})")

    # nelle pose composte il numero di maglia lo disegna il servizio; nelle altre (esultanza, salto…) le braccia coprono il busto e resta al modello
    descr_en = numero_ritrovato(req.descrizione, descr_en)
    descr_completa, numero, colore_numero = descr_en, None, None
    if anim in ("fermo", "camminata", "corsa", "tiro") or req.solo_vista == "lato":
        descr_en, numero, colore_numero = separa_numero(descr_en)
    liscia = maglia_liscia if numero else (lambda p: p)

    stile_ref = _carica_immagine(req.riferimento_stile) if req.riferimento_stile else None

    # 2. riferimento
    chiave = scegli_chiave(req.descrizione, descr_en)
    colore_chiave = CHIAVI[chiave][1]
    if gia_pronto is not None:
        p_rif, modello_rif = None, None
        if gia_pronto.getchannel("A").getextrema()[0] > 250:                  # disegno su fondo pieno
            gia_pronto, metodo_sc = scontorna(gia_pronto.convert("RGB"))
        else:
            metodo_sc = "personaggio già pronto"
        rif_rgba = gia_pronto
        log.append("personaggio già pronto: non ridisegnato")
    else:
        p_rif = liscia(prompt_riferimento(descr_en, req.stile, req.palette, chiave))
        if stile_ref is not None:
            p_rif = "Use the art style of image 0. " + p_rif
        g = fornitore.genera(p_rif, RIF_W, RIF_H, seed, [stile_ref] if stile_ref is not None else None)
        neuroni += g.neuroni
        g.immagine.save(grezzi / "riferimento.jpg", quality=92)
        rif_rgba, metodo_sc = scontorna(g.immagine, chiave=colore_chiave)
        modello_rif = g.modello
    rif_rgba = ritaglia(rif_rgba, 0.02)

    # 3. righe di pose
    def pulisci(fr):          # nelle azioni il modello aggiunge linee di movimento
        return [solo_figura(f) for f in fr] if anim in MOMENTI else fr

    righe_per_vista, metodi_sep, prompts_righe, direzioni, righe_grezze = {}, {}, {}, {}, {}
    rifacimenti, da_rivedere = {"n": 0}, {}
    spada = anim.endswith("_arma") and con_spada(req.descrizione)
    # il numero di un personaggio già pronto si nasconde al modello: lo ricopierebbe di lato, e nella vista specchiata si leggerebbe al contrario
    rif_modello = cancella_numero(rif_rgba, numero) if numero and gia_pronto is not None else rif_rgba
    refs_modello = [_su_fondo(rif_modello, colore_chiave)] + ([stile_ref] if stile_ref is not None else [])
    for nome, testo_vista, specchio in viste:
        if specchio:
            continue
        testo_vista = vista_per(testo_vista, anim)
        frames = []
        chiamate = math.ceil(req.fotogrammi / FOTO_PER_CHIAMATA)
        resto = req.fotogrammi
        singole = _pose_singole(req)
        if singole:
            for i in range(req.fotogrammi):
                m = riga_manichini(anim, nome, [i], req.fotogrammi, colore_chiave, 256, 512, spada)
                p = liscia(prompt_fotogramma(descr_en, req.stile, req.palette, testo_vista, anim, i, req.fotogrammi, chiave, True, nome.startswith("retro")))
                gr = fornitore.genera(p, 512, RIGA_H, seed + i, [refs_modello[0], m])
                neuroni += gr.neuroni; modello_righe = gr.modello; prompts_righe[f"{nome}_{i}"] = p
                gr.immagine.save(grezzi / f"posa_{nome}_{i}.jpg", quality=92)
                frames += pulisci([ritaglia(scontorna(gr.immagine, chiave=colore_chiave)[0])])
            guidata, metodi_sep[nome] = True, "una posa per disegno"
        for c in range(0 if singole else chiamate):
            n = math.ceil(resto / (chiamate - c)); resto -= n
            if req.fotogrammi == 1:
                n = 1
            refs_riga = list(refs_modello)
            guida_idx = manichini_idx = None
            guidata = ha_guida(anim, nome, req.fotogrammi)
            base = len(frames)
            if guidata:
                m = riga_manichini(anim, nome, list(range(base, base + n)), req.fotogrammi, colore_chiave, _riga_w(n, anim), RIGA_H, spada)
                m.save(grezzi / f"guida_{nome}_{c}.png")
                refs_riga.append(m); manichini_idx = len(refs_riga) - 1
            elif nome == "retro" and "fronte" in righe_per_vista and n > 1:
                guida = righe_per_vista["fronte"][base:base + n]
                if len(guida) == n:
                    refs_riga.append(riga_guida(guida, colore_chiave)); guida_idx = len(refs_riga) - 1
            p = prompt_riga(descr_en, req.stile, req.palette, testo_vista, anim, n, stile_ref is not None, chiave, guida_idx, manichini_idx, nome.startswith("retro"))
            p = liscia(p)
            if n == 1:
                p = p.replace(f"Show 1 frames of a", "Show a single full-body pose from a")
            gr = fornitore.genera(p, _riga_w(n, anim), RIGA_H, seed + c, refs_riga)
            neuroni += gr.neuroni; modello_righe = gr.modello
            righe_grezze[(nome, c)] = gr.immagine
            gr.immagine.save(grezzi / f"riga_{nome}_{c}.jpg", quality=92)
            riga_rgba, _ = scontorna(gr.immagine, chiave=colore_chiave)
            fs, metodo = separa_fotogrammi(riga_rgba, n)
            fs = pulisci(fs)
            frames += fs
            metodi_sep[nome] = metodo
            prompts_righe[nome] = p
        # in ginocchio la maglia sta dove di solito ci sono i pantaloni: lì il confronto dei colori per fasce non vale (soglia=999)
        # controllo dei fotogrammi: girati dalla parte sbagliata, vestiti di colore diverso dal riferimento,
        # pose strane. Se è sbagliata più di metà riga la rifaccio intera, poi rifaccio i singoli fotogrammi.
        # Il controllo non fa mai fallire il lavoro: senza quota o oltre il limite tiene quello che ha.
        if nome in PROFILI:
            sagome = [manichino(anim, nome, i, req.fotogrammi, 240) for i in range(req.fotogrammi)] if guidata and not ripete(anim) else None

            def rileva_dir(fr):
                return fotogrammi_frontali(fr, sagome) if sagome else fotogrammi_frontali(fr)
        else:
            def rileva_dir(fr):
                return sorted(set(fotogrammi_girati(fr)) | set(fotogrammi_di_profilo(fr, rif_rgba)))

        # di fronte e di spalle, con le sagome, basta un disegno buono: le altre pose si ricavano da quello (passo_frontale)
        ricavabile = guidata and ripete(anim) and nome in ("fronte", "retro") and req.fotogrammi % 2 == 0

        # azioni di lato: il verso lo decide la sagoma, prima di ogni altro controllo
        azione_di_lato = guidata and nome == "sinistra" and not ripete(anim)
        specchiati = 0

        def gira(fr):
            nonlocal specchiati
            if not azione_di_lato:
                return fr
            fr, g = orienta_sagoma(fr, anim, nome); specchiati += len(g)
            return fr
        frames = gira(frames)

        def difetti(fr):
            """Quanti controlli non passa ogni fotogramma."""
            liste = [rileva_dir(fr), fotogrammi_incoerenti(fr, rif_rgba, soglia=999 if anim.startswith("sconfitta") else 60, attese=larghezze_attese(anim, nome, req.fotogrammi) if guidata else None, controlla_forma=not anim.endswith("_arma"))]
            if guidata:
                armata = anim.endswith("_arma")
                liste += [[i for i, f in enumerate(fr) if gambe_in_piu(f, armata) and not (anim.startswith("sconfitta") and i >= len(fr) / 2)], fotogrammi_uguali(fr, anim, nome),
                          colori_estranei(fr, rif=rif_rgba if anim in COMBATTIMENTO else None), [i for i, f in enumerate(fr) if armata and (arma_doppia(f) or spada and asta_nera(f))]]
                if not ripete(anim) and anim != "esultanza":            # a braccia alzate in cima ci sono le mani
                    liste.append(testa_diversa(fr, rif_rgba, anim, nome))
                if azione_di_lato:
                    liste += [viso_al_contrario(fr, anim, nome), posa_sbagliata(fr, anim, nome)]
                if nome == "fronte" and not ricavabile:
                    liste.append(barba_mancante(fr, rif_rgba))
            return [sum(i in x for x in liste) for i in range(len(fr))]

        def anomali(fr):
            return [i for i, n in enumerate(difetti(fr)) if n]

        def rifai(prompt, w, s, refs, nome_file):
            nonlocal neuroni
            if rifacimenti["n"] >= (RIFACIMENTI_ALTA if singole else MAX_RIFACIMENTI):
                return None
            rifacimenti["n"] += 1
            try:
                g2 = fornitore.genera(prompt, w, RIGA_H, s, refs)
            except QuotaEsaurita:
                rifacimenti["n"] = MAX_RIFACIMENTI
                log.append("controllo qualità interrotto: quota gratuita finita")
                return None
            neuroni += g2.neuroni
            g2.immagine.save(grezzi / nome_file, quality=92)
            return scontorna(g2.immagine, chiave=colore_chiave)[0]

        info_rif, copie = {}, {}
        sbagliati = anomali(frames)
        if len(sbagliati) > (len(frames) - 1 if ricavabile else len(frames) / 2) and len(frames) == req.fotogrammi <= FOTO_PER_CHIAMATA and not (azione_di_lato and anim in COMBATTIMENTO):      # lì le pose rifatte una per volta riescono molto meglio
            r2 = rifai(prompts_righe[nome], _riga_w(len(frames), anim), seed + 50, refs_riga, f"riga_{nome}_rifatta.jpg")
            if r2 is not None:
                nuovi = gira(pulisci(separa_fotogrammi(r2, len(frames))[0]))
                if len(anomali(nuovi)) < len(sbagliati):
                    frames = nuovi; info_rif["riga"] = "rifatta"
                sbagliati = anomali(frames)
        buoni = [i for i in range(len(frames)) if i not in sbagliati]
        for i in ([] if ricavabile and buoni else sbagliati):
            if not buoni and not guidata:
                info_rif[str(i)] = "lasciato (nessun fotogramma buono come esempio)"; continue
            esempio = (riga_manichini(anim, nome, [i], len(frames), colore_chiave, 256, 512, spada) if guidata
                       else _su_fondo(frames[buoni[0]], colore_chiave))
            pf = liscia(prompt_fotogramma(descr_en, req.stile, req.palette, testo_vista, anim, i, len(frames), chiave, guidata, nome.startswith("retro")))
            r1 = rifai(pf, 512, seed + 100 + i, [refs_modello[0], esempio], f"rifatto_{nome}_{i}.jpg")
            if r1 is None and not buoni:
                info_rif[str(i)] = "lasciato (limite di rifacimenti o quota)"; continue
            nuovo = pulisci([ritaglia(r1)])[0] if r1 is not None else None
            if nuovo is not None:
                nuovo = gira(frames[:i] + [nuovo] + frames[i + 1:])[i]
            alte = [altezza_in_piedi(f, anim, nome, k, len(frames)) for k, f in [(i, nuovo)] + [(k, frames[k]) for k in buoni]] if nuovo is not None and guidata and anim in COMBATTIMENTO else None
            if nuovo is not None and not altra_persona(nuovo, [frames[k] for k in buoni], alte) and i not in anomali(frames[:i] + [nuovo] + frames[i + 1:]):
                frames[i] = nuovo; info_rif[str(i)] = "rigenerato"
                if azione_di_lato:
                    buoni.append(i)
            elif azione_di_lato and anim in COMBATTIMENTO:      # un'azione con pose ripetute sembra ferma: meglio il disegno con meno difetti, dichiarato
                if nuovo is not None and difetti(frames[:i] + [nuovo] + frames[i + 1:])[i] + altra_persona(nuovo, [frames[k] for k in buoni], alte) < difetti(frames)[i]:
                    frames[i] = nuovo
                info_rif[str(i)] = "incerto: tenuto il disegno con meno difetti"
            elif not buoni:
                info_rif[str(i)] = "lasciato (nessun fotogramma buono da copiare)"
            else:  # ancora sbagliato: copio la stessa fase del passo con l'altra gamba (a metà ciclo)
                j = (i + len(frames) // 2) % len(frames)
                if not ripete(anim):               # un'azione non ha una fase gemella: vale il momento più vicino
                    j = min(buoni, key=lambda b: abs(b - i))
                j = j if j in buoni else buoni[0]
                frames[i] = frames[j].copy(); copie[i] = j; info_rif[str(i)] = f"copiato dal fotogramma {j}"
        info_dir = {"fotogrammi_corretti": info_rif}
        da_rivedere[nome] = sorted(int(k) for k, v in info_rif.items() if v.startswith(("copiato", "lasciato", "incerto"))) if not ricavabile and not ripete(anim) else []
        if ricavabile:
            frames = [ritaglia(f) for f in frames]
            frames, passo = passo_frontale(frames, rif_rgba, anim, nome, set(anomali(frames)) | set(capelli_diversi(frames)))
            info_dir.update(passo)
        if azione_di_lato and anim in ("colpito", "colpito_arma"):
            frames, info_dir["gradi_all_indietro"] = piega_indietro([ritaglia(f) for f in frames])
        if guidata:
            frames = stessa_misura([ritaglia(f) for f in frames], anim, nome)
            if not ripete(anim):               # una posa copiata tiene la misura dell'originale
                frames = [frames[copie[i]].copy() if i in copie else f for i, f in enumerate(frames)]
        if azione_di_lato:
            info_dir["fotogrammi_specchiati"] = specchiati
        elif nome in GUARDA_A_SINISTRA:
            frames, d = orienta_profilo(frames)
            info_dir.update(d)
        if guidata and nome in ("sinistra", "fronte_sinistra", "retro_sinistra"):
            frames = [ombra_gamba_lontana(f, anim, nome, i, len(frames)) for i, f in enumerate(frames)]
        direzioni[nome] = info_dir
        righe_per_vista[nome] = frames
    for nome, _, specchio in viste:
        if specchio:
            righe_per_vista[nome] = [ImageOps.mirror(f) for f in righe_per_vista[specchio]]
    if numero:                      # dopo gli specchi, così il numero resta dritto
        righe_per_vista = {v: [stampa_numero(f, numero, v, colore_numero) for f in fr] for v, fr in righe_per_vista.items()}
        if gia_pronto is None:      # un personaggio già pronto ha già il suo numero
            rif_rgba = stampa_numero(rif_rgba, numero, "fronte", colore_numero)
    ordine = [v[0] for v in viste]
    righe = [righe_per_vista[n] for n in ordine]

    # 4. foglio
    cella = (req.cella, req.cella)
    foglio, info = componi_foglio(righe, cella)
    pixel = req.stile.strip().lower() == "pixel"
    if pixel:
        foglio = pixel_art(foglio, foglio.height, req.palette)
    pal = palette(rif_rgba, 8)
    fps = {"fermo": 4, "camminata": 8, "corsa": 12, "salto": 8, "attacco": 10, "tiro": 10, "esultanza": 8, "magia": 8, "colpito": 10, "sconfitta": 6}.get(req.animazione, 8)

    # 5. file
    files = {}
    files["sprite_sheet"] = _salva(foglio, out / "sprite_sheet.png")
    files["riferimento"] = _salva(rif_rgba, out / "riferimento.png")
    ritr = rif_rgba.crop((0, 0, rif_rgba.width, int(rif_rgba.height * 0.42)))
    files["ritratto"] = _salva(ritaglia(ritr, 0.03), out / "ritratto.png")
    files["anteprima"] = _salva(anteprima(rif_rgba, foglio, f"{NOME} {VERSIONE} · seed {seed}"), out / "anteprima.png")
    gif = gif_animata(foglio, cella, req.fotogrammi, len(righe), fps, scala=2 if req.cella <= 96 else 1)
    gif_p = out / "anteprima.gif"
    gif[0].save(gif_p, save_all=True, append_images=gif[1:], duration=int(1000 / fps), loop=0, disposal=2)
    files["anteprima_gif"] = FileAsset(percorso=str(gif_p), url=f"/output/{job}/anteprima.gif", larghezza=gif[0].width, altezza=gif[0].height, byte=gif_p.stat().st_size)

    st = REGISTRO.stato()
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": "personaggio", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "descrizione": req.descrizione, "descrizione_modello": descr_completa, "numero_di_maglia": numero,
        "stile": req.stile, "stile_prompt": stile_testo(req.stile), "palette_richiesta": req.palette, "palette": pal, "seed": seed,
        "riferimento_stile": bool(req.riferimento_stile), "personaggio_gia_pronto": gia_pronto is not None,
        "foglio": {"larghezza": foglio.width, "altezza": foglio.height, "cella": {"w": cella[0], "h": cella[1]}, "colonne": req.fotogrammi, "righe": len(righe),
                   "ancora": info["ancora"], "scala": info["scala"]},
        "animazione": {"nome": req.animazione, "variante": anim if anim != req.animazione else None, "fotogrammi": req.fotogrammi, "fps": fps, "ciclo": anim in ("fermo", "camminata", "corsa", "esultanza"), "salto": salti(anim, req.fotogrammi), "impatto": impatto(anim, req.fotogrammi),
                       "da_rivedere": {v: l for v, l in da_rivedere.items() if l}},
        "angolazioni": [{"nome": n, "riga": i, "specchiata_da": s} for i, (n, _, s) in enumerate(viste)],
        "fotogrammi": [{"angolazione": ordine[r], "indice": f, "x": f * cella[0], "y": r * cella[1], "w": cella[0], "h": cella[1]} for r in range(len(righe)) for f in range(len(righe[r]))],
        "generazione": {"fornitore": getattr(fornitore, "nome", "?"), "modello": modello_rif or modello_righe, "prompt_riferimento": p_rif, "prompt_righe": prompts_righe,
                        "scontorno": metodo_sc, "fondo": chiave, "controllo_direzione": direzioni, "separazione_fotogrammi": metodi_sep, "neuroni": round(neuroni, 1), "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "sprite_sheet.json"
    jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json_dati"] = FileAsset(percorso=str(jp), url=f"/output/{job}/sprite_sheet.json", larghezza=foglio.width, altezza=foglio.height, byte=jp.stat().st_size)
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_character", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoPersonaggio(id=job, metadati=meta, quota=st, **files)
