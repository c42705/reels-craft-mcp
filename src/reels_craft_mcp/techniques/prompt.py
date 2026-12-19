"""AI assistant: typed prompt, send press, steps with spinner turning to tick, word-by-word answer."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import INK, MONO, WHITE, Board

ABOUT = "asistente IA: barra de prompt que se escribe, envío, pasos con spinner a check y respuesta"
WHEN = "muestra cómo una IA procesa una petición por pasos y entrega la respuesta final"
FIELDS = {
    "prompt": "text:70",
    "sendOn?": "time",
    "steps[1-4]": {"text": "text:46", "on?": "time"},
    "answer": "text:140",
    "answerOn?": "time",
}
SAMPLE = {
    "prompt": "Summarize Q3 churn drivers and draft next steps",
    "sendOn": 1.1,
    "steps": [
        {"text": "Scanning 1,420 support tickets", "on": 1.5},
        {"text": "Grouping top 3 friction themes", "on": 2.3},
        {"text": "Writing action plan for product", "on": 3.1},
    ],
    "answer": "Onboarding drop-offs fell 38% after adding live setup tips. Next: automate day-2 check-ins.",
    "answerOn": 4.0,
}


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


def _word_reveal(k: Board, layer: int, at: float, dur: float) -> None:
    k.ec.run("layer.addTextAnimator", layer=layer, properties=["opacity"])
    k.set(layer, "text/animators/animator/properties/opacity", 0)
    k.set(layer, "text/animators/animator/selectors/rangeSelector/advanced/basedOn", 2)
    k.keys(layer, "text/animators/animator/selectors/rangeSelector/start", [(at, 0), (at + dur, 100)], ease=0)


def build(k: Board, p: Dict[str, Any]) -> None:
    steps, accent = p["steps"], k.b["accent"]
    n = len(steps)
    send_on = p.get("sendOn", 1.05)
    ons = [s.get("on", round(send_on + 0.35 + i * 0.75, 2)) for i, s in enumerate(steps)]
    ans_on = p.get("answerOn", min(k.d - 1.3, max(ons) + 0.75))
    k.bg("#0B101B", line="#161E31")
    k.pop(k.box("Barra · Prompt", (540, 326), (880, 152), "#161F33", radius=28, stroke="#334155", width=2, shadow=True), 0.0, big=104)
    k.pop(k.dot("Icono · IA", (142, 326), 24, accent), 0.08)
    _type_on(k, k.label(p["prompt"], (495, 326), (640, 112), 36, WHITE, align="left", style="Medium", lines=2, name="TXT · Prompt"), 0.12, max(0.35, send_on - 0.22))
    btn_rig = k.null("Botón · Enviar", (898, 326))
    k.carry(btn_rig, k.box("Enviar · Caja", (898, 326), (76, 76), accent, radius=38), k.label("↑", (898, 326), (60, 60), 42, INK, style="Black"))
    k.keys(btn_rig, "transform/scale", [(0.05, [100, 100]), (send_on, [100, 100]), (send_on + 0.08, [82, 82]), (send_on + 0.2, [108, 108]), (send_on + 0.3, [100, 100])])
    ring = k.line("Onda · Enviar", k.arc((540, 960), 38, 0, 360, 24), accent, 5, closed=True, smooth=True)
    k.set(ring, "transform/position", [898, 326])
    k.keys(ring, "transform/scale", [(send_on + 0.05, [90, 90]), (send_on + 0.42, [210, 210])])
    k.show(ring, send_on + 0.05, hide=send_on + 0.42)
    y0, lh = 466, 82
    for i, (st, on) in enumerate(zip(steps, ons)):
        ry = y0 + i * lh
        done = max(on + 0.28, (ons[i + 1] - 0.06) if i + 1 < n else (ans_on - 0.08))
        row = k.box(f"Paso · {i + 1}", (540, ry), (880, 68), "#111827", radius=18, stroke="#243047", width=2)
        txt = k.label(st["text"], (566, ry), (730, 52), 34, WHITE, align="left", style="Medium", name=f"TXT · Paso {i + 1}")
        k.slide(row, on, dy=20, dur=0.22)
        k.slide(txt, on, dy=20, dur=0.22)
        spin = k.line(f"Spinner · {i + 1}", k.arc((540, 960), 17, 0, 260, 18), accent, 5, smooth=True)
        k.set(spin, "transform/position", [148, ry])
        k.expr(spin, "transform/rotation", "time * 420")
        k.show(spin, on, hide=done)
        dot = k.dot(f"Check · Fondo {i + 1}", (148, ry), 36, accent)
        chk = k.label("✓", (148, ry), (32, 32), 26, INK, style="Black", name=f"Check · {i + 1}")
        k.pop(dot, done)
        k.pop(chk, done)
    top_y = y0 + n * lh + 6
    card_h = max(280, 1215 - top_y)
    cy = top_y + card_h / 2
    card = k.box("Tarjeta · Respuesta", (540, cy), (880, card_h), "#162033", radius=26, stroke=accent, width=2, shadow=True)
    badge = k.box("Etiqueta · IA", (202, top_y + 48), (156, 40), accent, radius=20)
    b_txt = k.label("AI ANSWER", (202, top_y + 48), (140, 34), 26, INK, font=MONO, style="Black")
    ans = k.label(p["answer"], (540, cy + 28), (790, card_h - 110), 42, WHITE, align="left", style="Medium", lines=5, name="TXT · Respuesta")
    k.slide(card, ans_on - 0.08, dy=30, dur=0.28)
    k.slide(badge, ans_on - 0.08, dy=30, dur=0.28)
    k.slide(b_txt, ans_on - 0.08, dy=30, dur=0.28)
    k.show(ans, ans_on)
    _word_reveal(k, ans, ans_on, min(1.5, max(0.6, k.d - ans_on - 0.35)))


def cues(p: Dict[str, Any]) -> List[Any]:
    send_on = p.get("sendOn", 1.05)
    ons = [s.get("on", send_on + 0.35 + i * 0.75) for i, s in enumerate(p["steps"])]
    ans_on = p.get("answerOn", max(ons) + 0.75)
    return ([(0.15, "teclado"), (send_on, "clic")] + [(t, "aviso") for t in ons[:2]] + [(ans_on, "brillo"), (ans_on + 0.8, "acierto")])[:6]
