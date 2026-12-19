"""Dark code editor: file tab, line numbers, token-coloured lines typed in, highlight band and output."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from reels_craft_mcp.graphic_templates import text_width
from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board

ABOUT = "editor de código oscuro con pestaña, números de línea, colores de sintaxis y línea destacada"
WHEN = "explica código, un script o cómo una línea concreta produce un resultado"
FIELDS = {
    "file": "text:30",
    "lines[2-10]": "text:46",
    "highlight?": "number",
    "highlightOn?": "time",
    "output?": "text:80",
}
SAMPLE = {
    "file": "pipeline.py",
    "lines": [
        "def run_check(items):",
        "    ready = [x for x in items if x.ok]",
        "    if not ready:",
        '        return {"status": "empty"}',
        "    score = len(ready) * 100 / len(items)",
        '    return {"ok": True, "score": score}',
    ],
    "highlight": 5,
    "highlightOn": 3.4,
    "output": "✓ score: 100.0  (4/4 checks passed)",
}
KW = {"def", "return", "if", "else", "elif", "for", "in", "not", "and", "or", "import", "from", "as", "async", "await", "const", "let", "function", "class", "with", "try", "except", "True", "False", "None", "true", "false", "null"}
TOK_RE = re.compile(r'#.*|//.*|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|\b\d+(?:\.\d+)?\b|[A-Za-z_]\w*|\s+|[^\w\s]+')
DOTS = ("#EF4444", "#F59E0B", "#22C55E")


def verify(p: Dict[str, Any]) -> List[str]:
    hl = p.get("highlight")
    return [f"highlight: usa un número entre 1 y {len(p['lines'])}"] if hl is not None and not 1 <= hl <= len(p["lines"]) else []


def _type_on(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
    path = "text/animators/animator/selectors/rangeSelector/start"
    a, b = round(at * 30) / 30, round((at + dur) * 30) / 30
    if a >= 2.0:
        k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=b, value=100)
        k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=a, value=0)
    else:
        k.ec.run("keys.set", layer=layer, path=path, time=0.0, newTime=a, value=0)
        k.ec.run("keys.set", layer=layer, path=path, time=2.0, newTime=b, value=100)


def _tokens(line: str, accent: str) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    pos = 0
    for m in TOK_RE.finditer(line):
        tok = m.group(0)
        nxt = line[m.end():m.end() + 1]
        if tok.startswith(("#", "//")):
            col = "#6E7681"
        elif tok[0] in ("'", '"'):
            col = accent
        elif tok in KW:
            col = "#FF7B72"
        elif tok[0].isdigit():
            col = "#FFA657"
        elif tok[0].isalpha() or tok[0] == "_":
            col = "#79C0FF" if nxt == "(" else "#E6EDF3"
        else:
            col = "#8B949E"
        out.append((tok, col))
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], "#E6EDF3"))
    return out


def build(k: Board, p: Dict[str, Any]) -> None:
    lines, accent = p["lines"], k.b["accent"]
    n, has_out = len(lines), bool(p.get("output"))
    k.bg("#070B12", line="#131B29")
    k.pop(k.box("Ventana · Editor", (540, 735), (900, 980), "#0D1117", radius=24, stroke="#30363D", width=2, shadow=True), 0.0, big=103)
    k.show(k.box("Barra · Pestañas", (540, 286), (900, 82), "#161B22", radius=24), 0.05)
    k.show(k.box("Barra · Base", (540, 314), (900, 28), "#161B22", radius=0), 0.05)
    for i, c in enumerate(DOTS):
        k.pop(k.dot(f"Botón · {i + 1}", (136 + i * 30, 286), 18, c), 0.1 + i * 0.04)
    tab_w = min(560, max(220, text_width(p["file"], 30, MONO, "Bold") + 84))
    tx = 250 + tab_w / 2
    k.show(k.box("Pestaña · Archivo", (tx, 294), (tab_w, 64), "#0D1117", radius=14), 0.12)
    k.grow(k.box("Pestaña · Acento", (tx, 265), (tab_w - 12, 5), accent, radius=2), 0.18, 0.3)
    k.show(k.label(p["file"], (tx, 296), (tab_w - 36, 42), 34, WHITE, font=MONO, style="Bold", name="TXT · Pestaña"), 0.15)
    max_w = max(text_width(ln, 34, MONO, "Medium") for ln in lines)
    fs = max(24, min(34, int(34 * 750 / max(1.0, max_w))))
    lh = min(76, int((610 if has_out else 810) / n))
    y0 = 385 + (610 - n * lh) / 2 if has_out else 385 + (810 - n * lh) / 2
    type_span = min(3.0, max(1.6, n * 0.35))
    hl = int(p["highlight"]) - 1 if p.get("highlight") else None
    hl_on = p.get("highlightOn", round(0.4 + type_span + 0.3, 2))
    if hl is not None:
        hy = y0 + hl * lh
        band = k.box("Banda · Resaltado", (540, hy), (892, lh - 4), accent, radius=0)
        k.show(band, hl_on, value=16)
        k.grow(k.box("Marca · Resaltado", (96, hy), (8, lh - 4), accent, radius=0), hl_on, 0.25, axis="y")
    for i, line in enumerate(lines):
        y, on = y0 + i * lh, 0.25 + i * (type_span / n)
        dur = max(0.18, type_span / n * 0.85)
        k.show(k.label(str(i + 1), (138, y), (56, lh), fs, accent if i == hl else "#484F58", align="right", font=MONO, style="Medium", name=f"Núm · {i + 1}"), on)
        cx, c0, total = 196.0, 0, max(1, len(line))
        for tok, col in _tokens(line, accent):
            tw = text_width(tok, fs, MONO, "Medium")
            if tok.strip():
                lyr = k.ec.run("layer.newText", text=tok, name=f"L{i + 1} · {tok[:14]}", position=[cx, y + fs * 0.364], font=MONO, style="Medium", size=fs, leading=round(fs * 1.16, 1), fill=col, justify="left")["layer"]
                k.front(lyr)
                t_tok = on + dur * (c0 / total)
                _type_on(k, lyr, t_tok, max(2 / 30, dur * len(tok) / total))
            cx += tw
            c0 += len(tok)
    if has_out:
        out_on = min(k.d - 0.8, (hl_on + 0.55) if hl is not None else (0.5 + type_span))
        k.slide(k.box("Caja · Salida", (540, 1110), (848, 176), "#161B22", radius=16, stroke="#30363D", width=2), out_on, dy=30)
        k.pop(k.box("Etiqueta · Salida", (200, 1054), (130, 38), accent, radius=10), out_on + 0.1)
        k.show(k.label("OUTPUT", (200, 1054), (110, 34), 26, INK, font=MONO, style="Black"), out_on + 0.1)
        k.slide(k.label(p["output"], (540, 1126), (790, 96), 34, WHITE, align="left", font=MONO, style="Medium", lines=2, name="TXT · Salida"), out_on + 0.15, dy=20)


def cues(p: Dict[str, Any]) -> List[Any]:
    out = [(0.25, "teclado"), (1.2, "teclado")]
    if p.get("highlight"):
        out.append((p.get("highlightOn", 3.4), "aviso"))
    if p.get("output"):
        out.append((p.get("highlightOn", 3.4) + 0.55, "acierto"))
    return out[:6]
