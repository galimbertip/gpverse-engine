"""GPverse Graphics Service (Asset Factory).

Servizio grafico headless: riceve descrizioni e parametri (da Claude via MCP, da altri
programmi via REST o da terminale) e restituisce asset pronti: file, metadati JSON e anteprima.
"""
import base64

NOME = "GPverse Graphics Service"
VERSIONE = "V.0.11.0"
STATO = "sviluppo"  # diventa "stabile" quando tutti i tool del piano sono pronti

# Firma GPverse: in chiaro e codificata (resta riconoscibile anche nei pacchetti offuscati)
FIRMA = f"GPverse — {NOME} {VERSIONE} — Paolo"
FIRMA_CODIFICATA = base64.b64encode(FIRMA.encode()).decode()

NOVITA = {
    "V.0.11.0": ["Personaggi: tiro ed esultanza seguono una sagoma guida, posa per posa",
                 "personaggio: una nuova animazione per un personaggio già generato, senza ridisegnarlo; solo_vista: solo di lato o solo di fronte. Entrambi fanno spendere meno",
                 "Guida e file pronti per collegare le proprie app (COLLEGARE_LE_APP.md)"],
    "V.0.10.3": ["Contatore dei neuroni: se la lettura non riesce, la quota riporta il motivo dato da Cloudflare, senza dati del conto"],
    "V.0.10.2": ["Contatore dei neuroni: legge il consumo vero da Cloudflare e non riparte più da zero a ogni riavvio (serve il permesso Account Analytics: Read)",
                 "Se non può leggerlo, la quota dice chiaramente che il conto è parziale e perché"],
    "V.0.10.1": ["Illustrazioni: il titolo riconosce visi e corpi e non li copre più; cartelloni dello stadio senza scritte inventate; il numero di maglia si conserva"],
    "V.0.10.0": ["Illustrazioni: generate_illustration disegna copertine, schermate di apertura e scene, anche con personaggi già generati, e compone il titolo senza errori di lettere",
                 "Un titolo su un'immagine già fatta non costa neuroni",
                 "Loghi: nessuna sfumatura grigia nelle versioni a un colore; i simboli trasparenti già pronti restano intatti"],
    "V.0.9.1": ["Loghi: versioni a un colore senza grigi anche con simboli molto scuri; il simbolo tiene i colori scritti nella descrizione"],
    "V.0.9.0": ["Loghi: generate_logo unisce un simbolo disegnato dal modello a una scritta vettoriale senza errori di lettere; stemma, versioni bianca e nera, icona per app, SVG",
                "Un logo con la sola scritta, o con un simbolo già pronto, non costa neuroni"],
    "V.0.8.1": ["Volo: la creatura non viene più rimessa con i piedi a terra, coda intera, zampe senza strisce, ali che nascono dalla spalla"],
    "V.0.8.0": ["Creature con le ali: draghi, grifoni e cavalli alati che volano, corrono o stanno fermi con le ali chiuse (animazione \"volo\", colore_ali)",
                "Creature con coda o collo lunghi: il corpo si riconosce anche quando non sta al centro del disegno"],
    "V.0.7.5": ["Creature: le zampe dietro non prendono più il colore della coda, e i piedi non diventano scuri"],
    "V.0.7.4": ["Creature: gli animali con la coda bassa (lupo, volpe) tengono la loro coda; una bozza riuscita male non viene più usata"],
    "V.0.7.3": ["Creature: il controllo dei colori non scarta più pose giuste, quindi meno neuroni sprecati; il pelo ha la stessa tinta in tutte le pose"],
    "V.0.7.2": ["Creature: la guida è l'animale stesso, con testa, corpo e coda veri e le zampe già in posa: niente più giunture da manichino",
                "Se una posa del modello resta sbagliata viene usata la bozza: il foglio è sempre completo"],
    "V.0.7.1": ["Creature: il modello parte dalle sagome di corsa e non dall'animale fermo, così le zampe si muovono davvero",
                "Le pose con le zampe rimaste ferme vengono riconosciute e rifatte"],
    "V.0.7.0": ["Creature: generate_creature disegna animali a quattro zampe (cane, lupo, gatto, cavallo…) fermi, al passo e in corsa",
                "Le zampe seguono una sagoma guida con le proporzioni dell'animale; il file dice di quanto farlo avanzare perché non pattini"],
    "V.0.6.8": ["Sfondi: il fondo magenta viene sempre tolto, anche se il modello ci aggiunge un pezzo di cielo; niente fasci di luce nel cielo",
                "Personaggi: un fotogramma giusto non viene più scartato, e uno rifatto con un altro viso non viene accettato"],
    "V.0.6.7": ["Corsa e camminata: le gambe si alternano sempre, anche di fronte e di spalle; di profilo la gamba lontana è in ombra",
                "Numero di maglia disegnato dal servizio, sempre leggibile davanti e dietro, senza scritte inventate",
                "Sfondi: riflettori senza doppioni nella ripetizione, campo da calcio pulito, cielo scuro se è sera o notte"],
    "V.0.6.6": ["Quota: Cloudflare occupato non viene più scambiato per quota finita, il servizio riprova da solo",
                "Stima dei neuroni secondo il listino ufficiale (minimo 1 megapixel per immagine)"],
    "V.0.6.5": ["Quota: un rifiuto di Cloudflare ferma il servizio per 20 minuti, non più per tutta la giornata"],
    "V.0.6.4": ["Corsa e camminata: il giocatore ha la stessa grandezza in ogni fotogramma e i fotogrammi giusti non vengono più scartati",
                "Sfondi: riflettori completi, via i puntini sospesi nel cielo"],
    "V.0.6.3": ["Corsa e camminata: una sagoma guida per ogni posa, gambe che si alternano, controllo di pose uguali e gambe in più",
                "Sfondi: il pubblico richiesto resta sugli spalti", "Ora italiana giusta per l'azzeramento della quota"],
    "V.0.6.2": ["Oggetti: via il velo oliva che restava su bianchi, grigi e neri dopo aver tolto il riflesso verde"],
    "V.0.6.1": ["Oggetti: niente riflessi verdi né parti bucate sui bordi scuri",
                "Oggetti tondi con bordo circolare esatto, senza ombra attaccata sotto",
                "Pallone classico con i pannelli giusti; superfici pulite se non chiedi un oggetto rovinato"],
    "V.0.6.0": ["generate_object: oggetti di gioco (pallone, porta, accessori) da una descrizione, con sfondo trasparente",
                "Foglio di rotazione a 8, 12 o 16 fotogrammi per gli oggetti che rotolano, senza costi in più",
                "Punto d'appoggio nel JSON, fino a 4 versioni, controllo di oggetti tagliati o assenti",
                "Stessi stili di personaggi, sfondi e kit UI"],
    "V.0.5.5": ["Parallasse: le tribune con i lati inclinati si sovrappongono, senza incavo a V e senza perdere i riflettori",
                "Calcio tradotto come soccer: niente più campi da football americano",
                "Terreno in primo piano illuminato in modo uniforme, senza pali"],
    "V.0.5.4": ["Parallasse: terreno in primo piano pulito, senza oggetti fuori posto (ciabatte, cartacce)",
                "Niente incavo a V tra una copia e l'altra di tribune ed edifici con i lati inclinati"],
    "V.0.5.3": ["Parallasse: niente vuoti tra una copia e l'altra degli elementi di mezza distanza, che poggiano sempre sul terreno",
                "Primo piano libero: solo oggetti piccoli e staccati; se coprono la vista il livello viene rifatto una volta",
                "Niente fasci di luce opachi con l'alone rosa",
                "Animazione di anteprima con il cielo sfumato, non più a blocchi"],
    "V.0.5.2": ["Parallasse: gli elementi di mezza distanza sono grandi e poggiano sopra il terreno in primo piano, non più nascosti dietro",
                "Primo piano a tema: terreno e oggetti sono quelli del luogo descritto",
                "Ripetizione senza tagli netti: se inizio e fine non combaciano il livello viene specchiato",
                "Orli puliti: via il rosa del fondo dalle punte dell'erba"],
    "V.0.5.1": ["Parallasse: il livello vicino non copre più gli altri con un pezzo di cielo; se succede viene rifatto una volta o ripulito",
                "Livello vicino senza cartelloni pubblicitari, dove il modello scriveva finte marche"],
    "V.0.5.0": [
        "Nuovo strumento generate_ui_kit: bottoni con tutti gli stati, finestre, pannelli, barre, inventario, campi e 50 icone, in 7 stili",
        "Nuovo strumento generate_icon: una singola icona SVG",
        "Pezzi SVG e PNG con margini 9-slice per i motori di gioco, CSS e pagina HTML pronti per il web",
        "Zero neuroni: kit e icone sono procedurali e non consumano la quota",
    ],
    "V.0.4.1": ["Livello lontano senza immagini fantasma al punto di ripetizione",
                "Livello lontano solo cielo e orizzonte; livello vicino con elementi grandi in primo piano e senza veicoli"],
    "V.0.4.0": [
        "Nuovo strumento generate_background: sfondi a parallasse (1-4 livelli ripetibili, con fattore di velocità), texture tile senza giunture e scene singole",
        "I livelli vicini prendono luce e colori dal livello lontano; lo stile è lo stesso dei personaggi",
        "Anteprima animata dello scorrimento a parallasse e griglia 3×3 per controllare le texture",
        "Pagina di prova: scelta tra personaggio e sfondo",
    ],
    "V.0.3.10": ["Righe di fronte e di spalle: i fotogrammi disegnati di profilo vengono riconosciuti e rifatti",
                 "Righe di profilo: riconosciuti anche i fotogrammi solo in parte girati verso la camera"],
    "V.0.3.9": [
        "Controllo di coerenza con il riferimento: fotogrammi con vestiti di colore diverso o pose strane vengono rifatti (al massimo 4 rifacimenti)",
        "Se più di metà riga è sbagliata, la riga viene rifatta intera",
        "La riga di spalle copia le pose dalla riga frontale già corretta",
        "Il controllo qualità non fa mai fallire il lavoro, nemmeno a quota finita",
    ],
    "V.0.3.8": [
        "Riga di spalle: copia le pose della riga frontale, così cammina invece di stare ferma",
        "Ombre a terra tolte dallo scontorno",
        "Bianchi con riflessi del fondo verde restano bianchi (non più zone grigie)",
    ],
    "V.0.3.7": ["Camminata e corsa: passo evidente anche di spalle (un piede sempre sollevato)", "Riferimento senza ombra sotto i piedi"],
    "V.0.3.6": ["Righe di fronte e di spalle: i fotogrammi girati dalla parte opposta vengono riconosciuti e rifatti"],
    "V.0.3.5": ["Vestiti senza stemmi, toppe o marchi: la richiesta è ora accanto alla descrizione dei vestiti, in tutti i prompt"],
    "V.0.3.4": [
        "Profili: i fotogrammi che il modello gira verso la camera vengono riconosciuti e rifatti (o sostituiti dalla stessa fase del passo)",
        "Capelli coerenti: stessa acconciatura, volume e lunghezza del riferimento da ogni angolazione",
    ],
    "V.0.3.3": [
        "Direzioni corrette: prompt rigidi per fronte, profilo e spalle (niente più tre quarti al posto del profilo)",
        "Controllo automatico dei profili: i fotogrammi che guardano dalla parte sbagliata vengono specchiati",
        "Stima dei neuroni calibrata sul consumo reale misurato da Cloudflare (circa 2,3 volte il listino)",
    ],
    "V.0.3.2": [
        "Fondo verde tipo green screen (magenta se il personaggio è verde): sparisce anche il fondo chiuso tra le gambe, i bianchi del personaggio restano",
        "Fotogrammi separati meglio: taglio dove c'è meno figura e via i pezzi di braccia o piedi delle figure vicine",
        "Camminata con passo ben visibile anche vista di fronte e di spalle",
    ],
    "V.0.3.1": [
        "Pronto per stare online gratis su Render: REST, MCP (/mcp) e pagina di prova in un unico servizio",
        "I file tornano dentro la risposta (base64, ZIP e immagini MCP): il server online non li conserva",
        "Chiave di accesso obbligatoria per generare: nessuno può consumare la tua quota",
        "Prompt senza loghi o marchi su vestiti e scarpe",
    ],
    "V.0.3.0": [
        "Ripartenza da zero: servizio headless (MCP, REST, CLI) al posto dell'app Atelier",
        "generate_character: personaggio da descrizione con modello di immagini FLUX.2 klein 4B (Cloudflare Workers AI, piano gratuito)",
        "Sprite sheet PNG + JSON (fotogrammi, angolazioni, ancora dei piedi, fps), ritratto/riferimento, anteprima PNG e GIF animata",
        "Coerenza di stile: preset di stile, palette, seed, immagine di riferimento",
        "Tetto di spesa zero: contatore dei neuroni con blocco prima della quota gratuita, nessun ripiego a pagamento",
    ],
}
