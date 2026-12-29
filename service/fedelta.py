"""Fedeltà alla descrizione: ciò che il modello di testo perde o cambia riassumendo, rimesso a posto senza spendere neuroni.

Nato dai ritratti di D&D Alone: una "donna gnoma" e un "uomo mezzorco" erano diventati due uomini qualunque, perché la
descrizione cominciava dall'inquadratura e il soggetto si perdeva; la "luce di candela" disegnava sempre una candela;
in un paesaggio con "nessun personaggio" comparivano due persone.
"""
from __future__ import annotations

import re

_IT = re.compile(r"\b(il|lo|la|gli|le|un|uno|una|di|del|della|dei|delle|con|che|nel|nella|sul|sulla|per|senza|e|è|da|al|alla)\b", re.I)
_EN = re.compile(r"\b(the|a|an|of|with|and|in|on|from|at|his|her|their|is|are|by|over|under|behind|wearing)\b", re.I)


def gia_inglese(testo: str) -> bool:
    """Una descrizione scritta in inglese non va riassunta: passa così com'è."""
    return len(_EN.findall(testo)) >= 2 and not _IT.search(re.sub(r"\ba\b|\bper\b", " ", testo)) and not re.search(r"[àèéìòù]", testo)


# (parole italiane, parole inglesi che bastano, che cosa scrivere)
_SESSO = [
    (r"donn[ae]|femmina|ragazz[ae]|bambina|signora|maga|strega|guerriera|regina|principessa|ladra|sacerdotessa|calciatrice|elfa|nana|gnoma|mezzorca|mezzelfa",
     r"wom[ae]n|female|girls?|lady|queen|princess|sorceress|witch|priestess", "woman"),
    (r"uom(?:o|ini)|maschio|ragazz[oi]|bambino|signore|mago|stregone|guerriero|re|principe|ladro|sacerdote|calciatore|elfo|nano|gnomo|mezzorco|mezzelfo",
     r"m[ae]n|male|boys?|gentleman|king|prince|wizard|sorcerer|priest|bearded", "man"),
]
_SPECIE = [
    (r"mezz(?:o|')?\s?orc[oa]", r"half[- ]orc", "half-orc"), (r"mezz(?:o|')?\s?elf[oa]", r"half[- ]elf(?:in|ven)?", "half-elf"),
    (r"elf[oaei]", r"elf|elves|elven|elvish", "elf"), (r"nan[oaie]", r"dwar(?:f|ves|ven|vish)", "dwarf"), (r"gnom[oaei]", r"gnome?s?|gnomish", "gnome"),
    (r"halfling", r"halfling", "halfling"), (r"orc(?:o|hi|hessa)", r"orcs?|orcish", "orc"), (r"tiefling", r"tiefling", "tiefling"),
    (r"dragonid[ei]", r"dragonborn|dragon[- ]head(?:ed)?", "dragonborn with a dragon head and scales"), (r"goblin", r"goblin", "goblin"),
    (r"troll", r"troll", "troll"), (r"vampir[oa]", r"vampires?", "vampire"), (r"scheletro", r"skeletons?", "skeleton"), (r"robot|androide", r"robots?|android", "robot"),
]
_ETA = [
    (r"bambin[oaie]", r"child(?:ren)?|kids?|little (?:boy|girl)", "child"), (r"ragazz[oaie]|adolescent[ei]", r"teen\w*|young|boys?|girls?", "teenage"),
    (r"anzian[oaei]|vecchi[oa]? (?:uomo|donna|mago|maga)", r"elderly|old(?:er)?|aged", "elderly"), (r"mezza et[àa]|matur[oa]", r"middle[- ]aged|mature", "middle-aged"),
    (r"adult[oaie]", r"adult|grown", "adult"),
]
_COLORI = {"ross[oaie]": "red", "ver(?:de|di)": "green", "blu": "blue", "azzurr[oaie]": "light blue", "giall[oaie]": "yellow", "arancion[ei]": "orange", "viola": "purple",
           "ner[oaie]": "black", "bianc(?:o|a|hi|he)": "white", "grigi[oae]?": "gray", "marron[ei]": "brown", "castan[oaie]": "brown", "biond[oaie]": "blond", "ramat[oaie]": "copper red",
           "argento|argentat[oaie]": "silver", "dorat[oaie]|oro": "golden", "bronzo": "bronze", "ambra": "amber", "rosa": "pink"}
_PARTI = {"capelli": ("hair", "hair"), "occhi": ("eyes?", "eyes"), "pelle": ("skin", "skin"), "squame": ("scales?|scaled", "scales"), "mantello": ("cloak|cape|mantle", "cloak"),
          "barba": ("beard(?:ed)?", "beard"), "nebbia": ("fog|mist(?:y)?|haze", "fog"), "cielo": ("sky", "sky"), "maglia": ("jersey|shirt", "jersey"), "armatura|corazza": ("armou?r|breastplate", "armor")}
_TRATTI = [
    (r"zanne", r"tusks?|fangs?", "two small tusks rising from the lower lip"), (r"corna", r"horn(?:s|ed)", "horns on the head"), (r"orecchie (?:\w+ )*a punta", r"pointed ears|pointy ears", "pointed ears"),
    (r"cicatric[ei]", r"scar(?:s|red)?", "a visible scar"), (r"cresta di capelli", r"mohawk|crest", "a mohawk"), (r"lentiggini", r"freckle[sd]?", "freckles"),
    (r"trecc[ei]\w*|treccia", r"braid(?:s|ed)?|plaits?", "braided hair"), (r"baffi", r"m(?:o)?ustaches?", "a mustache"), (r"occhiali", r"glasses|goggles|spectacles", "glasses"),
    (r"due lune", r"two moons|twin moons|double moon", "two moons in the sky"), (r"coda", r"tail", "a tail"), (r"ali", r"wing(?:s|ed)", "wings"),
]
_NEGATO = re.compile(r"\b(?:senza|niente|nessun[oa]?|non|né|priv[oa] di)\b[^,.;]{0,14}$", re.I)


