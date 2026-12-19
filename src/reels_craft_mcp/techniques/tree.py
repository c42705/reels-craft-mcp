"""Minimal branching tree over black: a glowing dot that splits into branches and leaves."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board

ABOUT = "árbol mínimo que se abre en ramas y hojas"
WHEN = "muestra opciones que salen de una idea"
FIELDS = {"root": "text:24", "branches[2-3]": {"text": "text:20", "on?": "time", "leaves[0-3]": "text:12"}, "chosen?": "text:12"}
SAMPLE = {
    "root": "One core idea",
    "branches": [
        {"text": "Fast", "on": 0.8, "leaves": ["Prototype", "Pilot", "Demo"]},
        {"text": "Lean", "on": 1.4, "leaves": ["Template", "Asset"]},
        {"text": "Unique", "on": 2.0, "leaves": ["Detail", "Signature", "Craft"]},
    ],
    "chosen": "Demo",
}


def _hot(b: Dict[str, Any], chosen: Any) -> bool:
    return chosen is not None and (b["text"] == chosen or chosen in b["leaves"])


def build(k: Board, p: Dict[str, Any]) -> None:
    branches, chosen = p["branches"], p.get("chosen")
    k.bg("black")
    root = (540, 340)
    m = len(branches)
    col_w = 900 / m
    bxs = [90 + (i + 0.5) * col_w for i in range(m)]
    ons = [b.get("on", 0.7 + i * 0.5) for i, b in enumerate(branches)]
    rd = k.dot("Raíz", root, 30, k.b["accent"])
    k.glow(rd, k.b["accent"], 44)
    k.pop(rd, 0.2)
    k.show(k.label(p["root"], (540, 265), (860, 90), 68, WHITE, style="Black"), 0.25)
    for b, bx, on in zip(branches, bxs, ons):
        hot = _hot(b, chosen)
        col = k.b["accent"] if hot else "#4B5A6B"
        k.line(f"Rama · {b['text']}", [root, (bx, 495)], col, 5, at=on, dur=0.35)
        k.pop(k.dot(f"Nudo · {b['text']}", (bx, 495), 18, k.b["accent"] if hot else "#64748B"), on + 0.28)
        k.show(k.label(b["text"], (bx, 555), (col_w - 24, 96), 46, WHITE if hot else GREY, lines=2), on + 0.22)
        leaves = b["leaves"]
        if not leaves:
            continue
        sx = bx - col_w * 0.34
        lys = [735 + j * 185 for j in range(len(leaves))]
        k.line(f"Tallo · {b['text']}", [(bx, 610), (sx, 650), (sx, lys[-1])], col, 4, at=on + 0.3, dur=0.45)
        for j, (leaf, ly) in enumerate(zip(leaves, lys)):
            lhot = leaf == chosen or b["text"] == chosen
            lcol = k.b["accent"] if lhot else "#4B5A6B"
            t = on + 0.4 + j * 0.14
            tx = sx + 48
            k.line(f"Hoja · {leaf}", [(sx, ly), (tx, ly)], lcol, 4, at=t, dur=0.22)
            tip = k.dot(f"Punta · {leaf}", (tx, ly), 20 if lhot else 14, k.b["accent"] if lhot else "#64748B")
            if lhot:
                k.glow(tip, k.b["accent"], 30)
            k.pop(tip, t + 0.18)
            tw = col_w - 92
            k.show(k.label(leaf, (tx + 20 + tw / 2, ly), (tw, 72), 42, WHITE if lhot else GREY, align="left", style="Black" if lhot else "Bold"), t + 0.22)


def cues(p: Dict[str, Any]) -> List[Any]:
    return ([(0.2, "entrada")] + [(b.get("on", 0.7 + i * 0.5), "tarjeta") for i, b in enumerate(p["branches"])] + [(2.8, "acierto")])[:6]
