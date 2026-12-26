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
