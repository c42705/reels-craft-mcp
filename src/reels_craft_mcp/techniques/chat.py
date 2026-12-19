"""Phone chat: contact header, typing dots, popping bubbles pushing history up, blue ticks."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.graphic_templates import fit_text
from reels_craft_mcp.techniques.kit import INK, WHITE, Board, soft

ABOUT = "chat móvil con cabecera de contacto, puntos de escritura, burbujas que empujan y checks azules"
WHEN = "recrea una conversación de chat o mensajería entre dos personas paso a paso"
FIELDS = {
    "contact": "text:28",
    "messages[2-6]": {"from": ("me", "them"), "text": "text:90", "on?": "time"},
}
SAMPLE = {
    "contact": "Alex · Product Lead",
    "messages": [
        {"from": "them", "text": "Did the client approve the new onboarding flow?", "on": 0.6},
        {"from": "me", "text": "Yes, just signed off ten minutes ago.", "on": 1.8},
        {"from": "them", "text": "Awesome. Can we ship it before Friday's demo?", "on": 3.1},
        {"from": "me", "text": "Already queued for tonight's release ✓", "on": 4.4},
    ],
}


def build(k: Board, p: Dict[str, Any]) -> None:
    msgs, accent = p["messages"], k.b["accent"]
    n = len(msgs)
    width, size = (520, 54) if n <= 3 else (460, 34)  # a short exchange fills the phone
    ons = [m.get("on", round(0.6 + i * (k.d - 1.5) / max(1, n - 1), 2)) for i, m in enumerate(msgs)]
    k.bg("#090E1A", line="#141E33")
    k.show(k.box("Teléfono · Marco", (540, 735), (780, 990), "#0F172A", radius=44, stroke="#334155", width=6, shadow=True), 0.0)
    chat_rig = k.null("Chat · Mensajes", (0, 0))
    y_acc, gap, specs = 0.0, 22.0, []
    for m in msgs:
        wrapped, fs, tw, th = fit_text(m["text"], width, 300, size, family=k.b["font"], style="Medium", min_size=26, max_lines=4)
        me = m["from"] == "me"
        bw = max(210.0, tw + (98.0 if me else 56.0))
        bh = max(80.0, th + (52.0 if me else 40.0))
        specs.append((me, wrapped, fs, bw, bh, y_acc + bh / 2))
        y_acc += bh + gap
    me_fill = soft(accent, WHITE, 0.74)
    rig_kids: List[int] = []
    pos_keys: List[Any] = []
    prev_top = 765 - specs[0][4] / 2
    for i, ((me, txt, fs, bw, bh, cy), on) in enumerate(zip(specs, ons)):
        h_with = cy + bh / 2
        top_now = (765 - h_with / 2) if h_with <= 740 else (1145 - h_with)
        if not me:
            t_typ = max(0.05, on - 0.52)
            h_typ = cy - bh / 2 + 66
            top_typ = (765 - h_typ / 2) if h_typ <= 740 else (1145 - h_typ)
            if i > 0:
                pos_keys.append((max(0.0, t_typ - 0.02), [0, prev_top]))
            pos_keys.append((t_typ + 0.16, [0, top_typ]))
            t_box = k.box(f"Escribiendo · {i + 1}", (186 + 68, cy - bh / 2 + 33), (136, 66), "#1E293B", radius=26)
            k.show(t_box, t_typ, hide=on)
            rig_kids.append(t_box)
            for d in range(3):
                dot = k.dot(f"Punto · {i + 1}.{d + 1}", (186 + 40 + d * 28, cy - bh / 2 + 33), 14, accent)
                k.show(dot, t_typ, hide=on)
                k.expr(dot, "transform/position", f"[value[0], value[1] + Math.sin(time * 10 - {d * 1.1:.1f}) * 7]")
                rig_kids.append(dot)
            prev_top = top_typ
        if pos_keys:
            pos_keys.append((max(0.0, on - 0.02), [0, prev_top]))
        pos_keys.append((on + 0.22, [0, top_now]))
        prev_top = top_now
        bx = (894 - bw / 2) if me else (186 + bw / 2)
        bg_c, fg_c = (me_fill, INK) if me else ("#1E293B", WHITE)
        grp = k.null(f"Burbuja · {i + 1}", (bx, cy))
        box = k.box("Caja · Burbuja", (bx, cy), (bw, bh), bg_c, radius=26, shadow=True)
        lbl = k.label(txt, (bx - (18 if me else 0), cy - (6 if me else 0)), (bw - (96 if me else 48), bh - 28), fs, fg_c, align="left", style="Medium", lines=4)
        kids = [box, lbl]
        if me:
            tx, ty = bx + bw / 2 - 36, cy + bh / 2 - 22
            t_grey = k.label("✓✓", (tx, ty), (56, 30), 24, "#64748B", style="Black", name=f"Checks · gris {i + 1}")
            t_blue = k.label("✓✓", (tx, ty), (56, 30), 24, "#2563EB", style="Black", name=f"Checks · azul {i + 1}")
            read_at = min(k.d - 0.25, on + 0.55)
            k.show(t_grey, on, hide=read_at)
            k.pop(t_blue, read_at)
            kids += [t_grey, t_blue]
        for kd in kids[:2]:
            k.show(kd, on)
        k.carry(grp, *kids)
        k.pop(grp, on, big=106, dur=0.25)
        rig_kids.append(grp)
    k.carry(chat_rig, *rig_kids)
    k.keys(chat_rig, "transform/position", pos_keys, ease=70)
    k.show(k.box("Cabecera · Chat", (540, 294), (772, 108), "#1E293B", radius=38), 0.0)
    k.show(k.box("Cabecera · Base", (540, 326), (772, 44), "#1E293B", radius=0), 0.0)
    k.show(k.box("Fondo · tapa superior", (540, 120), (1080, 220), k.backdrop or "#090E1A", radius=0), 0.0)
    k.pop(k.dot("Avatar · Fondo", (218, 296), 58, accent), 0.05)
    k.pop(k.label(p["contact"][0].upper(), (218, 296), (48, 48), 32, INK, style="Black", name="Avatar · Inicial"), 0.05)
    k.pop(k.dot("Estado · Online", (240, 316), 16, "#22C55E", stroke="#1E293B", width=3), 0.12)
    k.slide(k.label(p["contact"], (550, 296), (560, 54), 38, WHITE, align="left", style="Bold", name="TXT · Contacto"), 0.08, dx=20, dy=0)


def cues(p: Dict[str, Any]) -> List[Any]:
    msgs = p["messages"]
    ons = [m.get("on", 0.6 + i * 1.1) for i, m in enumerate(msgs)]
    return [(t, "aviso" if m["from"] == "them" else "clic") for m, t in zip(msgs, ons)][:6]
