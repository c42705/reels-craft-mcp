"""Full-screen presenter shrinks into a corner circle (PiP) to reveal a demo, then can return."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import H, WHITE, W, Board

PERSON = True
ABOUT = "el presentador se encoge a un círculo en la esquina para mostrar una demo y puede volver a pantalla completa"
WHEN = "explica una app, pantalla o documento mientras se ve en grande y el presentador sigue en cuadro"
FIELDS = {
    "image": "file",
    "title?": "text:50",
    "corner?": ("bottom_right", "bottom_left", "top_right", "top_left"),
    "on?": "time",
    "backOn?": "time",
}
SAMPLE = {"image": "app.png", "title": "Live workspace in one view", "corner": "bottom_right", "on": 1.0, "backOn": 5.0}


def verify(p: Dict[str, Any]) -> List[str]:
    on, back = p.get("on"), p.get("backOn")
    if on is not None and back is not None and back <= on + 0.5:
        return ["backOn: debe ocurrir al menos 0.5 s después de on"]
    return []


def _corner_pos(corner: str, r: float) -> Tuple[float, float]:
    top = "top" in corner
    left = "left" in corner
    return (96 + r if left else 984 - r, 240 + r if top else 1230 - r)


def build(k: Board, p: Dict[str, Any]) -> None:
    on = float(p.get("on") if p.get("on") is not None else 1.0)
    back = p.get("backOn")
    corner = str(p.get("corner") or "bottom_right")
    accent = k.b["accent"]

    k.bg("ink", line="#1E2A44")

    has_title = bool(p.get("title"))
    top_pip, left_pip = "top" in corner, "left" in corner
    title_y = 1175 if (has_title and top_pip) else 285
    card_y = (675 if top_pip else 805) if has_title else 735
    card_box = (800, 820) if has_title else (840, 960)

    pic, rect = k.picture(p["image"], "DEMO · Contenido", (540, card_y), card_box)
    pw, ph = rect[2], rect[3]
    card_x = min(970 - pw / 2, 620) if left_pip else max(110 + pw / 2, 460)
    k.set(pic, "transform/position", [card_x, card_y])
    frame = k.box("Marco · Demo", (card_x, card_y), (pw + 22, ph + 22), "#131C31", radius=28, stroke="#2B3D63", width=3, shadow=True)
    k.ec.run("layer.arrange", layers=[frame], to="backward")
    k.front(pic)
    matte = k.box("Máscara · Demo", (card_x, card_y), (pw, ph), WHITE, radius=20)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")

    demo_rig = k.null("Contenedor · Demo", (card_x, card_y))
    k.carry(demo_rig, frame, pic, matte)
    end_t = float(back) if back is not None else k.d
    k.keys(demo_rig, "transform/scale", [(on, [94, 94]), (on + 0.4, [100, 100]), (end_t, [103, 103])])

    if has_title:
        title = k.label(p["title"], (540, title_y), (880, 110), 64, WHITE, lines=2, style="Black", name="TXT · Título")
        k.slide(title, on + 0.1, dy=-25 if top_pip else 25, dur=0.35)

    r = 128.0
    pip_at = _corner_pos(corner, r)
    face_y = max(k.top + 300.0, min(k.chin - 230.0, (k.top + k.chin) * 0.5))
    src_r = max(350.0, (k.chin - k.top) * 0.56)
    pip_scale = 100.0 * r / src_r

    ring = k.dot("Aro · Presentador", pip_at, 2 * r + 18, accent)
    k.shadow(ring, size=36, opacity=45, distance=12)
    ring_keys = [(on + 0.15, [40, 40]), (on + 0.45, [100, 100])]
    if back is not None:
        ring_keys += [(back, [100, 100]), (back + 0.16, [30, 30])]
        k.show(ring, on + 0.15, hide=back + 0.18)
    else:
        k.show(ring, on + 0.15)
    k.keys(ring, "transform/scale", ring_keys)

    room = k.room("VID · Presentador PiP")
    k.set(room, "transform/anchor", [W / 2, face_y])
    pip_matte = k.box("Máscara · Presentador PiP", (W / 2, H / 2), (W, H), WHITE, radius=1)
    k.ec.run("layer.setTrackMatte", layer=room, matte=pip_matte, kind="alpha")

    pos_keys = [(on, [W / 2, face_y]), (on + 0.45, list(pip_at))]
    scale_keys = [(on, [100, 100]), (on + 0.45, [pip_scale, pip_scale])]
    m_pos = [(on, [W / 2, H / 2]), (on + 0.38, list(pip_at))]
    m_size = [(on, [W, H]), (on + 0.38, [2 * r, 2 * r])]
    m_rad = [(on, 0.0), (on + 0.38, r)]
    if back is not None:
        pos_keys += [(back, list(pip_at)), (back + 0.35, [W / 2, face_y])]
        scale_keys += [(back, [pip_scale, pip_scale]), (back + 0.35, [100, 100])]
        m_pos += [(back + 0.06, list(pip_at)), (back + 0.45, [W / 2, H / 2])]
        m_size += [(back + 0.06, [2 * r, 2 * r]), (back + 0.45, [W, H])]
        m_rad += [(back + 0.06, r), (back + 0.45, 0.0)]
    k.keys(room, "transform/position", pos_keys)
    k.keys(room, "transform/scale", scale_keys)
    k.keys(pip_matte, "transform/position", m_pos)
    k.keys(pip_matte, "contents/group/contents/rect/size", m_size)
    k.keys(pip_matte, "contents/group/contents/rect/roundness", m_rad)

    if back is None:
        pip_rig = k.null("PiP · Flote", pip_at)
        k.carry(pip_rig, ring, room, pip_matte)
        k.expr(pip_rig, "transform/position", f"time < {on + 0.45:.3f} ? [{pip_at[0]}, {pip_at[1]}] : [{pip_at[0]} + Math.sin(time*1.3)*5, {pip_at[1]} + Math.cos(time*1.8)*6]")


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    on = float(p.get("on") if p.get("on") is not None else 1.0)
    out = [(on, "barrido"), (on + 0.2, "foto")]
    if p.get("backOn") is not None:
        out.append((float(p["backOn"]), "entrada"))
    return out
