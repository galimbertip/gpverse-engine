"""Illustrazioni: titolo nella zona libera, controlli, personaggi come riferimento, titolo gratis. Nessuna chiamata a pagamento."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service.illustrazioni as I  # noqa: E402
from service.models import RichiestaIllustrazione as R  # noqa: E402
from service.providers import ImmagineGenerata  # noqa: E402
from service.quota import QuotaEsaurita, Registro, costo_klein4b  # noqa: E402


def scena(w=1344, h=768, libero="alto", cielo=(40, 70, 150)):
    """Metà tranquilla e metà piena di disegno."""
    im = Image.new("RGB", (w, h), cielo); d = ImageDraw.Draw(im); rng = np.random.default_rng(1)
    for _ in range(260):
        x, y = int(rng.integers(0, w)), int(rng.integers(h // 2, h) if libero == "alto" else rng.integers(0, h // 2))
        d.ellipse((x, y, x + 50, min(y + 50, h if libero == "alto" else h // 2)) if min(y + 50, h if libero == "alto" else h // 2) > y else (x, y, x + 1, y + 1), fill=tuple(int(v) for v in rng.integers(0, 255, 3)))
    return im


class Fornitore:
    nome = "finto"

    def __init__(self, vuote=0, cade_a=99):
        self.vuote, self.cade_a, self.chiamate = vuote, cade_a, []

    def testo(self, sistema, utente, max_token=300):
        return "a soccer player celebrating under the stand at night"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, w, h, seed, riferimenti))
        if len(self.chiamate) >= self.cade_a:
            raise QuotaEsaurita("finita")
        im = Image.new("RGB", (w, h), (90, 90, 90)) if len(self.chiamate) <= self.vuote else scena(w, h)
        return ImmagineGenerata(im, "finto", seed, prompt, w, h, costo_klein4b(w, h))


@pytest.fixture
def quota(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000); monkeypatch.setattr(I, "REGISTRO", r)
    return r


def test_formati_allo_stesso_costo():
    for w, h in I.FORMATI.values():
        assert w % 16 == h % 16 == 0 and max(w, h) <= 1536 and costo_klein4b(w, h) == costo_klein4b(512, 512)
    assert I.stima_neuroni_illustrazione(R(immagine="x.png", titolo="Ciao")) == 0


@pytest.mark.parametrize("libero", ["alto", "basso"])
def test_titolo_nella_zona_libera(libero):
    assert I.posizione_titolo(scena(libero=libero), .5, .25)[0] == libero
    assert I.posizione_titolo(scena(libero=libero), .5, .25, "centro")[0] == "centro"


@pytest.mark.parametrize("formato", list(I.FORMATI))
@pytest.mark.parametrize("effetto", ["rilievo", "piatto"])
def test_titolo_intero_e_misure_uguali(formato, effetto):
    w, h = (v // 2 for v in I.FORMATI[formato]); q = scena(w, h)
    con, solo, svg, d = I.metti_titolo(q, "La leggenda di San Marco", "capitolo primo", "sportivo", effetto, ["#1d4ed8"])
    assert con.size == solo.size == (w * 2, h * 2) and "<text" not in svg
    a = np.asarray(solo.getchannel("A")); ys, xs = np.nonzero(a > 40)
    assert xs.min() > w * .04 and xs.max() < w * 1.96 and ys.min() > h * .03 and ys.max() < h * 1.97          # mai a filo del bordo
    assert d["x"] - 3 <= xs.min() and xs.max() <= d["x"] + d["larghezza"] + 3 and d["y"] - 3 <= ys.min() and ys.max() <= d["y"] + d["altezza"] + 3


def test_titolo_piatto_leggibile_anche_sul_bianco():
    q = scena(672, 384, cielo=(250, 250, 250))
    _, _, _, d = I.metti_titolo(q, "Studio", None, "moderno", "piatto", ["#1d4ed8"])
    assert d["velo"] > 0 and d["contrasto"] >= 4.5
    assert I.metti_titolo(scena(672, 384, cielo=(10, 12, 30)), "Studio", None, "moderno", "piatto", ["#1d4ed8"])[3]["velo"] == 0


def test_titolo_piatto_su_fondo_confuso():
    q = scena(672, 384, cielo=(10, 12, 30)); ImageDraw.Draw(q).rectangle((0, 90, 672, 130), fill=(240, 240, 240))
    d = I.metti_titolo(q, "Studio", "una storia di calcio", "moderno", "piatto", None, "alto")[3]
    assert d["velo"] >= .4 and d["contrasto"] >= 4.5                              # una sola riga chiara, sotto il sottotitolo, basta a chiedere il velo


def test_titolo_non_copre_mai_il_viso():
    """Caso vero: giocatore che salta con la testa nel cielo, coriandoli ovunque, prato libero in basso."""
    q = Image.new("RGB", (1344, 768), (16, 26, 62)); d = ImageDraw.Draw(q); rng = np.random.default_rng(2)
    d.rectangle((0, 650, 1344, 768), fill=(70, 130, 70))
    d.ellipse((560, 60, 640, 190), fill=(205, 140, 85)); d.line((420, 40, 560, 220), fill=(205, 140, 85), width=44); d.line((640, 220, 830, 90), fill=(205, 140, 85), width=44)
    d.rectangle((520, 190, 680, 400), fill=(240, 240, 240)); d.rectangle((510, 400, 670, 500), fill=(20, 20, 20))
    for _ in range(140):
        x, y = int(rng.integers(0, 1330)), int(rng.integers(0, 640)); d.rectangle((x, y, x + 8, y + 8), fill=tuple(int(v) for v in rng.integers(60, 255, 3)))
    zona, x, y = I.posizione_titolo(q, .62, .12); assert zona == "basso"
    dd = I.metti_titolo(q, "Notte allo stadio", None, "sportivo", "rilievo")[3]
    assert not (dd["y"] < 380 and dd["x"] < 1280 and dd["x"] + dd["larghezza"] > 1120)


def test_titolo_evita_personaggi_e_pali():
    q = Image.new("RGB", (1344, 768), (10, 12, 40)); d = ImageDraw.Draw(q); d.rectangle((0, 380, 1344, 768), fill=(0, 200, 0))
    d.rectangle((840, 30, 960, 120), fill="white"); d.rectangle((890, 120, 910, 420), fill=(90, 120, 150))             # riflettore in alto a destra
    d.ellipse((560, 420, 640, 720), fill=(240, 240, 240)); d.ellipse((220, 560, 400, 700), fill=(130, 70, 20))          # giocatore e cane in basso
    zona, x, y = I.posizione_titolo(q, .5, .2)
    assert zona == "alto" and (x + .5) * 1344 < 845
    assert I.posizione_titolo(Image.new("RGB", (1344, 768)), .5, .2)[1] == .25                                          # senza ostacoli resta al centro


def test_velo_di_lato_non_copre_i_personaggi():
    q = Image.new("RGB", (1344, 768), (230, 230, 230)); ImageDraw.Draw(q).ellipse((250, 440, 420, 740), fill=(200, 30, 30))
    con, _, _, d = I.metti_titolo(q, "Il campione", None, "moderno", "piatto", None, "basso")
    if d["x"] > 900:
        assert d["velo"] > 0 and con.getpixel((540, 1180))[0] > 195
    assert I._coperto(q, d["x"] / 2688, d["y"] / 1536, d["larghezza"] / 2688, d["altezza"] / 1536) < .1


def test_verde_brillante_conta_come_chiaro():
    q = scena(672, 384, cielo=(0, 205, 0)); ImageDraw.Draw(q).ellipse((250, 30, 300, 80), fill=(130, 70, 20))
    assert I.metti_titolo(q, "Studio", None, "moderno", "piatto", None, "alto")[3]["velo"] > 0


def test_colore_del_titolo_si_stacca():
    q = scena(cielo=(0, 170, 0)); c = I.colori_titolo(q, None, (.2, .05, .6, .3)).primo
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5)); assert (r ** 2 + (g - 170) ** 2 + b ** 2) ** .5 > 140
    assert I.colori_titolo(q, ["#00aa00"], (.2, .05, .6, .3)).primo == "#00aa00"  # un colore chiesto si rispetta


def test_bande_tolte():
    q = scena(); n = q.copy(); d = ImageDraw.Draw(n); d.rectangle((0, 0, 1344, 60), fill="black"); d.rectangle((0, 708, 1344, 768), fill="black")
    p, quota_b = I.togli_bande(n); a = np.asarray(p)
    assert p.size == q.size and .1 < quota_b < .2 and a[0].mean() > 30 and a[-1].mean() > 30
    assert I.togli_bande(q)[1] == 0 and I.togli_bande(scena(cielo=(18, 24, 70)))[1] == 0                      # un cielo notturno non è una banda


def test_personaggi_come_riferimento(tmp_path, quota):
    pg = Image.new("RGBA", (300, 500)); ImageDraw.Draw(pg).ellipse((100, 50, 200, 450), fill=(200, 30, 30, 255)); p = tmp_path / "pg.png"; pg.save(p)
    st = tmp_path / "st.png"; scena(300, 200).save(st); f = Fornitore()
    r = I.generate_illustration(R(descrizione="un calciatore esulta sotto la curva di notte", soggetti=[str(p), str(p)], riferimento_stile=str(st), titolo="Notte allo stadio", seed=3), fornitore=f, cartella=tmp_path)
    prompt, w, h, seed, refs = f.chiamate[0]
    assert (w, h, seed, len(refs)) == (1344, 768, 3, 3) and refs[0].mode == "RGB" and refs[0].getpixel((2, 2)) == (214, 214, 214) and refs[0].width < 160
    assert "Image 0 shows the first character" in prompt and "Image 1 shows the second character" in prompt and "style of image 2" in prompt and "upper third" in prompt and "below that empty upper band" in prompt and "same shirt number" in prompt and "blank bands" in prompt
    assert "Notte allo" not in prompt and "night sky" in prompt and r.metadati["soggetti"] == 2
    assert {"illustrazione", "con_titolo", "titolo", "titolo_svg", "anteprima", "json"} <= set(r.file) and (r.file["con_titolo"].larghezza, r.file["illustrazione"].larghezza) == (2688, 1344)
    assert r.metadati["generazione"]["neuroni"] <= I.stima_neuroni_illustrazione(R(descrizione="un calciatore esulta sotto la curva di notte", soggetti=["a", "b"]))


def test_varianti_e_rifacimento(tmp_path, quota):
    f = Fornitore(vuote=1)
    r = I.generate_illustration(R(descrizione="una foresta", varianti=2, seed=8, formato="quadrato"), fornitore=f, cartella=tmp_path)
    assert [c[3] for c in f.chiamate] == [8, 58, 9] and "illustrazione_2" in r.file and "con_titolo" not in r.file and "third of the picture" not in f.chiamate[0][0]
    f = Fornitore(cade_a=2)                                                       # la quota finisce a metà: la prima si consegna
    r = I.generate_illustration(R(descrizione="una foresta", varianti=3), fornitore=f, cartella=tmp_path)
    assert r.metadati["varianti"] == 1 and any("non riuscita" in n for n in r.metadati["generazione"]["note"])
    with pytest.raises(RuntimeError):
        I.generate_illustration(R(descrizione="una foresta"), fornitore=Fornitore(vuote=9), cartella=tmp_path)


def test_titolo_gratis_su_immagine_fatta(tmp_path, quota):
    p = tmp_path / "s.png"; scena(800, 500).save(p); f = Fornitore()
    r = I.generate_illustration(R(immagine=str(p), titolo="Perché No"), fornitore=f, cartella=tmp_path)
    assert f.chiamate == [] and r.metadati["generazione"]["neuroni"] == 0 and r.file["con_titolo"].larghezza == 1600


def test_errori_prima_di_spendere(tmp_path, quota, monkeypatch):
    f = Fornitore()
    for k in (dict(descrizione="una foresta", titolo="漢"), dict(descrizione="una foresta", soggetti=[str(tmp_path / "manca.png")])):
        with pytest.raises((ValueError, OSError)):
            I.generate_illustration(R(**k), fornitore=f, cartella=tmp_path)
    monkeypatch.setattr(I, "REGISTRO", Registro(tmp_path / "q2.json", tetto=50))
    with pytest.raises(QuotaEsaurita):
        I.generate_illustration(R(descrizione="una foresta"), fornitore=f, cartella=tmp_path)
    assert f.chiamate == []
    for k in ({}, dict(immagine="a.png"), dict(descrizione="una foresta", sottotitolo="x"), dict(descrizione="una foresta", soggetti=["a"] * 4)):
        with pytest.raises(ValidationError):
            R(**k)


def test_api(monkeypatch):
    from fastapi.testclient import TestClient
    import api.main as m
    monkeypatch.delenv("GPVERSE_CHIAVE", raising=False); c = TestClient(m.app)
    assert c.get("/v1/stima_illustrazione").json()["stima"] > 200 and c.get("/v1/stima_illustrazione", params={"soggetti": 9}).status_code == 422
    assert "/v1/generate_illustration" in m.PROTETTI and "/v1/generate_illustration" in c.get("/openapi.json").json()["paths"]
