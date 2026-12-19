"""Kinetic sentence typography: variable weight, size, and tracking in a stack or along curved arcs."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, SERIF, WHITE, Board, soft

ABOUT = "tipografía cinética palabra a palabra con pesos variables, énfasis ancho y diseño en pila o curva"
WHEN = "da ritmo visual y fuerza a una frase corta palabra por palabra"
FIELDS = {
    "layout": ("stack", "curve"),
    "words[2-8]": {"text": "text:16", "on?": "time", "strong?": "bool"},
}
SAMPLE = {
    "layout": "stack",
    "words": [
        {"text": "SMALL", "on": 0.4, "strong": False},
        {"text": "TEAMS", "on": 1.1, "strong": False},
        {"text": "SHIP", "on": 1.8, "strong": True},
        {"text": "TEN TIMES", "on": 2.7, "strong": False},
        {"text": "FASTER", "on": 3.5, "strong": True},
    ],
}


def _ons(words: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(0.8, dur - 1.3)
    return [w.get("on", round(0.35 + i * span / len(words), 2)) for i, w in enumerate(words)]


def _track(k: Board, layer: int, at: float, frm: float, to: float) -> None:
    k.ec.run("layer.addTextAnimator", layer=layer, properties=["tracking"])
    k.keys(layer, "text/animators/animator/properties/tracking", [(at, frm), (at + 0.36, to)])


def build(k: Board, p: Dict[str, Any]) -> None:
    words, accent = p["words"], k.b["accent"]
    ons = _ons(words, k.d)
    k.bg("ink", line="#161F33")
    if p["layout"] == "curve":
        return _build_curve(k, words, ons, accent)

    est = [min(210, int(840 / max(2, len(w["text"]) * 0.58))) if w.get("strong") else 105 for w in words]
    scale = min(1.0, 930.0 / sum(h * 1.25 for h in est))
    cur_y = 265.0 + (930.0 - sum(h * 1.25 * scale for h in est)) / 2
    for i, (w, h_raw, on) in enumerate(zip(words, est, ons)):
        row_h = h_raw * 1.25 * scale
        y = cur_y + row_h / 2
        cur_y += row_h
        strong = bool(w.get("strong"))
        if strong:
            bar = k.box(f"Banda · {w['text']}", (540, y), (890, row_h * 0.88), accent, radius=16)
            k.grow(bar, on, 0.22, axis="x")
            txt = k.label(w["text"].upper(), (540, y), (850, row_h * 0.84), int(h_raw * scale), INK, style="Black")
            _track(k, txt, on, 20, -5)
            k.pop(txt, on + 0.04, big=122, dur=0.25)
        else:
            font, style = (SERIF, "Italic") if i % 2 == 0 else (MONO, "Bold")
            col = WHITE if i % 2 == 0 else soft(WHITE, "#0B1120", 0.2)
            size = min(115, int(row_h * 0.86))
            txt = k.label(w["text"].upper() if i % 2 else w["text"], (540, y), (880, row_h * 0.9), size, col, font=font, style=style)
            _track(k, txt, on, 44, 10 if i % 2 == 0 else 18)
            k.slide(txt, on, dx=-95 if i % 2 == 0 else 95, dur=0.3)


def _char_w(ch: str) -> float:
    return 0.34 if ch in "ilI1.,!| " else (0.86 if ch in "MWmw@" else 0.62)


def _build_curve(k: Board, words: Sequence[Dict[str, Any]], ons: List[float], accent: str) -> None:
    arcs = [(540, 1130, 650, -35, 35, False), (540, 410, 650, 215, 145, True)] if len(words) <= 4 else [
        (540, 1085, 650, -36, 36, False),
        (540, 1380, 630, -36, 36, False),
        (540, 435, 650, 216, 144, True),
    ]
    buckets: List[List[Tuple[Dict[str, Any], float, int]]] = [[] for _ in arcs]
    for i, (w, on) in enumerate(zip(words, ons)):
        buckets[min(len(arcs) - 1, i * len(arcs) // len(words))].append((w, on, i))

    for b_idx, ((cx, cy, r, a0, a1, flip), group) in enumerate(zip(arcs, buckets)):
        if not group:
            continue
        guide = k.line(f"Guía · Arco {b_idx + 1}", k.arc((cx, cy), r + (14 if flip else -14), a0, a1, 24), "#32466E", 3, at=0.05 + b_idx * 0.1, dur=0.45, smooth=True)
        k.set(guide, "transform/opacity", 55)
        entries = []
        for w, on, idx in group:
            strong = bool(w.get("strong"))
            fs = min(116 if strong else 82, int(520 / max(4, sum(len(x[0]["text"]) for x in group) * 0.42)))
            fs = max(54, fs)
            txt = w["text"].upper() if strong or idx % 2 else w["text"]
            font = k.b["font"] if strong else (SERIF if idx % 2 == 0 else MONO)
            style = "Black" if strong else ("Italic" if idx % 2 == 0 else "Bold")
            col = accent if strong else WHITE
            entries.append((txt, on, fs, font, style, col))
        total_rad = sum((_char_w(c) * fs * 1.12) / r for txt, _, fs, *_ in entries for c in txt)
        total_rad += (len(entries) - 1) * (44.0 / r)
        a_dir = -1 if flip else 1
        cur_rad = math.radians((a0 + a1) / 2) - a_dir * total_rad / 2
        for txt, on, fs, font, style, col in entries:
            for j, ch in enumerate(txt):
                step = (_char_w(ch) * fs * 1.12) / r
                ang_rad = cur_rad + a_dir * step / 2
                cur_rad += a_dir * step
                if ch != " ":
                    px, py = cx + r * math.sin(ang_rad), cy - r * math.cos(ang_rad)
                    deg = math.degrees(ang_rad)
                    lyr = k.ec.run("layer.newText", text=ch, name=f"TXT · {ch}", position=[px, py], font=font, style=style, size=fs, fill=col, justify="center")["layer"]
                    k.front(lyr)
                    k.set(lyr, "transform/rotation", deg - 180 if flip else deg)
                    k.pop(lyr, on + j * 0.022, big=126, dur=0.22)
            cur_rad += a_dir * (44.0 / r)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["words"], 6.0)
    return [(t, "golpe" if w.get("strong") else "tarjeta") for w, t in zip(p["words"], ons)][:6]
