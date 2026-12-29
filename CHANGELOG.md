# Storia delle versioni — GPverse Engine / GPverse Graphics Service

Schema: **V.major.minor.patch**. Versione corrente nel codice: `service/__init__.py` (`VERSIONE`, `NOVITA`), esposta da `/v1/info` e dal tool MCP `service_info`.

## V.0.13.4 — 2026-12-29
Dalla terza prova del soldato: figure coerenti e una sola spada, ma un bastone nero e poco movimento.
- la sagoma guida disegna una spada d'acciaio quando la descrizione parla di spade
- `asta_nera`: riconosce il bastone della sagoma ricopiato al posto della spada
- `attacco_arma`: si parte in piedi, con l'arma alzata davanti al petto; poi il fendente scende
- `piega_indietro`: chi viene colpito si inclina fino a farlo vedere (il modello lo disegna quasi dritto)

## V.0.13.3 — 2026-12-29
Dalla prova in qualità alta: quattro pose d'attacco disegnate bene, due scartate per errore.
- `gambe_in_piu`: la spada abbassata non è una terza gamba
- `colori_estranei`: nelle azioni un rosso appena più chiaro non è un colore nuovo
- `arma_doppia`: riconosce due lame nello stesso fotogramma
- azioni di combattimento: un fotogramma incerto non si sostituisce più con una copia; resta il disegno con meno difetti, segnato in `da_rivedere`
- azioni di combattimento: si rifanno subito le singole pose sbagliate, senza ridisegnare prima la riga intera
- `attacco_arma`: caricamento con il gomito indietro e l'arma puntata avanti (con l'arma dietro la schiena spuntava un terzo braccio)
- `colpito_arma`: arma davanti nella mano vicina e altro braccio indietro; il testo chiede una sola arma

## V.0.13.2 — 2026-12-29
Dalla seconda prova del soldato: i fotogrammi rifatti uno per volta erano ottimi, ma un controllo li scartava.
- `altra_persona` cercava la barba a una quota fissa: in ginocchio la testa è più grande e il disegno giusto veniva buttato
- `posa_sbagliata`: riconosce il personaggio rimasto fermo invece di seguire la sagoma
- `qualita: alta`: nelle azioni guidate una posa per disegno, circa 110 neuroni l'una; la stima dei costi comprende i rifacimenti
- `animazione.da_rivedere`: i fotogrammi copiati o incerti sono dichiarati
- due lavori partiti nello stesso secondo non condividono più la cartella

## V.0.13.1 — 2026-12-29
Dalla prima prova vera delle animazioni di combattimento (un soldato con elmo e spada).
- `orienta_sagoma`: nelle azioni di lato un fotogramma si specchia solo se ricalca meglio la sua posa; con l'elmo le ombre del viso ingannavano
- controlli nuovi, tarati sui disegni veri (`tests/dati`): viso girato al contrario, testa liscia copiata dalla sagoma
- `colpito` e `sconfitta` con l'arma in mano, se il personaggio ne ha una; le sagome delle azioni hanno il naso

## V.0.13.0 — 2026-12-29
Dai ritratti di D&D Alone e dalla foresta di Masters of Eternia: 6 ritratti su 17 da rifare perché la descrizione si perdeva per strada.
- `service/fedelta.py`: soggetto in testa (età, sesso, specie), dettagli persi nella traduzione rimessi in coda e segnati nelle note; vale per illustrazioni e personaggi
- una descrizione già in inglese non viene riassunta (illustrazioni)
- "luce di candela" è una luce, non una candela accesa; "blu notte" è un colore; in una stanza non si aggiunge il cielo notturno
- "nessun personaggio": il paesaggio è chiesto disabitato, senza frasi che parlano di soggetti
- adulti con viso da adulto; stile `dipinto` fino ai bordi, e gli angoli di carta bianca si tagliano
- animazioni di combattimento guidate, di lato e in diagonale: `attacco` (pugno; arma da mischia o a distanza secondo la descrizione), `magia`, `colpito`, `sconfitta`
- `animazione.impatto` nel JSON: il fotogramma in cui far partire danno, suono o effetto; `animazione.variante` dice quale attacco è stato scelto
- righe più larghe per braccia e armi tese, allo stesso costo

