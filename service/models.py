"""Tipi di ingresso e uscita dei tool (usati da MCP, REST e CLI: un solo contratto)."""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Animazione = Literal["fermo", "camminata", "corsa", "salto", "attacco", "magia", "colpito", "sconfitta", "tiro", "esultanza"]

from .ali import ha_ali


class RichiestaPersonaggio(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=1500, description="Descrizione libera del personaggio (italiano o inglese)")
    stile: str = Field("cartoon", description="Preset (cartoon, semirealistico, pixel, anime, fumetto, dipinto, chibi) o testo libero")
    angolazioni: Literal[1, 2, 4, 8] = Field(4, description="Direzioni nel foglio: 1 fronte, 2 fronte/retro, 4 fronte/sinistra/destra/retro, 8 anche le diagonali")
    fotogrammi: int = Field(4, ge=1, le=8, description="Fotogrammi per ogni angolazione")
    animazione: Animazione = Field("camminata", description="Animazione del foglio")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali da rispettare, es. ['#141414','#f4f4f4']")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1, description="Stesso seed + stessi parametri = stessa famiglia grafica")
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile: percorso, URL https o data URL")
    cella: int = Field(128, ge=32, le=512, description="Lato in pixel di ogni cella del foglio sprite")
    personaggio: Optional[str] = Field(None, description="Un personaggio già generato (il suo file `riferimento`), per un'altra animazione della stessa persona: percorso, URL https o data URL. Non si ridisegna, quindi costa meno")
    qualita: Literal["normale", "alta"] = Field("normale", description="alta: nelle azioni guidate (attacco, magia, colpito, sconfitta, tiro, esultanza) ogni posa si disegna da sola, più grande e precisa; costa circa 110 neuroni a fotogramma")
    solo_vista: Optional[Literal["lato", "fronte"]] = Field(None, description="Solo sinistra e destra (giochi visti di lato) o solo fronte: vale al posto di `angolazioni` e costa meno")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        if v:
            for c in v:
                if not (isinstance(c, str) and len(c) == 7 and c.startswith("#")):
                    raise ValueError(f"colore non valido: {c} (usa #rrggbb)")
        return v


class FileAsset(BaseModel):
    percorso: str
    url: Optional[str] = None
    larghezza: int
    altezza: int
    byte: int
    tipo: str = "image/png"
    dati_base64: Optional[str] = Field(None, description="Contenuto del file in base64: il servizio online non conserva i file, chi chiama li salva")


class RisultatoPersonaggio(BaseModel):
    ok: bool = True
    id: str
    sprite_sheet: FileAsset
    json_dati: FileAsset
    anteprima: FileAsset
    anteprima_gif: FileAsset
    riferimento: FileAsset
    ritratto: FileAsset
    metadati: dict
    quota: dict


TipoSfondo = Literal["parallasse", "tile", "scena"]


class RichiestaSfondo(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=1500, description="Descrizione libera della scena o del materiale (italiano o inglese)")
    tipo: TipoSfondo = Field("parallasse", description="parallasse: livelli che scorrono a velocità diverse e si ripetono in orizzontale; "
                                                      "tile: texture quadrata ripetibile senza giunture; scena: un'unica immagine di sfondo")
    livelli: int = Field(3, ge=1, le=4, description="Solo parallasse: numero di livelli, dal più lontano (opaco) al più vicino (trasparente)")
    vista: Literal["laterale", "dall_alto"] = Field("laterale", description="Solo tile: laterale (terreno visto di lato, per piattaforme) o dall_alto (pavimento visto dall'alto)")
    larghezza: int = Field(1024, ge=512, le=1536, description="Larghezza generata in pixel; per parallasse e tile il file finale è un po' più stretto perché i bordi vengono fusi per la ripetizione")
    altezza: int = Field(512, ge=256, le=1024, description="Altezza in pixel (parallasse e scena)")
    lato: int = Field(512, ge=128, le=1024, description="Solo tile: lato della texture finale")
    stile: str = Field("cartoon", description="Stesso preset dei personaggi, per una grafica coerente")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali da rispettare")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile (es. il riferimento di un personaggio): percorso, URL https o data URL")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        return RichiestaPersonaggio._hex(v)


class RisultatoSfondo(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="livello_0 … (dal più lontano), oppure texture / scena, più anteprima, anteprima_gif e json")
    metadati: dict
    quota: dict


