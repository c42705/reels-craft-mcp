"""Isometric 2.5D exploded product layers on a blueprint grid with leader lines and reassembly."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import MONO, WHITE, Board, soft

ABOUT = "vista explosionada isométrica en plano azul con líneas guía y reensamblado"
WHEN = "descompone las capas o partes de un producto, hardware o arquitectura"
FIELDS = {
    "title": "text:45",
    "layers[3-6]": {"name": "text:24", "on?": "time"},
    "closeOn?": "time",
}
SAMPLE = {
    "title": "Smart Sensor Core",
    "layers": [
        {"name": "Sapphire Glass", "on": 0.9},
        {"name": "OLED Matrix", "on": 1.6},
        {"name": "Neural Chipset", "on": 2.3},
        {"name": "Titanium Shell", "on": 3.0},
    ],
    "closeOn": 4.8,
}
PALETTE = ("#60A5FA", "#38BDF8", "#818CF8", "#2DD4BF", "#F4A261", "#94A3B8")


def _slab(k: Board, idx: int, name: str, cx: float, cy: float, color: str) -> int:
    rx, ry, th = 152.0, 54.0, 22.0
    top = [[cx, cy - ry], [cx + rx, cy], [cx, cy + ry], [cx - rx, cy]]
    left = [[cx - rx, cy], [cx, cy + ry], [cx, cy + ry + th], [cx - rx, cy + th]]
    right = [[cx, cy + ry], [cx + rx, cy], [cx + rx, cy + th], [cx, cy + ry + th]]
    l = k.ec.run("layer.newShape", kind="none", name=f"Losa · {idx + 1} {name}")["layer"]
    for pts, fill in ((left, soft(color, "#061529", 0.35)), (right, soft(color, "#040D1A", 0.58)), (top, soft(color, "#0B1F3A", 0.15))):
        k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill=fill, stroke="#D6EBFF", strokeWidth=2.4, space="comp")
    inner = [[cx, cy - ry * 0.62], [cx + rx * 0.62, cy], [cx, cy + ry * 0.62], [cx - rx * 0.62, cy]]
    k.ec.run("shape.newPath", layer=l, vertices=inner, closed=True, fill=False, stroke=soft(color, WHITE, 0.45), strokeWidth=1.4, space="comp")
    return k.front(l)


def build(k: Board, p: Dict[str, Any]) -> None:
    layers, accent = p["layers"], k.b["accent"]
    n = len(layers)
    close_at = p.get("closeOn", max(k.d - 1.15, 3.6))
    ons = [row.get("on", 0.8 + i * min(0.7, (close_at - 1.3) / max(1, n))) for i, row in enumerate(layers)]

    k.bg("#0A2549", line="#184785")
    frame = k.box("Marco · plano", (540, 745), (900, 1010), "#0A2549", radius=6, stroke="#2A66AD", width=2.5)
    k.set(frame, "contents/group/contents/fill/opacity", 0)
    k.slide(k.label(p["title"], (540, 292), (860, 110), 64, WHITE, lines=2, style="Black"), 0.0, dy=-24, dur=0.35)
    k.line("Subtítulo · regla", [(130, 360), (950, 360)], "#3B82F6", 2.5, at=0.1, dur=0.35)

    cx = 310.0
    y_exp = [465.0 + i * (665.0 / (n - 1)) for i in range(n)]
    y_mid = 785.0
    y_asm = [y_mid + (i - (n - 1) / 2) * 24.0 for i in range(n)]

    axis = k.line("Eje · ensamblaje", [(cx, 405), (cx, 1195)], "#4D8CE0", 2.0, at=0.15, dur=0.4, dash=(10, 10))
    k.keys(axis, "transform/opacity", [(0.15, 55), (max(0.5, close_at - 0.1), 55), (close_at + 0.15, 0)], ease=0)

    for i in range(n - 1, -1, -1):
        row, on, ye, ya = layers[i], ons[i], y_exp[i], y_asm[i]
        color = accent if i == n // 2 else PALETTE[i % len(PALETTE)]
        slab = _slab(k, i, row["name"], cx, ye, color)
        rig = k.null(f"Ancla · capa {i + 1}", (cx, ye))
        k.carry(rig, slab)
        t_exp0, t_exp1 = 0.25, min(0.85, max(0.65, ons[0] - 0.05))
        frames = [(0.0, [cx, ya]), (t_exp0, [cx, ya]), (t_exp1, [cx, ye])]
        if close_at < k.d - 0.2:
            frames += [(close_at, [cx, ye]), (min(k.d - 0.1, close_at + 0.55), [540.0, ya + 20.0])]
            k.keys(rig, "transform/scale", [(close_at, [100, 100]), (min(k.d - 0.1, close_at + 0.55), [132, 132])])
        k.keys(rig, "transform/position", frames)

        end_x = cx + 160
        lead = k.line(f"Guía · {row['name']}", [(end_x, ye), (520, ye), (555, ye)], accent if color == accent else "#93C5FD", 3.0, at=on, dur=0.28)
        dot = k.dot(f"Punto · {row['name']}", (end_x, ye), 11, color, stroke=WHITE, width=2)
        k.pop(dot, on)
        badge = k.label(f"{i + 1:02d}", (588, ye), (52, 42), 34, accent if color == accent else "#7DD3FC", font=MONO, style="Bold", name=f"NUM · {i + 1}")
        k.show(badge, on + 0.08)
        txt = k.label(row["name"], (795, ye), (345, 92), 38, WHITE, align="left", style="Bold", lines=2, name=f"TXT · {row['name']}")
        k.slide(txt, on + 0.12, dx=30, dy=0, dur=0.25)
        if close_at < k.d - 0.2:
            for item in (lead, dot, badge, txt):
                k.keys(item, "transform/opacity", [(max(on + 0.35, close_at - 0.25), 100), (close_at, 0)], ease=0)
