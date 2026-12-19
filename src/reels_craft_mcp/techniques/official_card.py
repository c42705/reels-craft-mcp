"""Ruled official index card with typewritten rows and a rough-edged rubber stamp."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, RED, WHITE, Board, soft

ABOUT = "ficha oficial rayada con filas mecanografiadas letra a letra y sello de goma"
WHEN = "presenta datos estructurados, registros o un veredicto oficial con sello"
FIELDS = {
    "title?": "text:36",
    "rows[2-5]": {"label": "text:18", "value": "text:28", "on?": "time"},
    "stamp": "text:14",
    "stampColor?": "color",
    "stampOn?": "time",
}
SAMPLE = {
    "title": "MODEL AUDIT · 04-B",
    "rows": [
        {"label": "LATENCY P95", "value": "142 ms verified", "on": 0.6},
        {"label": "ACCURACY", "value": "94.2% on holdout", "on": 1.6},
        {"label": "UNIT COST", "value": "$0.08 per 1k calls", "on": 2.6},
        {"label": "RELEASE GATE", "value": "ALL CHECKS PASSED", "on": 3.5},
    ],
    "stamp": "APPROVED",
    "stampColor": "#E5383B",
    "stampOn": 4.5,
}
CARD_BG, RULE_BLUE, RULE_RED = "#F5F0E4", "#B7C7D8", "#D65A5A"


def _ons(rows: List[Dict[str, Any]], dur: float) -> List[float]:
    span = max(1.0, dur - 2.0)
    return [r.get("on", round(0.4 + i * span / len(rows), 2)) for i, r in enumerate(rows)]


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=99.0, value=100)
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=round(at * 30) / 30, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=99.0, newTime=round((at + dur) * 30) / 30, value=100)


def _rect_pts(cx: float, cy: float, w: float, h: float) -> List[List[float]]:
    return [[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2], [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]]


def build(k: Board, p: Dict[str, Any]) -> None:
    rows, accent = p["rows"], k.b["accent"]
    ons = _ons(rows, k.d)
    stamp_on = p.get("stampOn", max(ons[-1] + 0.8, k.d - 1.1))
    stamp_color = p.get("stampColor", RED)

    k.bg("#161A22", line="#202634")
    card = k.box("Ficha · Tarjeta", (540, 740), (860, 940), CARD_BG, radius=14, shadow=True)
    k.slide(card, 0.0, dy=60, dur=0.35)

    tab = k.box("Ficha · Pestaña", (245, 254), (240, 38), accent, radius=10)
    k.pop(tab, 0.12)
    header = k.box("Ficha · Cabecera", (540, 336), (780, 76), INK, radius=10)
    k.grow(header, 0.15, 0.35, axis="x")
    title = k.label((p.get("title") or "OFFICIAL RECORD").upper(), (540, 336), (730, 56), 40, WHITE, align="left", font=MONO, style="Bold")
    _type(k, title, 0.25, 0.45)

    for j, y in enumerate((394, 404)):
        k.line(f"Regla · Cabecera {j + 1}", [(150, y), (930, y)], RULE_RED, 4 if j == 0 else 2, at=0.2 + j * 0.08, dur=0.35)

    step = 116 if len(rows) == 5 else (138 if len(rows) == 4 else 165)
    y0 = 452 if len(rows) == 5 else (465 if len(rows) == 4 else 495)
    for i in range(5):
        ry = y0 + i * step + 50
        if ry < 1010:
            k.line(f"Renglón · {i + 1}", [(150, ry), (930, ry)], RULE_BLUE, 2, at=0.25 + i * 0.04, dur=0.3)

    for i, (row, on) in enumerate(zip(rows, ons)):
        y = y0 + i * step
        nxt = ons[i + 1] if i + 1 < len(rows) else stamp_on
        val_dur = max(0.35, min(0.85, (nxt - on) * 0.65))
        bullet = k.box(f"Marca · {i + 1}", (162, y - 30), (16, 16), accent, radius=3)
        k.pop(bullet, on)
        lbl = k.label(row["label"].upper(), (556, y - 30), (748, 42), 34, soft(INK, CARD_BG, 0.35), align="left", font=MONO, style="Bold")
        _type(k, lbl, on, 0.25)
        val = k.label(row["value"], (540, y + 16), (780, 54), 46 if len(rows) <= 4 else 42, INK, align="left", font=MONO, style="Bold")
        _type(k, val, on + 0.15, val_dur)

    k.show(k.label("OFFICIAL SEAL", (265, 1105), (230, 40), 26, soft(INK, CARD_BG, 0.55), align="left", font=MONO, style="Bold"), 0.3)
    sx, sy = 675, 1092
    outer = k.line("Sello · Borde exterior", _rect_pts(sx, sy, 480, 130), stamp_color, 9, closed=True)
    inner = k.line("Sello · Borde interior", _rect_pts(sx, sy, 456, 106), stamp_color, 4, closed=True)
    stxt = k.label(p["stamp"].upper(), (sx, sy), (430, 84), 62, stamp_color, font=MONO, style="Black")
    stamp_parts = [outer, inner, stxt]
    for part in stamp_parts:
        k.effect(part, "Roughen Edges", 1, border=2.6, edgeSharpness=1.5, scale=22.0, complexity=3.0)
        k.show(part, stamp_on)
    rig = k.null("Sello · Impacto", (sx, sy))
    k.carry(rig, *stamp_parts)
    k.keys(rig, "transform/rotation", [(stamp_on, -18), (stamp_on + 0.16, -9)])
    k.keys(rig, "transform/scale", [(stamp_on, [215, 215]), (stamp_on + 0.14, [96, 96]), (stamp_on + 0.24, [100, 100])])


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["rows"], 6.0)
    stamp_on = p.get("stampOn", ons[-1] + 0.8)
    return ([(0.1, "papel")] + [(t, "teclado") for t in ons[:4]] + [(stamp_on, "golpe")])[:6]
