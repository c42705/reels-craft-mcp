"""Hero words (1-3 lines) revealed via glitch, character decode, typewriter, or split-flap board."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board, soft

ABOUT = "palabras grandes con efecto glitch, decodificado, máquina de escribir o panel de aeropuerto"
WHEN = "destaca una frase corta o concepto clave en 1 a 3 líneas con impacto tipográfico"
FIELDS = {
    "kind": ("glitch", "decode", "typewriter", "flap"),
    "lines[1-3]": {"text": "text:14", "on?": "time"},
    "tag?": "text:28",
}
SAMPLE = {
    "kind": "decode",
    "tag": "PROTOCOL // 04",
    "lines": [
        {"text": "SHIP SMALL", "on": 0.6},
        {"text": "MEASURE FAST", "on": 1.8},
        {"text": "SCALE IMPACT", "on": 3.0},
    ],
}


def _ons(lines: Sequence[Dict[str, Any]], dur: float) -> List[float]:
    span = max(0.8, dur - 1.6)
    return [r.get("on", round(0.5 + i * span / len(lines), 2)) for i, r in enumerate(lines)]


def _type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=99.0, value=100)
    k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=round(at * 30) / 30, value=0)
    k.ec.run("keys.set", layer=layer, path=path, time=99.0, newTime=round((at + dur) * 30) / 30, value=100)


def _decode_expr(text: str, t0: float, dur: float = 0.72) -> str:
    lit = json.dumps(text)
    return (
        f"var s={lit},t0={t0:.3f},d={dur:.3f},g='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#$%&*';"
        "var p=Math.max(0,Math.min(1,(time-t0)/d)),lk=Math.floor(p*s.length),st=Math.floor(time*24),o='';"
        "if(time<t0){'';}else{for(var i=0;i<s.length;i++){var c=s.charAt(i);"
        "if(c==' '){o+=' ';}else if(i<lk){o+=c;}else{"
        "o+=g.charAt(Math.floor(Math.abs(Math.sin((i+1)*19.7+st*7.3))*g.length)%g.length);}}o;}"
    )


def _flap_expr(ch: str, t0: float, dur: float = 0.48) -> str:
    if ch == " ":
        return "' '"
    return (
        f"var c={json.dumps(ch)},t0={t0:.3f},d={dur:.3f},g='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-';"
        "if(time<t0){' ';}else if(time>=t0+d){c;}else{"
        "var st=Math.floor((time-t0)*18);"
        "g.charAt(Math.floor(Math.abs(Math.sin(st*13.1+c.charCodeAt(0)))*g.length)%g.length);}"
    )


def build(k: Board, p: Dict[str, Any]) -> None:
    kind, lines, accent = p["kind"], p["lines"], k.b["accent"]
    ons = _ons(lines, k.d)
    ys = [735] if len(lines) == 1 else ([620, 850] if len(lines) == 2 else [535, 735, 935])
    fsize = 136 if len(lines) == 1 else (118 if len(lines) == 2 else 104)

    k.bg("#0A0E17" if kind != "flap" else "#101216", line="#141C2B" if kind in ("decode", "glitch") else None)
    for sx, sy, dx, dy in ((110, 380, 38, 38), (970, 380, -38, 38), (110, 1110, 38, -38), (970, 1110, -38, -38)):
        k.line("Marco · Esquina", [(sx, sy + dy), (sx, sy), (sx + dx, sy)], soft(accent, "#0A0E17", 0.35), 4, at=0.0, dur=0.25)
    if p.get("tag"):
        k.show(k.label(p["tag"].upper(), (540, 315), (820, 54), 38, accent, font=MONO, style="Bold"), 0.0)

    if kind == "flap":
        return _build_flap(k, lines, ons, ys, accent)

    for i, (row, y, on) in enumerate(zip(lines, ys, ons)):
        col = accent if i == len(lines) - 1 else WHITE
        if kind == "decode":
            txt = k.label(row["text"], (540, y), (880, 165), fsize, col, font=MONO, style="Black")
            k.expr(txt, "text/sourceText", _decode_expr(row["text"], on))
            k.show(txt, on)
            bar = k.box(f"Subrayado · {i + 1}", (540, y + 76), (820, 6), soft(col, "#0A0E17", 0.55), radius=3)
            k.grow(bar, on + 0.1, 0.5, axis="x")
        elif kind == "typewriter":
            k.label(f"{i + 1:02d}", (135, y), (60, 50), 34, soft(WHITE, "#0A0E17", 0.6), font=MONO, style="Bold")
            txt = k.label(row["text"], (565, y), (780, 165), fsize - 8, col, align="left", font=MONO, style="Bold")
            _type(k, txt, on, 0.62)
            uw = min(780, max(180, len(row["text"]) * int((fsize - 8) * 0.62)))
            cur = k.box(f"Cursor · {i + 1}", (175 + uw / 2, y + 72), (uw, 6), soft(col, "#0A0E17", 0.45), radius=2)
            k.grow(cur, on, 0.62, axis="x")
        else:
            _glitch_line(k, row["text"], y, fsize, col, on, i)


def _glitch_line(k: Board, text: str, y: float, size: int, col: str, on: float, idx: int) -> None:
    burst = [(on, 0), (on + 0.05, 38), (on + 0.1, -30), (on + 0.16, 22), (on + 0.24, -14), (on + 0.34, 0),
             (on + 0.9, 0), (on + 0.95, -28), (on + 1.02, 24), (on + 1.1, 0)]
    for ch_col, sign, name in (("#FF2A6D", -1, "R"), ("#05D9E8", 1, "C")):
        lyr = k.label(text, (540, y), (880, 165), size, ch_col, style="Black", name=f"Glitch {name} · {idx + 1}")
        k.ec.run("layer.setBlendMode", layers=[lyr], mode="Add")
        px, py = k.spot(lyr)[:2]
        k.keys(lyr, "transform/position", [(t, [px + dx * sign, py + (7 if dx else 0) * sign]) for t, dx in burst], ease=0)
        k.show(lyr, on, hide=on + 1.16)
    for part, rect, mult in (("Sup", [-540, -145, 1080, 103], 1), ("Inf", [-540, -42, 1080, 84], -1)):
        s_lyr = k.label(text, (540, y), (880, 165), size, col, style="Black", name=f"Glitch {part} · {idx + 1}")
        k.ec.run("layer.addMask", layer=s_lyr, shape="rect", rect=rect)
        px, py = k.spot(s_lyr)[:2]
        k.keys(s_lyr, "transform/position", [(t, [px + dx * mult, py]) for t, dx in burst], ease=0)
        k.show(s_lyr, on)
    slice_bar = k.box(f"Glitch Barra · {idx + 1}", (540, y - 6), (780, 14), "#05D9E8", radius=0)
    k.show(slice_bar, on + 0.03, hide=on + 0.28)


def _build_flap(k: Board, lines: Sequence[Dict[str, Any]], ons: List[float], ys: List[int], accent: str) -> None:
    cols = max(max(len(r["text"]) for r in lines), 8)
    step_x = min(68, int(880 / cols))
    tw, th = step_x - 5, 108
    k.box("Tablero · Marco", (540, 735), (cols * step_x + 48, len(lines) * 195 + 100), "#1A1E24", radius=18, shadow=True)
    for r, (row, y, on) in enumerate(zip(lines, ys, ons)):
        txt = row["text"].upper().center(cols)
        col = accent if r == len(lines) - 1 else WHITE
        for c, ch in enumerate(txt):
            cx = 540 + (c - (cols - 1) / 2) * step_x
            t0 = on + c * 0.028
            tile = k.box(f"Solapa · {r + 1}-{c + 1}", (cx, y), (tw, th), "#252B36", radius=6)
            if ch != " ":
                k.keys(tile, "transform/scale", [(t0 + s * 0.08, [100, 20 if s % 2 else 100]) for s in range(7)], ease=0)
                glyph = k.label(ch, (cx, y), (tw - 2, th - 6), int(tw * 1.15), col, font=MONO, style="Black", name=f"TXT · {r + 1}-{c + 1}")
                k.expr(glyph, "text/sourceText", _flap_expr(ch, t0))
        k.line(f"Divisor · {r + 1}", [(540 - cols * step_x / 2, y), (540 + cols * step_x / 2, y)], "#0B0D11", 2)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    ons = _ons(p["lines"], 6.0)
    snd = {"glitch": "falla_digital", "decode": "teclado", "typewriter": "teclado", "flap": "clic"}[p["kind"]]
    return [(t, snd) for t in ons[:5]]
