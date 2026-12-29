"""Fedeltà alla descrizione e pose di combattimento (senza rete). I testi sono quelli veri dei ritratti di D&D Alone."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service.character as ch  # noqa: E402
import service.illustrazioni as I  # noqa: E402
from service.fedelta import completa, dettagli_mancanti, gia_inglese, luce_senza_candela, senza_persone, soggetto  # noqa: E402
from service.models import RichiestaIllustrazione, RichiestaPersonaggio  # noqa: E402
from service.pose import gambe_in_piu, impatto, manichino  # noqa: E402
from service.prompts import azione_per, ora_giusta  # noqa: E402
from service.quota import Registro  # noqa: E402
from tests.test_illustrazioni import Fornitore, scena  # noqa: E402
from tests.test_pose import CopiaPose  # noqa: E402

INIZIO = "Ritratto a mezzo busto di un'avventura fantasy, una sola persona, viso al centro. Luce calda di candela, sfondo scuro. Nessuna scritta, nessun'altra figura. "
MEZZORCO = INIZIO + "Uomo mezzorco adulto, pelle verde oliva, due piccole zanne che salgono dal labbro inferiore, cresta di capelli neri, cicatrice sul sopracciglio."
GNOMA = INIZIO + "Donna gnoma adulta, piccola, naso grande e tondo, capelli arancioni in due codini, occhi azzurri."


@pytest.mark.parametrize("testo, atteso", [
    (MEZZORCO, "adult half-orc man"), (GNOMA, "adult gnome woman"), ("Uomo tiefling adulto, due corna ricurve", "adult tiefling man"),
    ("un uomo e una donna al tramonto", None), ("due uomini litigano", None), ("una foresta", None), ("donna anziana senza cappello", "elderly woman")])
def test_soggetto(testo, atteso):
    assert soggetto(testo) == atteso


def test_dettagli_persi_tornano():
    note = []
    t = completa(MEZZORCO, "A confident adventurer in warm light", True, note)
    assert t.startswith("an adult half-orc man: ") and all(x in t for x in ("tusks", "green skin", "scar", "mohawk", "black hair")) and "rimesso" in note[0]
    buona = "Half-orc adult man, olive green skin, two tusks, black mohawk hair, scar on the eyebrow"
    assert completa(MEZZORCO, buona) == buona and dettagli_mancanti("uomo senza barba", "a clean-shaven man") == []
    assert dettagli_mancanti("uomo senza corna né ali", "a man") == [] and dettagli_mancanti("uomo senza barba", "a man") == ["clean-shaven face"]


def test_luce_e_ora():
    assert "candle" not in luce_senza_candela(GNOMA, "a gnome, illuminated by the soft glow of a candle, set against a warm candlelight")
    assert "candle" not in luce_senza_candela(GNOMA, "her face centered, with a single candle casting a warm glow, orange pigtails")
    assert "candle" in luce_senza_candela("una maga tiene in mano una candela", "a mage holding a candle in candlelight")
    assert ora_giusta("mantello blu notte, biblioteca", "a dark blue cloak, library") == "a dark blue cloak, library"
    assert ora_giusta("una locanda di notte", "a tavern at night") == "a tavern at night" and "night sky" in ora_giusta("rovine di notte", "ruins at night")


def test_inglese_e_paesaggi():
    assert gia_inglese("A gnome woman with a big nose and orange hair") and not gia_inglese("Una gnoma con il naso grande") and not gia_inglese("Half-elf man, mantello grigio con cappuccio")
    assert senza_persone("Foresta magica. Nessun personaggio, nessuna scritta") and not senza_persone(MEZZORCO)


def vestito(anim, vista, i):
    """La sagoma con maglia bianca, pantaloni neri e pelle chiara: i controlli sui colori lavorano come su un personaggio vero."""
    import math

    from service.pose import ANGOLO_VISTA, _scheletro_di
    a, k = math.radians(ANGOLO_VISTA[vista]), 460; im = Image.new("RGBA", (920, 920)); d = ImageDraw.Draw(im)
    col = {"busto": (240, 240, 240), "braccio": (240, 240, 240), "avambraccio": (226, 178, 146), "testa": (226, 178, 146), "coscia": (25, 25, 30), "stinco": (25, 25, 30), "piede": (110, 60, 30), "arma": (150, 155, 165), "naso": (226, 178, 146)}

    def s(p):
        return 460 + (-p[0] * math.sin(a) + p[1] * math.cos(a)) * k, 460 - p[2] * k, p[0] * math.cos(a) + p[1] * math.sin(a)
    for parte, p, q, w, _ in sorted(_scheletro_di(anim, vista, i, 4), key=lambda t: s(t[1])[2] + s(t[2])[2]):
        (x, y, _), (u, v, _), r = s(p), s(q), w * k / 2
        d.line((x, y, u, v), fill=col[parte], width=round(2 * r)); [d.ellipse((m - r, n - r, m + r, n + r), fill=col[parte]) for m, n in ((x, y), (u, v))]
    return im.crop(im.getbbox())


@pytest.mark.parametrize("vista", ["sinistra", "fronte_sinistra", "retro_sinistra"])
@pytest.mark.parametrize("anim", ["attacco", "attacco_arma", "magia", "colpito", "colpito_arma", "sconfitta", "sconfitta_arma", "tiro"])
def test_pose_giuste_non_si_rifanno(anim, vista):
    from service.imaging import fotogrammi_frontali, fotogrammi_incoerenti
    from service.pose import larghezze_attese
    from service.ritocchi import colori_estranei
    fr = [vestito(anim, vista, i) for i in range(4)]; rif = vestito("camminata", "fronte", 1); guide = [manichino(anim, vista, i, 4, 240) for i in range(4)]
    assert fotogrammi_frontali(fr, guide) == [] and not any(map(gambe_in_piu, fr[:2] if anim.startswith("sconfitta") else fr)) and colori_estranei(fr) == []
    assert fotogrammi_incoerenti(fr, rif, soglia=999 if anim.startswith("sconfitta") else 60, attese=larghezze_attese(anim, vista, 4), controlla_forma=not anim.endswith("_arma")) == []


def test_controlli_sui_disegni_veri():
    """Il soldato della prima prova vera: girato nel primo colpo (e quindi da specchiare), con la testa liscia della sagoma quando viene colpito."""
    from PIL import ImageOps

    from service.imaging import ritaglia
    from service.pose import orienta_sagoma, testa_diversa, viso_al_contrario
    im = Image.open(Path(__file__).parent / "dati" / "soldato_combattimento.png").convert("RGBA"); rif = ritaglia(Image.open(Path(__file__).parent / "dati" / "soldato_riferimento.png").convert("RGBA"))
    for r, (anim, girati, testa) in enumerate([("attacco_arma", [0], []), ("colpito_arma", [], [1, 2, 3]), ("sconfitta_arma", [], [])]):
        fr = [ritaglia(im.crop((i * 256, r * 256, i * 256 + 256, r * 256 + 256))) for i in range(4)]
        o, g = orienta_sagoma(fr, anim, "sinistra")
        assert g == girati and viso_al_contrario(o, anim, "sinistra") == [] and testa_diversa(o, rif, anim, "sinistra") == testa, anim
        assert orienta_sagoma([ImageOps.mirror(f) for f in fr], anim, "sinistra")[1] == {"colpito_arma": [0, 1, 3], "attacco_arma": [1, 2, 3]}.get(anim, [0, 1, 2, 3]), anim        # il terzo colpito è una copia del secondo, non un disegno


def _illustra(tmp_path, monkeypatch, risposta, **k):
    monkeypatch.setattr(I, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); f = Fornitore(); f.testi = 0

    def testo(*a, **kw):
        f.testi += 1
        return risposta
    f.testo = testo
    I.generate_illustration(RichiestaIllustrazione(seed=1, **k), fornitore=f, cartella=tmp_path)
    return f.chiamate[0][0], f.testi


def test_illustrazione_intera(tmp_path, monkeypatch):
    p, n = _illustra(tmp_path, monkeypatch, "A confident man in candlelight", descrizione=GNOMA, stile="dipinto", inquadratura="ravvicinata")
    assert "an adult gnome woman: " in p and "orange hair" in p and "candle" not in p and "never childlike" in p and n == 1
    p, _ = _illustra(tmp_path, monkeypatch, "A misty forest", descrizione="Foresta magica, nessun personaggio", inquadratura="ampia")
    assert "uninhabited" in p and "every person" not in p and "subjects" not in p
    p, n = _illustra(tmp_path, monkeypatch, "sbagliato", descrizione="A dwarf woman with a red braid in a forge")
    assert "A dwarf woman with a red braid in a forge" in p and n == 0


def test_bordo_di_carta():
    im = scena(1024, 1024, cielo=(30, 40, 70)); assert I.togli_bordo_carta(im)[1] is False
    d = ImageDraw.Draw(im)
    for x, y in ((0, 0), (1023, 0), (0, 1023), (1023, 1023)):
        d.ellipse((x - 18, y - 18, x + 18, y + 18), fill=(245, 243, 236))
    pulita, tolto = I.togli_bordo_carta(im)
    assert tolto and pulita.size == im.size and max(pulita.getpixel((1, 1))) < 120
    assert I.togli_bordo_carta(Image.new("RGB", (800, 600), (250, 250, 250)))[1] is False, "neve"


def test_attacco_secondo_l_arma():
    assert [azione_per("attacco", d) for d in ("cavaliere con la spada", "elfo con arco e frecce", "pugile", "cavaliere disarmato, fodero della spada vuoto")] == ["attacco_arma", "attacco_distanza", "attacco", "attacco"]
    assert azione_per("colpito", "cavaliere con la spada") == "colpito_arma" and azione_per("sconfitta", "elfo con arco") == "sconfitta"
    assert azione_per("camminata", "cavaliere con la spada") == "camminata"
    assert [impatto(a, 4) for a in ("attacco", "magia", "colpito", "corsa")] == [2, 2, None, None]


@pytest.mark.parametrize("anim", ["attacco", "attacco_arma", "magia", "colpito", "sconfitta"])
def test_sagome_di_combattimento(anim):
    m = [manichino(anim, "sinistra", i, 4, 300) for i in range(4)]
    assert not any(gambe_in_piu(f) for f in m)
    if anim in ("attacco", "attacco_arma", "magia"):
        assert max(range(4), key=lambda i: m[i].width) == 2 and max(f.height for f in m) < 325, "colpo più largo, arma mai sopra la testa"
    if anim == "sconfitta":
        assert m[3].height < m[0].height * .75


@pytest.mark.parametrize("anim, descr, variante", [("attacco", "cavaliere con la spada", "attacco_arma"), ("attacco", "pugile", None), ("magia", "maga con mantello", None), ("colpito", "cavaliere", None), ("sconfitta", "cavaliere", None), ("colpito", "cavaliere con la spada", "colpito_arma"), ("sconfitta", "cavaliere con la spada", "sconfitta_arma")])
def test_combattimento_intero(tmp_path, monkeypatch, anim, descr, variante):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); f = CopiaPose()
    req = RichiestaPersonaggio(descrizione=descr, animazione=anim, solo_vista="lato", fotogrammi=4, seed=3)
    r = ch.generate_character(req, fornitore=f, cartella=tmp_path)
    a = r.metadati["animazione"]; g = json.loads(Path(r.json_dati.percorso).read_text())["generazione"]
    assert a["nome"] == anim and a["variante"] == variante and a["ciclo"] is False and a["impatto"] == impatto(variante or anim, 4)
    assert g["controllo_direzione"]["sinistra"]["fotogrammi_corretti"].keys() <= ({"3"} if variante == "sconfitta_arma" else set()) and g["neuroni"] <= ch.stima_neuroni(req)
    # il pittore finto dipinge il manichino tutto grigio: in ginocchio una sua gamba somiglia a una seconda lama
    riga = Image.open(Path(r.json_dati.percorso).parent / "grezzi" / "riga_sinistra_0.jpg")
    assert riga.width == (1024 if anim in ("colpito", "sconfitta") else 1536)


class Rigioca:
    """Ridà i disegni veri della seconda prova, nello stesso ordine in cui il servizio li aveva ricevuti."""
    nome = "disegni-veri"

    def __init__(self, anim): self.anim, self.chiamate = anim, []

    def testo(self, *a, **k): return "Male medieval soldier, adult, brown beard, open iron helmet, chainmail, red tunic, brown boots, holding a sword in one hand"

    def genera(self, prompt, w, h, seed, riferimenti=None):
        from service.providers.base import ImmagineGenerata
        from service.quota import costo_klein4b
        nome = "riga_sinistra_0" if seed == 1302 else "riga_sinistra_rifatta" if seed == 1352 else f"rifatto_sinistra_{seed - 1402}"
        self.chiamate.append(nome); nome = nome.replace("rifatto_sinistra_0", "rifatto_sinistra_1") if self.anim == "sconfitta" else nome      # quella prima posa non era mai stata rifatta
        im = Image.open(Path(__file__).parent / "dati" / f"vero_{self.anim}_{nome}.jpg").convert("RGB").resize((w, h), Image.LANCZOS)
        return ImmagineGenerata(im, "vero", seed, prompt, w, h, costo_klein4b(w, h, [(375, 500)] * 2))


@pytest.mark.parametrize("anim, rifatti", [("attacco", set()), ("sconfitta", {"2", "3"})])
def test_i_disegni_buoni_non_si_buttano(tmp_path, monkeypatch, anim, rifatti):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); f = Rigioca(anim)
    req = RichiestaPersonaggio(descrizione="soldato con barba, elmo e spada", animazione=anim, solo_vista="lato", fotogrammi=4, seed=1302, cella=256, personaggio=str(Path(__file__).parent / "dati" / "soldato_riferimento.png"))
    r = ch.generate_character(req, fornitore=f, cartella=tmp_path)
    c = json.loads(Path(r.json_dati.percorso).read_text())["generazione"]["controllo_direzione"]["sinistra"]["fotogrammi_corretti"]
    assert rifatti <= {k for k, v in c.items() if v == "rigenerato"} and not any(v.startswith("copiato") for v in c.values()), (c, f.chiamate)
    assert set(r.metadati["animazione"]["da_rivedere"].get("sinistra", [])) <= {0} and "riga_sinistra_rifatta" not in f.chiamate


def test_qualita_alta(tmp_path, monkeypatch):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); f = CopiaPose()
    req = RichiestaPersonaggio(descrizione="cavaliere con la spada", animazione="colpito", solo_vista="lato", fotogrammi=4, seed=3, qualita="alta")
    a, b = (ch.generate_character(req, fornitore=f, cartella=tmp_path) for _ in range(2))
    assert len(f.chiamate) == 10 and a.id != b.id and a.metadati["animazione"]["da_rivedere"] == {} and a.metadati["generazione"]["neuroni"] <= ch.stima_neuroni(req)
    assert ch._pose_singole(RichiestaPersonaggio(descrizione="un uomo", animazione="corsa", qualita="alta")) is False


class RigiocaAlta(Rigioca):
    """I disegni veri della prova in qualità alta: quattro pose d'attacco giuste."""
    def genera(self, prompt, w, h, seed, riferimenti=None):
        from service.providers.base import ImmagineGenerata
        from service.quota import costo_klein4b
        nome = f"posa_sinistra_{seed - 1303}" if seed < 1400 else f"rifatto_sinistra_{seed - 1403}"
        self.chiamate.append(nome); im = Image.open(Path(__file__).parent / "dati" / f"alta_{self.anim}_{nome}.jpg").convert("RGB").resize((w, h), Image.LANCZOS)
        return ImmagineGenerata(im, "vero", seed, prompt, w, h, costo_klein4b(w, h, [(375, 500)] * 2))


