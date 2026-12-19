"""Cork evidence board with pinned notes/photos, red thread connections, and a circled key item."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, PAPER, RED, WHITE, Board

ABOUT = "tablero de corcho con notas y fotos conectadas por hilo rojo y elemento clave rodeado"
WHEN = "conecta pistas, causas o pasos en secuencia como una investigación"
FIELDS = {
    "title?": "text:36",
    "items[3-6]": {"text": "text:42", "image?": "file", "on?": "time"},
    "key?": "number",
    "keyOn?": "time",
}
SAMPLE = {
    "title": "WHY LAUNCHES STALL",
    "items": [
        {"text": "Unclear target user profile", "on": 0.6},
        {"text": "Landing page copy tested", "image": "app.png", "on": 1.6},
        {"text": "Activation drops on step 2", "on": 2.6},
        {"text": "Onboarding asks too much", "on": 3.6},
    ],
    "key": 3,
    "keyOn": 4.7,
}
LAYOUTS: Dict[int, List[Tuple[float, float]]] = {
    3: [(310, 480), (760, 745), (320, 1020)],
    4: [(305, 480), (765, 535), (315, 910), (760, 990)],
    5: [(300, 445), (775, 480), (310, 765), (770, 800), (540, 1095)],
    6: [(300, 445), (775, 480), (310, 765), (770, 800), (300, 1085), (775, 1115)],
}
ANGLES = (-4.0, 3.5, -2.5, 4.0, -3.5, 2.5)
NOTE_COLORS = (PAPER, "#F6E7A8", PAPER, "#F4EAD2", "#F6E7A8", PAPER)


def verify(p: Dict[str, Any]) -> List[str]:
    k = p.get("key")
    return [f"key: debe ser de 1 a {len(p['items'])}"] if k is not None and not 1 <= k <= len(p["items"]) else []


def _ons(items: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(1.0, dur - 1.9)
    return [it.get("on", round(0.5 + i * span / len(items), 2)) for i, it in enumerate(items)]


def _circle_pts(cx: float, cy: float, rx: float, ry: float) -> List[List[float]]:
    return [
        [
            cx + rx * math.cos(2 * math.pi * i / 22) + math.sin(i * 11.3) * 7,
            cy + ry * math.sin(2 * math.pi * i / 22) + math.cos(i * 7.7) * 6,
        ]
        for i in range(22)
    ]


def build(k: Board, p: Dict[str, Any]) -> None:
    items, accent = p["items"], k.b["accent"]
    ons = _ons(items, k.d)
    key_idx = int(p.get("key") or len(items)) - 1
    key_on = p.get("keyOn", max(ons[-1] + 0.7, k.d - 0.9))
    coords = LAYOUTS[len(items)]
    w, h = (400, 265) if len(items) <= 4 else (385, 232)

    k.bg("#2A1B12")
    k.box("Marco · Madera", (540, 745), (976, 1040), "#5A3820", radius=16, shadow=True)
    k.box("Tablero · Corcho", (540, 745), (928, 992), "#C49563", radius=8)

    tape = k.box("Cinta · Cabecera", (540, 275), (560, 62), INK, radius=6, shadow=True)
    k.pop(tape, 0.0)
    for dx in (-260, 260):
        k.pop(k.box("Cinta · Acento", (540 + dx, 275), (36, 62), accent, radius=3), 0.04)
    k.show(k.label((p.get("title") or "CASE EVIDENCE").upper(), (540, 275), (470, 48), 38, WHITE, font=MONO, style="Bold"), 0.04)

    pins: List[Tuple[float, float]] = []
    for i, (item, (cx, cy), on) in enumerate(zip(items, coords, ons)):
        ang = ANGLES[i % len(ANGLES)]
        rad = math.radians(ang)
        d = h / 2 - 22
        pins.append((cx + d * math.sin(rad), cy - d * math.cos(rad)))

        has_img = bool(item.get("image"))
        bg_col = PAPER if has_img else NOTE_COLORS[i % len(NOTE_COLORS)]
        card = k.box(f"Nota · {i + 1}", (cx, cy), (w, h), bg_col, radius=6, shadow=True)
        parts = [card]
        if has_img:
            img, _ = k.picture(item["image"], f"IMG · {i + 1}", (cx, cy - 26), (w - 34, h - 102), cover=True)
            txt = k.label(item["text"], (cx, cy + h / 2 - 42), (w - 34, 68), 34, INK, lines=2, style="Bold")
            parts += [img, txt]
        else:
            parts.append(k.label(item["text"], (cx, cy + 12), (w - 44, h - 72), 40, INK, lines=3, style="Bold"))
        for part in parts:
            k.show(part, on)
        rig = k.null(f"Tarjeta · {i + 1}", (cx, cy))
        k.carry(rig, *parts)
        k.set(rig, "transform/rotation", ang)
        k.keys(rig, "transform/scale", [(on, [35, 35]), (on + 0.16, [108, 108]), (on + 0.28, [100, 100])])

    for i in range(1, len(pins)):
        k.line(f"Hilo · {i}", [pins[i - 1], pins[i]], RED, 6, at=ons[i] + 0.1, dur=0.3)

    for i, (px, py) in enumerate(pins):
        pin = k.dot(f"Chincheta · {i + 1}", (px, py), 26, accent if i == key_idx else RED, stroke="#7B191B", width=3)
        k.shadow(pin, size=18, opacity=50, distance=6)
        k.pop(pin, ons[i] + 0.05)

    kx, ky = coords[key_idx]
    k.line("Círculo · Clave", _circle_pts(kx, ky, w * 0.56, h * 0.58), RED, 9, at=key_on, dur=0.5, closed=True, smooth=True)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["items"], 6.0)
    key_on = p.get("keyOn", max(ons[-1] + 0.7, 5.1))
    return ([(t, "papel" if it.get("image") else "tarjeta") for t, it in zip(ons[:4], p["items"])] + [(key_on, "acierto")])[:6]
