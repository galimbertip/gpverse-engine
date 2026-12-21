# Prova minima — 1 immagine (dal tuo PC Linux Mint)

Serve solo a capire tre cose: il modello funziona sul tuo account Free? Quanti neuroni consuma davvero? Il calciatore si riconosce?
Non installa niente e non salva il token da nessuna parte.

## 1. Crea un token dedicato (2 minuti, nel browser)
1. Vai su dash.cloudflare.com → in alto a destra icona profilo → **My Profile → API Tokens → Create Token**.
2. Scegli il modello **"Workers AI"** (oppure "Custom token" con un solo permesso: *Account → Workers AI → Read* ed *Edit*).
3. In *Account Resources* seleziona solo il tuo account. Se vuoi, metti una scadenza (TTL) di qualche giorno.
4. **Create Token** → copia il token. Non incollarlo in chat, in un file del progetto o in un messaggio.
5. Annota l'**Account ID**: è nella home della dashboard, colonna di destra ("Account ID"). Non è un segreto.

Non serve carta e non serve attivare Workers Paid. Se Cloudflare ti chiede di passare a un piano a pagamento, fermati.

## 2. Lancia la prova
Apri un terminale nella cartella dove hai scaricato `prova_una_immagine.py`:

```bash
python3 prova_una_immagine.py
```

Ti chiede l'Account ID (visibile) e poi il token (**non si vede mentre lo incolli**: è normale). Premi Invio.

## 3. Cosa mi mandi
- l'immagine `prova_calciatore_klein.png` (o mi dici cosa vedi);
- il file `prova_risposta_klein.json`: contiene stato, tempo ed eventuali errori, **non** il token;
- dalla dashboard → **AI → Workers AI**: i neuroni usati oggi, prima e dopo la prova.

Facoltativo, solo se klein fallisce o per confronto: `python3 prova_una_immagine.py --modello schnell`.

## Se qualcosa va storto
| Messaggio | Significa | Cosa fare |
|---|---|---|
| HTTP 403 con codice 5035 / "paid" | il modello non è nel piano Free | **non** fare upgrade, dimmelo |
| HTTP 401 / 403 | token o Account ID sbagliati, o token senza permesso Workers AI | ricrea il token |
| HTTP 429 | quota del giorno finita o troppe richieste | riprova dopo l'01:00 italiana |

Finita la prova puoi revocare il token (My Profile → API Tokens → Roll/Delete). Per il servizio vero ne creeremo un altro.
