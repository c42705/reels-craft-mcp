"""Sound effects for the moments of a reel: a public domain library with the instant of each hit.

The plan asks for a *moment* (``papel``, ``golpe``...) and each project gets its own sounds for it, so two videos do
not sound the same. A beat can also name a sound: ``"sfx": [{"sound": "vinyl-scratch", "at": {"word": "hunch"}}]``.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

LIBRARY = Path(__file__).resolve().parents[2] / "skills" / "reels-craft" / "assets" / "sfx" / "library"

# moment -> (when to use it, sounds)
MOMENTS: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "entrada": ("algo entra rápido en pantalla", ("air-whoosh", "fast-cloth-swish", "compressed-air-whoosh", "light-rope-whoosh", "fast-cloth-whoosh", "plastic-swipe-whoosh")),
    "barrido": ("la mano o la cámara barre la pantalla; cosas que salen volando", ("sliding-trailer-whoosh", "super-slow-whoosh", "space-swoosh", "metal-skimmer-whoosh")),
    "tarjeta": ("aparece una tarjeta, un dato o un elemento de una lista", ("short-pop", "crisp-mouth-pop", "low-bubble-pop", "plop-2", "clean-mouth-pop", "bubble-1")),
    "golpe": ("una palabra grande cae con peso", ("deep-sub-drop", "deep-bass-thump", "hit-4", "explosive-impact-whoosh")),
    "papel": ("recortes, notas, collage, pasar de página", ("paper-3", "paper-rip", "paper-tear-8", "cover-paper-tear-1")),
    "foto": ("se congela la imagen", ("camera-shutter-snap", "vinyl-scratch", "olympus-camera-shutter-click")),
    "apagar": ("se apaga la luz, algo se detiene", ("light-switch-click-off", "soft-light-switch-click", "light-switch-click")),
    "encender": ("se enciende una idea o una pantalla", ("power-up-apply-chime", "switch-1", "toggle-switch")),
    "romper": ("algo se rompe, se pierde o falla", ("digital-glitch-hit", "glitchy-impact", "party-popper-pop-with-air-rush")),
    "aviso": ("notificaciones, mensajes, interrupciones", ("pop-up-notification-chime", "high-chime-notification", "chime-notification", "bright-notification-chime")),
    "error": ("una creencia falsa, un no, algo mal hecho", ("incorrect-buzzer", "error-wrong-action", "quick-wrong-buzzer", "clean-digital-error")),
    "acierto": ("la respuesta correcta, una regla cumplida", ("glass-ding", "bright-bell-chime", "success-beep", "cute-ui-confirm")),
    "tension": ("sube la expectativa justo antes de un giro", ("lofi-reverse-riser", "reverse-cymbal-crash", "noise-riser-sound-fx", "reverse-impact-riser")),
    "rebobinar": ("volver atrás, replantear", ("record-rewind-whoosh", "vinyl-rewind")),
    "dinero": ("presupuesto, coste, ventas", ("cash-register-closing", "money-bag-jingle")),
    "teclado": ("escribir, buscar, dar una orden", ("mechanical-keyboard-click", "soft-keyboard-click", "computer-keyboard-click")),
    "clic": ("pulsar un botón o elegir", ("mouse-click-crisp", "short-ui-click", "sharp-mouse-click")),
    "brillo": ("un resultado valioso, algo nuevo", ("sparkle-1", "magic-shimmer-burst", "crystalline-shimmer-sting")),
    "falla_digital": ("sistemas que fallan, interferencias", ("digital-glitch-transition", "vhs-glitch", "glitch-transition-fx")),
}


@lru_cache(maxsize=1)
def sounds() -> Dict[str, Dict[str, Any]]:
    path = LIBRARY / "index.json"
    return {s["name"]: s for s in json.loads(path.read_text(encoding="utf-8"))["sounds"]} if path.is_file() else {}


def catalog() -> Dict[str, Any]:
    return {"ok": True, "license": "CC0", "moments": {k: {"when": w, "sounds": list(n)} for k, (w, n) in MOMENTS.items()}, "all": sorted(sounds())}


def pick(wanted: str, seed: str, turn: int = 0) -> Dict[str, Any] | None:
    """A sound by its name, or one for a moment: always the same in a project, different between projects."""
    if wanted in MOMENTS:
        names = [n for n in MOMENTS[wanted][1] if n in sounds()]
        if not names:
            return None
        first = int(hashlib.sha256(f"{seed}/{wanted}".encode()).hexdigest(), 16)
        wanted = names[(first + turn % 2) % len(names)]  # two voices that alternate, not a new sound each time
    sound = sounds().get(wanted)
    return {**sound, "path": LIBRARY / f"{sound['name']}.mp3"} if sound else None


def check(wanted: Any) -> str | None:
    """Problem of a beat's ``sfx``, or None."""
    if not isinstance(wanted, list):
        return 'sfx debe ser una lista de {"sound": nombre o momento, "at": segundo o {"word": ...}}'
    for row in wanted:
        if not isinstance(row, dict) or "at" not in row or not isinstance(row.get("sound"), str):
            return "cada sfx necesita sound y at"
        if row["sound"] not in MOMENTS and row["sound"] not in sounds():
            return f"no existe el sonido «{row['sound']}»; usa search_sounds"
    return None


def planned(beats: Sequence[Dict[str, Any]], words: Sequence[Dict[str, Any]], hands: Sequence[Dict[str, Any]]) -> List[Tuple[float, str]]:
    """Sounds that the plan asks for, in seconds of the reel."""
    from reels_craft_mcp import gestures
    from reels_craft_mcp.scene3d import resolve_time

    out = []
    for beat in beats:
        a, b = float(beat["start"]), float(beat["end"])
        local = [{**w, "start": w["start"] - a, "end": w["end"] - a} for w in words if a - 0.05 <= w["start"] < b]
        for row in beat.get("sfx") or []:
            at = gestures.bind({"at": row["at"]}, words, hands, a, b)["at"]
            out.append((round(a + resolve_time(at, local, b - a, f"{beat['id']}.sfx"), 3), row["sound"]))
    return out


def lay_out(cues: Sequence[Tuple[float, str]], seed: str) -> List[Dict[str, Any]]:
    """Clips for one track: the hit of each sound falls on its moment and a new sound cuts the tail of the last."""
    out: List[Dict[str, Any]] = []
    turns: Dict[str, int] = {}
    last = -1.0
    for at, wanted in sorted(cues):
        sound = pick(wanted, seed, turns.get(wanted, 0))
        if not sound or at - last < 0.12:
            continue  # two sounds at once are noise
        turns[wanted] = turns.get(wanted, 0) + 1
        start = at - sound["hit"]
        skip = max(0.0, -start)
        start = max(0.0, start)
        if out:
            if start <= out[-1]["start"] + 0.05:  # a long run-up would erase the sound before it
                start, skip = at, sound["hit"]
            out[-1]["end"] = min(out[-1]["end"], start)
        out.append({"name": sound["name"], "path": sound["path"], "start": round(start, 3), "end": round(start + sound["duration"] - skip, 3), "in": round(skip, 3), "hit": at})
        last = at
    return [c for c in out if c["end"] - c["start"] > 0.03]
