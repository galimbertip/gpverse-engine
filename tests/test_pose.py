"""Sagome guida, controllo delle pose e correzioni nate dalla prima scena d'insieme (senza rete)."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from service.character import generate_character, stima_neuroni  # noqa: E402
from service.models import RichiestaPersonaggio  # noqa: E402
from service.pose import ANGOLO_VISTA, fotogrammi_uguali, gambe_in_piu, larghezza_passo, manichino, riga_manichini  # noqa: E402
from service.prompts import numero_dietro, pubblico_richiesto, togli_usura  # noqa: E402
from service.providers.base import ImmagineGenerata  # noqa: E402
from service.quota import Registro, costo_klein4b  # noqa: E402


@pytest.mark.parametrize("animazione", ["corsa", "camminata"])
def test_le_gambe_si_alternano(animazione):
    m = [manichino(animazione, "sinistra", i, 4, 300) for i in range(4)]
    p = [larghezza_passo(f) for f in m]
    assert min(p[0], p[2]) > max(p[1], p[3]) + 0.18, p
    assert fotogrammi_uguali(m, animazione, "sinistra") == []
    assert fotogrammi_uguali([m[0]] * 4, animazione, "sinistra") == [1, 3], "tutte falcate: da rifare i passaggi"
    assert fotogrammi_uguali([m[1]] * 4, animazione, "sinistra") == [0, 2]
    assert not any(gambe_in_piu(manichino(animazione, v, i, 8, 300)) for v in ANGOLO_VISTA for i in range(8))


def test_manichino_guarda_a_sinistra_e_riga_ordinata():
    f = np.array(manichino("corsa", "sinistra", 1, 4, 300).getchannel("A")) > 100
    basso = np.nonzero(f[int(f.shape[0] * .75):int(f.shape[0] * .85)])[1]
    assert basso.max() > np.nonzero(f[:20])[1].mean() + 40, "il piede sollevato resta dietro, a destra"
    r = np.array(riga_manichini("corsa", "sinistra", [0, 1, 2, 3], 4, (0, 255, 0), 1024))
    pieno = (np.abs(r.astype(int) - (0, 255, 0)).sum(-1) > 60).any(0)
    assert r.shape == (512, 1024, 3) and (np.diff(pieno.astype(int)) == 1).sum() == 4, "quattro figure separate"


def test_tre_gambe():
    a = np.zeros((300, 120, 4), np.uint8); a[:180, 30:90] = 255
    due, tre = a.copy(), a.copy()
    for x in (32, 75): due[180:, x:x + 12] = 255
    for x in (32, 53, 75): tre[180:, x:x + 12] = 255
    assert not gambe_in_piu(Image.fromarray(due)) and gambe_in_piu(Image.fromarray(tre))


class CopiaPose:
    """Disegna come figure le sagome ricevute; `sbaglia` ripete sempre la prima posa di profilo."""
    nome = "finto-solo-test"

    def __init__(self, sbaglia=False): self.chiamate, self.sbaglia = [], sbaglia

    def testo(self, sistema, utente, max_token=300): return "soccer player, striped jersey with number 10"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, len(riferimenti or [])))
        if not riferimenti:
            im = riga_manichini("camminata", "fronte", [1], 4, (0, 255, 0), w, h)
        elif self.sbaglia and "toes pointing left" in prompt and "Single game" not in prompt:
            im = riga_manichini("corsa", "sinistra", [0, 0, 0, 0], 4, (0, 255, 0), w, h)
        else:
            im = riferimenti[-1].resize((w, h)) if w != 512 else Image.new("RGB", (w, h), (0, 255, 0))
            if w == 512:
                im.paste(riferimenti[-1], (128, 0))
        return ImmagineGenerata(im, "finto", seed, prompt, w, h, costo_klein4b(w, h, [(375, 500)] * len(riferimenti or [])))


@pytest.mark.parametrize("sbaglia", [False, True])
def test_corsa_guidata(tmp_path, monkeypatch, sbaglia):
    import service.character as ch
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000))
    f = CopiaPose(sbaglia)
    req = RichiestaPersonaggio(descrizione="calciatore numero 10", animazione="corsa", angolazioni=4, fotogrammi=4, seed=3)
    r = generate_character(req, fornitore=f, cartella=tmp_path)
    righe = [c for c in f.chiamate if "Game sprite sheet" in c[0]]
    assert len(righe) == 3 and all(n == 2 and "Image 1 is only a pose guide" in p for p, n in righe)
    assert not any(re.search(r"\b10\b", p) for p, _ in f.chiamate) and all("completely blank" in p for p, _ in righe), "il numero lo disegna il servizio"
    assert r.metadati["numero_di_maglia"] == "10" and "number 10" in r.metadati["descrizione_modello"]
    corretti = json.loads(Path(r.json_dati.percorso).read_text())["generazione"]["controllo_direzione"]["sinistra"]["fotogrammi_corretti"]
    assert corretti == ({"1": "rigenerato", "3": "rigenerato"} if sbaglia else {}), corretti
    assert (Path(r.json_dati.percorso).parent / "grezzi" / "guida_sinistra_0.png").exists()
    foglio = Image.open(r.sprite_sheet.percorso)
    passi = [larghezza_passo(foglio.crop((i * 128, 128, i * 128 + 128, 256))) for i in range(4)]
    assert min(passi[0], passi[2]) > max(passi[1], passi[3]) + 0.1, passi


def test_stima_con_le_sagome():
    f = lambda a: stima_neuroni(RichiestaPersonaggio(descrizione="calciatore", animazione=a, angolazioni=4, fotogrammi=4))
    assert f("esultanza") < f("corsa") < 1000


def test_pubblico():
    si = ["stadio di notte, tribune piene di pubblico", "stadio gremito", "spalti con i tifosi"]
    no = ["stadio di notte", "stadio vuoto, senza pubblico", "stadio abbandonato dove una volta c'era il pubblico", "stadio senza tifosi"]
    assert all(map(pubblico_richiesto, si)) and not any(map(pubblico_richiesto, no))


def test_pubblico_nel_livello_medio(tmp_path, monkeypatch):
    import service.background as bg
    from service.models import RichiestaSfondo
    from tests.test_sfondi import FornitoreSfondoFinto
    monkeypatch.setattr(bg, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000))
    for d, atteso in (("stadio con tribune piene di pubblico", True), ("stadio di notte", False)):
        r = bg.generate_background(RichiestaSfondo(descrizione=d, tipo="parallasse", livelli=3, seed=1), fornitore=FornitoreSfondoFinto(), cartella=tmp_path)
        p = json.loads(next((tmp_path / r.id).glob("sfondo.json")).read_text())["generazione"]["prompt"]
        assert ["dense cheering crowd" in p[f"livello_{i}"] for i in range(3)] == [False, atteso, False]


def test_usura_e_numero():
    assert togli_usura("porta con rete bianca", "A white soccer goal with a white net, slightly worn and weathered") == "A white soccer goal with a white net"
    assert togli_usura("porta vecchia", "A goal, old and worn") == "A goal, old and worn"
    assert togli_usura("spada", "A sword with a used leather grip, long blade") == "A sword with a used leather grip, long blade"
    assert "number 10 " in numero_dietro("striped jersey with number 10.") and numero_dietro("a knight") == ""


def test_ora_italiana(tmp_path, monkeypatch):
    monkeypatch.setattr(Registro, "prossimo_azzeramento", staticmethod(lambda: datetime(2026, 12, 25, tzinfo=timezone.utc)))
    assert Registro(tmp_path / "q.json", tetto=10).stato()["azzeramento_ora_italiana"] == "25/12 01:00"


def test_stessa_misura():
    from service.pose import stessa_misura
    m = [manichino("corsa", "sinistra", i, 4, 400) for i in range(4)]
    storti = [f.resize((round(f.width * k), round(f.height * k))) for f, k in zip(m, (0.7, 1, 0.8, 1.4))]
    a, b = stessa_misura(m, "corsa", "sinistra"), stessa_misura(storti, "corsa", "sinistra")
    assert all(abs(x.width - y.width) <= 3 and x.height == y.height for x, y in zip(a, b))
    assert len({f.height for f in stessa_misura(storti, "corsa", "retro")}) == 1


def test_piede_sollevato_non_conta_come_falcata():
    m = [manichino("corsa", "sinistra", i, 4, 300) for i in range(4)]
    assert m[1].width > 0.3 * m[1].height and larghezza_passo(m[1]) < 0.25
    for v in ("fronte", "retro"):            # un piede sempre più in alto dell'altro
        for i in range(4):
            a = np.array(manichino("corsa", v, i, 4, 300).getchannel("A")) > 100
            meta = a.shape[1] // 2
            fondo = [np.nonzero(p.any(1))[0].max() for p in (a[:, :meta], a[:, meta:])]
            assert abs(fondo[0] - fondo[1]) > 10, (v, i, fondo)


def test_puntini_nel_cielo():
    from service.imaging import togli_puntini
    a = np.zeros((512, 1024, 4), np.uint8); a[300:] = 255; a[120:300, 40:46] = 255
    b = a.copy(); b[20:24, 40:45] = 255
    assert (np.array(togli_puntini(Image.fromarray(b))) == a).all(), "via il puntino, il palo resta"
    c = a.copy(); c[20:80, 400:500] = 255
    assert (np.array(togli_puntini(Image.fromarray(c))) == c).all(), "un oggetto vero sospeso resta"
