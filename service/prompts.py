"""Costruzione dei prompt: stili coerenti, viste, animazioni, traduzione della descrizione."""
from __future__ import annotations

import re

# Preset di stile: lo STESSO testo per tutte le richieste con lo stesso stile → famiglia grafica coerente
STILI = {
    "cartoon": "2D game character art, clean bold dark outlines, flat cel shading with two tones, vibrant saturated colors, slightly stylized proportions, polished mobile game look",
    "semirealistico": "semi-realistic game character art, sports video game style, detailed anatomy and clothing folds, soft studio lighting, crisp edges",
    "pixel": "pixel art game sprite, 16-bit SNES era style, crisp hard pixels, limited palette, no anti-aliasing",
    "anime": "anime style game character, clean lineart, cel shading, expressive face",
    "fumetto": "comic book style character, bold ink lines, flat colors, subtle halftone shading",
    "dipinto": "hand-painted storybook illustration style, soft gouache textures, warm light",
    "chibi": "chibi game character, big head small body (2.5 heads tall), cute, clean outlines, flat colors",
}
STILE_PREDEFINITO = "cartoon"

# le azioni con sagoma guida, momento per momento: serve soprattutto quando si rifà un solo fotogramma
MOMENTI = {
    "tiro": ["wind-up: standing on one leg, the other leg swung far back with the knee bent", "downswing: standing on one leg, the other knee passing beside it with the foot still behind",
             "standing on one leg, the other leg almost straight and low in front of the body, on the same side the nose points to", "follow-through: standing on one leg, the other leg raised high and straight in front of the body, on the same side the nose points to; the back leans slightly backwards"],
    "esultanza": ["crouching with both knees bent, arms low and open", "standing up on the toes, both arms raised high and wide",
                  "both arms raised high and wide, one knee lifted", "both feet down, both arms raised high and wide"],
    "attacco": ["fighting guard, one fist pulled back beside the ribs", "stepping forward, the fist starting to move", "lunging with the punching arm fully straight at shoulder height", "returning to fighting guard, both fists up"],
    "attacco_arma": ["guard: standing upright with the feet close, the weapon raised almost vertical in front of the chest", "weapon swinging forward past the body", "lunging with the arm straight and the weapon pointing forward", "weapon low in front after the strike"],
    "attacco_distanza": ["raising the weapon", "aiming the weapon forward", "shooting, body pushed slightly back", "lowering the weapon"],
    "magia": ["both hands gathered close to the chest", "both hands drawn back beside the ribs", "both arms straight forward with open palms", "arms relaxing, elbows bent"],
    "colpito": ["flinching, shoulders tense", "thrown backwards, torso leaning back, arms flying forward", "staggering back, one foot behind", "regaining balance, knees slightly bent"],
    "sconfitta": ["swaying with weak knees", "knees giving way, sinking down", "down on both knees, back straight", "down on both knees, head and torso bowed forward, arms hanging"],
}


_ARMA = re.compile(r"\b(spad(?:a|e|one)|sciabola|katana|ascia|accetta|martello|mazza|lancia|pugnale|coltello|bastone|falce|tridente|alabarda|swords?|sabre|saber|axe|hammer|mace|spear|dagger|knife|staff|scythe|trident|halberd)\b", re.I)
_SPADA = re.compile(r"\b(spad(?:a|e|one)|sciabola|katana|swords?|sabre|saber)\b", re.I)
_ARMA_DISTANZA = re.compile(r"\b(arco e frecce|arco|balestra|pistola|fucile|cannone|blaster|bow|crossbow|gun|pistol|rifle|cannon)\b", re.I)


def azione_per(animazione: str, descrizione: str) -> str:
    """Le pose cambiano con ciò che il personaggio ha in mano: pugno, arma da mischia o arma a distanza."""
    if animazione not in ("attacco", "colpito", "sconfitta") or re.search(r"\b(disarmat[oa]|senza armi|unarmed|a mani nude|bare hands)\b", descrizione, re.I):
        return animazione
    if _ARMA_DISTANZA.search(descrizione):
        return "attacco_distanza" if animazione == "attacco" else animazione
    return animazione + "_arma" if _ARMA.search(descrizione) else animazione


def con_spada(descrizione: str) -> bool:
    """Nella sagoma guida la spada si disegna come una spada: un'asta scura a volte veniva ricopiata."""
    return bool(_SPADA.search(descrizione))


def momento(animazione: str, indice: int, totale: int) -> str:
    m = MOMENTI.get(animazione)
    return m[round(indice / max(1, totale - 1) * (len(m) - 1))] if m else ""


def vista_per(testo: str, animazione: str) -> str:
    """I testi delle viste dicono "walking": giusto per il passo, ma un personaggio che calcia o esulta finirebbe per camminare."""
    if animazione in ("camminata", "corsa", "fermo"):
        return testo
    return testo.replace("walking diagonally toward", "facing diagonally toward").replace("walking straight away from", "facing straight away from").replace("walking straight toward", "facing straight toward").replace("walking toward", "facing toward")



# viste: (nome, testo per il modello, specchiata_di)
# viste: (nome, testo per il modello, specchiata_di). Testi rigidi: il modello tende a girare il personaggio di tre quarti.
_F = "front view: walking straight toward the viewer, chest and face squarely facing the camera, both shoulders equally visible, symmetrical, not turned sideways"
_L = "strict side profile: walking toward the LEFT edge of the image, nose, chest and toes pointing left, only one eye visible, shirt number not visible"
_B = "back view: walking straight away from the viewer, only the back of the head and the back of the shirt visible, face not visible"
_FL = "three-quarter front view: body turned halfway toward the LEFT edge of the image, walking diagonally toward the viewer and to the left, face partly visible"
_BL = "three-quarter back view: body turned away from the viewer and halfway toward the LEFT edge of the image, back of the head visible, face not visible"
VISTE = {
    1: [("fronte", _F, None)],
    2: [("fronte", _F, None), ("retro", _B, None)],
    4: [("fronte", _F, None), ("sinistra", _L, None), ("destra", None, "sinistra"), ("retro", _B, None)],
    8: [("fronte", _F, None), ("fronte_sinistra", _FL, None), ("fronte_destra", None, "fronte_sinistra"), ("sinistra", _L, None),
        ("destra", None, "sinistra"), ("retro_sinistra", _BL, None), ("retro_destra", None, "retro_sinistra"), ("retro", _B, None)],
}


def viste_richieste(angolazioni: int, solo: str | None = None) -> list[tuple]:
    """Le viste del foglio; `solo` tiene quelle di lato (sinistra e destra) o quella di fronte."""
    if solo == "lato":
        return [v for v in VISTE[4] if v[0] in ("sinistra", "destra")]
    return VISTE[1] if solo == "fronte" else VISTE[angolazioni]


# viste in cui il viso guarda verso sinistra: il servizio controlla la direzione e, se serve, specchia
GUARDA_A_SINISTRA = {"sinistra", "fronte_sinistra"}
PROFILI = {"sinistra"}  # qui l'errore tipico è il fotogramma girato verso la camera; nelle altre viste è quello girato di spalle o viceversa


