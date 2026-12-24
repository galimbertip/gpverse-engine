"""Design system del kit UI: dalla descrizione (o dalla palette) ai colori per ruolo, con contrasto dei testi garantito.

Tutto deterministico e senza chiamate a modelli: stessa richiesta = stesso kit, zero neuroni.
"""
from __future__ import annotations

import colorsys
import re

from .icone import _norma

# ---- colori ----------------------------------------------------------------------------------


def rgb(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def esa(r: float, g: float, b: float) -> str:
    return "#" + "".join(f"{max(0, min(255, round(x))):02x}" for x in (r, g, b))


def mescola(a: str, b: str, t: float) -> str:
    return esa(*(x + (y - x) * t for x, y in zip(rgb(a), rgb(b))))


def _hls(c: str) -> tuple[float, float, float]:
    return colorsys.rgb_to_hls(*(x / 255 for x in rgb(c)))


def _da_hls(h: float, l: float, s: float) -> str:
    return esa(*(x * 255 for x in colorsys.hls_to_rgb(h % 1, max(0, min(1, l)), max(0, min(1, s)))))


def luminanza(c: str) -> float:
    v = [x / 255 for x in rgb(c)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrasto(a: str, b: str) -> float:
    x, y = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def testo_su(*fondi: str) -> str:
    """Bianco o quasi nero: quello che si legge meglio sul peggiore dei fondi indicati."""
    return max(("#ffffff", "#0d0b14"), key=lambda t: min(contrasto(t, f) for f in fondi))


def leggibile(c: str, fondo: str, minimo: float = 4.5) -> str:
    """Sposta il colore verso il bianco o il nero finché si legge sul fondo."""
    verso = testo_su(fondo)
    for i in range(21):
        m = mescola(c, verso, i / 20)
        if contrasto(m, fondo) >= minimo:
            return m
    return verso


# ---- temi: parole della descrizione → colori -------------------------------------------------
# (nome, radici delle parole, primario, accento, tinta delle superfici, scuro?)
TEMI = [
    ("calcio", "calci stadi pallon goal squadr campionat soccer footbal sport", "#1fa34a", "#ffc93c", "#10281c", True),
    ("horror", "horror zombi vampir spettr fantasm sangu oscur macabr dark haunted incub", "#a3182b", "#d9b36c", "#170d14", True),
    ("spazio", "spazi spac galass galax astr alien fantascienz sci scifi robot futur stell navicell", "#2f7bff", "#35e0d0", "#0e1530", True),
    ("citta_neon", "cyber neon futurist hacker citta city nott notturn night", "#d92bd0", "#22e0ff", "#170f2e", True),
    ("fantasy", "fantas mediev medieval cavalier knight castel castl drag dragon magi magic wizard elf dungeon gdr rpg eroe eroi", "#8a4b1f", "#e8b440", "#2b1c14", True),
    ("mare", "mar sea ocean pirat pirate acqu water pesc fish spiagg beach nav isol island", "#1482b8", "#ffb545", "#e9f5fa", False),
    ("natura", "natur forest bosc giungl jungl giardin garden alber fattori farm piant fior animal", "#4c8b2b", "#f2a33a", "#f3f6e6", False),
    ("ghiaccio", "ghiacci ice nev snow invern winter artic natal christmas", "#2f86d6", "#e2475b", "#eef6fd", False),
    ("deserto", "desert sabbi sand western cowboy egitt egypt faraon", "#c0622a", "#1f9c94", "#fbf0dc", False),
    ("dolci", "dolc caramell candy zuccher cake tort gelat bambin kid puzzle kawaii", "#e84f8a", "#ffc23d", "#fff1f6", False),
    ("lusso", "lusso elegant luxury casin poker premium classic", "#8c1d3a", "#d8b25a", "#1a1417", True),
    ("strumento", "gestional dashboard ufficio aziend lavor tool strument app software crm editor", "#3d63dd", "#12a594", "#f4f5f9", False),
]
TEMA_BASE = ("gpverse", "", "#6d4aff", "#ffc93c", "#1b1930", True)

COLORI = [  # radici → colore vivo
    (r"ross[oiae]|red|rubino", "#d92f3a"), (r"blu|blue", "#2563d9"), (r"azzurr\w+|celest\w+|cyan", "#2aa5e0"), (r"verd[ei]|green|smeraldo", "#23964b"),
    (r"giall\w+|yellow", "#f5c02c"), (r"arancion\w*|orange", "#ee7a1f"), (r"viol[ae]|purple|lilla", "#8246d6"), (r"rosa|pink|fucsia|magenta", "#e6458f"),
    (r"turchese|teal", "#14a39a"), (r"marron\w*|brown|legno|wood", "#8a5426"), (r"oro|dorat\w+|gold|golden", "#e0ab35"), (r"argent\w+|silver|grig\w+|gray|grey", "#8b93a5"),
]


def scegli_tema(descrizione: str) -> tuple[tuple, list[str]]:
    """Tema con più parole riconosciute; a parità vince quello la cui parola compare prima."""
    parole = _norma(descrizione).split()
    meglio, trovate = TEMA_BASE, []
    for t in TEMI:
        rad = t[1].split()
        # radici corte (mar, elf, app…) solo con al massimo due lettere in più: "mar" prende "mare", non "marrone"
        v = [p for p in parole if any(p.startswith(r) and (len(r) > 4 or len(p) - len(r) <= 2) for r in rad)]
        if len(v) > len(trovate) or (v and len(v) == len(trovate) and parole.index(v[0]) < parole.index(trovate[0])):
            meglio, trovate = t, v
    return meglio, trovate


def colori_nominati(descrizione: str) -> tuple[list[str], bool | None]:
    """Colori citati nell'ordine in cui compaiono, e modo scuro (nero) o chiaro (bianco) se citati."""
    d = _norma(descrizione)
    trovati = []
    for r, c in COLORI:
        m = re.search(rf"\b(?:{r})\b", d)
        if m:
            trovati.append((m.start(), c))
    nero = re.search(r"\b(ner[oiae]|black|scur[oiae]|dark)\b", d)
    bianco = re.search(r"\b(bianc\w+|white|chiar[oiae]|light)\b", d)
    scuro = None if bool(nero) == bool(bianco) else bool(nero)
    return [c for _, c in sorted(trovati)], scuro


def _dalla_palette(pal: list[str]) -> dict:
    """Ruoli dai colori dati: i più vivi fanno da primario e accento, il più scuro o il più chiaro da superficie."""
    pal = [c.lower() for c in dict.fromkeys(pal)]

    def vivo(c):
        _, l, s = _hls(c)
        return s * (1 - abs(2 * l - 1))
    vivi = sorted((c for c in pal if vivo(c) > 0.12), key=vivo, reverse=True)
    primo = vivi[0] if vivi else pal[0]
    altri = [c for c in vivi[1:] if min(abs(_hls(c)[0] - _hls(primo)[0]), 1 - abs(_hls(c)[0] - _hls(primo)[0])) > 0.06] or vivi[1:]
    resto = [c for c in pal if c not in (primo, *altri[:1])]
    estremi = sorted(resto, key=lambda c: abs(luminanza(c) ** 0.5 - 0.5), reverse=True)
    fondo = next((c for c in estremi if luminanza(c) < 0.09 or luminanza(c) > 0.6), None)
    neutro = primo if not vivi and len(pal) > 1 else None
    return {"primario": primo, "accento": altri[0] if altri else (next((c for c in pal if c != primo), None) if neutro else None), "fondo": fondo}


def costruisci_colori(descrizione: str, palette: list[str] | None, modo: str, seed: int | None) -> tuple[dict, dict]:
    """Colori per ruolo + spiegazione di come sono stati scelti (finisce nel JSON)."""
    tema, parole = scegli_tema(descrizione)
    nome, _, primario, accento, fondo, scuro = tema
    nominati, scuro_detto = colori_nominati(descrizione)
    origine = "tema"
    if palette:
        p = _dalla_palette(palette)
        primario = p["primario"]
        accento = p["accento"] or _da_hls(_hls(primario)[0] + 0.45, 0.6, max(0.35, _hls(primario)[2]))
        if p["fondo"]:
            fondo, scuro = p["fondo"], luminanza(p["fondo"]) < 0.3
        else:
            fondo = mescola(primario, "#0f0e17" if scuro else "#ffffff", 0.88)
        origine = "palette"
    elif nominati:
        primario = nominati[0]
        if len(nominati) > 1:
            accento = nominati[1]
        elif contrasto(accento, primario) < 1.5:
            accento = "#ffc93c" if contrasto("#ffc93c", primario) >= 1.5 else "#2563d9"
        fondo = mescola(primario, "#0f0e17" if scuro else "#ffffff", 0.88)
        origine = "colori nella descrizione"
        if scuro_detto is not None:
            scuro = scuro_detto
    elif scuro_detto is not None:
        scuro = scuro_detto
    if modo != "auto":
        scuro = modo == "scuro"
    if scuro != (luminanza(fondo) < 0.3):   # la superficie non è del modo richiesto: la rifaccio con la tinta del primario
        fondo = mescola(primario, "#0f0e17" if scuro else "#ffffff", 0.88)
    if seed:                                # variazione piccola e ripetibile: solo la tinta dell'accento
        h, l, s = _hls(accento)
        if not palette:
            accento = _da_hls(h + ((seed % 9) - 4) * 0.008, l, s)

    sup = mescola(fondo, "#ffffff", 0.07) if scuro else mescola(fondo, "#ffffff", 0.6)
    sup2 = mescola(fondo, "#ffffff", 0.15) if scuro else mescola(fondo, primario, 0.10)
    testo = leggibile(mescola(testo_su(sup), primario, 0.06), sup, 10)
    col = {
        "sfondo": mescola(fondo, "#000000", 0.25) if scuro else mescola(fondo, primario, 0.05),
        "superficie": sup, "superficie_2": sup2,
        "incavo": mescola(fondo, "#000000", 0.42) if scuro else mescola(fondo, primario, 0.16),
        "contorno": mescola(fondo, "#000000", 0.62) if scuro else mescola(primario, "#120f1c", 0.78),
        "linea": mescola(sup, testo, 0.24),
        "testo": testo, "testo_tenue": leggibile(mescola(testo, sup, 0.35), sup2 if contrasto(testo, sup2) < contrasto(testo, sup) else sup, 4.8),
        "primario": primario, "secondario": mescola(sup2, testo, 0.12), "accento": accento,
        "successo": "#2f9e52", "avviso": "#f0a52b", "pericolo": "#d6333f",
    }
    dt = abs(_hls(primario)[0] - _hls(col["pericolo"])[0])
    if min(dt, 1 - dt) < 0.05 and _hls(primario)[2] > 0.35 and abs(luminanza(primario) - luminanza(col["pericolo"])) < 0.12:
        col["pericolo"] = "#7d1626"         # principale già rosso: "Esci" deve distinguersi da "Gioca"
    for r in ("primario", "secondario", "accento", "successo", "avviso", "pericolo"):
        col[f"su_{r}"] = testo_su(col[r])
    return col, {"tema": nome, "parole_riconosciute": parole, "colori_da": origine, "modo": "scuro" if scuro else "chiaro"}


# ---- stili: gli stessi nomi dei personaggi ---------------------------------------------------
_TONDO = '"Baloo 2","Fredoka","Nunito",ui-rounded,"Trebuchet MS",system-ui,sans-serif'
_BASE = dict(raggio=14, bordo=3, spessore=5, sfuma=0.16, lucido=0.0, ombra="", punti=False, filo=False, icona=2.0, tondo=True, font=_TONDO, peso=800, maiuscole=False, luce=False)
STILI_UI: dict[str, dict] = {
    "cartoon": {**_BASE, "lucido": 0.22},
    "semirealistico": {**_BASE, "raggio": 8, "bordo": 1.5, "spessore": 0, "sfuma": 0.24, "ombra": "morbida", "icona": 1.5, "luce": True,
                       "font": '"Rajdhani","Barlow","Segoe UI",system-ui,sans-serif', "peso": 700, "maiuscole": True},
    "pixel": {**_BASE, "raggio": 0, "bordo": 4, "spessore": 4, "sfuma": 0.0, "tondo": False,
              "font": '"Press Start 2P","Silkscreen","Courier New",ui-monospace,monospace', "peso": 700, "maiuscole": True},
    "anime": {**_BASE, "raggio": 26, "bordo": 2, "spessore": 0, "sfuma": 0.26, "lucido": 0.30, "ombra": "morbida", "icona": 1.7, "peso": 700},
    "fumetto": {**_BASE, "raggio": 5, "bordo": 3.5, "spessore": 0, "sfuma": 0.0, "ombra": "netta", "punti": True, "icona": 2.3,
                "font": '"Bangers","Comic Neue","Comic Sans MS",Impact,system-ui,sans-serif', "peso": 800, "maiuscole": True},
    "dipinto": {**_BASE, "raggio": 10, "bordo": 2.5, "spessore": 2, "sfuma": 0.2, "ombra": "morbida", "filo": True, "icona": 1.7,
                "font": '"Cinzel","Alegreya","Palatino Linotype",Palatino,Georgia,serif', "peso": 700},
    "chibi": {**_BASE, "raggio": 24, "bordo": 3.5, "spessore": 5, "sfuma": 0.10, "lucido": 0.34, "icona": 2.3},
}


def stile_ui(stile: str) -> tuple[str, dict]:
    """Stile riconosciuto anche dentro un testo libero; altrimenti cartoon."""
    s = _norma(stile)
    n = next((k for k in STILI_UI if k in s), "cartoon")
    return n, STILI_UI[n]
