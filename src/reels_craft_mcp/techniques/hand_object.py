"""An object, card or word that answers to the presenter's hand, with the sound of its material."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.techniques.kit import FPS, H, INK, PAPER, W, Board, readable

ABOUT = "un objeto, carta o palabra que la mano lanza, atrapa, coloca o golpea, con el sonido de su material"
WHEN = "la frase ya viene con un gesto que la representa: descartar, traer, dejar, partir, reunir"
PERSON = True
FIELDS = {"objects[1-3]": {
    "text?": "text:22", "image?": "file", "as": ("card", "paper", "coin", "ball", "glass", "word"), "action": ("throw", "catch", "place", "hit"),
    "on": "time", "color?": "color"}}
SAMPLE = {"objects": [{"text": "Rule 3", "as": "card", "action": "place", "on": {"word": "three", "gesture": True}},
                      {"text": "New tool", "as": "glass", "action": "throw", "on": {"word": "buy", "gesture": True}},
                      {"text": "Expert", "as": "card", "action": "catch", "on": {"word": "bring", "gesture": True}}]}
SOUNDS = {"card": "book-page-flip", "paper": "paper-crumple", "coin": "money-bag-jingle", "ball": "plop-2", "glass": "glass-3", "word": "finger-snap"}  # names in the library
SIZES = {"card": (380, 220), "paper": (330, 250), "coin": (230, 230), "ball": (230, 230), "glass": (340, 220), "word": (620, 170)}
COLORS = {"card": "#B2DD4C", "paper": PAPER, "coin": "#FFD166", "ball": "#E5383B", "glass": "#CFE8F7", "word": "#FFFFFF"}


def verify(p: Dict[str, Any]) -> List[str]:
    out = []
    for n, o in enumerate(p["objects"]):
        if not o.get("onHand") and not (isinstance(o["on"], dict) and o["on"].get("gesture") is True):
            out.append(f'objects[{n}].on: debe seguir a la mano: {{"word": "...", "gesture": true}}; si no hay gesto, usa otra técnica')
        if not o.get("text") and not o.get("image"):
            out.append(f"objects[{n}]: necesita text o image")
    return out


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    """Diegetic: the sound belongs to the material and falls on the contact; what leaves adds its air."""
    out: List[Tuple[float, str]] = []
    for o in p["objects"]:
        out.append((o["on"], SOUNDS[o["as"]]))
        if o["action"] in ("throw", "hit"):
            out.append((o["on"] + 0.16, "fast-cloth-whoosh"))
    return out


def _make(k: Board, o: Dict[str, Any], n: int) -> Tuple[int, List[int]]:
    """The object at the centre of the frame, carried by one null."""
    kind, (w, h), at = o["as"], SIZES[o["as"]], (W / 2, H / 2)
    color = o.get("color") or COLORS[kind]
    title = o.get("text") or "imagen"
    parts: List[int] = []
    if kind in ("coin", "ball"):
        parts.append(k.dot(f"{title} · forma", at, w, color, stroke="#FFFFFF" if kind == "coin" else None, width=10))
    elif kind != "word":
        parts.append(k.box(f"{title} · forma", at, (w, h), color, radius={"card": 28, "paper": 6, "glass": 18}[kind], stroke="#FFFFFF" if kind == "glass" else None))
        if kind == "glass":
            k.set(parts[0], "transform/opacity", 78)
    for part in parts:
        k.shadow(part)
    if o.get("image"):
        parts.append(k.picture(o["image"], f"{title} · imagen", at, (w * 0.84, h * 0.84), cover=True)[0])
    elif o.get("text"):
        word = kind == "word"
        label = k.label(o["text"], at, (w * 0.86, h * 0.8), 120 if word else 64, color if word else INK if kind == "glass" else readable(color), style="Black", lines=1 if word else 2)
        if word:
            k.shadow(label, size=30, opacity=60)
        parts.append(label)
    rig = k.null(f"Objeto {n + 1} · {title}", at)
    k.set(rig, "transform/anchor", [0, 0])
    k.carry(rig, *parts)
    return rig, parts


def _path(hand: Sequence[Sequence[float]]) -> List[Tuple[float, float, float]]:
    """Hand positions in pixels, over the palm, inside the frame and ending above the captions."""
    lift = 60 + max(0.0, hand[-1][2] * H - 60 - 1120)
    return [(t, min(max(x, 0.25), 0.75) * W, min(1120.0, max(y * H - lift, 800.0))) for t, x, y in hand]


def build(k: Board, p: Dict[str, Any]) -> None:
    k.room()
    k.ec.run("comp.setSwitch", switch="motionBlur", value=True)
    for n, o in enumerate(p["objects"]):
        on, way = o["on"], o.get("onWay") or [0.8, -0.6]
        path = _path(o["onHand"])
        rig, parts = _make(k, o, n)
        k.ec.run("layer.setSwitch", layers=parts, switch="motionBlur", value=True)
        t0, x0, y0 = path[0]
        t1, x1, y1 = path[-1]
        t1 = max(t1, t0 + 0.1)
        dx, dy = way
        spin = 1 if dx >= 0 else -1
        action = o["action"]
        begin = max(0.0, t0 - 0.55)
        if action in ("throw", "hit"):  # it waits in the hand (throw) or in its way (hit) and leaves with the same direction
            moves = [(begin, [x0, y0 + 30]), (t0, [x0, y0])]
            if action == "throw":
                moves += [(t, [x, y]) for t, x, y in path[1:]]
                x0, y0 = x1, y1
            leave = t1 if action == "throw" else on
            far = 1500
            moves += [(leave + 0.16, [x0 + dx * far * 0.45, y0 + dy * far * 0.45]), (leave + 0.36, [x0 + dx * far, y0 + dy * far])]
            k.keys(rig, "transform/rotation", [(begin, -6 * spin), (t0, 0), (leave, 8 * spin), (leave + 0.36, 160 * spin)], ease=0)
            k.keys(rig, "transform/scale", [(begin, [20, 20]), (begin + 0.16, [112, 112]), (begin + 0.28, [100, 100]), (on - 0.07, [100, 100]), (on, [116, 84] if abs(dx) > abs(dy) else [84, 116]), (on + 0.12, [100, 100])])
            hide = leave + 0.4
        elif action == "catch":  # it flies in against the hand and stays in it
            moves = [(on - 0.34, [x1 - dx * 1300, y1 - 500]), (on, [x1, y1])]
            k.keys(rig, "transform/rotation", [(on - 0.34, -120 * spin), (on, 6 * spin), (on + 0.14, -3 * spin), (on + 0.26, 0)], ease=40)
            k.keys(rig, "transform/scale", [(on - 0.34, [70, 70]), (on, [100, 100]), (on + 0.06, [114, 86]), (on + 0.18, [100, 100])])
            begin, hide = on - 0.34, None
        else:  # place: it travels with the hand and is left where the hand stops
            moves = [(begin, [x0, y0 + 30]), *[(t, [x, y]) for t, x, y in path]]
            k.keys(rig, "transform/scale", [(begin, [20, 20]), (begin + 0.16, [112, 112]), (begin + 0.28, [100, 100]), (t1, [100, 100]), (t1 + 0.06, [114, 86]), (t1 + 0.2, [100, 100])])
            hide = None
        k.keys(rig, "transform/position", moves, ease=0 if action in ("throw", "place") else 30)
        if hide is None:  # it stays until the next object needs the place
            later = [q["onHand"][0][0] - 0.6 for q in p["objects"][n + 1:] if q.get("onHand")]
            hide = later[0] if later and later[0] > on + 0.8 else None
        for part in parts:
            k.show(part, begin, value=78 if o["as"] == "glass" and part == parts[0] else 100, hide=hide if hide is None or hide < k.d - 1 / FPS else None)