class RichiestaOggetto(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=1000, description="Un solo oggetto, in italiano o inglese, es. 'pallone da calcio bianco e nero' o 'porta da calcio con la rete'")
    vista: Literal["frontale", "tre_quarti", "laterale", "dall_alto"] = Field("frontale", description="Da dove si guarda l'oggetto")
    formato: Literal["auto", "quadrato", "largo", "alto"] = Field("auto", description="Proporzioni dell'immagine generata; auto le ricava dalle parole (porta → largo, bandierina → alto). Largo e alto costano il doppio del quadrato")
    varianti: int = Field(1, ge=1, le=4, description="Quante versioni diverse dello stesso oggetto")
    rotazione: Literal[1, 8, 12, 16] = Field(1, description="Fotogrammi di un giro completo per oggetti che rotolano (pallone, moneta, ruota); 1 = fermo. Non costa neuroni")
    lato: int = Field(256, ge=32, le=512, description="Lato più lungo dello sprite finale in pixel")
    stile: str = Field("cartoon", description="Stesso preset dei personaggi e degli sfondi, per una grafica coerente")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali da rispettare")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile (es. il riferimento di un personaggio): percorso, URL https o data URL")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        return RichiestaPersonaggio._hex(v)


class RisultatoOggetto(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="oggetto (ritagliato, massima risoluzione), sprite (alla misura chiesta), foglio (se ruota), poi _2, _3… per le varianti, anteprima, anteprima_gif, json")
    metadati: dict
    quota: dict


class RichiestaCreatura(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=1000, description="Un animale a quattro zampe, in italiano o inglese, es. 'cane marrone con muso bianco e collare rosso'")
    animazione: Literal["fermo", "camminata", "corsa", "volo"] = Field("corsa", description="fermo (respira), camminata, corsa (galoppo di profilo, trotto di fronte e di spalle) o volo (solo creature con le ali)")
    ali: Optional[bool] = Field(None, description="Creatura con le ali (drago, grifone, cavallo alato). Se manca si capisce dalla descrizione")
    colore_ali: Optional[str] = Field(None, description="Colore delle ali, esadecimale; se manca si prende dalla descrizione ('ali arancioni') o dal colore del corpo")
    angolazioni: Literal[2, 4] = Field(2, description="2 sinistra/destra (il più economico, per giochi visti di lato), 4 fronte/sinistra/destra/retro (non per le creature con le ali)")
    fotogrammi: Literal[4, 8] = Field(4, description="Fotogrammi per ogni angolazione; 8 è più fluido e costa di più")
    stile: str = Field("cartoon", description="Stesso preset dei personaggi e degli sfondi, per una grafica coerente")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali da rispettare")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile (es. il riferimento di un personaggio): percorso, URL https o data URL")
    cella: int = Field(256, ge=32, le=512, description="Lato in pixel di ogni cella del foglio sprite")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        return RichiestaPersonaggio._hex(v)

    @field_validator("colore_ali")
    @classmethod
    def _hex_ali(cls, v):
        return _esadecimale(v) if v else None

    @model_validator(mode="after")
    def _coerente(self):
        if self.ali is None:
            self.ali = self.animazione == "volo" or ha_ali(self.descrizione)
        if self.animazione == "volo" and not self.ali:
            raise ValueError("per volare servono le ali: togli ali=false o scegli un'altra animazione")
        if self.ali and self.angolazioni == 4:
            raise ValueError("le creature con le ali per ora si disegnano solo di lato: usa angolazioni=2")
        return self


class RisultatoCreatura(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="sprite_sheet, riferimento, anteprima, anteprima_gif, json")
    metadati: dict
    quota: dict


def _esadecimale(c: str) -> str:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        raise ValueError(f"colore non valido: {c} (usa #rrggbb)")
    return c.lower()


