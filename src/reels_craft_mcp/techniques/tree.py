"""Minimal branching tree over black: a glowing dot that splits into branches and leaves."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import Board

ABOUT = "árbol mínimo que se abre en ramas y hojas"
WHEN = "muestra opciones que salen de una idea"
FIELDS = {"root": "text:24", "branches[2-3]": {"text": "text:20", "on?": "time", "leaves[0-3]": "text:12"}, "chosen?": "text:12"}
SAMPLE = {
    "root": "Una idea",
    "branches": [
        {"text": "Rápido", "on": 0.8, "leaves": ["Prototipo", "Prueba", "Demo"]},
        {"text": "Barato", "on": 1.4, "leaves": ["Plantilla", "Recurso"]},
        {"text": "Único", "on": 2.0, "leaves": ["Detalle", "Firma", "Sello"]},
    ],
    "chosen": "Demo",
}


def _hot(b: Dict[str, Any], chosen: Any) -> bool:
    return chosen is not None and (b["text"] == chosen or chosen in b["leaves"])


def build(k: Board, p: Dict[str, Any]) -> None:
    branches, chosen = p["branches"], p.get("chosen")
    k.bg("black")
    root, by = (540, 330), 680
    m = len(branches)
    bxs = [540 + (i - (m - 1) / 2) * 300 for i in range(m)]
    ons = [b.get("on", 0.7 + i * 0.5) for i, b in enumerate(branches)]
    rd = k.dot("Raíz", root, 26, k.b["accent"])
    k.glow(rd, k.b["accent"], 40)
    k.pop(rd, 0.2)
    k.show(k.label(p["root"], (540, 270), (600, 80), 60, "#FFFFFF", style="Black"), 0.3)
    for b, bx, on in zip(branches, bxs, ons):
        hot = _hot(b, chosen)
        col = k.b["accent"] if hot else "#3E4C5A"
        k.line(f"Rama · {b['text']}", [root, (bx, 650)], col, 4, at=on, dur=0.4)
        k.show(k.label(b["text"], (bx, 680), (240, 80), 40, "#FFFFFF" if hot else "#8A94A6", lines=2), on + 0.2)
        leaves = b["leaves"]
        for j, leaf in enumerate(leaves):
            ly, lx = 880 + j * 110, bx + (j - (len(leaves) - 1) / 2) * 24
            lhot = hot or leaf == chosen
            lcol = k.b["accent"] if lhot else "#3E4C5A"
            t = on + 0.35 + j * 0.12
            k.line(f"Hoja · {leaf}", [(bx, 725), (lx, ly)], lcol, 3, at=t, dur=0.3)
            tip = k.dot(f"Punta · {leaf}", (lx, ly), 14, k.b["accent"] if lhot else "#5A6A78")
            if lhot:
                k.glow(tip, k.b["accent"], 26)
            k.pop(tip, t + 0.25)
            k.show(k.label(leaf, (lx, ly + 45), (240, 50), 34, "#FFFFFF" if lhot else "#8A94A6"), t + 0.3)
