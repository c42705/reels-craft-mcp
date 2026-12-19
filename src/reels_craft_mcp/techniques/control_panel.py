"""Industrial control panel with flipping toggle switches, 7-segment display and red alarm strobe."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import RED, WHITE, Board

ABOUT = "panel industrial con interruptores basculantes, display de 7 segmentos y alarma"
WHEN = "muestra activar ajustes, controles de sistema o un estado de alerta industrial"
FIELDS = {
    "title?": "text:45",
    "switches[2-5]": {"label": "text:16", "on?": "time"},
    "display": "text:10",
    "alarm?": "text:24",
    "alarmOn?": "time",
}
SAMPLE = {
    "title": "Reactor Control",
    "switches": [
        {"label": "Cooling", "on": 0.7},
        {"label": "Turbine", "on": 1.6},
        {"label": "Grid Sync", "on": 2.5},
    ],
    "display": "98.4%",
    "alarm": "PRESSURE HIGH",
    "alarmOn": 4.2,
}
# 14-segment coordinates inside [0..1, 0..1.6]: a,b,c,d,e,f,g1,g2,h,j,k,l,m,n
SEGS = {
    "a": ((0.12, 0.04), (0.88, 0.04)), "b": ((0.94, 0.1), (0.94, 0.74)), "c": ((0.94, 0.86), (0.94, 1.5)),
    "d": ((0.12, 1.56), (0.88, 1.56)), "e": ((0.06, 0.86), (0.06, 1.5)), "f": ((0.06, 0.1), (0.06, 0.74)),
    "g1": ((0.14, 0.8), (0.46, 0.8)), "g2": ((0.54, 0.8), (0.86, 0.8)),
    "j": ((0.5, 0.12), (0.5, 0.72)), "m": ((0.5, 0.88), (0.5, 1.48)),
    "h": ((0.16, 0.14), (0.44, 0.7)), "k": ((0.84, 0.14), (0.56, 0.7)),
    "l": ((0.44, 0.9), (0.16, 1.46)), "n": ((0.56, 0.9), (0.84, 1.46)),
}
FONT14 = {
    "0": "abcdef", "1": "bc", "2": "abdeg1g2", "3": "abcdg1g2", "4": "bcfg1g2", "5": "acdfg1g2", "6": "acdefg1g2", "7": "abc", "8": "abcdefg1g2", "9": "abcdfg1g2",
    "A": "abcefg1g2", "B": "abcdg2jm", "C": "adef", "D": "abcdjm", "E": "adefg1", "F": "aefg1", "G": "acdefg2", "H": "bcefg1g2", "I": "adjm", "J": "bcde",
    "K": "efg1kn", "L": "def", "M": "bcefhk", "N": "bcefhn", "O": "abcdef", "P": "abefg1g2", "Q": "abcdefn", "R": "abefg1g2n", "S": "acdfg1g2",
    "T": "ajm", "U": "bcdef", "V": "efkl", "W": "bcefln", "X": "hkln", "Y": "hkm", "Z": "adkl", "-": "g1g2", "+": "g1g2jm", "%": "klfc", " ": "",
}


def _draw_7seg(k: Board, text: str, cx: float, cy: float, w: float, accent: str) -> None:
    s = min(56.0, (w - 40) / max(1, len(text)) * 0.72)
    step = s * 1.32
    x0 = cx - (len(text) - 1) * step / 2 - s * 0.5
    y0 = cy - s * 0.8
    bg_l = k.ec.run("layer.newShape", kind="none", name="Display · rejilla")["layer"]
    fg_l = k.ec.run("layer.newShape", kind="none", name="Display · segmentos")["layer"]
    for idx, ch in enumerate(text.upper()):
        ox = x0 + idx * step
        if ch in (".", ":"):
            for dy in ([1.54] if ch == "." else [0.55, 1.15]):
                k.show(k.dot(f"Punto {idx}", (ox + s * 0.5, y0 + s * dy), 9, accent), 0.2)
            continue
        lit = FONT14.get(ch, "")
        for name, (a, b) in SEGS.items():
            pts = [[ox + a[0] * s, y0 + a[1] * s], [ox + b[0] * s, y0 + b[1] * s]]
            k.ec.run("shape.newPath", layer=bg_l, vertices=pts, closed=False, fill=False, stroke="#132219", strokeWidth=7.5, space="comp")
            if name in lit:
                k.ec.run("shape.newPath", layer=fg_l, vertices=pts, closed=False, fill=False, stroke=accent, strokeWidth=7.5, space="comp")
    for l in (bg_l, fg_l):
        k.set(k.front(l), "contents/group/contents/stroke/cap", 1)
    k.glow(fg_l, accent, 22)
    k.show(fg_l, 0.2)


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, sw = k.b["accent"], p["switches"]
    n = len(sw)
    alarm_on = p.get("alarmOn", k.d - 1.6 if p.get("alarm") else None)

    k.bg("#0F141D")
    if p.get("title"):
        k.slide(k.label(p["title"], (540, 280), (860, 100), 62, WHITE, lines=2, style="Black"), 0.0, dy=-22, dur=0.35)
    k.box("Panel · chasis", (540, 785), (900, 870), "#1B2330", radius=28, stroke="#3A475C", width=6, shadow=True)
    k.box("Panel · interior", (540, 785), (860, 830), "#141B25", radius=20, stroke="#293447", width=2.5)
    for rx, ry in ((125, 385), (955, 385), (125, 1185), (955, 1185)):
        k.dot(f"Tornillo {rx}", (rx, ry), 16, "#4A586E", stroke="#0B0F17", width=3)

    k.box("Display · marco", (540, 480), (790, 165), "#060B0E", radius=16, stroke="#303D52", width=4)
    _draw_7seg(k, p["display"], 540, 480, 760, accent)

    xs = [540 + (i - (n - 1) / 2) * (760 / n) for i in range(n)]
    bw = min(210.0, 700.0 / n)
    for i, (item, x) in enumerate(zip(sw, xs)):
        on = item.get("on", 0.6 + i * 0.65)
        k.box(f"Bahía · {item['label']}", (x, 765), (bw, 320), "#192231", radius=16, stroke="#2D394D", width=2.5)
        k.dot(f"LED · base {i}", (x, 650), 28, "#29181B", stroke="#0B0F17", width=3)
        led = k.dot(f"LED · activo {i}", (x, 650), 28, accent, stroke="#FFFFFF", width=2)
        k.glow(led, accent, 24)
        k.show(led, on)

        k.box(f"Ranura · {i}", (x, 760), (28, 120), "#090D14", radius=14, stroke="#2B3648", width=2)
        k.dot(f"Base · palanca {i}", (x, 760), 42, "#39465C", stroke="#0D121A", width=3)
        knob = k.box(f"Palanca · {item['label']}", (x, 792), (48, 56), "#E2E8F0", radius=14, stroke="#0F172A", width=3, shadow=True)
        k.keys(knob, "transform/position", [(0.0, [x, 794]), (max(0.0, on - 0.05), [x, 794]), (on + 0.12, [x, 722]), (on + 0.2, [x, 728])])
        k.slide(k.label(item["label"], (x, 882), (bw - 12, 68), 34, WHITE, lines=2, style="Bold", name=f"TXT · {item['label']}"), 0.1 + i * 0.06, dy=15)

    bar_col = "#1D2838"
    k.box("Alarma · base", (540, 1085), (790, 118), bar_col, radius=18, stroke="#324157", width=3)
    if alarm_on is not None:
        strobe = k.box("Alarma · estrobo", (540, 1085), (790, 118), RED, radius=18, stroke="#FCA5A5", width=4)
        k.glow(strobe, RED, 55)
        k.expr(strobe, "transform/opacity", f"time < {alarm_on:.3f} ? 0 : 45 + 55 * Math.abs(Math.sin((time - {alarm_on:.3f}) * 10))")
        al_txt = k.label(p.get("alarm") or "ALARM TRIGGERED", (540, 1085), (740, 80), 48, WHITE, style="Black", name="TXT · Alarma")
        k.show(al_txt, alarm_on)
    else:
        k.label("SYSTEM NOMINAL", (540, 1085), (740, 70), 42, accent, style="Black", name="TXT · Estado")
