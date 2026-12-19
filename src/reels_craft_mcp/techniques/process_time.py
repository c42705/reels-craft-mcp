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
    cx, cy, r = 280, 540, 160
    ring_start, ring_dur = 0.3, min(2.5, k.d * 0.45)
    k.line("Anillo · fondo", k.arc((cx, cy), r, 0, 360, 60), "#2E4A7A", 28, smooth=True)
    arc = k.line("Anillo · tiempo", k.arc((cx, cy), r, 0, 360, 60), k.b["accent"], 28, smooth=True)
    k.draw(arc, ring_start, ring_dur)
    num = k.label(f"{days:g}", (cx, cy - 20), (260, 120), 100, WHITE, style="Black", name="TXT · Días")
    k.count(num, ring_start, ring_dur, 0, days, decimals=0 if float(days).is_integer() else 1)
    k.pop(num, ring_start)
    k.slide(k.label(unit, (cx, cy + 90), (300, 60), 38, GREY), ring_start + 0.1, dy=30)
    px, pw = 785, 380
    bottom, bh, gap = 1180, 90, 12
    n = len(tasks)
    ons = [t.get("on", 0.5 + i * min(0.8, (k.d - 1.8) / max(1, n - 1))) for i, t in enumerate(tasks)]
    limit_on = p.get("limitOn")
    limit_count = max(1, n - 2)
    limit_y = bottom - limit_count * (bh + gap) + gap / 2
    if limit_on is not None:
        k.line("Límite", [(580, limit_y), (990, limit_y)], "#E5383B", 5, at=0.3, dur=0.4, dash=(16, 10))
        k.show(k.label("Límite", (520, limit_y), (120, 40), 34, "#E5383B", align="right"), 0.4)
    for i, (task, on) in enumerate(zip(tasks, ons)):
        y = bottom - bh / 2 - i * (bh + gap)
        col = PALETTE[i % len(PALETTE)]
        block = k.box(f"Tarea · {task['text']}", (px, y), (pw, bh), col, radius=16, shadow=True)
        txt = k.label(task["text"], (px, y), (pw - 30, bh - 12), 36, WHITE, lines=2, name=f"TXT · {task['text']}")
        k.carry(block, txt)
        k.keys(block, "transform/position", [(on, [px, y - 520]), (on + 0.34, [px, y + 10]), (on + 0.48, [px, y - 4]), (on + 0.6, [px, y])])
        k.show(block, on)
        if limit_on is not None:
            k.keys(block, "contents/group/contents/fill/color", [(limit_on, col), (limit_on + 0.25, "#E5383B")])


def cues(p: Dict[str, Any]) -> List[Any]:
    out = [(0.3, "barrido")]
    ons = [t.get("on", 0.5 + i * 0.8) for i, t in enumerate(p["tasks"])]
    out += [(t, "golpe") for t in ons[:4]]
    if p.get("limitOn") is not None:
        out.append((p["limitOn"], "aviso"))
    return out[:6]
