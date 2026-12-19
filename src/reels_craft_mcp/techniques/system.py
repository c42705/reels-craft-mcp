"""Architecture diagram: nodes, orthogonal links and glowing packets travelling between them."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import BOTTOM, GREY, LEFT, RIGHT, TOP, WHITE, Board

ABOUT = "diagrama de arquitectura con nodos, enlaces ortogonales y paquetes de datos"
WHEN = "explica cómo se conectan las piezas de un sistema"
FIELDS = {
    "nodes[2-7]": {"id": "text:12", "label": "text:16", "kind": ("user", "app", "server", "database", "queue", "ai", "cloud"), "on?": "time", "point?": "point"},
    "links[1-8]": {"from": "text:12", "to": "text:12", "label?": "text:12", "on?": "time", "fails?": "bool"},
}
SAMPLE = {
    "nodes": [
        {"id": "user", "label": "Client", "kind": "user", "on": 0.4},
        {"id": "app", "label": "Web App", "kind": "app", "on": 0.8},
        {"id": "api", "label": "API Server", "kind": "server", "on": 1.2},
        {"id": "db", "label": "Database", "kind": "database", "on": 1.6},
        {"id": "ai", "label": "AI Model", "kind": "ai", "on": 2.0},
    ],
    "links": [
        {"from": "user", "to": "app", "label": "request", "on": 1.0},
        {"from": "app", "to": "api", "label": "HTTPS", "on": 1.5},
        {"from": "api", "to": "db", "label": "query", "on": 2.0},
        {"from": "api", "to": "ai", "label": "inference", "on": 2.5},
        {"from": "ai", "to": "db", "label": "timeout", "on": 3.0, "fails": True},
    ],
}
KIND = {"user": "#4CC9F0", "app": "#B2DD4C", "server": "#F4A261", "database": "#9B5DE5", "queue": "#FFD166", "ai": "#FF6B6B", "cloud": "#8A94A6"}
NW, NH = 224, 180


def verify(p: Dict[str, Any]) -> List[str]:
    ids = {n["id"] for n in p["nodes"]}
    return [f"links[{i}].{s}: '{l[s]}' no es un nodo" for i, l in enumerate(p["links"]) for s in ("from", "to") if l[s] not in ids]


def _layout(nodes: Sequence[Dict[str, Any]]) -> List[Tuple[float, float]]:
    n = len(nodes)
    cols = 2 if n in (2, 4) else 3
    rows = math.ceil(n / cols)
    xs = [315, 765] if cols == 2 else [206, 540, 874]
    ys = [720] if rows == 1 else ([480, 950] if rows == 2 else [370, 725, 1080])
    out = []
    for i, node in enumerate(nodes):
        r, c = divmod(i, cols)
        if n == 5 and r == 1:
            x = [540, 874][c]
        else:
            x = xs[c]
        y = ys[r]
        if node.get("point"):
            x = LEFT + node["point"][0] * (RIGHT - LEFT)
            y = TOP + node["point"][1] * (BOTTOM - TOP)
        out.append((float(x), float(y)))
    return out


def _icon(k: Board, kind: str, c: Sequence[float], color: str, on: float) -> None:
    x, y = c
    if kind == "user":
        k.pop(k.dot("Icono · cabeza", (x, y - 14), 30, color), on)
        k.line("Icono · hombros", [(x - 28, y + 20), (x, y + 6), (x + 28, y + 20)], color, 6, at=on + 0.1, dur=0.2, smooth=True)
    elif kind == "app":
        k.line("Icono · marco", [(x - 26, y - 24), (x + 26, y - 24), (x + 26, y + 24), (x - 26, y + 24), (x - 26, y - 24)], color, 6, at=on, dur=0.28)
        for j in range(2):
            k.line(f"Icono · fila {j}", [(x - 14, y - 6 + j * 14), (x + 14, y - 6 + j * 14)], color, 5, at=on + 0.14 + j * 0.05, dur=0.12)
    elif kind == "server":
        k.line("Icono · caja", [(x - 28, y - 22), (x + 28, y - 22), (x + 28, y + 22), (x - 28, y + 22), (x - 28, y - 22)], color, 6, at=on, dur=0.28)
        for j in range(2):
            k.line(f"Icono · línea {j}", [(x - 18, y - 6 + j * 14), (x + 18, y - 6 + j * 14)], color, 5, at=on + 0.14 + j * 0.05, dur=0.12)
    elif kind == "database":
        k.line("Icono · cuerpo", [(x - 24, y - 14), (x + 24, y - 14), (x + 24, y + 22), (x - 24, y + 22), (x - 24, y - 14)], color, 6, at=on, dur=0.28)
        k.line("Icono · tapa", k.arc((x, y - 14), 24, 270, 90, 7), color, 6, at=on + 0.1, dur=0.2, smooth=True)
    elif kind == "queue":
        for j in range(3):
            k.line(f"Icono · barra {j}", [(x - 26, y - 16 + j * 16), (x + 26, y - 16 + j * 16)], color, 7, at=on + j * 0.07, dur=0.15)
    elif kind == "ai":
        k.pop(k.dot("Icono · núcleo", (x, y), 26, color), on)
        for j, (dx, dy) in enumerate(((-28, -18), (28, -18), (-28, 18), (28, 18))):
            k.pop(k.dot(f"Icono · nodo {j}", (x + dx, y + dy), 12, color), on + 0.08 + j * 0.04)
    else:
        for j, (dx, dy, s) in enumerate(((-18, 4, 30), (18, 4, 30), (0, -12, 36))):
            k.pop(k.dot(f"Icono · nube {j}", (x + dx, y + dy), s, color), on + j * 0.07)


def _route(a: Tuple[float, float], b: Tuple[float, float], off: float) -> Tuple[List[List[float]], List[float]]:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    if abs(dy) < 20:
        sx, ex = ax + (NW / 2 + 4) * (1 if dx > 0 else -1), bx - (NW / 2 + 4) * (1 if dx > 0 else -1)
        pts = [[sx, ay + off], [ex, by + off]]
        lpos = [(sx + ex) / 2, ay + off + (-46 if off <= 0 else 46)]
    elif abs(dx) < 20:
        sy, ey = ay + (NH / 2 + 4) * (1 if dy > 0 else -1), by - (NH / 2 + 4) * (1 if dy > 0 else -1)
        pts = [[ax + off, sy], [bx + off, ey]]
        lpos = [ax + off + (-72 if off < 0 else 72), (sy + ey) / 2]
    else:
        sy = ay + (NH / 2 + 4) * (1 if dy > 0 else -1)
        ey = by - (NH / 2 + 4) * (1 if dy > 0 else -1)
        my = (ay + by) / 2 + off
        pts = [[ax + off, sy], [ax + off, my], [bx + off, my], [bx + off, ey]]
        lpos = [(ax + bx) / 2 + off, my - 28]
    return pts, lpos


def _packet(k: Board, pts: List[List[float]], color: str, start: float, fails: bool) -> None:
    dot = k.dot("Paquete", pts[0], 18, color)
    k.glow(dot, color, 28)
    k.set(dot, "transform/opacity", 0)
    if fails:
        mid = pts[len(pts) // 2] if len(pts) > 2 else [(pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2]
        k.keys(dot, "transform/position", [(0.0, pts[0]), (start, pts[0]), (start + 0.55, mid)])
        k.keys(dot, "transform/opacity", [(0.0, 0), (start - 1 / 30, 0), (start, 100)], ease=0)
        for s in (1, -1):
            k.line("Fallo", [[mid[0] - 14 * s, mid[1] - 14], [mid[0] + 14 * s, mid[1] + 14]], "#E5383B", 6, at=start + 0.55, dur=0.18)
        return
    pos, op, t = [(0.0, pts[0])], [(0.0, 0)], start
    travel = 0.65
    while t < k.d - 0.25:
        for i, q in enumerate(pts):
            pos.append((t + travel * i / (len(pts) - 1), q))
        op += [(t - 1 / 30, 0), (t, 100), (t + travel, 100), (t + travel + 0.04, 0)]
        t += travel + 0.55
    k.keys(dot, "transform/position", pos, ease=0)
    k.keys(dot, "transform/opacity", op, ease=0)


def build(k: Board, p: Dict[str, Any]) -> None:
    nodes, links = p["nodes"], p["links"]
    k.bg("ink", line="#1E2A44")
    spots = _layout(nodes)
    by_id = {n["id"]: s for n, s in zip(nodes, spots)}
    pairs = {(l["from"], l["to"]) for l in links}
    seen: Dict[Tuple[str, str], int] = {}
    labels: List[Tuple[str, List[float], float]] = []
    for i, link in enumerate(links):
        u, v = link["from"], link["to"]
        key = (min(u, v), max(u, v))
        idx = seen.get(key, 0)
        seen[key] = idx + 1
        off = 0.0
        if (v, u) in pairs:
            off = 30.0 if u < v else -30.0
        elif idx:
            off = (-1 if idx % 2 else 1) * 28.0 * ((idx + 1) // 2)
        pts, lpos = _route(by_id[u], by_id[v], off)
        on = link.get("on", 1.1 + i * 0.38)
        col = "#E5383B" if link.get("fails") else k.b["accent"]
        k.line(f"Enlace · {u}→{v}", pts, col, 6, at=on, dur=0.35)
        b0, b1 = pts[-2], pts[-1]
        ang = math.atan2(b1[1] - b0[1], b1[0] - b0[0])
        wing = [[b1[0] - 22 * math.cos(ang + s * 0.5), b1[1] - 22 * math.sin(ang + s * 0.5)] for s in (1, -1)]
        tip = k.line(f"Enlace · {u}→{v} · punta", [wing[0], b1, wing[1]], col, 6)
        k.show(tip, on + 0.28)
        if link.get("label"):
            labels.append((link["label"], lpos, on + 0.18))
        _packet(k, pts, col, on + 0.3, bool(link.get("fails")))
    for i, (n, (x, y)) in enumerate(zip(nodes, spots)):
        on = n.get("on", 0.4 + i * 0.32)
        k.pop(k.box(f"Nodo · {n['label']}", (x, y), (NW, NH), "#0F1B33", radius=22, stroke="#2E4A7A", width=4), on)
        _icon(k, n["kind"], (x, y - 34), KIND[n["kind"]], on + 0.08)
        k.show(k.label(n["label"], (x, y + 44), (NW - 20, 74), 36, WHITE, lines=2), on + 0.14)
    for text, lpos, on in labels:
        pill = k.box(f"Etiqueta · {text}", lpos, (148, 44), "#0B1120", radius=10)
        k.set(pill, "transform/opacity", 0)
        k.show(pill, on, value=88)
        k.show(k.label(text, lpos, (142, 42), 34, GREY, lines=1), on)


def cues(p: Dict[str, Any]) -> List[Any]:
    return ([(n.get("on", 0.4 + i * 0.3), "tarjeta") for i, n in enumerate(p["nodes"][:3])] + [(l.get("on", 1.2 + i * 0.35), "error" if l.get("fails") else "aviso") for i, l in enumerate(p["links"][:3])])[:6]
