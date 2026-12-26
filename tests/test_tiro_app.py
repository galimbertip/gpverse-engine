"""Tiro ed esultanza guidati, personaggio già pronto, file per collegare le app. Senza rete e senza neuroni."""
import importlib.util
import json
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

RADICE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RADICE), str(RADICE / "tests")]
from test_pose import CopiaPose  # noqa: E402
from service.character import generate_character, stima_neuroni  # noqa: E402
from service.models import RichiestaPersonaggio  # noqa: E402
from service.pose import gambe_in_piu, ha_guida, manichino, salti  # noqa: E402
from service.quota import Registro  # noqa: E402


def sagoma(*a): return np.array(manichino(*a).getchannel("A")) > 100


def test_pose_del_tiro():
    piede = []
    for i in range(4):
        m = sagoma("tiro", "sinistra", i, 4, 300); xs = np.nonzero(m[int(len(m) * .5):int(len(m) * .97)].any(0))[0]; testa = np.nonzero(m[:25].any(0))[0].mean()
        piede.append((testa - xs.min(), xs.max() - testa))
    assert piede[0][1] > piede[0][0] and piede[1][1] > piede[1][0], "caricamento: la gamba è dietro (guarda a sinistra)"
    assert piede[3][0] > piede[2][0] > 40 and piede[3][0] > piede[3][1] * 1.5, "alla fine la gamba è davanti"
    assert not any(gambe_in_piu(manichino(a, v, i, n, 300)) for a, v in (("tiro", "sinistra"), ("esultanza", "fronte")) for n in (4, 6) for i in range(n))


def test_pose_dell_esultanza():
    for i in range(1, 4):
        m = sagoma("esultanza", "fronte", i, 4, 300)
        alto = np.diff(np.concatenate(([0], m[12].astype(int), [0]))); assert (alto == 1).sum() == 2, "in cima ci sono le due mani, non la testa"
    assert salti("esultanza", 4) == [0, .1, .24, 0] and salti("corsa", 4) == [0] * 4
    assert ha_guida("esultanza", "fronte", 4) and not ha_guida("tiro", "fronte", 4) and not ha_guida("salto", "fronte", 4)


@pytest.mark.parametrize("animazione,vista,righe", [("tiro", "lato", 2), ("esultanza", "fronte", 1)])
def test_animazione_per_un_personaggio_gia_pronto(tmp_path, monkeypatch, animazione, vista, righe):
    import service.character as ch
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000))
    rif = tmp_path / "rif.png"; manichino("camminata", "fronte", 1, 4, 460).save(rif)
    f = CopiaPose(); base = dict(descrizione="calciatore numero 10", animazione=animazione, cella=128, seed=3)
    r = generate_character(RichiestaPersonaggio(**base, solo_vista=vista, personaggio=str(rif)), fornitore=f, cartella=tmp_path)
    m = r.metadati; assert m["foglio"]["righe"] == righe and m["personaggio_gia_pronto"] and len(m["animazione"]["salto"]) == 4 and m["generazione"]["modello"] == "finto"
    assert all(n > 0 for _, n in f.chiamate), "il personaggio non va ridisegnato"
    assert "mannequins" in f.chiamate[0][0] and len(f.chiamate) == 1, "una sola chiamata se le pose sono buone"
    assert json.loads(Path(r.json_dati.percorso).read_text())["angolazioni"][0]["nome"] == ("sinistra" if vista == "lato" else "fronte")
    s = lambda **k: stima_neuroni(RichiestaPersonaggio(**base, **k))
    assert s(solo_vista=vista, personaggio="x") < s(solo_vista=vista) - 100 and s(solo_vista=vista) <= s(angolazioni=4)


def test_personaggio_sbagliato_non_spende(tmp_path):
    f = CopiaPose()
    with pytest.raises(Exception):
        generate_character(RichiestaPersonaggio(descrizione="calciatore", personaggio=str(tmp_path / "manca.png")), fornitore=f, cartella=tmp_path)
    assert f.chiamate == []


# ---- file da copiare nelle app
@pytest.fixture(scope="module")
def servizio(tmp_path_factory):
    import os
    import urllib.request
    s = socket.socket(); s.bind(("127.0.0.1", 0)); porta = s.getsockname()[1]; s.close()
    amb = {**os.environ, "GPVERSE_CHIAVE": "prova", "GPVERSE_OUTPUT": str(tmp_path_factory.mktemp("out")), "CF_ACCOUNT_ID": "", "CF_API_TOKEN": "", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(porta), "--log-level", "error"], cwd=RADICE, env=amb)
    url = f"http://127.0.0.1:{porta}"; apri = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(80):
        try:
            apri.open(url + "/", timeout=1); break
        except OSError:
            time.sleep(.25)
    yield {**amb, "GPVERSE_SERVIZIO": url}
    p.terminate(); p.wait(10)


