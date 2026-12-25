"""Prove di generate_background con un fornitore finto (nessuna chiamata a Cloudflare)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.background import generate_background, stima_neuroni_sfondo  # noqa: E402
from service.models import RichiestaSfondo  # noqa: E402
from service.providers.base import ImmagineGenerata  # noqa: E402
from service.quota import Registro, costo_klein4b  # noqa: E402


class FornitoreSfondoFinto:
    nome = "finto-sfondi"

    def __init__(self):
        self.chiamate = []

    def testo(self, sistema, utente, max_token=300):
        return "a soccer stadium at sunset"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, w, h, len(riferimenti or [])))
        if "chroma key" in prompt:
            fondo = (255, 0, 255) if "magenta" in prompt else (0, 255, 0)
            img = Image.new("RGB", (w, h), fondo); d = ImageDraw.Draw(img)
            for x in range(0, w, 120):
                d.rectangle((x, h - (130 if "foreground strip" in prompt else 180), x + 70, h), fill=(90, 60, 40))
        else:
            a = np.zeros((h, w, 3), np.uint8)
            a[..., 0] = np.linspace(40, 250, h)[:, None]; a[..., 2] = 180
            a[..., 1] = (np.sin(np.linspace(0, 9, w))[None, :] * 60 + 100).astype(np.uint8)
            img = Image.fromarray(a)
        return ImmagineGenerata(img, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def reg(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000)
    import service.background as bg
    monkeypatch.setattr(bg, "REGISTRO", r)
    return r


def test_parallasse_tre_livelli(tmp_path, reg):
    f = FornitoreSfondoFinto()
    res = generate_background(RichiestaSfondo(descrizione="stadio di calcio al tramonto", livelli=3, seed=1), fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == 3
    assert [c[3] for c in f.chiamate] == [0, 0, 0], "i livelli da ritagliare non ricevono il lontano: ne copierebbero cielo e colline"
    meta = json.loads(Path(res.file["json"].percorso).read_text())
    liv = meta["parallasse"]["livelli"]
    assert [l["ruolo"] for l in liv] == ["lontano", "medio", "vicino"]
    assert liv[0]["fattore_parallasse"] < liv[1]["fattore_parallasse"] < liv[2]["fattore_parallasse"] == 1.0
    vicino = np.array(Image.open(res.file["livello_2"].percorso))
    assert vicino[5, 5, 3] == 0 and (vicino[-5, :, 3] == 255).mean() > 0.4, "fondo magenta tolto, elementi in basso rimasti"
    mezzi = ((vicino[..., 3] > 30) & (vicino[..., 3] < 225)).mean()
    assert mezzi < 0.01, f"oggetti semitrasparenti (fantasmi) al punto di ripetizione: {mezzi:.3f}"
    a = vicino[..., 3].astype(int)
    assert np.abs(a[:, -1] - a[:, 0]).mean() < 40, "giuntura nel livello trasparente"
    lontano = np.array(Image.open(res.file["livello_0"].percorso)).astype(int)
    assert np.abs(lontano[:, -1, :3] - lontano[:, 0, :3]).mean() < np.abs(np.diff(lontano[..., :3], axis=1)).mean() * 3 + 1, "giuntura visibile"  # +1: sotto un livello su 255 è arrotondamento
    assert Path(res.file["anteprima_gif"].percorso).exists()
    assert meta["parallasse"]["fondo_scontornato"] == "magenta"


def test_tile_senza_giunture(tmp_path, reg):
    f = FornitoreSfondoFinto()
    res = generate_background(RichiestaSfondo(descrizione="erba del campo", tipo="tile", vista="dall_alto", lato=256, seed=2), fornitore=f, cartella=tmp_path)
    t = np.array(Image.open(res.file["texture"].percorso)).astype(int)
    assert t.shape[:2] == (256, 256)
    passo = np.abs(np.diff(t, axis=1)).mean()
    assert np.abs(t[:, -1] - t[:, 0]).mean() < passo * 3 and np.abs(t[-1] - t[0]).mean() < np.abs(np.diff(t, axis=0)).mean() * 3
    assert len(f.chiamate) == 1 and f.chiamate[0][1] == 512


def test_scena_e_stima(tmp_path, reg):
    f = FornitoreSfondoFinto()
    req = RichiestaSfondo(descrizione="spogliatoio", tipo="scena", larghezza=1024, altezza=576)
    res = generate_background(req, fornitore=f, cartella=tmp_path)
    assert Image.open(res.file["scena"].percorso).size == (1024, 576)
    assert stima_neuroni_sfondo(RichiestaSfondo(descrizione="x x", tipo="tile")) <= stima_neuroni_sfondo(req) < stima_neuroni_sfondo(RichiestaSfondo(descrizione="x x", livelli=4))


def test_chiave_verde_se_la_scena_e_rosa():
    from service.prompts import chiave_sfondo
    assert chiave_sfondo("giardino con fiori rosa") == "verde"
    assert chiave_sfondo("foresta e prato") == "magenta"


def _vicino_con_cielo(w=1024, h=512, cielo=True, prato=(120, 180, 60)):
    img = Image.new("RGB", (w, h), (255, 0, 255)); d = ImageDraw.Draw(img)
    if cielo:
        d.rectangle((0, h - 140, w, h), fill=(38, 42, 66))
    for x in range(20, w, 90):
        d.rectangle((x, h - 90, x + 11, h - 40), fill=(200, 200, 205))
    d.rectangle((0, h - 45, w, h), fill=prato)
    return img


class FornitoreCielo(FornitoreSfondoFinto):
    """Come il modello vero nella prova V.0.4.1: cielo notturno dietro gli oggetti del livello vicino."""

    def __init__(self, sbagliati):
        super().__init__(); self.sbagliati = sbagliati

    def genera(self, prompt, w, h, seed, riferimenti=None):
        g = super().genera(prompt, w, h, seed, riferimenti)
        if "foreground strip" in prompt:
            g.immagine = _vicino_con_cielo(w, h, self.sbagliati > 0); self.sbagliati -= 1
        elif "chroma key" not in prompt:
            g.immagine = Image.new("RGB", (w, h), (38, 42, 66))
        return g


@pytest.mark.parametrize("sbagliati,chiamate,rifatto,tolto", [(0, 2, False, False), (1, 3, True, False), (2, 3, False, True)])
def test_cielo_nel_livello_vicino(tmp_path, reg, sbagliati, chiamate, rifatto, tolto):
    f = FornitoreCielo(sbagliati)
    res = generate_background(RichiestaSfondo(descrizione="stadio di notte", livelli=2, seed=1), fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == chiamate and f.chiamate[1][3] == 0, "il vicino non riceve il cielo come riferimento"
    c = res.metadati["parallasse"]["livelli"][1]["controllo_cielo"]
    assert c["rifatto"] == rifatto and c.get("cielo_tolto", False) == tolto
    a = np.array(Image.open(res.file["livello_1"].percorso))[..., 3]
    assert (a[-120] > 40).mean() < 0.05, "sopra gli oggetti si deve vedere attraverso"
    assert (a[-20] > 200).mean() > 0.98, "il prato resta"
    assert 0.05 < (a[-70] > 200).mean() < 0.3, "i pali restano"


def test_prato_verde_davanti_a_colline_verdi_resta():
    from service.imaging import scontorna, togli_cielo
    liv, _ = scontorna(_vicino_con_cielo(cielo=False), chiave=(255, 0, 255))
    pulito, quota = togli_cielo(liv, Image.new("RGB", (256, 128), (120, 180, 60)))
    assert quota == 0 and np.array_equal(np.array(pulito), np.array(liv))


def test_orli_senza_magenta():
    """Fili d'erba sottili e sfocati su magenta: niente punte rosa, il centro resta verde, un tubo rosso resta rosso."""
    from PIL import ImageFilter
    from service.imaging import pulisci_orli, scontorna
    img = Image.new("RGB", (400, 200), (255, 0, 255)); d = ImageDraw.Draw(img)
    for x in range(20, 280, 24):
        d.polygon([(x, 150), (x + 9, 150), (x + 14, 60)], fill=(150, 160, 40))
    d.rectangle((0, 150, 400, 200), fill=(120, 140, 40)); d.rectangle((320, 40, 332, 150), fill=(150, 50, 30))
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    liv, _ = scontorna(img, chiave=(255, 0, 255))

    def rosa(im):
        a = np.array(im).astype(int)[:, :300]
        return int(((a[..., 3] > 90) & (a[..., 0] - a[..., 1] > 35)).sum())
    dopo = pulisci_orli(liv, img, (255, 0, 255))
    assert rosa(liv) > 100 and rosa(dopo) < rosa(liv) * 0.1, (rosa(liv), rosa(dopo))
    a = np.array(dopo)
    assert tuple(a[100, 326]) == tuple(np.array(liv)[100, 326]) and a[100, 326, 3] == 255
    assert (a[130, :280, 3] > 200).sum() > 40, "i fili d'erba non devono sparire"


