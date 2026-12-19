"""Line, bar or donut chart that draws itself as the numbers are said."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import GREY, LEFT, RIGHT, WHITE, Board

ABOUT = "gráfico de línea, barras o dona que se dibuja con las cifras dichas"
WHEN = "compara cifras o cuenta cómo evoluciona un dato"
FIELDS = {"title?": "text:60", "kind": ("line", "bars", "donut"), "items[2-7]": {"label": "text:14", "value": "number", "on?": "time"}, "highlight?": "number", "suffix?": "text:6", "source?": "text:70"}
SAMPLE = {"title": "Teams that test with users", "kind": "line", "items": [{"label": "2022", "value": 12, "on": 0.8}, {"label": "2023", "value": 19, "on": 1.6}, {"label": "2024", "value": 31, "on": 2.4}, {"label": "2025", "value": 58, "on": 3.4}], "suffix": "%", "source": "Datos de ejemplo"}
PALETTE = ("#B2DD4C", "#4CC9F0", "#F4A261", "#E5383B", "#9B5DE5", "#FFD166", "#8A94A6")


def verify(p: Dict[str, Any]) -> List[str]:
    values = [i["value"] for i in p["items"]]
    if min(values) < 0 or max(values) <= 0:
        return ["items: usa cifras positivas"]
    return ["highlight: es el número de orden de un elemento, desde 1"] if p.get("highlight") and not 1 <= p["highlight"] <= len(values) else []


def _num(v: float) -> str:
    return f"{v:g}"


def build(k: Board, p: Dict[str, Any]) -> None:
    items, suffix, accent = p["items"], p.get("suffix", ""), k.b["accent"]
    ons = [i.get("on", 0.4 + n * 0.5) for n, i in enumerate(items)]
    star = int(p.get("highlight") or len(items)) - 1
    k.bg("brand", line="#1E2A44")
    if p.get("title"):
        k.label(p["title"], (540, 300), (860, 150), 64, WHITE, lines=2, style="Black")
    if p.get("source"):
        k.label(f"Fuente: {p['source']}" if not p["source"].startswith("Dato") else p["source"], (540, 1225), (860, 40), 28, GREY, style="Medium")
    if p["kind"] == "donut":
        return _donut(k, items, ons, suffix)
    base, height, top = 1090, 620, max(i["value"] for i in items)
    step = (RIGHT - LEFT) / len(items)
    xs = [LEFT + step * (n + 0.5) for n in range(len(items))]
    ys = [base - height * i["value"] / top for i in items]
    k.line("Eje", [(LEFT, base), (RIGHT, base)], GREY, 4, at=0, dur=0.4)
    if p["kind"] == "line":
        for n in range(1, len(items)):
            k.line(f"Tramo {n}", [(xs[n - 1], ys[n - 1]), (xs[n], ys[n])], accent, 12, at=max(0, ons[n] - 0.3), dur=0.35)
    for n, (item, x, y, on) in enumerate(zip(items, xs, ys, ons)):
        hot = n == star
        if p["kind"] == "bars":
            bar = k.box(f"Barra · {item['label']}", (x, (base + y) / 2), (step * 0.62, max(8, base - y)), accent if hot else "#3A4A6B", radius=14)
            k.grow(bar, on, 0.5, axis="y")
        else:
            k.pop(k.dot(f"Punto · {item['label']}", (x, y), 40 if hot else 28, WHITE if hot else accent, stroke=accent, width=8), on)
        k.show(k.label(item["label"], (x, base + 45), (step * 0.95, 50), 38, GREY), on)
        number = k.label(_num(item["value"]) + suffix, (x, y - 62), (step * 0.98, 90), 76 if hot else 48, accent if hot else WHITE, style="Black")
        k.slide(number, on, dy=40)


def _donut(k: Board, items: List[Dict[str, Any]], ons: List[float], suffix: str) -> None:
    total, angle, center, r = sum(i["value"] for i in items), 0.0, (540, 690), 250
    for n, (item, on) in enumerate(zip(items, ons)):
        sweep = 360 * item["value"] / total
        color = PALETTE[n % len(PALETTE)]
        piece = k.line(f"Porción · {item['label']}", k.arc(center, r, angle + 1.5, angle + sweep - 1.5), color, 110, at=on, dur=0.45, smooth=True)
        k.set(piece, "contents/group/contents/stroke/cap", 0)
        col, row = n % 2, n // 2
        x, y = 315 + col * 450, 1065 + row * 56
        k.show(k.dot(f"Clave · {item['label']}", (x - 190, y), 30, color), on)
        k.show(k.label(f"{item['label']}  {_num(item['value'])}{suffix}", (x + 20, y), (370, 50), 38, WHITE, align="left"), on)
        big = k.label(_num(item["value"]) + suffix, center, (300, 150), 120, color, style="Black", name=f"TXT · Centro {item['label']}")
        k.show(big, on, hide=ons[n + 1] if n + 1 < len(items) else None)
        angle += sweep
