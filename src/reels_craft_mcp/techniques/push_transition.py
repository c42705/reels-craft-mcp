"""Velocity-matched 2.5D whip-push transitions between presenter and 1-3 images."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, INK, MONO, WHITE, W, Board

PERSON = True
ABOUT = "transición whip-push con desenfoque direccional, zoom 12% y paralaje 2.5D alternando direcciones"
WHEN = "cambia con ritmo rápido y dinámico entre el presentador y de 1 a 3 imágenes"
FIELDS = {
    "images[1-3]": {"image": "file", "on": "time"},
    "backOn?": "time",
}
SAMPLE = {
    "images": [
        {"image": "app.png", "on": 1.1},
        {"image": "documento.png", "on": 3.0},
    ],
    "backOn": 5.0,
}
DIRS = ("left", "right", "up")
PARALLAX = (0.72, 1.0, 1.24)  # background, midground, foreground


def verify(p: Dict[str, Any]) -> List[str]:
    times = [float(r["on"]) for r in p["images"] if isinstance(r.get("on"), (int, float))]
    if any(b - a < 0.45 for a, b in zip(times, times[1:])):
        return ["images: deja al menos 0.45 s entre imágenes"]
    return []


def _vec(direction: str) -> Tuple[float, float, float]:
    return {"left": (-float(W), 0.0, 90.0), "right": (float(W), 0.0, 90.0), "up": (0.0, -float(H), 0.0)}[direction]


def _setup_blur(k: Board, *layers: int) -> None:
    for layer in layers:
        k.ec.run("layer.setSwitch", layers=[layer], switch="motionBlur", value=True)
        k.effect(layer, "Directional Blur", 1, direction=90.0, length=0.0)


def _whip_out(k: Board, rigs: Sequence[int], vis: Sequence[Sequence[int]], bases: Sequence[Tuple[float, float]], at: float, direction: str) -> None:
    dx, dy, ang = _vec(direction)
    for rig, group, (bx, by), mult in zip(rigs, vis, bases, PARALLAX):
        k.keys(rig, "transform/position", [(at - 0.18, [bx, by]), (at, [bx + dx * 0.72 * mult, by + dy * 0.72 * mult]), (at + 0.18, [bx + dx * 1.48 * mult, by + dy * 1.48 * mult])], ease=65)
        k.keys(rig, "transform/scale", [(at - 0.18, [100.0, 100.0]), (at + 0.18, [112.0, 112.0])], ease=60)
        for layer in group:
            k.keys(layer, "effects/#1/direction", [(at - 0.18, ang)], ease=0)
            k.keys(layer, "effects/#1/length", [(at - 0.18, 0.0), (at, 44.0), (at + 0.18, 0.0)], ease=40)
            k.keys(layer, "transform/opacity", [(at + 0.18, 100), (at + 0.18 + 1 / FPS, 0)], ease=0)


def _whip_in(k: Board, rigs: Sequence[int], vis: Sequence[Sequence[int]], bases: Sequence[Tuple[float, float]], at: float, direction: str, hold_until: float) -> None:
    dx, dy, ang = _vec(direction)
    for rig, group, (bx, by), mult in zip(rigs, vis, bases, PARALLAX):
        k.keys(rig, "transform/position", [(at - 0.18, [bx - dx * 1.48 * mult, by - dy * 1.48 * mult]), (at, [bx - dx * 0.62 * mult, by - dy * 0.62 * mult]), (at + 0.20, [bx, by])], ease=80)
        k.keys(rig, "transform/scale", [(at - 0.18, [112.0, 112.0]), (at + 0.20, [100.0, 100.0]), (hold_until, [103.5, 103.5])], ease=75)
        for layer in group:
            k.keys(layer, "effects/#1/direction", [(at - 0.18, ang)], ease=0)
            k.keys(layer, "effects/#1/length", [(at - 0.18, 0.0), (at, 44.0), (at + 0.20, 0.0)], ease=40)
            k.show(layer, at - 0.18)


def _make_slide(k: Board, path: str, idx: int) -> Tuple[List[int], List[List[int]], List[Tuple[float, float]]]:
    from reels_craft_mcp.workflows import probe_media

    accent = k.b["accent"]
    file = k.find(path)
    info = probe_media(file)
    bg_s = 100.0 * max(W / info["width"], H / info["height"]) * 1.10

    bg_pic = k.clip(file, f"FONDO · Lámina {idx + 1}")
    k.set(bg_pic, "transform/position", [W / 2, H / 2])
    k.set(bg_pic, "transform/scale", [bg_s, bg_s])
    _setup_blur(k, bg_pic)
    k.effect(bg_pic, "Gaussian Blur", 2, blurriness=42.0, repeatEdge=True)
    k.effect(bg_pic, "Exposure", 3, master__exposure=-2.6)
    bg_rig = k.null(f"PlanoFondo · Lámina {idx + 1}", (W / 2, H / 2))
    k.carry(bg_rig, bg_pic)

    pic, rect = k.picture(path, f"IMG · Lámina {idx + 1}", (W / 2, 735), (880, 940))
    pw, ph = rect[2], rect[3]
    frame = k.box(f"Marco · Lámina {idx + 1}", (W / 2, 735), (pw + 24, ph + 24), "#10182B", radius=28, stroke=accent, width=4, shadow=True)
    k.ec.run("layer.arrange", layers=[frame], to="backward")
    k.front(pic)
    matte = k.box(f"Máscara · Lámina {idx + 1}", (W / 2, 735), (pw, ph), WHITE, radius=20)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")
    _setup_blur(k, frame, pic)
    mid_rig = k.null(f"Medio · Lámina {idx + 1}", (W / 2, 735))
    k.carry(mid_rig, frame, pic, matte)

    badge_at = (W / 2 - pw / 2 + 56.0, 735.0 - ph / 2 - 42.0)
    pill = k.box(f"Insignia · {idx + 1}", badge_at, (112, 52), accent, radius=26, shadow=True)
    num = k.label(f"0{idx + 1}", badge_at, (96, 44), 34, INK, font=MONO, style="Bold", name=f"TXT · Número {idx + 1}")
    _setup_blur(k, pill, num)
    fg_rig = k.null(f"Frente · Lámina {idx + 1}", badge_at)
    k.carry(fg_rig, pill, num)

    return [bg_rig, mid_rig, fg_rig], [[bg_pic], [frame, pic], [pill, num]], [(W / 2, H / 2), (W / 2, 735.0), badge_at]


def build(k: Board, p: Dict[str, Any]) -> None:
    imgs = p["images"]
    back = p.get("backOn")

    k.bg("ink")
    room = k.room("VID · Sala paralaje")
    person = k.person("VID · Persona paralaje")
    _setup_blur(k, room, person)

    first_on = float(imgs[0]["on"])
    _whip_out(k, [room, person], [[room], [person]], [(W / 2, H / 2), (W / 2, H / 2)], first_on, DIRS[0])

    for i, item in enumerate(imgs):
        on = float(item["on"])
        nxt_on = float(imgs[i + 1]["on"]) if i + 1 < len(imgs) else (float(back) if back is not None else k.d)
        rigs, vis, bases = _make_slide(k, item["image"], i)
        _whip_in(k, rigs, vis, bases, on, DIRS[i % 3], nxt_on - 0.18 if (i + 1 < len(imgs) or back is not None) else k.d)
        if i + 1 < len(imgs):
            _whip_out(k, rigs, vis, bases, float(imgs[i + 1]["on"]), DIRS[(i + 1) % 3])
        elif back is not None:
            _whip_out(k, rigs, vis, bases, float(back), DIRS[(i + 1) % 3])

    if back is not None:
        r2 = k.room("VID · Sala regreso")
        p2 = k.person("VID · Persona regreso")
        _setup_blur(k, r2, p2)
        _whip_in(k, [r2, p2], [[r2], [p2]], [(W / 2, H / 2), (W / 2, H / 2)], float(back), DIRS[len(imgs) % 3], k.d)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    out = [(float(item["on"]), "barrido") for item in p["images"]]
    if p.get("backOn") is not None:
        out.append((float(p["backOn"]), "barrido"))
    return out[:6]
