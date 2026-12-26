"""Monta il gioco in un solo file: python giochi/notte-allo-stadio/costruisci.py  ->  index.html (non si modifica a mano: si cambia modello.html)."""
import base64
import io
import math
import sys
from pathlib import Path

from PIL import Image

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent.parent))
from service.bozza_animale import smonta  # noqa: E402


def webp(i, **come):
    b = io.BytesIO(); i.save(b, "WEBP", alpha_quality=100, **come)
    return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()


def apri(nome, modo="RGBA"):
    return Image.open(QUI / "disegni" / f"{nome}.png").convert(modo)


h = (QUI / "modello.html").read_text(encoding="utf-8")
for n in ("lontano", "medio", "vicino", "corsa", "fermo", "cane", "caneFermo", "drago", "tiro", "esulta"):
    i = apri(n)
    if n == "fermo":
        i = i.crop(i.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox())
    h = h.replace(f"@@{n}@@", webp(i, lossless=n in ("lontano", "vicino"), quality=93, method=5))
h = h.replace("@@copertina@@", webp(apri("copertina", "RGB"), quality=86, method=6))
t = apri("titolo"); h = h.replace("@@titolo@@", webp(t.crop(t.getchannel("A").getbbox()), quality=90, method=6))
# misura del cane fermo uguale a quella del cane che corre: distanza spalla-anca
r = apri("caneFermo"); z = smonta(r); u = math.dist(z.spalla, z.anca) * max(1, max(r.size) / 600)
h = h.replace("@@SCALA@@", str(round(200 / u, 4))).replace("@@CENTRO@@", str(round((z.spalla[0] + z.anca[0]) / 2 / z.corpo.width, 3)))
assert "@@" not in h
(QUI / "index.html").write_text(h, encoding="utf-8"); print(len(h))
