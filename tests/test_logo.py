"""Loghi: scritte vettoriali, disposizioni, versioni a un colore, percorso completo con un modello finto. Nessuna chiamata a pagamento."""
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service.logo as L  # noqa: E402
from service.models import RichiestaLogo  # noqa: E402
from service.providers import ImmagineGenerata  # noqa: E402
from service.quota import QuotaEsaurita, Registro, costo_klein4b  # noqa: E402
from service.scritte import CARATTERI, dividi, scegli_carattere, scritta  # noqa: E402
from service.tema import contrasto  # noqa: E402


def leone():
    im = Image.new("RGBA", (400, 400)); d = ImageDraw.Draw(im)
    d.ellipse((10, 10, 390, 390), fill=(200, 110, 20, 255), outline=(40, 20, 10, 255), width=12)
    d.ellipse((90, 90, 310, 310), fill=(250, 200, 80, 255), outline=(40, 20, 10, 255), width=10); d.ellipse((140, 160, 170, 190), fill=(20, 20, 20, 255)); d.ellipse((230, 160, 260, 190), fill=(20, 20, 20, 255))
    return im


class Fornitore:
    nome = "finto-logo"

    def __init__(self, vuoti=0):
        self.vuoti, self.prompt = vuoti, []

    def testo(self, sistema, utente, max_token=300):
        return "a golden lion head"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.prompt.append(prompt); im = Image.new("RGB", (w, h), (0, 255, 0))
        if len(self.prompt) > self.vuoti:
            s = leone().resize((700, 700)); im.paste(s, (162, 162), s)
        return ImmagineGenerata(im, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def quota(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000); monkeypatch.setattr(L, "REGISTRO", r)
    return r


def apri(r, n):
    return Image.open(r.file[n].percorso)


@pytest.mark.parametrize("c", list(CARATTERI))
def test_ogni_carattere_ha_gli_accenti(c):
    s = scritta("Perché l'Età è più là, Ùlì & Tòto! 0123456789", c, 200)
    assert s.larghezza > 1000 and 100 < s.altezza < 320 and s.tracciato.startswith("M")
    assert (Path(L.__file__).parent / "caratteri" / f"{CARATTERI[c][0]}.LICENZA.txt").read_text(encoding="utf-8").count("SIL Open Font License")


def test_segno_mancante_detto_prima_di_spendere(tmp_path, quota):
    f = Fornitore()
    with pytest.raises(ValueError, match="漢"):
        L.generate_logo(RichiestaLogo(nome="Drago 漢", simbolo="testa di drago"), fornitore=f, cartella=tmp_path)
    assert f.prompt == []


def test_scelte_automatiche():
    assert dividi("Leoni di San Marco") == ["Leoni di", "San Marco"] and dividi("Drago") == ["Drago"]
    assert scegli_carattere("auto", "squadra di calcio") == "sportivo" and scegli_carattere("auto", "gioco fantasy") == "fantasy" and scegli_carattere("pixel", "calcio") == "pixel"
    C = L.scegli_colori(None, ["#1fa34a", "#ffc93c"]); assert (C.primo, C.accento) == ("#1fa34a", "#ffc93c")
    assert contrasto(C.scuro, "#ffffff") > 9


@pytest.mark.parametrize("disp", ["verticale", "orizzontale", "stemma", "scritta"])
@pytest.mark.parametrize("effetto", ["rilievo", "piatto"])
def test_nulla_esce_dal_foglio(disp, effetto):
    C = L.scegli_colori(leone(), None)
    for tinta in (None, "#111016"):
        t = L.disponi_logo(disp, leone(), "Leoni di San Marco", "dal 1899", "sportivo", effetto, C, tinta=tinta)
        a = np.asarray(L._png(t.svg, t.w, t.h, 700).getchannel("A"))
        assert (a > 60).mean() > .05 and max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()) < 60


def test_un_colore_solo():
    C = L.scegli_colori(leone(), None)
    for disp in ("verticale", "stemma"):
        t = L.disponi_logo(disp, leone(), "Leoni", None, "gioioso", "rilievo", C, tinta="#ffffff")
        a = np.asarray(L._png(t.svg, t.w, t.h, 600)); assert a[a[..., 3] > 200][:, :3].min() > 250
    m = np.asarray(L.monocromo(leone(), "#000000"))[..., 3]
    assert m[175, 155] < 40 and m[200, 60] > 200                                # occhi vuoti, criniera piena
    nero = leone(); nero = Image.composite(Image.new("RGBA", nero.size, (20, 20, 24, 255)), nero, nero.getchannel("A"))
    assert np.asarray(L.monocromo(nero, "#000000"))[..., 3].max() > 200          # un simbolo tutto nero non sparisce


def test_simbolo_scuro_a_un_colore():
    im = Image.new("RGBA", (500, 500)); d = ImageDraw.Draw(im)
    d.ellipse((10, 10, 490, 490), fill=(10, 20, 120, 255)); d.ellipse((60, 40, 440, 200), fill=(20, 60, 150, 255)); d.ellipse((150, 150, 350, 350), fill=(250, 210, 20, 255))
    nero, bianco = (np.asarray(L.monocromo(im, c))[..., 3] for c in ("#111016", "#ffffff"))
    assert nero[420, 250] > 240 and nero[100, 250] > 240 and nero[250, 250] < 15        # criniera stampata, muso vuoto
    assert bianco[250, 250] > 240 and bianco[420, 250] < 15 and bianco[250, 13] > 200   # muso pieno e bordo della sagoma
    for m in (nero, bianco):
        assert ((m > 25) & (m < 230)).mean() < .03                                      # niente grigi


