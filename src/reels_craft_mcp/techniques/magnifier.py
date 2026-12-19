"""Magnifying lens travels across an image through 1-4 stops, then page curls away to reveal presenter."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, PAPER, WHITE, W, Board

PERSON = True
ABOUT = "lupa que recorre una imagen en 1 a 4 paradas y luego la página se despega revelando al presentador"
WHEN = "inspecciona detalles de un documento, gráfico o interfaz antes de volver al presentador"
FIELDS = {
    "image": "file",
    "stops[1-4]": {"at": "point", "label?": "text:30", "on?": "time"},
    "peelOn?": "time",
}
SAMPLE = {"image": "app.png", "stops": [
    {"at": [0.12, 0.155], "label": "12,480 visitors", "on": 0.6}, {"at": [0.72, 0.31], "label": "Sign-ups keep growing", "on": 1.9}, {"at": [0.86, 0.79], "label": "Checkout converts 0.8 %", "on": 3.2}], "peelOn": 4.6}


def _ons(stops: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    n = len(stops)
    return [float(s["on"]) if s.get("on") is not None else round((0.55 + (dur - 2.4) * i / max(1, n - 1)) * FPS) / FPS for i, s in enumerate(stops)]


def verify(p: Dict[str, Any]) -> List[str]:
    ons = [float(s["on"]) for s in p["stops"] if isinstance(s.get("on"), (int, float))]
    if p.get("peelOn") is not None and ons and float(p["peelOn"]) <= max(ons) + 0.4:
        return ["peelOn: debe ocurrir al menos 0.4 s después de la última parada"]
    return []


def build(k: Board, p: Dict[str, Any]) -> None:
    from reels_craft_mcp.workflows import probe_media

    stops = p["stops"]
    ons = _ons(stops, k.d)
    peel = float(p["peelOn"] if p.get("peelOn") is not None else max(ons[-1] + 0.9, k.d - 1.3))
    accent = k.b["accent"]

    k.room("VID · Presentador revelado")

    page = k.solid("Página · Papel", PAPER)
    cx, cy = W / 2, 655.0
    file = k.find(p["image"])
    info = probe_media(file)
    iw, ih = float(info["width"]), float(info["height"])
    base_s = min(900.0 / iw, 840.0 / ih)
    pw, ph = iw * base_s, ih * base_s

    pic = k.clip(file, "IMG · Base")
    k.set(pic, "transform/position", [cx, cy])
    k.set(pic, "transform/scale", [base_s * 100, base_s * 100])

    mag, lens_r = 2.15, 138.0
    zoom_pic = k.clip(file, "IMG · Ampliada")
    k.set(zoom_pic, "transform/scale", [base_s * mag * 100, base_s * mag * 100])
    pic_clip = k.box("Máscara · Lupa", (cx, cy), (2 * lens_r, 2 * lens_r), WHITE, radius=lens_r)
    k.ec.run("layer.setTrackMatte", layer=zoom_pic, matte=pic_clip, kind="alpha")

    lens_keys: List[Tuple[float, List[float]]] = []
    zoom_keys: List[Tuple[float, List[float]]] = []
    for i, (stop, on) in enumerate(zip(stops, ons)):
        lx = cx + (stop["at"][0] - 0.5) * pw
        ly = cy + (stop["at"][1] - 0.5) * ph
        move_t = max(0.0, on - 0.45) if i > 0 else 0.0
        if i == 0:
            lens_keys.append((0.0, [lx - 60, ly + 80]))
            zoom_keys.append((0.0, [(lx - 60) - mag * ((lx - 60) - cx), (ly + 80) - mag * ((ly + 80) - cy)]))
        elif move_t > lens_keys[-1][0] + 0.05:
            lens_keys.append((move_t, lens_keys[-1][1]))
            zoom_keys.append((move_t, zoom_keys[-1][1]))
        lens_keys.append((on, [lx, ly]))
        zoom_keys.append((on, [lx - mag * (lx - cx), ly - mag * (ly - cy)]))

    k.keys(pic_clip, "transform/position", lens_keys, ease=75)
    k.keys(zoom_pic, "transform/position", zoom_keys, ease=75)

    rim_dark = k.dot("Lupa · Borde exterior", (0, 0), 2 * lens_r + 18, WHITE, stroke="#1B2436", width=18)
    k.set(rim_dark, "contents/group/contents/fill/opacity", 0)
    k.shadow(rim_dark, size=34, opacity=45, distance=12)
    rim_accent = k.dot("Lupa · Aro acento", (0, 0), 2 * lens_r + 2, WHITE, stroke=accent, width=6)
    k.set(rim_accent, "contents/group/contents/fill/opacity", 0)
    glint = k.line("Lupa · Brillo", k.arc((0, 0), lens_r - 22, 295, 345, 8), WHITE, 8, smooth=True)
    k.set(glint, "transform/opacity", 55)
    d0 = lens_r * 0.72
    handle = k.line("Lupa · Mango", [(d0, d0), (d0 + 118, d0 + 118)], "#1B2436", 28)
    collar = k.line("Lupa · Collar", [(d0, d0), (d0 + 28, d0 + 28)], accent, 28)
    lens_rig = k.null("Lupa · Conjunto", (0, 0))
    k.carry(lens_rig, handle, collar, rim_dark, rim_accent, glint)
    k.keys(lens_rig, "transform/position", lens_keys, ease=75)

    for layer in (zoom_pic, pic_clip, handle, collar, rim_dark, rim_accent, glint):
        k.show(layer, 0.0, hide=peel - 0.12)

    for i, (stop, on) in enumerate(zip(stops, ons)):
        if not stop.get("label"):
            continue
        nxt = ons[i + 1] if i + 1 < len(ons) else peel - 0.12
        pill = k.box(f"Etiqueta · {i + 1}", (W / 2, 1145), (820, 108), "#0B1120", radius=26, stroke=accent, width=3, shadow=True)
        dot = k.dot(f"Punto · {i + 1}", (175, 1145), 18, accent)
        txt = k.label(stop["label"], (565, 1145), (710, 88), 40, WHITE, align="left", lines=2, name=f"TXT · Lupa {i + 1}")
        for layer in (pill, dot, txt):
            k.slide(layer, on, dy=20, dur=0.25)
            k.keys(layer, "transform/opacity", [(on - 1 / FPS, 0), (on, 100), (nxt - 2 / FPS, 100), (nxt - 1 / FPS, 0)], ease=0)

    # Page Curl peels both page and image together along the exact same comp-space fold line.
    curl_start, curl_end = (1400.0, 2150.0), (-450.0, -450.0)
    k.effect(page, "Page Curl", 1, foldDirection=315.0, foldRadius=110.0, backPageOpacity=92.0, paperColor=[0.85, 0.82, 0.77, 1.0])
    k.keys(page, "effects/#1/foldPosition", [(peel, list(curl_start)), (peel + 0.95, list(curl_end))], ease=55)
    k.show(page, 0.0, hide=peel + 0.96)

    def _to_pic(pt: Tuple[float, float]) -> List[float]:
        return [iw / 2 + (pt[0] - cx) / base_s, ih / 2 + (pt[1] - cy) / base_s]

    k.effect(pic, "Page Curl", 1, foldDirection=315.0, foldRadius=110.0 / base_s, backPageOpacity=92.0, paperColor=[0.85, 0.82, 0.77, 1.0])
    k.keys(pic, "effects/#1/foldPosition", [(peel, _to_pic(curl_start)), (peel + 0.95, _to_pic(curl_end))], ease=55)
    k.show(pic, 0.0, hide=peel + 0.96)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["stops"], 6.0)
    peel = float(p["peelOn"] if p.get("peelOn") is not None else max(ons[-1] + 0.9, 4.7))
    return ([(t, "aviso") for t in ons[:4]] + [(peel, "papel")])[:6]
