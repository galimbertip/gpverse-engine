"""GPverse Graphics Service — server MCP.

Avvio (stdio, per Claude Code / Claude Desktop):
    python -m mcp_server.server
Configurazione (.mcp.json del progetto che usa il servizio):
    {"mcpServers": {"gpverse-graphics": {"command": "python", "args": ["-m", "mcp_server.server"],
                                          "cwd": "/percorso/gpverse-engine"}}}
Per un server remoto: python -m mcp_server.server --http --porta 8765  (Streamable HTTP su /mcp)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.utilities.types import Image as ImmagineMCP  # noqa: E402

from service import NOME, NOVITA, VERSIONE  # noqa: E402
from service.character import generate_character as _genera_personaggio, stima_neuroni  # noqa: E402
from service.background import generate_background as _genera_sfondo  # noqa: E402
from service.creature import generate_creature as _genera_creatura  # noqa: E402
from service.icone import ICONE  # noqa: E402
from service.illustrazioni import generate_illustration as _genera_illustrazione  # noqa: E402
from service.logo import generate_logo as _genera_logo  # noqa: E402
from service.oggetti import generate_object as _genera_oggetto  # noqa: E402
from service.ritratti import generate_portraits as _genera_ritratti  # noqa: E402
from service.models import RichiestaRitratti, RichiestaCreatura, RichiestaIcona, RichiestaIllustrazione, RichiestaKit, RichiestaLogo, RichiestaOggetto, RichiestaPersonaggio, RichiestaSfondo  # noqa: E402
from service.quota import REGISTRO, PianoNonGratuito, QuotaEsaurita  # noqa: E402
from service.ui_kit import generate_icon as _genera_icona, generate_ui_kit as _genera_kit  # noqa: E402

mcp = MCPServer(
    name="gpverse-graphics",
    title=NOME,
    version=VERSIONE,
    instructions=(
        "Servizio grafico GPverse. Quando un progetto ha bisogno di grafica (personaggi, sprite, sfondi, oggetti, UI), "
        "chiedila a questi tool invece di disegnarla con forme geometriche nel codice. Ogni tool restituisce metadati JSON, "
        "il foglio sprite e l'anteprima come immagini, e il link allo ZIP completo. Salva subito i file nel progetto: "
        "il servizio online non li conserva. Usa solo la quota gratuita e si ferma quando finisce."
    ),
)


@mcp.tool(description=(
    "Genera un personaggio per un gioco da una descrizione libera (italiano o inglese) con un modello di immagini vero "
    "(niente figure geometriche). Restituisce il foglio sprite PNG (righe = angolazioni, colonne = fotogrammi), il JSON "
    "con celle/ancora/fps, il riferimento a figura intera, un ritratto, l'anteprima PNG e GIF. Stesso stile+palette+seed = "
    "stessa famiglia grafica. Usa neuroni della quota gratuita giornaliera (costo stimato dal tool quota_status)."
))
def generate_character(
    descrizione: str,
    stile: str = "cartoon",
    angolazioni: int = 4,
    fotogrammi: int = 4,
    animazione: str = "camminata",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
    cella: int = 128,
    personaggio: str | None = None,
    solo_vista: str | None = None,
    qualita: str = "normale",
) -> list:
    """descrizione: es. 'calciatore alto e magro, pelle olivastra, capelli ricci neri, barba, maglia a strisce bianconere numero 10'.
    stile: cartoon | semirealistico | pixel | anime | fumetto | dipinto | chibi | testo libero.
    angolazioni: 1, 2, 4 o 8. fotogrammi: 1-8. animazione: fermo | camminata | corsa | salto | attacco | magia | colpito | sconfitta | tiro | esultanza.
    palette: colori #rrggbb. seed: per riprodurre. riferimento_stile: immagine di stile (percorso, URL, data URL). cella: lato in px.
    personaggio: il file `riferimento` di un personaggio già generato, per dargli un'altra animazione restando la stessa persona (costa meno).
    solo_vista: lato | fronte, al posto di angolazioni, quando serve una sola vista (tiro: lato; esultanza: fronte).
    qualita: normale | alta. alta disegna una posa per volta nelle azioni guidate (combattimento e tiro di lato): più precisa, circa 110 neuroni a fotogramma.
    Se `animazione.da_rivedere` non è vuoto, quei fotogrammi sono copie o disegni incerti: conviene rifare con un altro seed."""
    try:
        req = RichiestaPersonaggio(qualita=qualita, personaggio=personaggio, solo_vista=solo_vista, descrizione=descrizione, stile=stile, angolazioni=angolazioni, fotogrammi=fotogrammi, animazione=animazione,
                                   palette=palette, seed=seed, riferimento_stile=riferimento_stile, cella=cella)
        r = generate_character_impl(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:  # errori leggibili per l'AI che chiama
        return [f"ERRORE — {type(e).__name__}: {e}"]
    m = r.metadati
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {
        "id": r.id,
        "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
        "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso (si spegne dopo 15 minuti senza richieste); serve la stessa chiave di accesso.",
        "percorsi_sul_server": {k: getattr(r, k).percorso for k in ("sprite_sheet", "json_dati", "anteprima", "anteprima_gif", "riferimento", "ritratto")},
        "foglio": m["foglio"], "animazione": m["animazione"], "seed": m["seed"], "stile": m["stile"], "palette": [p["colore"] for p in m["palette"]],
        "neuroni_usati": m["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"],
        "metadati_sprite_sheet": m,
    }
    return [json.dumps(riassunto, ensure_ascii=False, indent=1),
            ImmagineMCP(path=r.sprite_sheet.percorso), ImmagineMCP(path=r.anteprima.percorso)]


@mcp.tool(description=(
    "Genera uno sfondo per un gioco 2D con un modello di immagini vero. tipo='parallasse': livelli dal più lontano (opaco) al più "
    "vicino (trasparenti), ognuno ripetibile in orizzontale senza giunture, con il fattore di velocità consigliato nel JSON. "
    "tipo='tile': texture quadrata ripetibile in tutte le direzioni (vista 'laterale' per i blocchi di terreno, 'dall_alto' per i pavimenti). "
    "tipo='scena': un'unica immagine. Usa lo stesso stile dei personaggi (e riferimento_stile) per una grafica coerente."
))
def generate_background(
    descrizione: str,
    tipo: str = "parallasse",
    livelli: int = 3,
    vista: str = "laterale",
    larghezza: int = 1024,
    altezza: int = 512,
    lato: int = 512,
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
) -> list:
    """descrizione: es. 'stadio di calcio di notte con i riflettori accesi'. tipo: parallasse | tile | scena. livelli: 1-4 (parallasse).
    vista: laterale | dall_alto (tile). larghezza/altezza: pixel (parallasse, scena). lato: pixel della texture (tile)."""
    try:
        req = RichiestaSfondo(descrizione=descrizione, tipo=tipo, livelli=livelli, vista=vista, larghezza=larghezza, altezza=altezza, lato=lato,
                              stile=stile, palette=palette, seed=seed, riferimento_stile=riferimento_stile)
        r = _genera_sfondo(req)
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    m = r.metadati
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
                 "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso; serve la stessa chiave di accesso.",
                 "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": m["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": m}
    immagini = [ImmagineMCP(path=r.file["anteprima"].percorso)]
    if "texture" in r.file:
        immagini.insert(0, ImmagineMCP(path=r.file["texture"].percorso))
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), *immagini]


@mcp.tool(description=(
    "Genera un animale a quattro zampe (cane, lupo, gatto, cavallo…) o una creatura con le ali (drago, grifone) come foglio sprite animato, con un modello di immagini vero. "
    "Restituisce il foglio PNG (righe = angolazioni, colonne = fotogrammi), l'anteprima e il JSON con celle, ancora, fps e pixel_per_ciclo "
    "(di quanto far avanzare l'animale perché le zampe non pattinino). Per le persone usa generate_character."
))
def generate_creature(
    descrizione: str,
    animazione: str = "corsa",
    angolazioni: int = 2,
    fotogrammi: int = 4,
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
    cella: int = 256,
    colore_ali: str | None = None,
) -> list:
    """descrizione: es. 'cane marrone con muso bianco e collare rosso'. animazione: fermo | camminata | corsa | volo (solo con le ali). angolazioni: 2 (sinistra/destra) o 4 (non con le ali).
    colore_ali: esadecimale; se manca si capisce dalla descrizione.
    fotogrammi: 4 o 8. stile, palette, seed, riferimento_stile: come per i personaggi. cella: lato in px."""
    try:
        r = _genera_creatura(RichiestaCreatura(descrizione=descrizione, animazione=animazione, angolazioni=angolazioni, fotogrammi=fotogrammi, stile=stile,
                                               palette=palette, seed=seed, riferimento_stile=riferimento_stile, cella=cella, colore_ali=colore_ali))
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
                 "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso; serve la stessa chiave di accesso.",
                 "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": r.metadati["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": r.metadati}
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), ImmagineMCP(path=r.file["sprite_sheet"].percorso), ImmagineMCP(path=r.file["anteprima"].percorso)]


@mcp.tool(description=(
    "Genera un'illustrazione completa per un gioco o una storia: copertina, schermata di apertura, scena con personaggi. Può ritrovare fino a tre personaggi già generati (soggetti). "
    "Il titolo lo compone il servizio con caratteri veri, senza errori di lettere, nella zona più libera. Con immagine già fatta aggiunge solo il titolo e non consuma quota."
))
def generate_illustration(
    descrizione: str | None = None,
    titolo: str | None = None,
    sottotitolo: str | None = None,
    formato: str = "orizzontale",
    inquadratura: str = "auto",
    varianti: int = 1,
    soggetti: list[str] | None = None,
    immagine: str | None = None,
    posizione_titolo: str = "auto",
    carattere: str = "auto",
    effetto: str = "auto",
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
) -> list:
    """descrizione: chi c'è, cosa fa, dove, che luce. formato: orizzontale | verticale | quadrato | copertina | panoramica. inquadratura: auto | ravvicinata | media | ampia. varianti: 1-4.
    soggetti: URL https o data URL dei riferimenti di personaggi già generati, massimo 3. posizione_titolo: auto | alto | centro | basso. carattere: come in generate_logo. effetto: auto | rilievo | piatto."""
    try:
        r = _genera_illustrazione(RichiestaIllustrazione(descrizione=descrizione, titolo=titolo, sottotitolo=sottotitolo, formato=formato, inquadratura=inquadratura, varianti=varianti, soggetti=soggetti,
                                                         immagine=immagine, posizione_titolo=posizione_titolo, carattere=carattere, effetto=effetto, stile=stile, palette=palette, seed=seed, riferimento_stile=riferimento_stile))
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None, "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": r.metadati["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": r.metadati}
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), ImmagineMCP(path=r.file["anteprima"].percorso)]


@mcp.tool(description=(
    "Genera un logo completo per un gioco, una squadra o un'app. Il simbolo lo disegna un modello di immagini; il nome lo compone il servizio con caratteri veri, quindi non ha mai errori di lettere. "
    "Restituisce PNG trasparente e SVG, versioni bianca e nera a un colore, icona per app e un'anteprima. Senza simbolo, o con immagine_simbolo già pronta, non consuma quota."
))
def generate_logo(
    nome: str,
    simbolo: str | None = None,
    motto: str | None = None,
    contesto: str | None = None,
    disposizione: str = "auto",
    forma: str = "scudo",
    carattere: str = "auto",
    effetto: str = "auto",
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    immagine_simbolo: str | None = None,
    riferimento_stile: str | None = None,
) -> list:
    """nome: il testo esatto da scrivere. simbolo: es. 'testa di leone dorata'. contesto: es. 'squadra di calcio'. disposizione: auto | verticale | orizzontale | stemma | scritta. forma: scudo | cerchio (per lo stemma).
    carattere: auto | gioioso | sportivo | arcade | moderno | fantasy | pixel | morbido | elegante. effetto: auto | rilievo | piatto. palette: #rrggbb, prima il colore principale. immagine_simbolo: URL https o data URL."""
    try:
        r = _genera_logo(RichiestaLogo(nome=nome, simbolo=simbolo, motto=motto, contesto=contesto, disposizione=disposizione, forma=forma, carattere=carattere, effetto=effetto, stile=stile,
                                       palette=palette, seed=seed, immagine_simbolo=immagine_simbolo, riferimento_stile=riferimento_stile))
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None, "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": r.metadati["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": r.metadati}
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), ImmagineMCP(path=r.file["logo"].percorso), ImmagineMCP(path=r.file["anteprima"].percorso)]