class RichiestaLogo(BaseModel):
    nome: str = Field(..., min_length=1, max_length=40, description="Il nome da scrivere, lettera per lettera, es. 'Leoni FC'")
    simbolo: Optional[str] = Field(None, min_length=3, max_length=500, description="Cosa disegnare come simbolo, es. 'testa di leone dorata'. Senza simbolo il logo è di sola scritta e non costa neuroni")
    immagine_simbolo: Optional[str] = Field(None, description="Un simbolo già pronto (es. un animale generato prima): percorso, URL https o data URL. Non costa neuroni")
    motto: Optional[str] = Field(None, max_length=48, description="Riga piccola sotto al nome")
    contesto: Optional[str] = Field(None, max_length=200, description="A cosa serve, es. 'squadra di calcio' o 'gioco fantasy': guida carattere e disposizione")
    disposizione: Literal["auto", "verticale", "orizzontale", "stemma", "scritta"] = Field("auto", description="Simbolo sopra, simbolo a sinistra, stemma con nastro, sola scritta")
    forma: Literal["scudo", "cerchio"] = Field("scudo", description="Forma dello stemma")
    carattere: Literal["auto", "gioioso", "sportivo", "arcade", "moderno", "fantasy", "pixel", "morbido", "elegante"] = Field("auto", description="Aspetto delle lettere")
    effetto: Literal["auto", "rilievo", "piatto"] = Field("auto", description="Lettere da videogioco con contorno e spessore, oppure piatte")
    stile: str = Field("cartoon", description="Stile del simbolo: stesso preset di personaggi e oggetti")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali: il primo è il principale, il secondo l'accento")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile: percorso, URL https o data URL")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        return RichiestaPersonaggio._hex(v)

    @field_validator("nome", "motto")
    @classmethod
    def _pulito(cls, v):
        if v is None:
            return None
        v = " ".join(v.split())
        if not v:
            raise ValueError("il testo è vuoto")
        return v


class RisultatoLogo(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="logo, logo_bianco, logo_nero (PNG e _svg), logo_su_scuro se piatto, simbolo, icona (1024) e icona_512/192/32, anteprima, json")
    metadati: dict
    quota: dict


class RichiestaIllustrazione(BaseModel):
    descrizione: Optional[str] = Field(None, min_length=3, max_length=1500, description="La scena: chi c'è, cosa fa, dove, che luce, es. 'un calciatore esulta sotto la curva di notte, coriandoli in aria'")
    soggetti: Optional[list[str]] = Field(None, max_length=3, description="Fino a tre personaggi o animali già generati, da ritrovare uguali nella scena: percorso, URL https o data URL del loro riferimento")
    immagine: Optional[str] = Field(None, description="Un'illustrazione già fatta a cui mettere solo il titolo: percorso, URL https o data URL. Non costa neuroni")
    titolo: Optional[str] = Field(None, max_length=48, description="Titolo scritto sull'immagine, lettera per lettera")
    sottotitolo: Optional[str] = Field(None, max_length=60, description="Riga piccola sotto al titolo")
    posizione_titolo: Literal["auto", "alto", "centro", "basso"] = Field("auto", description="auto: la fascia con meno disegno")
    formato: Literal["orizzontale", "verticale", "quadrato", "copertina", "panoramica"] = Field("orizzontale", description="1344x768, 768x1344, 1024x1024, 832x1248, 1536x640: tutti allo stesso costo")
    inquadratura: Literal["auto", "ravvicinata", "media", "ampia"] = Field("auto", description="Quanto è vicino il soggetto")
    varianti: int = Field(1, ge=1, le=4, description="Quante versioni diverse della stessa scena")
    carattere: Literal["auto", "gioioso", "sportivo", "arcade", "moderno", "fantasy", "pixel", "morbido", "elegante"] = Field("auto", description="Aspetto delle lettere")
    effetto: Literal["auto", "rilievo", "piatto"] = Field("auto", description="Lettere da videogioco con contorno e spessore, oppure bianche e piatte")
    stile: str = Field("cartoon", description="Stesso preset di personaggi e sfondi")
    palette: Optional[list[str]] = Field(None, description="Colori esadecimali; il primo è anche quello del titolo")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 100)
    riferimento_stile: Optional[str] = Field(None, description="Immagine di stile: percorso, URL https o data URL")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v):
        return RichiestaPersonaggio._hex(v)

    @field_validator("titolo", "sottotitolo")
    @classmethod
    def _pulito(cls, v):
        return " ".join(v.split()) or None if v else None

    @model_validator(mode="after")
    def _coerente(self):
        if not self.descrizione and not self.immagine:
            raise ValueError("serve una descrizione della scena, oppure un'immagine già fatta")
        if self.immagine and not self.titolo:
            raise ValueError("con un'immagine già fatta serve un titolo da scrivere")
        if self.sottotitolo and not self.titolo:
            raise ValueError("il sottotitolo ha bisogno di un titolo")
        return self


class RisultatoIllustrazione(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="illustrazione (senza scritte), con_titolo (misura doppia), titolo e titolo_svg trasparenti, anteprima, json; le varianti hanno _2, _3, _4")
    metadati: dict
    quota: dict


