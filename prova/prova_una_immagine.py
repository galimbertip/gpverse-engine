#!/usr/bin/env python3
"""GPverse Graphics Service — PROVA MINIMA: una sola immagine con Cloudflare Workers AI.

Cosa fa: chiede a FLUX.2 klein 4B UNA immagine del calciatore di prova e la salva accanto allo
script. Non usa nient'altro del servizio e non installa nulla (solo Python 3 standard).

Il token NON viene salvato da nessuna parte: lo script lo chiede a schermo con inserimento
nascosto (oppure lo legge dalla variabile d'ambiente CF_API_TOKEN se l'hai impostata tu).

Uso:   python3 prova_una_immagine.py
       python3 prova_una_immagine.py --modello schnell     (seconda prova facoltativa con FLUX.1 schnell)
"""
import argparse
import base64
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

PROMPT = ("Full body character design of a tall slim male soccer player with olive skin, curly black hair and a short black beard, "
          "wearing a black and white vertical striped jersey with the number 10, black shorts, white socks and black soccer boots, "
          "standing in a neutral pose, front view, entire figure visible from head to boots, centered, "
          "2D game character art, clean bold outlines, flat cel shading, vibrant colors, "
          "isolated on a plain pure white background, no text, no watermark, no logos, no brand marks, plain unbranded clothing and shoes")
MODELLI = {"klein": "@cf/black-forest-labs/flux-2-klein-4b", "schnell": "@cf/black-forest-labs/flux-1-schnell"}
W, H, SEED = 768, 1024, 10


def multipart(campi: dict) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    corpo = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in campi.items())
    return corpo + f"--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modello", choices=MODELLI, default="klein")
    a = ap.parse_args()
    print("GPverse Graphics Service · prova minima (1 immagine)\n")
    account = os.environ.get("CF_ACCOUNT_ID") or input("ID account Cloudflare: ").strip()
    token = os.environ.get("CF_API_TOKEN") or getpass.getpass("Token API Cloudflare (non si vede mentre scrivi, non viene salvato): ").strip()
    if not account or not token:
        print("Servono ID account e token."); return 1
    modello = MODELLI[a.modello]
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{modello}"
    if a.modello == "klein":
        corpo, tipo = multipart({"prompt": PROMPT, "width": W, "height": H, "seed": SEED})
    else:
        corpo, tipo = json.dumps({"prompt": PROMPT, "steps": 4, "seed": SEED}).encode(), "application/json"
    req = urllib.request.Request(url, data=corpo, method="POST", headers={"Authorization": f"Bearer {token}", "Content-Type": tipo})
    print(f"Chiedo 1 immagine a {modello} ({'768×1024' if a.modello == 'klein' else '1024×1024'})…")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            stato, dati = r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        stato, testo = e.code, e.read().decode(errors="replace")
        try:
            dati = json.loads(testo)
        except json.JSONDecodeError:
            dati = {"errors": [{"message": testo[:500]}]}
    except urllib.error.URLError as e:
        print(f"\nNon riesco a raggiungere Cloudflare: {e.reason}"); return 1
    secondi = time.time() - t0
    qui = Path(__file__).resolve().parent
    rapporto = {"modello": modello, "stato_http": stato, "secondi": round(secondi, 1), "errori": dati.get("errors"), "prompt": PROMPT, "seed": SEED}
    if stato == 200 and dati.get("success", True) and (dati.get("result") or {}).get("image"):
        out = qui / f"prova_calciatore_{a.modello}.png"
        out.write_bytes(base64.b64decode(dati["result"]["image"]))
        print(f"\n✔ RIUSCITO in {secondi:.1f} s → {out}")
        print("  Ora apri l'immagine e controlla la dashboard Cloudflare: Workers AI, neuroni usati oggi.")
        rapporto["file"] = str(out)
    else:
        codici = " ".join(str(e.get("code")) for e in dati.get("errors") or [])
        print(f"\n✘ NON riuscito (HTTP {stato}) {json.dumps(dati.get('errors'), ensure_ascii=False)}")
        if stato == 403 and "5035" in codici:
            print("  → Il modello richiede il piano a pagamento: NON passare a Workers Paid. Dimmelo e scegliamo un altro modello.")
        elif stato in (401, 403):
            print("  → Token o ID account non validi, o token senza permesso Workers AI.")
        elif stato == 429:
            print("  → Quota gratuita di oggi finita o troppe richieste: riprova dopo l'01:00 (00:00 UTC).")
    (qui / f"prova_risposta_{a.modello}.json").write_text(json.dumps(rapporto, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"  Dettagli (senza token) in prova_risposta_{a.modello}.json")
    return 0 if "file" in rapporto else 2


if __name__ == "__main__":
    sys.exit(main())
