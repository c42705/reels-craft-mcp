"""Rotating 3D Earth with Sphere Wrap, atmosphere glow, starfield and target pin."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Sequence

from reels_craft_mcp.techniques.kit import FPS, MONO, WHITE, Board

ABOUT = "globo terráqueo 3D que gira hasta un lugar con atmósfera, estrellas y pin"
WHEN = "sitúa un país, ciudad o mercado a escala global sobre la Tierra girando"
FIELDS = {
    "title?": "text:50",
    "place": {"name": "text:20", "lon": "number", "lat": "number"},
    "on?": "time",
}
SAMPLE = {
    "title": "Next Launch Market",
    "place": {"name": "Tokyo", "lon": 139.7, "lat": 35.7},
    "on": 2.4,
}
DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "countries.json"
EW, EH = 1440, 720
CENTER, RADIUS = (540, 760), 335


def verify(p: Dict[str, Any]) -> List[str]:
    lon, lat = p["place"]["lon"], p["place"]["lat"]
    return ["place: lon (-180..180) o lat (-90..90) fuera de rango"] if not (-180 <= lon <= 180 and -90 <= lat <= 90) else []


def _eq_proj(lon: float, lat: float) -> List[float]:
    return [round((lon + 180.0) / 360.0 * EW, 1), round((90.0 - lat) / 180.0 * EH, 1)]


def _simp(ring: Sequence[Sequence[float]], tol: float = 3.2) -> List[List[float]]:
    if max(q[0] for q in ring) - min(q[0] for q in ring) > 180:
        east = sum(q[0] >= 0 for q in ring) >= len(ring) / 2
        ring = [[180.0 if east and q[0] < 0 else (-180.0 if not east and q[0] > 0 else q[0]), q[1]] for q in ring]
    pts = [_eq_proj(lon, lat) for lon, lat in ring]
    out = [pts[0]]
    for pt in pts[1:]:
        if abs(pt[0] - out[-1][0]) + abs(pt[1] - out[-1][1]) >= tol:
            out.append(pt)
    return out if len(out) >= 3 else []


def build(k: Board, p: Dict[str, Any]) -> None:
    db = json.loads(DATA_PATH.read_text(encoding="utf-8"))["countries"]
    accent, pl = k.b["accent"], p["place"]
    lon, lat = float(pl["lon"]), float(pl["lat"])
    on = p.get("on", min(k.d - 1.5, 2.4))

    k.bg("#050914")
    rng = random.Random(42)
    star_pts = []
    while len(star_pts) < 65:
        sx, sy = rng.randint(35, 1045), rng.randint(60, 1840)
        if math.hypot(sx - CENTER[0], sy - CENTER[1]) > RADIUS + 48:
            star_pts.append((sx, sy, rng.randint(2, 5)))
    stars_layer = k.ec.run("layer.newShape", kind="none", name="Estrellas · fondo")["layer"]
    for sx, sy, sz in star_pts:
        k.ec.run("shape.newPath", layer=stars_layer, vertices=[[sx - sz, sy], [sx, sy - sz], [sx + sz, sy], [sx, sy + sz]], closed=True, fill="#B8CCE8", stroke=False, strokeWidth=0, space="comp")
    k.front(stars_layer)
    for j in range(7):
        sx, sy, _ = star_pts[j * 9]
        st = k.dot(f"Estrella · brillo {j + 1}", (sx, sy), 9, WHITE)
        k.glow(st, "#7DD3FC", 18)
        k.expr(st, "transform/opacity", f"40+60*Math.sin(time*3.2+{j * 1.4})")

    if p.get("title"):
        k.slide(k.label(p["title"], (540, 290), (880, 120), 68, WHITE, lines=2, style="Black"), 0.0, dy=-25, dur=0.35)

    halo = k.dot("Atmósfera · brillo", CENTER, RADIUS * 2 + 12, "#071D3D", stroke="#38BDF8", width=10)
    k.glow(halo, "#38BDF8", 95)
    k.pop(halo, 0.0, big=105, dur=0.45)

    main_comp = k.ec.tool("get_comp", {})["id"]
    sub_id = k.ec.run("comp.new", name="Mapa · equirectangular", width=EW, height=EH, frameRate=FPS, duration=round(k.d * FPS) / FPS)["comp"]
    k.ec.run("layer.newSolid", name="Fondo · océano", color="#092147", width=EW, height=EH)
    for la in (-60, -30, 0, 30, 60):
        k.line(f"Paralelo {la}", [_eq_proj(-180, la), _eq_proj(180, la)], "#123468", 1.5)
    for lo in range(-150, 180, 30):
        k.line(f"Meridiano {lo}", [_eq_proj(lo, -90), _eq_proj(lo, 90)], "#123468", 1.5)

    rings = [pt for rs in db.values() for r in rs if not (len(rs) > 1 and max(max(q[0] for q in r) - min(q[0] for q in r), max(q[1] for q in r) - min(q[1] for q in r)) < 1.8) for pt in [_simp(r)] if pt]
    chunk = max(1, math.ceil(len(rings) / 4))
    for g in range(0, len(rings), chunk):
        l = k.ec.run("layer.newShape", kind="none", name=f"Tierra · masa {g // chunk + 1}")["layer"]
        for pts in rings[g:g + chunk]:
            k.ec.run("shape.newPath", layer=l, vertices=pts, closed=True, fill="#243D66", stroke="#4E79B5", strokeWidth=1.5, space="comp")
        k.front(l)
    k.dot("Objetivo · textura", _eq_proj(lon, lat), 16, accent, stroke=WHITE, width=3)

    k.ec.run("comp.open", comp=main_comp)
    globe = k.front(k.ec.run("layer.addItem", item=sub_id, index=1, time=0.0)["layer"])
    k.set(globe, "transform/position", list(CENTER))
    k.effect(globe, "Sphere Wrap", 1, radius=RADIUS, offset=[EW / 2, EH / 2], lightIntensity=115, lightDirection=-45, lightHeight=55, ambient=26, diffuse=85, specular=22, roughness=0.25)
    k.keys(globe, "effects/#1/rotationY", [(0.0, -lon - 140.0), (on, -lon)])
    k.pop(globe, 0.0, big=105, dur=0.45)

    px, py = CENTER[0], CENTER[1] - RADIUS * math.sin(math.radians(lat))
    ring = k.dot("Onda · destino", (px, py), 46, "#000000", stroke=accent, width=4)
    k.set(ring, "contents/group/contents/fill/opacity", 0)
    k.keys(ring, "transform/scale", [(on, [40, 40]), (on + 0.65, [240, 240])])
    k.keys(ring, "transform/opacity", [(max(0.0, on - 1 / FPS), 0), (on, 95), (on + 0.65, 0)], ease=0)

    pin = k.dot(f"Pin · {pl['name']}", (px, py), 24, accent, stroke=WHITE, width=4)
    k.glow(pin, accent, 24)
    k.slide(pin, on, dy=-65, dur=0.28)

    pw = min(540, max(190, len(pl["name"]) * 24 + 68))
    ly = py - 72 if py > 500 else py + 72
    pill = k.box("Etiqueta · lugar", (px, ly), (pw, 66), "#091122", radius=18, stroke=accent, width=3, shadow=True)
    k.pop(pill, on + 0.1)
    k.show(k.label(pl["name"], (px, ly), (pw - 32, 54), 42, WHITE, style="Black", name=f"TXT · {pl['name']}"), on + 0.12)

    coords_txt = f"{abs(lat):.1f}°{'N' if lat >= 0 else 'S'}  {abs(lon):.1f}°{'E' if lon >= 0 else 'W'}"
    k.slide(k.label(coords_txt, (540, 1165), (420, 48), 34, accent, font=MONO, style="Bold", name="TXT · Coordenadas"), on + 0.2, dy=20)