@mcp.tool(description=(
    "Genera un oggetto di gioco (pallone, porta, trofeo, accessori) da una descrizione, con un modello di immagini vero e sfondo trasparente. "
    "Un solo oggetto per chiamata. Restituisce lo sprite PNG alla misura chiesta con il punto d'appoggio nel JSON, l'oggetto a piena risoluzione e, "
    "con rotazione=8/12/16, il foglio sprite di un giro completo per gli oggetti che rotolano. Usa lo stesso stile di personaggi e sfondi. "
    "Per le icone dell'interfaccia usa invece generate_icon, che non consuma quota."
))
def generate_object(
    descrizione: str,
    vista: str = "frontale",
    formato: str = "auto",
    varianti: int = 1,
    rotazione: int = 1,
    lato: int = 256,
    stile: str = "cartoon",
    palette: list[str] | None = None,
    seed: int | None = None,
    riferimento_stile: str | None = None,
) -> list:
    """descrizione: es. 'pallone da calcio bianco e nero'. vista: frontale | tre_quarti | laterale | dall_alto. formato: auto | quadrato | largo | alto.
    varianti: 1-4 versioni. rotazione: 1 (fermo), 8, 12 o 16 fotogrammi. lato: lato più lungo dello sprite in pixel."""
    try:
        r = _genera_oggetto(RichiestaOggetto(descrizione=descrizione, vista=vista, formato=formato, varianti=varianti, rotazione=rotazione, lato=lato,
                                             stile=stile, palette=palette, seed=seed, riferimento_stile=riferimento_stile))
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    m = r.metadati
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
                 "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso; serve la stessa chiave di accesso.",
                 "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": m["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": m}
    immagini = [ImmagineMCP(path=f.percorso) for k, f in r.file.items() if k.startswith(("sprite", "foglio"))]
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), *immagini]


