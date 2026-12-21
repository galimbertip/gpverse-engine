"""TEST DI ACCETTAZIONE (usa il modello vero e un po' di quota gratuita, ~450 neuroni).

    python -m pytest -q -s tests/test_accettazione.py

Richiede CF_ACCOUNT_ID e CF_API_TOKEN. Il controllo automatico verifica che l'immagine sia ricca
di dettaglio (non poche forme a tinta unita) e che il foglio sia completo; il giudizio finale
"si riconosce un calciatore" è visivo: guarda output/<id>/anteprima.png.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from service.config import CONFIG  # noqa: E402

DESCRIZIONE = "calciatore alto e magro, pelle olivastra, capelli ricci neri, barba, maglia a strisce bianconere numero 10"


def ricchezza(img: Image.Image) -> dict:
    a = np.array(img.convert("RGBA"))
    px = a[a[..., 3] > 128][:, :3]
    colori = len(np.unique((px // 4).astype(np.uint32) @ np.array([1 << 16, 1 << 8, 1], dtype=np.uint32)))
    g = np.abs(np.diff(a[..., :3].astype(int).sum(-1), axis=1))
    return {"colori_distinti": int(colori), "pixel_figura": int(len(px)), "bordi_morbidi": float((g[(g > 0) & (g < 60)]).size / max(1, (g > 0).sum()))}


@pytest.mark.skipif(not CONFIG.pronta(), reason="servono CF_ACCOUNT_ID e CF_API_TOKEN")
def test_calciatore():
    from service.character import generate_character
    from service.models import RichiestaPersonaggio
    r = generate_character(RichiestaPersonaggio(descrizione=DESCRIZIONE, stile="cartoon", angolazioni=4, fotogrammi=4, animazione="camminata", seed=10))
    rif = Image.open(r.riferimento.percorso)
    m = ricchezza(rif)
    print("\nriferimento:", r.riferimento.percorso, m)
    print("anteprima:", r.anteprima.percorso, "\nneuroni:", r.metadati["generazione"]["neuroni"], "quota rimasta:", r.quota["neuroni_rimasti"])
    # una figura fatta di capsule e box a tinta unita ha poche decine di colori e bordi netti
    assert m["colori_distinti"] > 800, "troppo pochi colori: sembra grafica geometrica"
    assert m["bordi_morbidi"] > 0.5, "transizioni troppo nette: sembra grafica geometrica"
    sheet = Image.open(r.sprite_sheet.percorso)
    cw = r.metadati["foglio"]["cella"]["w"]
    vuote = [(x, y) for y in range(4) for x in range(4) if sheet.crop((x * cw, y * cw, (x + 1) * cw, (y + 1) * cw)).getchannel("A").getbbox() is None]
    assert not vuote, f"celle vuote nel foglio: {vuote}"
