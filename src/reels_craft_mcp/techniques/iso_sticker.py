"""Isometric extruded vector stickers with thick black outlines on a vivid flat background."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, WHITE, Board, soft

ABOUT = "iconos isométricos extruidos con borde negro grueso tipo pegatina"
WHEN = "enumera conceptos, herramientas, productos o pilares de forma visual y pop"
FIELDS = {
    "title?": "text:45",
    "items[1-4]": {"icon": ("laptop", "phone", "box", "chart", "rocket", "bulb", "coin", "gear"), "label": "text:18", "on?": "time"},
}
SAMPLE = {
    "title": "Modern Growth Stack",
    "items": [
        {"icon": "rocket", "label": "Fast Launch", "on": 0.5},
        {"icon": "chart", "label": "Live Metrics", "on": 1.3},
        {"icon": "bulb", "label": "Smart Ideas", "on": 2.1},
        {"icon": "coin", "label": "High Margin", "on": 2.9},
    ],
}
COLORS = ("#FF6B6B", "#B2DD4C", "#FFD166", "#38BDF8")
OUT = "#0B0F19"


def _round(k: Board, layer: int) -> None:
    """Round joins in every path of the layer: the default ones leave spikes."""
    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if str(node.get("path", "")).endswith("/stroke/join"):
                k.set(layer, node["path"], 1)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(k.ec.tool("get_layer", {"layer": layer}))


def _iso(cx: float, cy: float, s: float, x: float, y: float, z: float) -> List[float]:
    return [round(cx + (x - y) * 0.866 * s, 1), round(cy + (x + y) * 0.5 * s - z * s, 1)]


def _prism(cx: float, cy: float, s: float, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, col: str) -> List[Tuple[List[List[float]], str]]:
    p = lambda x, y, z: _iso(cx, cy, s, x, y, z)
    return [
        ([p(x0, y1, z0), p(x1, y1, z0), p(x1, y1, z1), p(x0, y1, z1)], soft(col, "#000000", 0.22)),
        ([p(x1, y0, z0), p(x1, y1, z0), p(x1, y1, z1), p(x1, y0, z1)], soft(col, "#000000", 0.42)),
        ([p(x0, y0, z1), p(x1, y0, z1), p(x1, y1, z1), p(x0, y1, z1)], col),
    ]


def _poly_ext(cx: float, cy: float, s: float, pts2d: Sequence[Tuple[float, float]], z0: float, z1: float, col: str) -> List[Tuple[List[List[float]], str]]:
    faces = []
    for i in range(len(pts2d)):
        ax, ay = pts2d[i]
        bx, by = pts2d[(i + 1) % len(pts2d)]
        if (ax + bx) > -0.2 or (ay + by) > -0.2:
            faces.append(([_iso(cx, cy, s, ax, ay, z0), _iso(cx, cy, s, bx, by, z0), _iso(cx, cy, s, bx, by, z1), _iso(cx, cy, s, ax, ay, z1)], soft(col, "#000000", 0.35)))
    faces.append(([_iso(cx, cy, s, x, y, z1) for x, y in pts2d], col))
    return faces


def _upright_ext(cx: float, cy: float, s: float, pts_xz: Sequence[Tuple[float, float]], y0: float, y1: float, col: str) -> List[Tuple[List[List[float]], str]]:
    faces = []
    for i in range(len(pts_xz)):
        ax, az = pts_xz[i]
        bx, bz = pts_xz[(i + 1) % len(pts_xz)]
        if ax + bx > -0.2 or az + bz > -0.2:
            faces.append(([_iso(cx, cy, s, ax, y0, az), _iso(cx, cy, s, bx, y0, bz), _iso(cx, cy, s, bx, y1, bz), _iso(cx, cy, s, ax, y1, az)], soft(col, "#000000", 0.32)))
    faces.append(([_iso(cx, cy, s, x, y1, z) for x, z in pts_xz], col))
    return faces


def _faces(icon: str, cx: float, cy: float, s: float, col: str) -> List[Tuple[List[List[float]], str]]:
    if icon == "box":
        return _prism(cx, cy, s, -1.0, 1.0, -1.0, 1.0, -0.9, 0.9, col) + [([_iso(cx, cy, s, -0.22, -1.0, 0.91), _iso(cx, cy, s, 0.22, -1.0, 0.91), _iso(cx, cy, s, 0.22, 1.0, 0.91), _iso(cx, cy, s, -0.22, 1.0, 0.91)], WHITE)]
    if icon == "laptop":
        return _prism(cx, cy, s, -1.25, 1.25, -0.8, 0.95, -0.7, -0.45, "#CBD5E1") + _prism(cx, cy, s, -1.25, 1.25, -0.8, -0.55, -0.45, 1.1, "#334155") + [([_iso(cx, cy, s, -1.05, -0.53, -0.28), _iso(cx, cy, s, 1.05, -0.53, -0.28), _iso(cx, cy, s, 1.05, -0.53, 0.92), _iso(cx, cy, s, -1.05, -0.53, 0.92)], col)]
    if icon == "phone":
        return _prism(cx, cy, s, -0.68, 0.68, -0.25, 0.25, -1.1, 1.15, "#1E293B") + [([_iso(cx, cy, s, -0.54, 0.26, -0.88), _iso(cx, cy, s, 0.54, 0.26, -0.88), _iso(cx, cy, s, 0.54, 0.26, 0.92), _iso(cx, cy, s, -0.54, 0.26, 0.92)], col)]
    if icon == "chart":
        return _prism(cx, cy, s, -1.2, 1.2, -0.8, 0.8, -0.9, -0.65, "#E2E8F0") + _prism(cx, cy, s, -1.0, -0.45, -0.2, 0.35, -0.65, 0.1, "#38BDF8") + _prism(cx, cy, s, -0.25, 0.3, -0.2, 0.35, -0.65, 0.65, "#FFD166") + _prism(cx, cy, s, 0.5, 1.05, -0.2, 0.35, -0.65, 1.25, col)
    if icon == "coin":
        rim = [(math.cos(math.radians(a)) * 1.05, math.sin(math.radians(a)) * 1.05) for a in range(0, 360, 24)]
        star = [(math.cos(math.radians(a)) * (0.58 if i % 2 == 0 else 0.26), math.sin(math.radians(a)) * (0.58 if i % 2 == 0 else 0.26)) for i in range(8) for a in (i * 45,)]
        return _upright_ext(cx, cy, s, rim, -0.26, 0.26, "#FFD166") + _upright_ext(cx, cy, s, star, 0.26, 0.35, "#FFF3B0")
    if icon == "gear":
        pts = [(math.cos(math.radians(a)) * (1.15 if i % 4 in (0, 1) else 0.78), math.sin(math.radians(a)) * (1.15 if i % 4 in (0, 1) else 0.78)) for i in range(32) for a in (i * 11.25,)]
        return _poly_ext(cx, cy, s, pts, -0.28, 0.28, col) + _poly_ext(cx, cy, s, [(math.cos(math.radians(a)) * 0.34, math.sin(math.radians(a)) * 0.34) for a in range(0, 360, 45)], 0.29, 0.35, OUT)
    if icon == "bulb":
        glass = [(0.48, -0.35), (0.88, 0.15), (0.95, 0.7), (0.65, 1.18), (0.0, 1.35), (-0.65, 1.18), (-0.95, 0.7), (-0.88, 0.15), (-0.48, -0.35)]
        return _prism(cx, cy, s, -0.44, 0.44, -0.25, 0.25, -1.08, -0.35, "#94A3B8") + _upright_ext(cx, cy, s, glass, -0.28, 0.28, "#FFD166") + _upright_ext(cx, cy, s, [(-0.22, 0.15), (0.22, 0.15), (0.12, 0.75), (-0.12, 0.75)], 0.28, 0.33, WHITE)
    # rocket
    flame = [(-0.28, -0.65), (0.28, -0.65), (0.0, -1.35)]
    fins = [(-1.05, -0.85), (-0.52, -0.15), (-0.52, -0.65), (0.52, -0.65), (0.52, -0.15), (1.05, -0.85)]
    body = [(-0.52, -0.65), (0.52, -0.65), (0.52, 0.55), (0.0, 1.35), (-0.52, 0.55)]
    return _upright_ext(cx, cy, s, flame, -0.14, 0.14, "#FFD166") + _upright_ext(cx, cy, s, fins[:3], -0.14, 0.14, "#FF6B6B") + _upright_ext(cx, cy, s, fins[3:], -0.14, 0.14, "#FF6B6B") + _upright_ext(cx, cy, s, body, -0.32, 0.32, WHITE) + _upright_ext(cx, cy, s, [(-0.52, 0.55), (0.52, 0.55), (0.0, 1.35)], -0.32, 0.34, col) + _upright_ext(cx, cy, s, [(0.24, 0.25), (0, 0.49), (-0.24, 0.25), (0, 0.01)], 0.32, 0.38, "#38BDF8")


def _sticker(k: Board, idx: int, item: Dict[str, Any], cx: float, cy: float, s: float, on: float) -> None:
    col = COLORS[idx % len(COLORS)]
    faces = _faces(item["icon"], cx, cy, s, col)
    sh = k.ec.run("layer.newShape", kind="none", name=f"Sombra · {item['label']}")["layer"]
    for pts, _ in faces:
        k.ec.run("shape.newPath", layer=sh, vertices=[[q[0] + 10, q[1] + 14] for q in pts], closed=True, fill=OUT, stroke=OUT, strokeWidth=26, space="comp")
    _round(k, k.front(sh))
    k.show(sh, on)

    l = k.ec.run("layer.newShape", kind="none", name=f"Sticker · {item['label']}")["layer"]
    for pts, _ in faces:
        k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill=OUT, stroke=OUT, strokeWidth=26, space="comp")
    for pts, fill in faces:
        k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill=fill, stroke=OUT, strokeWidth=5.0, space="comp")
    _round(k, k.front(l))
    k.show(l, on)

    rig = k.null(f"Grupo · {item['label']}", (cx, cy))
    k.carry(rig, sh, l)
    tilt = -4.5 if idx % 2 == 0 else 4.5
    k.keys(rig, "transform/scale", [(on, [25, 25]), (on + 0.18, [118, 118]), (on + 0.3, [94, 94]), (on + 0.4, [100, 100])])
    k.keys(rig, "transform/rotation", [(on, -tilt * 3), (on + 0.25, tilt * 1.4), (on + 0.4, tilt)])

    pill = k.box(f"Etiqueta · {item['label']}", (cx, cy + 165), (370, 74), WHITE, radius=20, stroke=OUT, width=8, shadow=True)
    k.set(pill, "transform/rotation", tilt * 0.5)
    k.pop(pill, on + 0.08, big=115)
    txt = k.label(item["label"], (cx, cy + 165), (336, 56), 38, INK, style="Black", name=f"TXT · {item['label']}")
    k.set(txt, "transform/rotation", tilt * 0.5)
    k.pop(txt, on + 0.1, big=115)


def build(k: Board, p: Dict[str, Any]) -> None:
    items = p["items"]
    k.bg("#2563EB")
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 290), (880, 115), 68, WHITE, lines=2, style="Black"), 0.0, dy=-25, dur=0.35)
    spots = {
        1: [(540, 720, 118)],
        2: [(315, 720, 90), (765, 720, 90)],
        3: [(315, 560, 78), (765, 560, 78), (540, 955, 78)],
        4: [(315, 540, 74), (765, 540, 74), (315, 935, 74), (765, 935, 74)],
    }[len(items)]
    for i, (item, (cx, cy, s)) in enumerate(zip(items, spots)):
        _sticker(k, i, item, cx, cy, s, item.get("on", 0.5 + i * 0.75))
