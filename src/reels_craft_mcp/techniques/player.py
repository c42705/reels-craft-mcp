"""Media player simulation with progress bar, timecode, buffer spinner and quality drop."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import MONO, RED, WHITE, Board

ABOUT = "reproductor multimedia con barra de progreso, tiempo, spinner de carga y caída de calidad"
WHEN = "representa streaming, latencia, reproducción de vídeo o caídas de ancho de banda"
FIELDS = {
    "title": "text:45",
    "quality?": ("4K", "1080p", "720p", "480p", "360p"),
    "dropQuality?": ("1080p", "720p", "480p", "360p", "240p"),
    "bufferOn?": "time",
    "bufferOff?": "time",
    "text?": "text:40",
}
SAMPLE = {
    "title": "Product Keynote Stream",
    "quality": "4K",
    "dropQuality": "360p",
    "bufferOn": 1.7,
    "bufferOff": 4.2,
    "text": "Slow connection · reconnecting",
}


def verify(p: Dict[str, Any]) -> List[str]:
    on, off = p.get("bufferOn"), p.get("bufferOff")
    return ["bufferOff debe ser posterior a bufferOn"] if on is not None and off is not None and off <= on else []


def build(k: Board, p: Dict[str, Any]) -> None:
    accent = k.b["accent"]
    bon = p.get("bufferOn", 1.7)
    boff = p.get("bufferOff", max(bon + 1.5, k.d - 1.4))
    q_hi, q_lo = p.get("quality", "4K"), p.get("dropQuality", "480p")

    k.bg("#080C16", line="#10192E")
    k.box("Reproductor · cuerpo", (540, 745), (900, 760), "#111827", radius=26, stroke="#27354F", width=4, shadow=True)
    k.box("Pantalla · marco", (540, 645), (856, 486), "#090F1D", radius=16, stroke="#1F2B42", width=2)

    # Subtle animated cinema content inside viewport
    for i, (cx, col, sz) in enumerate(((370, "#1E3A5F", 220), (560, "#162A4A", 280), (720, "#213E63", 190))):
        orb = k.dot(f"Escena · luz {i + 1}", (cx, 640), sz, col)
        k.effect(orb, "Gaussian Blur", 1, blurriness=90)
        k.set(orb, "transform/opacity", 55)
        k.expr(orb, "transform/position", f"[{cx}+Math.sin(Math.min(time,{bon:.3f})+Math.max(0,time-{boff:.3f})+{i})*45, 640+Math.cos(Math.min(time,{bon:.3f})+{i})*22]")
    for j in range(9):
        bx = 300 + j * 60
        bar = k.box(f"Onda · barra {j + 1}", (bx, 645), (24, 90), "#2B4C7E", radius=12)
        k.set(bar, "transform/opacity", 55)
        k.expr(bar, "transform/scale", f"[100, 45+55*Math.abs(Math.sin((Math.min(time,{bon:.3f})+Math.max(0,time-{boff:.3f}))*3.2+{j * 0.6}))]")

    # Play watermark & dimmer
    dim = k.box("Pantalla · atenúa", (540, 645), (854, 484), "#04070D", radius=16)
    k.keys(dim, "transform/opacity", [(0.0, 0), (max(0.0, bon - 0.1), 0), (bon + 0.1, 72), (boff - 0.1, 72), (boff + 0.15, 0)], ease=0)

    # Buffer spinner + waiting text
    ring_bg = k.dot("Spinner · base", (540, 615), 112, "#000000", stroke="#293852", width=9)
    k.set(ring_bg, "contents/group/contents/fill/opacity", 0)
    k.show(ring_bg, bon, hide=boff)
    spin = k.line("Spinner · arco", k.arc((540, 615), 56, 0, 260, 18), accent, 9, smooth=True)
    k.show(spin, bon, hide=boff)
    spin_rig = k.null("Spinner · giro", (540, 615))
    k.carry(spin_rig, spin)
    k.expr(spin_rig, "transform/rotation", "time * 380")

    wait_txt = k.label(p.get("text") or "Buffering stream...", (540, 745), (760, 72), 36, WHITE, lines=2, style="Bold", name="TXT · Espera")
    k.show(wait_txt, bon, hide=boff)

    # Quality badge (drops on load, drops resolution/color on bufferOn)
    qb_hi = k.box("Calidad · alta", (880, 452), (124, 48), "#091221", radius=12, stroke=accent, width=2.5)
    qt_hi = k.label(q_hi, (880, 452), (110, 38), 32, accent, font=MONO, style="Black", name="TXT · Calidad alta")
    for l in (qb_hi, qt_hi):
        k.slide(l, 0.15, dy=-30, dur=0.25)
        k.keys(l, "transform/opacity", [(0.15, 100), (max(0.2, bon - 1 / 30), 100), (bon, 0)], ease=0)

    qb_lo = k.box("Calidad · baja", (880, 466), (124, 48), "#1E0B0E", radius=12, stroke=RED, width=2.5)
    qt_lo = k.label(q_lo, (880, 466), (110, 38), 32, "#FCA5A5", font=MONO, style="Black", name="TXT · Calidad baja")
    for l in (qb_lo, qt_lo):
        k.slide(l, bon, dy=-18, dur=0.22)

    # Title & controls bar
    k.slide(k.label(p["title"], (505, 945), (790, 72), 42, WHITE, align="left", lines=2, style="Bold", name="TXT · Título"), 0.08, dy=15)

    x0, x1, by = 135.0, 945.0, 1018.0
    bw = x1 - x0
    k.box("Barra · pista", ((x0 + x1) / 2, by), (bw, 10), "#24324A", radius=5)
    buf_bar = k.box("Barra · buffer", ((x0 + x1) / 2, by), (bw, 10), "#475569", radius=5)
    k.set(buf_bar, "transform/anchor", [-bw / 2, 0])
    k.set(buf_bar, "transform/position", [x0, by])
    k.keys(buf_bar, "transform/scale", [(0.0, [8, 100]), (bon, [48, 100]), (boff, [62, 100]), (k.d - 0.1, [96, 100])])

    fill = k.box("Barra · progreso", ((x0 + x1) / 2, by), (bw, 10), accent, radius=5)
    k.set(fill, "transform/anchor", [-bw / 2, 0])
    k.set(fill, "transform/position", [x0, by])
    play_t = max(0.5, k.d - (boff - bon))
    p_mid = round(100 * bon / play_t * 0.85, 1)
    k.keys(fill, "transform/scale", [(0.0, [0, 100]), (bon, [p_mid, 100]), (boff, [p_mid, 100]), (k.d - 0.1, [88, 100])], ease=0)

    thumb = k.dot("Cabezal", (x0, by), 24, WHITE, stroke=accent, width=4)
    k.keys(thumb, "transform/position", [(0.0, [x0, by]), (bon, [x0 + bw * p_mid / 100, by]), (boff, [x0 + bw * p_mid / 100, by]), (k.d - 0.1, [x0 + bw * 0.88, by])], ease=0)

    tc = k.label("00:00 / 02:45", (285, 1068), (300, 44), 34, "#CBD5E1", align="left", font=MONO, style="Bold", name="TXT · Tiempo")
    k.expr(tc, "text/sourceText", f'var s=Math.floor((time<{bon:.3f}?time:(time<{boff:.3f}?{bon:.3f}:time-({boff-bon:.3f})))*28);var m=Math.floor(s/60);var r=s%60;("0"+m).slice(-2)+":"+("0"+r).slice(-2)+" / 02:45"')

    st_play = k.label("▶ PLAYING", (825, 1068), (240, 42), 34, accent, align="right", font=MONO, style="Bold", name="TXT · Reproduciendo")
    k.keys(st_play, "transform/opacity", [(0.0, 100), (max(0.0, bon - 1 / 30), 100), (bon, 0), (max(bon + 0.05, boff - 1 / 30), 0), (boff, 100)], ease=0)
    st_buf = k.label("● BUFFERING", (825, 1068), (240, 42), 34, "#F59E0B", align="right", font=MONO, style="Bold", name="TXT · Cargando")
    k.show(st_buf, bon, hide=boff)