## V.0.12.1 — 2026-12-29
Dalle 49 persone disegnate per Novanta: con la pelle scura, ragazzi e anziani uscivano più chiari del bambino e dell'adulto.
- la carnagione da bruna in su è ripetuta in ogni riquadro; niente più macchie dell'età, che schiarivano gli anziani
- `origine` (facoltativa): africana, asia_orientale, asia_meridionale, mediorientale, mediterranea, nordica, latinoamericana
- nuovo controllo «pelle troppo chiara», tarato su 49 tavole vere: vale per scura e molto_scura e può far rifare la tavola

## V.0.12.0 — 2026-12-27
Dalla prova dei ritratti per Novanta: con le illustrazioni il riassunto della descrizione perdeva le età.
- `generate_portraits`: la stessa persona inventata a una o più età, quattro riquadri in una sola immagine
- caratteristiche da elenchi chiusi, nessuna traduzione; ogni età è descritta da pelle, proporzioni e capelli
- ritaglio con la testa sempre alla stessa misura, punto delle spalle per la maglia, PNG e WebP
- controlli: viso mancante, stessa età ripetuta, anziano con i capelli scuri; al massimo un rifacimento, che si può vietare

## V.0.11.4 — 2026-12-26
- icone nuove, nate collegando FestaLive: `vinile`, `microfono`

## V.0.11.3 — 2026-12-26
- icone nuove, nate collegando GalleggiApp: `benzina`, `salvadanaio`, `ricevuta`, `andamento`

## V.0.11.2 — 2026-12-26
Dalla seconda prova vera del tiro.
- il numero di maglia perso dalla traduzione viene rimesso, così si può nascondere e stampare
- la larghezza dei fotogrammi si confronta con la posa prevista: il calcio a gamba tesa non viene più scartato
- `solo_figura`: via le linee di movimento e le strisce staccate dal corpo

## V.0.11.1 — 2026-12-26
Corretti i difetti della prima prova vera di tiro ed esultanza.
- tiro: il modello non deve disegnare il pallone né linee di movimento
- numero di maglia nascosto al modello quando il personaggio è già pronto: di lato non compare, quindi non si specchia
- `barba_mancante`: di fronte, anche con le braccia alzate
- viste e rifacimenti: ogni momento dell'azione è descritto, non si chiede più di camminare

## V.0.11.0 — 2026-12-26
- `tiro` ed `esultanza` hanno sagome guida; il JSON dice in `animazione.salto` di quanto sollevare ogni fotogramma
- `generate_character`: `personaggio` (riferimento già pronto) e `solo_vista` (`lato` · `fronte`)
- `COLLEGARE_LE_APP.md`, `client/gpverse_app.py` e `client/gpverse_app.mjs`

## V.0.10.3 — 2026-12-26
- `conteggio` in `/v1/quota` riporta il motivo preciso dato da Cloudflare, ripulito da chiave e identificativo del conto

## V.0.10.2 — 2026-12-26
Contatore dei neuroni che sopravvive ai riavvii.
- `service/consumo.py`: consumo vero di oggi da Cloudflare (GraphQL Analytics), riletto ogni 5 minuti; vale il più alto fra quello e il conto locale
- serve il permesso `Account Analytics: Read` su `CF_API_TOKEN`, oppure una chiave separata in `CF_API_TOKEN_CONSUMO`
- senza permesso il servizio funziona come prima; `conteggio` in `/v1/quota` dice che il conto è parziale e il motivo

## V.0.10.1 — 2026-12-26
Correzioni dopo la prima prova vera (copertina "Notte allo stadio", 110 neuroni: personaggi giusti, ma titolo sul viso).
- posizione del titolo: riconosce visi e corpi e li evita, ignora coriandoli e pubblico minuto
- scena con titolo: inquadratura più larga, teste e mani fuori dalla fascia libera
- cartelloni e striscioni dello stadio a tinta unita, senza scritte inventate; numero di maglia conservato

