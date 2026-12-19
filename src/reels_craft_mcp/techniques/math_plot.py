"""Mathematical curve plotter with axes, typed formula, moving tangent and key marks."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import MONO, WHITE, Board

ABOUT = "plano matemático con ejes, curva progresiva, tangente móvil y fórmula"
WHEN = "explica una función, crecimiento, límite, derivada o relación matemática"
FIELDS = {
    "title?": "text:45",
    "curve": ("linear", "exponential", "logistic", "quadratic", "decay", "sine"),
    "formula": "text:40",
    "xLabel": "text:20",
    "yLabel": "text:20",
    "marks[0-3]?": {"x": "number", "label": "text:18", "on?": "time"},
}
SAMPLE = {
    "title": "Compound Growth",
    "curve": "exponential",
    "formula": "f(x) = e^(k·x) - 1",
    "xLabel": "Time (years)",
    "yLabel": "Output Value",
    "marks": [
        {"x": 0.35, "label": "First signs", "on": 1.8},
        {"x": 0.82, "label": "Breakout", "on": 3.1},
    ],
}


def verify(p: Dict[str, Any]) -> List[str]:
    return [f"marks[{i}].x: usa un número entre 0 y 1" for i, m in enumerate(p.get("marks") or []) if not 0 <= m["x"] <= 1]


def _fn(kind: str, x: float) -> float:
    if kind == "linear":
        return 0.14 + 0.74 * x
    if kind == "exponential":
        return 0.08 + 0.86 * (math.exp(3.4 * x) - 1.0) / (math.exp(3.4) - 1.0)
    if kind == "logistic":
        s = lambda u: 1.0 / (1.0 + math.exp(-10.0 * (u - 0.5)))
        return 0.08 + 0.84 * (s(x) - s(0.0)) / (s(1.0) - s(0.0))
    if kind == "quadratic":
        return 0.1 + 0.84 * (x * x)
    if kind == "decay":
        return 0.08 + 0.86 * math.exp(-3.4 * x)
    return 0.5 + 0.36 * math.sin(2.4 * math.pi * x - 0.3)


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, curve = k.b["accent"], p["curve"]
    ox, oy, gx, gy = 175.0, 1080.0, 925.0, 490.0
    pw, ph = gx - ox, oy - gy

    k.bg("#0B1120", line="#15223B")
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 275), (860, 100), 60, WHITE, lines=2, style="Black"), 0.0, dy=-22, dur=0.35)

    fy = 370.0 if p.get("title") else 305.0
    fbox = k.box("Marco · fórmula", (540, fy), (760, 74), "#111C33", radius=16, stroke="#29406B", width=2.5)
    k.pop(fbox, 0.1)
    ftxt = k.label(p["formula"], (540, fy), (710, 56), 42, accent, font=MONO, style="Bold", name="TXT · Fórmula")
    k.ec.run("layer.applyTextPreset", layer=ftxt, preset="typewriter")
    k.keys(ftxt, "text/animators/animator/selectors/rangeSelector/start", [(0.25, 0), (1.1, 100)], ease=0)

    for j in range(1, 5):
        k.line(f"Guía X {j}", [(ox, oy - ph * j / 4), (gx, oy - ph * j / 4)], "#1B2C4A", 1.5)
        k.line(f"Guía Y {j}", [(ox + pw * j / 4, gy), (ox + pw * j / 4, oy)], "#1B2C4A", 1.5)

    k.arrow("Eje · Y", (ox, oy), (ox, gy - 20), "#CBD5E1", 5, at=0.05, dur=0.4, head=22)
    k.arrow("Eje · X", (ox, oy), (gx + 20, oy), "#CBD5E1", 5, at=0.1, dur=0.4, head=22)
    k.slide(k.label(p["yLabel"], (ox + 215, gy - 26), (380, 44), 34, "#93C5FD", align="left", style="Bold", name="TXT · Eje Y"), 0.25, dy=15)
    k.slide(k.label(p["xLabel"], ((ox + gx) / 2, oy + 58), (520, 46), 34, "#93C5FD", style="Bold", name="TXT · Eje X"), 0.3, dy=15)

    def pt(x: float) -> Tuple[float, float]:
        return ox + x * pw, oy - _fn(curve, x) * ph

    def ang(x: float) -> float:
        x0, x1 = max(0.0, x - 0.004), min(1.0, x + 0.004)
        p0, p1 = pt(x0), pt(x1)
        return math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))

    n_pts = 44
    xs = [i / (n_pts - 1) for i in range(n_pts)]
    cpts = [pt(x) for x in xs]
    draw_t0, draw_t1 = 0.65, 3.05
    line_id = k.line(f"Curva · {curve}", cpts, accent, 8, at=draw_t0, dur=draw_t1 - draw_t0, smooth=True)
    k.glow(line_id, accent, 22)

    tangent = k.box("Tangente", cpts[0], (240, 6), "#38BDF8", radius=3)
    k.glow(tangent, "#38BDF8", 16)
    dot = k.dot("Punto · tangente", cpts[0], 24, WHITE, stroke=accent, width=5)
    k.glow(dot, accent, 26)
    pos_keys = [(draw_t0 + (draw_t1 - draw_t0) * i / (n_pts - 1), [cpts[i][0], cpts[i][1]]) for i in range(n_pts)]
    ang_keys = [(draw_t0 + (draw_t1 - draw_t0) * i / (n_pts - 1), ang(xs[i])) for i in range(n_pts)]
    k.keys(tangent, "transform/position", pos_keys, ease=0)
    k.keys(tangent, "transform/rotation", ang_keys, ease=0)
    k.keys(dot, "transform/position", pos_keys, ease=0)
    k.show(tangent, draw_t0)
    k.show(dot, draw_t0)

    placed_y: List[Tuple[float, float]] = []
    for i, m in enumerate(p.get("marks") or []):
        mx, my = pt(float(m["x"]))
        on = m.get("on", draw_t0 + (draw_t1 - draw_t0) * float(m["x"]) + 0.1)
        k.line(f"Marca · guía {i + 1}", [(mx, oy), (mx, my)], "#64748B", 3, at=on, dur=0.25, dash=(10, 8))
        k.pop(k.dot(f"Marca · punto {i + 1}", (mx, my), 20, "#FF6B6B", stroke=WHITE, width=3.5), on + 0.05)
        ly = my - 58 if my > gy + 110 else my + 58
        if any(abs(mx - ox2) < 230 and abs(ly - oy2) < 58 for ox2, oy2 in placed_y):
            ly = my + 58 if ly < my else my - 58
        lx = max(ox + 125, min(gx - 115, mx))
        placed_y.append((lx, ly))
        k.pop(k.box(f"Marca · caja {i + 1}", (lx, ly), (245, 48), "#0F1B33", radius=12, stroke="#FF6B6B", width=2.5), on + 0.1)
        k.show(k.label(m["label"], (lx, ly), (225, 42), 34, WHITE, style="Bold", name=f"TXT · {m['label']}"), on + 0.12)