def _c_e(schema: str, testo: str) -> re.Match | None:
    """La parola c'è e non è negata ("senza barba")."""
    for m in re.finditer(rf"\b(?:{schema})\b", testo, re.I):
        if not _NEGATO.search(testo[:m.start()]):
            return m
    return None


def soggetto(it: str) -> str | None:
    """Il soggetto in tre parole ("adult gnome woman"), solo quando la descrizione parla di una persona sola."""
    sessi = [en for i, _, en in _SESSO if _c_e(i, it)]
    if len(sessi) != 1 or re.search(r"\b(due|tre|quattro|cinque|gruppo|folla|squadra|coppia|amici|uomini|donne|insieme a)\b(?!\s*(?:corna|zanne|lune|trecc|ali\b|codini|gross|piccol|occhi|spad|pugnal|cod[ae]))", it, re.I):
        return None
    specie = next((en for i, _, en in _SPECIE if _c_e(i, it)), "")
    eta = next((en for i, _, en in _ETA if _c_e(i, it)), "")
    nome, _, resto = specie.partition(" with ")
    return " ".join(x for x in (eta, nome, sessi[0]) if x) + (f" with {resto}" if resto else "")


def _manca_soggetto(it: str, en: str) -> bool:
    return any(_c_e(i, it) and not re.search(rf"\b(?:{e})\b", en, re.I) for gruppo in (_SESSO, _SPECIE, _ETA) for i, e, _ in gruppo)


def dettagli_mancanti(it: str, en: str) -> list[str]:
    """I dettagli scritti in italiano che nella traduzione non ci sono più."""
    out = [frase for i, e, frase in _TRATTI if _c_e(i, it) and not re.search(rf"\b(?:{e})\b", en, re.I)]
    for i, (e, nome) in _PARTI.items():
        m = _c_e(i, it)
        if not m:
            continue
        vicino = re.split(r"[,.;:]|\bcon\b|\be\b", it[m.end():m.end() + 40])[0]
        colore = next((c for k, c in _COLORI.items() if re.search(rf"\b(?:{k})\b", vicino, re.I)), None)
        if colore and not (re.search(rf"\b(?:{e})\b", en, re.I) and re.search(rf"\b{colore.split()[-1].replace('golden', 'gold(?:en)?').replace('gray', 'gr[ae]y').replace('blond', 'blonde?')}\b", en, re.I)):
            out.append(f"{colore} {nome}")
    if re.search(r"\b(senza|niente|nessuna) barba\b", it, re.I) and not re.search(r"clean[- ]shaven|beardless|no beard|without (?:a )?beard|smooth[- ]faced", en, re.I) and "woman" not in (soggetto(it) or ""):
        out.append("clean-shaven face")
    return out


def completa(it: str, en: str, ritratto: bool = False, note: list | None = None) -> str:
    """La traduzione con il soggetto in testa e i dettagli persi in coda."""
    if it.strip() == en.strip():
        return en
    chi, persi = soggetto(it), dettagli_mancanti(it, en)
    davanti = chi and (ritratto or _manca_soggetto(it, en))
    if note is not None and (persi or (chi and _manca_soggetto(it, en))):
        note.append("rimesso nella descrizione: " + ", ".join(([chi] if davanti else []) + persi))
    t = en.strip().rstrip(" .")
    if davanti:
        t = f"{'an' if chi[0] in 'aeiou' else 'a'} {chi}: {t}"
    return t + (", " + ", ".join(persi) if persi else "")


def adulto(it: str) -> bool:
    return bool(re.search(r"\b(adult[oaie]?|matur[oa]|middle-aged|grown)\b", it, re.I)) and not re.search(r"\b(bambin[oaie]|child(?:ren)?)\b", it, re.I)


_LUME_IT = re.compile(r"\b(?:luc[ei]|lume|chiarore|bagliore|illuminat[oa])\b[^.,;]{0,18}\bcandel[ae]\b", re.I)
_LUME_EN = re.compile(r"\b(?:(?:the|a)\s+)?(?:(?:warm|soft|dim|gentle)\s+)*(?:candle[- ]?light(?:ing)?|candle[- ]?lit|(?:light|glow) of (?:a |the )?candles?|light from (?:a |the )?candles?)\b|\b(?:with\s+)?(?:(?:a|one|the)\s+)?(?:(?:single|lone|small|lit|burning)\s+)*candles? (?:casting|giving|shedding|throwing) (?:an?\s+)?(?:\w+\s+){0,2}(?:glow|light)\b", re.I)


def luce_senza_candela(testo: str, en: str) -> str:
    """"Luce di candela" è un colore della luce: il modello disegnava ogni volta una candela accesa accanto alla persona."""
    if re.search(r"\b(candel\w*|candles?)\b", _LUME_EN.sub(" ", _LUME_IT.sub(" ", testo)), re.I):
        return en                                            # la candela è chiesta davvero
    return _LUME_EN.sub("warm golden light", en)


_VUOTO = re.compile(r"\b(?:nessun[oa]?\s+(?:persona(?:ggio)?|figura|essere umano|uomo)|senza\s+(?:persone|personaggi|figure|gente|nessuno)|disabitat[oa]|desert[oa] e silenzios[oa]|(?:no|without)\s+(?:people|persons?|characters?|humans?|figures?))\b", re.I)


def senza_persone(testo: str) -> bool:
    return bool(_VUOTO.search(testo))