def test_app_python(servizio, tmp_path, monkeypatch):
    for k in ("GPVERSE_SERVIZIO", "GPVERSE_CHIAVE", "NO_PROXY", "no_proxy"):
        monkeypatch.setenv(k, servizio[k])
    sp = importlib.util.spec_from_file_location("gpverse_app", RADICE / "client/gpverse_app.py"); g = importlib.util.module_from_spec(sp); sp.loader.exec_module(g)
    l = g.crea("logo", tmp_path / "logo", nome="Conti Facili", palette=["#1f5fd0", "#ffc93c"])
    assert {"logo", "icona", "icona_192"} <= set(l) and all(Path(p).stat().st_size > 100 for p in l.values())
    assert Path(g.crea("ui_kit", tmp_path / "kit", descrizione="app gestionale blu", icone=["cuore"])["css"]).read_text()
    assert "svg" in g.crea("icon", tmp_path / "ico", nome="moneta")
    with pytest.raises(g.ErroreGrafica) as e:
        g.crea("icon", tmp_path / "ico", nome="xyzq")
    assert e.value.codice == 422 and "disponibil" in str(e.value)
    monkeypatch.setenv("GPVERSE_CHIAVE", "sbagliata")
    with pytest.raises(g.ErroreGrafica) as e:
        g.crea("icon", tmp_path / "ico", nome="moneta")
    assert e.value.codice == 401


@pytest.mark.skipif(not shutil.which("node"), reason="serve Node")
def test_app_node(servizio, tmp_path):
    js = f"import {{crea}} from '{(RADICE / 'client/gpverse_app.mjs').as_uri()}'; const l=await crea('logo','{tmp_path}/l',{{nome:'Conti'}}); let c; try{{await crea('icon','{tmp_path}/l',{{nome:'xyzq'}})}}catch(e){{c=e.codice}} console.log(JSON.stringify([Object.keys(l),c]))"
    r = subprocess.run(["node", "--input-type=module", "-e", js], env=servizio, capture_output=True, text=True, timeout=60); assert r.returncode == 0, r.stderr
    n, c = json.loads(r.stdout); assert "icona" in n and c == 422 and (tmp_path / "l/icona_512.png").stat().st_size > 100


def test_nessuna_chiave_nei_file_da_copiare():
    for f in ("client/gpverse_app.py", "client/gpverse_app.mjs", "COLLEGARE_LE_APP.md"):
        assert not re.search(r"(?i)chiave['\"]?\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}", (RADICE / f).read_text(encoding="utf-8"))


# ---- difetti della prima prova vera
def calciatore(barba=True, braccia_su=False, numero=False):
    from PIL import Image, ImageDraw
    from service.ritocchi import stampa_numero
    im = Image.new("RGBA", (300, 480), (0, 0, 0, 0)); d = ImageDraw.Draw(im); pelle, scuro = (222, 160, 100, 255), (20, 18, 18, 255)
    for s in (-1, 1):
        d.line([(150 + s * 40, 175), (150 + s * 95, 60 if braccia_su else 290)], fill=pelle, width=18); d.rectangle((150 + s * 22 - 12, 300, 150 + s * 22 + 12, 470), fill=(240, 240, 240, 255))
    d.rectangle((140, 120, 160, 160), fill=pelle)
    for x in range(105, 195, 10):
        d.rectangle((x, 155, x + 9, 300), fill=scuro if x % 20 == 5 else (250, 250, 250, 255))
    d.ellipse((115, 60, 185, 125), fill=scuro); d.ellipse((124, 74, 176, 142), fill=pelle)
    if barba:
        d.chord((122, 90, 178, 146), 15, 165, fill=scuro)
    im = im.crop(im.getbbox())
    return stampa_numero(im, "10", "fronte") if numero else im


def test_barba_mancante_anche_a_braccia_alzate():
    from service.ritocchi import barba_mancante
    fr = [calciatore(b, s) for s in (False, True) for b in (True, False)]
    assert barba_mancante(fr, calciatore()) == [1, 3]
    assert barba_mancante(fr, calciatore(False)) == [], "un personaggio senza barba non ne perde una"


