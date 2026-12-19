"""A phrase told across 2-4 real-world supports (search, receipt, newspaper, notebook, sticky, sign) pushing in."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, PAPER, SERIF, WHITE, Board, soft

ABOUT = "frase contada en 2 a 4 soportes reales (buscador, ticket, periódico, cuaderno, post-it, cartel)"
WHEN = "recorre una idea mostrando cómo aparece en distintos objetos cotidianos"
FIELDS = {
    "items[2-4]": {
        "kind": ("search", "receipt", "newspaper", "notebook", "sticky", "sign"),
        "text": "text:40",
        "on?": "time",
    }
}
SAMPLE = {
    "items": [
        {"kind": "search", "text": "Why do users leave before step three?", "on": 0.4},
        {"kind": "sticky", "text": "Too many fields on screen one", "on": 1.8},
        {"kind": "notebook", "text": "Cut the form down to one click", "on": 3.2},
        {"kind": "sign", "text": "CONVERSION DOUBLED IN A WEEK", "on": 4.5},
    ]
}
CX, CY = 540.0, 735.0


def _ons(items: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(1.0, dur - 1.4)
    return [it.get("on", round(0.35 + i * span / len(items), 2)) for i, it in enumerate(items)]


def _zigzag(cx: float, y: float, w: float, amp: float, teeth: int = 18) -> List[List[float]]:
    pts = [[cx - w / 2, y]]
    for i in range(teeth + 1):
        pts.append([cx - w / 2 + w * i / teeth, y + (amp if i % 2 else 0)])
    pts.append([cx + w / 2, y])
    return pts


def _support(k: Board, kind: str, text: str, idx: int, accent: str) -> List[int]:
    parts: List[int] = []
    if kind == "search":
        parts.append(k.box(f"Buscador · Marco {idx}", (CX, CY), (860, 480), WHITE, radius=24, shadow=True))
        parts.append(k.box(f"Buscador · Barra {idx}", (CX, CY - 195), (860, 90), "#E6ECF4", radius=16))
        for j, c in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
            parts.append(k.dot(f"Buscador · Botón {idx}-{j}", (160 + j * 36, CY - 195), 20, c))
        parts.append(k.box(f"Buscador · Caja {idx}", (CX, CY - 45), (770, 145), "#F5F8FC", radius=72, stroke="#CBD5E1", width=4))
        parts.append(k.dot(f"Buscador · Lupa {idx}", (225, CY - 50), 38, "#F5F8FC", stroke="#64748B", width=6))
        parts.append(k.line(f"Buscador · Mango {idx}", [(240, CY - 35), (262, CY - 13)], "#64748B", 6))
        parts.append(k.box(f"Buscador · Ir {idx}", (855, CY - 45), (96, 96), accent, radius=48))
        parts.append(k.label("GO", (855, CY - 45), (80, 50), 34, INK, style="Black"))
        parts.append(k.label(text, (545, CY - 45), (510, 118), 40, INK, align="left", lines=3, style="Bold"))
        for j, w in enumerate((680, 520)):
            parts.append(k.box(f"Buscador · Línea {idx}-{j}", (200 + w / 2, CY + 95 + j * 54), (w, 22), "#DCE4F0", radius=11))
    elif kind == "receipt":
        parts.append(k.box(f"Ticket · Papel {idx}", (CX, CY), (620, 740), PAPER, radius=0, shadow=True))
        parts.append(k.line(f"Ticket · Sup {idx}", _zigzag(CX, CY - 370, 620, -14), PAPER, 2, closed=True, fill=PAPER))
        parts.append(k.line(f"Ticket · Inf {idx}", _zigzag(CX, CY + 370, 620, 14), PAPER, 2, closed=True, fill=PAPER))
        parts.append(k.label("STORE · RECEIPT", (CX, CY - 295), (520, 50), 36, INK, font=MONO, style="Black"))
        parts.append(k.line(f"Ticket · R1 {idx}", [(270, CY - 245), (810, CY - 245)], soft(INK, PAPER, 0.5), 3, dash=(10, 10)))
        parts.append(k.label("PLAN FEE       $49.00", (CX, CY - 195), (520, 40), 30, soft(INK, PAPER, 0.45), font=MONO, style="Bold"))
        parts.append(k.box(f"Ticket · Acento {idx}", (CX, CY - 20), (550, 235), accent, radius=10))
        parts.append(k.label(text, (CX, CY - 20), (500, 200), 46, INK, font=MONO, style="Black", lines=3))
        parts.append(k.line(f"Ticket · R2 {idx}", [(270, CY + 135), (810, CY + 135)], soft(INK, PAPER, 0.5), 3, dash=(10, 10)))
        for j, bw in enumerate((8, 14, 6, 10, 16, 6, 12, 8, 14, 6, 10, 16, 8, 12)):
            parts.append(k.box(f"Ticket · Bar {idx}-{j}", (335 + j * 31, CY + 235), (bw, 95), INK, radius=0))
    elif kind == "newspaper":
        parts.append(k.box(f"Periódico · Hoja {idx}", (CX, CY), (850, 680), "#EDE7D9", radius=6, shadow=True))
        parts.append(k.label("THE DAILY EDITION", (CX, CY - 255), (760, 64), 48, INK, font=SERIF, style="Black"))
        parts.append(k.line(f"Periódico · R1 {idx}", [(155, CY - 205), (925, CY - 205)], INK, 6))
        parts.append(k.line(f"Periódico · R2 {idx}", [(155, CY - 193), (925, CY - 193)], INK, 2))
        parts.append(k.box(f"Periódico · Banda {idx}", (CX, CY - 15), (770, 270), soft(accent, "#EDE7D9", 0.55), radius=6))
        parts.append(k.label(text.upper(), (CX, CY - 15), (730, 250), 62, INK, font=SERIF, style="Black", lines=3))
        for col_x in (340, 740):
            for r in range(3):
                parts.append(k.box(f"Periódico · Col {idx}-{col_x}-{r}", (col_x, CY + 175 + r * 42), (340, 18), "#B8B09E", radius=4))
    elif kind == "notebook":
        parts.append(k.box(f"Cuaderno · Hoja {idx}", (CX, CY), (790, 740), "#F6F1E3", radius=12, shadow=True))
        parts.append(k.line(f"Cuaderno · Margen {idx}", [(245, CY - 370), (245, CY + 370)], "#DF8D8D", 4))
        for r in range(8):
            ry = CY - 265 + r * 76
            parts.append(k.line(f"Cuaderno · Lin {idx}-{r}", [(145, ry), (935, ry)], "#C0CFE0", 2))
        for r in range(7):
            ey = CY - 255 + r * 85
            parts.append(k.dot(f"Cuaderno · Esp {idx}-{r}", (175, ey), 22, "#2B3240"))
            parts.append(k.line(f"Cuaderno · Aro {idx}-{r}", [(125, ey - 8), (175, ey)], "#8A94A6", 6))
        parts.append(k.label(text, (580, CY - 20), (610, 290), 54, INK, font=SERIF, style="Bold", lines=3))
        parts.append(k.box(f"Cuaderno · Sub {idx}", (575, CY + 105), (540, 14), accent, radius=6))
    elif kind == "sticky":
        parts.append(k.box(f"Postit · Nota {idx}", (CX, CY), (690, 690), "#FDE68A", radius=8, shadow=True))
        parts.append(k.box(f"Postit · Banda {idx}", (CX, CY - 295), (690, 100), "#F5CE54", radius=4))
        parts.append(k.box(f"Postit · Cinta {idx}", (CX, CY - 345), (220, 56), accent, radius=4))
        parts.append(k.label(text, (CX, CY + 30), (590, 420), 60, INK, style="Black", lines=3))
    else:
        for sx in (360, 720):
            parts.append(k.box(f"Cartel · Poste {idx}-{sx}", (sx, CY + 290), (26, 300), "#6B788E", radius=4))
        parts.append(k.box(f"Cartel · Placa {idx}", (CX, CY - 20), (850, 480), accent, radius=24, stroke=INK, width=10, shadow=True))
        parts.append(k.box(f"Cartel · Borde {idx}", (CX, CY - 20), (814, 444), accent, radius=16, stroke=INK, width=4))
        for rx, ry in ((165, CY - 210), (915, CY - 210), (165, CY + 170), (915, CY + 170)):
            parts.append(k.dot(f"Cartel · Remache {idx}-{rx}", (rx, ry), 14, INK))
        parts.append(k.label(text.upper(), (CX, CY - 20), (740, 360), 68, INK, style="Black", lines=3))
    return parts


def build(k: Board, p: Dict[str, Any]) -> None:
    items, accent = p["items"], k.b["accent"]
    ons = _ons(items, k.d)
    k.bg("#141923", line="#1D2535")

    for i, (item, on) in enumerate(zip(items, ons)):
        parts = _support(k, item["kind"], item["text"], i + 1, accent)
        nxt = ons[i + 1] if i + 1 < len(items) else None
        hide_t = nxt + 0.22 if nxt is not None else None
        for part in parts:
            if i > 0 or hide_t is not None:
                k.show(part, max(0.0, on - 0.16) if i > 0 else 0.0, hide=hide_t)
        rig = k.null(f"Soporte · {i + 1}", (CX, CY))
        k.carry(rig, *parts)
        if item["kind"] == "sticky":
            k.set(rig, "transform/rotation", -2.5)
        pos_keys: List[Tuple[float, List[float]]] = [(0.0, [CX, CY])] if i == 0 else [(max(0.0, on - 0.16), [CX + 1140, CY]), (on + 0.14, [CX, CY])]
        if nxt is not None:
            pos_keys += [(max(on + 0.2, nxt - 0.16), [CX, CY]), (nxt + 0.16, [CX - 1140, CY])]
        k.keys(rig, "transform/position", pos_keys)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["items"], 6.0)
    snd = {"search": "teclado", "receipt": "papel", "newspaper": "papel", "notebook": "papel", "sticky": "tarjeta", "sign": "golpe"}
    return [(t, snd[it["kind"]]) for t, it in zip(ons, p["items"])]
