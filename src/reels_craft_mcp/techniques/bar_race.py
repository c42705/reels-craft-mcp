"""Carrera de barras horizontales: las barras cambian de longitud y de puesto por periodos."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import WHITE, Board

ABOUT = "carrera de barras que cambian de longitud y de puesto con el tiempo"
WHEN = "compara cómo evoluciona un ranking entre varios periodos"
FIELDS = {
    "items[3-6]": {"label": "text:14", "values[2-6]": "number", "color?": "color"},
    "periods[2-6]": "text:10",
    "times[2-6]?": "time",
}
SAMPLE = {
    "items": [
        {"label": "Alpha", "values": [12, 18, 26], "color": "#B2DD4C"},
        {"label": "Beta", "values": [20, 17, 22], "color": "#4CC9F0"},
        {"label": "Gamma", "values": [8, 14, 19], "color": "#F4A261"},
        {"label": "Delta", "values": [15, 12, 10], "color": "#9B5DE5"},
    ],
    "periods": ["2022", "2023", "2024"],
    "times": [0.4, 2.2, 4.0],
}
PALETTE = ("#B2DD4C", "#4CC9F0", "#F4A261", "#9B5DE5", "#E5383B", "#FFD166")


def verify(p: Dict[str, Any]) -> List[str]:
    n = len(p["periods"])
    errors = [f"items[{i}].values: debe tener {n} valores como periods" for i, it in enumerate(p["items"]) if len(it["values"]) != n]
    if p.get("times") is not None and len(p["times"]) != n:
        errors.append(f"times: debe tener {n} momentos como periods")
    return errors


def _num(v: float) -> str:
    return f"{v:g}"


def _frames(vals: List[Any], times: List[float], dur: float = 0.5) -> List[Any]:
    out = [(times[0], vals[0])]
    for i in range(1, len(vals)):
        out += [(times[i], vals[i - 1]), (times[i] + dur, vals[i])]
    return out


def build(k: Board, p: Dict[str, Any]) -> None:
    items, periods = p["items"], p["periods"]
    m, n = len(periods), len(items)
    times = p.get("times") or [0.4 + i * (k.d - 1.6) / max(1, m - 1) for i in range(m)]
    k.bg("ink", line="#1E2A44")
    for i, (period, t) in enumerate(zip(periods, times)):
        lab = k.label(period, (300, 300), (420, 110), 84, WHITE, align="left", style="Black", name=f"Periodo · {period}")
        k.pop(lab, t)
        if i + 1 < m:
            k.keys(lab, "transform/opacity", [(times[i + 1] - 1 / 30, 100), (times[i + 1], 0)], ease=0)
    top, bottom = 400, 1180
    row_h = (bottom - top) / n
    bar_h = min(84, row_h * 0.62)
    x0, max_w = 340, 470
    max_val = max(max(it["values"]) for it in items) or 1
    decimals = 0 if all(float(v).is_integer() for it in items for v in it["values"]) else 1
    for j, it in enumerate(items):
        color = it.get("color") or PALETTE[j % len(PALETTE)]
        vals = it["values"]
        ws = [max(8, max_w * v / max_val) for v in vals]
        ys = []
        for i in range(m):
            order = sorted(range(n), key=lambda q: (-items[q]["values"][i], q))
            ys.append(top + order.index(j) * row_h + row_h / 2)
        bar = k.box(f"Barra · {it['label']}", (x0, ys[0]), (ws[0], bar_h), color, radius=14)
        k.set(bar, "transform/anchor", [-ws[0] / 2, 0])
        k.set(bar, "transform/position", [x0, ys[0]])
        k.keys(bar, "contents/group/contents/rect/size", _frames([[w, bar_h] for w in ws], times))
        k.keys(bar, "transform/anchor", _frames([[-w / 2, 0] for w in ws], times))
        k.keys(bar, "transform/position", _frames([[x0, y] for y in ys], times))
        k.pop(bar, times[0])
        k.slide(k.label(it["label"], (205, ys[0]), (230, 80), 34, WHITE, align="left", lines=2), times[0], dx=-60, dy=0)
        val = k.label(_num(vals[0]), (x0 + ws[0] + 85, ys[0]), (150, 70), 44, WHITE, style="Black", name=f"Valor · {it['label']}")
        k.keys(val, "transform/position", _frames([[x0 + w + 85, y] for w, y in zip(ws, ys)], times))
        k.pop(val, times[0])
        parts = [f"{vals[0]:g}"]
        for i in range(1, m):
            parts.append(f"({vals[i] - vals[i - 1]:g})*ease(time,{times[i]:.3f},{times[i] + 0.5:.3f},0,1)")
        k.expr(val, "text/sourceText", f"({'+'.join(parts)}).toFixed({decimals})")


def cues(p: Dict[str, Any]) -> List[Any]:
    times = p.get("times") or [0.4 + i * 0.9 for i in range(len(p["periods"]))]
    return [(t, "barrido") for t in times[:6]]