ANIMAZIONI = {
    "fermo": ("idle breathing animation", "standing relaxed with tiny breathing differences between frames"),
    "camminata": ("walk cycle", "consecutive phases of a natural walk: contact, passing, opposite contact, opposite passing; a clearly visible stride in every frame, legs alternating with one knee bent and one leg forward, arms swinging opposite to the legs, even when seen from the front or the back"),
    "corsa": ("run cycle", "consecutive phases of a fast run with arms pumping and alternating legs"),
    "salto": ("jump animation", "crouch, take-off, mid-air, landing"),
    "attacco": ("punch attack animation", "guard with the fist pulled back beside the ribs, lunging step, impact with the punching arm fully straight at shoulder height, recovery back to guard; bare hands, no weapon, no motion lines, no impact effects"),
    "attacco_arma": ("weapon attack animation", "standing guard with the weapon raised almost vertical in front of the chest, weapon swinging forward, strike with the arm straight and the weapon pointing forward, follow-through with the weapon low in front; the face and the body keep looking in the same direction in every frame, also in the wind-up when only the weapon points behind the back; the same single weapon of image 0 in the same hand in every frame, no motion lines, no slash trails, no impact effects"),
    "attacco_distanza": ("ranged attack animation", "raising the weapon, aiming, shooting with a small recoil, lowering the weapon; the same single weapon of image 0 in every frame, no projectile, no flash, no smoke, no motion lines"),
    "magia": ("spell casting animation", "gathering energy with both hands close to the chest, drawing both hands back, thrusting both open palms forward with straight arms, relaxing the arms; no glow, no particles, no magic effects, no motion lines"),
    "colpito": ("getting hit animation", "flinching, thrown backwards with the torso leaning back and the arms flying forward, staggering back, regaining balance; pained face, no blood, no stars, no motion lines"),
    "sconfitta": ("defeat animation", "swaying with weak knees, knees giving way, down on both knees with a straight back, down on both knees with the head and torso bowed forward and the arms hanging; tired face, no blood, no motion lines"),
    "tiro": ("powerful forward leg-swing animation", "wind-up with the kicking leg swung far back and the knee bent, the kicking leg swinging down beside the planted leg, impact with the kicking leg straight in front, follow-through with the kicking leg high in front; the space around the feet is empty: no ball, no object, no motion lines"),
    "esultanza": ("celebration animation", "crouching before the jump, taking off with both arms raised, at the top of the jump with bent knees and both arms raised high and wide, landing with both arms still raised; big happy smile"),
}

# Fondo "green screen": un colore pieno che il personaggio non usa, così lo scontorno toglie TUTTO il fondo
# (anche quello chiuso tra le gambe) senza toccare bianchi e neri del personaggio.
CHIAVI = {"verde": ("pure bright green", (0, 255, 0)), "magenta": ("pure bright magenta", (255, 0, 255))}
_VERDE_NEL_SOGGETTO = re.compile(r"\b(green|verd[eiao]|lime|smeraldo|emerald|olive green|teal)\b", re.I)
EXTRA = "no floor, no shadow, no text, no watermark, no frame"
# FLUX non ha il prompt negativo: lo dico in positivo e vicino alla descrizione dei vestiti, non in fondo
VESTITI_SENZA_MARCHI = ("All clothing and shoes are completely plain and unbranded: no badges, no crests, no emblems, no patches, "
                        "no sponsor or manufacturer logos, no symbols of any kind; any shirt shows only its own colors, pattern and number")


def scegli_chiave(*testi: str) -> str:
    """Verde, a meno che il personaggio non contenga verde: allora magenta."""
    return "magenta" if any(t and _VERDE_NEL_SOGGETTO.search(t) for t in testi) else "verde"


def sfondo(chiave: str = "verde") -> str:
    nome = CHIAVI[chiave][0]
    return (f"isolated on a flat solid {nome} chroma key background, the exact same {nome} color everywhere including between the legs, "
            f"no gradient, the character itself contains no {nome.split()[-1]}, {EXTRA}")


SFONDO = sfondo("verde")  # compatibilità
for _a in ("colpito", "sconfitta"):          # chi ha una spada non la perde quando viene colpito o cade in ginocchio
    ANIMAZIONI[_a + "_arma"] = (ANIMAZIONI[_a][0], ANIMAZIONI[_a][1] + "; the same single weapon of image 0 stays in the same hand in every frame")
    MOMENTI[_a + "_arma"] = [m + ", weapon still in hand" for m in MOMENTI[_a]]
MOMENTI["colpito_arma"] = ["flinching, shoulders tense, weapon held in front", "thrown backwards, torso leaning far back, weapon held in front, the other arm hanging behind the body",
                           "staggering back, one foot behind, weapon held in front", "regaining balance, knees slightly bent, weapon held in front"]
UNA_SOLA_ARMA = ("The weapon in the hand of the mannequin only shows where it is and where it points: draw there the weapon of image 0, once, with its own shape and colors, never a plain dark stick. Exactly one weapon in the whole picture: "
                 "nothing hanging at the belt, no scabbard, no second blade; the other hand is empty.")


COLORI_COME_RIF = ("Clothing colors exactly as in image 0 in every frame: the same color of shirt, shorts, socks and shoes, never swapped, "
                   "never darker or lighter; the shirt number appears only on the front and on the back of the shirt like in image 0, never on the shorts.")
PASSO_VISIBILE = ("In every single frame one foot is clearly lifted off the ground with the heel up and the knee bent while the other leg carries the weight; "
                  "the legs are never side by side and never in the same position in two frames, also in the front and back views.")


def maglia_liscia(p: str) -> str:
    """Quando il numero lo disegna il servizio (ritocchi.stampa_numero), il modello deve lasciare la maglia senza scritte."""
    p = p.replace("; the shirt number appears only on the front and on the back of the shirt like in image 0, never on the shorts", "")
    p = p.replace(", shirt number not visible", "").replace("its own colors, pattern and number", "its own colors and pattern")
    return p + " The shirt is completely blank on the chest and on the back: no number, no digits, no name, no letters."


DUE_E_DUE = "Every figure has exactly two arms and exactly two legs."


def numero_dietro(descr_en: str) -> str:
    """Il numero di maglia, detto in chiaro per la vista di spalle: da solo il modello lo dimentica."""
    m = re.search(r"\b(?:number|no\.?|#)\s*#?(\d{1,2})\b", descr_en, re.I)
    return f"The number {m.group(1)} is printed large in the center of the back of the shirt in every frame." if m else ""


def palette_testo(palette: list[str] | None) -> str:
    return f"strict color palette: {', '.join(palette)}" if palette else ""


def stile_testo(stile: str | None) -> str:
    s = (stile or STILE_PREDEFINITO).strip()
    return STILI.get(s.lower(), s)  # stile libero accettato così com'è


