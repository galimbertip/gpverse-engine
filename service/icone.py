"""Libreria di icone vettoriali (griglia 24×24) disegnate una volta sola e vestite dallo stile del kit.

Ogni icona ha forme piene ("f": corpo colorato e contorno) e tratti ("l": solo linea).
I nomi si cercano in italiano o in inglese; un nome sconosciuto dà errore con i suggerimenti, mai un disegno inventato.
"""
from __future__ import annotations

import difflib
import math
import re
import unicodedata


def _cerchio(x: float, y: float, r: float) -> str:
    return f"M{x - r:g} {y:g}a{r:g} {r:g} 0 1 0 {2 * r:g} 0a{r:g} {r:g} 0 1 0 {-2 * r:g} 0Z"


def _poligono(n: int, x: float, y: float, r: float, r2: float | None = None, giro: float = -90) -> str:
    """Poligono regolare, o stella se c'è r2."""
    k = n * 2 if r2 else n
    pt = []
    for i in range(k):
        a = math.radians(giro + 360 * i / k)
        q = r2 if r2 and i % 2 else r
        pt.append(f"{x + q * math.cos(a):.2f} {y + q * math.sin(a):.2f}")
    return "M" + "L".join(pt) + "Z"


def _ingranaggio() -> str:
    pt = []
    for i in range(8):
        c = 45 * i - 90
        for da, r in ((-14, 6.9), (-9, 9.6), (9, 9.6), (14, 6.9)):
            a = math.radians(c + da)
            pt.append(f"{12 + r * math.cos(a):.2f} {12 + r * math.sin(a):.2f}")
    return "M" + "L".join(pt) + "Z"


