"""Architecture diagram: nodes, links and glowing packets travelling between them."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence

from reels_craft_mcp.techniques.kit import BOTTOM, GREY, LEFT, RIGHT, TOP, WHITE, Board

ABOUT = "diagrama de arquitectura con nodos, enlaces y paquetes de datos"
WHEN = "explica cómo se conectan las piezas de un sistema"
FIELDS = {
    "nodes[2-7]": {"id": "text:12", "label": "text:16", "kind": ("user", "app", "server", "database", "queue", "ai", "cloud"), "on?": "time", "point?": "point"},
    "links[1-8]": {"from": "text:12", "to": "text:12", "label?": "text:12", "on?": "time", "fails?": "bool"},
}
SAMPLE = {
    "nodes": [
        {"id": "user", "label": "Cliente", "kind": "user", "on": 0.4},
        {"id": "app", "label": "Aplicación", "kind": "app", "on": 0.8},
        {"id": "api", "label": "Servidor API", "kind": "server", "on": 1.2},
        {"id": "db", "label": "Base de datos", "kind": "database", "on": 1.6},
        {"id": "ai", "label": "Modelo de IA", "kind": "ai", "on": 2.0},
    ],
    "links": [
        {"from": "user", "to": "app", "label": "petición", "on": 1.0},
        {"from": "app", "to": "api", "label": "HTTPS", "on": 1.5},
        {"from": "api", "to": "db", "label": "consulta", "on": 2.0},
        {"from": "api", "to": "ai", "label": "inferencia", "on": 2.5},
        {"from": "ai", "to": "db", "label": "fallo", "on": 3.0, "fails": True},
    ],
}
KIND = {"user": "#4CC9F0", "app": "#B2DD4C", "server": "#F4A261", "database": "#9B5DE5", "queue": "#FFD166", "ai": "#FF6B6B", "cloud": "#8A94A6"}
W, H = 210, 160


def verify(p: Dict[str, Any]) -> List[str]:
    ids = {n["id"] for n in p["nodes"]}
    return [f"links[{i}].{s}: '{l[s]}' no es un nodo" for i, l in enumerate(p["links"]) for s in ("from", "to") if l[s] not in ids]


def _layout(nodes: Sequence[Dict[str, Any]]) -> List[Sequence[float]]:
    n = len(nodes)
    rows, cols = max(1, math.ceil(n / 3)), max(1, math.ceil(n / max(1, math.ceil(n / 3))))
    xs = [LEFT + 150 + i * (RIGHT - LEFT - 300) / max(1, cols - 1) for i in range(cols)] if cols > 1 else [540]
    ys = [380 + r * 700 / max(1, rows - 1) for r in range(rows)] if rows > 1 else [700]
    out = []
    for i, node in enumerate(nodes):
        r, c = divmod(i, cols)
        x, y = xs[c], ys[r]
        if node.get("point"):
            x, y = LEFT + node["point"][0] * (RIGHT - LEFT), TOP + node["point"][1] * (BOTTOM - TOP)
        out.append((x, y))
    return out


def _edge(c: Sequence[float], d: Sequence[float], w: float, h: float) -> List[float]:
    dx, dy = d[0] - c[0], d[1] - c[1]
    if not dx and not dy:
        return list(c)
    t = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
    return [c[0] + dx * t, c[1] + dy * t]


def _icon(k: Board, kind: str, c: Sequence[float], color: str, on: float) -> None:
    x, y = c
    if kind == "user":
        k.pop(k.dot("Icono · cabeza", (x, y - 8), 20, color), on)
        k.line("Icono · hombros", [(x - 18, y + 12), (x, y + 4), (x + 18, y + 12)], color, 4, at=on + 0.1, dur=0.2, smooth=True)
    elif kind == "app":
        k.line("Icono · marco", [(x - 16, y - 16), (x + 16, y - 16), (x + 16, y + 16), (x - 16, y + 16), (x - 16, y - 16)], color, 4, at=on, dur=0.3)
        for j in range(2):
            k.line(f"Icono · fila {j}", [(x - 8, y - 4 + j * 10), (x + 8, y - 4 + j * 10)], color, 3, at=on + 0.15 + j * 0.05, dur=0.12)
    elif kind == "server":
        k.line("Icono · caja", [(x - 18, y - 14), (x + 18, y - 14), (x + 18, y + 14), (x - 18, y + 14), (x - 18, y - 14)], color, 4, at=on, dur=0.3)
        for j in range(2):
            k.line(f"Icono · línea {j}", [(x - 12, y - 4 + j * 10), (x + 12, y - 4 + j * 10)], color, 3, at=on + 0.15 + j * 0.05, dur=0.12)
    elif kind == "database":
        k.line("Icono · cuerpo", [(x - 16, y - 10), (x + 16, y - 10), (x + 16, y + 14), (x - 16, y + 14), (x - 16, y - 10)], color, 4, at=on, dur=0.3)
        k.line("Icono · tapa", k.arc((x, y - 10), 16, 270, 90, 5), color, 4, at=on + 0.1, dur=0.2, smooth=True)
    elif kind == "queue":
        for j in range(3):
            k.line(f"Icono · barra {j}", [(x - 16, y - 10 + j * 10), (x + 16, y - 10 + j * 10)], color, 5, at=on + j * 0.08, dur=0.15)
    elif kind == "ai":
        k.pop(k.dot("Icono · núcleo", (x, y), 18, color), on)
        for j, (dx, dy) in enumerate(((-18, -12), (18, -12), (-18, 12), (18, 12))):
            k.pop(k.dot(f"Icono · nodo {j}", (x + dx, y + dy), 8, color), on + 0.1 + j * 0.05)
    else:
        for j, (dx, dy, s) in enumerate(((-12, 2, 20), (12, 2, 20), (0, -8, 24))):
            k.pop(k.dot(f"Icono · nube {j}", (x + dx, y + dy), s, color), on + j * 0.08)


def _packet(k: Board, a: Sequence[float], b: Sequence[float], color: str, start: float, fails: bool) -> None:
    dot = k.dot("Paquete", a, 18, color)
    k.glow(dot, color, 30)
    k.set(dot, "transform/opacity", 0)
    travel = 0.7
    if fails:
        stop = [a[0] + (b[0] - a[0]) * 0.55, a[1] + (b[1] - a[1]) * 0.55]
        k.keys(dot, "transform/position", [(start, list(a)), (start + travel, stop)])
        k.keys(dot, "transform/opacity", [(start, 100)], ease=0)
        for s in (1, -1):
            k.line("Fallo", [[stop[0] - 14 * s, stop[1] - 14], [stop[0] + 14 * s, stop[1] + 14]], "#E5383B", 6, at=start + travel, dur=0.2)
        return
    frames, op, t = [], [], start
    while t < k.d - 0.15:
        frames += [(t, list(a)), (t + travel, list(b))]
        op += [(t, 100), (t + travel, 0)]
        t += travel + 0.5
    k.keys(dot, "transform/position", frames)
    k.keys(dot, "transform/opacity", op, ease=0)


def _link(k: Board, link: Dict[str, Any], by_id: Dict[str, Any], on: float) -> None:
    _, af = by_id[link["from"]]
    _, bt = by_id[link["to"]]
    a, b = _edge(af, bt, W, H), _edge(bt, af, W, H)
    fails = bool(link.get("fails"))
    color = "#E5383B" if fails else k.b["accent"]
    k.arrow(f"Enlace · {link['from']}→{link['to']}", a, b, color, 5, at=on, dur=0.4)
    if link.get("label"):
        dx, dy = b[0] - a[0], b[1] - a[1]
        mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
        if abs(dx) >= abs(dy):
            mid[1] += -110 if dx > 0 else 110
        else:
            mid[0] += 70 if dy > 0 else -70
        k.show(k.label(link["label"], mid, (150, 70), 34, GREY, lines=2), on + 0.2)
    _packet(k, a, b, color, on + 0.3, fails)


def build(k: Board, p: Dict[str, Any]) -> None:
    nodes, links = p["nodes"], p["links"]
    k.bg("ink", line="#1E2A44")
    spots = _layout(nodes)
    by_id = {n["id"]: (n, s) for n, s in zip(nodes, spots)}
    for i, (n, (x, y)) in enumerate(zip(nodes, spots)):
        on = n.get("on", 0.4 + i * 0.35)
        k.pop(k.box(f"Nodo · {n['label']}", (x, y), (W, H), "#0F1B33", radius=18, stroke="#2E4A7A", width=3), on)
        _icon(k, n["kind"], (x, y - 32), KIND[n["kind"]], on + 0.1)
        k.show(k.label(n["label"], (x, y + 40), (186, 80), 34, WHITE, lines=2), on + 0.15)
    for i, link in enumerate(links):
        _link(k, link, by_id, link.get("on", 1.2 + i * 0.4))
