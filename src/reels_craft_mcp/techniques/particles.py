"""Particle cloud that gathers into a bold word or number and disperses."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import WHITE, Board

ABOUT = "nube de partículas que se agrupa en una palabra o cifra y se dispersa"
WHEN = "revela un número clave, cifra impactante o palabra protagonista con partículas"
FIELDS = {
    "title?": "text:45",
    "text": "text:8",
    "subtitle?": "text:45",
    "on?": "time",
    "outOn?": "time",
}
SAMPLE = {
    "title": "Productivity Boost",
    "text": "10X",
    "subtitle": "Faster iteration cycles",
    "on": 1.6,
    "outOn": 4.6,
}


def verify(p: Dict[str, Any]) -> List[str]:
    on, out = p.get("on"), p.get("outOn")
    return ["outOn debe ser posterior a on"] if on is not None and out is not None and out <= on else []


def build(k: Board, p: Dict[str, Any]) -> None:
    accent = k.b["accent"]
    on = p.get("on", 1.6)
    out_on = p.get("outOn", max(on + 1.5, k.d - 1.25))

    k.bg("#050914", line="#101A30")
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 290), (860, 110), 60, WHITE, lines=2, style="Black"), 0.0, dy=-24, dur=0.35)

    # Energy glow behind word during hold
    aura = k.dot("Aura · energía", (540, 740), 380, accent)
    k.effect(aura, "Gaussian Blur", 1, blurriness=220)
    k.keys(aura, "transform/opacity", [(0.0, 0), (max(0.1, on - 0.3), 0), (on + 0.15, 28), (out_on, 28), (min(k.d, out_on + 0.45), 0)], ease=0)

    # Secondary cyan ghost layer for depth during scatter
    ghost = k.label(p["text"], (540, 740), (900, 360), 260, "#38BDF8", style="Black", name="Partículas · estela")
    k.effect(ghost, "Scatter", 1, amount=260, randomizeEveryFrame=True)
    k.effect(ghost, "Curl Noise", 2, displacementAmount=180, scale=170, complexity=3)
    k.keys(ghost, "effects/#1/amount", [(0.0, 260), (on, 0), (out_on, 0), (min(k.d, out_on + 0.9), 300)])
    k.keys(ghost, "effects/#2/displacementAmount", [(0.0, 200), (on, 0), (out_on, 0), (min(k.d, out_on + 0.9), 220)])
    k.keys(ghost, "transform/opacity", [(0.0, 65), (max(0.1, on - 0.15), 65), (on, 0), (out_on, 0), (out_on + 0.1, 65), (min(k.d, out_on + 1.0), 45)], ease=0)

    # Hero particle word
    word = k.label(p["text"], (540, 740), (900, 360), 260, accent, style="Black", name=f"Partículas · {p['text']}")
    k.glow(word, accent, 28)
    k.effect(word, "Scatter", 1, amount=240, randomizeEveryFrame=False)
    k.effect(word, "Curl Noise", 2, displacementAmount=160, scale=150, complexity=3)
    k.keys(word, "effects/#1/amount", [(0.0, 240), (on, 0), (out_on, 0), (min(k.d, out_on + 0.9), 280)])
    k.keys(word, "effects/#2/displacementAmount", [(0.0, 160), (on, 0), (out_on, 0), (min(k.d, out_on + 0.9), 190)])
    k.keys(word, "transform/scale", [(0.0, [92, 92]), (on, [104, 104]), (on + 0.25, [100, 100]), (out_on, [100, 100]), (min(k.d, out_on + 0.8), [114, 114])])
    k.keys(word, "transform/opacity", [(0.0, 95), (out_on + 0.6, 95), (min(k.d, out_on + 1.05), 65)], ease=0)

    # Hero glowing bokeh orbs orbiting & bursting with the cloud
    rng = random.Random(7)
    for i in range(26):
        ang = 2 * math.pi * i / 26 + rng.uniform(-0.15, 0.15)
        r_far, r_near = rng.uniform(340, 560), rng.uniform(160, 320)
        sx, sy = 540 + math.cos(ang) * r_far, 740 + math.sin(ang) * r_far * 0.85
        mx, my = 540 + math.cos(ang + 0.6) * r_near * 1.15, 740 + math.sin(ang + 0.6) * r_near * 0.48
        ex, ey = 540 + math.cos(ang + 1.1) * (r_far + 180), 740 + math.sin(ang + 1.1) * (r_far + 140)
        col = accent if i % 3 != 0 else ("#38BDF8" if i % 2 == 0 else WHITE)
        orb = k.dot(f"Orbe · {i + 1}", (sx, sy), rng.randint(8, 18), col)
        k.keys(orb, "transform/position", [(0.0, [sx, sy]), (on, [mx, my]), (out_on, [mx, my]), (min(k.d, out_on + 0.85), [ex, ey])])
        k.keys(orb, "transform/opacity", [(0.0, 75), (on, 35), (out_on, 45), (out_on + 0.15, 85), (min(k.d, out_on + 0.95), 0)], ease=0)

    if p.get("subtitle"):
        sub = k.label(p["subtitle"], (540, 1020), (840, 90), 42, "#C8D5EA", lines=2, style="Bold", name="TXT · Subtítulo")
        k.slide(sub, on + 0.15, dy=30, dur=0.3)
        k.keys(sub, "transform/opacity", [(max(0.0, on + 0.1), 0), (on + 0.15, 100), (out_on, 100), (min(k.d, out_on + 0.3), 0)], ease=0)
