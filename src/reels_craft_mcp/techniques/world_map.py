"""Flat dark world map with highlighted countries, dropping pins, curved route and framing camera."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, WHITE, Board, soft

ABOUT = "mapa mundial oscuro con países destacados, pines, ruta curva y cámara"
WHEN = "muestra ubicaciones geográficas, expansión internacional o rutas entre ciudades"
FIELDS = {
    "title?": "text:50",
    "places[1-5]": {"name": "text:20", "lon?": "number", "lat?": "number", "on?": "time"},
    "route?": "bool",
    "countries[1-6]?": "text:30",
}
SAMPLE = {
    "title": "Global AI Hubs",
    "places": [
        {"name": "San Francisco", "lon": -122.4, "lat": 37.8, "on": 0.6},
        {"name": "London", "lon": -0.1, "lat": 51.5, "on": 1.6},
        {"name": "Madrid", "lon": -3.7, "lat": 40.4, "on": 2.5},
        {"name": "Tokyo", "lon": 139.7, "lat": 35.7, "on": 3.5},
    ],
    "route": True,
    "countries": ["United States of America", "United Kingdom", "Spain", "Japan"],
}
DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "countries.json"
CITIES = {"san francisco": (-122.4, 37.8), "new york": (-74.0, 40.7), "london": (-0.1, 51.5), "madrid": (-3.7, 40.4), "paris": (2.3, 48.9), "berlin": (13.4, 52.5), "tokyo": (139.7, 35.7), "singapore": (103.8, 1.35), "sydney": (151.2, -33.9), "dubai": (55.3, 25.2)}
ALIASES = {"united states": "United States of America", "usa": "United States of America", "uk": "United Kingdom"}
MW, MH = 900, 740


def _db() -> Dict[str, List[List[List[float]]]]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))["countries"]


def _country(name: str, db: Dict[str, Any]) -> str:
    low = name.strip().lower()
    if low in ALIASES and ALIASES[low] in db:
        return ALIASES[low]
    return next((k for k in db if k.lower() == low), "")


def _coords(pl: Dict[str, Any], db: Dict[str, Any]) -> Tuple[float, float] | None:
    if pl.get("lon") is not None and pl.get("lat") is not None:
        return float(pl["lon"]), float(pl["lat"])
    if pl["name"].strip().lower() in CITIES:
        return CITIES[pl["name"].strip().lower()]
    cn = _country(pl["name"], db)
    if not cn:
        return None
    big = max(db[cn], key=len)
    return sum(q[0] for q in big) / len(big), sum(q[1] for q in big) / len(big)


def verify(p: Dict[str, Any]) -> List[str]:
    db, errs = _db(), []
    for i, pl in enumerate(p["places"]):
        if (pl.get("lon") is None) != (pl.get("lat") is None):
            errs.append(f"places[{i}]: indica lon y lat juntos")
        elif pl.get("lon") is not None and (not -180 <= pl["lon"] <= 180 or not -90 <= pl["lat"] <= 90):
            errs.append(f"places[{i}]: coordenadas fuera de rango")
        elif _coords(pl, db) is None:
            errs.append(f"places[{i}]: indica lon y lat para '{pl['name']}'")
    return errs + [f"countries[{i}]: país desconocido '{c}'" for i, c in enumerate(p.get("countries") or []) if not _country(c, db)]


def _proj(lon: float, lat: float) -> List[float]:
    ym = lambda la: math.log(math.tan(math.pi / 4 + math.radians(max(-60.0, min(80.0, la))) / 2))
    yt, yb = ym(80.0), ym(-60.0)
    return [round((lon + 180.0) / 360.0 * MW, 1), round(50 + (yt - ym(lat)) / (yt - yb) * (MH - 100), 1)]


def _simp(ring: Sequence[Sequence[float]], tol: float = 2.8) -> List[List[float]]:
    if max(q[0] for q in ring) - min(q[0] for q in ring) > 180:
        east = sum(q[0] >= 0 for q in ring) >= len(ring) / 2
        ring = [[180.0 if east and q[0] < 0 else (-180.0 if not east and q[0] > 0 else q[0]), q[1]] for q in ring]
    pts = [_proj(lon, lat) for lon, lat in ring]
    out = [pts[0]]
    for pt in pts[1:]:
        if abs(pt[0] - out[-1][0]) + abs(pt[1] - out[-1][1]) >= tol:
            out.append(pt)
    return out if len(out) >= 3 else []


def _arc(a: Sequence[float], b: Sequence[float], n: int = 16) -> List[List[float]]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = dy / d, -dx / d
    if ny > 0:
        nx, ny = -nx, -ny
    mx, my = (a[0] + b[0]) / 2 + nx * min(140.0, d * 0.25), (a[1] + b[1]) / 2 + ny * min(140.0, d * 0.25)
    return [[(1 - t) ** 2 * a[0] + 2 * (1 - t) * t * mx + t ** 2 * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * my + t ** 2 * b[1]] for t in (i / (n - 1) for i in range(n))]


def _label_offsets(pts: Sequence[Sequence[float]], names: Sequence[str], cx: float, cy: float, z: float) -> List[Tuple[float, float, float]]:
    vx0, vx1 = cx * z - MW / 2 + 12, cx * z + MW / 2 - 12
    vy0, vy1 = cy * z - MH / 2 + 12, cy * z + MH / 2 - 12
    placed: List[Tuple[float, float, float, float]] = []
    offs: List[Tuple[float, float, float]] = []
    spts = [(px * z, py * z) for px, py in pts]
    for (sx, sy), name in zip(spts, names):
        pw, ph = min(340.0, max(120.0, len(name) * 19 + 40)), 46.0
        cands = [(0, -42), (0, 42), (pw / 2 + 22, 0), (-pw / 2 - 22, 0), (pw / 2 + 18, -36), (-pw / 2 - 18, -36), (pw / 2 + 18, 36), (-pw / 2 - 18, 36), (0, -88), (0, 88)]
        best = None
        for dx, dy in cands:
            lx, ly = max(vx0 + pw / 2, min(vx1 - pw / 2, sx + dx)), max(vy0 + ph / 2, min(vy1 - ph / 2, sy + dy))
            hit_lbl = any(abs(lx - ox) < (pw + ow) * 0.54 and abs(ly - oy) < (ph + oh) * 0.62 for ox, oy, ow, oh in placed)
            hit_pin = any(abs(lx - px2) < pw * 0.52 + 14 and abs(ly - py2) < ph * 0.52 + 14 for px2, py2 in spts)
            if not hit_lbl and not hit_pin:
                best = (lx, ly)
                break
        if best is None:
            best = min(((max(vx0 + pw / 2, min(vx1 - pw / 2, sx + dx)), max(vy0 + ph / 2, min(vy1 - ph / 2, sy + dy))) for dx, dy in cands),
                       key=lambda c: sum(max(0, (pw + ow) * 0.55 - abs(c[0] - ox)) * max(0, (ph + oh) * 0.6 - abs(c[1] - oy)) for ox, oy, ow, oh in placed))
        placed.append((best[0], best[1], pw, ph))
        offs.append(((best[0] - sx) / z, (best[1] - sy) / z, pw))
    return offs


def build(k: Board, p: Dict[str, Any]) -> None:
    db, accent = _db(), k.b["accent"]
    k.bg("ink", line="#131C31")
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 290), (880, 120), 68, WHITE, lines=2, style="Black"), 0.0, dy=-25, dur=0.35)
    k.box("Marco · mapa", (540, 795), (MW + 6, MH + 6), "#0A1224", radius=22, stroke="#243556", width=3)

    main_comp = k.ec.tool("get_comp", {})["id"]
    sub_id = k.ec.run("comp.new", name="Mapa · lienzo", width=MW, height=MH, frameRate=FPS, duration=round(k.d * FPS) / FPS)["comp"]
    k.ec.run("layer.newSolid", name="Fondo · océano", color="#0A1224", width=MW, height=MH)

    hi = {_country(c, db) for c in (p.get("countries") or [])}
    layers: List[int] = [k.line(f"Paralelo {la}", [_proj(-180, la), _proj(180, la)], "#15223C", 1.5) for la in (-30, 0, 30, 60)]
    layers += [k.line(f"Meridiano {lo}", [_proj(lo, -60), _proj(lo, 80)], "#15223C", 1.5) for lo in range(-120, 180, 60)]

    rings = [pt for nm, rs in db.items() if nm not in hi for r in rs if not (len(rs) > 1 and max(max(q[0] for q in r) - min(q[0] for q in r), max(q[1] for q in r) - min(q[1] for q in r)) < 1.8) for pt in [_simp(r)] if pt]
    chunk = max(1, math.ceil(len(rings) / 4))
    for g in range(0, len(rings), chunk):
        l = k.ec.run("layer.newShape", kind="none", name=f"Mapa · base {g // chunk + 1}")["layer"]
        for pts in rings[g:g + chunk]:
            k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill="#1E2B45", stroke="#2F4268", strokeWidth=1.0, space="comp")
        layers.append(k.front(l))

    for idx, cn in enumerate(sorted(hi)):
        l = k.ec.run("layer.newShape", kind="none", name=f"País · {cn}")["layer"]
        for r in db[cn]:
            pts = _simp(r, 1.8)
            if pts:
                k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill=soft(accent, "#1E2B45", 0.48), stroke=accent, strokeWidth=2.0, space="comp")
        k.fade(k.front(l), 0.1 + idx * 0.08, 0.25)
        layers.append(l)

    places = p["places"]
    ons = [pl.get("on", 0.6 + i * 0.8) for i, pl in enumerate(places)]
    pts = [_proj(*_coords(pl, db)) for pl in places]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    z = round(min(2.4, max(1.05, min(MW * 0.56 / max(150.0, max(xs) - min(xs)), MH * 0.56 / max(120.0, max(ys) - min(ys))))), 2)
    cx = max(MW / (2 * z), min(MW - MW / (2 * z), (min(xs) + max(xs)) / 2))
    cy = max(MH / (2 * z), min(MH - MH / (2 * z), (min(ys) + max(ys)) / 2))

    if p.get("route", len(pts) > 1) and len(pts) > 1:
        trail: List[List[float]] = []
        for i in range(1, len(pts)):
            seg = _arc(pts[i - 1], pts[i])
            layers.append(k.line(f"Ruta {i}", seg, accent, 4.8 / z, at=max(0.0, ons[i] - 0.35), dur=0.45, smooth=True))
            trail.extend(seg[:-1] if i < len(pts) - 1 else seg)
        dot = k.dot("Viajero · ruta", trail[0], 20 / z, WHITE, stroke=accent, width=3.5 / z)
        k.glow(dot, accent, 20)
        t0, t1 = max(0.0, ons[0] + 0.1), min(k.d - 0.25, ons[-1] + 0.45)
        k.keys(dot, "transform/position", [(t0 + (t1 - t0) * j / (len(trail) - 1), q) for j, q in enumerate(trail)], ease=0)
        k.show(dot, t0)
        layers.append(dot)

    inv = 1.0 / z
    for i, (pl, (px, py), on, (ox, oy, pw)) in enumerate(zip(places, pts, ons, _label_offsets(pts, [q["name"] for q in places], cx, cy, z))):
        last = i == len(places) - 1
        ring = k.dot(f"Onda · {pl['name']}", (px, py), 36 * inv, "#000000", stroke=accent, width=3 * inv)
        k.set(ring, "contents/group/contents/fill/opacity", 0)
        k.keys(ring, "transform/scale", [(on, [40, 40]), (on + 0.5, [190, 190])])
        k.keys(ring, "transform/opacity", [(max(0.0, on - 1 / FPS), 0), (on, 90), (on + 0.5, 0)], ease=0)
        pin = k.dot(f"Pin · {pl['name']}", (px, py), (24 if last else 18) * inv, accent if last else WHITE, stroke=accent, width=4 * inv)
        k.slide(pin, on, dy=-55 * inv, dur=0.25)
        pill = k.box(f"Etiqueta · {pl['name']}", (px + ox, py + oy), (pw * inv, 44 * inv), "#0B1120", radius=12 * inv, stroke=accent if last else "#2F4268", width=2.2 * inv)
        k.pop(pill, on + 0.08)
        txt = k.label(pl["name"], (px + ox, py + oy), (pw - 18, 40), 34, WHITE, style="Bold", name=f"TXT · {pl['name']}")
        k.keys(txt, "transform/scale", [(on + 0.1, [30 * inv, 30 * inv]), (on + 0.28, [112 * inv, 112 * inv]), (on + 0.38, [100 * inv, 100 * inv])])
        k.show(txt, on + 0.1)
        layers.extend([ring, pin, pill, txt])

    rig = k.null("Cámara · mapa", (0, 0))
    k.carry(rig, *layers)
    cam = [(0.0, (MW / 2, MH / 2), 1.0), (min(0.85, max(0.45, ons[0] + 0.15)), (cx, cy), z)]
    k.keys(rig, "transform/scale", [(t, [zm * 100, zm * 100]) for t, _, zm in cam])
    k.keys(rig, "transform/position", [(t, [MW / 2 - x * zm, MH / 2 - y * zm]) for t, (x, y), zm in cam])

    k.ec.run("comp.open", comp=main_comp)
    layer = k.front(k.ec.run("layer.addItem", item=sub_id, index=1, time=0.0)["layer"])
    k.set(layer, "transform/position", [540, 795])
    k.ec.run("layer.addMask", layer=layer, shape="rounded", rect=[0, 0, MW, MH], roundness=20)
