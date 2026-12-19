"""Notebook, whiteboard or blackboard: a title written by hand and notes with sketched icons."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence

from reels_craft_mcp.techniques.kit import Board

ABOUT = "pizarra o cuaderno con título escrito a mano y notas con iconos dibujados"
WHEN = "resume ideas o pasos sobre una superficie de trabajo"
FIELDS = {
    "surface": ("whiteboard", "notebook", "blackboard"),
    "title": "text:40",
    "notes[2-5]": {"text": "text:60", "icon": ("bulb", "arrow", "check", "cross", "star", "question", "none"), "on?": "time"},
    "circle?": "number",
    "circleOn?": "time",
}
SAMPLE = {
    "surface": "notebook",
    "title": "Plan de lanzamiento",
    "notes": [
        {"text": "Define el problema en una frase", "icon": "bulb", "on": 1.0},
        {"text": "Prueba con cinco usuarios", "icon": "check", "on": 2.0},
        {"text": "Mide y ajusta cada semana", "icon": "arrow", "on": 3.0},
        {"text": "Evita lanzar sin datos", "icon": "cross", "on": 4.0},
    ],
    "circle": 2,
    "circleOn": 4.8,
}
BG = {"whiteboard": "#F7F7F5", "notebook": "#F4F1EA", "blackboard": "#1E2A24"}
INK = {"whiteboard": "#2B2B2B", "notebook": "#2B2B2B", "blackboard": "#F4F1EA"}


def verify(p: Dict[str, Any]) -> List[str]:
    c = p.get("circle")
    return [f"circle: debe ser de 1 a {len(p['notes'])}"] if c is not None and not 1 <= c <= len(p["notes"]) else []


def _j(i: int) -> float:
    return math.sin(i * 12.9898) * 0.5


def _underline(k: Board, x: float, y: float, w: float, color: str, at: float) -> None:
    k.line("Subrayado", [(x - w / 2, y), (x, y + 3), (x + w / 2, y + 1)], color, 4, at=at, dur=0.25, smooth=True)


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=at, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=at + dur, value=100)


def _circle(k: Board, c: Sequence[float], r: Sequence[float], color: str, at: float) -> None:
    pts = [[c[0] + r[0] * math.cos(2 * math.pi * i / 24) + _j(i) * 4, c[1] + r[1] * math.sin(2 * math.pi * i / 24) + _j(i + 7) * 3] for i in range(25)]
    k.line("Círculo", pts, color, 5, at=at, dur=0.6, closed=True, smooth=True)


def _icon(k: Board, kind: str, c: Sequence[float], color: str, on: float) -> None:
    x, y = c
    if kind == "none":
        return
    if kind == "bulb":
        k.line("Icono · bombilla", k.arc((x, y - 4), 22, 200, 520, 9), color, 4, at=on, dur=0.3, smooth=True)
        k.line("Icono · base", [(x - 10, y + 18), (x + 10, y + 18)], color, 4, at=on + 0.15, dur=0.12)
        for j, dx in enumerate((-14, 0, 14)):
            k.line(f"Icono · rayo {j}", [(x + dx, y + 24), (x + dx, y + 32)], color, 3, at=on + 0.2 + j * 0.04, dur=0.1)
    elif kind == "arrow":
        k.line("Icono · flecha", [(x - 22, y + 14), (x + 18, y - 14)], color, 4, at=on, dur=0.25)
        k.line("Icono · punta", [(x + 6, y - 16), (x + 18, y - 14), (x + 16, y - 2)], color, 4, at=on + 0.15, dur=0.15)
    elif kind == "check":
        k.line("Icono · check", [(x - 20, y), (x - 4, y + 16), (x + 20, y - 16)], color, 5, at=on, dur=0.3, smooth=True)
    elif kind == "cross":
        k.line("Icono · cruz 1", [(x - 16, y - 16), (x + 16, y + 16)], color, 5, at=on, dur=0.2)
        k.line("Icono · cruz 2", [(x + 16, y - 16), (x - 16, y + 16)], color, 5, at=on + 0.12, dur=0.2)
    elif kind == "star":
        pts = [[x + (24 if i % 2 == 0 else 10) * math.cos(-math.pi / 2 + i * math.pi / 5), y + (24 if i % 2 == 0 else 10) * math.sin(-math.pi / 2 + i * math.pi / 5)] for i in range(10)]
        k.line("Icono · estrella", pts, color, 4, at=on, dur=0.35, closed=True)
    elif kind == "question":
        k.line("Icono · gancho", k.arc((x, y - 6), 18, 200, 520, 8), color, 4, at=on, dur=0.25, smooth=True)
        k.line("Icono · tallo", [(x, y + 8), (x, y + 18)], color, 4, at=on + 0.15, dur=0.1)
        k.pop(k.dot("Icono · punto", (x, y + 26), 8, color), on + 0.22)


def build(k: Board, p: Dict[str, Any]) -> None:
    surface, ink = p["surface"], INK[p["surface"]]
    k.bg(BG[surface])
    if surface == "notebook":
        for y in range(300, 1300, 70):
            k.line("Renglón", [(90, y), (990, y)], "#D8D2C4", 2)
        k.line("Margen", [(150, 230), (150, 1240)], "#E0A0A0", 3)
    elif surface == "whiteboard":
        for x in range(120, 1000, 120):
            k.line("Cuadrícula", [(x, 230), (x, 1240)], "#E3E3DE", 2)
    else:
        for y in range(300, 1300, 90):
            k.line("Tiza", [(90, y), (990, y)], "#2E3E36", 2)
    _type(k, k.label(p["title"], (540, 310), (860, 160), 72, ink, style="Black", lines=2), 0.2, 1.1)
    _underline(k, 540, 400, 420, ink, 1.5)
    notes = p["notes"]
    ons = [n.get("on", 1.4 + i * 0.9) for i, n in enumerate(notes)]
    ys = [480 + i * (670 / max(1, len(notes) - 1)) for i in range(len(notes))] if len(notes) > 1 else [700]
    for n, y, on in zip(notes, ys, ons):
        _icon(k, n["icon"], (170, y), ink, on)
        k.show(k.label(n["text"], (580, y), (700, 90), 40, ink, align="left", lines=2), on + 0.2)
        w = min(700, 18 * len(n["text"]))
        _underline(k, 230 + w / 2, y + 48, w, ink, on + 0.35)
    if p.get("circle"):
        _circle(k, (540, ys[p["circle"] - 1]), (430, 70), k.b["accent"], p.get("circleOn", k.d - 0.8))