@pytest.mark.parametrize("simbolo,vince", [("testa di leone dorata", True), ("testa di leone", False)])
def test_colore_descritto_vince_sulla_palette(tmp_path, quota, simbolo, vince):
    f = Fornitore(); f.testo = lambda *a, **k: "a golden lion head" if vince else "a lion head"
    r = L.generate_logo(RichiestaLogo(nome="Leoni", simbolo=simbolo, palette=["#1d4ed8", "#ffc93c"], seed=1), fornitore=f, cartella=tmp_path)
    assert ("#1d4ed8" in f.prompt[0].lower()) is not vince and r.metadati["colori"]["primo"] == "#1d4ed8"


def test_scritta_leggibile_sullo_scuro():
    C = L.Colori("#5a3010", "#d11e08", "#231714")
    t = L.disponi_logo("scritta", None, "Studio", None, "moderno", "piatto", C, su="#15141c")
    assert contrasto(re.search(r'fill="(#\w{6})"', t.svg).group(1), "#15141c") >= 4.5


def test_sola_scritta_gratis(tmp_path, quota):
    r = L.generate_logo(RichiestaLogo(nome="Perché No", motto="un gioco"), cartella=tmp_path)
    assert r.metadati["generazione"]["neuroni"] == 0 and L.stima_neuroni_logo(RichiestaLogo(nome="A")) == 0
    assert {"logo", "logo_bianco", "logo_nero", "logo_svg", "icona", "icona_32", "anteprima", "json"} <= set(r.file) and "simbolo" not in r.file
    assert max(apri(r, "logo").size) > 1800 and apri(r, "icona").size == (1024, 1024) and apri(r, "icona").mode == "RGB"
    assert "<text" not in Path(r.file["logo_svg"].percorso).read_text(encoding="utf-8")


def test_simbolo_pronto_gratis(tmp_path, quota):
    p = tmp_path / "s.png"; leone().save(p); f = Fornitore()
    r = L.generate_logo(RichiestaLogo(nome="Leoni", immagine_simbolo=str(p), contesto="squadra di calcio"), fornitore=f, cartella=tmp_path)
    assert f.prompt == [] and r.metadati["disposizione"] == "stemma" and r.metadati["generazione"]["neuroni"] == 0


def test_simbolo_trasparente_resta_intatto(tmp_path, quota):
    im = leone(); ImageDraw.Draw(im).ellipse((180, 220, 220, 260), fill=(0, 0, 0, 0)); p = tmp_path / "s.png"; im.save(p)         # un buco vero, che il ritaglio automatico non saprebbe
    r = L.generate_logo(RichiestaLogo(nome="Leoni", immagine_simbolo=str(p)), cartella=tmp_path)
    a = np.asarray(apri(r, "simbolo"))[..., 3]
    assert a[230, 190] == 0 and a[100, 190] == 255 and "fondo del simbolo tolto" not in r.metadati["generazione"]["note"]


def test_percorso_con_il_modello(tmp_path, quota):
    f = Fornitore(vuoti=1)
    r = L.generate_logo(RichiestaLogo(nome="Leoni FC", simbolo="testa di leone dorata", seed=4), fornitore=f, cartella=tmp_path); g = r.metadati["generazione"]
    assert len(f.prompt) == 2 and "simbolo rifatto" in g["note"] and g["difetti"] == [] and "no letters" in f.prompt[0] and "Leoni" not in f.prompt[0]
    assert g["neuroni"] <= L.stima_neuroni_logo(RichiestaLogo(nome="x", simbolo="testa di leone dorata"))
    with pytest.raises(RuntimeError):
        L.generate_logo(RichiestaLogo(nome="Leoni", simbolo="testa di leone"), fornitore=Fornitore(vuoti=9), cartella=tmp_path)


def test_quota_finita(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "REGISTRO", Registro(tmp_path / "q.json", tetto=50)); f = Fornitore()
    with pytest.raises(QuotaEsaurita):
        L.generate_logo(RichiestaLogo(nome="Leoni", simbolo="testa di leone"), fornitore=f, cartella=tmp_path)
    assert f.prompt == []


def test_api(tmp_path, quota, monkeypatch):
    from fastapi.testclient import TestClient
    import api.main as m
    monkeypatch.setattr(m, "CHIAVE", None, raising=False); monkeypatch.delenv("GPVERSE_CHIAVE", raising=False)
    c = TestClient(m.app)
    assert c.get("/v1/stima_logo").json()["stima"] == 0 and c.get("/v1/stima_logo", params={"simbolo": "testa di leone"}).json()["stima"] > 200
    assert "/v1/generate_logo" in m.PROTETTI and "/v1/generate_logo" in c.get("/openapi.json").json()["paths"]
