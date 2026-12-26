"""Creature con le ali: descrizione, bozza in volo, percorso completo con un modello finto. Nessuna chiamata a pagamento."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from drago_finto import drago  # noqa: E402
from service.ali import Ali, ha_ali, scegli_ali, togli_ali  # noqa: E402
from service.bozza_animale import bozza, fedelta, smonta  # noqa: E402
from service.creature import BOZZA_FEDELE, generate_creature, schiena_occupata, stima_neuroni_creatura  # noqa: E402
from service.models import RichiestaCreatura  # noqa: E402
from service.pose_animali import somiglianza  # noqa: E402
from service.providers import ImmagineGenerata  # noqa: E402
from service.quota import Registro, costo_klein4b  # noqa: E402

VERDE = (0, 255, 0)
ARANCIO = Ali((230, 130, 45), (176, 44, 38))
arancio = lambda f: ((np.abs(np.asarray(f)[..., :3].astype(int) - (230, 130, 45)).max(-1) < 14) & (np.asarray(f)[..., 3] > 200)).sum()


def con_ali_gia_disegnate():
    r = drago(); im = Image.new("RGBA", (r.width, r.height + 260)); im.paste(r, (0, 260)); d = ImageDraw.Draw(im)
    d.polygon([(330, 440), (330, 10), (640, 40), (700, 430)], fill=(230, 130, 45, 255), outline=(38, 22, 26, 255))
    return im


class Fornitore:
    nome = "finto-ali"

    def __init__(self, riferimenti):
        self.rif, self.chiamate, self.riferimenti = list(riferimenti), [], []

    def testo(self, sistema, utente, max_token=300):
        return "a red dragon with orange wings and yellow horns"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, w, h)); self.riferimenti.append(len(riferimenti or []))
        if riferimenti:
            im = riferimenti[0].copy()
        else:
            f = self.rif.pop(0) if len(self.rif) > 1 else self.rif[0]
            f = f.copy(); f.thumbnail((w * .9, h * .9)); im = Image.new("RGB", (w, h), VERDE); im.paste(f, ((w - f.width) // 2, (h - f.height) // 2), f)
        return ImmagineGenerata(im, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def quota(tmp_path, monkeypatch):
    import service.creature as c
    monkeypatch.setattr(c, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000))


def genera(tmp_path, f, **kw):
    return generate_creature(RichiestaCreatura(descrizione="drago rosso con ali arancioni", seed=3, **kw), fornitore=f, cartella=tmp_path)


def test_parole():
    assert ha_ali("drago rosso") and ha_ali("cavallo alato") and ha_ali("a winged lion")
    assert not any(ha_ali(t) for t in ("cane con gli occhiali", "drago di Komodo", "drago senza ali", "cavallo al trotto"))
    t = togli_ali("a red dragon with orange wings and yellow horns")
    assert "wing" not in t and "yellow horns" in t and "wing" not in togli_ali("winged white horse")
    assert scegli_ali("drago con ali arancioni", (1, 2, 3)).membrana == (230, 130, 45)
    assert scegli_ali("grifone", (1, 2, 3)).piume and not scegli_ali("drago", (1, 2, 3)).piume
    assert scegli_ali("drago", (1, 2, 3), "#102030").membrana == (16, 32, 48)


def test_richieste_senza_senso_rifiutate():
    r = RichiestaCreatura(descrizione="drago rosso", animazione="volo"); assert r.ali
    assert not RichiestaCreatura(descrizione="cane marrone").ali
    for kw in ({"descrizione": "drago rosso", "angolazioni": 4}, {"descrizione": "cane", "animazione": "volo", "ali": False}, {"descrizione": "drago", "colore_ali": "arancio"}):
        with pytest.raises(ValueError):
            RichiestaCreatura(**kw)
    assert stima_neuroni_creatura(r) > stima_neuroni_creatura(RichiestaCreatura(descrizione="cane marrone"))


@pytest.mark.parametrize("a_terra", [False, True])
def test_corpo_lungo_smontato_bene(a_terra):
    r = drago(a_terra); p = smonta(r); k = p.corpo.width / r.width
    assert abs(p.spalla[0] / k - 372) < 30 and abs(p.anca[0] / k - 605) < 40          # non nella coda né nel collo
    assert fedelta(p, r) > BOZZA_FEDELE and not schiena_occupata(p)


def test_battito():
    p = smonta(drago()); f = [bozza(p, "volo", i, 8, ARANCIO) for i in range(8)]
    alt = []
    for im, t in f:
        a = np.asarray(im); y = np.nonzero((np.abs(a[..., :3].astype(int) - (230, 130, 45)).max(-1) < 14) & (a[..., 3] > 200))[0].mean()
        alt.append(im.height * (1 + t["sollevato"]) - y)                                # altezza delle ali da terra
        assert t["sollevato"] >= 0 and arancio(im) > 1500        # a metà battito l'ala si vede di taglio
    assert max(alt[0], alt[7]) == max(alt) and int(np.argmin(alt)) in (3, 4) and max(alt) > min(alt) + 150
    assert max(somiglianza(f[i][0], f[(i + 2) % 8][0]) for i in range(8)) < .92
    ferma = bozza(p, "fermo", 0, 1, ARANCIO)[0]
    assert 0 < arancio(ferma) < arancio(f[0][0]) * .5                                    # chiuse


def test_volo_completo(tmp_path, quota):
    f = Fornitore([drago()]); r = genera(tmp_path, f, animazione="volo"); g = r.metadati["generazione"]
    assert len(f.chiamate) == 2 and "wing" not in f.chiamate[0][0] and "keep both wings" in f.chiamate[1][0] and "scales" in f.chiamate[0][0]
    assert f.riferimenti == [0, 1] and "airborne" in f.chiamate[1][0] and "walking on all fours" not in f.chiamate[1][0] and "image 1" not in f.chiamate[1][0]   # niente animale in piedi
    assert g["controlli"]["sinistra"]["difetti_prima"] == {} and g["ali"]["membrana"] == (230, 130, 45)
    assert r.metadati["animazione"]["nome"] == "volo" and "quota" in r.metadati["uso"]
    im = Image.open(r.file["sprite_sheet"].percorso)
    assert all(im.crop((x * 256, y * 256, x * 256 + 256, y * 256 + 256)).getbbox() for x in range(4) for y in range(2))


def test_fermo_ha_le_ali_chiuse(tmp_path, quota):
    f = Fornitore([drago()]); r = genera(tmp_path, f, animazione="fermo")
    assert len(f.chiamate) == 2 and arancio(Image.open(r.file["sprite_sheet"].percorso)) > 50


def test_ali_gia_disegnate_si_riprova_una_volta(tmp_path, quota):
    f = Fornitore([con_ali_gia_disegnate(), drago()]); r = genera(tmp_path, f, animazione="volo")
    assert len(f.chiamate) == 3 and any("riferimento rifatto" in n for n in r.metadati["generazione"]["note"])
    f = Fornitore([con_ali_gia_disegnate()])
    with pytest.raises(RuntimeError, match="ali"):
        genera(tmp_path, f, animazione="volo")
    assert len(f.chiamate) == 2                                                          # si ferma prima di spendere per le pose


@pytest.mark.parametrize("a_terra", [False, True])
def test_coda_lunga_mai_tagliata(a_terra):
    r = drago(a_terra); p = smonta(r); k = p.corpo.width / r.width; x = int(r.width * .74)
    assert p.coda is not None
    prima = (np.asarray(r.crop((x, 0, r.width, r.height)).getchannel("A")) > 100).sum() * k * k
    assert abs((np.asarray(p.coda)[:, int(x * k):, 3] > 100).sum() / prima - 1) < .04


def test_intona_non_inventa_colori():
    from service.creature import intona
    a = Image.new("RGBA", (120, 120), (150, 8, 6, 255)); b = Image.new("RGBA", (120, 120), (170, 40, 50, 255))
    q = np.asarray(intona(a, b)).astype(int)
    assert q[..., 2].max() <= 8 + 1                                                       # il blu quasi assente non si moltiplica: niente viola