ICONE: dict[str, dict] = {
    "gioca": {"f": "M7 4.5v15l12.5-7.5Z", "s": "play avvia start"},
    "pausa": {"f": "M6 4.5h4v15H6ZM14 4.5h4v15h-4Z", "s": "pause"},
    "ferma": {"f": "M5.5 5.5h13v13h-13Z", "s": "stop"},
    "ricomincia": {"l": "M19.5 12a7.5 7.5 0 1 1-2.4-5.5M19.8 3.2v4.6h-4.6", "s": "restart riprova retry ricarica reload"},
    "indietro": {"l": "M20 12H4.5M11 5.5 4.5 12l6.5 6.5", "s": "back sinistra left"},
    "avanti": {"l": "M4 12h15.5M13 5.5l6.5 6.5-6.5 6.5", "s": "next forward destra right"},
    "su": {"l": "M12 20V4.5M5.5 11 12 4.5l6.5 6.5", "s": "up"},
    "giu": {"l": "M12 4v15.5M5.5 13l6.5 6.5 6.5-6.5", "s": "down"},
    "menu": {"l": "M4 6.5h16M4 12h16M4 17.5h16", "s": "hamburger"},
    "chiudi": {"l": "M5.5 5.5l13 13M18.5 5.5l-13 13", "s": "close annulla cancel x"},
    "conferma": {"l": "M4.5 12.5l5 5L19.5 7", "s": "ok check spunta si confirm"},
    "piu": {"l": "M12 4.5v15M4.5 12h15", "s": "plus aggiungi add"},
    "meno": {"l": "M4.5 12h15", "s": "minus togli remove"},
    "casa": {"f": "M3.5 11.5 12 4l8.5 7.5H18V20H6v-8.5Z", "l": "M10 20v-5h4v5", "s": "home"},
    "impostazioni": {"f": _ingranaggio(), "b": _cerchio(12, 12, 3), "s": "settings opzioni options ingranaggio gear"},
    "audio": {"f": "M4 9.5h3.5L12 5.5v13l-4.5-4H4Z", "l": "M15.2 9.2a4 4 0 0 1 0 5.6M17.8 6.6a7.6 7.6 0 0 1 0 10.8", "s": "volume suono sound"},
    "muto": {"f": "M4 9.5h3.5L12 5.5v13l-4.5-4H4Z", "l": "M15.5 9.5l5 5M20.5 9.5l-5 5", "s": "mute silenzio"},
    "musica": {"f": _cerchio(7, 17.5, 2.7) + _cerchio(16.8, 15.5, 2.7), "l": "M9.7 17.5V6l9.8-2v11.5", "s": "music nota"},
    "cuore": {"f": "M12 20C5.5 15.5 3 12.2 3 8.8 3 6 5 4.2 7.4 4.2c1.9 0 3.6 1.1 4.6 3 1-1.9 2.7-3 4.6-3C19 4.2 21 6 21 8.8c0 3.4-2.5 6.7-9 11.2Z", "s": "heart vita vite life salute hp"},
    "stella": {"f": _poligono(5, 12, 12.6, 9.6, 4.3), "s": "star preferito"},
    "moneta": {"f": _cerchio(12, 12, 8.8), "l": _cerchio(12, 12, 5.6) + "M12 9.6v4.8", "s": "coin monete soldi oro gold"},
    "gemma": {"f": "M7 4.5h10l4 5L12 20.5 3 9.5Z", "l": "M3 9.5h18M8.7 9.5 12 20M15.3 9.5 12 20M7 4.5l1.7 5L12 4.5l3.3 5 1.7-5", "s": "gem diamante diamond cristallo"},
    "trofeo": {"f": "M7 3.5h10V10a5 5 0 0 1-10 0ZM7.5 20.5h9V18h-9Z", "l": "M7 5.5H3.5C3.5 9 5 10.5 7.2 10.8M17 5.5h3.5c0 3.5-1.5 5-3.7 5.3M12 15v3", "s": "trophy coppa premio vittoria"},
    "corona": {"f": "M4 18.5 3 7.5l5 4L12 5l4 6.5 5-4-1 11Z", "l": "M4.3 15.5h15.4", "s": "crown re"},
    "energia": {"f": "M13.5 2.5 5 13.5h6l-1.5 8 9-11.5h-6Z", "s": "energy fulmine lightning mana potenza"},
    "scudo": {"f": "M12 3l8 2.8V12c0 4.6-3.2 7.7-8 9.3C7.2 19.7 4 16.6 4 12V5.8Z", "l": "M12 6.5v11", "s": "shield difesa defense"},
    "spada": {"f": "M20.5 3.5 19.5 8 10.5 17 7 13.5l9-9Z", "l": "M5.2 12.2l6.6 6.6M8 16l-4.3 4.3", "s": "sword attacco attack arma"},
    "pozione": {"f": "M9.5 4h5v5.2l4.3 7.3c1 1.9 0 4-2.1 4H7.3c-2.1 0-3.1-2.1-2.1-4L9.5 9.2Z", "l": "M8.5 4h7M7 14.5h10", "s": "potion ampolla"},
    "zaino": {"f": "M5.5 11a6.5 6.5 0 0 1 13 0v9.5h-13Z", "l": "M9.5 5V3.5h5V5M8.5 20.5V15h7v5.5M9.5 10.5h5", "s": "inventario inventory bag borsa"},
    "chiave": {"f": _cerchio(7.7, 16.3, 4.2), "l": "M10.8 13.2 20 4M16.2 7.8l3 3M13.5 10.5l2 2", "s": "key"},
    "lucchetto": {"f": "M5 10.5h14v10H5Z", "l": "M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14.5v2.5", "s": "lock bloccato"},
    "carrello": {"f": "M5.5 7.5h15l-2 8h-11Z", "l": "M2.5 4h2.3l2.7 11.5", "b": _cerchio(9, 19.5, 1.3) + _cerchio(17, 19.5, 1.3), "s": "cart negozio shop"},
    "regalo": {"f": "M4.5 12h15v8.5h-15ZM3.5 8h17v4h-17Z", "l": "M12 8v12.5M12 8C9 8 7 7 7 5.2S10.5 2.8 12 8c1.5-5.2 5-4.6 5-2.8S15 8 12 8", "s": "gift dono"},
    "pallone": {"f": _cerchio(12, 12, 9), "b": _poligono(5, 12, 12, 3.3), "l": "M12 8.7V3.2M15.14 10.98l5.3-1.7M13.94 14.67l3.3 4.5M10.06 14.67l-3.3 4.5M8.86 10.98l-5.3-1.7", "s": "palla ball calcio soccer football"},
    "bandiera": {"f": "M6 4h13l-3 4.5 3 4.5H6Z", "l": "M6 21V3.5", "s": "flag obiettivo"},
    "mappa": {"f": "M3.5 6.5 9 4l6 2.5L20.5 4v13.5L15 20l-6-2.5L3.5 20Z", "l": "M9 4v13.5M15 6.5V20", "s": "map"},
    "luogo": {"f": "M12 21.5C7.5 16 5.5 13 5.5 9.7a6.5 6.5 0 0 1 13 0c0 3.3-2 6.3-6.5 11.8Z", "b": _cerchio(12, 9.7, 2.2), "s": "pin posizione location"},
    "orologio": {"f": _cerchio(12, 12, 8.8), "l": "M12 6.8V12l3.6 2.3", "s": "clock tempo time timer"},
    "utente": {"f": _cerchio(12, 8, 4.3) + "M3.8 20.5c.4-4.5 3.5-6.8 8.2-6.8s7.8 2.3 8.2 6.8Z", "s": "user profilo giocatore player persona"},
    "squadra": {"f": _cerchio(16.5, 8.5, 3) + "M13.5 19.5c0-4 1-6 3.5-6s4.5 2 4.5 6Z" + _cerchio(8.5, 8, 3.7) + "M2 20c.2-4.3 2.6-6.3 6.5-6.3S14.8 15.7 15 20Z", "s": "team gruppo utenti users"},
    "messaggio": {"f": "M4 4.5h16v11.5h-8.5L7 20v-4H4Z", "l": "M8 8.7h8M8 12h5", "s": "chat message fumetto"},
    "campana": {"f": "M5 17.5c1.6-1.6 1.8-3.5 1.8-6.5a5.2 5.2 0 0 1 10.4 0c0 3 .2 4.9 1.8 6.5Z", "l": "M12 5.5v-2M10 20.5h4", "s": "bell notifica notification"},
    "cerca": {"f": _cerchio(10.5, 10.5, 6.5), "l": "M15.5 15.5l5 5", "s": "search lente zoom"},
    "salva": {"f": "M4 4h12.5L20 7.5V20H4Z", "l": "M8 4v4.5h7V4M7.5 20v-6.5h9V20", "s": "save disco"},
    "scarica": {"l": "M12 3.5V15M7 10.5l5 5 5-5M4 20h16", "s": "download"},
    "cestino": {"f": "M6 7.5h12l-1 13H7Z", "l": "M3.8 7.5h16.4M9 7V4h6v3M10 11v6M14 11v6", "s": "trash elimina delete"},
    "modifica": {"f": "M4 20l1-4.5L16 4.5 19.5 8l-11 11Z", "l": "M13.5 7l3.5 3.5", "s": "edit matita pencil"},
    "info": {"f": _cerchio(12, 12, 8.8), "l": "M12 11.2v5M12 7.7v.1", "s": "informazioni aiuto help"},
    "avviso": {"f": "M12 3.5 21.5 20h-19Z", "l": "M12 9.5v5M12 17.3v.1", "s": "warning attenzione alert pericolo"},
    "classifica": {"f": "M3.5 13h5v7.5h-5ZM9.5 6h5v14.5h-5ZM15.5 10h5v10.5h-5Z", "s": "leaderboard statistiche stats punteggi grafico"},
    "benzina": {"f": "M4.5 20.5V5.5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v15Z", "l": "M3 20.5h13M7.3 6.8h4.4v4H7.3ZM14.5 12.5h1.2a1.8 1.8 0 0 1 1.8 1.8v2.4a1.7 1.7 0 0 0 3.4 0V8.8L17.6 5.5", "s": "carburante rifornimento distributore fuel gas"},
    "salvadanaio": {"f": "M4.6 9.6C6 6.9 8.8 5.6 12 5.6c.9 0 1.7.1 2.5.3L18 3.8l.1 3.9c1 .8 1.7 1.7 2.1 2.8h1.6v4.6h-2c-.6 1-1.3 1.7-2.3 2.4v3h-3.6v-1.7a13 13 0 0 1-4.2 0v1.7H6.1v-3.2C4.3 16 3.5 14.3 3.5 12.4c0-1 .4-2 1.1-2.8Z", "l": "M9.300 8.900c1.500-.5 3.100-.5 4.500-.1M3.500 12.300C2.300 12 1.800 11 2.200 9.800", "b": _cerchio(16.6, 10.6, .25), "s": "maialino risparmi risparmio piggy savings"},
    "ricevuta": {"f": "M5 3.500l2.300 1.500 2.300-1.500L12 5l2.400-1.500L16.700 5 19 3.500v17L16.700 19l-2.300 1.500L12 19l-2.400 1.500L7.300 19 5 20.500Z", "l": "M8.500 9.300h7M8.500 12.300h7M8.500 15.300h4", "s": "scontrino movimenti spese fattura receipt bill"},
    "andamento": {"f": "M4 20V16.500l5-5 3.500 3.500 7.500-8V20Z", "l": "M15 6.500h5.200v5.200", "s": "grafici crescita trend chart"},
    "vinile": {"f": _cerchio(12, 12, 9), "l": "M6.6 12A5.4 5.4 0 0 1 12 6.6M17.4 12a5.4 5.4 0 0 1-5.4 5.4", "b": _cerchio(12, 12, 1.6), "s": "disco dj vinyl record giradischi"},
    "microfono": {"f": "M9 6.5a3 3 0 0 1 6 0V11.5a3 3 0 0 1-6 0Z", "l": "M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M8.5 21h7", "s": "karaoke canta voce microphone mic sing"},
}


