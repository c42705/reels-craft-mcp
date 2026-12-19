"""Pictograma ISOTYPE: una cuadrícula de personas que aparecen y se vuelven verdes."""

from __future__ import annotations

import math
from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board

ABOUT = "pictograma de personas que aparecen fila a fila y se destacan una a una"
WHEN = "muestra una proporción de un total con iconos de personas"
FIELDS = {"total": "number", "part": "number", "label": "text:60", "restLabel?": "text:40", "on?": "time"}
SAMPLE = {"total": 10, "part": 3, "label": "People who recycle", "restLabel": "People who don't", "on": 1.6}


def verify(p: Dict[str, Any]) -> List[str]:
    total, part, errors = p["total"], p["part"], []
    if not float(total).is_integer() or not 10 <= total <= 100:
        errors.append("total: usa un entero de 10 a 100")
    if not float(part).is_integer() or not 0 <= part <= total:
        errors.append("part: usa un entero de 0 a total")
    return errors


def _row(k: Board, name: str, kind: str, size, color: str, at, count: int, step: float, roundness: float = 0) -> int:
    layer = k.shape(name, kind, size, color, at)
    if roundness:
        k.set(layer, "contents/group/contents/rect/roundness", roundness)
    k.ec.run("layer.addShapeItem", layer=layer, kind="repeater")
    k.set(layer, "contents/repeater/copies", count)
    k.set(layer, "contents/repeater/transform/position", [step, 0])
    return layer


def build(k: Board, p: Dict[str, Any]) -> None:
    total, part = int(round(p["total"])), int(round(p["part"]))
    rows = math.ceil(total / 10)
    k.bg("ink", line="#1E2A44")
    big = k.label(f"0 of {total}", (540, 300), (860, 130), 110, WHITE, style="Black", name="TXT · Proporción")
    k.pop(big, 0.2)
    k.slide(k.label(p["label"], (540, 415), (860, 90), 42, "#C9D3E6", lines=2), 0.35, dy=40)
    top, bottom = 480, 1120
    row_h = (bottom - top) / rows
    col_w = 900 / 10
    s = min(64, row_h * 0.72)
    d, bw, bh = s * 0.36, s * 0.62, s * 0.5
    base, green = "#3A4A6B", k.b["accent"]
    green_start = p.get("on", min(k.d - 1.4, 0.4 + rows * 0.16 + 0.5))
    green_dur = max(0.1, min(2.5, k.d - 0.8 - green_start))
    step = green_dur / max(1, part)
    for r in range(rows):
        count = min(10, total - r * 10)
        x0 = 540 - count * col_w / 2 + col_w / 2
        y = top + (r + 0.5) * row_h
        row_on = 0.25 + r * 0.16
        for kind, size, cy, rnd in (("ellipse", (d, d), y - s * 0.28, 0), ("rounded", (bw, bh), y + s * 0.22, s * 0.22)):
            layer = _row(k, f"{'Cabeza' if kind == 'ellipse' else 'Cuerpo'} · fila {r + 1}", kind, size, base, (x0, cy), count, col_w, rnd)
            k.keys(layer, "contents/repeater/copies", [(row_on, 0), (row_on + 0.25, count)], ease=0)
        gcount = max(0, min(count, part - r * 10))
        if gcount:
            t0 = green_start + r * 10 * step
            for kind, size, cy, rnd in (("ellipse", (d, d), y - s * 0.28, 0), ("rounded", (bw, bh), y + s * 0.22, s * 0.22)):
                layer = _row(k, f"{'Cabeza verde' if kind == 'ellipse' else 'Cuerpo verde'} · fila {r + 1}", kind, size, green, (x0, cy), gcount, col_w, rnd)
                k.keys(layer, "contents/repeater/copies", [(t0, 0), (t0 + gcount * step, gcount)], ease=0)
    k.count(big, green_start, green_dur, 0, part, suffix=f" of {total}")
    if p.get("restLabel"):
        k.pop(k.dot("Clave · verde", (120, 1160), 26, green), green_start)
        k.slide(k.label(p["label"], (560, 1160), (820, 44), 34, WHITE, align="left"), green_start, dx=-40, dy=0)
        k.pop(k.dot("Clave · resto", (120, 1210), 26, base), green_start + 0.1)
        k.slide(k.label(p["restLabel"], (560, 1210), (820, 44), 34, GREY, align="left"), green_start + 0.1, dx=-40, dy=0)
    else:
        k.pop(k.dot("Clave · verde", (120, 1185), 26, green), green_start)
        k.slide(k.label(p["label"], (560, 1185), (820, 44), 34, WHITE, align="left"), green_start, dx=-40, dy=0)


def cues(p: Dict[str, Any]) -> List[Any]:
    return [(p.get("on", 2.0), "acierto")]