## V.0.10.0 — 2026-12-26
Illustrazioni. La scena generata è da provare con il modello vero.
- `generate_illustration`: copertine, schermate di apertura e scene; cinque formati allo stesso costo, da 1 a 4 varianti
- fino a tre personaggi già generati come riferimento (`soggetti`)
- titolo e sottotitolo in vettoriale nella zona più libera; anche da soli, trasparenti (PNG e SVG)
- `immagine`: titolo su un'illustrazione già fatta, zero neuroni
- bande nere o bianche ai bordi tolte; un solo rifacimento per le immagini vuote
- loghi: niente sfumature grigie nelle versioni a un colore; i simboli già trasparenti non vengono più riscontornati

## V.0.9.1 — 2026-12-26
Correzioni dopo la prima prova vera ("Leoni FC", 104 neuroni, riuscita al primo colpo).
- versioni bianca e nera: ogni punto è pieno o vuoto; le grandi parti scure del simbolo non sbiadiscono più
- un colore scritto nella descrizione del simbolo ("leone dorato") vince sulla palette, che resta per scritta e stemma

## V.0.9.0 — 2026-12-26
Loghi. Il simbolo generato è da provare con il modello vero.
- `generate_logo`: simbolo del modello (o immagine già pronta, zero neuroni) + nome e motto in vettoriale
- disposizioni: verticale, orizzontale, stemma (scudo o cerchio) con nastro, sola scritta
- otto caratteri liberi con accenti italiani (`service/caratteri`, licenza OFL)
- PNG e SVG a colori, bianco e nero; icona 1024/512/192/32; anteprima su fondo chiaro e scuro

## V.0.8.1 — 2026-12-26
Dalla prima prova vera del drago: corpo e ali giusti, ma nel foglio a quattro il modello lo rimetteva in piedi con l'ombra a terra.
- in volo il modello riceve solo la bozza, non più l'animale in piedi; la richiesta descrive una creatura in aria
- bozza: coda che scende e risale tenuta intera, niente fasce di colore sulle zampe, ala senza contorno all'attacco
- `intona` non può più spostare un colore oltre un terzo (contorni viola)

## V.0.8.0 — 2026-12-26
Creature con le ali. Da provare con il modello vero.
- animazione `volo`: quattro o otto fotogrammi di battito, zampe raccolte, corpo che sale quando le ali scendono
- ali a membrana (draghi) o di piume (grifoni, cavalli alati); chiuse sul dorso quando la creatura cammina, corre o sta ferma
- `colore_ali`, oppure il colore si legge dalla descrizione; solo vista di lato
- zampe riconosciute anche con coda o collo lunghi

## V.0.7.5 — 2026-12-26
Dalla seconda prova del lupo, riuscita al primo colpo: fascia scura sulla coscia e piedi dietro quasi neri.
- il colore delle zampe dietro si misura senza la coda bassa
- il piede prende il colore della zampa appena sopra, non quello di unghie e contorno
- una sfumatura del pelo non passa più per macchia di colore estraneo (falso allarme che faceva rifare pose giuste)

## V.0.7.4 — 2026-12-26
Dalla prova del lupo: la coda bassa veniva scambiata per la natica, tagliata e sostituita da una coscia rotonda.
- `smonta` riconosce la coda bassa e la tiene come pezzo a parte, dietro alla coscia
- la bozza rimessa in piedi deve somigliare al riferimento, altrimenti si usa la sagoma
- via le schegge di contorno rimaste al posto di gomito e tallone

## V.0.7.3 — 2026-12-26
Dalla terza prova con il modello vero: pose rifinite bene, ma scartate tutte per errore (3 rifacimenti inutili).
- `colore_perso` confronta famiglie di colore: prima scambiava il marrone del pelo con il rosso del collare
- `intona`: il pelo torna alla tinta del riferimento in tutte le pose, senza toccare collare, muso e contorni

## V.0.7.2 — 2026-12-26
Dalla seconda prova con il modello vero: pose del galoppo perfette, ma il modello ricopiava anche le giunture del manichino.
- `bozza_animale.py`: testa, corpo e coda ritagliati dal riferimento, zampe ridisegnate in posa con i colori veri (calzini compresi); il modello rifinisce questa bozza
- una posa ancora sbagliata dopo i rifacimenti viene sostituita dalla bozza
- nuovo controllo: un colore importante del riferimento (es. muso bianco) sparito dalla posa
- di fronte e di spalle la sagoma guida è liscia e del colore del pelo