def test_attacco_in_alta_qualita_non_si_tocca(tmp_path, monkeypatch):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); f = RigiocaAlta("attacco")
    req = RichiestaPersonaggio(descrizione="soldato con barba, elmo e spada", animazione="attacco", solo_vista="lato", fotogrammi=4, seed=1303, cella=256, qualita="alta", personaggio=str(Path(__file__).parent / "dati" / "soldato_riferimento.png"))
    r = ch.generate_character(req, fornitore=f, cartella=tmp_path)
    c = json.loads(Path(r.json_dati.percorso).read_text())["generazione"]["controllo_direzione"]["sinistra"]["fotogrammi_corretti"]
    assert set(c) <= {"0"} and set(f.chiamate) <= {f"posa_sinistra_{i}" for i in range(4)} | {"rifatto_sinistra_0"}, "la prima posa ha tre braccia e la sagoma è cambiata; le altre tre sono giuste"


def test_arma_doppia_e_spada_bassa():
    from service.imaging import ritaglia, scontorna
    from service.pose import arma_doppia
    fig = lambda n: ritaglia(scontorna(Image.open(Path(__file__).parent / "dati" / n).convert("RGB"), chiave=(0, 255, 0))[0])
    assert arma_doppia(fig("alta_colpito_posa_sinistra_3.jpg"))
    assert not any(arma_doppia(fig(f"alta_attacco_posa_sinistra_{i}.jpg")) for i in range(4))
    bassa = fig("alta_attacco_posa_sinistra_3.jpg")
    assert gambe_in_piu(bassa) and not gambe_in_piu(bassa, arma=True)


