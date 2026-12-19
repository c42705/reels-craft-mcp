"""Simulación estadística: histograma con forma de campana, curva y marcador."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board

ABOUT = "simulación estadística con histograma en forma de campana, curva y marcador"
WHEN = "muestra cómo se distribuyen muchos resultados alrededor de una media"
FIELDS = {"axisLabel": "text:30", "mark?": "number", "markLabel?": "text:24", "on?": "time"}
SAMPLE = {"axisLabel": "Test score", "mark": 1.0, "markLabel": "Goal", "on": 0.4}
BINS, LO, HI = 21, -3.0, 3.0


def verify(p: Dict[str, Any]) -> List[str]:
    errors = []
    if p.get("mark") is not None and not LO <= p["mark"] <= HI:
        errors.append(f"mark: usa un valor entre {LO:g} y {HI:g}")
    if p.get("markLabel") and p.get("mark") is None:
        errors.append("markLabel: necesita mark")
    return errors


def build(k: Board, p: Dict[str, Any]) -> None:
    on = p.get("on", 0.4)
    k.bg("ink", line="#1E2A44")
    rng = random.Random(42)
    counts = [0] * BINS
    for _ in range(400):
        idx = int((rng.gauss(0, 1) - LO) / (HI - LO) * BINS)
        if 0 <= idx < BINS:
            counts[idx] += 1
    top_count = max(counts) or 1
    base, max_h = 1060, 560
    x0, width = 90, 900
    bw = width / BINS
    order = list(range(BINS))
    random.Random(7).shuffle(order)
    step = min(0.12, max(0.02, (k.d - 1.8 - on) / max(1, BINS - 1)))
    for rank, idx in enumerate(order):
        h = max(6, max_h * counts[idx] / top_count)
        x = x0 + (idx + 0.5) * bw
        bar = k.box(f"Barra · {idx + 1}", (x, base - h / 2), (bw - 4, h), "#4CC9F0", radius=6)
        k.grow(bar, on + rank * step, 0.35, axis="y")
    curve_on = on + min(1.4, (k.d - on) * 0.3)
    pts = [[x0 + (LO + (HI - LO) * i / 60 - LO) / (HI - LO) * width, base - max_h * 0.95 * math.exp(-(LO + (HI - LO) * i / 60) ** 2 / 2)] for i in range(61)]
    k.line("Curva · campana", pts, k.b["accent"], 10, at=curve_on, dur=1.1, smooth=True)
    k.line("Eje", [(x0, base), (x0 + width, base)], GREY, 4, at=0.2, dur=0.4)
    for xv, lab in ((LO, f"{LO:g}"), (0, "0"), (HI, f"{HI:g}")):
        k.show(k.label(lab, (x0 + (xv - LO) / (HI - LO) * width, base + 45), (120, 40), 34, GREY), 0.4)
    k.slide(k.label(p["axisLabel"], (540, 1180), (860, 60), 44, WHITE, style="Bold"), 0.5, dy=40)
    if p.get("mark") is not None:
        mark = p["mark"]
        mx = x0 + (mark - LO) / (HI - LO) * width
        marker_on = on + min(1.8, (k.d - on) * 0.45)
        k.line("Marcador", [(mx, base), (mx, base - max_h - 20)], "#FFD166", 6, at=marker_on, dur=0.4, dash=(18, 12))
        lx = min(max(mx, 210), 870)
        k.pop(k.label(p.get("markLabel") or f"{mark:g}", (lx, base - max_h - 60), (240, 60), 40, "#FFD166", style="Black"), marker_on + 0.3)


def cues(p: Dict[str, Any]) -> List[Any]:
    on = p.get("on", 0.4)
    return [(on, "barrido")] + ([(on + 1.8, "golpe")] if p.get("mark") is not None else [])
