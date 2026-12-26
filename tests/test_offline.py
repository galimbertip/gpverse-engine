"""Test senza rete: catena di lavorazione, quota, errori di Cloudflare, MCP e REST.
Il "fornitore finto" qui sotto disegna sagome semplici SOLO per collaudare i passaggi
(scontorno, separazione, foglio, JSON): non è mai usato dal servizio vero.
    python -m pytest -q tests/test_offline.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from service.character import generate_character, stima_neuroni  # noqa: E402
from service.models import RichiestaPersonaggio  # noqa: E402
from service.providers.base import ImmagineGenerata  # noqa: E402
from service.quota import Registro, QuotaEsaurita, costo_klein4b  # noqa: E402


class FornitoreFinto:
    nome = "finto-solo-test"

    def __init__(self):
        self.chiamate = []

    def testo(self, sistema, utente, max_token=300):
        return "tall slim soccer player with olive skin"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        self.chiamate.append((prompt, w, h, len(riferimenti or [])))
        fondo = (0, 255, 0) if "green chroma" in prompt else (255, 0, 255) if "magenta chroma" in prompt else (255, 255, 255)
        img = Image.new("RGB", (w, h), fondo)
        d = ImageDraw.Draw(img)
        n = 1 if "Show a single" in prompt or "Show one" in prompt or w == 768 else int(prompt.split("Show ")[1].split(" ")[0])
        for i in range(n):
            cx = int((i + 0.5) * w / n)
            d.ellipse((cx - 18, 40, cx + 18, 80), fill=(192, 138, 98))
            d.rectangle((cx - 30, 85, cx + 30, 250), fill=(20, 20, 20))
            a = 22 if i % 2 == 0 and n > 1 else 0      # gambe aperte e raccolte, come in un passo vero
            d.polygon((cx - 25, 250, cx - 5, 250, cx - 5 - a, h - 40, cx - 25 - a, h - 40), fill=(192, 138, 98))
            d.polygon((cx + 5, 250, cx + 25, 250, cx + 25 + a, h - 40, cx + 5 + a, h - 40), fill=(192, 138, 98))
            d.rectangle((cx - 28 - a, h - 46, cx + 28 + a, h - 36), fill=(250, 250, 250))  # "pallone" bianco: chiude il fondo tra le gambe
        return ImmagineGenerata(img, "finto", seed, prompt, w, h, costo_klein4b(w, h, [(375, 500)] * len(riferimenti or [])))


@pytest.fixture
def reg(tmp_path, monkeypatch):
    r = Registro(tmp_path / "q.json", tetto=9000)
    import service.character as ch
    monkeypatch.setattr(ch, "REGISTRO", r)
    return r


def test_pipeline_completa(tmp_path, reg):
    f = FornitoreFinto()
    req = RichiestaPersonaggio(descrizione="calciatore alto e magro", angolazioni=4, fotogrammi=4, seed=7, cella=96)
    res = generate_character(req, fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == 4, "riferimento + fronte, sinistra, retro (destra è specchiata)"
    sheet = Image.open(res.sprite_sheet.percorso)
    assert sheet.size == (4 * 96, 4 * 96) and sheet.mode == "RGBA"
    meta = json.loads(Path(res.json_dati.percorso).read_text())
    assert meta["seed"] == 7 and meta["foglio"]["righe"] == 4 and len(meta["fotogrammi"]) == 16
    assert all(v == "spazi tra le figure" for v in meta["generazione"]["separazione_fotogrammi"].values())
    assert meta["angolazioni"][2] == {"nome": "destra", "riga": 2, "specchiata_da": "sinistra"}
    for k in ("anteprima", "anteprima_gif", "riferimento", "ritratto"):
        assert Path(getattr(res, k).percorso).exists()
    assert (Path(res.sprite_sheet.percorso).parent / "ricetta.json").exists()


def test_stima_e_blocco_prima_di_iniziare(tmp_path, reg):
    req = RichiestaPersonaggio(descrizione="calciatore", angolazioni=8, fotogrammi=8)
    stima = stima_neuroni(req)
    reg.registra(9000 - stima + 1)
    f = FornitoreFinto()
    with pytest.raises(QuotaEsaurita):
        generate_character(req, fornitore=f, cartella=tmp_path)
    assert f.chiamate == [], "nessuna chiamata se la quota non basta per tutto il lavoro"


def test_registro_si_azzera_e_blocca(tmp_path):
    r = Registro(tmp_path / "q.json", tetto=100)
    r.registra(90)
    with pytest.raises(QuotaEsaurita):
        r.prenota(20, "prova")
    d = json.loads((tmp_path / "q.json").read_text()); d["giorno"] = "2000-01-01"; (tmp_path / "q.json").write_text(json.dumps(d))
    r.prenota(20, "prova")  # giorno nuovo: azzerato
    r.blocca()
    with pytest.raises(QuotaEsaurita):
        r.prenota(1, "prova")


def test_un_rifiuto_di_cloudflare_non_blocca_tutto_il_giorno(tmp_path):
    from datetime import datetime, timedelta, timezone
    from service.quota import PAUSA_BLOCCO
    file = tmp_path / "q.json"
    r = Registro(file, tetto=100)
    r.registra(30)
    r.blocca()
    st = r.stato()
    assert st["bloccato_da_cloudflare"] and st["riprova_dalle_ora_italiana"]
    d = json.loads(file.read_text())
    adesso = datetime.now(timezone.utc)
    assert datetime.fromisoformat(d["bloccato_fino"]) <= adesso + PAUSA_BLOCCO
    d["bloccato_fino"] = (adesso - timedelta(seconds=1)).isoformat(); file.write_text(json.dumps(d))
    r.prenota(20, "prova")  # pausa finita: si riprova
    st = r.stato()
    assert not st["bloccato_da_cloudflare"] and st["riprova_dalle_ora_italiana"] is None
    assert st["neuroni_usati"] == 30, "la pausa non cancella i consumi già contati"
    with pytest.raises(QuotaEsaurita):
        r.prenota(80, "prova")  # il tetto resta valido


@pytest.mark.parametrize("status,body,errore", [
    (429, {"success": False, "errors": [{"code": 3036, "message": "You have used up your daily free allocation of 10,000 neurons"}]}, "QuotaEsaurita"),
    (403, {"success": False, "errors": [{"code": 5035, "message": "This model requires the Workers Paid plan"}]}, "PianoNonGratuito"),
    (500, {"success": False, "errors": [{"code": 1, "message": "boom"}]}, "ErroreFornitore"),
])
def test_errori_cloudflare(tmp_path, status, body, errore):
    from service.config import Config
    from service.providers.cloudflare import CloudflareWorkersAI
    cfg = Config(cf_account_id="x", cf_api_token="y")
    reg = Registro(tmp_path / "q.json", tetto=9000)
    p = CloudflareWorkersAI(cfg, reg)
    p.http = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(status, json=body)))
    with pytest.raises(Exception) as e:
        p.genera("prova", 512, 512, 1)
    assert type(e.value).__name__ == errore
    assert reg.stato()["neuroni_usati"] == 0, "una chiamata fallita non consuma la quota nel registro"
    if errore == "QuotaEsaurita":
        assert reg.stato()["bloccato_da_cloudflare"]


def _fornitore(tmp_path, risposte):
    import base64, io
    from service.config import Config
    from service.providers.cloudflare import CloudflareWorkersAI
    buf = io.BytesIO(); Image.new("RGB", (64, 64), "white").save(buf, "JPEG")
    buona = (200, {"success": True, "result": {"image": base64.b64encode(buf.getvalue()).decode()}})
    coda, viste = [buona if x == "ok" else x for x in risposte], []

    def rispondi(req):
        viste.append(req)
        stato, corpo = coda[min(len(viste), len(coda)) - 1]
        return httpx.Response(stato, json=corpo)
    p = CloudflareWorkersAI(Config(cf_account_id="x", cf_api_token="y"), Registro(tmp_path / "q.json", tetto=9000))
    p.http = httpx.Client(transport=httpx.MockTransport(rispondi))
    return p, viste


PIENO = (429, {"success": False, "errors": [{"code": 3040, "message": "Capacity temporarily exceeded, please try again."}]})


def test_server_pieni_non_sono_quota_finita(tmp_path, monkeypatch):
    from service.providers import cloudflare
    pause = []
    monkeypatch.setattr(cloudflare.time, "sleep", pause.append)
    p, viste = _fornitore(tmp_path, [PIENO, PIENO, "ok"])
    p.genera("prova", 512, 512, 1)
    st = p.reg.stato()
    assert len(viste) == 3 and pause == [3, 8] and st["chiamate"] == 1 and not st["bloccato_da_cloudflare"]

    p, viste = _fornitore(tmp_path, [PIENO])
    with pytest.raises(cloudflare.FornitoreOccupato, match="3040"):
        p.genera("prova", 512, 512, 1)
    assert len(viste) == 4 and not p.reg.stato()["bloccato_da_cloudflare"]


def test_quota_finita_non_riprova_e_riporta_il_motivo(tmp_path):
    p, viste = _fornitore(tmp_path, [(429, {"errors": [{"code": 3036, "message": "You have used up your daily free allocation of 10,000 neurons"}]})])
    with pytest.raises(QuotaEsaurita):
        p.genera("prova", 512, 512, 1)
    assert len(viste) == 1 and "3036" in p.reg.stato()["ultimo_rifiuto"]


def test_rest_occupato_risponde_503(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    from service.providers.cloudflare import FornitoreOccupato

    def occupato(_):
        raise FornitoreOccupato("occupato")
    monkeypatch.setenv("GPVERSE_CHIAVE", "prova"); monkeypatch.setattr(main, "generate_background", occupato)
    r = TestClient(main.app).post("/v1/generate_background", json={"descrizione": "stadio di calcio"}, headers={"Authorization": "Bearer prova"})
    assert r.status_code == 503 and r.json()["detail"] == "occupato"


def test_costo_secondo_il_listino():
    assert costo_klein4b(512, 512) == costo_klein4b(1024, 1024) == pytest.approx(104.20)
    assert costo_klein4b(1536, 1024, [(512, 512)]) == pytest.approx(104.20 * 1.5 + 21.48 / 4)


def test_richiesta_multipart_flux2(tmp_path):
    from service.config import Config
    from service.providers.cloudflare import CloudflareWorkersAI
    import base64, io
    visto = {}
    buf = io.BytesIO(); Image.new("RGB", (64, 64), "white").save(buf, "JPEG")

    def gestore(req: httpx.Request):
        visto["ct"] = req.headers["content-type"]; visto["body"] = req.content
        return httpx.Response(200, json={"success": True, "result": {"image": base64.b64encode(buf.getvalue()).decode()}})
    p = CloudflareWorkersAI(Config(cf_account_id="acc", cf_api_token="tok"), Registro(tmp_path / "q.json"))
    p.http = httpx.Client(transport=httpx.MockTransport(gestore))
    g = p.genera("ciao", 1000, 500, 5, [Image.new("RGB", (900, 1200), "red")])
    assert visto["ct"].startswith("multipart/form-data")
    assert b'name="input_image_0"' in visto["body"] and b'name="seed"' in visto["body"]
    assert (g.larghezza, g.altezza) == (64, 64) and g.neuroni > 0


def test_mcp_espone_i_tool():
    from mcp_server.server import mcp
    tools = asyncio.run(mcp.list_tools())
    nomi = {t.name for t in tools}
    assert {"generate_character", "quota_status", "service_info"} <= nomi
    gc = next(t for t in tools if t.name == "generate_character")
    props = gc.input_schema["properties"] if hasattr(gc, "input_schema") else gc.inputSchema["properties"]
    assert props["angolazioni"]["type"] == "integer" and "descrizione" in (gc.input_schema if hasattr(gc, "input_schema") else gc.inputSchema)["required"]


def test_rest_openapi_e_quota(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    import api.main as m
    c = TestClient(m.app)
    spec = c.get("/openapi.json").json()
    assert "/v1/generate_character" in spec["paths"]
    assert c.get("/v1/quota").json()["tetto"] > 0
    assert c.post("/v1/generate_character", json={"descrizione": "x"}).status_code == 503  # senza GPVERSE_CHIAVE la generazione resta spenta


def test_fondo_verde_tolto_anche_tra_le_gambe(tmp_path, reg):
    """Il fondo chiuso tra le gambe deve sparire; i bianchi del personaggio no."""
    from service.imaging import scontorna
    img = Image.new("RGB", (200, 300), (0, 255, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((60, 40, 140, 150), fill=(245, 245, 245))        # maglia bianca
    d.rectangle((60, 150, 85, 270), fill=(20, 20, 20)); d.rectangle((115, 150, 140, 270), fill=(20, 20, 20))
    d.rectangle((60, 260, 140, 275), fill=(250, 250, 250))       # calzettoni bianchi uniti: fondo chiuso tra le gambe
    out, metodo = scontorna(img, metodo="colore", chiave=(0, 255, 0))
    a = np.array(out)
    assert metodo.startswith("chiave")
    assert a[200, 100, 3] == 0, "fondo chiuso tra le gambe rimasto"
    assert a[100, 100, 3] == 255 and a[100, 100, :3].min() > 230, "maglia bianca toccata"
    assert a[268, 100, 3] == 255, "calzettoni bianchi toccati"
    assert a[5, 5, 3] == 0


def test_chiave_magenta_se_il_personaggio_e_verde():
    from service.prompts import scegli_chiave
    assert scegli_chiave("calciatore con maglia verde") == "magenta"
    assert scegli_chiave("calciatore bianconero", "black and white striped jersey") == "verde"


def test_separazione_figure_che_si_toccano():
    """Braccia che sconfinano nella figura accanto: 4 fotogrammi, nessun pezzo del vicino."""
    from service.imaging import separa_fotogrammi
    riga = Image.new("RGBA", (800, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(riga)
    for i in range(4):
        cx = 100 + i * 200
        d.rectangle((cx - 40, 20, cx + 40, 280), fill=(30, 30, 30, 255))
        if i < 3:
            d.rectangle((cx + 40, 100, cx + 125, 112), fill=(200, 150, 100, 255))  # braccio teso fin dentro lo spazio del vicino
    fs, metodo = separa_fotogrammi(riga, 4)
    assert len(fs) == 4
    larg = [f.width for f in fs]
    assert max(larg) - min(larg) < 100, larg


def test_profilo_girato_dalla_parte_giusta():
    """Testa con viso chiaro e capelli scuri: i fotogrammi che guardano a destra vengono specchiati."""
    from service.imaging import orienta_profilo

    def figura(guarda_sinistra: bool) -> Image.Image:
        f = Image.new("RGBA", (80, 200), (0, 0, 0, 0))
        d = ImageDraw.Draw(f)
        d.rectangle((20, 5, 60, 45), fill=(20, 20, 20, 255))                       # capelli
        viso = (20, 15, 42, 45) if guarda_sinistra else (38, 15, 60, 45)
        d.rectangle(viso, fill=(200, 150, 110, 255))                                 # viso dalla parte dello sguardo
        d.rectangle((25, 45, 55, 195), fill=(240, 240, 240, 255))
        return f

    fs = [figura(False), figura(True), figura(False), figura(True)]
    out, info = orienta_profilo(fs)
    assert info["fotogrammi_specchiati"] == 2
    from service.imaging import direzione_viso
    assert all(direzione_viso(f) < 0 for f in out)


def test_riconosce_fotogramma_frontale_nel_profilo():
    from service.imaging import fotogrammi_frontali

    def profilo(dx):
        f = Image.new("RGBA", (100, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((30 + dx, 5, 60 + dx, 35), fill=(200, 150, 110, 255)); d.rectangle((35, 40, 60, 120), fill=(30, 30, 30, 255))
        d.polygon([(40, 120), (20 + dx, 195), (32 + dx, 195), (50, 125)], fill=(30, 30, 30, 255))
        d.polygon([(50, 120), (70, 195), (80, 195), (58, 125)], fill=(30, 30, 30, 255))
        return f

    def frontale():
        f = Image.new("RGBA", (100, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((35, 5, 65, 35), fill=(200, 150, 110, 255)); d.rectangle((25, 40, 75, 120), fill=(30, 30, 30, 255))
        d.rectangle((5, 45, 25, 60), fill=(200, 150, 110, 255)); d.rectangle((75, 45, 95, 60), fill=(200, 150, 110, 255))
        d.rectangle((30, 120, 45, 195), fill=(30, 30, 30, 255)); d.rectangle((55, 120, 70, 195), fill=(30, 30, 30, 255))
        return f

    assert fotogrammi_frontali([profilo(0), profilo(5), profilo(-5), frontale()]) == [3]
    assert fotogrammi_frontali([profilo(0), profilo(5), profilo(-5), profilo(3)]) == []


def test_fotogramma_frontale_viene_rifatto(tmp_path, reg, monkeypatch):
    import service.character as ch
    chiamate = {"n": 0}

    def finto(frames, **_):
        chiamate["n"] += 1
        return [1] if chiamate["n"] == 1 else []

    monkeypatch.setattr(ch, "fotogrammi_frontali", finto)
    f = FornitoreFinto()
    res = generate_character(RichiestaPersonaggio(descrizione="calciatore alto", angolazioni=4, fotogrammi=4, seed=3, cella=64), fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == 5, "riferimento + 3 righe + 1 fotogramma rifatto"
    meta = json.loads(Path(res.json_dati.percorso).read_text())
    assert meta["generazione"]["controllo_direzione"]["sinistra"]["fotogrammi_corretti"] == {"1": "rigenerato"}


def test_riconosce_fotogramma_di_spalle_nella_riga_frontale():
    from service.imaging import fotogrammi_girati

    def figura(di_spalle):
        f = Image.new("RGBA", (80, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((25, 0, 55, 34), fill=(20, 20, 20, 255))                         # capelli
        if not di_spalle:
            d.ellipse((29, 8, 51, 34), fill=(200, 150, 110, 255))                  # viso
        d.rectangle((20, 34, 60, 195), fill=(240, 240, 240, 255))
        return f

    assert fotogrammi_girati([figura(False), figura(False), figura(True), figura(False)]) == [2]
    assert fotogrammi_girati([figura(True)] * 4) == []


def test_ombra_verde_tolta_e_bianco_con_riflesso_resta_bianco():
    from service.imaging import scontorna
    img = Image.new("RGB", (200, 300), (0, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((40, 270, 160, 295), fill=(0, 110, 0))            # ombra a terra (verde scuro)
    d.rectangle((60, 40, 140, 260), fill=(205, 245, 205))       # pantaloncini bianchi con riflesso verde
    out, _ = scontorna(img, metodo="colore", chiave=(0, 255, 0))
    a = np.array(out)
    assert a[290, 50, 3] == 0, "ombra rimasta"
    px = a[150, 100]
    assert px[3] == 255 and min(px[:3]) > 215 and abs(int(px[1]) - int(px[0])) < 8, f"bianco rovinato: {px}"


def test_riga_di_spalle_usa_la_riga_frontale_come_guida(tmp_path, reg):
    f = FornitoreFinto()
    generate_character(RichiestaPersonaggio(descrizione="calciatore alto", angolazioni=4, fotogrammi=4, animazione="salto", seed=5, cella=64), fornitore=f, cartella=tmp_path)
    retro = [c for c in f.chiamate if "seen from behind" in c[0] and "Image 1 shows" in c[0]]
    assert len(retro) == 1 and retro[0][3] == 2, "riga di spalle: riferimento + riga frontale"


def test_riconosce_pantaloncini_di_colore_diverso_dal_riferimento():
    from service.imaging import fotogrammi_incoerenti

    def figura(pantaloncini, braccio=False):
        f = Image.new("RGBA", (120 if braccio else 60, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((15, 0, 45, 30), fill=(200, 150, 110, 255))
        d.rectangle((10, 30, 50, 100), fill=(120, 120, 120, 255))                 # maglia a strisce (media)
        d.rectangle((10, 100, 50, 125), fill=pantaloncini)
        d.rectangle((12, 125, 25, 198), fill=(240, 240, 240, 255)); d.rectangle((35, 125, 48, 198), fill=(240, 240, 240, 255))
        if braccio:
            d.rectangle((50, 40, 118, 50), fill=(200, 150, 110, 255))
        return f

    bianco, nero = (245, 245, 245, 255), (25, 25, 25, 255)
    rif = figura(bianco)
    assert fotogrammi_incoerenti([figura(bianco), figura(nero), figura(bianco), figura(nero)], rif) == [1, 3]
    assert fotogrammi_incoerenti([figura(bianco), figura(bianco), figura(bianco, braccio=True), figura(bianco)], rif) == [2]
    assert fotogrammi_incoerenti([figura(bianco)] * 4, rif) == []


def test_riga_quasi_tutta_sbagliata_viene_rifatta_intera(tmp_path, reg, monkeypatch):
    import service.character as ch
    stato = {"n": 0}

    def finto(fr, rif, **_):
        stato["n"] += 1
        return [0, 1, 2] if stato["n"] == 1 else []

    monkeypatch.setattr(ch, "fotogrammi_incoerenti", finto)
    f = FornitoreFinto()
    res = generate_character(RichiestaPersonaggio(descrizione="calciatore alto", angolazioni=4, fotogrammi=4, animazione="esultanza", seed=4, cella=64), fornitore=f, cartella=tmp_path)
    assert len(f.chiamate) == 5, "riferimento + 3 righe + 1 riga rifatta"
    meta = json.loads(Path(res.json_dati.percorso).read_text())
    assert meta["generazione"]["controllo_direzione"]["fronte"]["fotogrammi_corretti"] == {"riga": "rifatta"}


def test_controllo_qualita_senza_quota_non_fa_fallire_il_lavoro(tmp_path, reg, monkeypatch):
    import service.character as ch
    monkeypatch.setattr(ch, "fotogrammi_incoerenti", lambda fr, rif, **_: [1])

    class SenzaQuota(FornitoreFinto):
        def genera(self, prompt, w, h, seed, riferimenti=None):
            if "Single game sprite frame" in prompt:
                raise QuotaEsaurita("finita")
            return super().genera(prompt, w, h, seed, riferimenti)

    res = generate_character(RichiestaPersonaggio(descrizione="calciatore alto", angolazioni=2, fotogrammi=4, animazione="esultanza", seed=9, cella=64), fornitore=SenzaQuota(), cartella=tmp_path)
    meta = json.loads(Path(res.json_dati.percorso).read_text())
    assert meta["generazione"]["controllo_direzione"]["fronte"]["fotogrammi_corretti"]["1"].startswith("copiato")
    assert any("quota" in n for n in meta["generazione"]["note"])


def test_riconosce_fotogramma_di_profilo_nella_riga_frontale():
    from service.imaging import fotogrammi_di_profilo

    def fronte():
        f = Image.new("RGBA", (100, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((35, 0, 65, 30), fill=(200, 150, 110, 255)); d.rectangle((20, 32, 80, 110), fill=(120, 120, 120, 255))
        d.rectangle((25, 110, 45, 198), fill=(20, 20, 20, 255)); d.rectangle((55, 110, 75, 198), fill=(20, 20, 20, 255))
        return f

    def profilo():
        f = Image.new("RGBA", (100, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(f)
        d.ellipse((38, 0, 62, 30), fill=(200, 150, 110, 255)); d.rectangle((42, 32, 62, 110), fill=(120, 120, 120, 255))
        d.polygon([(45, 110), (25, 198), (38, 198), (55, 112)], fill=(20, 20, 20, 255))
        d.polygon([(52, 110), (72, 198), (85, 198), (60, 112)], fill=(20, 20, 20, 255))
        return f

    assert fotogrammi_di_profilo([fronte(), fronte(), profilo(), fronte()], fronte()) == [2]
    assert fotogrammi_di_profilo([fronte()] * 4, fronte()) == []