## V.0.7.1 — 2026-12-26
Dalla prima prova con il modello vero (cane in corsa): aspetto coerente in tutte le pose, ma zampe posteriori quasi ferme.
- la sagoma guida è ora la prima immagine data al modello, che la ridipinge; l'animale fermo dà solo l'aspetto
- nuovo controllo: pose con le zampe più vicine all'animale fermo che alla guida; rifacimenti al massimo 3

## V.0.7.0 — 2026-12-26
- nuovo tool `generate_creature`: animali a quattro zampe fermi (respiro), al passo e in corsa, con 2 o 4 angolazioni e 4 o 8 fotogrammi (API, MCP, CLI)
- sagome guida a quattro zampe (`pose_animali.py`): passo, trotto e galoppo, con zampe e corpo misurati sul disegno di riferimento
- pose in griglia da 512 pixel: disegni grandi il doppio allo stesso costo di una riga
- senza neuroni: verso corretto, stessa grandezza, busto fermo al centro, salti sollevati da terra, destra e metà del trotto frontale specchiate
- controlli: zampe in più, pose uguali, posa lontana dalla guida, colori diversi dal riferimento; al massimo 2 pose rifatte

## V.0.6.8 — 2026-12-26
Difetti trovati nella prova con il modello vero della V.0.6.7.
- sfondi: il fondo da togliere si riconosce anche quando il bordo dell'immagine è occupato da altro (restava una fascia magenta e spariva il prato); via i riquadri di cielo attaccati in alto
- sfondi: il cielo notturno è chiesto solo al livello lontano, i riflettori solo al medio (niente fasci di luce nel cielo); due riflettori ai lati restano singoli anche con le tribune inclinate
- personaggi: un braccio teso in avanti non fa più scambiare un profilo per una figura frontale
- personaggi: un fotogramma rifatto senza barba o con altri capelli viene rifiutato; i capelli rasati si riconoscono dal contorno, non dalla sagoma
- corsa: braccia piegate chieste in modo esplicito

## V.0.6.7 — 2026-12-25
Difetti trovati nella prova con il modello vero della V.0.6.6 (`service/ritocchi.py`, senza neuroni in più).
- corsa e camminata di fronte e di spalle: la seconda metà del passo è lo specchio della prima e un piede è sempre sollevato; se il personaggio non è simmetrico si specchiano solo le gambe
- un fotogramma sostituito con una copia ora ha la gamba giusta (prima il personaggio zoppicava)
- di profilo la gamba lontana è un po' in ombra, così le due metà del passo si distinguono
- numero di maglia disegnato dal servizio (fermo, camminata, corsa), dritto anche nelle viste specchiate; il modello riceve una maglia senza numero
- controllo qualità: scarta i fotogrammi con macchie di colore estranee e con i capelli diversi dal riferimento
- `generate_background`: un riflettore vicino al lato non si raddoppia più nella ripetizione specchiata; campo da calcio senza aloni, ciuffi e righe incrociate; "di sera" e "di notte" non diventano più un tramonto; nuvole mai tagliate di netto dove il cielo si ripete

## V.0.6.6 — 2026-12-25
- Cloudflare usa il codice 429 sia per la quota finita (3036) sia per i server pieni (3040): solo il primo ferma il servizio; nel secondo caso riprova dopo 3, 8 e 20 secondi e poi risponde 503
- `quota_status` riporta l'ultimo rifiuto con le parole di Cloudflare (`ultimo_rifiuto`)
- stima dei neuroni secondo il listino: 104,20 per megapixel con minimo di 1 megapixel per immagine, 21,48 per megapixel di riferimento (sostituisce il fattore 2,3 misurato a occhio)

## V.0.6.5 — 2026-12-25
- quota: dopo un rifiuto di Cloudflare il servizio si ferma 20 minuti e poi riprova (prima restava bloccato fino al giorno dopo, anche se la quota si era azzerata pochi minuti più tardi)
- `quota_status` indica da che ora si può riprovare

