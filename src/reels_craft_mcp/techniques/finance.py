"""Finanzas: cotización con línea y flecha, calculadora que teclea o reparto de un total."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence

from reels_craft_mcp.techniques.kit import GREY, WHITE, Board

ABOUT = "cotización, calculadora o reparto de un presupuesto en partes proporcionales"
WHEN = "muestra una cifra financiera, un cálculo o cómo se reparte un total"
FIELDS = {
    "kind": ("ticker", "calculator", "flow"),
    "label?": "text:30",
    "price?": "number",
    "change?": "number",
    "currency?": "text:4",
    "expression?": "text:24",
    "result?": "number",
    "total?": "number",
    "parts[2-5]?": {"label": "text:18", "amount": "number", "on?": "time"},
    "on?": "time",
}
SAMPLE = {
    "kind": "flow",
    "label": "Monthly budget",
    "currency": "$",
    "total": 1200,
    "parts": [
        {"label": "Product", "amount": 600, "on": 1.2},
        {"label": "Marketing", "amount": 360, "on": 1.6},
        {"label": "Operations", "amount": 240, "on": 2.0},
    ],
    "on": 0.4,
}
PALETTE = ("#4CC9F0", "#F4A261", "#9B5DE5", "#2A9D8F", "#E76F51")


def verify(p: Dict[str, Any]) -> List[str]:
    kind, errors = p["kind"], []
    if kind == "ticker":
        if p.get("price") is None:
            errors.append("price: es obligatorio para ticker")
        if p.get("change") is None:
            errors.append("change: es obligatorio para ticker")
    elif kind == "calculator":
        if not p.get("expression"):
            errors.append("expression: es obligatorio para calculator")
        if p.get("result") is None:
            errors.append("result: es obligatorio para calculator")
    else:
        if p.get("total") is None:
            errors.append("total: es obligatorio para flow")
        parts = p.get("parts")
        if not parts:
            errors.append("parts: es obligatorio para flow")
        else:
            if any(pt["amount"] <= 0 for pt in parts):
                errors.append("parts: usa importes positivos")
            if p.get("total") is not None and abs(sum(pt["amount"] for pt in parts) - p["total"]) > 0.01:
                errors.append("parts: la suma de amount debe ser igual a total")
    return errors


def _dec(v: float) -> int:
    return 0 if float(v).is_integer() else (1 if round(v, 1) == v else 2)


def _money(v: float, cur: str) -> str:
    return f"{cur}{v:.{_dec(v)}f}"


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=at, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=at + dur, value=100)


def _ticker(k: Board, p: Dict[str, Any]) -> None:
    price, change, cur = p["price"], p["change"], p.get("currency", "")
    on, up = p.get("on", 0.4), p["change"] >= 0
    col = k.b["accent"] if up else "#E5383B"
    k.bg("ink", line="#1E2A44")
    if p.get("label"):
        k.slide(k.label(p["label"], (540, 280), (860, 70), 50, "#C9D3E6"), on, dy=-40)
    big = k.label(_money(price, cur), (540, 430), (860, 160), 124, WHITE, style="Black", name="TXT · Precio")
    k.count(big, on, 1.2, price - change, price, decimals=_dec(price), prefix=cur)
    k.pop(big, on)
    if up:
        k.arrow("Flecha · sube", (380, 610), (380, 530), col, 12, at=on + 0.9, dur=0.3, head=36)
    else:
        k.arrow("Flecha · baja", (380, 530), (380, 610), col, 12, at=on + 0.9, dur=0.3, head=36)
    prev = price - change
    pct = change / prev * 100 if prev else 0
    k.slide(k.label(f"{'+' if up else ''}{pct:.1f}%", (640, 570), (400, 80), 68, col, align="left", style="Black", name="TXT · Cambio"), on + 1.0, dx=60, dy=0)
    n, start = 10, price - change
    amp = max(abs(change), abs(price) * 0.05, 1) * 0.18
    vals = [start + change * i / (n - 1) + amp * math.sin(i * 1.9) * (1 if i < n - 1 else 0) for i in range(n)]
    vals[-1] = price
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    pts = [[90 + i * 900 / (n - 1), 1100 - (v - lo) / span * 380] for i, v in enumerate(vals)]
    for gy in (720, 910, 1100):
        k.line("Guía", [(90, gy), (990, gy)], "#1E2A44", 2)
    k.line("Línea · precio", pts, col, 10, at=on + 0.2, dur=1.2, smooth=True)
    k.pop(k.dot("Punto · precio", pts[-1], 32, col, stroke=WHITE, width=6), on + 1.4)


def _calculator(k: Board, p: Dict[str, Any]) -> None:
    expr, result, on = p["expression"], p["result"], p.get("on", 0.4)
    k.bg("ink", line="#1E2A44")
    k.box("Pantalla", (540, 360), (900, 220), "#0F1B33", radius=24, stroke="#2E4A7A", width=3)
    e = k.label(expr, (540, 315), (840, 80), 56, WHITE, align="right", style="Bold", name="TXT · Expresión")
    res = k.label(_money(result, ""), (540, 420), (840, 100), 86, k.b["accent"], align="right", style="Black", name="TXT · Resultado")
    rows = [["C", "±", "%", "÷"], ["7", "8", "9", "×"], ["4", "5", "6", "-"], ["1", "2", "3", "+"], ["0", ".", "="]]
    x0, y0, gap = 90, 500, 16
    kw, kh = (900 - 3 * gap) / 4, (700 - 4 * gap) / 5
    keys = {}
    for r, row in enumerate(rows):
        for c, label in enumerate(row):
            if r == 4 and c == 0:
                w, x = kw * 2 + gap, x0 + (kw * 2 + gap) / 2
            elif r == 4:
                w, x = kw, x0 + (c + 1) * (kw + gap) + kw / 2
            else:
                w, x = kw, x0 + c * (kw + gap) + kw / 2
            y = y0 + r * (kh + gap) + kh / 2
            base = k.b["accent"] if label == "=" else ("#3A4A6B" if label in "+-×÷%" else "#1E2A44")
            key = k.box(f"Tecla · {label}", (x, y), (w, kh), base, radius=18, stroke="#2E4A7A", width=2)
            k.label(label, (x, y), (w - 20, kh - 20), 56, "#1B2438" if label == "=" else WHITE, style="Black", name=f"TXT · Tecla {label}")
            keys[label] = (key, base)
    norm = {"*": "×", "/": "÷", "x": "×", "X": "×"}
    chars = [norm.get(ch, ch) for ch in expr if not ch.isspace()]
    step = min(0.22, max(0.08, (k.d * 0.4) / max(1, len(chars))))
    _type(k, e, on, len(chars) * step)
    events: Dict[str, List[Any]] = {}
    for i, ch in enumerate(chars):
        if ch in keys:
            events.setdefault(ch, []).extend([(on + i * step, "#FFD166"), (on + i * step + 0.16, keys[ch][1])])
    for ch, ev in events.items():
        k.keys(keys[ch][0], "contents/group/contents/fill/color", sorted(ev), ease=0)
    res_at = on + len(chars) * step + 0.25
    k.count(res, res_at, 0.5, 0, result, decimals=_dec(result))
    k.pop(res, res_at)


def _bezier(x0: float, y0: float, x1: float, y1: float, steps: int = 12) -> List[List[float]]:
    dx = (x1 - x0) * 0.55
    c1x, c2x = x0 + dx, x1 - dx
    pts = []
    for i in range(steps + 1):
        u = i / steps
        m = 1 - u
        x = m**3 * x0 + 3 * m**2 * u * c1x + 3 * m * u**2 * c2x + u**3 * x1
        y = m**3 * y0 + 3 * m**2 * u * y0 + 3 * m * u**2 * y1 + u**3 * y1
        pts.append([x, y])
    return pts


def _pulse(k: Board, dot: int, pts: Sequence[Sequence[float]], start: float) -> None:
    travel, pause = 0.75, 0.4
    pos, op, t = [(0.0, list(pts[0]))], [(0.0, 0)], start
    n = len(pts) - 1
    while t < k.d - 0.3:
        for idx, pt in enumerate(pts):
            pos.append((t + travel * idx / n, list(pt)))
        op += [(t - 1 / 30, 0), (t, 100), (t + travel, 100), (t + travel + 0.04, 0)]
        t += travel + pause
    k.keys(dot, "transform/position", pos, ease=0)
    k.keys(dot, "transform/opacity", op, ease=0)


def _flow(k: Board, p: Dict[str, Any]) -> None:
    total, parts, cur, on = p["total"], p["parts"], p.get("currency", ""), p.get("on", 0.4)
    k.bg("ink", line="#1E2A44")
    if p.get("label"):
        k.slide(k.label(p["label"], (540, 265), (860, 65), 46, "#C9D3E6"), on, dy=-30)
    big = k.label(_money(total, cur), (540, 345), (860, 120), 104, k.b["accent"], style="Black", name="TXT · Total")
    k.count(big, on, 0.8, 0, total, decimals=_dec(total), prefix=cur)
    k.pop(big, on)
    trunk_x, trunk_w, trunk_h = 155, 88, 460
    trunk_top = 825 - trunk_h / 2
    k.pop(k.box("Tronco · Marco", (trunk_x, 825), (trunk_w + 4, trunk_h + 4), "#0F1B33", radius=6, stroke="#2E4A7A", width=3), on + 0.1)
    n = len(parts)
    y_cursor = trunk_top
    card_top, card_bot = 480, 1170
    slot = (card_bot - card_top) / n
    card_h = min(124, slot - 16)
    for i, pt in enumerate(parts):
        t = pt.get("on", on + 0.7 + i * 0.3)
        col = PALETTE[i % len(PALETTE)]
        frac = pt["amount"] / total
        bh = max(18, trunk_h * frac)
        sy = y_cursor + bh / 2
        y_cursor += bh
        dy = card_top + (i + 0.5) * slot
        seg = k.box(f"Tronco · {pt['label']}", (trunk_x, sy), (trunk_w, bh + 1), col, radius=0)
        k.grow(seg, on + 0.25 + i * 0.08, 0.35, axis="y")
        pts = _bezier(trunk_x + trunk_w / 2, sy, 560, dy)
        band = k.line(f"Banda · {pt['label']}", pts, col, bh, at=t, dur=0.5, smooth=True)
        k.set(band, "contents/group/contents/stroke/cap", 0)
        card = k.box(f"Destino · {pt['label']}", (772, dy), (424, card_h), "#0F1B33", radius=16, stroke=col, width=3)
        k.pop(card, t + 0.3)
        lbl = k.label(pt["label"], (704, dy), (252, 82), 38, WHITE, align="left", lines=2)
        amt = k.label(_money(pt["amount"], cur), (906, dy - 16), (130, 52), 38, col, align="right", style="Black")
        pct = k.label(f"{round(100 * frac)}%", (906, dy + 28), (130, 36), 30, GREY, align="right", style="Bold")
        for layer in (lbl, amt, pct):
            k.show(layer, t + 0.35)
        dot = k.dot(f"Flujo · {pt['label']}", pts[0], min(18, bh * 0.45), WHITE)
        k.set(dot, "transform/opacity", 0)
        _pulse(k, dot, pts, t + 0.55)


def build(k: Board, p: Dict[str, Any]) -> None:
    {"ticker": _ticker, "calculator": _calculator, "flow": _flow}[p["kind"]](k, p)


def cues(p: Dict[str, Any]) -> List[Any]:
    kind, on = p["kind"], p.get("on", 0.4)
    if kind == "ticker":
        return [(on, "dinero")]
    if kind == "calculator":
        expr = p.get("expression", "")
        step = min(0.22, max(0.08, (p.get("duration", 6) * 0.4) / max(1, len(expr))))
        return [(on, "teclado"), (on + len(expr) * step + 0.25, "acierto")]
    parts = p.get("parts") or []
    return [(on, "dinero")] + [(pt.get("on", on + 0.7 + i * 0.3), "clic") for i, pt in enumerate(parts[:4])]
