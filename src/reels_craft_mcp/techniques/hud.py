"""Sci-fi translucent glass HUD with blurred backdrop, rotating rings, brackets, moving scale, and decoded readings."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board, soft

ABOUT = "panel HUD translúcido futurista con desenfoque, aros giratorios, escala móvil y lecturas decodificadas"
WHEN = "presenta métricas técnicas, telemetría o diagnósticos de sistema"
FIELDS = {
    "title": "text:32",
    "readings[2-4]": {"label": "text:18", "value": "text:16", "on?": "time"},
}
SAMPLE = {
    "title": "INFERENCE CORE · V4",
    "readings": [
        {"label": "THROUGHPUT", "value": "4,280 tok/s", "on": 0.7},
        {"label": "VRAM LOAD", "value": "74.2% ACTIVE", "on": 1.7},
        {"label": "P99 LATENCY", "value": "38.4 ms", "on": 2.7},
        {"label": "DRIFT STATUS", "value": "NOMINAL 0.02", "on": 3.7},
    ],
}
CYAN = "#38BDF8"


def _ons(readings: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(0.8, dur - 1.6)
    return [r.get("on", round(0.6 + i * span / len(readings), 2)) for i, r in enumerate(readings)]


def _decode_expr(text: str, t0: float, dur: float = 0.65) -> str:
    lit = json.dumps(text)
    return (
        f"var s={lit},t0={t0:.3f},d={dur:.3f},g='0123456789ABCDEF#%*/';"
        "var p=Math.max(0,Math.min(1,(time-t0)/d)),lk=Math.floor(p*s.length),st=Math.floor(time*24),o='';"
        "if(time<t0){'';}else{for(var i=0;i<s.length;i++){var c=s.charAt(i);"
        "if(c==' '){o+=' ';}else if(i<lk){o+=c;}else{"
        "o+=g.charAt(Math.floor(Math.abs(Math.sin((i+1)*17.3+st*6.9))*g.length)%g.length);}}o;}"
    )


def _ring(k: Board, name: str, cx: float, cy: float, r: float, a0: float, a1: float, col: str, w: float, speed: float, dash: Tuple[float, float] = None) -> int:
    lyr = k.line(name, k.arc((cx, cy), r, a0, a1, 24), col, w, smooth=True, dash=dash)
    k.set(lyr, "transform/anchor", [cx - 540, cy - 960])
    k.set(lyr, "transform/position", [cx, cy])
    k.expr(lyr, "transform/rotation", f"time*{speed:g}")
    return lyr


def build(k: Board, p: Dict[str, Any]) -> None:
    readings, accent = p["readings"], k.b["accent"]
    ons = _ons(readings, k.d)

    k.bg("#060B16", line="#0F1D33")
    for name, at, col in (("Orbe · Cian", (260, 480), CYAN), ("Orbe · Acento", (800, 960), accent)):
        orb = k.dot(name, at, 360, col)
        k.set(orb, "transform/opacity", 32)
        k.effect(orb, "Gaussian Blur", 1, blurriness=140, repeatEdge=True)

    _ring(k, "Aro fondo · Exterior", 540, 740, 430, 0, 360, CYAN, 3, 7, dash=(16, 18))
    _ring(k, "Aro fondo · Medio", 540, 740, 340, 20, 290, accent, 5, -13)

    blur = k.ec.run("layer.newSolid", name="HUD · Cristal", color="#FFFFFF", width=860, height=940)["layer"]
    k.front(blur)
    k.set(blur, "transform/position", [540, 738])
    k.ec.run("layer.setSwitch", layers=[blur], switch="adjustment", value=True)
    k.effect(blur, "Gaussian Blur", 1, blurriness=34, repeatEdge=True)

    glass = k.box("HUD · Panel", (540, 738), (860, 940), "#0D1A2E", radius=20)
    k.set(glass, "transform/opacity", 56)
    border = k.line("HUD · Borde", [[130, 268], [950, 268], [970, 288], [970, 1188], [950, 1208], [130, 1208], [110, 1188], [110, 288]], CYAN, 3, at=0.0, dur=0.45, closed=True)
    k.set(border, "transform/opacity", 70)

    for sx, sy, dx, dy in ((96, 254, 44, 44), (984, 254, -44, 44), (96, 1222, 44, -44), (984, 1222, -44, -44)):
        k.line("HUD · Escuadra", [(sx, sy + dy), (sx, sy), (sx + dx, sy)], accent, 6, at=0.0, dur=0.28)

    k.show(k.label("SYS // LIVE TELEMETRY", (435, 326), (560, 42), 30, accent, align="left", font=MONO, style="Bold"), 0.08)
    title = k.label(p["title"].upper(), (435, 392), (560, 88), 52, WHITE, align="left", font=MONO, style="Black", lines=2)
    k.slide(title, 0.12, dx=-40, dur=0.3)
    k.line("HUD · Divisor", [(155, 456), (925, 456)], soft(CYAN, "#0D1A2E", 0.55), 2, at=0.2, dur=0.35)

    _ring(k, "Dial · Exterior", 845, 368, 68, 0, 360, CYAN, 3, 24, dash=(8, 8))
    _ring(k, "Dial · Interior", 845, 368, 46, 30, 260, accent, 6, -38)
    k.pop(k.dot("Dial · Centro", (845, 368), 16, WHITE), 0.25)

    step = 146 if len(readings) == 4 else (188 if len(readings) == 3 else 255)
    y0 = 548 if len(readings) == 4 else (575 if len(readings) == 3 else 640)
    for i, (row, on) in enumerate(zip(readings, ons)):
        y = y0 + i * step
        card = k.box(f"Lectura · Fondo {i + 1}", (540, y), (770, step - 20), "#142642", radius=12)
        k.keys(card, "transform/scale", [(on, [15, 100]), (on + 0.25, [100, 100])])
        k.show(card, on, value=62)
        bar = k.box(f"Lectura · Barra {i + 1}", (166, y), (8, step - 46), accent if i == len(readings) - 1 else CYAN, radius=4)
        k.pop(bar, on + 0.04)
        lbl = k.label(row["label"].upper(), (560, y - 28), (710, 40), 34, "#8EB2D9", align="left", font=MONO, style="Bold")
        k.show(lbl, on + 0.06)
        val = k.label(row["value"], (560, y + 20), (710, 56), 52, accent if i == len(readings) - 1 else WHITE, align="left", font=MONO, style="Black")
        k.expr(val, "text/sourceText", _decode_expr(row["value"], on + 0.08))
        k.show(val, on + 0.08)

    ticks = k.line("Escala · Marcas", [(200, 1138), (200, 1156)], CYAN, 3)
    k.ec.run("layer.addShapeItem", layer=ticks, kind="repeater")
    k.set(ticks, "contents/repeater/copies", 32)
    k.set(ticks, "contents/repeater/transform/position", [22, 0])
    k.set(ticks, "transform/opacity", 75)
    k.expr(ticks, "transform/position", "[540 - ((time * 42) % 22), 960]")
    k.line("Escala · Eje", [(185, 1158), (895, 1158)], soft(CYAN, "#0D1A2E", 0.4), 2, at=0.25, dur=0.35)
    k.pop(k.line("Escala · Aguja", [(530, 1122), (550, 1122), (540, 1136)], accent, 3, closed=True, fill=accent), 0.3)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["readings"], 6.0)
    return ([(0.1, "encender")] + [(t, "teclado") for t in ons] + [(ons[-1] + 0.4, "acierto")])[:6]