def test_ripetizione_specchiata_se_inizio_e_fine_non_combaciano():
    from service.imaging import rendi_ripetibile, salto_giunzione
    a = np.zeros((200, 800, 4), np.uint8); a[150:] = (120, 120, 120, 255)
    assert rendi_ripetibile(Image.fromarray(a), 200)[1] == "miglior taglio"
    a[60:150, :300] = (60, 90, 160, 255); a[60:150, 500:] = (20, 120, 30, 255)
    r, come = rendi_ripetibile(Image.fromarray(a), 200)
    assert come == "specchiato" and r.width == 2 * (800 - 12) and salto_giunzione(r) < 1


class FornitoreSpaltiBassi(FornitoreSfondoFinto):
    def __init__(self, alti):
        super().__init__(); self.alti = list(alti)

    def genera(self, prompt, w, h, seed, riferimenti=None):
        g = super().genera(prompt, w, h, seed, riferimenti)
        if "middle-ground" in prompt:
            g.immagine = Image.new("RGB", (w, h), (255, 0, 255))
            ImageDraw.Draw(g.immagine).rectangle((0, h - self.alti.pop(0), w, h), fill=(90, 90, 200))
        elif "foreground strip" in prompt:
            g.immagine = _vicino_con_cielo(w, h, False)
        return g


