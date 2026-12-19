"""macOS genie warp sucks presenter into a dock icon revealing a desktop window, then can return."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, INK, MONO, RED, WHITE, W, Board

PERSON = True
ABOUT = "efecto genio macOS: el presentador se absorbe en un ícono del dock revelando una ventana y puede volver"
WHEN = "cambia entre el presentador a cuadro completo y una ventana de escritorio o app"
FIELDS = {
    "image": "file",
    "title?": "text:36",
    "on?": "time",
    "backOn?": "time",
}
SAMPLE = {"image": "app.png", "title": "Analytics — Workspace", "on": 1.0, "backOn": 5.0}
DOCK_X, DOCK_Y = 740.0, 1176.0


def verify(p: Dict[str, Any]) -> List[str]:
    on, back = p.get("on"), p.get("backOn")
    if on is not None and back is not None and back <= on + 0.9:
        return ["backOn: debe ocurrir al menos 0.9 s después de on"]
    return []


def _genie_pose(top_y: float, tl: float, tr: float, bot_y: float, bl: float, br: float) -> Dict[str, List[float]]:
    ymid_top = top_y + (bot_y - top_y) * 0.56
    ymid_bot = top_y + (bot_y - top_y) * 0.46
    return {
        "topLeftVertex": [tl, top_y],
        "topLeftTangent": [tl + (tr - tl) * 0.33, top_y],
        "topRightTangent": [tl + (tr - tl) * 0.67, top_y],
        "rightTopVertex": [tr, top_y],
        "leftTopTangent": [tl, ymid_top],
        "rightTopTangent": [tr, ymid_top],
        "leftBottomTangent": [bl, ymid_bot],
        "rightBottomTangent": [br, ymid_bot],
        "leftBottomVertex": [bl, bot_y],
        "bottomRightVertex": [br, bot_y],
        "bottomLeftTangent": [bl + (br - bl) * 0.33, bot_y],
        "bottomRightTangent": [bl + (br - bl) * 0.67, bot_y],
    }


def _apply_warp(k: Board, layer: int, key_poses: Sequence[Tuple[float, Dict[str, List[float]]]]) -> None:
    for prop in key_poses[0][1]:
        k.keys(layer, f"effects/#1/{prop}", [(t, pose[prop]) for t, pose in key_poses], ease=60)


def _desktop(k: Board, p: Dict[str, Any], on: float) -> int:
    accent = k.b["accent"]
    k.bg("ink", line="#1E2A44")
    k.box("Barra · Menú", (W / 2, 248), (900, 34), "#141D33", radius=12, stroke="#293A5E", width=2)
    for i, x in enumerate((126, 158, 190)):
        k.dot(f"Menú · Punto {i + 1}", (x, 248), 12, accent if i == 0 else "#4A5E87")

    win_y = 674.0
    k.box("Ventana · Marco", (W / 2, win_y), (880, 774), "#151F35", radius=26, stroke="#334873", width=3, shadow=True)
    for i, c in enumerate((RED, "#FFD166", accent)):
        k.dot(f"Ventana · Botón {i + 1}", (142 + i * 34, 318), 18, c)
    if p.get("title"):
        k.label(p["title"], (580, 318), (640, 44), 34, "#D7E0F0", style="Medium", name="TXT · Ventana")
    pic, rect = k.picture(p["image"], "VENTANA · Contenido", (W / 2, 704), (836, 660))
    matte = k.box("Máscara · Ventana", (W / 2, 704), (rect[2], rect[3]), WHITE, radius=16)
    k.ec.run("layer.setTrackMatte", layer=pic, matte=matte, kind="alpha")

    k.box("Dock · Barra", (W / 2, DOCK_Y), (630, 108), "#19243D", radius=32, stroke="#394E78", width=2, shadow=True)
    for i, (x, col) in enumerate(((340, "#4CC9F0"), (473, "#9B5DE5"), (606, "#F4A261"))):
        k.box(f"Dock · App {i + 1}", (x, DOCK_Y), (74, 74), col, radius=18)
    target = k.box("Dock · Presentador", (DOCK_X, DOCK_Y), (74, 74), accent, radius=18, shadow=True)
    k.dot("Dock · Indicador", (DOCK_X, DOCK_Y + 48), 10, accent)
    k.keys(target, "transform/scale", [(on + 0.65, [100, 100]), (on + 0.78, [120, 120]), (on + 0.92, [100, 100])], ease=65)
    return target


def build(k: Board, p: Dict[str, Any]) -> None:
    on = float(p.get("on") if p.get("on") is not None else 1.0)
    back = p.get("backOn")

    target_icon = _desktop(k, p, on)

    room = k.room("VID · Presentador Genio")
    k.effect(room, "Bezier Warp", 1, quality=8.0)

    full = _genie_pose(0.0, 0.0, float(W), float(H), 0.0, float(W))
    pinch = _genie_pose(110.0, 30.0, W - 30.0, DOCK_Y, DOCK_X - 42.0, DOCK_X + 42.0)
    funnel = _genie_pose(DOCK_Y - 460.0, DOCK_X - 160.0, DOCK_X + 160.0, DOCK_Y, DOCK_X - 32.0, DOCK_X + 32.0)
    docked = _genie_pose(DOCK_Y - 20.0, DOCK_X - 18.0, DOCK_X + 18.0, DOCK_Y + 18.0, DOCK_X - 18.0, DOCK_X + 18.0)

    poses: List[Tuple[float, Dict[str, List[float]]]] = [
        (on, full),
        (on + 0.28, pinch),
        (on + 0.54, funnel),
        (on + 0.74, docked),
    ]
    if back is not None:
        b = float(back)
        poses += [
            (b, docked),
            (b + 0.22, funnel),
            (b + 0.46, pinch),
            (b + 0.72, full),
        ]
        k.keys(room, "transform/opacity", [(on + 0.73, 100), (on + 0.75, 0), (b - 1 / FPS, 0), (b, 100)], ease=0)
        k.keys(target_icon, "transform/scale", [(b, [100, 100]), (b + 0.14, [120, 120]), (b + 0.3, [100, 100])], ease=65)
    else:
        k.keys(room, "transform/opacity", [(on + 0.73, 100), (on + 0.75, 0)], ease=0)

    _apply_warp(k, room, poses)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    on = float(p.get("on") if p.get("on") is not None else 1.0)
    out = [(on, "barrido"), (on + 0.65, "clic")]
    if p.get("backOn") is not None:
        out.append((float(p["backOn"]), "entrada"))
    return out
