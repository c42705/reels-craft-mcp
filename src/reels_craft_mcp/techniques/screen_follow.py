"""9:16 pan & zoom follow across a horizontal or tall screen with presenter in a rounded square."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, WHITE, W, Board

PERSON = True
ABOUT = "recorrido 9:16 con paneo y zoom suave por una pantalla ancha o alta, con presentador en esquina"
WHEN = "sigue paso a paso una web, dashboard o pantalla grande en vertical"
FIELDS = {
    "screen": "file",
    "stops[1-5]": {"at": "point", "zoom": "number", "label?": "text:30", "on?": "time"},
}
SAMPLE = {"screen": "app.png", "stops": [
    {"at": [0.5, 0.14], "zoom": 1, "label": "Start with the numbers", "on": 0.5}, {"at": [0.7, 0.34], "zoom": 1.7, "label": "Sign-ups keep growing", "on": 2.4}, {"at": [0.78, 0.79], "zoom": 2.2, "label": "Checkout is the weak step", "on": 4.4}]}
VIEW_CY = 880.0


def verify(p: Dict[str, Any]) -> List[str]:
    return [f"stops[{i}].zoom: usa un número entre 1 y 4" for i, s in enumerate(p["stops"]) if not 1 <= s["zoom"] <= 4]


def _ons(stops: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    n = len(stops)
    return [float(s["on"]) if s.get("on") is not None else round((0.6 + (dur - 1.4) * i / max(1, n - 1)) * FPS) / FPS for i, s in enumerate(stops)]


def _clamp_target(ax: float, ay: float, iw: float, ih: float, base_s: float, z: float) -> Tuple[float, float]:
    hw, hh = iw * base_s / 2, ih * base_s / 2
    x = W / 2 + (ax - 0.5) * iw * base_s
    y = H / 2 + (ay - 0.5) * ih * base_s
    cx = max(W / 2 - hw + W / (2 * z), min(W / 2 + hw - W / (2 * z), x))
    cy = max(H / 2 - hh + VIEW_CY / z, min(H / 2 + hh - (H - VIEW_CY) / z, y))
    return cx, cy


def build(k: Board, p: Dict[str, Any]) -> None:
    from reels_craft_mcp.workflows import probe_media

    stops = p["stops"]
    ons = _ons(stops, k.d)
    accent = k.b["accent"]

    file = k.find(p["screen"])
    info = probe_media(file)
    iw, ih = float(info["width"]), float(info["height"])
    base_s = max(W / iw, H / ih)

    k.bg("ink")
    pic = k.clip(file, "PANTALLA · Fuente")
    k.set(pic, "transform/position", [W / 2, H / 2])
    k.set(pic, "transform/scale", [base_s * 100, base_s * 100])
    k.ec.run("layer.setSwitch", layers=[pic], switch="motionBlur", value=True)
    k.effect(pic, "Directional Blur", 1, direction=0.0, length=0.0)

    rig = k.null("Cámara · Recorrido", (0, 0))
    k.carry(rig, pic)

    cam_pos: List[Tuple[float, List[float]]] = [(0.0, [0.0, 0.0])]
    cam_scale: List[Tuple[float, List[float]]] = [(0.0, [100.0, 100.0])]
    blur_len: List[Tuple[float, float]] = [(0.0, 0.0)]
    blur_dir: List[Tuple[float, float]] = [(0.0, 0.0)]

    prev_xy = (W / 2, H / 2)
    for i, (stop, on) in enumerate(zip(stops, ons)):
        z = float(stop["zoom"])
        tx, ty = _clamp_target(stop["at"][0], stop["at"][1], iw, ih, base_s, z)
        move_start = max(0.0, on - 0.55)
        arrive = on
        hold = min(k.d, (ons[i + 1] - 0.55) if i + 1 < len(ons) else k.d)
        if move_start > cam_pos[-1][0]:
            cam_pos.append((move_start, cam_pos[-1][1]))
            cam_scale.append((move_start, cam_scale[-1][1]))
        cam_pos.append((arrive, [W / 2 - tx * z, VIEW_CY - ty * z]))
        cam_scale.append((arrive, [z * 100, z * 100]))
        if hold > arrive + 0.05:
            cam_pos.append((hold, [W / 2 - tx * z, VIEW_CY - ty * z]))
            cam_scale.append((hold, [z * 100, z * 100]))

        dx, dy = tx - prev_xy[0], ty - prev_xy[1]
        ang = math.degrees(math.atan2(dx, -dy)) if (abs(dx) + abs(dy)) > 1 else 0.0
        mid = (move_start + arrive) / 2
        blur_dir += [(move_start, ang), (arrive, ang)]
        blur_len += [(move_start, 0.0), (mid, 7.0), (arrive, 0.0)]
        prev_xy = (tx, ty)

    k.keys(rig, "transform/position", cam_pos, ease=80)
    k.keys(rig, "transform/scale", cam_scale, ease=80)
    k.keys(pic, "effects/#1/direction", blur_dir, ease=0)
    k.keys(pic, "effects/#1/length", blur_len, ease=55)

    for i, (stop, on) in enumerate(zip(stops, ons)):
        if not stop.get("label"):
            continue
        nxt = ons[i + 1] if i + 1 < len(ons) else None
        pill = k.box(f"Etiqueta · {i + 1}", (395, 1130), (600, 114), "#0B1120", radius=24, stroke=accent, width=3, shadow=True)
        dot = k.dot(f"Punto · {i + 1}", (132, 1130), 18, accent)
        txt = k.label(stop["label"], (422, 1130), (540, 100), 38, WHITE, align="left", lines=2, name=f"TXT · Paso {i + 1}")
        for layer in (pill, dot, txt):
            k.slide(layer, on, dy=22, dur=0.25)
            if nxt:
                k.keys(layer, "transform/opacity", [(on, 92 if layer == pill else 100), (nxt - 1 / FPS, 92 if layer == pill else 100), (nxt, 0)], ease=0)
            elif layer == pill:
                k.keys(layer, "transform/opacity", [(on - 1 / FPS, 0), (on, 92)], ease=0)

    sq = 244.0
    pip_at = (858.0, 1096.0)
    face_y = max(k.top + 280.0, min(k.chin - 220.0, (k.top + k.chin) * 0.5))
    src_s = sq / max(600.0, (k.chin - k.top) * 1.05)

    frame = k.box("Marco · Presentador", pip_at, (sq + 14, sq + 14), accent, radius=42, shadow=True)
    room = k.room("VID · Presentador esquina")
    k.set(room, "transform/anchor", [W / 2, face_y])
    k.set(room, "transform/position", list(pip_at))
    k.set(room, "transform/scale", [src_s * 100, src_s * 100])
    matte = k.box("Máscara · Presentador", pip_at, (sq, sq), WHITE, radius=36)
    k.ec.run("layer.setTrackMatte", layer=room, matte=matte, kind="alpha")
    pip_rig = k.null("PiP · Cuadrado", pip_at)
    k.carry(pip_rig, frame, room, matte)
    k.pop(pip_rig, 0.0, big=106, dur=0.35)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["stops"], 6.0)
    return ([(0.2, "foto")] + [(t, "barrido" if i % 2 else "aviso") for i, t in enumerate(ons[:4])])[:6]