def prompt_riferimento(descr_en: str, stile: str, palette: list[str] | None, chiave: str = "verde") -> str:
    return ", ".join(x for x in [
        f"Full body character design of {descr_en}", VESTITI_SENZA_MARCHI,
        "standing in a neutral pose with a small gap between the legs and the arms slightly away from the body, front view, entire figure visible from head to shoes, centered, feet drawn directly on the flat background with no ground shadow under them",
        stile_testo(stile), palette_testo(palette), sfondo(chiave),
    ] if x)


BRACCIA_DI_CORSA = "In every frame both elbows are bent at a right angle and the arms pump: one fist is raised in front of the chest, the other elbow is pulled back; the arms never hang straight down."


def prompt_riga(descr_en: str, stile: str, palette: list[str] | None, vista: str, animazione: str, fotogrammi: int, con_stile_ref: bool,
                chiave: str = "verde", guida_frontale: int | None = None, manichini: int | None = None, di_spalle: bool = False) -> str:
    """guida_frontale: indice dell'immagine con la stessa riga vista di fronte (per la riga di spalle:
    il modello copia le pose delle gambe invece di disegnare il personaggio fermo)."""
    nome, fasi = ANIMAZIONI.get(animazione, ANIMAZIONI["fermo"])
    guida = (f"Image {guida_frontale} shows the same {fotogrammi} frames of this {nome} seen from the front. Redraw exactly those poses seen from behind: "
             f"frame by frame the same stride, the same lifted foot and the same arm swing as the matching figure in image {guida_frontale}, "
             "mirrored left-right because the camera is now behind the character; only the back is visible, not the face.") if guida_frontale is not None else ""
    if manichini is not None:
        guida = (f"Image {manichini} is only a pose guide: a row of {fotogrammi} plain gray mannequins, already seen from this camera angle. Figure by figure, from left to right, copy exactly the pose of the matching mannequin: "
                 "the same leg in front, the same bent knee, the same lifted foot, the same arms. Neighbouring figures have clearly different leg positions. "
                 "Do not copy the look of the mannequins: no gray skin, no joints, no bald smooth heads, no blank faces: every head has the face, hair, beard and helmet or hat of image 0; every figure is the character of image 0, fully dressed. " + DUE_E_DUE)
    return " ".join(x for x in [
        f"Game sprite sheet, camera angle for ALL frames: {vista}.",
        f"The exact same character as in image 0 ({descr_en}), same face, outfit, colors and proportions, and the identical hairstyle with the same hair volume, length and texture as in image 0 seen from every side, but seen from this camera angle.",
        VESTITI_SENZA_MARCHI + ".", COLORI_COME_RIF,
        f"Show {fotogrammi} frames of a {nome} in a single horizontal row, left to right, evenly spaced, all the same size, full body, feet on the same baseline.",
        "Each figure stays entirely inside its own equal-width slot with a wide empty gap of background between neighbouring figures: arms, legs and hair never touch, cross or overlap the next figure.",
        f"Frames are {fasi}.",
        PASSO_VISIBILE if animazione in ("camminata", "corsa") and manichini is None else "",
        guida,
        BRACCIA_DI_CORSA if animazione == "corsa" else "",
        numero_dietro(descr_en) if di_spalle else "",
        f"Every frame uses the same camera angle: {vista}.",
        "In the art style of image 1." if con_stile_ref else "",
        stile_testo(stile) + ".", palette_testo(palette), sfondo(chiave) + ".",
    ] if x)


SISTEMA_TRADUZIONE = (
    "You turn a character description written in Italian into a short English visual description for an image generator. "
    "Keep EVERY concrete visual detail: sex, height and build, skin tone, hair style and color, facial hair, clothing and colors, "
    "patterns such as vertical stripes, shirt numbers, accessories, role (e.g. soccer player). Do not invent new details. "
    "Answer with the description only, one line, no quotes, no preface."
)

_IT_EN = {  # ripiego senza modello di testo: le parole più comuni
    "calciatore": "soccer player", "calciatrice": "female soccer player", "alto": "tall", "alta": "tall", "magro": "slim", "magra": "slim",
    "robusto": "stocky", "pelle olivastra": "olive skin", "pelle chiara": "fair skin", "pelle scura": "dark skin", "capelli ricci": "curly hair",
    "capelli lisci": "straight hair", "capelli corti": "short hair", "capelli lunghi": "long hair", "neri": "black", "biondi": "blond", "castani": "brown",
    "barba": "beard", "baffi": "mustache", "maglia a strisce bianconere": "black and white vertical striped jersey", "numero": "number",
    "pantaloncini": "shorts", "calzettoni": "socks", "scarpe": "shoes", "maglia": "jersey", "bianca": "white", "rossa": "red", "blu": "blue",
}


def ripiego_traduzione(descr: str) -> str:
    out = descr.lower()
    for it, en in sorted(_IT_EN.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"\b{re.escape(it)}\b", en, out)
    return out


def prompt_fotogramma(descr_en: str, stile: str, palette: list[str] | None, vista: str, animazione: str, indice: int, totale: int,
                      chiave: str = "verde", manichino: bool = False, di_spalle: bool = False) -> str:
    """Rigenera un solo fotogramma sbagliato: image 0 = personaggio, image 1 = un fotogramma giusto della stessa riga,
    oppure (manichino=True) la sagoma guida della posa che serve."""
    nome, fasi = ANIMAZIONI.get(animazione, ANIMAZIONI["fermo"])
    return " ".join(x for x in [
        f"Single game sprite frame, camera angle: {vista}.",
        f"The exact same character as in image 0 ({descr_en}), identical hairstyle and hair volume, drawn exactly from the same camera angle and in the same direction as the figure in image 1.",
        ("Image 1 is only a pose guide, a plain gray mannequin: copy exactly its pose, the same leg in front, the same bent knee, the same lifted foot, the same arms. "
         "Do not copy its look: no gray skin, no joints, no bald smooth head, no blank face: the head has the face, hair, beard and helmet or hat of image 0; the figure is the character of image 0, fully dressed. " + DUE_E_DUE) if manichino else "",
        UNA_SOLA_ARMA if manichino and animazione.endswith("_arma") else "",
        numero_dietro(descr_en) if di_spalle else "",
        VESTITI_SENZA_MARCHI + ".", COLORI_COME_RIF,
        (f"Show one full-body pose: {momento(animazione, indice, totale)}. The space around the feet is empty: no ball, no object, no motion lines." if manichino and momento(animazione, indice, totale)
         else f"Show one full-body pose: frame {indice + 1} of {totale} of a {nome} ({fasi})."),
        stile_testo(stile) + ".", palette_testo(palette), sfondo(chiave) + ".",
    ] if x)


# ---- sfondi ---------------------------------------------------------------------------------
def calcio_non_americano(testo_it: str, testo_en: str) -> str:
    """Il modello traduce "calcio" con "football", e poi disegna un campo da football americano: diventa "soccer"."""
    if "american" in testo_it.lower():
        return testo_en
    return re.sub(r"(?<!american )\bfootball(er)?\b", lambda m: "soccer player" if m.group(1) else "soccer", testo_en, flags=re.I)


