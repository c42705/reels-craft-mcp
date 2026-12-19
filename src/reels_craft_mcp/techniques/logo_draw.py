"""Vector brand mark: construction guides fade while strokes draw and colored fill pieces assemble."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board, soft

ABOUT = "logotipo vectorial con guías de construcción, trazado de contornos y piezas de color"
WHEN = "presenta una marca, un producto o una insignia visual con identidad"
FIELDS = {
    "text": "text:12",
    "shape": ("hexagon", "circle", "spark", "infinity", "arrow"),
    "tagline?": "text:42",
}
SAMPLE = {
    "text": "AURAFLOW",
    "shape": "spark",
    "tagline": "Autonomous workflow studio",
}
CYAN, CX, CY = "#4CC9F0", 540.0, 565.0


def _reg(n: int, r: float, rot: float = 0.0) -> List[List[float]]:
    return [[CX + r * math.cos(rot + 2 * math.pi * i / n), CY + r * math.sin(rot + 2 * math.pi * i / n)] for i in range(n)]


def _lemniscate(a: float, steps: int = 36, t0: float = 0.0, t1: float = 2 * math.pi) -> List[List[float]]:
    pts = []
    for i in range(steps):
        t = t0 + (t1 - t0) * i / (steps - 1 if t1 - t0 < 6.2 else steps)
        d = 1 + math.sin(t) ** 2
        pts.append([CX + a * math.cos(t) / d, CY + a * math.sin(t) * math.cos(t) / d])
    return pts


def _piece(k: Board, name: str, pts: Sequence[Sequence[float]], color: str, at: float, dx: float = 0, dy: float = 0) -> int:
    lyr = k.line(name, pts, color, 2, closed=True, fill=color)
    k.slide(lyr, at, dx=dx, dy=dy, dur=0.45)
    return lyr


def _draw_symbol(k: Board, shape: str, accent: str) -> None:
    c = (CX, CY)
    if shape == "hexagon":
        out = _reg(6, 185, -math.pi / 2)
        k.line("Trazo · Hexágono exterior", out, WHITE, 8, at=0.65, dur=0.7, closed=True)
        k.line("Trazo · Hexágono interior", _reg(6, 105, -math.pi / 6), WHITE, 5, at=0.95, dur=0.55, closed=True)
        cols = (accent, CYAN, WHITE)
        for i, idx in enumerate((0, 2, 4)):
            p0, p1, p2, p3 = [CX, CY], out[idx], out[(idx + 1) % 6], out[(idx + 2) % 6]
            ang = -math.pi / 2 + idx * math.pi / 3 + math.pi / 3
            _piece(k, f"Pieza · {i + 1}", [p0, p1, p2, p3], cols[i], 1.55 + i * 0.22, 95 * math.cos(ang), 95 * math.sin(ang))
    elif shape == "circle":
        k.line("Trazo · Aro exterior", k.arc(c, 185, 0, 360, 28), WHITE, 8, at=0.65, dur=0.7, closed=True, smooth=True)
        k.line("Trazo · Aro interior", k.arc(c, 92, 0, 360, 22), WHITE, 5, at=0.95, dur=0.55, closed=True, smooth=True)
        for i, (a0, a1, col, off) in enumerate(((210, 30, accent, (-80, -40)), (30, 210, CYAN, (80, 40)))):
            arc = k.line(f"Pieza · Arco {i + 1}", k.arc(c, 140, a0, a1, 18), col, 72, at=1.55 + i * 0.22, dur=0.45, smooth=True)
            k.slide(arc, 1.55 + i * 0.22, dx=off[0], dy=off[1], dur=0.45)
        k.pop(k.dot("Pieza · Núcleo", c, 96, WHITE), 2.05)
    elif shape == "spark":
        pts = [[CX + (195 if i % 2 == 0 else 56) * math.cos(-math.pi / 2 + i * math.pi / 4),
                CY + (195 if i % 2 == 0 else 56) * math.sin(-math.pi / 2 + i * math.pi / 4)] for i in range(8)]
        k.line("Trazo · Destello", pts, WHITE, 8, at=0.65, dur=0.75, closed=True)
        cols = (accent, CYAN, accent, WHITE)
        for i in range(4):
            a = -math.pi / 2 + i * math.pi / 2
            kite = [[CX, CY], pts[(2 * i - 1) % 8], pts[2 * i], pts[(2 * i + 1) % 8]]
            _piece(k, f"Pieza · Pétalo {i + 1}", kite, cols[i], 1.55 + i * 0.16, 100 * math.cos(a), 100 * math.sin(a))
    elif shape == "infinity":
        k.line("Trazo · Infinito", _lemniscate(215), WHITE, 8, at=0.65, dur=0.85, closed=True, smooth=True)
        for i, (t0, t1, col, dx) in enumerate(((math.pi / 2, 1.5 * math.pi, accent, -90), (-math.pi / 2, math.pi / 2, CYAN, 90))):
            seg = k.line(f"Pieza · Lazo {i + 1}", _lemniscate(215, 22, t0, t1), col, 46, at=1.6 + i * 0.25, dur=0.5, smooth=True)
            k.slide(seg, 1.6 + i * 0.25, dx=dx, dur=0.45)
        k.pop(k.dot("Pieza · Centro", c, 54, WHITE), 2.15)
    else:
        poly = [[CX - 155, CY + 85], [CX + 35, CY - 105], [CX - 25, CY - 150], [CX + 165, CY - 165],
                [CX + 150, CY + 25], [CX + 105, CY - 35], [CX - 85, CY + 155]]
        k.line("Trazo · Flecha", poly, WHITE, 8, at=0.65, dur=0.75, closed=True)
        _piece(k, "Pieza · Ala A", [[CX - 155, CY + 85], [CX + 35, CY - 105], [CX + 70, CY - 70], [CX - 120, CY + 120]], CYAN, 1.55, -80, 80)
        _piece(k, "Pieza · Ala B", [[CX - 120, CY + 120], [CX + 70, CY - 70], [CX + 105, CY - 35], [CX - 85, CY + 155]], accent, 1.78, -60, 60)
        _piece(k, "Pieza · Punta", [[CX - 25, CY - 150], [CX + 165, CY - 165], [CX + 150, CY + 25], [CX + 35, CY - 105]], WHITE, 2.02, 70, -70)


def build(k: Board, p: Dict[str, Any]) -> None:
    accent = k.b["accent"]
    k.bg("brand", line="#18243C")

    guides: List[int] = []
    guides.append(k.line("Guía · Círculo ext", k.arc((CX, CY), 235, 0, 360, 28), "#5B74A6", 2, at=0.0, dur=0.5, closed=True, smooth=True, dash=(10, 8)))
    guides.append(k.line("Guía · Círculo int", k.arc((CX, CY), 134, 0, 360, 24), "#5B74A6", 2, at=0.1, dur=0.45, closed=True, smooth=True, dash=(8, 8)))
    for j, pts in enumerate(([(160, CY), (920, CY)], [(CX, 270), (CX, 860)], [(275, 300), (805, 830)], [(805, 300), (275, 830)])):
        guides.append(k.line(f"Guía · Eje {j + 1}", pts, "#5B74A6", 2, at=0.08 + j * 0.06, dur=0.4, dash=(8, 8)))
    for g in guides:
        k.set(g, "transform/opacity", 80)
        k.fade(g, 3.1, dur=0.6, to=0, frm=80)

    _draw_symbol(k, p["shape"], accent)

    word = k.label(p["text"].upper(), (CX, 920), (890, 175), 128, WHITE, style="Black")
    k.slide(word, 2.45, dy=36, dur=0.4)
    bar = k.box("Separador · Marca", (CX, 1020), (360, 8), accent, radius=4)
    k.grow(bar, 2.75, 0.4, axis="x")
    if p.get("tagline"):
        tag = k.label(p["tagline"], (CX, 1095), (860, 80), 48, soft(WHITE, "#0B1120", 0.3), style="Medium", lines=2)
        k.slide(tag, 3.0, dy=26, dur=0.35)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    return [(0.1, "entrada"), (0.65, "brillo"), (1.55, "clic"), (2.45, "tarjeta"), (3.0, "acierto")]
