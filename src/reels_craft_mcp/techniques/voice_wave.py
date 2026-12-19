"""Sound wave that moves with the presenter's real voice, with a phrase and a progress line."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import GREY, W, WHITE, Board, soft

ABOUT = "onda que se mueve con la voz real, con una frase y la barra de progreso, como una nota de voz o un podcast"
WHEN = "cita textual, testimonio, mensaje de voz, podcast, o la frase importa más que la imagen"
VOICE = True
FIELDS = {"text": "text:90", "textOn?": "time", "label?": "text:30", "style?": ("bars", "circle")}
SAMPLE = {"text": "Bring the expert before you buy the tool", "textOn": 1.0, "label": "Voice note", "style": "bars"}
BARS = 31


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    return [(p.get("textOn", 0.6), "entrada")]


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, levels = k.b["accent"], k.levels or [0.35 + 0.3 * math.sin(i * 1.7) * math.sin(i * 0.61) for i in range(int(k.d * 12))]
    k.bg("#101014")
    voice = k.null("Volumen de la voz (posición Y)", (0, 0))
    k.keys(voice, "transform/position", [(i / 12, [0, round(100 * v, 1)]) for i, v in enumerate(levels) if i / 12 < k.d], ease=0)
    if p.get("label"):
        k.pop(k.dot("Grabando", (110, 300), 30, "#E5383B"), 0.1)
        k.label(p["label"], (430, 300), (560, 60), 44, GREY, align="left")
    read = "thisComp.layer(\"Volumen de la voz (posición Y)\").transform.position.valueAtTime(Math.max(0,time-{lag:.3f}))[1]/100"
    for n in range(BARS):
        far = abs(n - BARS // 2)
        shape = (1 - (far / (BARS * 0.56)) ** 2) * (0.65 + 0.35 * math.cos(n * 2.4))
        color = accent if far < 5 else soft(accent, "#101014", min(0.7, far / 20))
        if p.get("style") == "circle":
            angle = 360 * n / BARS
            x, y = 540 + 215 * math.sin(math.radians(angle)), 640 - 215 * math.cos(math.radians(angle))
            bar = k.box(f"Onda {n + 1}", (x, y), (22, 190), accent, radius=11)
            k.set(bar, "transform/rotation", angle)
            shape = 0.6 + 0.4 * math.cos(n * 2.4)
        else:
            bar = k.box(f"Onda {n + 1}", (90 + 900 * (n + 0.5) / BARS, 620), (18, 420), color, radius=9)
        k.expr(bar, "transform/scale", f"v={read.format(lag=far * 0.022)}; [100, 7+93*v*{shape:.2f}]")
    words, on = p["text"], p.get("textOn", 0.6)
    k.slide(k.label(words, (W / 2, 1010), (900, 230), 84, WHITE, style="Black", lines=3), on, dy=70)
    k.box("Progreso · fondo", (540, 1190), (900, 10), "#2B2B33", radius=5)
    k.grow(k.box("Progreso", (540, 1190), (900, 10), accent, radius=5), 0, k.d)