def test_incerto_non_si_copia(tmp_path, monkeypatch):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); monkeypatch.setattr(ch, "posa_sbagliata", lambda fr, a, v: [1])
    req = RichiestaPersonaggio(descrizione="cavaliere con la spada", animazione="colpito", solo_vista="lato", fotogrammi=4, seed=3)
    r = ch.generate_character(req, fornitore=CopiaPose(), cartella=tmp_path)
    assert r.metadati["animazione"]["da_rivedere"] == {"sinistra": [1]}
    foglio = Image.open(r.sprite_sheet.percorso); c = foglio.width // 4
    celle = [foglio.crop((i * c, 0, i * c + c, foglio.height)).tobytes() for i in range(4)]
    assert len(set(celle)) == 4


def test_bastone_nero_e_sbilanciamento():
    from service.imaging import ritaglia, scontorna
    from service.pose import _inclinazione, asta_nera, piega_indietro
    from service.prompts import con_spada
    fig = lambda n: ritaglia(scontorna(Image.open(Path(__file__).parent / "dati" / n).convert("RGB"), chiave=(0, 255, 0))[0])
    assert asta_nera(fig("terza_attacco_1.jpg")) and not asta_nera(fig("terza_attacco_2.jpg")) and not asta_nera(fig("terza_colpito_2.jpg"))
    dritto = fig("terza_colpito_2.jpg"); f, g = piega_indietro([dritto] * 4)
    assert g[0] == g[3] == 0 and g[1] > g[2] > 3 and _inclinazione(f[1]) > _inclinazione(f[2]) > _inclinazione(f[0]) + 3
    assert con_spada("cavaliere con la spada") and not con_spada("nano con ascia")


def test_guida_con_la_spada(tmp_path, monkeypatch):
    monkeypatch.setattr(ch, "REGISTRO", Registro(tmp_path / "q.json", tetto=9000)); viste = []; vera = ch.riga_manichini
    monkeypatch.setattr(ch, "riga_manichini", lambda *a: viste.append(a[-1]) or vera(*a))
    for d in ("cavaliere con la spada", "nano con ascia"):
        ch.generate_character(RichiestaPersonaggio(descrizione=d, animazione="colpito", solo_vista="lato", fotogrammi=4, seed=3), fornitore=CopiaPose(), cartella=tmp_path)
    assert viste[0] is True and viste[-1] is False
    assert manichino("attacco_arma", "sinistra", 0, 4, 300, spada=True).height <= manichino("colpito", "sinistra", 0, 4, 300).height + 3, "la spada alzata non supera la testa"
