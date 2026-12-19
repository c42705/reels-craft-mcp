"""Product demo over a screenshot: a cursor moves, clicks, types and the camera zooms."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, INK, MONO, WHITE, W, Board

ABOUT = "demo de producto sobre una captura: el cursor pulsa, escribe y la cámara acerca"
WHEN = "enseña cómo se usa una app paso a paso"
FIELDS = {"file": "file", "steps[1-5]": {"at": "point", "action": ("click", "hover", "type"), "text?": "text:30", "keys?": "text:16", "on?": "time"}}
SAMPLE = {"file": "app.png", "steps": [
    {"at": [0.22, 0.18], "action": "click", "text": "Open the new project", "keys": "Ctrl N", "on": 0.7},
    {"at": [0.62, 0.42], "action": "hover", "text": "Check the live preview", "on": 1.9},
    {"at": [0.35, 0.68], "action": "type", "text": "Name it and confirm", "keys": "Enter", "on": 3.1},
    {"at": [0.78, 0.84], "action": "click", "text": "Publish in one click", "on": 4.3},
]}
LEFT, TOP, PW, PH = 220, 300, 640, 800
CURSOR = [[0, 0], [0, 46], [12, 35], [21, 56], [31, 51], [22, 31], [38, 31]]


def _ons(steps: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.5 + i * 1.05) for i, s in enumerate(steps)]


def _point(at: Sequence[float]) -> Tuple[float, float]:
    return LEFT + at[0] * PW, TOP + at[1] * PH


def _camera(k: Board, layers: Sequence[int], frames: Sequence[Tuple[float, Sequence[float], float]]) -> int:
    rig = k.null("Cámara · Demo", (0, 0))
    k.carry(rig, *layers)
    k.keys(rig, "transform/scale", [(t, [z * 100, z * 100, 100]) for t, _, z in frames])
    k.keys(rig, "transform/position", [(t, [W / 2 - x * z, 700 - y * z, 0]) for t, (x, y), z in frames])
    return rig


def _cursor(k: Board, at: Sequence[float]) -> int:
    layer = k.line("Cursor · Puntero", CURSOR, INK, 4, closed=True, fill=WHITE)
    k.set(layer, "transform/position", list(at))
    k.set(layer, "transform/scale", [140, 140, 100])
    return layer


def _strip(k: Board, step: Dict[str, Any], on: float, hide: float | None) -> None:
    layers = [k.box("Barra · Paso", (540, 1175), (860, 100), "#16213A", radius=20, stroke="#2E4A7A", width=2)]
    keys = step.get("keys")
    if keys:
        bw = min(300, max(120, len(keys) * 22 + 44))
        layers.append(k.box("Tecla · Atajo", (946 - bw / 2, 1175), (bw, 60), k.b["accent"], radius=30))
        layers.append(k.label(keys, (946 - bw / 2, 1175), (bw - 24, 52), 34, INK, style="Bold", font=MONO))
        tw, tx = 946 - bw - 16 - 134, 134 + (946 - bw - 16 - 134) / 2
    else:
        tw, tx = 812, 540
    if step.get("text"):
        layers.append(k.label(step["text"], (tx, 1175), (tw, 80), 36, WHITE, align="left", lines=2))
    for layer in layers:
        k.show(layer, on, hide=hide)


def build(k: Board, p: Dict[str, Any]) -> None:
    steps, ons, accent = p["steps"], _ons(p["steps"]), k.b["accent"]
    k.bg("ink", line="#1E2A44")
    k.box("Tarjeta · Captura", (540, 700), (672, 832), WHITE, radius=36, shadow=True)
    pic, _ = k.picture(p["file"], "IMG · Captura", (540, 700), (PW, PH))
    matte = k.box("Máscara · Captura", (540, 700), (PW, PH), WHITE, radius=28)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")
    layers: List[int] = [pic]
    for i, step in enumerate(steps):
        on, nxt = ons[i], ons[i + 1] if i + 1 < len(ons) else None
        px, py = _point(step["at"])
        if step["action"] == "click":
            ring = k.line(f"Onda · {i + 1}", k.arc((0, 0), 24, 0, 360, 24), accent, 8, closed=True, smooth=True)
            k.set(ring, "transform/position", [px, py])
            k.keys(ring, "transform/scale", [(on, [40, 40, 100]), (on + 0.5, [260, 260, 100])])
            k.show(ring, on, hide=on + 0.5)
            layers.append(ring)
        elif step["action"] == "hover":
            ring = k.line(f"Aro · {i + 1}", k.arc((px, py), 40, 0, 360, 24), accent, 6, at=on, dur=0.35, closed=True, smooth=True)
            if nxt:
                k.keys(ring, "transform/opacity", [(nxt - 1 / FPS, 100), (nxt, 0)], ease=0)
            layers.append(ring)
        else:
            py = py - 55 if py > TOP + 90 else py + 55
            pill = k.box(f"Teclado · {i + 1}", (px, py), (110, 46), accent, radius=23)
            dots = k.label("···", (px, py), (90, 40), 34, INK, style="Black")
            for layer in (pill, dots):
                k.pop(layer, on)
                if nxt:
                    k.keys(layer, "transform/opacity", [(nxt - 1 / FPS, 100), (nxt, 0)], ease=0)
            layers.extend([pill, dots])
    start = (LEFT + PW * 0.85, TOP + PH * 0.88)
    cursor = _cursor(k, start)
    k.show(cursor, 0.15)
    k.keys(cursor, "transform/position", [(0.15, list(start))] + [(ons[i], list(_point(s["at"]))) for i, s in enumerate(steps)])
    layers.append(cursor)
    frames: List[Tuple[float, Sequence[float], float]] = [(0, (540, 700), 1.0)]
    for i, step in enumerate(steps):
        if step["action"] == "click":
            on, at = ons[i], _point(step["at"])
            frames += [(on, (540, 700), 1.0), (on + 0.3, at, 1.7), (on + 0.65, at, 1.7), (on + 0.95, (540, 700), 1.0)]
    _camera(k, layers, frames)
    for i, step in enumerate(steps):
        _strip(k, step, ons[i], ons[i + 1] if i + 1 < len(ons) else None)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["steps"])
    sound = {"click": "clic", "hover": "aviso", "type": "teclado"}
    return ([(0.2, "foto")] + [(ons[i], sound[s["action"]]) for i, s in enumerate(p["steps"])])[:6]
