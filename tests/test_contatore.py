"""Contatore dei neuroni allineato a Cloudflare. Senza rete."""
import json
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service.quota as Q  # noqa: E402
from service.config import Config  # noqa: E402
from service.consumo import ConsumoNonLeggibile, leggi_consumo  # noqa: E402

CFG = Config(cf_account_id="conto-segreto", cf_api_token="chiave-segreta")


def http(risposta, codice=200, visti=None):
    def f(req):
        if visti is not None:
            visti.append(req)
        if isinstance(risposta, Exception):
            raise risposta
        return httpx.Response(codice, json=risposta) if not isinstance(risposta, str) else httpx.Response(codice, text=risposta)
    return httpx.Client(transport=httpx.MockTransport(f))


def gruppi(*n):
    return {"data": {"viewer": {"accounts": [{"aiInferenceAdaptiveGroups": [{"sum": {"totalNeurons": x}} for x in n]}]}}, "errors": None}


def test_lettura(monkeypatch):
    monkeypatch.delenv("CF_API_TOKEN_CONSUMO", raising=False); visti = []
    assert leggi_consumo("2026-12-26", CFG, http(gruppi(2801.5), visti=visti)) == 2801.5
    assert leggi_consumo("2026-12-26", CFG, http(gruppi())) == 0                                # giornata senza lavori
    c = json.loads(visti[0].content); assert c["variables"] == {"conto": "conto-segreto", "giorno": "2026-12-26"} and visti[0].headers["authorization"] == "Bearer chiave-segreta"
    monkeypatch.setenv("CF_API_TOKEN_CONSUMO", "altra"); leggi_consumo("2026-12-26", CFG, http(gruppi(1), visti=visti)); assert visti[-1].headers["authorization"] == "Bearer altra"


@pytest.mark.parametrize("risposta,codice,atteso", [
    ({"data": None, "errors": [{"message": "account conto-segreto not authorized for that dataset"}]}, 200, "permesso"), ({"errors": [{"message": "Authentication error"}]}, 403, "permesso"),
    ({"data": {"viewer": {"accounts": []}}}, 200, "non vede"), ({"errors": [{"message": "unknown field conto-segreto"}]}, 200, "rifiutato"), ({"data": {}}, 200, "inatteso"), ("<html>", 502, "non valida"),
    (httpx.ConnectTimeout("lento conto-segreto"), 0, "non raggiungibile")])
def test_errori_chiari_e_senza_segreti(risposta, codice, atteso):
    with pytest.raises(ConsumoNonLeggibile) as e:
        leggi_consumo("2026-12-26", CFG, http(risposta, codice))
    assert atteso in str(e.value) and "segret" not in str(e.value)


def test_motivo_di_cloudflare_ripulito():
    conto, chiave = "0123456789abcdef0123456789abcdef", "Zz9_segretissima-chiave-di-prova-1234"
    with pytest.raises(ConsumoNonLeggibile) as e:
        leggi_consumo("2026-12-26", Config(cf_account_id=conto, cf_api_token=chiave), http({"errors": [{"message": f"account '{conto.upper()}' does not have access to aiInferenceAdaptiveGroups; {chiave} f00dfeedf00dfeedf00dfeed"}]}))
    m = str(e.value); assert "does not have access to aiInferenceAdaptiveGroups" in m and "codice 200" in m
    assert conto not in m.lower() and chiave not in m and "f00d" not in m


def test_riavvio_non_azzera(tmp_path):
    r = Q.Registro(tmp_path / "a.json", 9000, fonte=lambda g: 8950.0)                            # disco vuoto, come dopo un riavvio
    s = r.stato(); assert s["neuroni_usati"] == 8950 and s["conteggio"]["completo"]
    with pytest.raises(Q.QuotaEsaurita):
        Q.Registro(tmp_path / "b.json", 9000, fonte=lambda g: 8950.0).prenota(104, "un'immagine")      # anche senza passare da stato()


def test_vale_il_piu_alto(tmp_path):
    veri = [1000.0]; r = Q.Registro(tmp_path / "a.json", 9000, fonte=lambda g: veri[0])
    r.stato(); r.registra(300); r._prossima = 0
    assert r.stato()["neuroni_usati"] == 1300                                                   # Cloudflare in ritardo: non si torna indietro
    veri[0] = 1500; assert r.stato()["neuroni_usati"] == 1300                                   # non è ancora ora di rileggere
    r._prossima = 0; assert r.stato()["neuroni_usati"] == 1500                                  # lavori fatti altrove con lo stesso conto


def test_senza_permesso_funziona_e_lo_dice(tmp_path):
    n = []

    def fonte(g):
        n.append(g); raise ConsumoNonLeggibile("la chiave Cloudflare non ha il permesso Account Analytics: Read")
    r = Q.Registro(tmp_path / "a.json", 9000, fonte=fonte); r.prenota(104, "x"); r.registra(104); s = r.stato()
    assert s["neuroni_usati"] == 104 and not s["conteggio"]["completo"] and "permesso" in s["conteggio"]["nota"] and len(n) == 1      # non insiste a ogni chiamata
    assert not Q.Registro(tmp_path / "b.json", 9000).stato()["conteggio"]["completo"]


def test_giorno_nuovo(tmp_path, monkeypatch):
    r = Q.Registro(tmp_path / "a.json", 9000, fonte=lambda g: 5000.0 if g == "2026-12-26" else 0.0)
    monkeypatch.setattr(Q.Registro, "oggi", staticmethod(lambda: "2026-12-26")); assert r.stato()["neuroni_usati"] == 5000
    monkeypatch.setattr(Q.Registro, "oggi", staticmethod(lambda: "2026-12-27")); s = r.stato()
    assert s["neuroni_usati"] == 0 and not s["conteggio"]["completo"]                            # il dato di ieri non vale per oggi
    r._prossima = 0; assert r.stato()["conteggio"]["completo"]


def test_controllo_di_salute_non_aspetta(tmp_path):
    via = threading.Event(); r = Q.Registro(tmp_path / "a.json", 9000, fonte=lambda g: via.wait(5) and 700.0)
    t = time.monotonic(); s = r.stato(attendi=False); assert time.monotonic() - t < .5 and s["neuroni_usati"] == 0
    via.set(); assert r.stato()["neuroni_usati"] == 700                                          # chi lavora aspetta la lettura in corso


def test_letture_insieme_una_sola_volta(tmp_path):
    n = []

    def fonte(g):
        n.append(1); time.sleep(.1); return 10.0
    r = Q.Registro(tmp_path / "a.json", 9000, fonte=fonte); tt = [threading.Thread(target=r.stato) for _ in range(8)]
    [t.start() for t in tt]; [t.join() for t in tt]; assert len(n) == 1
