"""Lista de niveles: filas con colores clásicos y fichas que caen y se acomodan."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import Board, readable

ABOUT = "lista de niveles con fichas que caen y se colocan en su fila"
WHEN = "clasifica opciones o ejemplos por niveles"
FIELDS = {
    "tiers[2-5]": "text:3",
    "items[3-10]": {"text": "text:14", "tier": "text:3", "on?": "time"},
}
SAMPLE = {
    "tiers": ["S", "A", "B", "C"],
    "items": [
        {"text": "Fast setup", "tier": "S", "on": 0.5},
        {"text": "Clear design", "tier": "S", "on": 0.9},
        {"text": "Good value", "tier": "A", "on": 1.3},
        {"text": "Easy to share", "tier": "A", "on": 1.7},
        {"text": "Needs polish", "tier": "B", "on": 2.1},
        {"text": "Limited reach", "tier": "C", "on": 2.5},
    ],
}
COLORS = ("#FF595E", "#FF924C", "#FFCA3A", "#8AC926", "#1982C4")


def verify(p: Dict[str, Any]) -> List[str]:
    tiers = set(p["tiers"])
    return [f"items[{i}].tier: '{it['tier']}' no está en tiers" for i, it in enumerate(p["items"]) if it["tier"] not in tiers]


def build(k: Board, p: Dict[str, Any]) -> None:
    tiers, items = p["tiers"], p["items"]
    n = len(tiers)
    k.bg("ink", line="#1E2A44")
    row_h = min(260, 1010 / n)
    top = 230 + (1010 - row_h * n) / 2
    counts = {t: sum(1 for it in items if it["tier"] == t) for t in tiers}
    max_count = max(counts.values()) or 1
    cols = min(max_count, 5)
    gap = 8
    area_x, area_w = 260, 720
    tile_w = min(240, (area_w - (cols - 1) * gap) / cols)
    ons = [it.get("on", 0.4 + i * min(0.5, (k.d - 1.6) / max(1, len(items) - 1))) for i, it in enumerate(items)]
    for r, tier in enumerate(tiers):
        y = top + r * row_h + row_h / 2
        color = COLORS[r % len(COLORS)]
        k.box(f"Fila · {tier}", (540, y), (900, row_h - 12), "#0F1B33", radius=18, stroke="#2E4A7A", width=3)
        k.box(f"Nivel · {tier}", (170, y), (150, row_h - 12), color, radius=18)
        k.label(tier, (170, y), (130, row_h - 30), 80, readable(color), style="Black", name=f"TXT · Nivel {tier}")
        row_items = [(i, it) for i, it in enumerate(items) if it["tier"] == tier]
        if not row_items:
            continue
        c = counts[tier]
        rows_needed = (c + cols - 1) // cols
        tile_h = min(90, (row_h - 16 - (rows_needed - 1) * gap) / rows_needed)
        total_w = cols * tile_w + (cols - 1) * gap
        start_x = area_x + (area_w - total_w) / 2 + tile_w / 2
        for j, (idx, it) in enumerate(row_items):
            line, col = divmod(j, cols)
            x = start_x + col * (tile_w + gap)
            ty = y + (line - (rows_needed - 1) / 2) * (tile_h + gap)
            tile = k.box(f"Ficha · {it['text']}", (x, ty), (tile_w, tile_h), "#F4F1EA", radius=14, shadow=True)
            txt = k.label(it["text"], (x, ty), (tile_w - 12, tile_h - 8), 34, "#1B2438", lines=2, name=f"TXT · {it['text']}")
            k.carry(tile, txt)
            on = ons[idx]
            k.keys(tile, "transform/position", [(on, [x, ty - 520]), (on + 0.34, [x, ty + 10]), (on + 0.48, [x, ty])])
            k.show(tile, on)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = [it.get("on", 0.4 + i * 0.45) for i, it in enumerate(p["items"])]
    return [(t, "golpe") for t in ons[:6]]