@mcp.tool(description=(
    "Genera un kit di interfaccia coerente per un gioco o un'app: bottoni con tutti gli stati, pannelli, finestre, barre, caselle inventario, "
    "campi, interruttori e icone. Restituisce il CSS pronto, lo sprite SVG delle icone, esempi HTML, i colori per ruolo e l'anteprima; "
    "nello ZIP ci sono anche i pezzi SVG e PNG con i margini 9-slice per i motori di gioco. Procedurale: NON consuma quota. "
    "Usa lo stesso stile di personaggi e sfondi."
))
def generate_ui_kit(
    descrizione: str,
    stile: str = "cartoon",
    palette: list[str] | None = None,
    modo: str = "auto",
    icone: list[str] | None = None,
    seed: int | None = None,
) -> list:
    """descrizione: es. 'gioco di calcio allegro' (tema e colori dalle parole riconosciute). stile: cartoon | semirealistico | pixel | anime | fumetto | dipinto | chibi.
    palette: colori #rrggbb, hanno la precedenza. modo: auto | chiaro | scuro. icone: solo quelle che servono (accorcia la risposta); vuoto = tutte."""
    try:
        r = _genera_kit(RichiestaKit(descrizione=descrizione, stile=stile, palette=palette, modo=modo, icone=icone, seed=seed))
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    m = r.metadati
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None,
                 "nota_zip": "Lo ZIP resta scaricabile solo finché il server è acceso; serve la stessa chiave di accesso.",
                 "cartella_sul_server": str(Path(r.file["css"].percorso).parent), "neuroni_usati": 0,
                 **{k: m[k] for k in ("tema", "colori_da", "modo", "stile", "colori", "contrasti", "esempi_html", "uso", "icone", "componenti")},
                 "note": m["generazione"]["note"]}
    return [json.dumps(riassunto, ensure_ascii=False, indent=1),
            "/* kit.css */\n" + Path(r.file["css"].percorso).read_text(encoding="utf-8"),
            "<!-- icone.svg: incollare una volta nel body -->\n" + Path(r.file["icone_sprite"].percorso).read_text(encoding="utf-8"),
            ImmagineMCP(path=r.file["anteprima"].percorso)]