def test_il_numero_si_cancella_dal_riferimento():
    from service.ritocchi import cancella_numero
    pulito, con = np.array(calciatore()).astype(int), calciatore(numero=True)
    prima = np.abs(np.array(con).astype(int) - pulito).sum(-1); dopo = np.abs(np.array(cancella_numero(con, "10")).astype(int) - pulito).sum(-1)
    assert (prima > 60).sum() > 300 and (dopo > 60).sum() < (prima > 60).sum() * .08


def test_il_tiro_non_chiede_di_camminare_ne_il_pallone(tmp_path, monkeypatch):
    import service.character as ch
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000))
    visti = []

    class F(CopiaPose):
        def genera(self, prompt, w, h, seed, riferimenti=None):
            visti.append(np.array(riferimenti[0]).astype(int)); return super().genera(prompt, w, h, seed, riferimenti)
    rif = tmp_path / "rif.png"; calciatore(numero=True).save(rif); f = F()
    generate_character(RichiestaPersonaggio(descrizione="calciatore numero 10", animazione="tiro", solo_vista="lato", personaggio=str(rif), cella=96, seed=1), fornitore=f, cartella=tmp_path)
    for p, _ in f.chiamate:
        assert "walking" not in p and "soccer ball" not in p and "no ball" in p
    from service.ritocchi import _collo
    im = np.array(calciatore()); y, x = _collo(im[..., 3] > 100); v = visti[0]; ys, xs = np.nonzero(np.abs(v - (0, 255, 0)).sum(-1) > 100); k = (ys.max() - ys.min() + 1) / len(im)
    cy, cx = int(ys.min() + (y + .15 * (len(im) - y)) * k), int((xs.min() + xs.max()) / 2); z = v[cy - 14:cy + 14, cx - 25:cx + 25]
    assert np.abs(np.diff(z, axis=0)).mean() < 6 < np.abs(np.diff(z, axis=1)).mean(), "dove c'era il numero restano solo le strisce verticali"


def test_ogni_momento_descritto():
    from service.prompts import _F, _L, momento, prompt_fotogramma, vista_per
    assert len({momento("tiro", i, 4) for i in range(4)}) == 4 and momento("corsa", 0, 4) == "" and "walking" in vista_per(_L, "corsa") and "walking" not in vista_per(_F, "esultanza")
    assert "straight in front" in prompt_fotogramma("player", "cartoon", None, _L, "tiro", 3, 4, manichino=True)


# ---- difetti della seconda prova vera
def test_numero_perso_dalla_traduzione():
    from service.ritocchi import numero_ritrovato, separa_numero
    t = numero_ritrovato("calciatore numero 10, barba", "Male soccer player, beard, black shoes."); assert separa_numero(t)[1] == "10" and "10" not in separa_numero(t)[0]
    assert numero_ritrovato("calciatore numero 10", "soccer player with number 10") == "soccer player with number 10" and numero_ritrovato("mago con 3 stelle", "wizard") == "wizard"


def test_via_le_strisce_staccate_dal_corpo():
    from PIL import ImageDraw
    from service.imaging import solo_figura
    a = calciatore(braccia_su=True); b = a.copy(); ImageDraw.Draw(b).line([(2, 380), (40, 395)], fill=(0, 0, 0, 255), width=6)
    p = np.array(solo_figura(b).getchannel("A")) > 90; q = np.array(a.getchannel("A")) > 90
    assert abs(int(p.sum()) - int(q.sum())) < q.sum() * .01, "resta solo il corpo, intero"
    c = a.copy(); ImageDraw.Draw(c).rectangle((0, 225, c.width, 240), fill=(0, 0, 0, 0)); assert np.array_equal(np.array(solo_figura(c)), np.array(c)), "un corpo in due pezzi non si tocca"


def test_la_gamba_tesa_non_e_un_errore():
    from service.imaging import fotogrammi_incoerenti
    from service.pose import larghezze_attese
    fr = [manichino("tiro", "sinistra", i, 4, 300) for i in (1, 2, 1, 3)]; rif = manichino("camminata", "fronte", 1, 4, 300); at = larghezze_attese("tiro", "sinistra", 4)
    assert 3 in fotogrammi_incoerenti(fr, rif) and 3 not in fotogrammi_incoerenti(fr, rif, attese=[at[1], at[2], at[1], at[3]])
    assert larghezze_attese("corsa", "sinistra", 4) is None


def test_icone_per_le_app():
    from service.icone import trova_icona
    for parola, nome in (("distributore", "benzina"), ("piggy", "salvadanaio"), ("scontrino", "ricevuta"), ("dj", "vinile"), ("karaoke", "microfono"), ("salva", "salva"), ("trend", "andamento"), ("grafico", "classifica"), ("shop", "carrello")):
        assert trova_icona(parola) == nome
