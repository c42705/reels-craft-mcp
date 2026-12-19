"""One UI component morphing smoothly through button, notification, card and toggle states."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board, _rgb, readable

ABOUT = "una misma tarjeta UI se transforma sin cortes entre botón, aviso, tarjeta y switch"
WHEN = "muestra cómo cambia el estado o el formato de un elemento de interfaz"
FIELDS = {
    "states[2-4]": {
        "kind": ("button", "notification", "card", "toggle"),
        "text": "text:40",
        "detail?": "text:90",
        "on?": "time",
    }
}
SAMPLE = {
    "states": [
        {"kind": "button", "text": "Connect workspace", "on": 0.25},
        {"kind": "notification", "text": "Sync complete", "detail": "148 files indexed in 1.2s", "on": 1.9},
        {"kind": "card", "text": "Automation active", "detail": "Every new lead now routes to your sales channel automatically.", "on": 3.4},
        {"kind": "toggle", "text": "Auto-publish", "detail": "Live", "on": 4.9},
    ]
}
SPECS: Dict[str, Tuple[List[float], List[float], float, str]] = {
    "button": ([640, 152], [540, 740], 76, "#B2DD4C"),
    "notification": ([860, 224], [540, 490], 32, "#1E293B"),
    "card": ([840, 500], [540, 690], 36, "#F8FAFC"),
    "toggle": ([620, 162], [540, 900], 81, "#B2DD4C"),
}


def _fade_out(k: Board, layer: int, t: float) -> None:
    k.keys(layer, "transform/opacity", [(t, 100), (t + 0.16, 0)], ease=0)


def _content(k: Board, st: Dict[str, Any], on: float, hide: float | None, accent: str) -> None:
    kind = st["kind"]
    size, pos, _, col = SPECS[kind]
    fg = readable(col)
    sub_col = "#CBD5E1" if fg == WHITE else "#475569"
    layers: List[int] = []
    if kind == "button":
        layers.append(k.label(st["text"], pos, (size[0] - 80, 110), 44, fg, style="Black", lines=2))
        if st.get("detail"):
            layers.append(k.label(st["detail"], (pos[0], pos[1] + 126), (760, 80), 34, "#CBD5E1", style="Medium", lines=2))
    elif kind == "notification":
        layers.append(k.dot("Aviso · Punto", (pos[0] - size[0] / 2 + 58, pos[1] - (28 if st.get("detail") else 0)), 28, accent))
        ty = pos[1] - (32 if st.get("detail") else 0)
        layers.append(k.label(st["text"], (pos[0] + 36, ty), (size[0] - 170, 62), 40, fg, align="left", style="Bold"))
        if st.get("detail"):
            layers.append(k.label(st["detail"], (pos[0] + 36, pos[1] + 38), (size[0] - 170, 86), 34, sub_col, align="left", lines=2, style="Regular"))
    elif kind == "card":
        layers.append(k.box("Tarjeta · Banda", (pos[0], pos[1] - size[1] / 2 + 16), (size[0] - 72, 12), accent, radius=6))
        layers.append(k.box("Tarjeta · Chip", (pos[0] - size[0] / 2 + 135, pos[1] - 145), (170, 44), INK, radius=22))
        layers.append(k.label("FEATURE", (pos[0] - size[0] / 2 + 135, pos[1] - 145), (150, 38), 34, accent, style="Bold", font=MONO))
        ty = pos[1] - (40 if st.get("detail") else 0)
        layers.append(k.label(st["text"], (pos[0], ty), (size[0] - 100, 120), 54, fg, align="left", style="Black", lines=2))
        if st.get("detail"):
            layers.append(k.label(st["detail"], (pos[0], pos[1] + 108), (size[0] - 100, 150), 36, sub_col, align="left", lines=3, style="Regular"))
    else:
        thumb = k.dot("Switch · Pulgar", (pos[0] + size[0] / 2 - 78, pos[1]), 114, WHITE)
        k.shadow(thumb, size=20, opacity=35, distance=6)
        layers.append(thumb)
        layers.append(k.label(st["text"], (pos[0] - 58, pos[1]), (size[0] - 190, 96), 40, fg, align="left", style="Black", lines=2))
        if st.get("detail"):
            layers.append(k.label(st["detail"], (pos[0], pos[1] + 116), (600, 50), 34, WHITE, style="Bold"))
    for layer in layers:
        k.pop(layer, on, big=105, dur=0.26)
        if hide is not None:
            _fade_out(k, layer, hide)


def build(k: Board, p: Dict[str, Any]) -> None:
    states, accent = p["states"], k.b["accent"]
    n = len(states)
    ons = [st.get("on", round(0.3 + i * (k.d - 1.4) / max(1, n - 1), 2)) for i, st in enumerate(states)]
    k.bg("ink", line="#1E2A44")
    s0, p0, r0, c0 = SPECS[states[0]["kind"]]
    card = k.box("UI · Morfosis", p0, s0, c0, radius=r0, stroke="#334155", width=3, shadow=True)
    k.pop(card, ons[0], big=106, dur=0.28)
    size_f, pos_f, rnd_f, col_f = [], [], [], []
    for i, t in enumerate(ons):
        sz, ps, rd, cl = SPECS[states[i]["kind"]]
        if i == 0:
            size_f.append((t, sz)); pos_f.append((t, ps)); rnd_f.append((t, rd)); col_f.append((t, _rgb(cl)))
        else:
            psz, pps, prd, pcl = SPECS[states[i - 1]["kind"]]
            size_f += [(t, psz), (t + 0.52, sz)]
            pos_f += [(t, pps), (t + 0.52, ps)]
            rnd_f += [(t, prd), (t + 0.52, rd)]
            col_f += [(t, _rgb(pcl)), (t + 0.52, _rgb(cl))]
    k.keys(card, "contents/group/contents/rect/size", size_f)
    k.keys(card, "transform/position", pos_f)
    k.keys(card, "contents/group/contents/rect/roundness", rnd_f)
    k.keys(card, "contents/group/contents/fill/color", col_f)
    for i, (st, on) in enumerate(zip(states, ons)):
        nxt = ons[i + 1] if i + 1 < n else None
        _content(k, st, on if i == 0 else on + 0.28, nxt, accent)
        tag = k.label(f"0{i + 1} · {st['kind'].upper()}", (540, 1135), (400, 48), 34, accent, font=MONO, style="Bold")
        k.show(tag, on, hide=nxt)
    gap = 46
    x0 = 540 - (n - 1) * gap / 2
    for i, on in enumerate(ons):
        k.dot(f"Paso · {i + 1}", (x0 + i * gap, 1190), 16, "#334155")
        dot = k.dot(f"Paso · activo {i + 1}", (x0 + i * gap, 1190), 18, accent)
        k.pop(dot, on)


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = [st.get("on", 0.3 + i * 1.4) for i, st in enumerate(p["states"])]
    return [(ons[0], "entrada")] + [(t, "barrido") for t in ons[1:]]
