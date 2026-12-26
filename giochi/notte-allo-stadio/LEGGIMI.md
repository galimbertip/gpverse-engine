# Notte allo stadio
Gioco di calcio 2D in un solo file HTML. Tutti i disegni sono stati creati con GPverse Graphics Service.

- `modello.html`: il gioco (codice e aspetto); è il file da modificare
- `disegni/`: sfondo a tre livelli, giocatore (corsa, tiro, esultanza), cane, drago, copertina e titolo
- `costruisci.py`: monta tutto in `index.html`, che si apre con un doppio clic (servono Pillow e numpy, vedi `requirements.txt`)
- `prove/`: controlli automatici con Playwright (`node prove/partita.js`, dopo aver costruito); gli scatti finiscono in `prove/scatti/`

Comandi: frecce o WASD per correre, spazio per tirare; sul telefono leva e pulsante Tira.
