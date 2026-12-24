"""Prove di generate_object con un fornitore finto (nessuna chiamata a Cloudflare)."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.models import RichiestaOggetto  # noqa: E402
from service.oggetti import generate_object, stima_neuroni_oggetto  # noqa: E402
from service.prompts import formato_oggetto, ripiego_traduzione_oggetto  # noqa: E402
from service.providers.base import ImmagineGenerata  # noqa: E402
from service.quota import QuotaEsaurita, Registro, costo_klein4b  # noqa: E402


def disegna(cosa, w, h, fondo):
    k = 3
    img = Image.new("RGB", (w * k, h * k), fondo); d = ImageDraw.Draw(img)
    cx, cy, r = w * k // 2, h * k // 2, int(min(w, h) * k * 0.4)
    if cosa == "pallone":
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(245, 245, 245), outline=(20, 20, 20), width=5 * k)
        for i in range(6):
            a = math.tau * i / 5; q = 0 if i == 5 else r * 0.68
            x, y = cx + q * math.cos(a), cy + q * math.sin(a); s = r * 0.24
            d.regular_polygon((x, y, s), 5, fill=(25, 25, 30))
    elif cosa == "porta":
        x0, x1, y0, y1 = int(w * k * .1), int(w * k * .9), int(h * k * .15), int(h * k * .9)
        for x in range(x0, x1, 22 * k):
            d.line((x, y0, x, y1), fill=(225, 225, 230), width=2 * k)
        for y in range(y0, y1, 22 * k):
            d.line((x0, y, x1, y), fill=(225, 225, 230), width=2 * k)
        for b in ((x0, y0, x0 + 12 * k, y1), (x1 - 12 * k, y0, x1, y1), (x0, y0, x1, y0 + 12 * k)):
            d.rectangle(b, fill=(250, 250, 250), outline=(30, 30, 30), width=2 * k)
    elif cosa == "tagliato":
        d.ellipse((-r, cy - r, r, cy + r), fill=(200, 60, 40))
    return img.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))


class FornitoreOggetti:
    nome = "finto-oggetti"

    def __init__(self, *cose, quota_dopo=99):
        self.cose, self.chiamate, self.quota_dopo = list(cose), [], quota_dopo

    def testo(self, sistema, utente, max_token=300):
        return "a classic football with black and white panels"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        if len(self.chiamate) >= self.quota_dopo:
            raise QuotaEsaurita("finita")
        self.chiamate.append((prompt, w, h, seed, len(riferimenti or [])))
        cosa = self.cose.pop(0) if len(self.cose) > 1 else self.cose[0]
        img = disegna(cosa, w, h, (0, 255, 0) if "bright green chroma" in prompt else (255, 0, 255))
        return ImmagineGenerata(img, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def reg(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000)
    import service.oggetti as og
    monkeypatch.setattr(og, "REGISTRO", r)
    return r


def _fai(tmp_path, f, **k):
    return generate_object(RichiestaOggetto(**{"descrizione": "pallone da calcio bianco e nero", "seed": 5, **k}), fornitore=f, cartella=tmp_path)


def _tinta_fondo(img):
    a = np.array(img.convert("RGBA")).astype(int); v = a[a[..., 3] > 60]
    return float((v[:, 1] - np.maximum(v[:, 0], v[:, 2]) > 40).mean())


def test_pallone_fermo(tmp_path, reg):
    f = FornitoreOggetti("pallone")
    r = _fai(tmp_path, f)
    assert len(f.chiamate) == 1 and f.chiamate[0][1:3] == (512, 512)
    assert "soccer" in f.chiamate[0][0] and "football" not in f.chiamate[0][0]
    assert set(r.file) == {"oggetto", "sprite", "anteprima", "json"}
    s = Image.open(r.file["sprite"].percorso)
    assert max(s.size) == 256 and s.mode == "RGBA"
    a = np.array(s)
    assert a[0, 0, 3] == 0 and a[128, 60, 3] == 255 and _tinta_fondo(s) < 0.002
    m = json.loads(Path(r.file["json"].percorso).read_text())
    x = m["versioni"][0]
    assert x["difetti"] == [] and abs(x["ancora"]["x_rel"] - .5) < .03 and x["ancora"]["y_rel"] > .98
    assert (Path(r.file["json"].percorso).parent / "ricetta.json").exists()


@pytest.mark.parametrize("stile,lato", [("cartoon", 128), ("pixel", 128)])
def test_pallone_che_rotola(tmp_path, reg, stile, lato):
    f = FornitoreOggetti("pallone")
    r = _fai(tmp_path, f, rotazione=8, lato=lato, stile=stile)
    assert len(f.chiamate) == 1, "la rotazione non costa neuroni"
    g = Image.open(r.file["foglio"].percorso); c = r.metadati["versioni"][0]["foglio"]["cella"]
    assert g.size == (8 * c, c) and c == lato
    celle = [np.array(g.crop((i * c, 0, i * c + c, c))).astype(int) for i in range(8)]
    aree = [(x[..., 3] > 128).sum() for x in celle]
    assert max(aree) - min(aree) < 0.03 * max(aree), "il pallone non cambia misura"
    assert all(np.abs(celle[i][..., :3] - celle[0][..., :3]).mean() > 3 for i in range(1, 8)), "i pannelli si muovono"
    assert _tinta_fondo(g) < 0.002
    assert Image.open(r.file["anteprima_gif"].percorso).n_frames == 8


def test_porta_con_rete_trasparente(tmp_path, reg):
    f = FornitoreOggetti("porta")
    r = _fai(tmp_path, f, descrizione="porta da calcio con la rete", lato=512)
    assert f.chiamate[0][1:3] == (1024, 512) and r.metadati["formato"] == "largo"
    a = np.array(Image.open(r.file["oggetto"].percorso))
    dentro = a[60:-60, 60:-60, 3]
    assert (dentro < 40).mean() > 0.5, "attraverso la rete si vede il gioco"
    assert (dentro > 120).mean() > 0.08, "la rete non sparisce"
    assert _tinta_fondo(Image.fromarray(a)) < 0.01


@pytest.mark.parametrize("cose,chiamate,rifatto,difetti", [
    (("tagliato", "pallone"), 2, True, []), (("tagliato", "tagliato"), 2, False, ["oggetto tagliato dal bordo"]), (("vuoto", "pallone"), 2, True, [])])
def test_oggetto_sbagliato_viene_rifatto_una_volta(tmp_path, reg, cose, chiamate, rifatto, difetti):
    f = FornitoreOggetti(*cose)
    x = _fai(tmp_path, f).metadati["versioni"][0]
    assert len(f.chiamate) == chiamate and x["rifatto"] == rifatto and x["difetti"] == difetti


def test_oggetto_mai_disegnato_da_errore_chiaro(tmp_path, reg):
    with pytest.raises(RuntimeError, match="non ha disegnato"):
        _fai(tmp_path, FornitoreOggetti("vuoto"))


def test_varianti_e_quota(tmp_path, reg):
    r = _fai(tmp_path, FornitoreOggetti("pallone"), varianti=3)
    assert {"sprite", "sprite_2", "sprite_3"} <= set(r.file) and [v["seed"] for v in r.metadati["versioni"]] == [5, 6, 7]
    r = _fai(tmp_path, FornitoreOggetti("pallone", quota_dopo=2), varianti=4, seed=9)
    assert len(r.metadati["versioni"]) == 2 and "quota finita" in " ".join(r.metadati["generazione"]["note"])
    reg.registra(8950)
    with pytest.raises(QuotaEsaurita):
        _fai(tmp_path, FornitoreOggetti("pallone"))


def test_colore_di_fondo_formato_e_traduzione(tmp_path, reg):
    f = FornitoreOggetti("pallone")
    _fai(tmp_path, f, descrizione="cono verde da allenamento")
    assert "magenta chroma" in f.chiamate[0][0], "un oggetto verde non può stare su fondo verde"
    assert [formato_oggetto("auto", x) for x in ("porta da calcio", "bandierina", "portachiavi", "trofeo")] == ["largo", "alto", "quadrato", "quadrato"]
    assert ripiego_traduzione_oggetto("pallone da calcio bianco e nero") == "soccer ball white and black"
    assert stima_neuroni_oggetto(RichiestaOggetto(descrizione="porta da calcio")) > stima_neuroni_oggetto(RichiestaOggetto(descrizione="pallone"))


def _palla_scura(n=512, fondo=(0, 255, 0)):
    """Come nella prova V.0.6.0: pannelli scuri che riflettono il fondo vicino al bordo e ombra attaccata sotto."""
    yy, xx = np.mgrid[0:n, 0:n].astype(float); r = n * .38; c = n / 2; d = np.hypot(xx - c, yy - c) / r
    im = Image.new("RGB", (n, n), fondo)
    ImageDraw.Draw(im).ellipse((c - r * .6, c + r * .86, c + r * .6, c + r * 1.08), fill=tuple(int(v * .24) for v in fondo))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(4))).astype(float)
    pan = ((np.floor((xx - c) / 60) + np.floor((yy - c) / 60)) % 2)[..., None]
    col = np.where(pan > 0, [225, 225, 225], [22, 22, 24]) * (1 - .35 * np.clip(d, 0, 1) ** 3)[..., None]
    k = (np.clip((d - .8) / .2, 0, 1) * .22)[..., None]
    col = col * (1 - k) + np.array(fondo) * k
    m = np.clip((1 - d) * r + .5, 0, 1)[..., None]
    return Image.fromarray((a * (1 - m) + col * m).astype(np.uint8)), d


def _ritaglia(im, chiave):
    from service.imaging import pulisci_orli, rifinisci_oggetto, scontorna
    liv, _ = scontorna(im, chiave=chiave)
    return rifinisci_oggetto(pulisci_orli(liv, im, chiave), im, chiave)


@pytest.mark.parametrize("chiave", [(0, 255, 0), (255, 0, 255)])
def test_pallone_scuro_senza_buchi_riflessi_e_ombra(chiave):
    im, d = _palla_scura(fondo=chiave)
    r, tondo = _ritaglia(im, chiave)
    a = np.array(r).astype(int)
    assert tondo and (a[..., 3][d < .98] == 255).all(), "nessun buco"
    assert (a[..., 3][d > 1.01] == 0).all(), "via l'ombra"
    v = a[a[..., 3] > 60]
    tinta = v[:, 1] - np.maximum(v[:, 0], v[:, 2]) if chiave[1] else np.minimum(v[:, 0], v[:, 2]) - v[:, 1]
    assert (tinta > 12).mean() < 0.002, "niente riflessi del fondo"


def test_viola_dell_oggetto_resta_su_fondo_magenta():
    im = Image.new("RGB", (512, 512), (255, 0, 255)); d = ImageDraw.Draw(im)
    d.rectangle((120, 100, 390, 420), fill=(40, 150, 60)); d.rectangle((200, 180, 310, 340), fill=(140, 60, 170))
    a = np.array(_ritaglia(im, (255, 0, 255))[0])
    assert np.abs(a[260, 255, :3].astype(int) - [140, 60, 170]).max() < 8 and a[110, 255, 3] == 255


def test_solo_gli_oggetti_tondi_diventano_cerchi():
    def prova(disegno):
        im = Image.new("RGB", (512, 512), (0, 255, 0)); disegno(ImageDraw.Draw(im))
        r, tondo = _ritaglia(im, (0, 255, 0))
        return np.array(r), tondo
    # medaglia con nastro: il nastro resta
    a, tondo = prova(lambda d: (d.polygon([(180, 20), (330, 20), (270, 250), (240, 250)], fill=(200, 30, 40)), d.ellipse((156, 230, 356, 430), fill=(230, 190, 60))))
    assert not tondo and a[60, 255, 3] == 255
    # quadrato e coppa allungata
    assert not prova(lambda d: d.rectangle((100, 100, 400, 400), fill=(90, 90, 200)))[1]
    assert not prova(lambda d: d.ellipse((60, 160, 450, 360), fill=(90, 90, 200)))[1]
    # ruota con i raggi: i vuoti restano vuoti
    a, tondo = prova(lambda d: (d.ellipse((80, 80, 432, 432), fill=(40, 40, 40)), d.ellipse((130, 130, 382, 382), fill=(0, 255, 0)), d.rectangle((248, 100, 264, 410), fill=(120, 120, 120))))
    assert tondo and a[200, 180, 3] == 0 and a[200, 256, 3] == 255 and a[90, 256, 3] == 255


def test_richiesta_pallone_e_oggetti_rovinati():
    from service.prompts import chiave_oggetto, dettagli_oggetto
    t = dettagli_oggetto("pallone da calcio bianco e nero", "a black and white soccer ball")
    assert "completely surrounded by white hexagons" in t and "no scratches" in t
    assert dettagli_oggetto("vecchio forziere rovinato", "an old worn chest") == ""
    assert "pentagons" not in dettagli_oggetto("pallone rosso", "a red soccer ball")
    assert chiave_oggetto("albero", "a tree") == "magenta" and chiave_oggetto("pallone", "a ball") == "verde"


def test_riflesso_su_bianco_e_nero_torna_grigio_ma_l_oro_resta():
    im = Image.new("RGB", (512, 512), (0, 255, 0)); d = ImageDraw.Draw(im)
    for i, c in enumerate([(140, 165, 110), (38, 60, 14), (212, 175, 55), (245, 215, 20), (190, 40, 40)]):
        d.rectangle((80 + i * 70, 100, 149 + i * 70, 400), fill=c)
    a = np.array(_ritaglia(im, (0, 255, 0))[0]).astype(int)
    colori = [a[250, 115 + i * 70, :3] for i in range(5)]
    assert all(np.ptp(c) <= 2 for c in colori[:2]), colori
    assert [tuple(c) for c in colori[2:]] == [(212, 175, 55), (245, 215, 20), (190, 40, 40)]
