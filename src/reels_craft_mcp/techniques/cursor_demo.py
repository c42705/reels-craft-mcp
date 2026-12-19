"""Product demo over a screenshot: a cursor moves, clicks, types and the camera zooms."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, INK, MONO, WHITE, W, Board

ABOUT = "demo de producto sobre una captura: el cursor pulsa, escribe y la cámara acerca"
WHEN = "enseña cómo se usa una app paso a paso"
FIELDS = {"file": "file", "steps[1-5]": {"at": "point", "action": ("click", "hover", "type"), "text?": "text:30", "keys?": "text:16", "on?": "time"}}
SAMPLE = {"file": "app.png", "steps": [
    {"at": [0.12, 0.79], "action": "hover", "text": "Find the weak step", "on": 0.8},
    {"at": [0.86, 0.79], "action": "click", "text": "Open checkout", "on": 2.2},
    {"at": [0.88, 0.03], "action": "click", "text": "Export the report", "keys": "Ctrl E", "on": 4.0}]}
CX, CY, PW, PH = 540, 675, 640, 800
CURSOR = [[0, 0], [0, 56], [14, 43], [25, 68], [36, 63], [25, 38], [44, 38]]


def _ons(steps: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.5 + i * 1.05) for i, s in enumerate(steps)]


def _point(at: Sequence[float], rect: Sequence[float]) -> Tuple[float, float]:
    return rect[0] + at[0] * rect[2], rect[1] + at[1] * rect[3]


def _focus_pt(cx: float, cy: float, z: float, rect: Sequence[float]) -> Tuple[float, float]:
    rx, ry, rw, rh = rect
    if z <= 1.0:
        return CX, CY
    hx, hy = min(rw / 2, PW / (2 * z)), min(rh / 2, PH / (2 * z))
    return min(max(cx, rx + hx), rx + rw - hx), min(max(cy, ry + hy), ry + rh - hy)


def _camera(k: Board, layers: Sequence[int], frames: Sequence[Tuple[float, Sequence[float], float]]) -> int:
    rig = k.null("Cámara · Demo", (CX, CY))
    k.set(rig, "transform/anchor", [0, 0])
    k.carry(rig, *layers)
    k.keys(rig, "transform/scale", [(t, [z * 100, z * 100]) for t, _, z in frames])
    k.keys(rig, "transform/position", [(t, [CX - (x - CX) * z, CY - (y - CY) * z]) for t, (x, y), z in frames])
    return rig


def _cursor(k: Board, at: Sequence[float]) -> int:
    pts = [[W / 2 + x, H / 2 + y] for x, y in CURSOR]
    layer = k.line("Cursor · Puntero", pts, INK, 4, closed=True, fill=WHITE)
    k.shadow(layer, size=24, opacity=45, distance=6)
    k.set(layer, "transform/position", list(at))
    k.set(layer, "transform/scale", [130, 130])
    return layer


def _strip(k: Board, step: Dict[str, Any], on: float, hide: Optional[float]) -> None:
    layers = [k.box("Barra · Paso", (540, 1170), (880, 108), "#16213A", radius=22, stroke="#2E4A7A", width=3)]
    keys = step.get("keys")
    if keys:
        bw = min(310, max(130, len(keys) * 24 + 48))
        bx = 950 - bw / 2
        layers.append(k.box("Tecla · Atajo", (bx, 1170), (bw, 64), k.b["accent"], radius=16))
        layers.append(k.label(keys, (bx, 1170), (bw - 24, 54), 36, INK, style="Bold", font=MONO))
        tw = 950 - bw - 24 - 130
        tx = 130 + tw / 2
    else:
        tw, tx = 820, 540
    if step.get("text"):
        layers.append(k.label(step["text"], (tx, 1170), (tw, 84), 40, WHITE, align="left", lines=2))
    for layer in layers:
        k.show(layer, on, hide=hide)


def build(k: Board, p: Dict[str, Any]) -> None:
    steps, ons, accent = p["steps"], _ons(p["steps"]), k.b["accent"]
    k.bg("ink", line="#1E2A44")
    k.box("Tarjeta · Captura", (CX, CY), (PW + 32, PH + 32), WHITE, radius=36, shadow=True)
    pic, rect = k.picture(p["file"], "IMG · Captura", (CX, CY), (PW, PH))
    matte = k.box("Máscara · Captura", (CX, CY), (PW, PH), WHITE, radius=28)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")
    layers: List[int] = [pic]
    pts = [_point(s["at"], rect) for s in steps]
    for i, (step, (px, py)) in enumerate(zip(steps, pts)):
        on = ons[i]
        nxt = ons[i + 1] if i + 1 < len(ons) else None
        if step["action"] == "click":
            ring = k.line(f"Onda · {i + 1}", k.arc((W / 2, H / 2), 26, 0, 360, 28), accent, 8, closed=True, smooth=True)
            k.set(ring, "transform/position", [px, py])
            k.keys(ring, "transform/scale", [(on, [45, 45]), (on + 0.65, [280, 280])])
            k.keys(ring, "transform/opacity", [(0, 0), (on - 1 / FPS, 0), (on, 100), (on + 0.45, 100), (on + 0.7, 0)], ease=0)
            layers.append(ring)
        elif step["action"] == "hover":
            ring = k.line(f"Aro · {i + 1}", k.arc((px, py), 42, 0, 360, 28), accent, 7, at=on, dur=0.35, closed=True, smooth=True)
            if nxt:
                k.show(ring, on, hide=nxt)
            layers.append(ring)
        else:
            ty = py - 58 if py > rect[1] + 95 else py + 58
            pill = k.box(f"Teclado · {i + 1}", (px, ty), (120, 48), accent, radius=24)
            dots = k.label("···", (px, ty), (96, 40), 38, INK, style="Black")
            for layer in (pill, dots):
                k.pop(layer, on)
                if nxt:
                    k.show(layer, on, hide=nxt)
            layers.extend([pill, dots])
    start = (rect[0] + rect[2] * 0.85, rect[1] + rect[3] * 0.88)
    cursor = _cursor(k, start)
    k.show(cursor, 0.15)
    cpos = [(0.15, list(start))]
    cscale = [(0.15, [130, 130])]
    for i, (step, pt) in enumerate(zip(steps, pts)):
        on = ons[i]
        cpos.append((on, list(pt)))
        if i + 1 < len(steps):
            cpos.append((max(on + 0.1, ons[i + 1] - 0.35), list(pt)))
        if step["action"] == "click":
            cscale += [(on, [130, 130]), (on + 0.1, [98, 98]), (on + 0.25, [130, 130])]
    k.keys(cursor, "transform/position", cpos)
    k.keys(cursor, "transform/scale", cscale)
    layers.append(cursor)
    frames: List[Tuple[float, Sequence[float], float]] = [(0.0, (CX, CY), 1.0)]
    for i, (step, pt) in enumerate(zip(steps, pts)):
        if step["action"] == "click":
            on = ons[i]
            nxt = ons[i + 1] if i + 1 < len(ons) else k.d
            focus = _focus_pt(pt[0], pt[1], 1.65, rect)
            t_out = min(on + 0.95, nxt - 0.1)
            frames += [(max(0.0, on - 0.2), (CX, CY), 1.0), (on + 0.15, focus, 1.65), (max(on + 0.3, t_out - 0.3), focus, 1.65), (t_out, (CX, CY), 1.0)]
    _camera(k, layers, frames)
    for i, step in enumerate(steps):
        _strip(k, step, ons[i], ons[i + 1] if i + 1 < len(ons) else None)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["steps"])
    sound = {"click": "clic", "hover": "aviso", "type": "teclado"}
    return ([(0.2, "foto")] + [(ons[i], sound[s["action"]]) for i, s in enumerate(p["steps"])])[:6]