_NOTTE_COLORE = re.compile(r"\b(?:blu|azzurr[oaie]|ner[oaie]|viola)\s+(?:di\s+)?notte\b|\b(?:camicia|vestaglia) da notte\b", re.I)
_INTERNI = re.compile(r"\b(stanza|camera|cameretta|biblioteca|locanda|taverna|cucina|laboratorio|officina|fucina|cantina|corridoio|spogliatoio|ufficio|salone|soggiorno|interno)\b", re.I)
_ESTERNI = re.compile(r"\b(stadio|campo|campetto|cielo|bosco|foresta|strada|via|vicolo|piazza|città|spiaggia|mare|montagn[ae]|prato|parco|deserto|tetti?|finestr[ae]|luna|stelle|fuori|esterno|accampamento|rovine)\b", re.I)


def ora_giusta(testo_it: str, testo_en: str) -> str:
    """Il modello di testo traduce "di sera" con "at sunset": se è chiesta la sera o la notte, il cielo deve essere scuro."""
    testo_it = _NOTTE_COLORE.sub(" ", testo_it)          # "mantello blu notte" è un colore, non un'ora
    if not re.search(r"\b(sera|serale|serata|notte|notturn[oaie])\b", testo_it, re.I) or re.search(r"\b(tramonto|crepuscolo|alba|imbrunire)\b", testo_it, re.I):
        return testo_en
    t = re.sub(r"\b(sunset|sundown|dusk|twilight|golden hour|evening)\b", "night", testo_en, flags=re.I)
    t = re.sub(r"\b(?:in|during) the night\b|\bat the night\b", "at night", t, flags=re.I)
    if _INTERNI.search(testo_it) and not _ESTERNI.search(testo_it):
        return t                                          # in una stanza il cielo non si vede
    return t.rstrip(" .") + CIELO_NOTTURNO if "night sky" not in t.lower() else t


CIELO_NOTTURNO = ", under a dark navy blue night sky"
_LUCI = re.compile(r",?\s*(?:\b(?:and|with)\s+)?(?:\b(?:brightly\s+)?(?:illuminated|lit(?: up)?|illuminating)\s+(?:by|with)\s+)?(?:\b(?:the|its|its own|bright|powerful|glowing|tall|large|towering|stadium|white)\s+)*"
                   r"\b(?:flood|spot)?-?lights?\b(?:\s+(?:illuminating|shining|glowing|towering|lighting)\b[^,.]*)?", re.I)


def scena_per_livello(scena_en: str, ruolo: str) -> str:
    """La scena raccontata a ogni livello senza ciò che spetta agli altri: il cielo notturno solo al lontano (negli altri diventa un riquadro
    blu nel fondo da togliere), i riflettori al livello medio (nel lontano diventano fasci di luce)."""
    if ruolo != "lontano":
        return scena_en.replace(CIELO_NOTTURNO, "")
    return re.sub(r"\s+([,.])", r"\1", _LUCI.sub("", scena_en)).strip(" ,") or scena_en


SISTEMA_TRADUZIONE_SCENA = (
    "You turn a description of a place, a game level background or a material written in Italian into a short English visual "
    "description for an image generator. Keep every concrete visual detail: place, time of day, weather, season, colors, materials, "
    "architecture, vegetation, mood. Do not add characters or people. Do not invent new details. "
    "Answer with the description only, one line, no quotes, no preface."
)
_ROSA_NELLA_SCENA = re.compile(r"\b(pink|magenta|fuchsia|purple|violet|rosa|fucsia|viola|lilla|ciclamino)\b", re.I)


# Che cosa disegnare in ogni piano lo decide il modello di testo (2-3 neuroni): senza, in primo piano finivano cespugli generici
SISTEMA_PIANI = {
    "medio": ("You plan the layers of a 2D game background. Given a place, name only the large structures that stand in the middle distance there, the ones that make the "
              "place recognizable, as a long continuous row seen from the front, in one short English phrase of at most 20 words. No sky, no mountains, no ground, no light beams, no people moving in the foreground. Answer with the phrase only."),
    "vicino": ("You plan the layers of a 2D game background. Given a place, name the ground surface that is found right there and one or two details that are part of the ground itself, painted on it or "
               "growing from it (such as painted lines, tufts of grass, small stones, fallen leaves in a forest), only if they truly belong there, in one short English phrase of at most 20 words, starting with 'a strip of'. No sky, no buildings, no shelters, no benches, no goals, no screens, "
               "no poles, no posts, no people, no vehicles, no signs, no text, no loose or dropped items, no clothes, no shoes, no litter. Answer with the phrase only."),
}


def chiave_sfondo(*testi: str) -> str:
    """Per gli sfondi il fondo da togliere è magenta (prati e alberi sono verdi), verde se la scena ha rosa o viola."""
    return "verde" if any(t and _ROSA_NELLA_SCENA.search(t) for t in testi) else "magenta"


_NESSUNO = "no characters, no people, no animals in the foreground, no text, no letters, no logos, no UI, no watermark, no frame"
RUOLI_LIVELLO = {
    "lontano": ("Only the sky and the far horizon: distant skyline, far mountains or far landscape, very small and low near the bottom, nothing close to the viewer; "
                "no stands, no buildings, no towers or large structures in the foreground or middle distance, because nearer layers will be drawn on top"),
    "lontano_medio": "Only far-middle elements such as distant hills, far buildings or far tree lines",
    "medio": "Only middle-distance elements such as buildings, stands, trees or hills, whatever fits the scene",
    "vicino": "a strip of ground along the bottom edge with a few low objects standing on it, such as tufts of grass, a low wall, a railing, rocks or bushes, whatever belongs there",
}


NOMI_LIVELLO_EN = {"lontano": "Far background", "lontano_medio": "Far-middle parallax", "medio": "Middle-ground parallax", "vicino": "Foreground parallax"}
STILI_SFONDO = {
    "cartoon": "2D game background art, clean bold dark outlines, flat cel shading with two tones, vibrant saturated colors, polished mobile game look",
    "semirealistico": "semi-realistic painted game background, detailed, soft natural lighting, crisp edges",
    "pixel": "pixel art game background, 16-bit SNES era style, crisp hard pixels, limited palette, no anti-aliasing",
    "anime": "anime style background art, clean lines, cel shading, luminous colors",
    "fumetto": "comic book style background, bold ink lines, flat colors, subtle halftone shading",
    "dipinto": "hand-painted storybook background, soft gouache textures, warm light",
    "chibi": "cute colorful 2D game background, simple rounded shapes, clean outlines, flat colors",
}


def stile_sfondo(stile: str | None) -> str:
    s = (stile or STILE_PREDEFINITO).strip()
    return STILI_SFONDO.get(s.lower(), s)


