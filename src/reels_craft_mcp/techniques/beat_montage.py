"""Clips cut on the beat, each one starting fast and settling into slow motion."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, W, WHITE, Board

ABOUT = "montaje de clips cortados al compás, con rampa de velocidad, golpe de zoom y destello"
WHEN = "resumen rápido, mucha actividad, antes de un giro; pide música con ritmo marcado"
SHRINK = False
FIELDS = {"clips[2-6]": {"file": "file", "text?": "text:16"}, "bpm": "number", "beats?": "number", "startOn?": "time"}
SAMPLE = {"clips": [{"file": "app.png", "text": "Build"}, {"file": "documento.png", "text": "Test"}, {"file": "app.png", "text": "Learn"}, {"file": "documento.png", "text": "Repeat"}], "bpm": 100, "beats": 2}


def _hits(p: Dict[str, Any]) -> List[float]:
    every = 60 / p["bpm"] * p.get("beats", 2)
    return [p.get("startOn", 0.0) + n * every for n in range(len(p["clips"]))]


def verify(p: Dict[str, Any]) -> List[str]:
    return [] if 60 <= p["bpm"] <= 200 and p.get("beats", 2) in (1, 2, 4) else ["bpm entre 60 y 200; beats 1, 2 o 4"]


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    return [(t, "golpe" if n == 0 else "entrada") for n, t in enumerate(_hits(p))]


def build(k: Board, p: Dict[str, Any]) -> None:
    from reels_craft_mcp.workflows import probe_media

    hits = _hits(p) + [k.d]
    k.ec.run("comp.setSwitch", switch="motionBlur", value=True)
    k.bg("black")
    for n, clip in enumerate(p["clips"]):
        on, end = hits[n], hits[n + 1]
        if on >= k.d - 0.2:
            break
        layer, scale = k.image(clip["file"], f"Clip {n + 1}", W, H, (W / 2, H / 2))
        length = probe_media(k.find(clip["file"])).get("duration") or 0
        if length > 1.5:  # video: the first third of the time shows most of the clip
            k.ec.run("layer.enableTimeRemap", layers=[layer])
            need = min(length - 0.1, (end - on) * 2.2)
            k.keys(layer, "timeRemap", [(on, 0.0), (on + (end - on) * 0.35, need * 0.72), (end, need)], ease=0)
        turn = 1 if n % 2 else -1
        k.keys(layer, "transform/scale", [(on, [scale * 1.5] * 2), (on + 0.2, [scale * 1.06] * 2), (end, [scale] * 2)])
        k.keys(layer, "transform/rotation", [(on, 5 * turn), (on + 0.2, 0)])
        k.effect(layer, "Directional Blur", 1, direction=90.0)
        k.keys(layer, "effects/#1/length", [(on, 90), (on + 0.18, 0)])
        k.ec.run("layer.setSwitch", layers=[layer], switch="motionBlur", value=True)
        k.show(layer, on, hide=end if n + 2 < len(hits) else None)
        if clip.get("text"):
            k.set(shade := k.solid(f"Sombra {n + 1}", "#000000"), "transform/opacity", 45)
            k.show(shade, on, value=45, hide=end if n + 2 < len(hits) else None)
            word = k.label(clip["text"].upper(), (W / 2, 760), (960, 260), 230, WHITE, style="Black")
            k.shadow(word, size=60, opacity=70)
            k.keys(word, "transform/scale", [(on + 0.04, [170, 170]), (on + 0.2, [100, 100]), (end, [104, 104])])
            k.show(word, on + 0.04, hide=end if n + 2 < len(hits) else None)
        flash = k.solid(f"Destello {n + 1}", WHITE)
        k.keys(flash, "transform/opacity", [(max(0, on - 1 / FPS), 0), (on, 75), (on + 0.14, 0)] if on > 0 else [(0, 75), (0.14, 0)], ease=0)
