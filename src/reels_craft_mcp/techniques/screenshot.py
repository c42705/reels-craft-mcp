"""Screenshot in a rounded card: the camera zooms to each area and marks it."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, INK, RED, W, Board

ABOUT = "captura de una app en tarjeta redondeada, con cámara que acerca y marcas dibujadas"
WHEN = "enseña una pantalla, un panel o un flujo paso a paso"
FIELDS = {"file": "file", "steps[1-5]": {"area": "area", "mark": ("spotlight", "circle", "arrow", "underline", "none"), "note?": "text:40", "zoom?": "number", "on?": "time"}, "checklist?": "bool"}
SAMPLE = {"file": "app.png", "steps": [{"area": [0.08, 0.10, 0.40, 0.18], "mark": "spotlight", "note": "Start with the main action", "zoom": 1.8, "on": 0.8}, {"area": [0.52, 0.42, 0.38, 0.22], "mark": "circle", "note": "The key metric lives here", "zoom": 2.2, "on": 2.2}, {"area": [0.10, 0.72, 0.80, 0.16], "mark": "arrow", "note": "One click to finish", "zoom": 1.6, "on": 3.6}], "checklist": False}
LEFT, TOP, PW, PH = 220, 300, 640, 800


def _ons(steps: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.6 + i * 1.4) for i, s in enumerate(steps)]


def _area(area: Sequence[float]) -> Tuple[float, float, float, float]:
    return LEFT + (area[0] + area[2] / 2) * PW, TOP + (area[1] + area[3] / 2) * PH, area[2] * PW, area[3] * PH


def _camera(k: Board, layers: Sequence[int], frames: Sequence[Tuple[float, Sequence[float], float]]) -> int:
    rig = k.null("Cámara · Captura", (0, 0))
    k.carry(rig, *layers)
    k.keys(rig, "transform/scale", [(t, [z * 100, z * 100, 100]) for t, _, z in frames])
    k.keys(rig, "transform/position", [(t, [W / 2 - x * z, 700 - y * z, 0]) for t, (x, y), z in frames])
    return rig


def verify(p: Dict[str, Any]) -> List[str]:
    return [f"steps[{i}].zoom: usa un número entre 1 y 3" for i, s in enumerate(p["steps"]) if not 1 <= s.get("zoom", 1.6) <= 3]


def build(k: Board, p: Dict[str, Any]) -> None:
    steps, ons, accent = p["steps"], _ons(p["steps"]), k.b["accent"]
    k.bg("ink", line="#1E2A44")
    k.box("Tarjeta · Captura", (540, 700), (672, 832), "#FFFFFF", radius=36, shadow=True)
    pic, _ = k.picture(p["file"], "IMG · Captura", (540, 700), (PW, PH))
    matte = k.box("Máscara · Captura", (540, 700), (PW, PH), "#FFFFFF", radius=28)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")
    layers: List[int] = [pic]
    for i, step in enumerate(steps):
        on, nxt = ons[i], ons[i + 1] if i + 1 < len(ons) else None
        cx, cy, aw, ah = _area(step["area"])
        mark = step["mark"]
        if mark == "spotlight":
            dark = k.ec.run("layer.newSolid", name=f"Foco · {i + 1}", color="#000000", width=4000, height=4000)["layer"]
            k.front(dark)
            k.ec.run("layer.addMask", layer=dark, shape="rect", rect=[1800, 1800, 400, 400])
            k.ec.run("layer.setMask", layer=dark, mask=1, mode="Subtract")
            k.set(dark, "transform/position", [cx, cy])
            k.set(dark, "transform/scale", [(aw + 60) / 4, (ah + 60) / 4, 100])
            focus = k.box(f"Máscara · Foco {i + 1}", (540, 700), (PW, PH), "#FFFFFF", radius=28)
            k.ec.run("layer.setTrackMatte", layer=dark, matte=focus, kind="alpha")
            k.show(dark, on, value=70, hide=nxt)
            layers.append(dark)
        elif mark == "circle":
            circle = k.line(f"Círculo · {i + 1}", k.arc((cx, cy), max(aw, ah) / 2 + 30, 0, 360), RED, 10, at=on, dur=0.5, closed=True, smooth=True)
            if nxt:
                k.keys(circle, "transform/opacity", [(nxt - 1 / FPS, 100), (nxt, 0)], ease=0)
            layers.append(circle)
        elif mark == "arrow":
            start = (max(LEFT + 10, cx - 120), min(TOP + PH - 10, cy + 120))
            body, tip = k.arrow(f"Flecha · {i + 1}", start, (cx, cy), RED, 10, at=on, dur=0.4)
            if nxt:
                for layer in (body, tip):
                    k.keys(layer, "transform/opacity", [(nxt - 1 / FPS, 100), (nxt, 0)], ease=0)
            layers.extend([body, tip])
        elif mark == "underline":
            y = min(TOP + PH - 10, cy + ah / 2 + 14)
            line = k.line(f"Subrayado · {i + 1}", [(cx - aw / 2, y), (cx, y + 6), (cx + aw / 2, y)], RED, 10, at=on, dur=0.4, smooth=True)
            if nxt:
                k.keys(line, "transform/opacity", [(nxt - 1 / FPS, 100), (nxt, 0)], ease=0)
            layers.append(line)
    _camera(k, layers, [(0, (540, 700), 1.0)] + [(ons[i], _area(s["area"])[:2], s.get("zoom", 1.6)) for i, s in enumerate(steps)])
    if p.get("checklist"):
        k.show(k.box("Panel · Lista", (540, 1140), (860, 200), "#F4F1EA", radius=12, shadow=True), ons[0] + 0.3)
        for i, step in enumerate(steps):
            if not step.get("note"):
                continue
            y = 1060 + i * 38
            k.pop(k.label("✓", (180, y), (40, 36), 34, accent, style="Black"), ons[i] + 0.4)
            k.slide(k.label(step["note"], (560, y), (700, 36), 34, INK, align="left"), ons[i] + 0.4, dx=30)
    else:
        for i, step in enumerate(steps):
            if not step.get("note"):
                continue
            on, nxt = ons[i], ons[i + 1] if i + 1 < len(ons) else None
            note = k.null(f"Nota · {i + 1}", (540, 1170))
            k.set(note, "transform/rotation", -2)
            k.carry(note, k.box(f"Etiqueta · {i + 1}", (540, 1170), (860, 100), "#FFE9A8", radius=8, shadow=True), k.label(step["note"], (540, 1170), (800, 80), 38, INK, lines=2))
            k.pop(note, on + 0.4)
            if nxt:
                k.keys(note, "transform/opacity", [(nxt + 0.4 - 1 / FPS, 100), (nxt + 0.4, 0)], ease=0)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["steps"])
    return ([(0.2, "clic"), (0.5, "foto")] + [(t, "aviso") for t in ons[:3]] + [(ons[-1] + 0.5, "acierto")])[:6]