def ruoli_per_livelli(n: int) -> list[str]:
    return {1: ["lontano"], 2: ["lontano", "vicino"], 3: ["lontano", "medio", "vicino"], 4: ["lontano", "lontano_medio", "medio", "vicino"]}[n]


_PUBBLICO = re.compile(r"\b(pubblico|tifos[oi]|folla|affollat\w*|gremit\w*|spettator\w*|crowd\w*|spectators?|fans|packed|audience)\b", re.I)
_SENZA_PUBBLICO = re.compile(r"\b(vuot[oaie]|desert[oaie]|abbandonat\w*|empty|abandoned|(senza|nessuno?|no|without)\s+(il\s+|a\s+)?(pubblico|tifosi|folla|spettator\w*|crowd|spectators?|fans|audience))\b", re.I)


def pubblico_richiesto(descr_it: str) -> bool:
    """La descrizione di chi chiede vuole gli spalti pieni? Si guarda solo quella: il modello di testo a volte aggiunge o toglie la folla."""
    return bool(_PUBBLICO.search(descr_it)) and not _SENZA_PUBBLICO.search(descr_it)


FOLLA = ("with every seat taken by a dense cheering crowd: row upon row of many tiny simplified spectators sitting side by side, small round heads and bright shirts of many colors, "
         "no empty seats, no bare rows")


_RIFLETTORI = re.compile(r"\b(riflettor[ei]|floodlights?|stadium lights)\b", re.I)
RIFLETTORI_INTERI = "; every floodlight is complete, a tall pole topped by a large rectangular panel of round lamps, never a bare pole"


def prompt_livello(scena_en: str, ruolo: str, stile: str, palette: list[str] | None, chiave: str, con_stile_ref: bool, oggetti: str = "") -> str:
    if ruolo in ("medio", "lontano_medio"):
        nome = CHIAVI[chiave][0]
        alto = "half" if ruolo == "medio" else "third"
        cosa = oggetti or RUOLI_LIVELLO[ruolo]
        return " ".join(x for x in [
            f"Isolated cut-out asset on a flat solid {nome} chroma key background: the {NOMI_LIVELLO_EN[ruolo].lower()} layer of a 2D side-scrolling game.",
            f"The asset is only this: {cosa}. Seen straight from the front, big and tall, standing on the bottom edge of the image, filling the lower {alto} of the image height "
            "across its whole width. It is one long straight row that runs past the left and right edges of the image and is cropped by them, equally tall everywhere: "
            "not a single building in the center, not a bird's-eye or stadium-bowl view, no gaps at the sides.",
            "Lamps may be lit but cast no visible light beams, no rays, no glow, no haze, no smoke: every outline is sharp and solid.",
            f"Everything above it is plain uniform {nome}: no sky, no mountains, no clouds, no gradient.",
            f"It belongs to this place and has its lighting: {scena_en}.",
            "In the art style of the last reference image." if con_stile_ref else "", stile_sfondo(stile) + ".", palette_testo(palette),
            "No text, no letters, no logos, no UI, no watermark, no frame."] if x)
    if ruolo == "vicino":
        # il fondo da scontornare viene prima di tutto e la scena è solo un contesto: altrimenti il modello ridisegna anche cielo e colline
        nome = CHIAVI[chiave][0]
        return " ".join(x for x in [
            f"Isolated cut-out asset on a flat solid {nome} chroma key background: the foreground strip of a 2D side-scrolling game.",
            f"The asset is only {oggetti or RUOLI_LIVELLO[ruolo]}, crossing the whole width along the bottom edge and continuing seamlessly to the left and to the right. The ground is flat and takes the bottom sixth of the image; any details on it are few, small and low, each one separate from the others with wide empty space between them, so that the view behind stays open.",
            f"The whole upper three quarters are plain uniform {nome}, and the same {nome} is visible directly behind and between the objects, right down to the ground.",
            f"The ground and the objects belong to this place and have its lighting, but the place itself is not drawn: {scena_en}.",
            "In the art style of the last reference image." if con_stile_ref else "", stile_sfondo(stile) + ".", palette_testo(palette),
            "Evenly lit ground: no pools of light, no spotlights, no vignette. Clean, well-kept ground: no poles, no posts, no litter, no shoes, no clothes, no bags, no dropped items, no vehicles, " + _NESSUNO + "."] if x)
    base = f"{NOMI_LIVELLO_EN[ruolo]} layer of a 2D side-scrolling game level: {scena_en}."
    if ruolo == "lontano":
        corpo = [RUOLI_LIVELLO[ruolo] + ", wide panoramic view filling the whole image, flat even lighting with no light beams, no rays, no lamps and no pools of light, continues seamlessly to the left and to the right."]
    else:
        nome = CHIAVI[chiave][0]
        corpo = [RUOLI_LIVELLO[ruolo] + ", standing on the bottom edge of the image and spread across its whole width, continuing seamlessly to the left and to the right.",
                 f"Everything above and between them is a flat solid {nome} chroma key background: no sky, no gradient, no clouds, nothing else in the {nome.split()[-1]} area.",
                 "Same art style, colors and lighting as image 0, which shows the far background of the same level."]
    return " ".join(x for x in [base, *corpo, "In the art style of the last reference image." if con_stile_ref else "",
                                stile_sfondo(stile) + ".", palette_testo(palette), _NESSUNO + "."] if x)


def prompt_tile(scena_en: str, vista: str, stile: str, palette: list[str] | None, con_stile_ref: bool) -> str:
    v = ("seen from directly above (top-down), like a floor or ground surface" if vista == "dall_alto"
         else "seen from the side as a cross-section of the ground, like the earth block of a 2D platform game")
    return " ".join(x for x in [
        f"Seamless tileable texture for a 2D game, {v}: {scena_en}.",
        "The pattern fills the entire square edge to edge with even lighting, no vignette, no single centered object, no border, no perspective.",
        "In the art style of image 0." if con_stile_ref else "", stile_sfondo(stile) + ".", palette_testo(palette), _NESSUNO + "."] if x)


def prompt_scena(scena_en: str, stile: str, palette: list[str] | None, con_stile_ref: bool) -> str:
    return " ".join(x for x in [
        f"Background illustration for a 2D game: {scena_en}.",
        "Empty scene ready for characters to be placed on top, clear readable composition, the ground area free of objects.",
        "In the art style of image 0." if con_stile_ref else "", stile_sfondo(stile) + ".", palette_testo(palette), _NESSUNO + "."] if x)


