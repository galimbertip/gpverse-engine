"""Ritratti a più età: testo senza traduzioni, ritaglio, controlli, un solo rifacimento. Nessuna chiamata a pagamento."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service.ritratti as P  # noqa: E402
from service.models import RichiestaRitratti as R  # noqa: E402
from service.providers import ImmagineGenerata  # noqa: E402
from service.quota import QuotaEsaurita, Registro, costo_klein4b  # noqa: E402

FONDO, MAGLIA = (110, 130, 155), (176, 178, 180)


def persona(w=512, h=512, tipo=0, capelli=(70, 40, 20), lunghi=False, dx=0, scala=1.0):
    im = Image.new("RGB", (w, h), FONDO); d = ImageDraw.Draw(im); x = w // 2 + dx; k = scala
    cima, collo = 40, 40 + int(330 * k)
    if lunghi:
        d.rounded_rectangle((x - 150 * k, cima, x + 150 * k, h), 90, fill=capelli)
    d.rectangle((x - 45 * k, collo - 90 * k, x + 45 * k, collo + 10), fill=(205, 150, 120))
    d.rounded_rectangle((x - 230, collo, x + 230, h + 60), 60, fill=MAGLIA)
    d.ellipse((x - 100 * k, cima, x + 100 * k, cima + 200 * k), fill=capelli)
    d.ellipse((x - 90 * k, cima + 45 * k, x + 90 * k, cima + 270 * k), fill=(224, 172, 140))
    rng = np.random.default_rng(tipo)                      # lineamenti diversi per ogni "età"
    for _ in range(26):
        a, b = int(rng.integers(-70, 60)), int(rng.integers(70, 230)); d.ellipse((x + a * k, cima + b * k, x + (a + 34) * k, cima + (b + 20) * k), fill=tuple(int(v) for v in rng.integers((120, 60, 40), (240, 190, 160))))
    return im.filter(ImageFilter.GaussianBlur(1))


def tavola(celle, n=4):
    cx, cy = P.GRIGLIE[n]; w, h = 1024 // cx, 1024 // cy; t = Image.new("RGB", (1024, 1024), FONDO)
    for i, c in enumerate(celle):
        t.paste(c.crop(((c.width - w) // 2, 0, (c.width - w) // 2 + w, h)) if c.size != (w, h) else c, (i % cx * w, i // cx * h))
    return t


BUONA = lambda: tavola([persona(tipo=1, scala=.9), persona(tipo=2), persona(tipo=3, dx=20), persona(tipo=4, capelli=(225, 225, 222))])     # noqa: E731
UGUALE = lambda: tavola([persona(tipo=5)] * 4)     # noqa: E731


class Fornitore:
    nome = "finto"

    def __init__(self, *tavole):
        self.tavole, self.chiamate = list(tavole), []

    def testo(self, *a, **k):
        raise AssertionError("i ritratti non devono passare dal modello di testo")

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, w, h, seed, riferimenti)); im = self.tavole[len(self.chiamate) - 1]
        if isinstance(im, Exception):
            raise im
        return ImmagineGenerata(im, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture(autouse=True)
def quota(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000); monkeypatch.setattr(P, "REGISTRO", r)
    return r


def test_testo_dice_ogni_eta_nel_suo_riquadro():
    t = P.prompt_ritratti(R(sesso="uomo", capelli="neri", segni=["barba", "lentiggini"]))
    i = [t.index(x) for x in ("Top left panel: a 8 year old little boy", "Top right panel: a 18 year old young man", "Bottom left panel: a 42 year old man", "Bottom right panel: a 72 year old elderly grandfather")]
    assert i == sorted(i) and "freckles" in t and "white hair" in t[i[3]:]
    assert "beard" not in t[i[0]:i[2]] and "beard" in t[i[2]:i[3]]


def test_donna_senza_barba_e_nonna():
    t = P.prompt_ritratti(R(sesso="donna", taglio="lisci_lunghi", segni=["barba", "occhiali"]))
    assert "beard" not in t and "glasses" in t and "grandmother" in t and "little girl" in t and " man" not in t


@pytest.mark.parametrize("eta", [[], [8, 8], [40, 20], [0], [99], [1, 2, 3, 4, 5]])
def test_eta_sbagliate(eta):
    with pytest.raises(ValidationError):
        R(sesso="uomo", eta=eta)


@pytest.mark.parametrize("scala,dx,lunghi", [(1, 0, False), (.8, 30, False), (1, -25, True), (.85, 10, True)])
def test_ritaglio_stessa_misura(scala, dx, lunghi):
    q, d = P.ritaglia_ritratto(persona(scala=scala, dx=dx, lunghi=lunghi), 256)
    assert q.size == (256, 256) and d["trovata"] and .84 < d["spalle"] < .95
    a = np.asarray(q).astype(int); pelle = (abs(a - (224, 172, 140)).sum(axis=2) < 40)[60:190]; xs = np.nonzero(pelle.any(axis=0))[0]
    assert abs((xs[0] + xs[-1]) / 2 - 128) < 14


def test_consegna_completa(tmp_path):
    f = Fornitore(BUONA()); r = P.generate_portraits(R(sesso="uomo", seed=3), f, tmp_path); g = r.metadati["generazione"]
    assert len(f.chiamate) == 1 and g["difetti"] == [] and g["neuroni"] == pytest.approx(104.2, .1)
    assert {f"eta_{e}{s}" for e in (8, 18, 42, 72) for s in ("", "_webp")} | {"foglio", "anteprima", "json"} == set(r.file)
    assert Image.open(r.file["eta_8_webp"].percorso).format == "WEBP" and r.file["eta_8_webp"].byte < 20000
    m = json.loads(Path(r.file["json"].percorso).read_text(encoding="utf-8")); assert [x["eta"] for x in m["ritratti"]] == [8, 18, 42, 72]
    from service.consegna import con_dati
    assert con_dati(r).file["eta_8_webp"].tipo == "image/webp"


def test_stessa_eta_ripetuta_si_rifa_una_volta(tmp_path):
    f = Fornitore(UGUALE(), BUONA()); r = P.generate_portraits(R(sesso="uomo", seed=3), f, tmp_path)
    assert len(f.chiamate) == 2 and r.metadati["generazione"]["difetti"] == [] and "real child" in f.chiamate[1][0]
    f = Fornitore(UGUALE(), UGUALE()); r = P.generate_portraits(R(sesso="uomo", seed=3), f, tmp_path)
    assert len(f.chiamate) == 2 and any("ripetuto" in d for d in r.metadati["generazione"]["difetti"])


def test_vietato_rifare_e_rifacimento_caduto(tmp_path):
    f = Fornitore(UGUALE()); P.generate_portraits(R(sesso="uomo", rifai=False), f, tmp_path); assert len(f.chiamate) == 1
    f = Fornitore(UGUALE(), QuotaEsaurita("finita")); r = P.generate_portraits(R(sesso="uomo"), f, tmp_path)
    assert r.file["eta_8"].byte > 0 and "non riuscito" in r.metadati["generazione"]["note"][0]


def test_anziano_con_capelli_scuri(tmp_path):
    f = Fornitore(tavola([persona(tipo=i) for i in range(1, 5)])); r = P.generate_portraits(R(sesso="uomo", rifai=False), f, tmp_path)
    assert r.metadati["generazione"]["difetti"] == ["72 anni: capelli troppo scuri per l'età"]


@pytest.mark.parametrize("eta", [[30], [10, 60], [10, 30, 60]])
def test_meno_eta(eta, tmp_path):
    n = len(eta); f = Fornitore(tavola([persona(1024 // P.GRIGLIE[n][0] if n < 3 else 512, 1024, tipo=i, capelli=(200, 200, 198)) for i in range(n)], n))
    r = P.generate_portraits(R(sesso="donna", eta=eta, rifai=False, lato=128), f, tmp_path)
    assert [x["eta"] for x in r.metadati["ritratti"]] == eta and r.file["foglio"].larghezza == 128 * n


def test_quota_finita_prima_di_spendere(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "REGISTRO", Registro(tmp_path / "p.json", tetto=150)); f = Fornitore()
    with pytest.raises(QuotaEsaurita):
        P.generate_portraits(R(sesso="uomo"), f, tmp_path)
    assert not f.chiamate


def test_api_e_mcp():
    from fastapi.testclient import TestClient

    import api.main as m
    from mcp_server.server import service_info
    c = TestClient(m.app)
    assert "/v1/generate_portraits" in m.PROTETTI and "/v1/generate_portraits" in c.get("/openapi.json").json()["paths"]
    assert c.get("/v1/stima_ritratti?rifai=false").json()["stima"] == pytest.approx(104.2, .1)
    info = service_info(); assert "generate_portraits" in (info if isinstance(info, dict) else info.fn())["tool"]


def test_pelle_scura_ripetuta_a_ogni_eta():
    p = P.prompt_ritratti(R(sesso="uomo", carnagione="molto_scura", capelli="neri", origine="africana"))
    assert p.count("the same very dark ebony skin") == 5 and "age spots" not in p          # quattro riquadri più la regola generale
    assert all(x in p for x in ("Black African boy", "Black African young man", "Black African man", "elderly Black African grandfather"))
    chiaro = P.prompt_ritratti(R(sesso="uomo"))
    assert "the same fair skin" not in chiaro and "age spots" in chiaro and "African" not in chiaro


def test_pelle_troppo_chiara_e_un_difetto():
    chiaro, scuro = Image.new("RGB", (256, 256), (224, 172, 140)), Image.new("RGB", (256, 256), (96, 62, 44)); d = [{"trovata": True}]
    assert P.difetti_ritratti([chiaro], d, [20], "molto_scura") == ["20 anni: pelle troppo chiara rispetto alla richiesta"]
    assert not P.difetti_ritratti([scuro], d, [20], "molto_scura") and not P.difetti_ritratti([chiaro], d, [20], "chiara")
