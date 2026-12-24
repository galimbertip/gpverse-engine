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
                d.rectangle((x, h - 140, x + 70, h), fill=(90, 60, 40))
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
    assert f.chiamate[0][3] == 0 and f.chiamate[1][3] == 1, "i livelli vicini ricevono il lontano come riferimento"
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
    assert stima_neuroni_sfondo(RichiestaSfondo(descrizione="x x", tipo="tile")) < stima_neuroni_sfondo(req) < stima_neuroni_sfondo(RichiestaSfondo(descrizione="x x", livelli=4))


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
