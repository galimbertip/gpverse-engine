"""Scritte vettoriali: da un testo e un carattere libero (cartella caratteri/, licenza OFL) ai tracciati SVG, con crenatura vera."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb

CARTELLA = Path(__file__).parent / "caratteri"
# nome: (file, parole che lo richiamano, spaziatura in frazione di corpo, tutto maiuscolo)
CARATTERI = {
    "gioioso": ("lilita-one", "allegr cartoon giocos bambin cucciol dolc buff", .012, False),
    "sportivo": ("russo-one", "calcio sport squadra football soccer corsa gara campion torneo club fc", .02, True),
    "arcade": ("bungee", "arcade retr spazi robot ninja azione combatt battagl zombi", .01, True),
    "moderno": ("montserrat", "app azienda gestional tecnolog moderno minimal startup studio digital", .0, False),
    "fantasy": ("cinzel", "drag fantasy magi medieval cavalier regn castell legend mito grifon elf epic", .03, True),
    "pixel": ("press-start-2p", "pixel 8-bit 8bit 16-bit", .0, True),
    "morbido": ("fredoka", "morbid amic scuola natura animal cane gatto famigli", .005, False),
    "elegante": ("playfair-display", "elegant lusso moda vino ristorant gioiell hotel", .01, False),
}


@dataclass(frozen=True)
class Scritta:
    tracciato: str          # comandi SVG, origine nell'angolo in alto a sinistra dell'inchiostro
    larghezza: float
    altezza: float


class _Penna:
    def __init__(self):
        self.d, self.x, self.y, self.xs, self.ys = [], 0.0, 0.0, [], []

    def _p(self, p):
        x, y = p[0] + self.x, -(p[1] + self.y); self.xs.append(x); self.ys.append(y)
        return x, y

    def moveTo(self, p): self.d.append(("M", self._p(p)))
    def lineTo(self, p): self.d.append(("L", self._p(p)))
    def qCurveTo(self, *p): self.d.append(("Q", *map(self._p, p)))
    def curveTo(self, *p): self.d.append(("C", *map(self._p, p)))
    def closePath(self): self.d.append(("Z",))
    def endPath(self): pass


@lru_cache(maxsize=16)
def _carattere(file: str) -> hb.Font:
    return hb.Font(hb.Face(hb.Blob.from_file_path(str(CARTELLA / f"{file}.ttf"))))


def scegli_carattere(carattere: str, *testi: str) -> str:
    if carattere != "auto":
        return carattere
    t = " ".join(x for x in testi if x).lower().split()
    punti = {n: sum(p.startswith(r) for p in t for r in v[1].split()) for n, v in CARATTERI.items()}
    m = max(punti, key=punti.get)
    return m if punti[m] else "gioioso"


def scritta(testo: str, carattere: str, corpo: float, spazio: float | None = None) -> Scritta:
    file, _, sp, maiuscolo = CARATTERI[carattere]
    testo = testo.upper() if maiuscolo else testo
    f = _carattere(file); upem = f.face.upem; k = corpo / upem
    buf = hb.Buffer(); buf.add_str(testo); buf.guess_segment_properties(); hb.shape(f, buf, {"kern": True, "liga": False})
    manca = sorted({testo[i.cluster] for i in buf.glyph_infos if i.codepoint == 0})
    if manca:
        raise ValueError(f"il carattere '{carattere}' non ha questi segni: {' '.join(manca)}")
    pen = _Penna(); x = 0.0
    for i, p in zip(buf.glyph_infos, buf.glyph_positions):
        pen.x, pen.y = x + p.x_offset, p.y_offset
        f.draw_glyph_with_pen(i.codepoint, pen)
        x += p.x_advance + (sp if spazio is None else spazio) * upem
    if not pen.xs:
        raise ValueError("la scritta è vuota")
    x0, y0 = min(pen.xs), min(pen.ys)
    d = " ".join(c[0] + " ".join(f"{(a - x0) * k:.1f} {(b - y0) * k:.1f}" for a, b in c[1:]) for c in pen.d)
    return Scritta(d, (max(pen.xs) - x0) * k, (max(pen.ys) - y0) * k)


def dividi(testo: str, massimo: int = 12) -> list[str]:
    """Su due righe i nomi lunghi, nel punto che le rende più simili."""
    parole = testo.split()
    if len(testo) <= massimo or len(parole) < 2:
        return [" ".join(parole)]
    tagli = [(" ".join(parole[:i]), " ".join(parole[i:])) for i in range(1, len(parole))]
    return list(min(tagli, key=lambda t: max(map(len, t))))