@mcp.tool(description=("Restituisce una singola icona SVG nello stile scelto, senza consumare quota. Se il nome non esiste risponde con l'elenco: non inventa disegni. "
                       "Icone: " + ", ".join(ICONE)))
def generate_icon(nome: str, stile: str = "cartoon", colore: str | None = None, colore_linea: str | None = None, lato: int = 64) -> list:
    """nome: in italiano o inglese, es. 'cuore' o 'settings'. colore: riempimento #rrggbb. colore_linea: contorno #rrggbb. lato: pixel dell'SVG."""
    try:
        r = _genera_icona(RichiestaIcona(nome=nome, stile=stile, colore=colore, colore_linea=colore_linea, lato=lato))
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    return [r.svg, ImmagineMCP(path=r.file["anteprima"].percorso)]


def generate_character_impl(req: RichiestaPersonaggio):
    return _genera_personaggio(req)


@mcp.tool(description="Quanta quota gratuita resta oggi (neuroni Cloudflare), quando si azzera e quanto costerebbe un personaggio con i parametri indicati.")
def quota_status(angolazioni: int = 4, fotogrammi: int = 4) -> dict:
    s = REGISTRO.stato()
    try:
        s["stima_personaggio"] = stima_neuroni(RichiestaPersonaggio(descrizione="stima", angolazioni=angolazioni, fotogrammi=fotogrammi))
    except Exception:
        pass
    return s


