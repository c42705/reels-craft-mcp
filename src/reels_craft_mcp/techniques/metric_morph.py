"""Los mismos datos cambian de columnas a línea y a círculos proporcionales sin cortes."""

from __future__ import annotations

import math
from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import WHITE, Board

ABOUT = "los mismos datos pasan de columnas a línea y a círculos proporcionales"
WHEN = "muestra la misma serie de datos en distintas formas"
FIELDS = {
    "items[3-5]": {"label": "text:14", "value": "number"},
    "stages[2-3]": {"as": ("columns", "line", "circles"), "on?": "time"},
}
SAMPLE = {
    "items": [
        {"label": "Speed", "value": 42},
        {"label": "Quality", "value": 68},
        {"label": "Cost", "value": 35},
        {"label": "Reach", "value": 80},
    ],
    "stages": [{"as": "columns", "on": 0.4}, {"as": "line", "on": 2.2}, {"as": "circles", "on": 4.0}],
}
PALETTE = ("#4CC9F0", "#F4A261", "#9B5DE5", "#E5383B", "#2A9D8F")


def verify(p: Dict[str, Any]) -> List[str]:
    return ["items: usa cifras positivas"] if any(it["value"] <= 0 for it in p["items"]) else []


def _targets(items: List[Dict[str, Any]], stages: List[Dict[str, Any]]):
    n = len(items)
    max_val = max(it["value"] for it in items)
    xs = [90 + (i + 0.5) * 900 / n for i in range(n)]
    base, max_h = 1080, 560
    col_w = min(120, (900 / n) * 0.55)
    max_r = min(120, (900 / n) * 0.42)
    out = []
    for st in stages:
        kind, row = st["as"], []
        for i, it in enumerate(items):
            v = it["value"]
            if kind == "columns":
                h = max(20, max_h * v / max_val)
                row.append(([col_w, h], [xs[i], base - h / 2], min(14, h / 2), [xs[i], base - h - 40]))
            elif kind == "line":
                y = base - max_h * v / max_val
                row.append(([44, 44], [xs[i], y], 22, [xs[i], y - 45]))
            else:
                r = max(20, max_r * math.sqrt(v / max_val))
                row.append(([2 * r, 2 * r], [xs[i], 800], r, [xs[i], 800]))
        out.append(row)
    return out


def build(k: Board, p: Dict[str, Any]) -> None:
    items, stages = p["items"], p["stages"]
    n = len(items)
    ons = [st.get("on", 0.3 + i * (k.d - 2.0) / max(1, len(stages) - 1)) for i, st in enumerate(stages)]
    k.bg("ink", line="#1E2A44")
    targets = _targets(items, stages)
    k.line("Base", [(90, 1080), (990, 1080)], "#2E4A7A", 4, at=0.2, dur=0.4)
    for i, st in enumerate(stages):
        if st["as"] == "line":
            line = k.line("Línea · datos", [targets[i][j][1] for j in range(n)], k.b["accent"], 8)
            k.draw(line, ons[i], 0.5)
            if i + 1 < len(stages):
                k.keys(line, "transform/opacity", [(ons[i + 1] - 1 / 30, 100), (ons[i + 1], 0)], ease=0)
    for j, it in enumerate(items):
        color = PALETTE[j % len(PALETTE)]
        size0, pos0, rnd0, val0 = targets[0][j]
        shape = k.box(f"Dato · {it['label']}", pos0, size0, color, radius=rnd0)
        k.set(shape, "contents/group/contents/rect/roundness", rnd0)
        k.pop(shape, ons[0])
        val = k.label(f"{it['value']:g}", val0, (150, 60), 40, WHITE, style="Black", name=f"Valor · {it['label']}")
        k.pop(val, ons[0])
        k.slide(k.label(it["label"], (90 + (j + 0.5) * 900 / n, 1160), (900 / n * 0.9, 80), 38, WHITE, lines=2), ons[0], dy=40)
        size_f, pos_f, rnd_f, val_f = [], [], [], []
        for i, t in enumerate(ons):
            size, pos, rnd, vpos = targets[i][j]
            if i == 0:
                size_f.append((t, size)); pos_f.append((t, pos)); rnd_f.append((t, rnd)); val_f.append((t, vpos))
            else:
                psize, ppos, prnd, pvpos = targets[i - 1][j]
                size_f += [(t, psize), (t + 0.6, size)]
                pos_f += [(t, ppos), (t + 0.6, pos)]
                rnd_f += [(t, prnd), (t + 0.6, rnd)]
                val_f += [(t, pvpos), (t + 0.6, vpos)]
        k.keys(shape, "contents/group/contents/rect/size", size_f)
        k.keys(shape, "transform/position", pos_f)
        k.keys(shape, "contents/group/contents/rect/roundness", rnd_f)
        k.keys(val, "transform/position", val_f)


def cues(p: Dict[str, Any]) -> List[Any]:
    return [(st.get("on", 0.3 + i * 0.9), "barrido") for i, st in enumerate(p["stages"])]