# ---- oggetti --------------------------------------------------------------------------------
STILI_OGGETTO = {   # stesse famiglie grafiche dei personaggi, senza parole che farebbero disegnare una persona
    "cartoon": "2D game item art, clean bold dark outlines, flat cel shading with two tones, vibrant saturated colors, polished mobile game look",
    "semirealistico": "semi-realistic game item art, sports video game style, detailed materials, soft studio lighting, crisp edges",
    "pixel": "pixel art game item sprite, 16-bit SNES era style, crisp hard pixels, limited palette, no anti-aliasing",
    "anime": "anime style game item, clean lineart, cel shading",
    "fumetto": "comic book style item, bold ink lines, flat colors, subtle halftone shading",
    "dipinto": "hand-painted storybook illustration style, soft gouache textures, warm light",
    "chibi": "cute chibi style game item, chunky rounded shapes, clean outlines, flat colors",
}
VISTE_OGGETTO = {
    "frontale": "seen straight from the front at eye level",
    "tre_quarti": "seen in three-quarter view, slightly from above, so that the front, one side and the top are visible",
    "laterale": "seen strictly from the side at eye level",
    "dall_alto": "seen from directly above, top-down view as in a game played from above",
}
SISTEMA_TRADUZIONE_OGGETTO = (
    "You turn the description of one single object written in Italian into a short English visual description for an image generator. "
    "Keep every concrete visual detail: what it is, shape, parts, materials, colors, patterns, condition. "
    "Mention wear, age, dirt or damage only if the Italian text does. "
    "In a soccer context 'pallone' is a soccer ball, 'porta' is a soccer goal with posts, crossbar and net, 'bandierina' is a corner flag, 'maglia' is a jersey, 'guanti' are goalkeeper gloves. "
    "Do not add people, characters, scenery or other objects. Do not invent new details. Answer with the description only, one line, no quotes, no preface."
)
_IT_EN_OGGETTI = {
    "pallone da calcio": "soccer ball", "pallone": "soccer ball", "porta da calcio": "soccer goal with posts, crossbar and net", "con la rete": "with net", "rete": "net",
    "bandierina del calcio d'angolo": "corner flag", "bandierina": "corner flag", "fischietto": "whistle", "coppa": "trophy cup", "trofeo": "trophy", "medaglia": "medal",
    "guanti da portiere": "goalkeeper gloves", "guanti": "gloves", "scarpe da calcio": "soccer boots", "scarpe": "shoes", "maglia": "jersey", "borraccia": "water bottle",
    "cono": "training cone", "cartellino": "referee card", "moneta": "coin", "forziere": "treasure chest", "panchina": "bench", "albero": "tree",
    "bianco": "white", "bianca": "white", "nero": "black", "nera": "black", "rosso": "red", "rossa": "red", "giallo": "yellow", "gialla": "yellow",
    "verde": "green", "azzurro": "light blue", "arancione": "orange", "oro": "gold", "dorata": "golden", "dorato": "golden", "di legno": "wooden", "e": "and",
}
_LARGHI = re.compile(r"\b(port[ae] da calcio|porta con|goal|panchin[ae]|bench|divano|tavolo|auto|macchina|camion|barca|nave|treno|ponte|transenna|recinto|staccionata|striscione|spada|fucile|tabellone)\b", re.I)
_ALTI = re.compile(r"\b(bandierin[ae]|bandiera|flag|lampion[ei]|riflettore|palo|alber[oi]|torre|lancia|bastone|scala|bottiglia|borraccia|candela)\b", re.I)


def formato_oggetto(formato: str, *testi: str) -> str:
    if formato != "auto":
        return formato
    t = " ".join(testi)
    if _LARGHI.search(t) or t.strip().lower() == "porta":
        return "largo"
    return "alto" if _ALTI.search(t) else "quadrato"


def ripiego_traduzione_oggetto(descr: str) -> str:
    out = descr.lower()
    for it, en in sorted(_IT_EN_OGGETTI.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"(?<!\w){re.escape(it)}(?!\w)", en, out)
    return out


_COSE_VERDI = re.compile(r"\b(alber[oi]|piant[ae]|erba|cactus|fogli[ae]|cespugli[oi]?|trees?|plants?|grass|leaf|leaves|bush(es)?)\b", re.I)
_ROVINATO = re.compile(r"\b(vecchi[oae]?|rovinat\w*|usat[oaie]|usurat\w*|consumat\w*|graffi\w*|rott[oaie]|antic\w*|arrugginit\w*|sporc\w*|old|worn|scratch\w*|damaged|broken|rusty|dirty|weathered)\b", re.I)


def chiave_oggetto(*testi: str) -> str:
    return "magenta" if any(t and _COSE_VERDI.search(t) for t in testi) else scegli_chiave(*testi)


_USURA_EN = (r"(?:(?:slightly|a bit|a little|somewhat|lightly|very|well|heavily)[ -])?(?:worn(?:[ -]out)?|weathered|scuffed|scratched|aged|old|used|dirty|rusty|damaged|battered|faded)")


def togli_usura(descr_it: str, descr_en: str) -> str:
    """Il modello di testo a volte aggiunge "slightly worn and weathered" a un oggetto che nessuno ha chiesto rovinato."""
    if _ROVINATO.search(descr_it):
        return descr_en
    t = re.sub(rf"(?:,\s*(?:and\s+)?|\s+(?:and|but|with an?|looking|appearing)\s+){_USURA_EN}(?:\s*(?:,|and|,\s*and)\s*{_USURA_EN})*(?:\s+(?:look|appearance|surface|finish|condition))?(?=\s*(?:[,.;]|$))", "", descr_en, flags=re.I)
    return t.strip(" ,;") if len(t.strip(" ,;.")) >= 4 else descr_en


def dettagli_oggetto(descr_it: str, descr_en: str) -> str:
    """Precisazioni che il modello da solo sbaglia: il disegno del pallone classico e i graffi non richiesti."""
    d = descr_en.lower()
    out = []
    if "soccer ball" in d and "black" in d and "white" in d:
        out.append("The ball has the classic 32-panel pattern and is mostly white: a few small black pentagons, each one completely surrounded by white hexagons; two black panels never touch each other.")
    if not _ROVINATO.search(descr_it):
        out.append("Brand-new condition: clean smooth surface with no scratches, no scuffs, no dirt.")
    return " ".join(out)


def stile_oggetto(stile: str | None) -> str:
    s = (stile or STILE_PREDEFINITO).strip()
    return STILI_OGGETTO.get(s.lower(), s)


def prompt_oggetto(descr_en: str, vista: str, stile: str, palette: list[str] | None, chiave: str, con_stile_ref: bool, ruota: bool = False, dettagli: str = "") -> str:
    nome = CHIAVI[chiave][0]
    return " ".join(x for x in [
        f"One single isolated object for a video game: {descr_en}, {VISTE_OGGETTO[vista]}.",
        f"The complete object is visible, centered and large, with a margin of empty background on all four sides, nothing cropped. It stands alone on a flat solid {nome} chroma key background: "
        f"the exact same {nome} fills everything around it and shows through every hole, gap and net opening.",
        dettagli,
        "The object is plain and unbranded: no logos, no brand names, no writing.",
        "Its surface does not reflect the background color, and there is nothing underneath it.",
        "It is perfectly round and lit evenly from the front, with the same soft shading all around." if ruota else "",
        "Image 0 only shows the art style to use: copy its line work, shading and color treatment, not its subject." if con_stile_ref else "",
        stile_oggetto(stile) + ".", palette_testo(palette),
        f"The object itself contains no {nome.split()[-1]}. No people, no hands, no ground, no grass, no shadow, no glow, no other objects, no text, no watermark, no frame."] if x)


