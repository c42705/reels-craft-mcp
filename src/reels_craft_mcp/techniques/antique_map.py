"""Vintage parchment nautical map with rhumb lines, compass rose, red dashed route and X."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, SERIF, Board

ABOUT = "mapa antiguo de pergamino con rosa de los vientos, ruta roja y X final"
WHEN = "cuenta una expedición, ruta histórica o trayecto hacia un destino marcado"
FIELDS = {
    "title?": "text:50",
    "places[2-5]": {"name": "text:20", "lon": "number", "lat": "number", "on?": "time"},
}
SAMPLE = {
    "title": "The Spice Route",
    "places": [
        {"name": "Lisbon", "lon": -9.1, "lat": 38.7, "on": 0.6},
        {"name": "Canaries", "lon": -15.4, "lat": 28.1, "on": 1.6},
        {"name": "Cape Verde", "lon": -23.5, "lat": 14.9, "on": 2.6},
        {"name": "Salvador", "lon": -38.5, "lat": -12.9, "on": 3.6},
    ],
}
DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "countries.json"
MW, MH = 880, 800
INK_BROWN, SEPIA, PARCHMENT, CRIMSON = "#3B2414", "#6B4C2E", "#E8DCC2", "#B8251E"


def verify(p: Dict[str, Any]) -> List[str]:
    for i, pl in enumerate(p["places"]):
        if not (-180 <= pl["lon"] <= 180 and -90 <= pl["lat"] <= 90):
            return [f"places[{i}]: coordenadas fuera de rango"]
    return []


def _arc(a: Sequence[float], b: Sequence[float], n: int = 14) -> List[List[float]]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = dy / d, -dx / d
    mx, my = (a[0] + b[0]) / 2 + nx * min(90.0, d * 0.2), (a[1] + b[1]) / 2 + ny * min(90.0, d * 0.2)
    return [[(1 - t) ** 2 * a[0] + 2 * (1 - t) * t * mx + t ** 2 * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * my + t ** 2 * b[1]] for t in (i / (n - 1) for i in range(n))]


def _compass(k: Board, cx: float, cy: float, r: float) -> None:
    for i in range(16):
        ang = math.radians(i * 22.5)
        l = k.line(f"Rumbo {i + 1}", [(cx, cy), (cx + math.sin(ang) * 1150, cy - math.cos(ang) * 1150)], "#A88B63", 1.2)
        k.set(l, "transform/opacity", 45)
    ring = k.dot("Rosa · anillo", (cx, cy), r * 1.32, PARCHMENT, stroke=SEPIA, width=2.5)
    k.set(ring, "contents/group/contents/fill/opacity", 45)
    for step, size, col in ((45, r * 0.72, "#9B7A52"), (0, r, INK_BROWN)):
        l = k.ec.run("layer.newShape", kind="none", name=f"Rosa · puntas {step}")["layer"]
        for i in range(4):
            a = math.radians(i * 90 + step)
            pts = [[cx + math.sin(a) * size, cy - math.cos(a) * size], [cx + math.sin(a + 0.35) * size * 0.22, cy - math.cos(a + 0.35) * size * 0.22], [cx, cy], [cx + math.sin(a - 0.35) * size * 0.22, cy - math.cos(a - 0.35) * size * 0.22]]
            k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill=col, stroke=INK_BROWN, strokeWidth=1.5, space="comp")
        k.front(l)
    k.dot("Rosa · centro", (cx, cy), 10, CRIMSON, stroke=INK_BROWN, width=2)
    k.label("N", (cx, cy - r - 18), (44, 34), 34, INK_BROWN, font=SERIF, style="Black", name="Rosa · Norte")


def _labels(pts: Sequence[Sequence[float]], names: Sequence[str], rose: Tuple[float, float]) -> List[Tuple[float, float, float]]:
    placed: List[Tuple[float, float, float, float]] = [(rose[0], rose[1], 140.0, 150.0)]
    offs: List[Tuple[float, float, float]] = []
    for (px, py), name in zip(pts, names):
        pw, ph = min(340.0, max(130.0, len(name) * 18 + 34)), 48.0
        cands = [(0, -44), (0, 44), (pw / 2 + 24, 0), (-pw / 2 - 24, 0), (pw / 2 + 18, -38), (-pw / 2 - 18, -38), (0, -88), (0, 88)]
        best = None
        for dx, dy in cands:
            lx, ly = max(pw / 2 + 16, min(MW - pw / 2 - 16, px + dx)), max(ph / 2 + 16, min(MH - ph / 2 - 16, py + dy))
            if not any(abs(lx - ox) < (pw + ow) * 0.54 and abs(ly - oy) < (ph + oh) * 0.62 for ox, oy, ow, oh in placed) and not any(abs(lx - qx) < pw * 0.52 + 16 and abs(ly - qy) < ph * 0.52 + 16 for qx, qy in pts):
                best = (lx, ly)
                break
        if best is None:
            best = (max(pw / 2 + 16, min(MW - pw / 2 - 16, px)), max(ph / 2 + 16, min(MH - ph / 2 - 16, py - 44)))
        placed.append((best[0], best[1], pw, ph))
        offs.append((best[0], best[1], pw))
    return offs


def build(k: Board, p: Dict[str, Any]) -> None:
    db = json.loads(DATA_PATH.read_text(encoding="utf-8"))["countries"]
    k.bg(PARCHMENT)
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 290), (880, 120), 68, INK_BROWN, font=SERIF, lines=2, style="Black"), 0.0, dy=-20, dur=0.35)
    k.box("Marco · exterior", (540, 775), (MW + 16, MH + 16), "#DFCFAF", radius=6, stroke=INK_BROWN, width=5, shadow=True)
    k.box("Marco · interior", (540, 775), (MW + 4, MH + 4), PARCHMENT, radius=2, stroke=SEPIA, width=2)

    places = p["places"]
    ons = [pl.get("on", 0.5 + i * 0.85) for i, pl in enumerate(places)]
    lons, lats = [pl["lon"] for pl in places], [pl["lat"] for pl in places]
    mid_lon, mid_lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    cos_lat = max(0.35, math.cos(math.radians(mid_lat)))
    span_x = max(24.0, (max(lons) - min(lons)) * 1.45) * cos_lat
    span_y = max(22.0, (max(lats) - min(lats)) * 1.45)
    scale = min((MW - 140) / span_x, (MH - 140) / span_y)

    def proj(lon: float, lat: float) -> List[float]:
        return [round(MW / 2 + (lon - mid_lon) * cos_lat * scale, 1), round(MH / 2 - (lat - mid_lat) * scale, 1)]

    main_comp = k.ec.tool("get_comp", {})["id"]
    sub_id = k.ec.run("comp.new", name="Pergamino · mapa", width=MW, height=MH, frameRate=FPS, duration=round(k.d * FPS) / FPS)["comp"]
    k.ec.run("layer.newSolid", name="Pergamino · mar", color=PARCHMENT, width=MW, height=MH)

    vis_rings = []
    for rs in db.values():
        for r in rs:
            if max(q[0] for q in r) - min(q[0] for q in r) > 180:
                continue
            pts = [proj(q[0], q[1]) for q in r]
            if any(-150 <= q[0] <= MW + 150 and -150 <= q[1] <= MH + 150 for q in pts):
                out = [pts[0]] + [q for i, q in enumerate(pts[1:]) if abs(q[0] - pts[i][0]) + abs(q[1] - pts[i][1]) >= 2.5]
                if len(out) >= 3:
                    vis_rings.append(out)
    for g in range(0, max(1, len(vis_rings)), max(1, math.ceil(len(vis_rings) / 3))):
        l = k.ec.run("layer.newShape", kind="none", name=f"Costa · sepia {g}")["layer"]
        for pts in vis_rings[g:g + max(1, math.ceil(len(vis_rings) / 3))]:
            k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill="#D6C29C", stroke=SEPIA, strokeWidth=2.2, space="comp")
        k.front(l)

    ppts = [proj(pl["lon"], pl["lat"]) for pl in places]
    corners = [(105, MH - 105), (MW - 105, MH - 105), (105, 105), (MW - 105, 105)]
    rose = max(corners, key=lambda c: min(math.hypot(c[0] - q[0], c[1] - q[1]) for q in ppts))
    _compass(k, rose[0], rose[1], 56)

    for i in range(1, len(ppts)):
        k.line(f"Ruta · tramo {i}", _arc(ppts[i - 1], ppts[i]), CRIMSON, 5.5, at=max(0.0, ons[i] - 0.45), dur=0.5, smooth=True, dash=(18, 12))

    for i, (pl, (px, py), on, (lx, ly, pw)) in enumerate(zip(places, ppts, ons, _labels(ppts, [q["name"] for q in places], rose))):
        if i < len(places) - 1:
            k.pop(k.dot(f"Puerto · {pl['name']}", (px, py), 16, PARCHMENT, stroke=INK_BROWN, width=4), on)
        else:
            for s, dt in ((1, 0.0), (-1, 0.14)):
                k.line(f"X · destino {s}", [(px - 22 * s, py - 22), (px + 22 * s, py + 22)], CRIMSON, 9, at=on + dt, dur=0.18)
        tag = k.box(f"Rótulo · {pl['name']}", (lx, ly), (pw, 44), "#F2E8D0", radius=6, stroke="#B59B72", width=1.8)
        k.set(tag, "transform/opacity", 88)
        k.set(tag, "transform/rotation", -2.2 if i % 2 == 0 else 2.2)
        k.pop(tag, on + 0.08)
        txt = k.label(pl["name"], (lx, ly), (pw - 18, 40), 34, CRIMSON if i == len(places) - 1 else INK_BROWN, font=SERIF, style="Bold Italic", name=f"TXT · {pl['name']}")
        k.set(txt, "transform/rotation", -2.2 if i % 2 == 0 else 2.2)
        k.pop(txt, on + 0.1)

    k.ec.run("comp.open", comp=main_comp)
    layer = k.front(k.ec.run("layer.addItem", item=sub_id, index=1, time=0.0)["layer"])
    k.set(layer, "transform/position", [540, 775])
    k.ec.run("layer.addMask", layer=layer, shape="rect", rect=[0, 0, MW, MH])