class RichiestaRitratti(BaseModel):
    sesso: Literal["uomo", "donna"]
    eta: list[int] = Field([8, 18, 42, 72], min_length=1, max_length=4, description="Da una a quattro età, dalla più giovane: la stessa persona cresce e invecchia. Stesso costo")
    carnagione: Literal["molto_chiara", "chiara", "olivastra", "ambrata", "bruna", "scura", "molto_scura"] = "chiara"
    origine: Optional[Literal["africana", "asia_orientale", "asia_meridionale", "mediorientale", "mediterranea", "nordica", "latinoamericana"]] = Field(None,
        description="Lineamenti della persona. Se manca, li decide il disegno a partire da carnagione e capelli")
    capelli: Literal["neri", "castano_scuro", "castani", "castano_chiaro", "biondi", "rossi"] = Field("castani", description="Colore da giovane: con l'età diventano grigi e poi bianchi da soli")
    taglio: Literal["corti", "cortissimi", "mossi", "ricci", "afro", "lisci_lunghi", "mossi_lunghi", "raccolti", "caschetto"] = "corti"
    occhi: Literal["scuri", "nocciola", "verdi", "azzurri", "grigi"] = "scuri"
    viso: Literal["ovale", "tondo", "lungo", "quadrato", "triangolare"] = "ovale"
    naso: Literal["dritto", "piccolo", "largo", "aquilino"] = "dritto"
    segni: list[Literal["lentiggini", "fossetta", "neo", "sopracciglia_folte", "orecchie_a_sventola", "barba", "barba_corta", "baffi", "occhiali"]] = Field(default_factory=list, max_length=4,
        description="Particolari che restano uguali; barba, baffi e occhiali compaiono dai 25 anni")
    stile: Literal["fotografico", "semirealistico", "cartoon"] = "fotografico"
    lato: int = Field(256, ge=64, le=512, description="Lato di ogni ritratto in pixel")
    rifai: bool = Field(True, description="Se un'età è sbagliata, ridisegna una volta (raddoppia il costo). Falso: mai più di un disegno")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 200)

    @field_validator("eta")
    @classmethod
    def _eta(cls, v):
        if any(e < 1 or e > 95 for e in v):
            raise ValueError("le età vanno da 1 a 95")
        if sorted(set(v)) != v:
            raise ValueError("le età vanno in ordine crescente e senza ripetizioni")
        return v


class RisultatoRitratti(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="eta_N (PNG) e eta_N_webp per ogni età, foglio con tutte in fila, anteprima, json")
    metadati: dict
    quota: dict


class RichiestaKit(BaseModel):
    descrizione: str = Field(..., min_length=3, max_length=300, description="A cosa serve il kit, es. 'gioco di calcio allegro' o 'app gestionale blu'. Tema e colori si ricavano dalle parole riconosciute")
    stile: str = Field("cartoon", description="Stesso preset dei personaggi e degli sfondi: cartoon, semirealistico, pixel, anime, fumetto, dipinto, chibi")
    palette: Optional[list[str]] = Field(None, min_length=1, max_length=12, description="Colori #rrggbb da rispettare (ha la precedenza sulla descrizione)")
    modo: Literal["auto", "chiaro", "scuro"] = Field("auto", description="Superfici chiare o scure")
    icone: Optional[list[str]] = Field(None, max_length=60, description="Solo queste icone (nomi in italiano o inglese); vuoto = tutte")
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1, description="Piccola variazione ripetibile dell'accento; vuoto o 0 = nessuna variazione")

    @field_validator("palette")
    @classmethod
    def _colori(cls, v):
        return [_esadecimale(c) for c in v] if v else v


class RisultatoKit(BaseModel):
    ok: bool = True
    id: str
    file: dict[str, FileAsset] = Field(..., description="html, css, icone_sprite, anteprima, json")
    svg: dict[str, FileAsset] = Field(..., description="Un SVG per ogni componente e per ogni icona (icona_nome)")
    metadati: dict
    quota: dict


class RichiestaIcona(BaseModel):
    nome: str = Field(..., min_length=1, max_length=60, description="Nome in italiano o inglese, es. 'cuore', 'settings'")
    stile: str = Field("cartoon", description="Stesso preset del kit")
    colore: Optional[str] = Field(None, description="Riempimento #rrggbb")
    colore_linea: Optional[str] = Field(None, description="Contorno #rrggbb")
    lato: int = Field(64, ge=16, le=1024, description="Lato dell'SVG in pixel")

    @field_validator("colore", "colore_linea")
    @classmethod
    def _colore(cls, v):
        return _esadecimale(v) if v else v


class RisultatoIcona(BaseModel):
    ok: bool = True
    id: str
    svg: str = Field(..., description="Codice SVG pronto da incollare")
    file: dict[str, FileAsset]
    metadati: dict
    quota: dict
