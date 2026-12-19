"""Call to action: comment keyword box or cursor-pressed button with elastic bounce and confetti."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board

ABOUT = "llamada a la acción: caja de comentario o botón elástico pulsado con estallido de confeti"
WHEN = "cierra el vídeo invitando a comentar una palabra clave, seguir, guardar o abrir un enlace"
FIELDS = {
    "kind": ("comment", "follow", "link", "save"),
    "text": "text:50",
    "keyword?": "text:24",
    "on?": "time",
}
SAMPLE = {
    "kind": "comment",
    "text": "Comment below to get the full template",
    "keyword": "WORKFLOW",
    "on": 2.6,
}
CURSOR = [[0, 0], [0, 46], [12, 35], [21, 56], [31, 51], [22, 31], [38, 31]]
TAGS = {"comment": "COMMENT", "follow": "FOLLOW", "link": "LINK IN BIO", "save": "SAVE THIS"}
LABELS = {"follow": ("+ Follow", "Following ✓"), "link": ("Open Link ↗", "Link Ready ✓"), "save": ("Save Post", "Saved ✓")}
CONFETTI = ("#B2DD4C", "#4CC9F0", "#F4A261", "#FFD166", "#E5383B", "#FFFFFF")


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


def _confetti(k: Board, origin: tuple[float, float], at: float) -> None:
    rng = random.Random(42)
    ox, oy = origin
    for i in range(36):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(200, 490)
        dx, dy = math.cos(ang) * dist, math.sin(ang) * dist
        col = CONFETTI[i % len(CONFETTI)]
        sz = rng.uniform(14, 24)
        p = k.dot(f"Confeti · {i + 1}", origin, sz, col) if i % 3 == 0 else k.box(f"Confeti · {i + 1}", origin, (sz * 1.4, sz * 0.7), col, radius=4)
        k.keys(p, "transform/position", [(at, [ox, oy]), (at + 0.42, [ox + dx * 0.72, oy + dy * 0.55 - 50]), (at + 1.05, [ox + dx, oy + dy + 150])], ease=45)
        k.keys(p, "transform/rotation", [(at, rng.uniform(0, 90)), (at + 1.05, rng.uniform(-540, 540))], ease=30)
        k.keys(p, "transform/scale", [(at, [20, 20]), (at + 0.14, [115, 115]), (at + 0.9, [95, 95])])
        k.keys(p, "transform/opacity", [(at - 1 / 30, 0), (at, 100), (at + 0.8, 100), (at + 1.1, 0)], ease=0)


def build(k: Board, p: Dict[str, Any]) -> None:
    kind, accent = p["kind"], k.b["accent"]
    on = p.get("on", round(k.d * 0.48, 2))
    k.bg("#090D18", line="#141D30")
    glow = k.dot("Luz · Fondo", (540, 790), 180, accent)
    k.glow(glow, accent, 220)
    k.show(glow, 0.1, value=10)
    k.pop(k.box("Etiqueta · Tipo", (540, 290), (260, 50), "#161F33", radius=25, stroke=accent, width=2), 0.1)
    k.pop(k.label(TAGS[kind], (540, 290), (230, 40), 30, accent, font=MONO, style="Bold"), 0.1)
    k.slide(k.label(p["text"], (540, 470), (860, 260), 74, WHITE, style="Black", lines=3, name="TXT · CTA"), 0.15, dy=45)
    if kind == "comment":
        kw = p.get("keyword") or "READY"
        k.pop(k.box("Caja · Comentario", (540, 790), (860, 152), "#161F33", radius=36, stroke="#334155", width=3, shadow=True), 0.55)
        k.pop(k.dot("Icono · Usuario", (184, 790), 58, "#26334D"), 0.6)
        k.pop(k.label("@", (184, 788), (46, 46), 34, WHITE, style="Black"), 0.6)
        _type_on(k, k.label(kw, (494, 790), (500, 76), 48, accent, align="left", style="Black", name="TXT · Palabra"), 0.85, max(0.35, on - 1.05))
        rig = k.null("Botón · Enviar", (868, 790))
        b_idle = k.box("Enviar · Base", (868, 790), (132, 102), accent, radius=28)
        t_idle = k.label("→", (868, 790), (100, 70), 48, INK, style="Black")
        k.show(b_idle, 0.65)
        k.show(t_idle, 0.65)
        k.carry(rig, b_idle, t_idle)
        k.keys(rig, "transform/scale", [(0.65, [100, 100]), (on, [100, 100]), (on + 0.07, [78, 78]), (on + 0.18, [116, 116]), (on + 0.28, [96, 96]), (on + 0.38, [100, 100])])
        sent = k.box("Estado · Enviado", (540, 932), (320, 58), accent, radius=29)
        s_txt = k.label("Sent! ✓", (540, 932), (280, 44), 34, INK, style="Black", name="TXT · Enviado")
        k.pop(sent, on + 0.12)
        k.pop(s_txt, on + 0.12)
        burst_at = (868, 790)
    else:
        idle_lbl, done_lbl = LABELS[kind]
        btn_lbl = p.get("keyword") or idle_lbl
        rig = k.null("Botón · Acción", (540, 790))
        b0 = k.box("Botón · Base", (540, 790), (660, 168), accent, radius=84, shadow=True)
        t0 = k.label(btn_lbl, (540, 790), (580, 100), 54, INK, style="Black", name="TXT · Botón")
        b1 = k.box("Botón · Hecho", (540, 790), (660, 168), WHITE, radius=84, stroke=accent, width=6, shadow=True)
        t1 = k.label(done_lbl, (540, 790), (580, 100), 54, INK, style="Black", name="TXT · Hecho")
        k.show(b0, 0.55, hide=on + 0.08)
        k.show(t0, 0.55, hide=on + 0.08)
        k.show(b1, on + 0.08)
        k.show(t1, on + 0.08)
        k.carry(rig, b0, t0, b1, t1)
        k.keys(rig, "transform/scale", [(0.55, [30, 30]), (0.72, [108, 108]), (0.85, [100, 100]), (on, [100, 100]), (on + 0.07, [84, 84]), (on + 0.18, [114, 114]), (on + 0.28, [96, 96]), (on + 0.38, [100, 100])])
        cur = k.line("Cursor · Puntero", [[540 + x, 960 + y] for x, y in CURSOR], INK, 5, closed=True, fill=WHITE)
        k.shadow(cur, size=24, opacity=55, distance=8)
        k.show(cur, max(0.0, on - 0.7))
        k.keys(cur, "transform/position", [(max(0.0, on - 0.7), [880, 1140]), (on, [695, 818])])
        k.keys(cur, "transform/scale", [(on - 0.05, [175, 175]), (on + 0.07, [135, 135]), (on + 0.22, [175, 175])])
        burst_at = (540, 790)
    ring = k.line("Onda · Impacto", k.arc((540, 960), 60, 0, 360, 28), accent, 8, closed=True, smooth=True)
    k.set(ring, "transform/position", list(burst_at))
    k.keys(ring, "transform/scale", [(on + 0.05, [60, 60]), (on + 0.52, [340, 340])])
    k.show(ring, on + 0.05, hide=on + 0.52)
    _confetti(k, burst_at, on + 0.06)


def cues(p: Dict[str, Any]) -> List[Any]:
    on = p.get("on", 2.8)
    out = [(0.15, "entrada")]
    if p["kind"] == "comment":
        out.append((0.85, "teclado"))
    return out + [(on, "clic"), (on + 0.08, "brillo"), (on + 0.15, "acierto")]
