"""Drago di prova disegnato a mano: collo e coda lunghi, corna, creste. Serve a provare la bozza senza spendere neuroni."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw


def drago(coda_a_terra: bool = False, W: int = 1000, H: int = 640) -> Image.Image:
    k = 2; im = Image.new("RGBA", (W * k, H * k)); d = ImageDraw.Draw(im)
    nero, corpo, scuro, chiaro = (38, 22, 26, 255), (176, 44, 38, 255), (128, 30, 30, 255), (236, 190, 110, 255)

    def tubo(punti, col, bordo=True):
        p = np.array(punti, float); t = np.linspace(0, len(p) - 1, 260)
        q = np.stack([np.interp(t, range(len(p)), p[:, i]) for i in range(3)], 1)
        for i in range(3):
            q[:, i] = np.convolve(np.pad(q[:, i], 20, "edge"), np.ones(41) / 41, "valid")
        for g in ((0, 1) if bordo else (1,)):
            for x, y, r in q:
                r = r + 3 if g == 0 else r
                d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=nero if g == 0 else col)
    fine = (980, 596, 6) if coda_a_terra else (985, 330, 5)
    tubo([(395, 350, 30), (380, 480, 22), (392, 560, 17), (380, 610, 17), (352, 616, 14)], scuro)
    tubo([(610, 370, 44), (570, 470, 27), (612, 540, 17), (590, 608, 17), (562, 616, 14)], scuro)
    for x, y in ((250, 175), (290, 215), (330, 250), (400, 268), (470, 276), (540, 276), (610, 280), (680, 310), (745, 360), (800, 400)):
        d.polygon([((x - 16) * k, (y + 16) * k), ((x + 14) * k, (y - 26) * k), ((x + 22) * k, (y + 18) * k)], fill=chiaro, outline=nero, width=5)
    tubo([(640, 350, 66), (740, 410, 40), (840, 470 if coda_a_terra else 450, 26), (920, 560 if coda_a_terra else 420, 15), fine], corpo)
    tubo([(200, 150, 36), (260, 210, 40), (320, 290, 56), (400, 345, 74), (520, 350, 72), (630, 350, 76)], corpo)
    tubo([(330, 345, 14), (400, 398, 18), (520, 404, 16), (580, 400, 12)], chiaro, False)
    for a, b in (((205, 115), (285, 60)), ((190, 112), (250, 45))):
        d.line([tuple(v * k for v in a), tuple(v * k for v in b)], fill=nero, width=34); d.line([tuple(v * k for v in a), tuple(v * k for v in b)], fill=chiaro, width=20)
    tubo([(195, 145, 40), (150, 158, 32), (95, 172, 22), (60, 176, 18)], corpo)
    d.ellipse((160 * k, 128 * k, 182 * k, 150 * k), fill=(250, 220, 70, 255), outline=nero, width=5); d.line([(50 * k, 184 * k), (140 * k, 182 * k)], fill=nero, width=6)
    tubo([(425, 345, 40), (420, 470, 26), (436, 555, 20), (424, 608, 19), (392, 615, 15)], corpo)
    tubo([(655, 365, 56), (625, 470, 34), (678, 540, 20), (656, 606, 19), (624, 615, 15)], corpo)
    im = im.resize((W, H), Image.LANCZOS)
    return im.crop(im.getbbox())
