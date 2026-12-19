"""Anillo de tiempo que se llena y una pila de tareas que caen y se apilan."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board

ABOUT = "anillo de tiempo que se llena mientras las tareas caen y se apilan"
WHEN = "muestra el tiempo que llevan varias tareas y si superan un límite"
FIELDS = {
    "days": "number",
    "unit": "text:16",
    "tasks[2-5]": {"text": "text:24", "on?": "time"},
    "limitOn?": "time",
}
SAMPLE = {
    "days": 14,
    "unit": "days",
    "tasks": [
        {"text": "Plan the launch", "on": 0.6},
        {"text": "Build the prototype", "on": 1.4},
        {"text": "Test with users", "on": 2.2},
        {"text": "Review the results", "on": 3.0},
    ],
    "limitOn": 3.4,
}
PALETTE = ("#4CC9F0", "#F4A261", "#9B5DE5", "#2A9D8F", "#E76F51")


def verify(p: Dict[str, Any]) -> List[str]:
    return ["days: usa un número positivo"] if p["days"] <= 0 else []


def build(k: Board, p: Dict[str, Any]) -> None:
    days, unit, tasks = p["days"], p["unit"], p["tasks"]
    k.bg("ink", line="#1E2A44")
    cx, cy, r = 540, 445, 195
    ring_start, ring_dur = 0.25, min(2.4, k.d * 0.42)
    k.line("Anillo · fondo", k.arc((cx, cy), r, 0, 360, 60), "#2E4A7A", 32, smooth=True)
    arc = k.line("Anillo · tiempo", k.arc((cx, cy), r, 0, 360, 60), k.b["accent"], 32, smooth=True)
    k.draw(arc, ring_start, ring_dur)
    num = k.label(f"{days:g}", (cx, cy - 22), (300, 145), 132, WHITE, style="Black", name="TXT · Días")
    k.count(num, ring_start, ring_dur, 0, days, decimals=0 if float(days).is_integer() else 1)
    k.pop(num, ring_start)
    k.slide(k.label(unit, (cx, cy + 78), (280, 60), 42, GREY, style="Bold"), ring_start + 0.1, dy=24)
    px, pw = 540, 700
    bottom, gap, n = 1220, 12, len(tasks)
    bh = min(102, (500 - (n - 1) * gap) / n)
    ons = [t.get("on", 0.5 + i * min(0.8, (k.d - 1.8) / max(1, n - 1))) for i, t in enumerate(tasks)]
    limit_on = p.get("limitOn")
    limit_count = max(1, n - 2)
    limit_y = bottom - limit_count * (bh + gap) + gap / 2
    blocks = []
    for i, (task, on) in enumerate(zip(tasks, ons)):
        y = bottom - bh / 2 - i * (bh + gap)
        col = PALETTE[i % len(PALETTE)]
        block = k.box(f"Tarea · {task['text']}", (px, y), (pw, bh), col, radius=18, shadow=True)
        txt = k.label(task["text"], (px, y), (pw - 48, bh - 14), 44, WHITE, lines=2, name=f"TXT · {task['text']}")
        k.carry(block, txt)
        k.keys(block, "transform/position", [(on, [px, y - 130]), (on + 0.28, [px, y + 8]), (on + 0.42, [px, y])])
        k.show(block, on)
        k.show(txt, on)
        blocks.append((block, col))
    if limit_on is not None:
        k.line("Límite", [(130, limit_y), (950, limit_y)], "#E5383B", 5, at=0.3, dur=0.4, dash=(18, 10))
        k.show(k.label("Limit", (155, limit_y - 28), (120, 42), 34, "#E5383B", align="left", style="Black"), 0.35)
        for block, col in blocks:
            k.keys(block, "contents/group/contents/fill/color", [(limit_on, col), (limit_on + 0.25, "#E5383B")])


def cues(p: Dict[str, Any]) -> List[Any]:
    out = [(0.25, "barrido")]
    ons = [t.get("on", 0.5 + i * 0.8) for i, t in enumerate(p["tasks"])]
    out += [(t, "golpe") for t in ons[:4]]
    if p.get("limitOn") is not None:
        out.append((p["limitOn"], "aviso"))
    return out[:6]
