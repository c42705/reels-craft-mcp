"""Dark terminal: commands typed with human rhythm, blinking cursor, coloured outputs, auto-scroll."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.graphic_templates import text_width
from reels_craft_mcp.techniques.kit import GREEN, MONO, RED, WHITE, Board

ABOUT = "terminal oscura con comandos escritos a ritmo humano, cursor parpadeante, salidas en color y scroll"
WHEN = "muestra comandos en consola, instalaciones, pruebas o logs de terminal"
FIELDS = {
    "title?": "text:36",
    "commands[1-4]": {"input": "text:46", "output[0-4]?": "text:52", "on?": "time"},
}
SAMPLE = {
    "title": "zsh — deploy",
    "commands": [
        {"input": "npm run check", "output": ["✓ 18 tests passed", "✓ bundle 42 KB"], "on": 0.3},
        {"input": "ship --env staging", "output": ["✗ missing API_KEY"], "on": 2.1},
        {"input": "ship --env staging --key $KEY", "output": ["✓ uploaded 4 files", "✓ live at /v2"], "on": 3.8},
    ],
}
DOTS = ("#EF4444", "#F59E0B", "#22C55E")
RHYTHM = ((0.0, 0), (0.18, 28), (0.34, 34), (0.58, 72), (0.74, 78), (1.0, 100))


def _human_type(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    a, b = round(at * 30) / 30, round((at + dur) * 30) / 30
    if a >= 2.0:
        k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=b, value=100)
        k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=a, value=0)
    else:
        k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=a, value=0)
        k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=b, value=100)
    k.keys(layer, path, [(at + dur * f, v) for f, v in RHYTHM], ease=0)


def _out_color(line: str) -> str:
    if "✓" in line:
        return GREEN
    if "✗" in line:
        return RED
    return "#CBD5E1"


def build(k: Board, p: Dict[str, Any]) -> None:
    cmds, accent = p["commands"], k.b["accent"]
    n = len(cmds)
    ons = [c.get("on", round(0.3 + i * (k.d - 1.3) / max(1, n), 2)) for i, c in enumerate(cmds)]
    all_txt = [f"$ {c['input']}" for c in cmds] + [o for c in cmds for o in (c.get("output") or ())]
    max_w = max(text_width(t, 34, MONO, "Medium") for t in all_txt)
    fs = max(24, min(34, int(34 * 800 / max(1.0, max_w))))
    lh = 64
    k.bg("#070B10", line="#131B29")
    k.pop(k.box("Ventana · Terminal", (540, 735), (900, 980), "#0B0F17", radius=24, stroke="#263042", width=2, shadow=True), 0.0, big=103)
    scroll_rig = k.null("Terminal · Scroll", (540, 735))
    rows: List[Tuple[int, float, float]] = []
    cur_pos: List[Tuple[float, List[float]]] = []
    scroll_keys: List[Tuple[float, List[float]]] = [(0.0, [540, 735])]
    y, scroll, bottom, x_left = 392.0, 0.0, 1170.0, 134.0
    p_w = text_width("$ ", fs, MONO, "Bold")
    for idx, (cmd, on) in enumerate(zip(cmds, ons)):
        nxt = ons[idx + 1] if idx + 1 < n else k.d - 0.1
        outs = cmd.get("output") or []
        type_dur = min(0.85, max(0.35, (nxt - on) * (0.45 if outs else 0.75)))
        if y + scroll > bottom:
            t_sc = max(0.0, on - 0.14)
            scroll_keys.append((max(0.0, t_sc - 0.16), [540, 735 + scroll]))
            scroll -= (y + scroll - bottom)
            scroll_keys.append((t_sc, [540, 735 + scroll]))
        p_lyr = k.ec.run("layer.newText", text="$", name=f"Prompt · {idx + 1}", position=[x_left, y + fs * 0.364], font=MONO, style="Bold", size=fs, leading=fs * 1.16, fill=accent, justify="left")["layer"]
        k.front(p_lyr)
        k.show(p_lyr, on)
        c_lyr = k.ec.run("layer.newText", text=cmd["input"], name=f"Cmd · {idx + 1}", position=[x_left + p_w, y + fs * 0.364], font=MONO, style="Medium", size=fs, leading=fs * 1.16, fill=WHITE, justify="left")["layer"]
        k.front(c_lyr)
        _human_type(k, c_lyr, on, type_dur)
        rows += [(p_lyr, on, y), (c_lyr, on, y)]
        tw = text_width(cmd["input"], fs, MONO, "Medium")
        if cur_pos:
            cur_pos.append((max(cur_pos[-1][0] + 1 / 30, on - 1 / 30), cur_pos[-1][1]))
        for f, pct in RHYTHM:
            cur_pos.append((on + type_dur * f, [x_left + p_w + tw * pct / 100 + 10, y]))
        y += lh
        out_t0 = on + type_dur + 0.16
        step = min(0.24, max(0.12, (nxt - out_t0 - 0.12) / max(1, len(outs))))
        for j, out in enumerate(outs):
            ot = out_t0 + j * step
            if y + scroll > bottom:
                scroll_keys.append((max(0.0, ot - 0.14), [540, 735 + scroll]))
                scroll -= (y + scroll - bottom)
                scroll_keys.append((ot, [540, 735 + scroll]))
            o_lyr = k.ec.run("layer.newText", text=out, name=f"Salida · {idx + 1}.{j + 1}", position=[x_left, y + fs * 0.364], font=MONO, style="Medium", size=fs, leading=fs * 1.16, fill=_out_color(out), justify="left")["layer"]
            k.front(o_lyr)
            k.slide(o_lyr, ot, dy=16, dur=0.14)
            rows.append((o_lyr, ot, y))
            y += lh
        y += 14
    cursor = k.box("Cursor · Terminal", [x_left + p_w + 10, 392.0], (16, fs + 6), accent, radius=3)
    k.keys(cursor, "transform/position", cur_pos, ease=0)
    k.expr(cursor, "transform/opacity", f"time < {ons[0]:.2f} ? 0 : (Math.floor(time * 2.6) % 2 ? 100 : 15)")
    for lyr, shown_at, ly in rows:
        for st, sp in scroll_keys:
            if ly + (sp[1] - 735) < 342:
                k.keys(lyr, "transform/opacity", [(max(shown_at, st - 0.03), 100), (max(shown_at + 0.03, st), 0)], ease=0)
                break
    k.carry(scroll_rig, *[r[0] for r in rows], cursor)
    k.keys(scroll_rig, "transform/position", scroll_keys, ease=65)
    k.show(k.box("Barra · Terminal", (540, 286), (900, 82), "#161D29", radius=24), 0.0)
    k.show(k.box("Barra · Base", (540, 314), (900, 28), "#161D29", radius=0), 0.0)
    for i, c in enumerate(DOTS):
        k.pop(k.dot(f"Botón · {i + 1}", (136 + i * 30, 286), 18, c), 0.08 + i * 0.04)
    k.show(k.label(p.get("title") or "terminal — zsh", (540, 286), (540, 40), 30, "#94A3B8", font=MONO, style="Bold", name="TXT · Título"), 0.08)


def cues(p: Dict[str, Any]) -> List[Any]:
    cmds = p["commands"]
    ons = [c.get("on", 0.3 + i * 1.3) for i, c in enumerate(cmds)]
    out: List[Any] = []
    for c, t in zip(cmds, ons):
        out.append((t, "teclado"))
        outs = c.get("output") or []
        if any("✗" in o for o in outs):
            out.append((t + 0.7, "error"))
        elif any("✓" in o for o in outs):
            out.append((t + 0.7, "acierto"))
    return out[:6]
