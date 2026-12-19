"""Cinematic grade, sliding letterbox bars, slow push-in and serif subtitle."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import H, PAPER, SERIF, W, Board

PERSON = True
ABOUT = "ritmo cinematográfico: bandas negras, etalonaje cálido o frío, grano fino, zoom lento y subtítulo serif"
WHEN = "cambia a tono íntimo, reflexivo o de historia cinematográfica"
FIELDS = {
    "grade?": ("warm", "cool"),
    "text?": "text:80",
    "textOn?": "time",
    "barsOn?": "time",
}
SAMPLE = {
    "grade": "warm",
    "text": "Every product starts as a quiet bet before the market notices.",
    "textOn": 1.3,
    "barsOn": 0.25,
}


def build(k: Board, p: Dict[str, Any]) -> None:
    grade = str(p.get("grade") or "warm")
    bars_on = float(p.get("barsOn") if p.get("barsOn") is not None else 0.25)
    text_on = float(p.get("textOn") if p.get("textOn") is not None else 1.3)
    accent = k.b["accent"]

    room = k.room("VID · Toma cinematográfica")
    face_y = max(k.top + 280.0, min(k.chin - 220.0, (k.top + k.chin) * 0.5))
    k.set(room, "transform/anchor", [W / 2, face_y])
    k.set(room, "transform/position", [W / 2, face_y])
    k.keys(room, "transform/scale", [(0.0, [100.0, 100.0]), (k.d, [108.0, 108.0])], ease=0)

    if grade == "warm":
        cb = dict(shadowRed=4.0, shadowBlue=-6.0, midRed=11.0, midGreen=2.0, midBlue=-9.0, hiRed=14.0, hiGreen=4.0, hiBlue=-10.0, preserveLuminosity=True)
        blue_curve = "0,0.03 0.5,0.48 1,0.95"
    else:
        cb = dict(shadowRed=-8.0, shadowBlue=13.0, midRed=-7.0, midGreen=3.0, midBlue=11.0, hiRed=-4.0, hiGreen=2.0, hiBlue=8.0, preserveLuminosity=True)
        blue_curve = "0,0.04 0.5,0.54 1,1"

    k.effect(room, "Color Balance", 1, **cb)
    k.effect(room, "Curves", 2, rgb="0,0.03 0.25,0.22 0.78,0.82 1,0.97", blue=blue_curve)
    k.effect(room, "Vignette", 3, amount=34.0, angleOfView=54.0, center=[W / 2, 740.0], pinHighlights=25.0)
    k.effect(room, "Add Grain", 4, viewingMode=2, previewRegion__showBox=False, tweaking__intensity=0.28, tweaking__size=1.1, color__monochromatic=True)

    # Letterbox framing: top bar clears the face, bottom bar anchors above the captions zone.
    top_h, bot_h = 210.0, 640.0
    top_bar = k.box("Banda · Superior", (W / 2, top_h / 2), (W, top_h), "#000000", radius=0)
    bot_bar = k.box("Banda · Inferior", (W / 2, H - bot_h / 2), (W, bot_h), "#000000", radius=0)
    k.keys(top_bar, "transform/position", [(bars_on, [W / 2, -top_h / 2]), (bars_on + 0.75, [W / 2, top_h / 2])], ease=75)
    k.keys(bot_bar, "transform/position", [(bars_on, [W / 2, H + bot_h / 2]), (bars_on + 0.75, [W / 2, H - bot_h / 2])], ease=75)

    if p.get("text"):
        sub_y = max(k.chin + 180.0, 1170.0)
        rule = k.line("Trazo · Acento", [(485, sub_y - 76), (595, sub_y - 76)], accent, 4, at=text_on, dur=0.45)
        sub = k.label(p["text"], (W / 2, sub_y + 6), (860, 140), 50, PAPER, style="Italic", font=SERIF, lines=2, name="TXT · Subtítulo")
        k.shadow(sub, size=30, opacity=95, distance=4)
        k.slide(sub, text_on + 0.08, dy=20, dur=0.55)
        k.keys(sub, "transform/opacity", [(text_on + 0.08, 0), (text_on + 0.45, 100)], ease=40)
        k.front(rule)
        k.front(sub)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    bars_on = float(p.get("barsOn") if p.get("barsOn") is not None else 0.25)
    out = [(bars_on, "apagar")]
    if p.get("text"):
        text_on = float(p.get("textOn") if p.get("textOn") is not None else 1.3)
        out.append((text_on, "papel"))
    return out
