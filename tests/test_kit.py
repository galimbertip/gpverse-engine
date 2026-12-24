"""Prove del kit UI e delle icone (procedurali: nessuna rete, nessun neurone)."""
import base64
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.icone import ICONE, trova_icona  # noqa: E402
from service.models import RichiestaIcona, RichiestaKit  # noqa: E402
from service.tema import STILI_UI, contrasto, costruisci_colori  # noqa
from service.tema import testo_su as scelta_testo  # noqa: E402  (il nome originale inizia per 'test')
from service.tema import stile_ui  # noqa: E402
from service.ui_kit import STATI, VARIANTI, _colore_stato, _sfumatura, _svg, generate_icon, generate_ui_kit, icona_corpo, rasterizza  # noqa: E402


@pytest.mark.parametrize("stile", list(STILI_UI))
def test_kit_completo_in_ogni_stile(tmp_path, stile):
    r = generate_ui_kit(RichiestaKit(descrizione="gioco di calcio", stile=stile), cartella=tmp_path)
    assert set(r.file) == {"html", "css", "icone_sprite", "anteprima", "json"}
    assert {f"bottone_{v}_{s}" for v in VARIANTI for s in STATI} | {f"icona_{n}" for n in ICONE} <= set(r.svg)
    for f in r.svg.values():
        ET.parse(f.percorso)
    m = json.loads(Path(r.file["json"].percorso).read_text())
    assert m["generazione"]["neuroni"] == 0 and m["tema"] == "calcio" and m["stile"] == stile
    for n, c in m["componenti"].items():
        im = Image.open(Path(r.file["json"].percorso).parent / c["png_2x"])
        assert im.size == (c["larghezza"] * 2, c["altezza"] * 2)
        if c["nove_fette"]:
            s, a, d, b = c["nove_fette"]
            assert s + d < c["larghezza"] and a + b < c["altezza"], n
    css = Path(r.file["css"].percorso).read_text()
    assert css.count("{") == css.count("}")
    usate = set(re.findall(r"var\((--gp-[\w-]+)\)", css))     # senza valore di riserva: devono essere definite
    assert usate <= set(re.findall(r"(--gp-[\w-]+):", css)), usate


@pytest.mark.parametrize("descr", ["calcio", "horror", "spazio", "neon", "fantasy", "mare", "bosco", "neve", "deserto", "caramelle", "casino", "gestionale", "xyz",
                                   "giallo", "rosso e nero", "bianco e blu", "grigio", "verde chiaro"])
def test_testi_sempre_leggibili(descr):
    for pal in (None, ["#808080"], ["#ffffff", "#000000"], ["#777777", "#ff00ff", "#00ff00"]):
        for modo in ("chiaro", "scuro"):
            C, _ = costruisci_colori(descr, pal, modo, 7)
            assert contrasto(C["testo"], C["superficie"]) >= 7 and contrasto(C["testo"], C["sfondo"]) >= 7
            assert contrasto(C["testo_tenue"], C["superficie"]) >= 4.5
            for v in VARIANTI:
                for S in STILI_UI.values():
                    for s in ("normale", "sopra", "premuto"):
                        base = _colore_stato(C[v], s, C)
                        assert scelta_testo(base) == scelta_testo(C[v])
                        assert min(contrasto(scelta_testo(C[v]), x) for x in _sfumatura(base, S)) >= 4.4, (descr, pal, v, s)


def test_colori_scelti():
    C, i = costruisci_colori("app", ["#112233", "#e84f8a", "#22e0ff"], "auto", None)
    assert {C["primario"], C["accento"]} == {"#e84f8a", "#22e0ff"} and i["modo"] == "scuro" and i["colori_da"] == "palette"
    C, i = costruisci_colori("gioco rosso e blu", None, "auto", None)
    assert C["primario"] == "#d92f3a" and C["accento"] == "#2563d9" and C["pericolo"] != "#d6333f"
    assert costruisci_colori("marrone", None, "auto", None)[1]["tema"] == "gpverse", "'marrone' non è 'mare'"
    assert costruisci_colori("calcio", None, "auto", 3) == costruisci_colori("calcio", None, "auto", 3)


def test_descrizione_non_entra_come_codice(tmp_path):
    r = generate_ui_kit(RichiestaKit(descrizione='<script>alert(1)</script> */ "x"'), cartella=tmp_path)
    assert "<script" not in Path(r.file["html"].percorso).read_text()
    assert "alert(1)" not in Path(r.file["css"].percorso).read_text()
    for c in ("#zzzzzz", "red", '#12345"'):
        with pytest.raises(ValueError):
            RichiestaKit(descrizione="abc", palette=[c])


def test_icone(tmp_path):
    assert trova_icona("Settings") == "impostazioni" and trova_icona("icona del cuore") == "cuore" and trova_icona("più") == "piu"
    with pytest.raises(ValueError, match="cuore"):
        trova_icona("cuor")
    r = generate_icon(RichiestaIcona(nome="heart", colore="#ff0000", lato=48), cartella=tmp_path)
    assert 'width="48"' in r.svg and "#ff0000" in r.svg
    for s in STILI_UI:
        for n in ICONE:     # ogni icona deve avere un disegno vero
            im = rasterizza(_svg(24, 24, icona_corpo(n, "#ffc93c", "#1c1830", *stile_ui(s))), 2)
            assert im.size == (48, 48) and im.getchannel("A").getbbox(), (s, n)
    assert Image.open(r.file["anteprima"].percorso).size == (256, 256)
    k = generate_ui_kit(RichiestaKit(descrizione="calcio", icone=["heart", "moneta"]), cartella=tmp_path)
    assert k.metadati["icone"] == ["cuore", "moneta"]
    h = Path(k.file["html"].percorso).read_text()
    assert set(re.findall(r'href="#gp-(\w+)"', h)) <= {"cuore", "moneta"}, "la pagina non deve usare icone escluse"


def test_note_se_non_riconosce(tmp_path):
    n = generate_ui_kit(RichiestaKit(descrizione="xyz qwerty", stile="acquerello strano"), cartella=tmp_path).metadati["generazione"]["note"]
    assert len(n) == 2


def test_dati_nel_risultato(tmp_path):
    from service.consegna import con_dati
    r = con_dati(generate_ui_kit(RichiestaKit(descrizione="calcio"), cartella=tmp_path))
    assert base64.b64decode(r.svg["icona_cuore"].dati_base64).startswith(b"<svg") and r.svg["icona_cuore"].tipo == "image/svg+xml"
    assert b"gp-bottone" in base64.b64decode(r.file["css"].dati_base64)
