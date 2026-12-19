"""Document page on a dark desk: a light spot and a highlighter reveal each passage."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, WHITE, Board, soft

ABOUT = "página de documento sobre escritorio oscuro, con luz y resaltador que recorren cada pasaje"
WHEN = "señala frases clave de un informe, una carta o un contrato"
FIELDS = {"file": "file", "passages[1-4]": {"area": "area", "quote?": "text:70", "on?": "time"}}
SAMPLE = {"file": "documento.png", "passages": [{"area": [0.10, 0.12, 0.78, 0.10], "quote": "The first idea is rarely the final one.", "on": 0.8}, {"area": [0.10, 0.38, 0.78, 0.12], "quote": "Clarity comes from cutting, not adding.", "on": 2.2}, {"area": [0.10, 0.66, 0.78, 0.10], "quote": "Every sentence should earn its place.", "on": 3.6}]}
S, TH = 640 / 1100, math.radians(-3)


def _ons(passages: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.8 + i * 1.4) for i, s in enumerate(passages)]


def _comp(lx: float, ly: float) -> Tuple[float, float]:
    dx, dy = (lx - 550) * S, (ly - 750) * S
    return 540 + dx * math.cos(TH) - dy * math.sin(TH), 700 + dx * math.sin(TH) + dy * math.cos(TH)


def build(k: Board, p: Dict[str, Any]) -> None:
    passages, ons, accent = p["passages"], _ons(p["passages"]), k.b["accent"]
    k.bg("#1B1512", line="#2A211B")
    page, _ = k.picture(p["file"], "IMG · Documento", (540, 700), (640, 873))
    k.set(page, "transform/rotation", -3)
    k.shadow(page, size=60, opacity=45, distance=20)
    centers = [_comp((s["area"][0] + s["area"][2] / 2) * 1100, (s["area"][1] + s["area"][3] / 2) * 1500) for s in passages]
    spot = k.dot("Luz · Pasada", centers[0], 260, "#FFF3C4")
    k.set(spot, "transform/opacity", 35)
    k.glow(spot, "#FFF3C4", 90)
    k.ec.run("layer.setBlendMode", layers=[spot], mode="Screen")
    k.keys(spot, "transform/position", [(ons[i], list(c)) for i, c in enumerate(centers)])
    k.pop(spot, ons[0])
    for i, (s, on) in enumerate(zip(passages, ons)):
        x, y, w, h = s["area"]
        a = _comp(x * 1100, (y + h / 2) * 1500)
        b = _comp((x + w) * 1100, (y + h / 2) * 1500)
        line = k.line(f"Resaltador · {i + 1}", [a, b], "#D8F34A", h * 1500 * S * 0.7, at=on + 0.1, dur=0.6)
        k.ec.run("layer.setBlendMode", layers=[line], mode="Multiply")
        if s.get("quote"):
            nxt = ons[i + 1] if i + 1 < len(ons) else None
            link = k.line(f"Enlace · {i + 1}", [centers[i], (540, 1135)], accent, 3, at=on + 0.3, dur=0.3)
            quote = k.null(f"Cita · {i + 1}", (540, 1180))
            k.set(quote, "transform/rotation", -1)
            k.carry(quote, k.box(f"Tira · {i + 1}", (540, 1180), (860, 90), "#F4F1EA", radius=8, shadow=True), k.label(s["quote"], (540, 1180), (800, 70), 40, INK, lines=2))
            k.pop(quote, on + 0.5)
            if nxt:
                k.keys(quote, "transform/opacity", [(nxt - 1 / 30, 100), (nxt, 0)], ease=0)
                k.keys(link, "transform/opacity", [(nxt - 1 / 30, 100), (nxt, 0)], ease=0)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["passages"])
    return ([(0.2, "papel")] + [(t, "brillo") for t in ons] + [(ons[-1] + 0.5, "clic")])[:6]