def prompt_simbolo(descr_en: str, stile: str, palette: list[str] | None, chiave: str, con_stile_ref: bool) -> str:
    """Simbolo di un logo: forme grosse e semplici, che si leggano anche a 32 pixel. Le scritte le aggiunge il servizio."""
    nome = CHIAVI[chiave][0]
    return " ".join(x for x in [
        f"One single bold logo symbol, a mascot emblem: {descr_en}.",
        "Iconic simplified design made of a few big clear shapes, strong readable silhouette, thick even outline, only three or four flat colors, compact and balanced, readable even when tiny.",
        "Image 0 only shows the art style to use: copy its line work and color treatment, not its subject." if con_stile_ref else "",
        f"The complete symbol is visible, centered and large, with a margin of empty background on all four sides, nothing cropped, alone on a flat solid {nome} chroma key background, "
        f"the exact same {nome} everywhere around it.",
        stile_oggetto(stile).replace("game item", "game logo") + ".", palette_testo(palette),
        f"The symbol itself contains no {nome.split()[-1]}. Pure picture with no letters, no words, no numbers, no text, no badge, no shield, no ribbon, no frame, no shadow, no glow, no watermark."] if x)


# ---- illustrazioni ----------------------------------------------------------------------------
SISTEMA_TRADUZIONE_ILLUSTRAZIONE = (
    "You turn a scene description written in Italian into a short English visual description for an illustration. "
    "Start with the main subject: age, sex, species or role; the framing and the light come last. "
    "Keep every concrete visual detail: who is there and how many, what each one is doing, looks, clothes and colors, place, time of day, weather, light, mood. "
    "In a soccer context 'pallone' is a soccer ball, 'porta' is a soccer goal, 'maglia' is a jersey, 'curva' is the stand full of fans. "
    "Leave out any title, caption or words to be written in the picture. Do not invent new characters or details. Answer with the description only, one line, no quotes, no preface."
)
STILI_ILLUSTRAZIONE = {
    "cartoon": "polished 2D cartoon game illustration, clean bold dark outlines, cel shading, vibrant saturated colors, dynamic lighting",
    "semirealistico": "semi-realistic digital painting, detailed, cinematic lighting, crisp focus on the subject",
    "pixel": "pixel art illustration, 16-bit SNES era style, crisp hard pixels, limited palette, no anti-aliasing",
    "anime": "anime key visual, clean line art, cel shading, luminous colors, dramatic light",
    "fumetto": "comic book cover art, bold ink lines, flat colors, subtle halftone shading, strong contrast",
    "dipinto": "hand-painted fantasy book illustration, rich gouache textures, warm light, paint covering the whole sheet up to every edge and corner",
    "chibi": "cute chibi illustration, big heads, simple rounded shapes, clean outlines, bright flat colors",
}
_INQUADRATURE = {
    "auto": "", "ravvicinata": "Close-up shot: the main subject fills most of the picture, seen from the chest up.",
    "media": "Medium shot: the main subject is large and seen in full, the place is recognizable around it.",
    "ampia": "Wide establishing shot: the place dominates; whoever is described above is small but clearly readable, and nobody else appears.",
}


_STADIO = re.compile(r"\b(stadium|soccer|football|pitch|arena|stands?)\b", re.I)


def stile_illustrazione(stile: str | None) -> str:
    s = (stile or STILE_PREDEFINITO).strip()
    return STILI_ILLUSTRAZIONE.get(s.lower(), s)


def prompt_illustrazione(descr_en: str, stile: str, palette: list[str] | None, inquadratura: str, soggetti: int, con_stile_ref: bool, zona_titolo: str | None, misura: tuple[int, int],
                         vuota: bool = False, adulto: bool = False) -> str:
    """La scena completa. `vuota`: nessuna persona richiesta; `adulto`: il viso non deve diventare quello di un bambino. Lo spazio per il titolo si chiede come cielo o sfondo tranquillo: la parola "title" farebbe scrivere delle lettere."""
    ordine = ("first", "second", "third")
    chi = " ".join(f"Image {i} shows the {ordine[i]} character: draw this same character in the scene, with the same face, hair, body, clothes and colors, and the same shirt number if there is one, in a new pose that fits the action." for i in range(soggetti))
    spazio = {"auto": "upper", "alto": "upper", "basso": "lower"}.get(zona_titolo or "")
    forma = "wide horizontal" if misura[0] > misura[1] * 1.1 else "tall vertical" if misura[1] > misura[0] * 1.1 else "square"
    return " ".join(x for x in [
        f"Full {forma} illustration: {descr_en.rstrip(' .')}.", chi,
        "Each character appears only once; the plain gray behind the characters in the reference images is not part of the scene." if soggetti else "",
        "Wide establishing shot of the place alone." if vuota and inquadratura == "ampia" else _INQUADRATURE[inquadratura],
        "The place is deserted and uninhabited: only landscape, plants and objects, not a single human figure or silhouette." if vuota else "",
        "The subject is a grown adult with a mature adult face and adult body proportions, never childlike." if adulto else "",
        "One clear focal point, strong silhouettes, depth with foreground, middle ground and background; the picture fills the whole canvas edge to edge.",
        f"The {spazio} third of the picture is calm and uncluttered, only soft plain {'sky or background' if spazio == 'upper' else 'ground'}. "
        + ("The camera is far enough back that every head and every raised hand stays below that empty upper band." if spazio == "upper" else "No body and no face reaches into it.") if spazio else "",
        f"Use the art style of image {soggetti} only for line work and coloring, not its subject." if con_stile_ref else "",
        stile_illustrazione(stile) + ".", palette_testo(palette),
        "" if vuota else "Correct anatomy: every person has two arms, two legs and five fingers on each hand.",
        "All advertising boards, banners and screens around the pitch are blank bands of one solid color, with nothing written or drawn on them." if _STADIO.search(descr_en) else "",
        f"Pure picture with no text, no letters, {'' if soggetti else 'no numbers, '}no title, no logo, no signature, no watermark, no border, no frame, no black bars, no panels."] if x)


