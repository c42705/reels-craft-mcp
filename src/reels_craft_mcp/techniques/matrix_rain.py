"""Digital Matrix rain: 14 looping vertical character columns, CRT scanlines, and central decoded reveal."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import H, MONO, W, WHITE, Board

ABOUT = "lluvia digital de caracteres verdes sobre negro con mensaje revelado y líneas CRT"
WHEN = "ambienta código, algoritmos, datos o revelaciones con estética Matrix"
FIELDS = {
    "text?": "text:24",
    "on?": "time",
}
SAMPLE = {
    "text": "THE SYSTEM IS LIVE",
    "on": 2.0,
}
GLYPHS = "01XZ94K7M2Q8V5R3N6P01@#%&*+="


def _col_text(seed: int, rows: int = 30) -> str:
    return "\n".join(GLYPHS[(seed * 7 + r * 11 + (r * r) % 13) % len(GLYPHS)] for r in range(rows))


def _decode_expr(text: str, t0: float, dur: float = 0.75) -> str:
    lit = json.dumps(text)
    return (
        f"var s={lit},t0={t0:.3f},d={dur:.3f},g='01XZ94K7M2Q8#$%&*';"
        "var p=Math.max(0,Math.min(1,(time-t0)/d)),lk=Math.floor(p*s.length),st=Math.floor(time*24),o='';"
        "if(time<t0){'';}else{for(var i=0;i<s.length;i++){var c=s.charAt(i);"
        "if(c==' '||c=='\\n'){o+=c;}else if(i<lk){o+=c;}else{"
        "o+=g.charAt(Math.floor(Math.abs(Math.sin((i+1)*19.3+st*7.1))*g.length)%g.length);}}o;}"
    )


def build(k: Board, p: Dict[str, Any]) -> None:
    accent = k.b["accent"]
    k.bg("black")

    cols = 14
    for i in range(cols):
        tier = i % 3
        fs = (32, 38, 44)[tier]
        col = ("#165B2E", "#28C75A", accent)[tier]
        op = (42, 72, 95)[tier]
        speed = (210, 310, 410)[tier] + (i % 5) * 28
        x = 46 + i * (W - 92) / (cols - 1) + ((i % 2) * 10 - 5)
        phase = (i * 470) % 2800
        lyr = k.front(
            k.ec.run(
                "layer.newText",
                text=_col_text(i + 3, 28),
                name=f"Lluvia · Columna {i + 1}",
                position=[x, 0],
                font=MONO,
                style="Bold",
                size=fs,
                leading=round(fs * 1.08, 1),
                fill=col,
                justify="center",
            )["layer"]
        )
        k.set(lyr, "transform/opacity", op)
        if tier == 2:
            k.glow(lyr, "#34D399", 18)
        k.expr(lyr, "transform/position", f"[{x:.1f}, ((({phase}+time*{speed})%3100)-650)]")

    if p.get("text"):
        from reels_craft_mcp.graphic_templates import fit_text

        on = p.get("on", max(0.8, k.d * 0.35))
        msg = p["text"].upper()
        wrapped, _, _, _ = fit_text(msg, 800, 220, 86, family=MONO, style="Black", min_size=20, max_lines=2)
        panel = k.box("Mensaje · Fondo", (540, 735), (880, 280), "#020804", radius=18, stroke=accent, width=4)
        k.keys(panel, "transform/scale", [(on, [20, 100]), (on + 0.25, [100, 100])])
        k.show(panel, on, value=94)
        txt = k.label(msg, (540, 735), (800, 220), 86, WHITE, font=MONO, style="Black", lines=2)
        k.glow(txt, accent, 34)
        k.expr(txt, "text/sourceText", _decode_expr(wrapped, on + 0.08))
        k.show(txt, on + 0.08)

    crt = k.solid("CRT · Líneas", "#000000")
    k.set(crt, "transform/opacity", 44)
    k.effect(crt, "Venetian Blinds", 1, completion=62.0, direction=90.0, width=10.0, feather=1.5)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    out = [(0.1, "encender")]
    if p.get("text"):
        on = p.get("on", 2.0)
        out += [(on, "falla_digital"), (on + 0.7, "acierto")]
    return out
