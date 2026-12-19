"""Hand-drawn process flow on cream paper: steps, decisions and a marker that advances."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

from reels_craft_mcp.techniques.kit import Board

ABOUT = "flujo de proceso dibujado a mano, paso a paso"
WHEN = "explica un proceso o los pasos de una decisión"
FIELDS = {"title?": "text:40", "steps[3-6]": {"text": "text:40", "on?": "time", "kind": ("step", "decision", "end")}}
SAMPLE = {
    "title": "How it works",
    "steps": [
        {"text": "Listen to the idea", "kind": "step", "on": 0.5},
        {"text": "Is it viable?", "kind": "decision", "on": 1.4},
        {"text": "Build the prototype", "kind": "step", "on": 2.4},
        {"text": "Test with users", "kind": "step", "on": 3.4},
        {"text": "Launch it", "kind": "end", "on": 4.4},
    ],
}
INK = "#2B2B2B"
BW, BH = 370, 175
DW, DH = 415, 224
_J = [(0.6, -0.8), (-0.7, 0.5), (0.9, 0.3), (-0.4, -0.9), (0.2, 0.8), (-0.8, -0.2), (0.5, 0.7), (-0.3, 0.6)]


def _jit(t: float) -> Sequence[float]:
    return _J[int(abs(t) * 10) % len(_J)]


def _spots(n: int) -> List[Sequence[float]]:
    rows = math.ceil(n / 2)
    ys = [495, 815, 1125] if rows == 3 else ([540, 960] if rows == 2 else [750])
    out = []
    for i in range(n):
        r, c = divmod(i, 2)
        if r % 2:
            c = 1 - c
        out.append((290 if c == 0 else 790, ys[r]))
    return out


def _stroke(k: Board, name: str, a: Sequence[float], b: Sequence[float], color: str, width: float, at: float, amp: float = 3) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    j = _jit(at)
    mid = [(a[0] + b[0]) / 2 - dy / L * j[0] * amp, (a[1] + b[1]) / 2 + dx / L * j[1] * amp]
    k.line(name, [a, mid, b], color, width, at=at, dur=0.14, smooth=True)


def _sketch_box(k: Board, x: float, y: float, w: float, h: float, color: str, on: float) -> None:
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
    for i, (a, b) in enumerate((((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))):
        _stroke(k, f"Trazo · caja {i}", a, b, color, 5, on + i * 0.06)


def _diamond(k: Board, x: float, y: float, w: float, h: float, color: str, at: Optional[float] = None, fill: Optional[str] = None) -> int:
    pts = [(x, y - h / 2), (x + w / 2, y), (x, y + h / 2), (x - w / 2, y)]
    pts = [[p[0] + _jit(i)[0] * 2.5, p[1] + _jit(i + 3)[1] * 2.5] for i, p in enumerate(pts)]
    return k.line("Rombo", pts, color, 5, at=at, dur=0.35, closed=True, fill=fill)


def _edge(c: Sequence[float], d: Sequence[float], kind: str) -> List[float]:
    dx, dy = d[0] - c[0], d[1] - c[1]
    if not dx and not dy:
        return list(c)
    if kind == "decision":
        t = 1 / (abs(dx) / (DW / 2 + 8) + abs(dy) / (DH / 2 + 8))
    else:
        t = min((BW / 2 + 8) / abs(dx) if dx else 1e9, (BH / 2 + 8) / abs(dy) if dy else 1e9)
    return [c[0] + dx * t, c[1] + dy * t]


def _arrow(k: Board, a: Sequence[float], b: Sequence[float], ka: str, kb: str, color: str, at: float) -> None:
    p0, p1 = _edge(a, b, ka), _edge(b, a, kb)
    _stroke(k, "Flecha", p0, p1, color, 5, at)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for s in (1, -1):
        q = [p1[0] - 22 * math.cos(ang + s * 0.5), p1[1] - 22 * math.sin(ang + s * 0.5)]
        k.line("Flecha · punta", [q, p1], color, 5, at=at + 0.12, dur=0.1)


def _step(k: Board, s: Dict[str, Any], x: float, y: float, on: float, nxt: float) -> None:
    if s["kind"] == "decision":
        hl = _diamond(k, x, y, DW, DH, k.b["accent"], fill=k.b["accent"])
        k.set(hl, "transform/opacity", 0)
        k.show(hl, on + 0.25, 22, hide=nxt)
        _diamond(k, x, y, DW, DH, INK, on)
        k.show(k.label(s["text"], (x, y), (235, 110), 34, INK, lines=3), on + 0.28)
    else:
        hl = k.box(f"Foco · {s['text'][:10]}", (x, y), (BW, BH), k.b["accent"], radius=22 if s["kind"] == "end" else 12)
        k.set(hl, "transform/opacity", 0)
        k.show(hl, on + 0.25, 24 if s["kind"] == "end" else 18, hide=nxt)
        _sketch_box(k, x, y, BW, BH, INK, on)
        if s["kind"] == "end":
            _sketch_box(k, x, y, BW - 18, BH - 18, INK, on + 0.08)
        k.show(k.label(s["text"], (x, y), (BW - 36, BH - 28), 40, INK, lines=3, style="Black" if s["kind"] == "end" else "Bold"), on + 0.28)


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=at, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=at + dur, value=100)


def _mark_pos(x: float, y: float, kind: str) -> List[float]:
    return [x, y - DH / 2 + 12] if kind == "decision" else [x - BW / 2 + 16, y - BH / 2 + 16]


def build(k: Board, p: Dict[str, Any]) -> None:
    steps = p["steps"]
    k.bg("paper")
    spots = _spots(len(steps))
    ons = [s.get("on", 0.5 + i * 0.9) for i, s in enumerate(steps)]
    if p.get("title"):
        _type(k, k.label(p["title"], (540, 275), (860, 110), 60, INK, style="Black", lines=2), 0.1, 0.75)
        k.line("Subrayado", [(280, 345), (540, 348), (800, 346)], INK, 4, at=0.85, dur=0.25, smooth=True)
    for i, (s, (x, y), on) in enumerate(zip(steps, spots, ons)):
        if i:
            _arrow(k, spots[i - 1], (x, y), steps[i - 1]["kind"], s["kind"], INK, max(0.0, on - 0.25))
        _step(k, s, x, y, on, ons[i + 1] if i + 1 < len(ons) else k.d + 1)
    pts = [_mark_pos(x, y, s["kind"]) for s, (x, y) in zip(steps, spots)]
    dot = k.dot("Marcador", pts[0], 28, k.b["accent"], stroke=INK, width=4)
    k.glow(dot, k.b["accent"], 28)
    k.pop(dot, ons[0])
    pos_keys = [(ons[0], pts[0])]
    for i in range(1, len(ons)):
        move_t = max(ons[i - 1] + 0.25, ons[i] - 0.08)
        pos_keys += [(move_t, pts[i - 1]), (ons[i] + 0.22, pts[i])]
    k.keys(dot, "transform/position", pos_keys)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = [s.get("on", 0.5 + i * 0.9) for i, s in enumerate(p["steps"])]
    return [(0.15, "papel")] + [(t, "tarjeta") for t in ons[:4]] + [(ons[-1], "acierto")]
