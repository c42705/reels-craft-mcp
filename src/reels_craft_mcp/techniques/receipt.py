"""Thermal receipt printer: paper feeds out line by line, adds total and barcode, then cuts and drops."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, PAPER, WHITE, Board, soft

ABOUT = "ticket térmico que sale línea a línea de la impresora con código de barras y corte final"
WHEN = "desglosa precios, costes o conceptos que suman un total"
FIELDS = {
    "title?": "text:28",
    "items[2-7]": {"label": "text:22", "amount": "text:12", "on?": "time"},
    "total": "text:16",
    "totalOn?": "time",
}
SAMPLE = {
    "title": "CLOUD STACK · BILLING",
    "items": [
        {"label": "Compute instances", "amount": "$140.00", "on": 0.7},
        {"label": "Managed database", "amount": "$85.00", "on": 1.4},
        {"label": "Vector storage", "amount": "$42.00", "on": 2.1},
        {"label": "Egress bandwidth", "amount": "$19.00", "on": 2.8},
    ],
    "total": "$286.00",
    "totalOn": 3.6,
}
BAR_WIDTHS = (6, 12, 4, 8, 14, 4, 10, 6, 4, 12, 8, 4, 6, 14, 4, 8, 10, 4, 12, 6)


def _ons(items: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(1.0, dur - 2.6)
    return [it.get("on", round(0.6 + i * span / len(items), 2)) for i, it in enumerate(items)]


def _zigzag(cx: float, y: float, w: float, teeth: int = 24, amp: float = 12) -> List[List[float]]:
    pts = [[cx - w / 2, y]]
    for i in range(teeth + 1):
        px = cx - w / 2 + w * i / teeth
        py = y + (amp if i % 2 else 0)
        pts.append([px, py])
    pts.append([cx + w / 2, y])
    return pts


def build(k: Board, p: Dict[str, Any]) -> None:
    items, accent = p["items"], k.b["accent"]
    ons = _ons(items, k.d)
    total_on = p.get("totalOn", max(ons[-1] + 0.65, k.d - 2.0))
    bar_on = min(k.d - 1.15, total_on + 0.45)
    cut_on = min(k.d - 0.65, bar_on + 0.45)

    pw, slot_y = 760, 305
    step = 62 if len(items) <= 5 else 54
    y_head = slot_y + 72
    y_first = y_head + 78
    y_total = y_first + len(items) * step + 34
    y_bar = y_total + 110
    h_paper = (y_bar + 92) - slot_y

    k.bg("#12161F")
    layers: List[int] = []

    paper = k.box("Ticket · Papel", (540, slot_y + h_paper / 2), (pw, h_paper), PAPER, radius=0, shadow=True)
    k.set(paper, "transform/anchor", [0, -h_paper / 2])
    k.set(paper, "transform/position", [540, slot_y])
    layers.append(paper)

    feed: List[Tuple[float, float]] = [(0.0, slot_y + 22), (0.22, y_head + 48)]
    for on, i in zip(ons, range(len(items))):
        feed.append((on, y_first + i * step + 34))
    feed += [(total_on, y_total + 48), (bar_on, slot_y + h_paper)]

    scale_keys = [(0.0, [100, 100 * (feed[0][1] - slot_y) / h_paper])]
    bot_keys = [(0.0, [540, 960 + feed[0][1]])]
    for idx, (t, target_y) in enumerate(feed[1:], start=1):
        prev_y = feed[idx - 1][1]
        scale_keys.append((max(0.0, t - 0.14), [100, 100 * (prev_y - slot_y) / h_paper]))
        bot_keys.append((max(0.0, t - 0.14), [540, 960 + prev_y]))
        scale_keys.append((t, [100, 100 * (target_y - slot_y) / h_paper]))
        bot_keys.append((t, [540, 960 + target_y]))
    k.keys(paper, "transform/scale", scale_keys)

    bot_zig = k.line("Ticket · Zigzag inferior", _zigzag(540, 0, pw, amp=13), PAPER, 2, closed=True, fill=PAPER)
    k.keys(bot_zig, "transform/position", bot_keys)
    layers.append(bot_zig)

    top_zig = k.line("Ticket · Zigzag superior", _zigzag(540, slot_y, pw, amp=-13), PAPER, 2, closed=True, fill=PAPER)
    k.show(top_zig, cut_on)
    layers.append(top_zig)

    hdr = k.label((p.get("title") or "RECEIPT · SUMMARY").upper(), (540, y_head), (660, 52), 40, INK, font=MONO, style="Black")
    k.show(hdr, 0.15)
    rule1 = k.line("Ticket · Regla 1", [(200, y_head + 38), (880, y_head + 38)], soft(INK, PAPER, 0.55), 3, dash=(10, 10))
    k.show(rule1, 0.18)
    layers += [hdr, rule1]

    for i, (item, on) in enumerate(zip(items, ons)):
        y = y_first + i * step
        lbl = k.label(item["label"], (430, y), (455, 44), 34, INK, align="left", font=MONO, style="Medium")
        amt = k.label(item["amount"], (770, y), (225, 44), 34, INK, align="right", font=MONO, style="Bold")
        for lyr in (lbl, amt):
            k.slide(lyr, on, dy=-14, dur=0.14)
        layers += [lbl, amt]

    rule2 = k.line("Ticket · Regla 2", [(200, y_total - 44), (880, y_total - 44)], soft(INK, PAPER, 0.55), 3, dash=(10, 10))
    k.show(rule2, total_on)
    hi = k.box("Ticket · Banda total", (540, y_total), (680, 62), accent, radius=8)
    k.grow(hi, total_on, 0.25, axis="x")
    tot_lbl = k.label("TOTAL", (330, y_total), (220, 48), 40, INK, align="left", font=MONO, style="Black")
    tot_val = k.label(p["total"], (650, y_total), (420, 54), 46, INK, align="right", font=MONO, style="Black")
    for lyr in (tot_lbl, tot_val):
        k.show(lyr, total_on + 0.05)
    layers += [rule2, hi, tot_lbl, tot_val]

    gaps = [8 if j % 3 else 14 for j in range(len(BAR_WIDTHS))]
    total_bw = sum(BAR_WIDTHS) + sum(gaps[:-1])
    bx = 540.0 - total_bw / 2
    for j, (bw, gap) in enumerate(zip(BAR_WIDTHS, gaps)):
        bx += bw / 2
        bar = k.box(f"Código · {j + 1}", (bx, y_bar - 14), (bw, 66), INK, radius=0)
        k.show(bar, bar_on + j * 0.008)
        layers.append(bar)
        bx += bw / 2 + gap
    code_txt = k.label("0492  8810  4921  008", (540, y_bar + 42), (620, 38), 30, soft(INK, PAPER, 0.4), font=MONO, style="Bold")
    k.show(code_txt, bar_on + 0.12)
    layers.append(code_txt)

    rig = k.null("Ticket · Completo", (540, slot_y))
    k.carry(rig, *layers)
    k.keys(rig, "transform/position", [(cut_on + 0.04, [540, slot_y]), (cut_on + 0.34, [540, slot_y + 74])])
    k.keys(rig, "transform/rotation", [(cut_on + 0.04, 0), (cut_on + 0.36, -1.8)])

    k.box("Impresora · Cuerpo", (540, 260), (860, 96), "#232934", radius=16, shadow=True)
    k.box("Impresora · Ranura", (540, slot_y - 4), (790, 14), "#090C11", radius=4)
    k.dot("Impresora · LED", (910, 250), 16, accent)
    cut_flash = k.line("Impresora · Corte", [(155, slot_y), (925, slot_y)], accent, 6, at=cut_on, dur=0.14)
    k.fade(cut_flash, cut_on + 0.16, dur=0.12, to=0, frm=100)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["items"], 6.0)
    total_on = p.get("totalOn", max(ons[-1] + 0.65, 4.0))
    cut_on = min(5.35, total_on + 0.9)
    return ([(t, "teclado") for t in ons[:3]] + [(total_on, "dinero"), (cut_on, "papel")])[:6]