def _norma(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


_INDICE = {n: n for n in ICONE}
for _n, _d in ICONE.items():
    for _a in _d["s"].split():
        _INDICE.setdefault(_a, _n)


def trova_icona(nome: str) -> str:
    """Nome italiano, inglese o frase breve ('icona del cuore'). Solleva ValueError se non c'è."""
    n = _norma(nome)
    if n in _INDICE:
        return _INDICE[n]
    for p in n.split():
        if p in _INDICE and len(p) > 1:
            return _INDICE[p]
    simili = list(dict.fromkeys(_INDICE[x] for x in difflib.get_close_matches(n, _INDICE, 5, 0.6)))
    raise ValueError(f"icona non disponibile: '{nome}'. " + (f"Forse: {', '.join(simili)}. " if simili else "")
                     + f"Icone disponibili: {', '.join(ICONE)}")


def disegno_icona(nome: str, corpo: str, linea: str, spessore: float, tondo: bool = True) -> str:
    """Contenuto SVG (senza <svg>) sulla griglia 24×24. corpo: riempimento delle forme; linea: contorni e tratti."""
    d = ICONE[nome]
    cap = 'stroke-linecap="round" stroke-linejoin="round"' if tondo else 'stroke-linecap="square" stroke-linejoin="miter"'
    out = []
    if "f" in d:
        out.append(f'<path d="{d["f"]}" fill="{corpo}"/>')
    if "l" in d:
        out.append(f'<path d="{d["l"]}"/>')
    if "b" in d:
        out.append(f'<path d="{d["b"]}" fill="{linea}"/>')
    return f'<g fill="none" stroke="{linea}" stroke-width="{spessore:g}" {cap}>{"".join(out)}</g>'