@pytest.mark.parametrize("alti,rifatto", [([240], False), ([54, 220], True), ([54, 40], False)])
def test_spalti_visibili_sopra_il_terreno(tmp_path, reg, alti, rifatto):
    f = FornitoreSpaltiBassi(alti)
    res = generate_background(RichiestaSfondo(descrizione="stadio di notte", seed=1), fornitore=f, cartella=tmp_path)
    x = res.metadati["parallasse"]["livelli"][1]
    assert len(f.chiamate) == 2 + len(alti) and x["controllo_altezza"]["rifatto"] == rifatto
    assert 30 <= x["alzato_di"] <= 45, "poggia sul bordo del prato, alto 45"
    m = np.array(Image.open(res.file["livello_1"].percorso))[..., 3]
    assert (m[-1] == 255).all(), "nessun vuoto sotto"
    scelto = alti[1] if rifatto else alti[0]
    assert (m[:, 100] > 200).sum() == pytest.approx(scelto + x["alzato_di"], abs=3)


def test_stadio_isolato_e_sospeso_diventa_continuo_e_poggia():
    """Come nella prova V.0.5.2: figura al centro, lati vuoti, staccata dal fondo."""
    from service.imaging import alza, togli_margini
    a = np.zeros((300, 800, 4), np.uint8); a[100:260, 150:650] = (90, 90, 120, 255); a[245:260, 60:740] = (50, 50, 70, 255)
    t, tolti = togli_margini(Image.fromarray(a))
    assert (t.width, tolti) == (500, 300) and (np.array(t)[..., 3] > 0).any(0).all()
    for dy, su in ((30, -10), (60, 20)):
        r, fatto = alza(t, dy)
        m = np.array(r)[..., 3]
        assert fatto == su and r.size == t.size and (m[-1] == 255).all(), "nessun vuoto sotto"
        assert int((m[:, 10] > 0).argmax()) == 100 - su
    pieno = np.zeros((300, 800, 4), np.uint8); pieno[150:] = 255
    assert togli_margini(Image.fromarray(pieno))[1] == 0


