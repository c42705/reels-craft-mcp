"""Bento grid: presenter in a rounded cell that resizes smoothly as 2-4 cards arrive."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, GREY, H, WHITE, W, Board

PERSON = True
ABOUT = "rejilla bento: el presentador en celda redondeada que se reacomoda al llegar de 2 a 4 tarjetas"
WHEN = "enumera de 2 a 4 bloques, pilares o cifras clave alrededor del presentador"
FIELDS = {
    "cells[2-4]": {"title": "text:24", "value?": "text:12", "text?": "text:60", "on?": "time"},
}
SAMPLE = {
    "cells": [
        {"title": "Response speed", "value": "3.4x", "text": "Faster onboarding across teams", "on": 0.9},
        {"title": "Manual steps", "value": "-62%", "text": "Automated handoffs end to end", "on": 2.3},
        {"title": "Adoption", "value": "94%", "text": "Active weekly workspaces", "on": 3.8},
    ]
}

# Rectangles are [left, top, width, height] inside x 90..990, y 230..1240 with 20 px gutters.
STAGES: Dict[int, List[List[Tuple[float, float, float, float]]]] = {
    2: [
        [(90, 230, 900, 1010)],
        [(90, 230, 520, 1010), (630, 230, 360, 1010)],
        [(90, 230, 900, 525), (90, 775, 440, 465), (550, 775, 440, 465)],
    ],
    3: [
        [(90, 230, 900, 1010)],
        [(90, 230, 520, 1010), (630, 230, 360, 1010)],
        [(90, 230, 900, 525), (90, 775, 440, 465), (550, 775, 440, 465)],
        [(90, 230, 480, 540), (590, 230, 400, 540), (90, 790, 440, 450), (550, 790, 440, 450)],
    ],
    4: [
        [(90, 230, 900, 1010)],
        [(90, 230, 520, 1010), (630, 230, 360, 1010)],
        [(90, 230, 900, 525), (90, 775, 440, 465), (550, 775, 440, 465)],
        [(90, 230, 480, 540), (590, 230, 400, 540), (90, 790, 440, 450), (550, 790, 440, 450)],
        [(90, 230, 440, 440), (550, 230, 440, 440), (90, 690, 440, 265), (550, 690, 440, 265), (90, 975, 900, 265)],
    ],
}


def _ons(cells: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    n = len(cells)
    return [float(c["on"]) if c.get("on") is not None else round((0.8 + (dur - 1.8) * i / max(1, n - 1)) * FPS) / FPS for i, c in enumerate(cells)]


def _ctr(rect: Tuple[float, float, float, float]) -> List[float]:
    return [rect[0] + rect[2] / 2, rect[1] + rect[3] / 2]


def _animate_rect(k: Board, box_layer: int, times: Sequence[float], rects: Sequence[Tuple[float, float, float, float]]) -> None:
    k.keys(box_layer, "transform/position", [(t, _ctr(r)) for t, r in zip(times, rects)], ease=75)
    k.keys(box_layer, "contents/group/contents/rect/size", [(t, [r[2], r[3]]) for t, r in zip(times, rects)], ease=75)


def build(k: Board, p: Dict[str, Any]) -> None:
    cells = p["cells"]
    n = len(cells)
    ons = _ons(cells, k.d)
    stages = STAGES[n]
    accent = k.b["accent"]

    k.bg("ink", line="#1E2A44")

    p_times = [0.0, 0.28] + [t for on in ons for t in (max(0.0, on - 0.22), on + 0.14)]
    p_rects: List[Tuple[float, float, float, float]] = [(0.0, 0.0, float(W), float(H)), stages[0][0]]
    for idx in range(1, n + 1):
        p_rects += [stages[idx - 1][0], stages[idx][0]]

    p_frame = k.box("Marco · Presentador", _ctr(stages[0][0]), (stages[0][0][2] + 6, stages[0][0][3] + 6), "#0B1120", radius=30, stroke=accent, width=4, shadow=True)
    p_matte = k.box("Máscara · Presentador", _ctr(stages[0][0]), (stages[0][0][2], stages[0][0][3]), WHITE, radius=28)
    room = k.room("VID · Presentador Bento")
    face_y = max(k.top + 260.0, min(k.chin - 220.0, k.top + (k.chin - k.top) * 0.44))
    k.set(room, "transform/anchor", [W / 2, face_y])
    k.ec.run("layer.setTrackMatte", layer=room, matte=p_matte, kind="alpha")

    r_pos, r_scale = [(0.0, [W / 2, face_y])], [(0.0, [100.0, 100.0])]
    for t, r in zip(p_times[1:], p_rects[1:]):
        cx, cy = _ctr(r)
        s = max(r[2] / W, (r[3] / 2 + 6) / face_y, (r[3] / 2 + 6) / (H - face_y), 0.56 if r[2] < 550 else 0.84)
        r_pos.append((t, [cx, cy]))
        r_scale.append((t, [s * 100, s * 100]))
    k.keys(room, "transform/position", r_pos, ease=75)
    k.keys(room, "transform/scale", r_scale, ease=75)
    _animate_rect(k, p_matte, p_times, p_rects)
    _animate_rect(k, p_frame, p_times, [(r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6) for r in p_rects])

    for i, cell in enumerate(cells):
        on = ons[i]
        arrive = on + 0.04
        c_times: List[float] = [arrive, arrive + 0.28]
        c_rects: List[Tuple[float, float, float, float]] = [stages[i + 1][i + 1], stages[i + 1][i + 1]]
        for st_idx in range(i + 2, n + 1):
            nxt_on = ons[st_idx - 1]
            c_times += [max(0.0, nxt_on - 0.22), nxt_on + 0.14]
            c_rects += [stages[st_idx - 1][i + 1], stages[st_idx][i + 1]]

        hot = i == 0
        box = k.box(f"Celda · {cell['title']}", _ctr(c_rects[0]), (c_rects[0][2], c_rects[0][3]), "#151F35", radius=28, stroke=accent if hot else "#2A3C61", width=4 if hot else 2, shadow=True)
        _animate_rect(k, box, c_times, c_rects)
        k.keys(box, "transform/scale", [(arrive, [84, 84]), (arrive + 0.26, [100, 100])], ease=75)
        k.show(box, arrive)

        min_w = min(r[2] for r in c_rects)
        min_h = min(r[3] for r in c_rects)
        inner_w = min_w - 56
        cx0, cy0 = _ctr(c_rects[0])
        has_val, has_txt = bool(cell.get("value")), bool(cell.get("text"))
        ty = cy0 - (72 if (has_val and has_txt) else (36 if (has_val or has_txt) else 0))
        vy = cy0 + (-10 if (has_val and has_txt) else 26)
        by = cy0 + (62 if has_val else 28)
        children: List[int] = [k.label(cell["title"], (cx0, ty), (inner_w, 48), 34, GREY if has_val else WHITE, lines=1, style="Bold", name=f"TXT · Título {i + 1}")]
        if has_val:
            children.append(k.label(cell["value"], (cx0, vy), (inner_w, 86), 72 if min_h >= 340 else 56, accent, lines=1, style="Black", name=f"TXT · Valor {i + 1}"))
        if has_txt:
            children.append(k.label(cell["text"], (cx0, by), (inner_w, 84), 34, WHITE, lines=2, style="Medium", name=f"TXT · Texto {i + 1}"))
        for child in children:
            k.show(child, arrive)
        content = k.null(f"Contenido · {cell['title']}", _ctr(c_rects[0]))
        k.carry(content, *children)
        k.keys(content, "transform/position", [(t, _ctr(r)) for t, r in zip(c_times, c_rects)], ease=75)
        k.keys(content, "transform/scale", [(arrive, [84, 84]), (arrive + 0.26, [100, 100])], ease=75)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["cells"], 6.0)
    return [(0.15, "entrada")] + [(t, "tarjeta") for t in ons[:4]]
