"""Clean browser window: typed address bar, hero with CTA button pressed by cursor, and cards."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board

ABOUT = "ventana de navegador limpia con barra de dirección, titular, botón pulsado y tarjetas"
WHEN = "muestra una web, una landing page o el flujo de un producto en navegador"
FIELDS = {
    "url": "text:45",
    "headline": "text:60",
    "subtitle?": "text:90",
    "button": "text:24",
    "result?": "text:24",
    "buttonOn?": "time",
    "cards[2-4]": {"title": "text:28", "text?": "text:60", "on?": "time"},
}
SAMPLE = {
    "url": "studioflow.app/launch",
    "headline": "Ship faster without the clutter",
    "subtitle": "Turn rough notes into a live workspace in seconds.",
    "button": "Start free trial",
    "result": "Workspace ready ✓",
    "buttonOn": 4.2,
    "cards": [
        {"title": "Auto layout", "text": "Clean blocks arranged in one click", "on": 1.6},
        {"title": "Live sync", "text": "Every teammate sees changes now", "on": 2.4},
        {"title": "One link", "text": "Share the final page anywhere", "on": 3.2},
    ],
}
CURSOR = [[0, 0], [0, 46], [12, 35], [21, 56], [31, 51], [22, 31], [38, 31]]
DOTS = ("#EF4444", "#F59E0B", "#22C55E")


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


def _card_layout(n: int) -> List[Sequence[float]]:
    if n <= 3:
        w, gap = (395, 26) if n == 2 else (264, 18)
        x0 = 540 - (n * w + (n - 1) * gap) / 2 + w / 2
        return [(x0 + i * (w + gap), 972, w, 360) for i in range(n)]
    return [(330 + (i % 2) * 420, 882 + (i // 2) * 218, 396, 198) for i in range(n)]


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, cards = k.b["accent"], p["cards"]
    ons = [c.get("on", round(1.4 + i * 0.75, 2)) for i, c in enumerate(cards)]
    btn_on = p.get("buttonOn", min(k.d - 0.8, max(ons) + 0.9))
    k.bg("#0F172A", line="#1E293B")
    win_rig = k.null("Ventana · Grupo", (540, 735))
    win = k.box("Ventana · Navegador", (540, 735), (900, 980), "#F8FAFC", radius=28, shadow=True)
    chrome_top = k.box("Barra · Navegador", (540, 288), (900, 86), "#E2E8F0", radius=28)
    chrome_bot = k.box("Barra · Base", (540, 317), (900, 28), "#E2E8F0", radius=0)
    div = k.line("Divisor · Barra", [(90, 331), (990, 331)], "#CBD5E1", 2)
    url_bg = k.box("Barra · URL", (594, 288), (736, 50), WHITE, radius=25, stroke="#CBD5E1", width=2)
    lock = k.dot("Icono · Seguro", (254, 288), 14, "#22C55E")
    dots = [k.dot(f"Botón · Ventana {i + 1}", (136 + i * 30, 288), 18, col) for i, col in enumerate(DOTS)]
    k.carry(win_rig, win, chrome_top, chrome_bot, div, url_bg, lock, *dots)
    k.pop(win_rig, 0.0, big=104, dur=0.28)
    _type_on(k, k.label(p["url"], (610, 288), (680, 42), 34, "#334155", align="left", style="Medium", font=MONO, name="TXT · URL"), 0.25, 0.85)
    has_sub = bool(p.get("subtitle"))
    k.slide(k.label(p["headline"], (540, 438 if has_sub else 468), (820, 145), 62, INK, style="Black", lines=2, name="TXT · Titular"), 0.7, dy=36)
    if has_sub:
        k.slide(k.label(p["subtitle"], (540, 556), (800, 92), 36, "#475569", style="Medium", lines=2, name="TXT · Subtítulo"), 0.9, dy=24)
    by = 668 if has_sub else 610
    btn_rig = k.null("Botón · CTA", (540, by))
    b_idle = k.box("Botón · Base", (540, by), (440, 84), INK, radius=22, shadow=True)
    t_idle = k.label(p["button"], (540, by), (400, 60), 38, WHITE, style="Bold", name="TXT · Botón")
    b_done = k.box("Botón · Listo", (540, by), (440, 84), accent, radius=22, shadow=True)
    t_done = k.label(p.get("result") or f"{p['button']} ✓", (540, by), (400, 60), 38, INK, style="Black", name="TXT · Resultado")
    k.show(b_idle, 1.1, hide=btn_on + 0.08)
    k.show(t_idle, 1.1, hide=btn_on + 0.08)
    k.show(b_done, btn_on + 0.08)
    k.show(t_done, btn_on + 0.08)
    k.carry(btn_rig, b_idle, t_idle, b_done, t_done)
    k.keys(btn_rig, "transform/scale", [(1.1, [100, 100]), (btn_on, [100, 100]), (btn_on + 0.08, [91, 91]), (btn_on + 0.2, [105, 105]), (btn_on + 0.32, [100, 100])])
    for (cx, cy, cw, ch), card, on in zip(_card_layout(len(cards)), cards, ons):
        grp = k.null(f"Tarjeta · {card['title'][:15]}", (cx, cy))
        bg = k.box("Caja · Tarjeta", (cx, cy), (cw, ch), WHITE, radius=20, stroke="#E2E8F0", width=2, shadow=True)
        bar = k.box("Acento · Tarjeta", (cx, cy - ch / 2 + 12), (cw - 36, 10), accent, radius=5)
        has_txt = bool(card.get("text"))
        title = k.label(card["title"], (cx, cy - (ch * 0.20 if has_txt else 0)), (cw - 36, 80), 38, INK, style="Bold", lines=2)
        kids = [bg, bar, title]
        if has_txt:
            kids.append(k.label(card["text"], (cx, cy + ch * 0.16), (cw - 36, ch * 0.56), 34, "#475569", style="Regular", lines=4))
        for kid in kids:
            k.show(kid, on)
        k.carry(grp, *kids)
        k.pop(grp, on, big=106, dur=0.3)
    ring = k.line("Onda · Clic", k.arc((540, 960), 32, 0, 360, 24), accent, 6, closed=True, smooth=True)
    k.set(ring, "transform/position", [540, by])
    k.keys(ring, "transform/scale", [(btn_on + 0.06, [50, 50]), (btn_on + 0.5, [280, 280])])
    k.show(ring, btn_on + 0.06, hide=btn_on + 0.5)
    cur = k.line("Cursor · Puntero", [[540 + x, 960 + y] for x, y in CURSOR], INK, 4, closed=True, fill=WHITE)
    k.shadow(cur, size=20, opacity=50, distance=6)
    k.show(cur, max(0.0, btn_on - 0.6))
    k.keys(cur, "transform/position", [(max(0.0, btn_on - 0.6), [840, 1100]), (btn_on, [695, by + 18])])
    k.keys(cur, "transform/scale", [(btn_on - 0.05, [155, 155]), (btn_on + 0.07, [120, 120]), (btn_on + 0.22, [155, 155])])


def cues(p: Dict[str, Any]) -> List[Any]:
    ons = [c.get("on", 1.4 + i * 0.75) for i, c in enumerate(p["cards"])]
    btn_on = p.get("buttonOn", max(ons) + 0.9)
    return ([(0.2, "teclado")] + [(t, "tarjeta") for t in ons[:3]] + [(btn_on, "clic"), (btn_on + 0.1, "acierto")])[:6]