# ---- creature a quattro zampe -----------------------------------------------------------------
SISTEMA_TRADUZIONE_CREATURA = (
    "You turn an animal or creature description written in Italian into a short English visual description for an image generator. "
    "Start with the animal and its breed or kind. Keep EVERY concrete visual detail: size and build, fur or skin color, markings and where they are, ears, tail, eyes, collar or harness. "
    "Do not invent new details, no action, no place. Answer with the description only, one line, no quotes, no preface."
)
_IT_EN_CREATURE = {
    "drago": "dragon", "grifone": "griffin", "cavallo alato": "winged horse", "ali": "wings", "corna": "horns", "arancioni": "orange", "squame": "scales",
    "cane": "dog", "cagnolino": "small dog", "cucciolo": "puppy", "pastore tedesco": "german shepherd dog", "bassotto": "dachshund dog", "lupo": "wolf", "gatto": "cat", "cavallo": "horse",
    "volpe": "fox", "leone": "lion", "tigre": "tiger", "orso": "bear", "pelo": "fur", "corto": "short", "lungo": "long", "marrone": "brown", "nero": "black", "nera": "black",
    "bianco": "white", "bianca": "white", "bianche": "white", "bianchi": "white", "grigio": "gray", "grigia": "gray", "rosso": "red", "rossa": "red", "blu": "blue", "giallo": "yellow",
    "collare": "collar", "macchie": "patches", "orecchie": "ears", "coda": "tail", "zampe": "paws", "muso": "muzzle", "occhi": "eyes", "grande": "large", "piccolo": "small", "con": "with", "e": "and",
}


def ripiego_traduzione_creatura(descr: str) -> str:
    out = descr.lower()
    for it, en in sorted(_IT_EN_CREATURE.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"\b{re.escape(it)}\b", en, out)
    return out


QUATTRO_ZAMPE = "The animal is a real four-legged animal walking on all fours, with exactly four legs, one head and one tail; it is not a person and wears no clothes"
IN_VOLO = ("The creature is airborne high in the sky with nothing beneath it: exactly four legs, one head, one tail and two wings, every foot hangs free in the air with relaxed toes, "
           "no ground, no floor, no cast shadow, never standing")
_VISTE_CREATURA = {
    "sinistra": "strict side profile facing the LEFT edge of the image: nose pointing left, tail on the right, only one eye visible",
    "fronte": "front view: the animal comes straight toward the viewer, face and chest squarely facing the camera, symmetrical, body hidden behind the chest",
    "retro": "rear view: the animal goes straight away from the viewer, only its rump, tail, hind legs and the back of its head visible, face not visible",
}
_ANDATURE = {
    "fermo": "standing still on four straight legs",
    "camminata": "calm walk, each paw lifted in turn",
    "trotto": "lively trot, one front paw and the opposite hind paw lifted together",
    "volo": "flying: wings beating up and down, front legs tucked under the chest, hind legs trailing behind, no paw touches any ground",
    "galoppo": "full-speed gallop: body gathered with all four paws tucked under the belly, push from the hind legs, body fully stretched in the air, landing on the front legs",
}


def _stile_creatura(stile: str | None) -> str:
    return stile_oggetto(stile).replace("game item art", "game creature art")


def _sfondo_creatura(chiave: str) -> str:
    return sfondo(chiave).replace("the character itself", "the animal itself")


def prompt_creatura_riferimento(descr_en: str, stile: str, palette: list[str] | None, chiave: str, con_stile_ref: bool, ali: bool = False, squame: bool = False) -> str:
    return " ".join(x for x in [
        "Use only the art style of image 0, not its subject." if con_stile_ref else "",
        f"Full body game sprite of one animal: {descr_en}.", QUATTRO_ZAMPE + ".",
        f"Camera angle: {_VISTE_CREATURA['sinistra']}. It stands still on four straight legs, mouth closed, the four legs separated with clear gaps between them, the belly clearly visible above the ground, "
        "the whole animal from nose to tail tip inside the image with a wide empty margin.",
        "The back is a bare smooth line from neck to tail with nothing attached to it, like a big ground-walking reptile or a plain horse; the tail is held low behind the body." if ali else "",
        "Smooth clean scales drawn with simple edges, clawed feet." if squame else "Short clean fur drawn with smooth simple edges, no loose hairs.",
        _stile_creatura(stile) + ".", palette_testo(palette) + "." if palette else "", _sfondo_creatura(chiave) + ".",
    ] if x)


def prompt_creatura_pose(descr_en: str, stile: str, palette: list[str] | None, vista: str, passo: str, quante: int, chiave: str, con_stile_ref: bool, bozza: bool = False, ali: bool = False, squame: bool = False) -> str:
    """image 0 = le sagome guida, nella stessa disposizione del foglio; image 1 = l'animale; image 2 = lo stile.
    La guida va per prima: il modello parte dalla prima immagine, e se è l'animale fermo ne ricopia le zampe."""
    dove = {1: "", 2: " side by side", 4: " in a 2 by 2 grid"}[quante]
    piedi = "real clawed feet with toes" if squame else "real paws with toes"
    pelle = "scales" if squame else "fur"
    volo = passo == "volo"
    if bozza:
        inizio = [
            f"Image 0 is a rough draft of {'one pose' if quante == 1 else f'{quante} poses'} of the same animal{dove}, with crudely sketched legs. Redraw it as clean finished final art ({descr_en}): "
            "same place, same size and exactly the same pose, each of the four legs stays exactly where the draft has it, with the same bend.",
            f"Only improve the drawing of the legs{' and wings' if ali else ''}: natural muscular thighs and shoulders that blend smoothly into the body, slim lower legs, {piedi} instead of round stumps, no seams, no gaps. "
            f"Head, face, ears, tail and markings stay as in the draft{'' if volo else f"; image 1 shows how the finished {'feet' if squame else 'paws'} and {pelle} look"}.",
            "Colors exactly as in the draft, equally bright and saturated, in every drawing; flat clean game art, not realistic, not glossy." if volo else "",
            "The wings are part of the animal: keep both wings of the draft, same size, same angle, same color, joined to the back at the shoulder, with a strong arm bone and a finely drawn surface. Exactly two wings: where the draft has them pointing down, both point down and partly hide the legs, with no other wing above the back."
            + ("" if volo else " Image 1 shows the animal before it got its wings.") if ali else "",
        ]
    else:
        inizio = [
            f"Image 0 shows {'one plain silhouette' if quante == 1 else f'{quante} plain silhouettes'} of a four-legged animal{dove}; they are only a pose guide. "
            f"Repaint {'the silhouette' if quante == 1 else 'every silhouette'} as the finished animal of image 1 ({descr_en}), in the same place, at the same size and in exactly the same pose, each leg exactly where the silhouette has it.",
            "Take the look from image 1: fur colors, markings, shape of head, ears and tail, collar. Do not take its pose: image 1 stands still, the drawings are in motion. "
            "Every figure has fur, paws with toes and natural smooth anatomy, never tubes or round joints.",
        ]
    return " ".join(x for x in [
        *inizio,
        f"Use the art style of image {1 if volo else 2}." if con_stile_ref else "",
        f"Camera angle in every drawing: {_VISTE_CREATURA[vista]}.",
        "Wide empty space between the drawings, no lines between them." if quante > 1 else "",
        (IN_VOLO if volo else QUATTRO_ZAMPE) + ".", f"Motion: {_ANDATURE[passo]}.",
        "The two legs on the far side of the body are the same color, only slightly darker." if vista == "sinistra" else "",
        _stile_creatura(stile) + ".", palette_testo(palette) + "." if palette else "", _sfondo_creatura(chiave) + ".",
    ] if x)
