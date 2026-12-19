"""Drawing vocabulary of the techniques: every call makes editable EffectCraft layers.

Frame: 1080x1920, x to the right, y down, positions are centres. Titles and drawings live in y 230..1240 and x 90..990;
captions go under y 1290. New layers go on top of the previous ones.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

from reels_craft_mcp.presenter_fx import FPS, H, INK, PAPER, W, Kit, _dark, _rgb, _snap  # noqa: F401 - shared with the techniques

RED, GREEN, WHITE, GREY = "#E5383B", "#B2DD4C", "#FFFFFF", "#8A94A6"
LEFT, RIGHT, TOP, BOTTOM = 90, 990, 230, 1240
MONO = "JetBrains Mono"
SERIF = "Noto Serif Display"


class Board(Kit):
    levels: List[float] = []
    backdrop: Optional[str] = None  # colour chosen by the plan for this video

    # --- backgrounds -------------------------------------------------------------------------------------------
    def bg(self, style: str = "ink", line: Optional[str] = None) -> int:
        """Full background. ``ink``, ``paper``, ``brand``, ``black`` or a colour; ``line`` adds a soft grid of that colour."""
        color = {"ink": INK, "paper": PAPER, "brand": self.b["background"], "black": "#000000"}.get(style, style)
        if self.backdrop:
            if _dark(self.backdrop) != _dark(color):
                raise ValueError(f"background: esta técnica necesita un fondo {'oscuro' if _dark(color) else 'claro'} para que se lean los textos")
            color = self.backdrop
        layer = self.solid("Fondo", color)
        if line:
            for n, (pts, rep, off) in enumerate(((((0, 0), (0, H)), W // 120, [120, 0]), (((0, 0), (W, 0)), H // 120, [0, 120]))):
                grid = self.line(f"Cuadrícula {'vertical' if n == 0 else 'horizontal'}", pts, line, 2)
                self.ec.run("layer.addShapeItem", layer=grid, kind="repeater")
                self.set(grid, "contents/repeater/copies", rep + 1)
                self.set(grid, "contents/repeater/transform/position", off)
                self.set(grid, "transform/opacity", 35)
        return layer

    # --- shapes ------------------------------------------------------------------------------------------------
    def box(self, name: str, at: Sequence[float], size: Sequence[float], color: str, radius: float = 24, stroke: Optional[str] = None, width: float = 4, shadow: bool = False) -> int:
        layer = self.shape(name, "rounded" if radius else "rect", size, color, at)
        if radius:
            self.set(layer, "contents/group/contents/rect/roundness", min(radius, min(size) / 2))
        if stroke:
            self.ec.run("shape.fillStroke", layers=[layer], strokeType="solid", stroke=stroke, strokeWidth=width)
        if shadow:
            self.shadow(layer)
        return layer

    def dot(self, name: str, at: Sequence[float], size: float, color: str, stroke: Optional[str] = None, width: float = 4) -> int:
        layer = self.shape(name, "ellipse", (size, size), color, at)
        if stroke:
            self.ec.run("shape.fillStroke", layers=[layer], strokeType="solid", stroke=stroke, strokeWidth=width)
        return layer

    def line(self, name: str, points: Sequence[Sequence[float]], color: str, width: float = 8, at: Optional[float] = None, dur: float = 0.5, closed: bool = False, smooth: bool = False, fill: Optional[str] = None, dash: Optional[Tuple[float, float]] = None) -> int:
        """A path through ``points``. With ``at`` it is drawn from start to end in ``dur`` seconds (trim path, editable)."""
        pts = [list(map(float, q)) for q in points]
        curve = {}
        if smooth and len(pts) > 2:
            n, tin, tout = len(pts), [], []
            for i, q in enumerate(pts):
                a, b = (pts[i - 1], pts[(i + 1) % n]) if closed else (pts[max(0, i - 1)], pts[min(n - 1, i + 1)])
                t = [(b[0] - a[0]) / 6, (b[1] - a[1]) / 6]
                tin.append([-t[0], -t[1]])
                tout.append(t)
            curve = {"inTangents": tin, "outTangents": tout}
        layer = self.ec.run("layer.newShape", kind="none", name=name)["layer"]  # without it the path joins the selected layer
        self.ec.run("shape.newPath", layer=layer, vertices=pts, closed=closed, fill=fill or False, stroke=color, strokeWidth=width, space="comp", **curve)
        self.set(layer, "contents/group/contents/stroke/cap", 1)
        self.set(layer, "contents/group/contents/stroke/join", 1)
        if dash:
            self.set(layer, "contents/group/contents/stroke/dashes/dash", dash[0])
            self.set(layer, "contents/group/contents/stroke/dashes/gap", dash[1])
        if at is not None:
            self.draw(layer, at, dur)
        return self.front(layer)

    def draw(self, layer: int, at: float, dur: float = 0.5, frm: float = 0, to: float = 100) -> None:
        """Draw a path layer progressively."""
        self.ec.run("layer.addShapeItem", layer=layer, kind="trim")
        self.keys(layer, "contents/trim/end", [(at, frm), (at + dur, to)], ease=60)
        if at > 0:
            self.show(layer, at)

    def arrow(self, name: str, a: Sequence[float], b: Sequence[float], color: str, width: float = 8, at: Optional[float] = None, dur: float = 0.4, head: float = 30) -> List[int]:
        """Line with its tip. Returns [line, tip]."""
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        body = self.line(name, [a, b], color, width, at, dur)
        wing = [[b[0] - head * math.cos(ang + s * 0.5), b[1] - head * math.sin(ang + s * 0.5)] for s in (1, -1)]
        tip = self.line(f"{name} · punta", [wing[0], b, wing[1]], color, width)
        if at is not None:
            self.show(tip, at + dur * 0.8)
        return [body, tip]

    def arc(self, center: Sequence[float], r: float, a0: float, a1: float, steps: int = 0) -> List[List[float]]:
        """Points of an arc, degrees clockwise from twelve o'clock. Use them with ``line(..., smooth=True)``."""
        n = steps or max(3, int(abs(a1 - a0) / 15) + 1)
        return [[center[0] + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1))), center[1] - r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1)))] for i in range(n)]

    def shadow(self, layer: int, size: float = 40, opacity: float = 35, distance: float = 14) -> None:
        self.ec.run("layer.style.add", style="dropShadow", layers=[layer])
        for key, v in (("size", size), ("opacity", opacity), ("distance", distance)):
            self.set(layer, f"layerStyles/dropShadow/{key}", v)

    def glow(self, layer: int, color: str, size: float = 40) -> None:
        self.ec.run("layer.style.add", style="outerGlow", layers=[layer])
        self.set(layer, "layerStyles/outerGlow/color", _rgb(color))
        self.set(layer, "layerStyles/outerGlow/size", size)

    # --- text --------------------------------------------------------------------------------------------------
    def label(self, text: str, at: Sequence[float], box: Sequence[float], size: float, color: str, align: str = "center", style: str = "Bold", font: Optional[str] = None, lines: int = 1, name: Optional[str] = None) -> int:
        """Text that shrinks to fit ``box`` (width, height). ``at`` is the centre of the box, whatever the ``align``."""
        from reels_craft_mcp.graphic_templates import fit_text

        family = font or self.b["font"]
        wrapped, fs, _, _ = fit_text(text, box[0], box[1], size, family=family, style=style, min_size=20, max_lines=lines)
        rows, lead = wrapped.count("\n") + 1, round(fs * 1.16, 1)
        x = at[0] + {"left": -box[0] / 2, "right": box[0] / 2}.get(align, 0)
        pos = [x, at[1] - (rows - 1) * lead / 2 + fs * 0.364]
        return self.front(self.ec.run("layer.newText", text=wrapped, name=name or f"TXT · {text[:30]}", position=pos, font=family, style=style, size=fs, leading=lead, fill=color, justify=align)["layer"])

    def type_on(self, layer: int, at: float, dur: float) -> None:
        """Write the text letter by letter."""
        self.ec.run("layer.applyTextPreset", layer=layer, preset="typewriter")
        path = "text/animators/animator/selectors/rangeSelector/start"
        for t in (0.0, 2.0):
            self.ec.run("prop.toggleKey", layer=layer, path=path, time=t)
        self.keys(layer, path, [(at, 0), (at + dur, 100)], ease=0)

    def count(self, layer: int, at: float, dur: float, frm: float, to: float, decimals: int = 0, prefix: str = "", suffix: str = "") -> None:
        """Number that runs from ``frm`` to ``to`` (editable expression)."""
        q = [s.replace("\\", "\\\\").replace('"', '\\"') for s in (prefix, suffix)]
        self.expr(layer, "text/sourceText", f'"{q[0]}"+ease(time,{at:.3f},{at + dur:.3f},{frm:g},{to:g}).toFixed({decimals})+"{q[1]}"')

    def expr(self, layer: int, path: str, code: str) -> None:
        self.ec.run("prop.setExpression", layer=layer, path=path, expression=code)

    # --- motion ------------------------------------------------------------------------------------------------
    def spot(self, layer: int) -> List[float]:
        at = self.ec.tool("get_property", {"layer": layer, "path": "transform/position"})
        return list(at.get("value", at) if isinstance(at, dict) else at)

    def pop(self, layer: int, at: float, big: float = 112, dur: float = 0.28) -> None:
        """Arrive growing past its size and settle."""
        self.keys(layer, "transform/scale", [(at, [30, 30]), (at + dur * 0.6, [big, big]), (at + dur, [100, 100])])
        self.show(layer, at)

    def slide(self, layer: int, at: float, dx: float = 0, dy: float = 80, dur: float = 0.35) -> None:
        """Arrive from an offset to its place."""
        x, y = self.spot(layer)[:2]
        self.keys(layer, "transform/position", [(at, [x + dx, y + dy]), (at + dur, [x, y])])
        self.show(layer, at)

    def fade(self, layer: int, at: float, dur: float = 0.25, to: float = 100, frm: float = 0) -> None:
        self.keys(layer, "transform/opacity", [(at, frm), (at + dur, to)], ease=0)

    def grow(self, layer: int, at: float, dur: float = 0.6, axis: str = "x") -> None:
        """Grow a shape from its left side (x) or its bottom (y) to full size."""
        size = self.ec.tool("get_property", {"layer": layer, "path": "contents/group/contents/rect/size"})
        w, h = (size.get("value", size) if isinstance(size, dict) else size)[:2]
        x, y = self.spot(layer)[:2]
        self.set(layer, "transform/anchor", [-w / 2, 0] if axis == "x" else [0, h / 2])
        self.set(layer, "transform/position", [x - w / 2, y] if axis == "x" else [x, y + h / 2])
        self.keys(layer, "transform/scale", [(at, [0, 100] if axis == "x" else [100, 0]), (at + dur, [100, 100])])
        self.show(layer, at)

    def camera(self, layers: Sequence[int], frames: Sequence[Tuple[float, Sequence[float], float]], name: str = "Cámara") -> int:
        """Move a whole drawing: ``frames`` = (second, point of the drawing to centre, zoom). Call it after drawing everything."""
        rig = self.null(name, (0, 0))
        self.carry(rig, *layers)
        self.keys(rig, "transform/scale", [(t, [z * 100, z * 100]) for t, _, z in frames])
        self.keys(rig, "transform/position", [(t, [W / 2 - x * z, 800 - y * z]) for t, (x, y), z in frames])
        return rig

    def speaker(self, side: str = "center", shrink: bool = True) -> int:
        """The presenter's face in a circle that floats under the drawing, which shrinks to make room. Call it last."""
        r, source = 122, 330.0  # radius in the frame and in the shot
        at = [{"left": 225, "right": 855}.get(side, 540), 1146]
        if shrink:
            free = [n["id"] for n in self.ec.tool("get_comp", {})["layers"] if not n.get("parent") and not n["name"].startswith(("Fondo", "Cuadrícula"))]
            rig = self.null("Dibujo (ajusta su tamaño)", (0, 0))
            self.carry(rig, *free)
            self.set(rig, "transform/scale", [77, 77])
            self.set(rig, "transform/position", [W / 2 * 0.23, TOP * 0.23])
        face = self.room("VID · Cara de la persona")
        self.ec.run("layer.addMask", layer=face, shape="ellipse", rect=[W / 2 - source, self.chin - 270 - source, 2 * source, 2 * source])
        self.set(face, "transform/anchor", [W / 2, self.chin - 270])
        self.set(face, "transform/position", at)
        self.set(face, "transform/scale", [100 * r / source] * 2)
        ring = self.dot("Aro", at, 2 * r, self.b["accent"])
        self.shadow(ring, size=36)
        self.ec.run("layer.arrange", layers=[ring], to="backward")
        self.set(ring, "transform/scale", [106, 106])
        rig = self.null("Cara (flota)", (0, 0))
        self.carry(rig, ring, face)
        self.expr(rig, "transform/position", "[Math.sin(time*1.1)*8, Math.sin(time*1.9)*9]")
        return rig

    # --- media -------------------------------------------------------------------------------------------------
    def picture(self, path: str, name: str, at: Sequence[float], box: Sequence[float], cover: bool = False) -> Tuple[int, List[float]]:
        """Image or video inside ``box``. Returns the layer and its rectangle [left, top, width, height] in the frame."""
        from reels_craft_mcp.workflows import probe_media

        file = self.find(path)
        info = probe_media(file)
        s = (max if cover else min)(box[0] / info["width"], box[1] / info["height"])
        layer = self.clip(file, name)
        self.set(layer, "transform/position", list(at))
        self.set(layer, "transform/scale", [s * 100, s * 100])
        w, h = info["width"] * s, info["height"] * s
        if cover:
            bw, bh = box[0] / s, box[1] / s
            self.ec.run("layer.addMask", layer=layer, shape="rect", rect=[(info["width"] - bw) / 2, (info["height"] - bh) / 2, bw, bh])
        return layer, [at[0] - w / 2, at[1] - h / 2, w, h]


def soft(color: str, other: str = "#000000", amount: float = 0.5) -> str:
    """Mix two colours."""
    a, b = _rgb(color), _rgb(other)
    return "#" + "".join(f"{round(255 * (x * (1 - amount) + y * amount)):02X}" for x, y in zip(a[:3], b[:3]))


def readable(color: str) -> str:
    """Ink or white, whichever reads over ``color``."""
    return WHITE if _dark(color) else INK