## V.0.6.4 — 2026-12-24
Difetti trovati nel confronto vero tra V.0.6.2 e V.0.6.3.
- il controllo delle pose guarda i piedi a terra: un piede sollevato all'indietro non fa più scartare un fotogramma giusto
- corsa e camminata: tutte le righe e tutti i fotogrammi, anche quelli rifatti, hanno la stessa grandezza del corpo
- sagome di fronte e di spalle con un piede ben sollevato in ogni posa; numero di maglia mai sui pantaloncini
- `generate_background`: riflettori chiesti completi di lampade; tolti i resti minuscoli sospesi nel cielo

## V.0.6.3 — 2026-12-24
Difetti trovati nella prima prova d'insieme (scena di calcio creata da Claude via MCP).
- `generate_character`, corsa e camminata: il modello riceve una sagoma guida nella posa giusta per ogni fotogramma e ogni vista (`service/pose.py`); la vista di spalle non copia più gli errori di quella frontale
- controllo automatico: rifà i fotogrammi di profilo con le gambe nella stessa posa e quelli con tre gambe
- il numero di maglia è chiesto in modo esplicito nella vista di spalle
- `generate_background`: se la descrizione chiede il pubblico, gli spalti lo hanno
- `generate_object`: niente "leggermente usurato" se non è richiesto
- l'ora di azzeramento della quota è quella italiana anche sul server
- `client/`: comandi per collegare un progetto al servizio (chiave in un file personale, scarico dei file)

## V.0.6.2 — 2026-12-24
- `generate_object`: dove il fondo si rifletteva su superfici bianche, grigie o nere il colore torna neutro (restava una sfumatura oliva)

## V.0.6.1 — 2026-12-24
- `generate_object`: le parti scure vicino al bordo non vengono più bucate dallo scontorno; tolti i riflessi del colore di fondo
- Oggetti tondi: riconoscimento del cerchio, bordo netto e ombra a terra rimossa
- Richiesta: disposizione dei pannelli del pallone classico, niente graffi o sporco se non richiesti, piante su fondo magenta

## V.0.6.0 — 2026-12-24
- Nuovo tool `generate_object` (MCP, REST `/v1/generate_object`, CLI `oggetto`, pagina di prova): un oggetto di gioco con sfondo trasparente, 4 viste, formato automatico
- `rotazione`: foglio sprite di un giro completo, ricavato ruotando l'immagine (zero neuroni)
- JSON con ancora d'appoggio, centro, misure e difetti trovati; se l'oggetto è tagliato o manca viene rifatto una volta
- `/v1/stima_oggetto`: neuroni previsti

## V.0.5.5 — 2026-12-24
- Livello medio: i lati inclinati non vengono più tagliati ma sovrapposti alla copia accanto (fino a un terzo della larghezza); il ciclo non viene specchiato
- Traduzione: "football" diventa "soccer", salvo che la descrizione parli di football americano (sfondi e personaggi)
- Livello vicino: luce uniforme sul terreno, niente pali

