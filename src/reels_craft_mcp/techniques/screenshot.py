"""Screenshot in a rounded card: the camera zooms to each area and marks it."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, RED, WHITE, Board

ABOUT = "captura de una app en tarjeta redondeada, con cámara que acerca y marcas dibujadas"
WHEN = "enseña una pantalla, un panel o un flujo paso a paso"
FIELDS = {
    "file": "file",
    "steps[1-5]": {"area": "area", "mark": ("spotlight", "circle", "arrow", "underline", "none"), "note?": "text:40", "zoom?": "number", "on?": "time"},
    "checklist?": "bool",
}
SAMPLE = {"file": "app.png", "steps": [
    {"area": [0.78, 0.0, 0.21, 0.06], "mark": "circle", "note": "The report is one click away", "zoom": 2, "on": 0.6},
    {"area": [0.03, 0.22, 0.94, 0.36], "mark": "spotlight", "note": "Sign-ups grow every week", "zoom": 1.1, "on": 2.4},
    {"area": [0.8, 0.77, 0.17, 0.08], "mark": "arrow", "note": "Checkout is where we lose them", "zoom": 2, "on": 4.0}]}
CX, CY, PW, PH = 540, 675, 640, 800


def _ons(steps: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.6 + i * 1.4) for i, s in enumerate(steps)]


def _area(area: Sequence[float], rect: Sequence[float]) -> Tuple[float, float, float, float]:
    rx, ry, rw, rh = rect
    return rx + (area[0] + area[2] / 2) * rw, ry + (area[1] + area[3] / 2) * rh, area[2] * rw, area[3] * rh


def _focus_pt(cx: float, cy: float, z: float, rect: Sequence[float]) -> Tuple[float, float]:
    rx, ry, rw, rh = rect
    if z <= 1.0:
        return CX, CY
    hx, hy = min(rw / 2, PW / (2 * z)), min(rh / 2, PH / (2 * z))
    return min(max(cx, rx + hx), rx + rw - hx), min(max(cy, ry + hy), ry + rh - hy)


def _camera(k: Board, layers: Sequence[int], frames: Sequence[Tuple[float, Sequence[float], float]]) -> int:
    rig = k.null("Cámara · Captura", (CX, CY))
    k.set(rig, "transform/anchor", [0, 0])
    k.carry(rig, *layers)
    k.keys(rig, "transform/scale", [(t, [z * 100, z * 100]) for t, _, z in frames])
    k.keys(rig, "transform/position", [(t, [CX - (x - CX) * z, CY - (y - CY) * z]) for t, (x, y), z in frames])
    return rig


def verify(p: Dict[str, Any]) -> List[str]:
    return [f"steps[{i}].zoom: usa un número entre 1 y 3" for i, s in enumerate(p["steps"]) if not 1 <= s.get("zoom", 1.6) <= 3]


def _ellipse(cx: float, cy: float, rx: float, ry: float, n: int = 28) -> List[List[float]]:
    return [[cx + rx * math.sin(2 * math.pi * i / n), cy - ry * math.cos(2 * math.pi * i / n)] for i in range(n)]


def build(k: Board, p: Dict[str, Any]) -> None:
    steps, ons, accent = p["steps"], _ons(p["steps"]), k.b["accent"]
    k.bg("ink", line="#1E2A44")
    k.box("Tarjeta · Captura", (CX, CY), (PW + 32, PH + 32), WHITE, radius=36, shadow=True)
    pic, rect = k.picture(p["file"], "IMG · Captura", (CX, CY), (PW, PH))
    matte = k.box("Máscara · Captura", (CX, CY), (PW, PH), WHITE, radius=28)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")
    layers: List[int] = [pic]
    cam: List[Tuple[float, Sequence[float], float]] = [(0.0, (CX, CY), 1.0)]
    if ons[0] > 0.45:
        cam.append((ons[0] - 0.45, (CX, CY), 1.0))
    for i, step in enumerate(steps):
        on = ons[i]
        nxt: Optional[float] = ons[i + 1] if i + 1 < len(ons) else None
        mark_hide = max(on + 0.35, nxt - 0.45) if nxt else None
        cx, cy, aw, ah = _area(step["area"], rect)
        z = step.get("zoom", 1.6)
        cam.append((on, _focus_pt(cx, cy, z, rect), z))
        if nxt and nxt - 0.45 > on + 0.05:
            cam.append((nxt - 0.45, _focus_pt(cx, cy, z, rect), z))
        mark = step["mark"]
        if mark == "spotlight":
            sw, sh = 2400, 2400
            dark = k.ec.run("layer.newSolid", name=f"Foco · {i + 1}", color="#000000", width=sw, height=sh)["layer"]
            k.front(dark)
            k.set(dark, "transform/position", [CX, CY])
            pw, ph = aw + 44, ah + 36
            mx, my = sw / 2 + (cx - CX) - pw / 2, sh / 2 + (cy - CY) - ph / 2
            k.ec.run("layer.addMask", layer=dark, shape="rect", rect=[mx, my, pw, ph])
            k.ec.run("layer.setMask", layer=dark, mask=1, mode="Subtract")
            focus = k.box(f"Máscara · Foco {i + 1}", (CX, CY), (PW, PH), WHITE, radius=28)
            k.ec.run("layer.setTrackMatte", layer=dark, matte=focus, kind="alpha")
            k.show(dark, on, value=48, hide=mark_hide)
            layers.append(dark)
        elif mark == "circle":
            pts = _ellipse(cx, cy, aw / 2 + 20, ah / 2 + 20)
            circle = k.line(f"Círculo · {i + 1}", pts, RED, 9, at=on, dur=0.45, closed=True, smooth=True)
            if mark_hide:
                k.show(circle, on, hide=mark_hide)
            layers.append(circle)
        elif mark == "arrow":
            sx = cx + (-110 if cx > rect[0] + rect[2] * 0.4 else 110)
            sy = cy + (110 if cy < rect[1] + rect[3] * 0.65 else -110)
            body, tip = k.arrow(f"Flecha · {i + 1}", (sx, sy), (cx, cy), RED, 10, at=on, dur=0.35)
            if mark_hide:
                k.show(body, on, hide=mark_hide)
                k.show(tip, on + 0.28, hide=mark_hide)
            layers.extend([body, tip])
        elif mark == "underline":
            y = min(rect[1] + rect[3] - 10, cy + ah / 2 + 12)
            line = k.line(f"Subrayado · {i + 1}", [(cx - aw / 2, y), (cx, y + 5), (cx + aw / 2, y)], RED, 9, at=on, dur=0.35, smooth=True)
            if mark_hide:
                k.show(line, on, hide=mark_hide)
            layers.append(line)
    _camera(k, layers, cam)
    if p.get("checklist"):
        k.show(k.box("Panel · Lista", (540, 1135), (880, 210), "#F4F1EA", radius=14, shadow=True), ons[0] + 0.25)
        for i, step in enumerate(steps):
            if not step.get("note"):
                continue
            y = 1055 + i * 38
            k.pop(k.label("✓", (155, y), (40, 36), 34, accent, style="Black"), ons[i] + 0.35)
            k.slide(k.label(step["note"], (565, y), (740, 36), 34, INK, align="left"), ons[i] + 0.35, dx=30, dy=0)
    else:
        for i, step in enumerate(steps):
            if not step.get("note"):
                continue
            on = ons[i]
            nxt_note = ons[i + 1] - 0.05 if i + 1 < len(ons) else None
            note = k.null(f"Nota · {i + 1}", (540, 1170))
            k.set(note, "transform/rotation", -1.5)
            box = k.box(f"Etiqueta · {i + 1}", (540, 1170), (860, 102), "#FFE9A8", radius=10, shadow=True)
            txt = k.label(step["note"], (540, 1170), (800, 82), 38, INK, lines=2)
            k.carry(note, box, txt)
            k.pop(note, on + 0.25)
            k.show(box, on + 0.25, hide=nxt_note)
            k.show(txt, on + 0.25, hide=nxt_note)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["steps"])
    return ([(0.2, "clic"), (0.5, "foto")] + [(t, "aviso") for t in ons[:3]] + [(ons[-1] + 0.5, "acierto")])[:6]
