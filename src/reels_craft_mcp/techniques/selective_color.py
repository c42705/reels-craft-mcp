"""Room desaturates (or keeps green only) while presenter keeps colour, then colour floods back radially."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, W, Board, _rgb

PERSON = True
ABOUT = "la sala pierde el color mientras el presentador lo conserva, y luego el color vuelve en barrido radial"
WHEN = "subraya un contraste o un momento clave antes de devolver la energía a toda la escena"
FIELDS = {
    "keep?": ("presenter", "green"),
    "text?": "text:14",
    "on?": "time",
    "floodOn?": "time",
}
SAMPLE = {"keep": "presenter", "text": "FOCUS", "on": 0.7, "floodOn": 4.2}


def verify(p: Dict[str, Any]) -> List[str]:
    on, flood = p.get("on"), p.get("floodOn")
    if on is not None and flood is not None and flood <= on + 0.4:
        return ["floodOn: debe ocurrir después de on"]
    return []


def build(k: Board, p: Dict[str, Any]) -> None:
    keep = str(p.get("keep") or "presenter")
    on = float(p.get("on") if p.get("on") is not None else 0.7)
    flood = float(p.get("floodOn") if p.get("floodOn") is not None else max(on + 1.5, k.d - 1.6))
    accent = k.b["accent"]
    face_y = max(k.top + 240.0, min(k.chin - 180.0, (k.top + k.chin) * 0.5))

    # Full-colour shot underneath, revealed when the monochrome layer wipes away radially.
    k.room("VID · Sala a color")

    bw = k.room("VID · Sala monocroma")
    if keep == "green":
        k.effect(bw, "Leave Color", 1, color=_rgb(accent), tolerance=14.0, edgeSoftness=8.0, matchColors=1)
        k.keys(bw, "effects/#1/amount", [(on, 0.0), (on + 0.45, 100.0)], ease=60)
    else:
        k.effect(bw, "Hue/Saturation", 1)
        k.keys(bw, "effects/#1/saturation", [(on, 0.0), (on + 0.45, -100.0)], ease=60)
    k.effect(bw, "Exposure", 2)
    k.keys(bw, "effects/#2/master/exposure", [(on, 0.0), (on + 0.45, -1.2)], ease=60)
    k.effect(bw, "Radial Wipe", 3, center=[W / 2, face_y], startAngle=0.0, wipe=2, feather=55.0)
    k.keys(bw, "effects/#3/completion", [(flood, 0.0), (flood + 0.85, 100.0)], ease=65)

    if p.get("text"):
        word_y = max(275.0, k.top - 45.0)
        word = k.label(p["text"], (W / 2, word_y), (960, 260), 250, accent, lines=2, style="Black", name="TXT · Detrás cabeza")
        k.glow(word, accent, size=44)
        k.keys(word, "transform/scale", [(on, [25, 25]), (on + 0.3, [106, 106]), (on + 0.45, [100, 100])])
        k.show(word, on, hide=flood + 0.35)

    ring = k.line("Onda · Color", k.arc((0, 0), 120, 0, 360, 32), accent, 12, closed=True, smooth=True)
    k.set(ring, "transform/position", [W / 2, face_y])
    k.keys(ring, "transform/scale", [(flood, [40, 40]), (flood + 0.75, [1150, 1150])], ease=45)
    k.keys(ring, "transform/opacity", [(flood - 1 / FPS, 0), (flood, 95), (flood + 0.75, 0)], ease=0)

    person = k.person("VID · Persona a color")
    if keep == "green":
        k.effect(person, "Leave Color", 1, color=_rgb(accent), tolerance=14.0, edgeSoftness=8.0, matchColors=1)
        k.keys(person, "effects/#1/amount", [(on, 0.0), (on + 0.45, 100.0), (flood, 100.0), (flood + 0.4, 0.0)], ease=60)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    on = float(p.get("on") if p.get("on") is not None else 0.7)
    flood = float(p.get("floodOn") if p.get("floodOn") is not None else 4.2)
    return [(on, "apagar"), (flood, "brillo")]
