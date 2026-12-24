"""Prove del servizio così come gira online (Render): accesso con chiave, file nella risposta, ZIP, MCP via HTTP.
Usano il fornitore finto: nessuna chiamata a Cloudflare."""
import base64
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.test_offline import FornitoreFinto  # noqa: E402

CHIAVE = "chiave-di-prova-123"


@pytest.fixture(scope="module")
def client():
    # un solo avvio per modulo: il gestore delle sessioni MCP si può avviare una volta sola per processo
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("GPVERSE_CHIAVE", CHIAVE)
    import service.character as ch
    orig = ch.generate_character
    monkeypatch.setattr("api.main.generate_character", lambda req: orig(req, fornitore=FornitoreFinto(), cartella=None))
    monkeypatch.setattr("mcp_server.server._genera_personaggio", lambda req: orig(req, fornitore=FornitoreFinto()))
    from tests.test_sfondi import FornitoreSfondoFinto
    import service.background as bg
    orig_bg = bg.generate_background
    monkeypatch.setattr("api.main.generate_background", lambda req: orig_bg(req, fornitore=FornitoreSfondoFinto()))
    monkeypatch.setattr("mcp_server.server._genera_sfondo", lambda req: orig_bg(req, fornitore=FornitoreSfondoFinto()))
    from tests.test_oggetti import FornitoreOggetti
    import service.oggetti as og
    orig_og = og.generate_object
    monkeypatch.setattr("api.main.generate_object", lambda req: orig_og(req, fornitore=FornitoreOggetti("vuoto" if req.descrizione == "niente" else "pallone")))
    monkeypatch.setattr("mcp_server.server._genera_oggetto", lambda req: orig_og(req, fornitore=FornitoreOggetti("pallone")))
    import api.main as m
    with TestClient(m.app) as c:
        yield c
    monkeypatch.undo()


def test_senza_chiave_rifiuta(client):
    assert client.post("/v1/generate_character", json={"descrizione": "prova"}).status_code == 401
    assert client.post("/v1/generate_character", json={"descrizione": "prova"}, headers={"X-GPverse-Chiave": "sbagliata"}).status_code == 401
    assert client.get("/v1/info").status_code == 200


def test_file_nella_risposta_e_zip(client):
    r = client.post("/v1/generate_character", json={"descrizione": "calciatore", "angolazioni": 2, "fotogrammi": 2},
                    headers={"Authorization": f"Bearer {CHIAVE}"})
    assert r.status_code == 200, r.text
    j = r.json()
    png = base64.b64decode(j["sprite_sheet"]["dati_base64"])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert json.loads(base64.b64decode(j["json_dati"]["dati_base64"]))["foglio"]
    assert r.headers["X-GPverse-Firma"]
    z = client.get(f"/v1/lavori/{j['id']}.zip", headers={"X-GPverse-Chiave": CHIAVE})
    assert z.status_code == 200 and z.content[:2] == b"PK"
    assert client.get("/v1/lavori/..%2F..%2Fetc.zip", headers={"X-GPverse-Chiave": CHIAVE}).status_code == 404


def test_mcp_http(client):
    h = {"X-GPverse-Chiave": CHIAVE, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    init = {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}
    assert client.post("/mcp", json=init, headers=h).status_code == 200
    t = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=h).json()
    assert {x["name"] for x in t["result"]["tools"]} >= {"generate_character", "quota_status", "service_info"}
    c = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                  "params": {"name": "generate_character", "arguments": {"descrizione": "calciatore", "angolazioni": 1, "fotogrammi": 2}}}, headers=h).json()
    tipi = [x["type"] for x in c["result"]["content"]]
    assert tipi == ["text", "image", "image"], c


def test_sfondo_rest_e_mcp(client):
    h = {"X-GPverse-Chiave": CHIAVE}
    assert client.post("/v1/generate_background", json={"descrizione": "stadio"}).status_code == 401
    r = client.post("/v1/generate_background", json={"descrizione": "stadio", "livelli": 2}, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j["file"]) >= {"livello_0", "livello_1", "anteprima", "anteprima_gif", "json"}
    assert base64.b64decode(j["file"]["livello_1"]["dati_base64"])[:4] == b"\x89PNG"
    hm = {**h, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    c = client.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                  "params": {"name": "generate_background", "arguments": {"descrizione": "erba", "tipo": "tile"}}}, headers=hm).json()
    assert [x["type"] for x in c["result"]["content"]] == ["text", "image", "image"], c


def test_kit_e_icona_rest_e_mcp(client):
    h = {"X-GPverse-Chiave": CHIAVE}
    for u in ("generate_ui_kit", "generate_icon"):
        assert client.post(f"/v1/{u}", json={"descrizione": "calcio", "nome": "cuore"}).status_code == 401
    prima = client.get("/v1/quota").json()["neuroni_usati"]
    r = client.post("/v1/generate_ui_kit", json={"descrizione": "calcio", "icone": ["cuore"]}, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert base64.b64decode(j["file"]["anteprima"]["dati_base64"])[:4] == b"\x89PNG"
    z = client.get(f"/v1/lavori/{j['id']}.zip", headers=h)
    assert z.content[:2] == b"PK" and b"bottone_primario_normale@2x.png" in z.content
    assert client.post("/v1/generate_ui_kit", json={"descrizione": "calcio", "icone": ["inesistente"]}, headers=h).status_code == 422
    assert client.post("/v1/generate_icon", json={"nome": "cuore"}, headers=h).json()["svg"].startswith("<svg")
    assert client.post("/v1/generate_icon", json={"nome": "qqqq"}, headers=h).status_code == 422
    assert "cuore" in client.get("/v1/icone").json()
    assert client.get("/v1/quota").json()["neuroni_usati"] == prima
    hm = {**h, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

    def chiama(nome, arg):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": nome, "arguments": arg}}, headers=hm).json()["result"]["content"]
    assert [x["type"] for x in chiama("generate_ui_kit", {"descrizione": "calcio"})] == ["text", "text", "text", "image"]
    assert [x["type"] for x in chiama("generate_icon", {"nome": "cuore"})] == ["text", "image"]
    assert "Icone disponibili" in chiama("generate_icon", {"nome": "qqqq"})[0]["text"]


def test_oggetto_rest_e_mcp(client):
    h = {"X-GPverse-Chiave": CHIAVE}
    assert client.post("/v1/generate_object", json={"descrizione": "pallone"}).status_code == 401
    r = client.post("/v1/generate_object", json={"descrizione": "pallone", "rotazione": 8}, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j["file"]) == {"oggetto", "sprite", "foglio", "anteprima", "anteprima_gif", "json"}
    assert base64.b64decode(j["file"]["sprite"]["dati_base64"])[:4] == b"\x89PNG"
    assert client.get(f"/v1/lavori/{j['id']}.zip", headers=h).content[:2] == b"PK"
    assert client.post("/v1/generate_object", json={"descrizione": "niente"}, headers=h).status_code == 502
    assert client.post("/v1/generate_object", json={"descrizione": "pallone", "rotazione": 5}, headers=h).status_code == 422
    assert client.get("/v1/stima_oggetto?descrizione=porta da calcio").json()["stima"] > client.get("/v1/stima_oggetto").json()["stima"] > 0
    hm = {**h, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    c = client.post("/mcp", json={"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                  "params": {"name": "generate_object", "arguments": {"descrizione": "pallone", "rotazione": 8}}}, headers=hm).json()
    assert [x["type"] for x in c["result"]["content"]] == ["text", "image", "image"], c
