"""Prove di generate_creature con un fornitore finto: colora le sagome guida come un cane (nessuna chiamata a Cloudflare)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.creature import generate_creature, separa_griglia, stima_neuroni_creatura  # noqa: E402
from service.models import RichiestaCreatura  # noqa: E402
from service.pose_animali import Corpo, foglio_guida, fotogrammi_fermi, guarda_a_destra, manichino, misura_corpo, somiglianza, troppe_zampe  # noqa: E402
from service.providers.base import ImmagineGenerata  # noqa: E402
from service.quota import QuotaEsaurita, Registro, costo_klein4b  # noqa: E402

VERDE = (0, 255, 0)


def tingi(img):
    """Dal grigio della sagoma al pelo marrone, lasciando fondo e contorni."""
    a = np.asarray(img.convert("RGB")).astype(int)
    grigio = np.abs(a - a.mean(-1, keepdims=True)).max(-1) < 14
    m = grigio & (a.mean(-1) > 60)
    a[m] = (a[m] * [.80, .52, .30]).astype(int)
    return Image.fromarray(a.astype(np.uint8))


class FornitoreCreature:
    nome = "finto-creature"

    def __init__(self, guasto=None, quota_dopo=99, rif_a_destra=False, corpo=Corpo()):
        self.guasto, self.quota_dopo, self.rif_a_destra, self.corpo, self.chiamate = guasto, quota_dopo, rif_a_destra, corpo, []

    def testo(self, sistema, utente, max_token=300):
        return "a brown dog with a red collar"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        if len(self.chiamate) >= self.quota_dopo:
            raise QuotaEsaurita("finita")
        self.chiamate.append((prompt, w, h, seed, len(riferimenti or [])))
        if "pose guide" not in prompt:
            f = foglio_guida("fermo", "sinistra", [0], 1, VERDE, self.corpo, 768)
            img = Image.new("RGB", (w, h), VERDE); img.paste(f, ((w - 768) // 2, 0))
            img = ImageOps.mirror(img) if self.rif_a_destra else img
        else:
            img = riferimenti[0].copy()
            assert img.size == (w, h), "la guida deve avere la stessa disposizione del foglio chiesto"
            if self.guasto and len(self.chiamate) == 2:
                img = self.guasto(img)
        return ImmagineGenerata(tingi(img), "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def quota(tmp_path, monkeypatch):
    import service.creature as c
    r = Registro(tmp_path / "q.json", tetto=9000); monkeypatch.setattr(c, "REGISTRO", r)
    return r


def genera(tmp_path, f, **kw):
    return generate_creature(RichiestaCreatura(descrizione="cane marrone con collare rosso", seed=3, **kw), fornitore=f, cartella=tmp_path)


def celle(r):
    s = Image.open(r.file["sprite_sheet"].percorso); c = r.metadati["foglio"]["cella"]["w"]
    return [[s.crop((x * c, y * c, x * c + c, y * c + c)) for x in range(s.width // c)] for y in range(s.height // c)]


def test_corsa_di_lato(tmp_path, quota):
    f = FornitoreCreature()
    r = genera(tmp_path, f)
    assert len(f.chiamate) == 2 and f.chiamate[1][1:3] == (1024, 1024) and f.chiamate[1][4] == 2
    m = r.metadati
    assert [a["nome"] for a in m["angolazioni"]] == ["sinistra", "destra"] and m["animazione"]["pixel_per_ciclo"] > 0
    assert m["generazione"]["controlli"]["sinistra"]["difetti"] == {}
    righe = celle(r)
    assert all(somiglianza(a, b) > .9 for a, b in zip([ImageOps.mirror(x) for x in righe[0]], righe[1]))
    # raccolto e disteso sono in volo, gli altri due appoggiano sull'ancora
    y = m["foglio"]["ancora"]["y"]
    basso = [q.getchannel("A").point(lambda v: 255 * (v > 100)).getbbox()[3] for q in righe[0]]
    assert abs(basso[1] - y) <= 2 and abs(basso[3] - y) <= 2 and basso[0] < y - 4 and basso[2] < y - 4
    assert {"sprite_sheet", "riferimento", "anteprima", "anteprima_gif", "json"} <= set(r.file)
    json.loads(Path(r.file["json"].percorso).read_text(encoding="utf-8"))


def test_quattro_viste_e_specchio_del_trotto(tmp_path, quota):
    f = FornitoreCreature()
    r = genera(tmp_path, f, angolazioni=4)
    assert len(f.chiamate) == 4 and [c[1:3] for c in f.chiamate[1:]] == [(1024, 512), (1024, 1024), (1024, 512)]
    righe = celle(r)
    for k in (0, 3):
        assert somiglianza(ImageOps.mirror(righe[k][0]), righe[k][2]) > .9
    assert r.metadati["generazione"]["controlli"]["fronte"]["andatura"] == "trotto"
    assert r.metadati["generazione"]["neuroni"] <= stima_neuroni_creatura(RichiestaCreatura(descrizione="stima", angolazioni=4))


def test_fermo_costa_una_sola_immagine_e_respira(tmp_path, quota):
    f = FornitoreCreature()
    r = genera(tmp_path, f, animazione="fermo")
    assert len(f.chiamate) == 1
    a = celle(r)[0]
    alto = [q.getchannel("A").getbbox()[1] for q in a]
    assert alto[2] < alto[0] and len({q.getchannel("A").getbbox()[3] for q in a}) == 1


def test_otto_fotogrammi_in_due_griglie(tmp_path, quota):
    f = FornitoreCreature()
    r = genera(tmp_path, f, animazione="camminata", fotogrammi=8)
    assert len(f.chiamate) == 3 and r.metadati["foglio"]["colonne"] == 8


def test_verso_sbagliato_si_corregge_gratis(tmp_path, quota):
    def specchia_celle(g):
        o = g.copy()
        for x, y in ((0, 0), (512, 512)):
            o.paste(ImageOps.mirror(g.crop((x, y, x + 512, y + 512))), (x, y))
        return o
    f = FornitoreCreature(specchia_celle, rif_a_destra=True)
    r = genera(tmp_path, f)
    g = r.metadati["generazione"]
    assert len(f.chiamate) == 2 and g["riferimento_specchiato"] and g["controlli"]["sinistra"]["specchiati"] == [0, 3]
    assert g["controlli"]["sinistra"]["difetti"] == {}


def test_pose_ripetute_e_mancanti_rifatte(tmp_path, quota):
    def ripeti(g):
        o = g.copy(); o.paste(g.crop((0, 0, 512, 512)), (512, 0)); ImageDraw.Draw(o).rectangle((0, 512, 511, 1023), fill=VERDE)
        return o
    f = FornitoreCreature(ripeti)
    r = genera(tmp_path, f)
    i = r.metadati["generazione"]["controlli"]["sinistra"]
    assert set(i["difetti_prima"]) == {"1", "2"} and sorted(i["rifatti"]) == [1, 2] and i["difetti"] == {} and len(f.chiamate) == 4


def test_quota_finita_durante_il_controllo(tmp_path, quota):
    f = FornitoreCreature(lambda g: (ImageDraw.Draw(g).rectangle((0, 0, 511, 511), fill=VERDE), g)[1], quota_dopo=2)
    r = genera(tmp_path, f)
    assert any("quota" in x for x in r.metadati["generazione"]["note"]) and celle(r)[0][0].getbbox()


def test_quota_insufficiente(tmp_path, monkeypatch):
    import service.creature as c
    monkeypatch.setattr(c, "REGISTRO", Registro(tmp_path / "q.json", tetto=50))
    f = FornitoreCreature()
    with pytest.raises(QuotaEsaurita):
        genera(tmp_path, f)
    assert not f.chiamate


def test_proporzioni_misurate():
    for c in (Corpo(), Corpo(.45, .40), Corpo(1.0, .50)):
        m = misura_corpo(manichino("fermo", "sinistra", 0, 1, 200, c)[0])
        assert abs(m.zampa - c.zampa) < .06 and abs(m.torace - c.torace) < .05


def test_sagome_e_controlli():
    for passo in ("corsa", "camminata"):
        g = [manichino(passo, "sinistra", i, 4)[0] for i in range(4)]
        assert not any(troppe_zampe(x) for x in g) and fotogrammi_fermi(g, g) == []
        assert all(guarda_a_destra(ImageOps.mirror(x), x) and not guarda_a_destra(x, x) for x in g)
    f = manichino("fermo", "sinistra", 0, 1)[0].copy(); d = ImageDraw.Draw(f)
    for x in (.38, .5, .62):
        d.rectangle((int(f.width * x), f.height // 2, int(f.width * x) + 12, f.height - 1), fill=(200, 200, 200, 255))
    assert troppe_zampe(f)


def test_griglia_separata_anche_se_spostata():
    g = [manichino("corsa", "sinistra", i, 4, 120)[0] for i in range(4)]
    o = Image.new("RGBA", (1024, 1024))
    for f, p in zip(g, ((30, 90), (560, 60), (90, 540), (600, 600))):
        o.paste(f, p, f)
    fr = separa_griglia(o, 4)
    assert all(somiglianza(a, b) > .92 for a, b in zip(fr, g))


def test_api_protetta_e_stima(monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import app
    monkeypatch.setenv("GPVERSE_CHIAVE", "prova")
    c = TestClient(app)
    assert c.post("/v1/generate_creature", json={"descrizione": "cane"}).status_code == 401
    s = [c.get("/v1/stima_creatura", params=p).json()["stima"] for p in ({"animazione": "fermo"}, {}, {"angolazioni": 4})]
    assert 100 < s[0] < s[1] < s[2] < 900


def test_zampe_rimaste_ferme_riconosciute_e_rifatte(tmp_path, quota):
    from service.pose_animali import zampe_da_fermo
    c = Corpo()
    guide = [manichino("corsa", "sinistra", i, 4, 200, c) for i in range(4)]; rif = manichino("fermo", "sinistra", 0, 1, 200, c)[0]
    giuste = [g for g, _ in guide]
    assert zampe_da_fermo(giuste, guide, rif, c) == [] and zampe_da_fermo([rif, giuste[1], giuste[2], rif], guide, rif, c) == [0, 3]

    def ferma(g):
        o = g.copy(); o.paste(foglio_guida("fermo", "sinistra", [0], 1, VERDE, c, 512), (0, 0))
        return o
    f = FornitoreCreature(ferma)
    i = genera(tmp_path, f).metadati["generazione"]["controlli"]["sinistra"]
    assert "0" in i["difetti_prima"] and i["rifatti"] == [0] and i["difetti"] == {}


def test_la_guida_viene_prima_dell_animale():
    from service.prompts import prompt_creatura_pose
    for n in (1, 2, 4):
        p = prompt_creatura_pose("a brown dog", "cartoon", None, "sinistra", "galoppo", n, "verde", True)
        assert p.startswith("Image 0 shows") and "image 1 (a brown dog)" in p and "style of image 2" in p