@pytest.mark.parametrize("alti,rifatto,chiamate", [([60], False, 3), ([195, 60], True, 4), ([300, 320], False, 4)])
def test_primo_piano_troppo_alto_viene_rifatto(tmp_path, reg, alti, rifatto, chiamate):
    class F(FornitoreSfondoFinto):
        def genera(self, prompt, w, h, seed, riferimenti=None):
            g = super().genera(prompt, w, h, seed, riferimenti)
            if "foreground strip" in prompt:
                y = alti.pop(0); g.immagine = _vicino_con_cielo(w, h, False)
                ImageDraw.Draw(g.immagine).rectangle((w // 3, h - round(y * h / 512), w * 2 // 3, h), fill=(30, 50, 40))
            return g
    f = F()
    res = generate_background(RichiestaSfondo(descrizione="stadio di notte", seed=1), fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == chiamate
    assert res.metadati["parallasse"]["livelli"][2]["controllo_altezza"]["rifatto"] == rifatto


def test_animazione_cielo_sfumato():
    from service.imaging import gif_parallasse
    a = np.zeros((300, 640, 3), np.uint8); a[..., 2] = np.linspace(20, 120, 300)[:, None]; a[..., 1] = np.linspace(5, 60, 300)[:, None]
    rumore = np.random.default_rng(1).integers(0, 255, (100, 640, 4), np.uint8); rumore[..., 3] = 255
    v = np.zeros((300, 640, 4), np.uint8); v[200:] = rumore
    g = gif_parallasse([Image.fromarray(a).convert("RGBA"), Image.fromarray(v)], [0.1, 1.0], fotogrammi=4)
    r = np.asarray(g[2].convert("RGB")).astype(float)[:200].mean(1)
    assert len(g) == 4 and np.abs(r - a[:200].mean(1)).max() < 12


@pytest.mark.parametrize("lato", [30, 95, 130])
def test_tribuna_con_lati_inclinati_senza_incavo(lato):
    """Come nelle prove V.0.5.3 e V.0.5.4: lati obliqui che lasciavano una V di cielo, con i riflettori proprio lì."""
    from service.imaging import altezza_corpo, sovrapponi_lati
    img = Image.new("RGBA", (900, 480)); d = ImageDraw.Draw(img)
    for x in (lato // 2, 899 - lato // 2 - 8):
        d.rectangle((x, 20, x + 8, 400), fill=(200, 210, 250, 255))
    d.polygon([(0, 480), (0, 330), (lato, 180), (899 - lato, 180), (899, 330), (899, 480)], fill=(60, 90, 150, 255))
    d.rectangle((0, 0, 1, 480), fill=(60, 90, 150, 255))       # due colonne sporche sull'orlo non devono ingannare la misura
    r, px = sovrapponi_lati(img)
    assert lato * 0.8 < px < lato * 2.2
    alt = altezza_corpo(r)
    assert alt.min() > 0.85 * np.median(alt)
    due = np.concatenate([np.array(r)] * 2, axis=1)[..., 3] > 40
    assert due[180 + 30:].all(), "al massimo una tacca in cima (un decimo dell'altezza), nessun vuoto sotto"
    fari = (np.array(r)[60, :, 3] > 200).sum()
    assert fari == 18 if lato > 30 else 9 < fari <= 18, "i riflettori restano (con lati stretti possono coprirsi in parte)"


def test_lati_troppo_diversi_o_gia_pieni_non_si_sovrappongono():
    from service.imaging import sovrapponi_lati
    img = Image.new("RGBA", (900, 480)); d = ImageDraw.Draw(img)
    d.rectangle((0, 380, 400, 480), fill=(80, 80, 80, 255)); d.rectangle((401, 100, 899, 480), fill=(80, 80, 80, 255))
    assert sovrapponi_lati(img)[1] == 0
    assert sovrapponi_lati(Image.new("RGBA", (900, 480), (80, 80, 80, 255)))[1] == 0


def test_calcio_non_diventa_football_americano():
    from service.prompts import calcio_non_americano as c
    assert c("stadio di calcio", "A dimly lit football stadium") == "A dimly lit soccer stadium"
    assert c("un calciatore", "a tall footballer") == "a tall soccer player"
    assert c("stadio di football americano", "an American football stadium") == "an American football stadium"


@pytest.mark.parametrize("x", [6, 30, 90])
def test_riflettori_vicino_ai_bordi_restano(x):
    from service.imaging import rendi_ripetibile
    img = Image.new("RGBA", (900, 480)); d = ImageDraw.Draw(img)
    d.rectangle((0, 200, 899, 480), fill=(60, 90, 150, 255))
    for x0 in (x, 899 - x - 60):
        d.rectangle((x0, 20, x0 + 60, 70), fill=(250, 250, 255, 255)); d.rectangle((x0 + 28, 70, x0 + 32, 200), fill=(90, 90, 120, 255))
    r, come = rendi_ripetibile(img, 200, proteggi_alti=True)
    fari = (np.array(r)[45, :, 3] > 200).sum()
    assert fari == 61 * (4 if come == "specchiato" else 2), "nessun riflettore perso o tagliato"
