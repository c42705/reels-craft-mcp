"""Hand-drawn process flow on cream paper: steps, decisions and a marker that advances."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

from reels_craft_mcp.techniques.kit import Board

ABOUT = "flujo de proceso dibujado a mano, paso a paso"
WHEN = "explica un proceso o los pasos de una decisión"
FIELDS = {"title?": "text:40", "steps[3-6]": {"text": "text:40", "on?": "time", "kind": ("step", "decision", "end")}}
SAMPLE = {
    "title": "Cómo funciona",
    "steps": [
        {"text": "Escuchamos la idea", "kind": "step", "on": 0.5},
        {"text": "¿Es viable?", "kind": "decision", "on": 1.4},
        {"text": "Diseñamos el prototipo", "kind": "step", "on": 2.4},
        {"text": "Lo probamos con usuarios", "kind": "step", "on": 3.4},
        {"text": "Lanzamos", "kind": "end", "on": 4.4},
    ],
}
INK = "#2B2B2B"
_J = [(0.6, -0.8), (-0.7, 0.5), (0.9, 0.3), (-0.4, -0.9), (0.2, 0.8), (-0.8, -0.2), (0.5, 0.7), (-0.3, 0.6)]


def _jit(t: float) -> Sequence[float]:
    return _J[int(abs(t) * 10) % len(_J)]


def _spots(n: int) -> List[Sequence[float]]:
    rows = math.ceil(n / 2)
    ys = [480 + r * 660 / max(1, rows - 1) for r in range(rows)] if rows > 1 else [700]
    out = []
    for i in range(n):
        r, c = divmod(i, 2)
        if r % 2:
            c = 1 - c
        out.append((270 if c == 0 else 810, ys[r]))
    return out


def _stroke(k: Board, name: str, a: Sequence[float], b: Sequence[float], color: str, width: float, at: float, amp: float = 3) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    j = _jit(at)
    mid = [(a[0] + b[0]) / 2 - dy / L * j[0] * amp, (a[1] + b[1]) / 2 + dx / L * j[1] * amp]
    k.line(name, [a, mid, [b[0] + dx / L * 4, b[1] + dy / L * 4]], color, width, at=at, dur=0.14, smooth=True)


def _sketch_box(k: Board, x: float, y: float, w: float, h: float, color: str, on: float) -> None:
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
    edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    for i, (a, b) in enumerate(edges):
        _stroke(k, f"Trazo · caja {i}", a, b, color, 5, on + i * 0.06)


def _diamond(k: Board, x: float, y: float, w: float, h: float, color: str, at: Optional[float] = None, fill: Optional[str] = None) -> int:
    pts = [(x, y - h / 2), (x + w / 2, y), (x, y + h / 2), (x - w / 2, y)]
    pts = [[p[0] + _jit(i)[0] * 3, p[1] + _jit(i + 3)[1] * 3] for i, p in enumerate(pts)]
    return k.line("Rombo", pts, color, 5, at=at, dur=0.4, closed=True, fill=fill)


def _arrow(k: Board, a: Sequence[float], b: Sequence[float], color: str, at: float) -> None:
    p0, p1 = _edge(a, b, 300, 150), _edge(b, a, 300, 150)
    _stroke(k, "Flecha", p0, p1, color, 5, at)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for s in (1, -1):
        q = [p1[0] - 22 * math.cos(ang + s * 0.5), p1[1] - 22 * math.sin(ang + s * 0.5)]
        k.line("Flecha · punta", [q, p1], color, 5, at=at + 0.12, dur=0.1)


def _edge(c: Sequence[float], d: Sequence[float], w: float, h: float) -> List[float]:
    dx, dy = d[0] - c[0], d[1] - c[1]
    if not dx and not dy:
        return list(c)
    t = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
    return [c[0] + dx * t, c[1] + dy * t]


def _underline(k: Board, x: float, y: float, w: float, color: str, at: float) -> None:
    k.line("Subrayado", [(x - w / 2, y), (x, y + 3), (x + w / 2, y + 1)], color, 4, at=at, dur=0.25, smooth=True)


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=at, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=at + dur, value=100)


def _step(k: Board, s: Dict[str, Any], x: float, y: float, on: float, nxt: float) -> None:
    if s["kind"] == "decision":
        _diamond(k, x, y, 320, 190, INK, on)
        k.show(k.label(s["text"], (x, y), (220, 110), 34, INK, lines=3), on + 0.35)
        hl = _diamond(k, x, y, 320, 190, k.b["accent"], fill=k.b["accent"])
    else:
        _sketch_box(k, x, y, 300, 150, INK, on)
        k.show(k.label(s["text"], (x, y), (290, 130), 38, INK, lines=2), on + 0.35)
        hl = k.box(f"Foco · {s['text'][:10]}", (x, y), (300, 150), k.b["accent"], radius=18)
    k.set(hl, "transform/opacity", 0)
    k.show(hl, on + 0.3, 20, hide=nxt)


def build(k: Board, p: Dict[str, Any]) -> None:
    steps = p["steps"]
    k.bg("paper")
    spots = _spots(len(steps))
    ons = [s.get("on", 0.5 + i * 0.9) for i, s in enumerate(steps)]
    if p.get("title"):
        _type(k, k.label(p["title"], (540, 310), (860, 160), 64, INK, style="Black", lines=2), 0.15, 0.9)
        _underline(k, 540, 400, 420, INK, 1.1)
    for i, (s, (x, y), on) in enumerate(zip(steps, spots, ons)):
        _step(k, s, x, y, on, ons[i + 1] if i + 1 < len(ons) else k.d - 0.1)
        if i:
            _arrow(k, spots[i - 1], (x, y), INK, on - 0.25)
    dot = k.dot("Marcador", (spots[0][0] - 120, spots[0][1] + 55), 26, k.b["accent"])
    k.glow(dot, k.b["accent"], 30)
    k.set(dot, "transform/opacity", 0)
    k.keys(dot, "transform/position", [(on, [x - 120, y + 55]) for on, (x, y) in zip(ons, spots)])
    k.keys(dot, "transform/opacity", [(ons[0], 100)], ease=0)
