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


def _cols(total: int) -> int:
    if total <= 10:
        return 5
    if total <= 24:
        return 6
    if total <= 40:
        return 8
    return 10


def _row(k: Board, name: str, kind: str, size, color: str, at, count: int, step: float, roundness: float = 0) -> int:
    layer = k.shape(name, kind, size, color, at)
    if roundness:
        k.set(layer, "contents/group/contents/rect/roundness", roundness)
    k.ec.run("layer.addShapeItem", layer=layer, kind="repeater")
    k.set(layer, "contents/repeater/copies", count)
    k.set(layer, "contents/repeater/transform/position", [step, 0])
    return layer


def _person_parts(s: float):
    return (
        ("Cabeza", "ellipse", (s * 0.27, s * 0.27), -s * 0.35, 0),
        ("Torso", "rounded", (s * 0.46, s * 0.38), s * 0.01, s * 0.15),
        ("Piernas", "rounded", (s * 0.28, s * 0.34), s * 0.29, s * 0.06),
    )


def build(k: Board, p: Dict[str, Any]) -> None:
    total, part = int(round(p["total"])), int(round(p["part"]))
    cols = _cols(total)
    rows = math.ceil(total / cols)
    k.bg("ink", line="#1E2A44")
    big = k.label(f"0 of {total}", (540, 300), (860, 165), 144, WHITE, style="Black", name="TXT · Proporción")
    k.pop(big, 0.2)
    k.slide(k.label(p["label"], (540, 425), (860, 96), 44, "#C9D3E6", lines=2), 0.35, dy=36)
    top, bottom = 500, 1105
    row_h = (bottom - top) / rows
    col_w = 880 / cols
    s = min(col_w * 0.88, row_h * 0.82)
    base, green = "#3A4A6B", k.b["accent"]
    green_start = p.get("on", min(k.d - 1.4, 0.4 + rows * 0.14 + 0.5))
    green_dur = max(0.1, min(2.4, k.d - 0.8 - green_start))
    step = green_dur / max(1, part)
    parts = _person_parts(s)
    for r in range(rows):
        count = min(cols, total - r * cols)
        x0 = 540 - count * col_w / 2 + col_w / 2
        y = top + (r + 0.5) * row_h
        row_on = 0.25 + r * min(0.14, 0.7 / max(1, rows))
        for tag, kind, size, dy, rnd in parts:
            layer = _row(k, f"{tag} · fila {r + 1}", kind, size, base, (x0, y + dy), count, col_w, rnd)
            k.keys(layer, "contents/repeater/copies", [(row_on, 0), (row_on + 0.24, count)], ease=0)
        gcount = max(0, min(count, part - r * cols))
        if gcount:
            t0 = green_start + r * cols * step
            for tag, kind, size, dy, rnd in parts:
                layer = _row(k, f"{tag} verde · fila {r + 1}", kind, size, green, (x0, y + dy), gcount, col_w, rnd)
                k.keys(layer, "contents/repeater/copies", [(t0, 0), (t0 + gcount * step, gcount)], ease=0)
    k.count(big, green_start, green_dur, 0, part, suffix=f" of {total}")
    if p.get("restLabel"):
        k.pop(k.dot("Clave · verde", (118, 1150), 28, green), green_start)
        k.slide(k.label(p["label"], (564, 1150), (824, 46), 36, WHITE, align="left"), green_start, dx=-36, dy=0)
        k.pop(k.dot("Clave · resto", (118, 1205), 28, base), green_start + 0.1)
        k.slide(k.label(p["restLabel"], (564, 1205), (824, 46), 36, GREY, align="left"), green_start + 0.1, dx=-36, dy=0)
    else:
        k.pop(k.dot("Clave · verde", (118, 1175), 28, green), green_start)
        k.slide(k.label(p["label"], (564, 1175), (824, 46), 36, WHITE, align="left"), green_start, dx=-36, dy=0)


def cues(p: Dict[str, Any]) -> List[Any]:
    return [(p.get("on", 2.0), "acierto")]
