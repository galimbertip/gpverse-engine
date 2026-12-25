"""Ritocchi senza neuroni: gambe alternate, piede sollevato, numero di maglia, riflettori e campo da calcio."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from service.imaging import prato_pulito, rendi_ripetibile  # noqa: E402
from service.pose import manichino  # noqa: E402
from service.prompts import maglia_liscia, ora_giusta  # noqa: E402
from service.ritocchi import (alza_piede, colori_estranei, ombra_gamba_lontana, passo_frontale, piede_sollevato, separa_numero,  # noqa: E402
                              simmetrico, specchia_passo, stampa_numero)


def figura(su=0.0, macchia=False, spada=False):
    """Un omino di fronte, alto 400: testa, busto, due gambe; `su` alza il piede a sinistra (o a destra se negativo)."""
    f = Image.new("RGBA", (200, 400)); d = ImageDraw.Draw(f)
    d.ellipse((75, 0, 125, 50), fill=(200, 145, 100, 255)); d.rectangle((92, 45, 108, 62), fill=(200, 145, 100, 255))
    d.rectangle((50, 60, 150, 210), fill=(200, 30, 40, 255)); d.rectangle((60, 210, 140, 260), fill=(240, 240, 240, 255))
    for x, q in ((65, max(0, su)), (110, max(0, -su))):
        d.rectangle((x, 260, x + 25, 399 - int(q * 400)), fill=(200, 145, 100, 255))
    if macchia:
        d.rectangle((80, 150, 110, 170), fill=(40, 90, 230, 255))
    if spada:
        d.rectangle((165, 60, 195, 300), fill=(90, 90, 200, 255))
    return f


@pytest.mark.parametrize("animazione", ["corsa", "camminata"])
@pytest.mark.parametrize("vista", ["fronte", "retro"])
@pytest.mark.parametrize("n", [2, 4, 6, 8])
def test_le_gambe_si_alternano_sempre(animazione, vista, n):
    for riga in ([figura(0.1)] * n, [figura(0)] * n):           # il modello ripete la stessa gamba, o le tiene tutte e due a terra
        out, info = passo_frontale(list(riga), figura(), animazione, vista, set())
        su = [piede_sollevato(f) for f in out]
        att = [piede_sollevato(manichino(animazione, vista, i, n, 460)) for i in range(n)]
        assert len(out) == n and all(abs(su[i] + su[i + n // 2]) < 0.02 for i in range(n // 2)), su
        assert all(s * a > 0 for s, a in zip(su, att) if abs(a) > 0.03), (su, att)


def test_fotogrammi_scartati_non_usati():
    out, info = passo_frontale([figura(0.1, macchia=True), figura(0.1), figura(-0.1), figura(-0.1)], figura(), "corsa", "fronte", {0})
    assert 0 not in info["passo"]["disegni_usati"].values()


def test_alza_piede_e_specchio():
    assert piede_sollevato(alza_piede(figura(), 0.1)) == pytest.approx(0.1, abs=0.01)
    assert piede_sollevato(alza_piede(figura(), -0.1)) == pytest.approx(-0.1, abs=0.01)
    assert simmetrico(figura()) and not simmetrico(figura(spada=True))
    s = figura(0.1, spada=True)
    g = specchia_passo(s, tutto=False)
    assert piede_sollevato(g) < -0.05 and np.array_equal(np.array(g)[:200], np.array(s)[:200]), "la spada resta nella stessa mano"


def test_macchia_di_colore_estranea():
    assert colori_estranei([figura(), figura(), figura(macchia=True), figura()]) == [2]
    assert colori_estranei([figura()] * 4) == []


def test_gamba_lontana_in_ombra_si_alterna():
    chiaro = []
    for i in (0, 2):
        f = manichino("corsa", "sinistra", i, 4, 300)
        a = np.array(f); lum = a[..., :3].mean(-1); a[(a[..., 3] > 0) & (lum > 100)] = (240, 240, 240, 255)      # gambe dello stesso colore
        o = np.array(ombra_gamba_lontana(Image.fromarray(a, "RGBA"), "corsa", "sinistra", i, 4)).astype(int)
        sotto = slice(int(len(a) * .8), None); m = a.shape[1] // 2
        cambiato = (a[sotto, :, 0].astype(int) - o[sotto, :, 0]) > 10
        chiaro.append(cambiato[:, :m].sum() > cambiato[:, m:].sum())
        assert cambiato.any()
    assert chiaro[0] != chiaro[1], "in ombra prima una gamba, poi l'altra"


@pytest.mark.parametrize("testo,atteso", [
    ("Male soccer player, black and white striped jersey with number 10, black shorts.", ("Male soccer player, black and white striped jersey, black shorts.", "10", None)),
    ("player in a red shirt with a white number 7 on the back, beard", ("player in a red shirt, beard", "7", (250, 250, 250))),
    ("striped jersey, number 10, black shorts", ("striped jersey, black shorts", "10", None)),
    ("a knight with 2 swords", ("a knight with 2 swords", None, None)),
])
def test_separa_numero(testo, atteso):
    t, n, c = separa_numero(testo)
    assert (t.rstrip("."), n, c) == (atteso[0].rstrip("."), *atteso[1:])


def test_numero_stampato_sul_busto_e_dritto():
    f = figura()
    for v in ("fronte", "retro"):
        o = np.array(stampa_numero(f, "10", v)); d = np.argwhere(np.abs(o.astype(int) - np.array(f)).sum(-1) > 30)
        (y0, x0), (y1, x1) = d.min(0), d.max(0)
        assert 60 < y0 and y1 < 210 and 50 < x0 and x1 < 150 and abs((x0 + x1) / 2 - 100) < 4, (v, y0, y1, x0, x1)
        assert np.array_equal(o[..., 3], np.array(f)[..., 3])
    a = np.array(stampa_numero(f, "17", "retro")); b = np.array(stampa_numero(ImageOps.mirror(f), "17", "retro"))
    assert np.abs(a[70:200, 60:140].astype(int) - b[70:200, 60:140]).mean() < 12, "sulla figura specchiata il numero resta dritto"
    assert np.array_equal(np.array(stampa_numero(f, "10", "sinistra")), np.array(f))


def test_maglia_liscia_e_ora():
    p = maglia_liscia("any shirt shows only its own colors, pattern and number. never darker or lighter; the shirt number appears only on the front and on the back of the shirt like in image 0, never on the shorts.")
    assert "appears only" not in p and "pattern and number" not in p and "no digits" in p
    assert "sunset" not in ora_giusta("stadio di sera", "A stadium at sunset.") and "night sky" in ora_giusta("stadio di sera", "A stadium at sunset.")
    assert ora_giusta("stadio al tramonto", "A stadium at sunset.") == "A stadium at sunset."


def test_campo_da_calcio_pulito():
    a = np.zeros((200, 400, 4), np.uint8); a[120:] = (30, 150, 20, 255); a[120:, 100:160, 0] = 200          # alone giallo
    a[150:154] = (255, 255, 255, 255); a[120:, 250:256] = (255, 255, 255, 255); a[114:120, 30:34] = (0, 0, 0, 255)   # linee e ciuffo
    a[20:120, 300:306] = (200, 30, 30, 255)                                                                  # bandierina
    o = np.array(prato_pulito(Image.fromarray(a, "RGBA")))
    assert (o[152, :, :3] > 240).all() and not (o[180, :, 0] > 100).any(), "la linea laterale resta, alone e riga di traverso no"
    assert not o[:120, 30:34].any() and o[60, 303, 3] == 255
    assert len(np.unique(o[180, :, 1])) == 2, "due toni di prato"
    grigio = Image.new("RGBA", (400, 200), (120, 120, 120, 255))
    assert np.array_equal(np.array(prato_pulito(grigio)), np.array(grigio))


def test_riflettori_specchiati_senza_doppioni():
    a = Image.new("RGBA", (900, 480)); d = ImageDraw.Draw(a)
    d.rectangle((0, 200, 449, 480), fill=(200, 60, 40, 255)); d.rectangle((450, 200, 899, 480), fill=(40, 60, 200, 255))
    for x in (60, 780):
        d.rectangle((x, 20, x + 60, 70), fill=(250, 250, 255, 255)); d.rectangle((x + 26, 70, x + 34, 200), fill=(90, 90, 120, 255))
    r, come = rendi_ripetibile(a, 200, proteggi_alti=True)
    m = np.tile(np.array(r)[45, :, 3] > 200, 2)
    b = np.flatnonzero(np.diff(m.astype(int)) == 1)
    assert come == "specchiato" and (np.diff(b) > 400).all(), b


def test_nuvola_non_tagliata():
    from service.imaging import stacco_nel_cielo
    c = Image.new("RGB", (800, 400), (250, 190, 170)); d = ImageDraw.Draw(c)
    assert rendi_ripetibile(c, 128)[1] == "miglior taglio"
    d.polygon([(400, 200), (800, 100), (800, 150)], fill=(255, 140, 145))
    r, come = rendi_ripetibile(c, 128)
    assert come == "specchiato" and not stacco_nel_cielo(r)


def test_fondo_magenta_tolto_anche_con_un_riquadro_di_cielo():
    from service.imaging import scontorna, togli_appesi
    for riquadro in ((300, 0, 400, 50), (0, 0, 399, 40)):
        c = Image.new("RGB", (400, 200), (255, 0, 255)); d = ImageDraw.Draw(c)
        d.rectangle(riquadro, fill=(0, 0, 120)); d.rectangle((0, 150, 399, 199), fill=(0, 180, 0)); d.line((0, 130, 399, 130), fill=(255, 255, 255), width=4)
        r, come = scontorna(c, chiave=(255, 0, 255))
        a = np.array(togli_appesi(r))[..., 3]
        assert come.startswith("chiave") and not a[:125].any() and not a[136:147].any() and (a[155:] == 255).all(), riquadro


def test_scena_per_livello():
    from service.prompts import scena_per_livello
    s = ora_giusta("stadio di sera", "A packed soccer stadium at sunset, illuminated by bright spotlights, with a lush green grass field")
    assert "navy" in scena_per_livello(s, "lontano") and "spotlight" not in scena_per_livello(s, "lontano") and "grass field" in scena_per_livello(s, "lontano")
    assert "navy" not in scena_per_livello(s, "vicino") and "spotlight" in scena_per_livello(s, "medio")
    assert scena_per_livello("a quiet forest in soft morning haze", "lontano") == "a quiet forest in soft morning haze"


def test_barba_e_capelli():
    from service.ritocchi import altra_persona, capelli_diversi

    def tipo(ricci=True, barba=True):
        f = figura(); d = ImageDraw.Draw(f)
        d.ellipse((75, 0, 125, 50), fill=(20, 20, 20, 255))
        if ricci:
            for g in np.linspace(np.pi, 2 * np.pi, 12):
                x, y = 100 + 24 * np.cos(g), 28 + 24 * np.sin(g); d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(20, 20, 20, 255))
        d.rectangle((84, 20, 116, 36), fill=(200, 145, 100, 255))
        d.rectangle((80, 34, 120, 50), fill=(20, 20, 20, 255) if barba else (200, 145, 100, 255))
        return f
    assert capelli_diversi([tipo(), tipo(False), tipo()]) == [1] and capelli_diversi([tipo(False)] * 3) == []
    assert altra_persona(tipo(barba=False), [tipo()] * 3) and altra_persona(tipo(ricci=False), [tipo()] * 3)
    assert not altra_persona(tipo(), [tipo()] * 3)