## V.0.5.4 — 2026-12-24
- Livello vicino: chiesti solo il terreno e i dettagli che ne fanno parte (righe, ciuffi d'erba, sassi); esclusi oggetti lasciati a terra e rifiuti
- Livello medio: vengono tagliati anche i lati inclinati, se basta togliere al massimo un quinto della larghezza; il punto di ripetizione non elimina riflettori e torri vicini ai bordi

## V.0.5.3 — 2026-12-24
- Livello medio: chiesto come fila continua tagliata dai bordi, senza fasci di luce; i lati vuoti vengono tolti (`margini_tolti`) e la base poggia sempre sul terreno, anche se il modello la disegna sospesa
- Livello vicino: solo oggetti bassi e distanziati, niente porte, panchine, tettoie o schermi; se è più alto del 33% dell'immagine viene rifatto una volta (`controllo_altezza`)
- Anteprima animata: una sola tavolozza per tutti i fotogrammi, con retino

## V.0.5.2 — 2026-12-24
- Livello medio: richiesta come quella del vicino (ritaglio su fondo pieno, senza il livello lontano come riferimento, da cui copiava le montagne); se è più basso del 25% dell'immagine viene rifatto una volta (`controllo_altezza`)
- I livelli di mezzo vengono alzati dell'altezza del terreno in primo piano (`alzato_di`), così non restano nascosti
- Il modello di testo sceglie che cosa disegnare nei livelli medio e vicino in base al luogo (pochi neuroni)
- Punto di ripetizione: se il salto è netto il livello viene affiancato alla sua copia specchiata (`ripetizione`: larghezza_ciclo raddoppiata)
- Orli: i pixel misti con il magenta del fondo prendono il colore pulito vicino

## V.0.5.1 — 2026-12-24
- Parallasse, livello vicino: richiesta riscritta (prima il fondo da scontornare, la scena solo come contesto) e niente immagine del livello lontano come riferimento, da cui il modello copiava cielo e colline
- Controllo automatico `controllo_cielo` nel JSON: se oltre il 12% del livello vicino è cielo, viene rifatto una volta (circa 120 neuroni in più); se non basta, il cielo viene tolto lasciando terreno e oggetti
- Niente cartelloni pubblicitari nella richiesta: portavano scritte e finte marche

## V.0.5.0 — 2026-12-24
- `generate_ui_kit` (MCP, REST `/v1/generate_ui_kit`, CLI `kit`, pagina di prova): design system con colori per ruolo ricavati da tema, colori nominati o palette; testi scelti per contrasto
  - `kit.html`, `kit.css`, `icone.svg` per il web; `svg/` e `png/` con margini 9-slice per i giochi; `kit.json` con colori, misure, contrasti ed esempi
  - 7 stili, gli stessi nomi di personaggi e sfondi
- `generate_icon` (MCP, REST `/v1/generate_icon`, CLI `icona`) e `/v1/icone` con i nomi disponibili: 50 icone con nomi italiani e inglesi
- Procedurale: zero neuroni, funziona anche a quota finita. Nuova dipendenza `resvg-py` per i PNG
- Test della parallasse: tollerati salti sotto un livello di colore su 255 (arrotondamenti delle versioni recenti di Pillow/NumPy)

## V.0.4.1 — 2026-12-24
- Parallasse: anche il livello lontano usa il miglior punto di taglio (la dissolvenza larga sovrapponeva i riflettori agli spalti)
- Prompt: livello lontano senza strutture vicine; livello vicino con elementi grandi nel terzo inferiore, niente veicoli
## V.0.4.0 — 2026-12-24
- `generate_background` (MCP, REST `/v1/generate_background`, pagina di prova)
  - parallasse: livello lontano opaco reso ciclico con dissolvenza dei bordi; livelli vicini su fondo magenta (verde se la scena è rosa/viola), scontornati e resi ciclici con il miglior punto di taglio (niente oggetti fantasma)
  - tile: texture 512 generata con una sola tessera, bordi fusi in entrambe le direzioni, ridimensionamento che conserva la ripetizione
  - scena: immagine singola vuota, pronta per i personaggi
- JSON `sfondo.json` con livelli, fattori di parallasse, larghezze di ciclo, palette, seed e istruzioni d'uso
- Anteprime: GIF dello scorrimento, griglia 3×3 per le texture
## V.0.3.10 — 2026-12-24
- Viste di fronte e di spalle: fotogrammi di profilo riconosciuti (spalle strette rispetto alla riga e al riferimento) e rifatti
- Viste di profilo: soglia di simmetria più sensibile per i fotogrammi girati a tre quarti verso la camera
## V.0.3.9 — 2026-12-24
- Coerenza con il riferimento: luminosità per fasce (vita/pantaloncini, gambe) e larghezza della sagoma; i fotogrammi fuori soglia vengono rifatti
- Riga rifatta intera se più di metà è sbagliata; massimo 4 chiamate extra per personaggio
- Guida della riga di spalle costruita dai fotogrammi frontali già corretti (non dalla riga grezza)
- Prompt: colori dei vestiti identici al riferimento, numero sul davanti e sul retro
## V.0.3.8 — 2026-12-24
- La riga di spalle riceve la riga frontale come guida delle pose (passo e braccia), invece del solo prompt che non bastava
- Scontorno: le ombre a terra (verde scuro) diventano trasparenti; despill che conserva la luminosità (i bianchi con riflesso verde non ingrigiscono più)
## V.0.3.7 — 2026-12-24
- Prompt della camminata e della corsa: in ogni fotogramma un piede sollevato con il tallone alzato, gambe mai affiancate (la riga di spalle era ferma)
- Riferimento: niente ombra a terra sotto i piedi
## V.0.3.6 — 2026-12-24
- Controllo esteso a tutte le righe generate: nelle viste di fronte e di spalle un fotogramma con la testa molto più scura o più chiara della riga (capelli al posto del viso o viceversa) viene rifatto
## V.0.3.5 — 2026-12-24
- Prompt: vestiti e scarpe senza stemmi, toppe, emblemi o loghi, detto in positivo e accanto alla descrizione (FLUX non ha prompt negativo)
## V.0.3.4 — 2026-12-24
- Righe di profilo: riconoscimento dei fotogrammi frontali (sagoma simmetrica e spalle larghe rispetto alla riga), rigenerazione di quel solo fotogramma con un fotogramma buono come esempio; se fallisce, copia della stessa fase a metà ciclo
- Prompt: acconciatura, volume e lunghezza dei capelli identici al riferimento
- Stima: margine per un fotogramma rifatto per riga di profilo
## V.0.3.3 — 2026-12-24
- Prompt delle viste più rigidi; angolazione indicata per prima nel prompt
- Controllo della direzione nelle righe di profilo (viso chiaro / capelli scuri nella zona della testa), con specchiatura per fotogramma
- Costo FLUX.2 klein calibrato: fattore 2,3 sul listino (dashboard del 24/12: 1.370 neuroni contro ~660 stimati)
## V.0.3.2 — 2026-12-24
- Fondo "green screen" (magenta per personaggi verdi) e scontorno a chiave di colore con rimozione dell'alone
- Separazione dei fotogrammi: taglio nel punto con meno figura, rimozione dei pezzi delle figure vicine
- Prompt: figure distanziate, passo della camminata evidente anche di fronte e di spalle
## V.0.3.1 — 2026-12-24
- Servizio unico pronto per Render Free: REST, MCP su `/mcp` e pagina di prova `/debug`
- File restituiti nella risposta (base64, immagini MCP, ZIP temporaneo): il server online non li conserva
- Chiave di accesso obbligatoria (`GPVERSE_CHIAVE`) per generare e per MCP
- Prompt senza loghi o marchi
- Prova minima verificata il 24/12: FLUX.2 klein 4B risponde sul piano Free di Paolo (HTTP 200, 2,3 s)
## V.0.3.0 — GPverse Graphics Service (in sviluppo) · 2026-12-21
Ripartenza da zero sul ramo `graphics-service`: l'Atelier (app per umani) è archiviato nei rami `main` (V.0.1.0) e `v0.2.0`.
- Servizio headless con tre ingressi: **server MCP** (`mcp_server/`), **API REST** FastAPI con OpenAPI (`api/`), **CLI** (`python -m service.cli`)
- Tool **generate_character**: descrizione → riferimento a figura intera → righe di pose per ogni angolazione (con il riferimento come immagine guida) → scontorno → foglio sprite PNG + JSON (celle, ancora dei piedi, fps, angolazioni), ritratto, anteprima PNG e GIF, grezzi del modello, ricetta riproducibile
- Modello immagini: **FLUX.2 klein 4B** su Cloudflare Workers AI (licenza Apache 2.0), traduzione della descrizione con un piccolo modello di testo
- Coerenza: preset di stile, palette, seed, immagine di riferimento di stile
- **Spesa zero**: stima dei neuroni prima di ogni lavoro, tetto giornaliero 9.000/10.000, stop con messaggio chiaro se Cloudflare segnala quota esaurita o piano a pagamento; nessun ripiego su fornitori a pagamento
- Test: `tests/test_offline.py` (9, senza rete), `tests/test_accettazione.py` (calciatore, con il modello vero)
