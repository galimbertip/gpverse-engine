"""generate_creature: un animale a quattro zampe (cane, lupo, cavallo, gatto…) come foglio sprite animato.

 1. riferimento dell'animale fermo, di profilo verso sinistra; da qui si misurano zampe e corpo
 2. per ogni vista, le pose in griglia: il modello copia le sagome guida (pose_animali) con quelle proporzioni
 3. senza spendere neuroni: scontorno, verso giusto, stessa grandezza, busto fermo al centro, salti sollevati da terra,
    destra specchiata dalla sinistra, seconda metà del trotto frontale specchiata, animale fermo che respira
"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image, ImageOps

from . import FIRMA, FIRMA_CODIFICATA, NOME, VERSIONE
from .character import _carica_immagine, _salva, _slug, _su_fondo
from .ali import ha_squame, scegli_ali, togli_ali
from .bozza_animale import bozza, fedelta, smonta
from .config import CONFIG
from .imaging import _tieni_figura_principale, anteprima, componi_foglio, gif_animata, palette, pixel_art, ritaglia, scontorna
from .models import FileAsset, RichiestaCreatura, RisultatoCreatura
from .pose_animali import (allinea, andatura, disponi, fotogrammi_fermi, griglia, guarda_a_destra, manichino, misura_corpo, respiro, somiglianza, troppe_zampe, zampe_da_fermo)
from .prompts import (CHIAVI, SISTEMA_TRADUZIONE_CREATURA, prompt_creatura_pose, prompt_creatura_riferimento, ripiego_traduzione_creatura, scegli_chiave, stile_oggetto)
from .quota import REGISTRO, QuotaEsaurita, costo_klein4b, costo_testo
from .ritocchi import colori_estranei

RIF_W, RIF_H = 1024, 768
CELLA = 512
MAX_RIFACIMENTI = 3
FPS = {"fermo": 5, "camminata": 7, "corsa": 11, "volo": 8}
VISTE_CREATURA = {2: [("sinistra", None), ("destra", "sinistra")], 4: [("fronte", None), ("sinistra", None), ("destra", "sinistra"), ("retro", None)]}
BOZZA_FEDELE = 0.94       # dalla pancia in su la bozza deve coincidere con il riferimento: 0,97-1,00 se smontata bene, 0,91 nel lupo senza coda del 26/12
SOMIGLIANZA_MINIMA = {True: 0.72, False: 0.38}     # con la bozza (è l'animale stesso) e con il manichino: sotto, la posa disegnata non ha niente a che fare con quella chiesta


def _da_disegnare(animazione: str, vista: str, n: int) -> list[int]:
    if animazione == "fermo":
        return [0]
    return list(range(n // 2)) if vista in ("fronte", "retro") else list(range(n))      # l'altra metà si ottiene con lo specchio


def _gruppi(indici: list[int]) -> list[list[int]]:
    return [indici[i:i + 4] for i in range(0, len(indici), 4)]


def stima_neuroni_creatura(r: RichiestaCreatura) -> float:
    stile = [(500, 500)] if r.riferimento_stile else []
    tot = costo_testo(len(SISTEMA_TRADUZIONE_CREATURA) + len(r.descrizione), 150) + costo_klein4b(RIF_W, RIF_H, stile)
    for v, specchio in VISTE_CREATURA[r.angolazioni]:
        if specchio or (r.animazione == "fermo" and v == "sinistra" and not r.ali):
            continue
        for g in _gruppi(_da_disegnare(r.animazione, v, r.fotogrammi)):
            c, h = griglia(len(g))
            tot += costo_klein4b(c * CELLA, h * CELLA, [(500, 375), (500, 500)] + stile)
    if r.ali:
        tot += costo_klein4b(RIF_W, RIF_H, stile)                              # margine: riferimento da rifare
    if r.animazione != "fermo":
        tot += 2 * costo_klein4b(CELLA, CELLA, [(500, 375), (500, 500)])      # margine: due pose rifatte
    return round(tot, 1)


def _traduci(fornitore, testo: str, log: list) -> str:
    try:
        t = fornitore.testo(SISTEMA_TRADUZIONE_CREATURA, testo, 150)
        t = t.splitlines()[0].strip().strip('"').rstrip(".") if t else ""
        if len(t) < 3:
            raise ValueError("traduzione vuota")
        log.append("descrizione tradotta dal modello di testo")
        return t
    except QuotaEsaurita:
        raise
    except Exception as e:
        log.append(f"traduzione di ripiego ({type(e).__name__})")
        return ripiego_traduzione_creatura(testo)


def separa_griglia(rgba: Image.Image, n: int) -> list[Image.Image]:
    """Le figure di una griglia, tagliate dove c'è meno disegno vicino alla metà."""
    col, rig = griglia(n)
    a = np.asarray(rgba.getchannel("A")) > 40

    def tagli(prof: np.ndarray, k: int) -> list[int]:
        """Il punto più vuoto nella fascia centrale; a parità, quello più vicino alla metà."""
        if k == 1:
            return [0, len(prof)]
        m, r = len(prof) // 2, len(prof) // 7
        return [0, m - r + int(np.argmin(prof[m - r:m + r] + np.abs(np.arange(-r, r)) * 1e-3)), len(prof)]
    ys = tagli(a.sum(1), rig)
    out = []
    for r in range(rig):
        fascia = rgba.crop((0, ys[r], rgba.width, ys[r + 1]))
        xs = tagli(a[ys[r]:ys[r + 1]].sum(0), col)
        out += [ritaglia(_tieni_figura_principale(fascia.crop((xs[c], 0, xs[c + 1], fascia.height)))) for c in range(col)]
    return out[:n]