@mcp.tool(description=(
    "Ritratti della stessa persona inventata a una o più età (fino a quattro), in stile fotografico, semirealistico o cartoon: foto profilo per giochi e app. "
    "Ogni età è un quadrato già ritagliato, con la testa alla stessa misura; il JSON dice dove cominciano le spalle, per aggiungere una maglia. Circa 105 neuroni a persona, il doppio se va rifatta."
))
def generate_portraits(
    sesso: str,
    eta: list[int] | None = None,
    carnagione: str = "chiara",
    capelli: str = "castani",
    taglio: str = "corti",
    occhi: str = "scuri",
    viso: str = "ovale",
    naso: str = "dritto",
    segni: list[str] | None = None,
    stile: str = "fotografico",
    lato: int = 256,
    rifai: bool = True,
    seed: int | None = None,
) -> list:
    """sesso: uomo | donna. eta: crescenti, es. [8, 18, 42, 72]. carnagione: molto_chiara | chiara | olivastra | ambrata | bruna | scura | molto_scura. capelli: neri | castano_scuro | castani | castano_chiaro | biondi | rossi.
    taglio: corti | cortissimi | mossi | ricci | afro | lisci_lunghi | mossi_lunghi | raccolti | caschetto. occhi: scuri | nocciola | verdi | azzurri | grigi. viso: ovale | tondo | lungo | quadrato | triangolare.
    naso: dritto | piccolo | largo | aquilino. segni: lentiggini, fossetta, neo, sopracciglia_folte, orecchie_a_sventola, barba, barba_corta, baffi, occhiali. rifai=False: mai più di un disegno."""
    try:
        r = _genera_ritratti(RichiestaRitratti(sesso=sesso, eta=eta or [8, 18, 42, 72], carnagione=carnagione, capelli=capelli, taglio=taglio, occhi=occhi, viso=viso, naso=naso, segni=segni or [], stile=stile, lato=lato, rifai=rifai, seed=seed))
    except (QuotaEsaurita, PianoNonGratuito) as e:
        return [f"STOP — {e}"]
    except Exception as e:
        return [f"ERRORE — {type(e).__name__}: {e}"]
    base = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    riassunto = {"id": r.id, "zip": f"{base}/v1/lavori/{r.id}.zip" if base else None, "percorsi_sul_server": {k: v.percorso for k, v in r.file.items()},
                 "neuroni_usati": r.metadati["generazione"]["neuroni"], "quota_rimasta_oggi": r.quota["neuroni_rimasti"], "metadati": r.metadati}
    return [json.dumps(riassunto, ensure_ascii=False, indent=1), ImmagineMCP(path=r.file["anteprima"].percorso)]


@mcp.tool(description="Versione del servizio, tool disponibili e novità dell'ultima versione.")
def service_info() -> dict:
    return {"servizio": NOME, "versione": VERSIONE, "novita": NOVITA.get(VERSIONE, []), "tool": ["generate_character", "generate_background", "generate_creature", "generate_object", "generate_logo", "generate_illustration", "generate_portraits", "generate_ui_kit", "generate_icon", "quota_status", "service_info"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} — server MCP")
    ap.add_argument("--http", action="store_true", help="Streamable HTTP invece di stdio")
    ap.add_argument("--porta", type=int, default=8765)
    a = ap.parse_args()
    if a.http:
        mcp.run("streamable-http", host="0.0.0.0", port=a.porta)
    else:
        mcp.run("stdio")


if __name__ == "__main__":
    main()
