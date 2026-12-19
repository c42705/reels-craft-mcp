"""Document page on a dark desk: a clean highlighter and quote strip reveal each passage."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, Board

ABOUT = "página de documento sobre escritorio oscuro, con resaltador y citas que destacan cada pasaje"
WHEN = "señala frases clave de un informe, una carta o un contrato"
FIELDS = {  # "sheet" writes the page with editable text; "file" shows the picture of a real document
    "file?": "file",
    "sheet?": {"kicker?": "text:30", "title": "text:40", "sections[1-3]": {"heading?": "text:24", "text": "text:80"}},
    "passages[1-4]": {"area?": "area", "section?": "number", "quote?": "text:70", "on?": "time"},
}
SAMPLE = {
    "file": "documento.png",
    "passages": [
        {"area": [0.10, 0.16, 0.78, 0.16], "quote": "The first idea is rarely the final one.", "on": 0.8},
        {"area": [0.10, 0.37, 0.78, 0.16], "quote": "Clarity comes from cutting, not adding.", "on": 2.2},
        {"area": [0.10, 0.58, 0.78, 0.16], "quote": "Every sentence should earn its place.", "on": 3.6},
    ],
}
TH = math.radians(-2.5)
CX, CY = 540, 660


def _ons(passages: Sequence[Dict[str, Any]]) -> List[float]:
    return [s.get("on", 0.8 + i * 1.4) for i, s in enumerate(passages)]


def verify(p: Dict[str, Any]) -> List[str]:
    if bool(p.get("file")) == bool(p.get("sheet")):
        return ["usa file (la imagen de un documento) o sheet (una hoja con texto editable), uno de los dos"]
    if p.get("file"):
        return [f"passages[{i}]: falta area" for i, s in enumerate(p["passages"]) if not s.get("area")]
    count = len(p["sheet"]["sections"])
    return [f"passages[{i}].section: debe ir de 1 a {count}" for i, s in enumerate(p["passages"]) if s.get("section") not in range(1, count + 1)]


def _sheet(k: Board, s: Dict[str, Any]) -> Tuple[List[float], List[List[float]]]:
    """The page as native layers. Returns its rectangle and the area of each section."""
    w, h, n = 800.0, 780.0, len(s["sections"])
    left, top, wide = CX - w / 2, CY - h / 2, w - 110
    parts = [k.box("Hoja", (CX, CY), (w, h), "#FFFFFF", radius=6, shadow=True)]
    if s.get("kicker"):
        parts.append(k.label(s["kicker"], (CX, top + 62), (wide, 36), 28, "#7A6BD0", align="left", name="TXT · Antetítulo"))
    parts.append(k.label(s["title"], (CX, top + 128), (wide, 90), 72, INK, align="left", style="Black", name="TXT · Título"))
    first, step, areas = top + 205, (h - 235) / n, []
    for i, row in enumerate(s["sections"]):
        y = first + i * step
        if row.get("heading"):
            parts.append(k.label(row["heading"], (CX, y + 24), (wide, 40), 34, "#6B7080", align="left", name=f"TXT · Apartado {i + 1}"))
        body = step - 70
        parts.append(k.label(row["text"], (CX, y + 50 + body / 2), (wide, body), 50, INK, align="left", style="SemiBold", lines=3, name=f"TXT · Texto {i + 1}"))
        areas.append([40 / w, (y + 50 - top) / h, (w - 80) / w, body / h])
    rig = k.null("Hoja · Conjunto", (CX, CY))
    k.carry(rig, *parts)
    k.set(rig, "transform/rotation", math.degrees(TH))
    return [CX, CY, w, h], areas


def _comp(fx: float, fy: float, rect: Sequence[float]) -> Tuple[float, float]:
    dx, dy = (fx - 0.5) * rect[2], (fy - 0.5) * rect[3]
    return CX + dx * math.cos(TH) - dy * math.sin(TH), CY + dx * math.sin(TH) + dy * math.cos(TH)


def build(k: Board, p: Dict[str, Any]) -> None:
    passages, ons, accent = p["passages"], _ons(p["passages"]), k.b["accent"]
    k.bg("#1B1512", line="#2A211B")
    if p.get("sheet"):
        rect, areas = _sheet(k, p["sheet"])
    else:
        page, rect = k.picture(p["file"], "IMG · Documento", (CX, CY), (640, 840))
        k.set(page, "transform/rotation", math.degrees(TH))
        k.shadow(page, size=60, opacity=45, distance=20)
    for i, (s, on) in enumerate(zip(passages, ons)):
        x, y, w, h = s["area"] if p.get("file") else areas[int(s["section"]) - 1]
        a = _comp(x, y + h / 2, rect)
        b = _comp(x + w, y + h / 2, rect)
        line = k.line(f"Resaltador · {i + 1}", [a, b], "#D8F34A", max(24, h * rect[3] * 0.85), at=on, dur=0.55)
        k.set(line, "contents/group/contents/stroke/cap", 0)
        k.ec.run("layer.setBlendMode", layers=[line], mode="Multiply")
        if s.get("quote"):
            nxt = ons[i + 1] - 0.05 if i + 1 < len(ons) else None
            quote = k.null(f"Cita · {i + 1}", (540, 1170))
            k.set(quote, "transform/rotation", -0.8)
            box = k.box(f"Tira · {i + 1}", (540, 1170), (880, 100), "#F4F1EA", radius=10, shadow=True)
            bar = k.box(f"Acento · {i + 1}", (114, 1170), (14, 72), accent, radius=6)
            txt = k.label(s["quote"], (554, 1170), (800, 80), 40, INK, align="left", lines=2)
            k.carry(quote, box, bar, txt)
            k.pop(quote, on + 0.35)
            for child in (box, bar, txt):
                k.show(child, on + 0.35, hide=nxt)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = _ons(p["passages"])
    return ([(0.2, "papel")] + [(t, "brillo") for t in ons] + [(ons[-1] + 0.5, "clic")])[:6]