def _colore_medio(f: Image.Image) -> np.ndarray:
    a = np.asarray(f.convert("RGBA")); m = a[..., 3] > 150
    return a[..., :3][m].mean(0) if m.any() else np.zeros(3)


def _famiglie(f: Image.Image) -> np.ndarray:
    """Quota di figura per famiglia di colore: 12 tinte, poi bianco, grigio, nero. Per nome e non per vicinanza: marrone e rosso non si confondono."""
    f = f.convert("RGBA"); f.thumbnail((256, 256))
    m = np.asarray(f)[..., 3] > 200
    h, s, v = (x[m].astype(int) for x in np.moveaxis(np.asarray(f.convert("RGB").convert("HSV")), -1, 0))
    fam = np.where(v < 60, 14, np.where(s < 50, np.where(v > 185, 12, 13), (h + 11) % 256 * 12 // 256))
    return np.bincount(fam, minlength=15) / max(1, len(fam))


def colore_perso(f: Image.Image, rif: Image.Image) -> bool:
    """Un colore importante del riferimento (il muso bianco, una macchia) è quasi sparito dalla posa. Una tinta appena spostata non conta."""
    a, b = _famiglie(rif), _famiglie(f)
    for k in range(13):                              # grigio e nero sono ombre e contorni
        vicine = b[k] if k == 12 else b[(k - 1) % 12] + b[k] + b[(k + 1) % 12]
        if a[k] > .03 and vicine < a[k] * .4:
            return True
    return False


def colore_nuovo(f: Image.Image, rif: Image.Image) -> bool:
    """La posa ha una tinta che nel riferimento non c'è. Una sfumatura del pelo un po' diversa non è una macchia."""
    a, b = _famiglie(rif)[:12], _famiglie(f)[:12]
    return any(b[k] > .006 and a[k - 1] + a[k] + a[(k + 1) % 12] < b[k] * .2 for k in range(12))


def intona(f: Image.Image, rif: Image.Image) -> Image.Image:
    """Riporta il pelo alla tinta esatta del riferimento: nelle griglie il modello la spegne un po'. Tocca solo i pixel del colore del pelo."""
    def pelo(im):
        a = np.asarray(im.convert("RGBA")).astype(np.float32); p = a[..., :3]
        ok = (a[..., 3] > 200) & (p.max(-1) > 70) & (p.max(-1) - p.min(-1) > 40)
        if ok.sum() < 200:
            return None
        q = p[ok]; h = np.asarray(Image.fromarray(q[None].astype(np.uint8)).convert("HSV"))[0, :, 0].astype(int)
        conta = np.bincount(h, minlength=256); c = int(np.convolve(np.r_[conta[-6:], conta, conta[:6]], np.ones(13), "valid").argmax())
        vicini = np.abs((h - c + 128) % 256 - 128) <= 8
        return np.median(q[vicini], axis=0)
    da, a_ = pelo(f), pelo(rif)
    if da is None or a_ is None or np.abs(da - a_).max() < 4 or np.abs(da - a_).max() > 70:
        return f
    x = np.array(f.convert("RGBA")); p = x[..., :3].astype(np.float32)
    croma = p / np.maximum(1, p.sum(-1, keepdims=True))
    d = np.abs(croma - da / da.sum()).max(-1)
    peso = np.clip((.16 - d) / .08, 0, 1)[..., None]                 # collare, muso e contorni restano come sono
    x[..., :3] = np.clip(p * (1 + peso * (np.clip(a_ / np.maximum(1, da), .75, 1.33) - 1)), 0, 255).astype(np.uint8)
    return Image.fromarray(x)


def schiena_occupata(p) -> bool:
    """Il modello ha disegnato le ali lo stesso: sopra al busto c'è molto più di una schiena."""
    a = np.asarray(p.corpo.getchannel("A")) > 100
    z = a[:, int(p.spalla[0] + .25 * (p.anca[0] - p.spalla[0])):int(p.anca[0])]
    spesso = z.sum(0)
    return bool(np.percentile(spesso, 75) > .95 * (p.anca[0] - p.spalla[0]))


def _colore_corpo(p) -> tuple[int, int, int]:
    """Colore del fianco, tra spalla e anca."""
    x0, x1 = int(p.spalla[0]), int(p.anca[0]); y = int((p.dorso + p.spalla[1]) / 2); h = max(4, int((p.spalla[1] - p.dorso) * .35))
    a = np.asarray(p.corpo)[max(0, y - h):y + h, x0:x1]; a = a[..., :3][a[..., 3] > 200]
    return tuple(int(v) for v in np.median(a, axis=0)) if len(a) else (150, 110, 70)


def _colore_pelo(rif: Image.Image) -> tuple[int, int, int]:
    W, H = rif.size
    a = np.asarray(rif.crop((int(W * .4), 0, int(W * .65), int(H * .6)))); a = a[..., :3][a[..., 3] > 200]
    return tuple(int(v) for v in np.median(a, axis=0)) if len(a) else (150, 110, 70)


def _vuota(f: Image.Image, area_cella: float) -> bool:
    return (np.asarray(f.getchannel("A")) > 100).sum() < area_cella * .025


def difetti_pose(frames: list[Image.Image], guide: list[Image.Image], basi: list[Image.Image], vista: str, area_cella: float = CELLA * CELLA, ferme: list[int] = (), con_bozza: bool = False) -> dict[int, list[str]]:
    d: dict[int, list[str]] = {}
    fermi, estranei = fotogrammi_fermi(frames, guide), colori_estranei(frames)
    for i, (f, g, rif) in enumerate(zip(frames, guide, basi)):
        x = []
        if _vuota(f, area_cella):
            x.append("figura assente")
        else:
            if vista == "sinistra" and troppe_zampe(f) and not troppe_zampe(g):
                x.append("troppe zampe")
            if somiglianza(f, g) < SOMIGLIANZA_MINIMA[con_bozza]:
                x.append("posa diversa dalla guida")
            if vista == "sinistra" and np.abs(_colore_medio(f) - _colore_medio(rif)).max() > 45:
                x.append("colori diversi dal riferimento")
            elif vista == "sinistra" and colore_perso(f, rif):
                x.append("manca un colore del riferimento")
            if i in ferme:
                x.append("zampe rimaste come da fermo")
            if i in fermi:
                x.append("posa uguale a un'altra")
            if i in estranei and colore_nuovo(f, rif):
                x.append("macchia di colore estraneo")
        if x:
            d[i] = x
    return d


def generate_creature(req: RichiestaCreatura, fornitore=None, cartella: Path | None = None) -> RisultatoCreatura:
    if fornitore is None:
        from .providers import CloudflareWorkersAI
        fornitore = CloudflareWorkersAI()
    t0 = time.time()
    seed = req.seed if req.seed is not None else random.randint(1, 2**31 - 2)
    stima = stima_neuroni_creatura(req)
    st = REGISTRO.stato()
    if st["neuroni_rimasti"] < stima:
        raise QuotaEsaurita(f"Questa creatura richiede ~{stima:.0f} neuroni ma oggi ne restano {st['neuroni_rimasti']:.0f}. "
                            f"Riprova dopo l'azzeramento ({st['azzeramento_ora_italiana']}) o chiedi 2 angolazioni e 4 fotogrammi.")
    job = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}_creatura_{_slug(req.descrizione, 24)}_{seed}"
    out = (cartella or CONFIG.cartella_output) / job
    grezzi = out / "grezzi"; grezzi.mkdir(parents=True, exist_ok=True)
    neuroni, log = 0.0, []

    # 1. riferimento
    descr_en = _traduci(fornitore, req.descrizione, log)
    chiave = scegli_chiave(req.descrizione, descr_en); colore = CHIAVI[chiave][1]
    stile_ref = _carica_immagine(req.riferimento_stile) if req.riferimento_stile else None
    squame = ha_squame(f"{req.descrizione} {descr_en}")
    p_rif = prompt_creatura_riferimento(togli_ali(descr_en) if req.ali else descr_en, req.stile, req.palette, chiave, stile_ref is not None, req.ali, squame)
    for tentativo in range(2 if req.ali else 1):               # senza un corpo ben smontato le ali non si possono attaccare: si riprova una volta
        if tentativo:
            log.append("riferimento rifatto: corpo non leggibile o con le ali già disegnate")
        g = fornitore.genera(p_rif, RIF_W, RIF_H, seed + 50 * tentativo, [stile_ref] if stile_ref is not None else None)
        neuroni += g.neuroni
        g.immagine.save(grezzi / "riferimento.jpg", quality=92)
        rif, metodo = scontorna(g.immagine, chiave=colore)
        rif = ritaglia(rif)
        if _vuota(rif, CELLA * CELLA):
            raise RuntimeError("Il modello non ha disegnato l'animale: riprova con un altro seed o una descrizione più semplice.")
        fermo, _ = manichino("fermo", "sinistra", 0, 1)
        rif_girato = guarda_a_destra(rif, fermo)
        if rif_girato:
            rif = ImageOps.mirror(rif)
        corpo = misura_corpo(rif)
        pezzi = smonta(rif) if req.animazione != "fermo" or req.ali else None
        if pezzi is not None and fedelta(pezzi, rif) < BOZZA_FEDELE:
            pezzi = None                                    # smontato male (coda, natica o zampe scambiate): meglio la sagoma che una bozza deforme
        if not req.ali or (pezzi is not None and not schiena_occupata(pezzi)):
            break
    else:
        raise RuntimeError("Il corpo della creatura non si legge bene, quindi le ali non si possono attaccare: riprova con un altro seed o una descrizione più semplice.")
    pelo = _colore_pelo(rif)
    ali = scegli_ali(f"{req.descrizione} {descr_en}", _colore_corpo(pezzi), req.colore_ali) if req.ali else None

    # 2. pose
    n = req.fotogrammi
    UNITA = 200
    righe, controlli, prompts = {}, {}, {}
    rifatti, finita = 0, False
    refs = [_su_fondo(rif, colore)] + ([stile_ref] if stile_ref is not None else [])
    if req.animazione == "volo":
        refs = refs[1:]                                 # l'animale in piedi tira le zampe a terra (prova vera del 26/12): in volo basta la bozza, che ne ha già l'aspetto
    for vista, specchio in VISTE_CREATURA[req.angolazioni]:
        if specchio:
            continue
        indici = _da_disegnare(req.animazione, vista, n)
        con_bozza = vista == "sinistra" and pezzi is not None
        guide, infos = zip(*(bozza(pezzi, req.animazione, i, n, ali) if con_bozza else manichino(req.animazione, vista, i, n, UNITA, corpo, pelo=pelo) for i in indici))
        info: dict = {"andatura": andatura(req.animazione, vista), "guida": "bozza con l'animale" if con_bozza else "sagoma"}
        basi = list(guide) if ali else [rif] * len(guide)            # con le ali i colori si confrontano con la bozza: il riferimento non le ha
        if req.animazione == "fermo" and vista == "sinistra" and not ali:
            frames = [rif]; info["disegno"] = "riferimento"
        else:
            frames = []
            for k, gr in enumerate(_gruppi(indici)):
                guida = disponi([(guide[indici.index(i)], infos[indici.index(i)]) for i in gr], colore, CELLA)
                guida.save(grezzi / f"guida_{vista}_{k}.png")
                p = prompts[vista] = prompt_creatura_pose(descr_en, req.stile, req.palette, vista, info["andatura"], len(gr), chiave, stile_ref is not None, con_bozza, bool(ali), squame)
                r = fornitore.genera(p, guida.width, guida.height, seed + 1 + k, [guida, *refs])
                neuroni += r.neuroni
                r.immagine.save(grezzi / f"pose_{vista}_{k}.jpg", quality=92)
                frames += separa_griglia(scontorna(r.immagine, chiave=colore)[0], len(gr))
            if vista == "sinistra":
                girati = [i for i, f in enumerate(frames) if guarda_a_destra(f, guide[i])]
                frames = [ImageOps.mirror(f) if i in girati else f for i, f in enumerate(frames)]
                info["specchiati"] = girati
            frames = [intona(f, b) for f, b in zip(frames, basi)]              # prima dei controlli: una tinta un po' spenta non è un difetto
            # 3. le pose sbagliate si rifanno da sole, al massimo tre per lavoro; se non migliorano resta il disegno di prima
            def controlla(fr):
                pieni = all(not _vuota(f, CELLA * CELLA) for f in fr)
                ferme = zampe_da_fermo(fr, list(zip(guide, infos)), rif, corpo, UNITA) if vista == "sinistra" and req.animazione == "corsa" and pieni and not con_bozza else []
                return difetti_pose(fr, guide, basi, vista, ferme=ferme, con_bozza=con_bozza)
            difetti = controlla(frames)
            info["difetti_prima"] = {str(i): x for i, x in difetti.items()}
            for i in sorted(difetti, key=lambda j: -len(difetti[j])):
                if finita or rifatti >= MAX_RIFACIMENTI:
                    break
                rifatti += 1
                guida = disponi([(guide[i], infos[i])], colore, CELLA)
                try:
                    r = fornitore.genera(prompt_creatura_pose(descr_en, req.stile, req.palette, vista, info["andatura"], 1, chiave, stile_ref is not None, con_bozza, bool(ali), squame),
                                         CELLA, CELLA, seed + 100 + i, [guida, *refs])
                except QuotaEsaurita:
                    finita = True; log.append("controllo interrotto: quota gratuita finita"); break
                except Exception as e:
                    log.append(f"posa {i} non rifatta ({type(e).__name__})"); continue
                neuroni += r.neuroni
                r.immagine.save(grezzi / f"rifatta_{vista}_{i}.jpg", quality=92)
                f = ritaglia(scontorna(r.immagine, chiave=colore)[0])
                if vista == "sinistra" and guarda_a_destra(f, guide[i]):
                    f = ImageOps.mirror(f)
                f = intona(f, basi[i])
                prova = frames[:i] + [f] + frames[i + 1:]
                dopo = controlla(prova)
                if len(dopo.get(i, [])) < len(difetti[i]):
                    frames = prova; info.setdefault("rifatti", []).append(i)
            finali = controlla(frames)
            if con_bozza:                               # ciò che resta sbagliato si sostituisce con la bozza: è l'animale vero nella posa giusta
                info["sostituiti_con_la_bozza"] = sorted(finali)
                frames = [guide[i] if i in finali else f for i, f in enumerate(frames)]
                info["difetti_dopo_rifacimento"] = {str(i): x for i, x in finali.items()}
                finali = {}
            info["difetti"] = {str(i): x for i, x in finali.items()}
            if len([1 for x in finali.values() if "figura assente" in x]) == len(frames):
                raise RuntimeError(f"Il modello non ha disegnato le pose ({vista}): riprova con un altro seed.")
            for i, x in finali.items():                 # una casella vuota non può restare nel foglio
                if "figura assente" in x:
                    j = min((k for k in range(len(frames)) if "figura assente" not in finali.get(k, [])), key=lambda k: abs(k - i))
                    frames[i] = frames[j]; log.append(f"{vista}: posa {i} mancante, usata la {j}")
        info["somiglianza_con_la_guida"] = [round(somiglianza(f, q), 2) for f, q in zip(frames, guide)]
        frames = [allinea(f, q, t, round(q.height * UNITA / t["unita"])) for f, q, t in zip(frames, guide, infos)]
        if req.animazione == "fermo":
            frames = respiro(frames[0], n)
        elif vista in ("fronte", "retro"):
            frames += [ImageOps.mirror(f) for f in frames]; info["seconda_meta"] = "specchiata"
        righe[vista] = frames; controlli[vista] = info
    for vista, specchio in VISTE_CREATURA[req.angolazioni]:
        if specchio:
            righe[vista] = [ImageOps.mirror(f) for f in righe[specchio]]
    ordine = [v for v, _ in VISTE_CREATURA[req.angolazioni]]

    # 4. foglio e file
    cella = (req.cella, req.cella)
    foglio, inf = componi_foglio([righe[v] for v in ordine], cella)
    if req.stile.strip().lower() == "pixel":
        foglio = pixel_art(foglio, foglio.height, req.palette)
    fps = FPS[req.animazione]
    files = {"sprite_sheet": _salva(foglio, out / "sprite_sheet.png"), "riferimento": _salva(rif, out / "riferimento.png"),
             "anteprima": _salva(anteprima(rif, foglio, f"{NOME} {VERSIONE} · seed {seed}"), out / "anteprima.png")}
    gif = gif_animata(foglio, cella, n, len(ordine), fps, scala=2 if req.cella <= 96 else 1)
    gp = out / "anteprima.gif"
    gif[0].save(gp, save_all=True, append_images=gif[1:], duration=int(1000 / fps), loop=0, disposal=2)
    files["anteprima_gif"] = FileAsset(percorso=str(gp), url=f"/output/{job}/anteprima.gif", larghezza=gif[0].width, altezza=gif[0].height, byte=gp.stat().st_size, tipo="image/gif")
    # quanto avanza in un ciclo: con questo valore le zampe non pattinano sul terreno
    passo = {"fermo": 0, "camminata": 1.15, "corsa": 3.0, "volo": 3.4}[req.animazione] * UNITA * inf["scala"]
    meta = {
        "servizio": NOME, "versione": VERSIONE, "firma": FIRMA, "firma_codificata": FIRMA_CODIFICATA,
        "tipo": "creatura", "id": job, "creato": datetime.now().astimezone().isoformat(timespec="seconds"),
        "descrizione": req.descrizione, "descrizione_modello": descr_en, "stile": req.stile, "stile_prompt": stile_oggetto(req.stile),
        "palette_richiesta": req.palette, "palette": palette(rif, 8), "seed": seed, "riferimento_stile": bool(req.riferimento_stile),
        "foglio": {"larghezza": foglio.width, "altezza": foglio.height, "cella": {"w": cella[0], "h": cella[1]}, "colonne": n, "righe": len(ordine),
                   "ancora": inf["ancora"], "scala": inf["scala"]},
        "animazione": {"nome": req.animazione, "fotogrammi": n, "fps": fps, "ciclo": True, "pixel_per_ciclo": round(passo)},
        "angolazioni": [{"nome": v, "riga": i, "specchiata_da": s} for i, (v, s) in enumerate(VISTE_CREATURA[req.angolazioni])],
        "fotogrammi": [{"angolazione": v, "indice": f, "x": f * cella[0], "y": r * cella[1], "w": cella[0], "h": cella[1]} for r, v in enumerate(ordine) for f in range(n)],
        "uso": ("In volo la quota la decide il gioco: l'ancora è un punto fisso sotto al corpo, il movimento su e giù del battito è già nei fotogrammi. " if req.animazione == "volo" else "") + "L'ancora è il punto a terra sotto il centro del corpo. Fai avanzare l'animale di `animazione.pixel_per_ciclo` pixel per ogni ciclo di fotogrammi.",
        "generazione": {"fornitore": getattr(fornitore, "nome", "?"), "modello": g.modello, "prompt_riferimento": p_rif, "prompt_pose": prompts, "scontorno": metodo, "fondo": chiave,
                        "riferimento_specchiato": rif_girato, "proporzioni": {"zampa": corpo.zampa, "torace": corpo.torace}, "controlli": controlli, "ali": {"membrana": ali.membrana, "piume": ali.piume} if ali else None,
                        "neuroni": round(neuroni, 1), "secondi": round(time.time() - t0, 1), "note": log},
    }
    jp = out / "sprite_sheet.json"
    jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    files["json"] = FileAsset(percorso=str(jp), url=f"/output/{job}/sprite_sheet.json", larghezza=0, altezza=0, byte=jp.stat().st_size, tipo="application/json")
    (out / "ricetta.json").write_text(json.dumps({"tool": "generate_creature", **req.model_dump(), "seed": seed}, indent=1, ensure_ascii=False), encoding="utf-8")
    return RisultatoCreatura(id=job, file=files, metadati=meta, quota=REGISTRO.stato())
