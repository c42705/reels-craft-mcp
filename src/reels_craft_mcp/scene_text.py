"""Wall words of a 3D scene as native FilmCraft text, so anyone can retype, recolour or move them without a render.

The numbers follow ``label`` in ``tools/scene3d/lib/util.js``: the preview draws the words inside the scene and the
final shows them as FilmCraft clips between the background and the presenter.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from reels_craft_mcp.graphic_templates import text_width

FPS, W, H = 30, 1080, 1920
TRACKING, LEADING, LEAD = -0.03, 0.98, 0.03  # em, em, seconds a page shows before its word: defaults of the library
CAP_MIDDLE = 0.364 - 0.04  # em from the middle of a line to its baseline
FONT_LEADING = 1.21  # em between lines when FilmCraft leading is 0
POP = ((0.0, 84.0), (0.1, 101.6), (0.18, 100.0))  # seconds, scale %
STYLES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black"}


def is_native(spec: Dict[str, Any]) -> bool:
    """Words go out as FilmCraft text unless the scene keeps them in 3D (``native: false`` or in front of the presenter)."""
    words = spec.get("words")
    return isinstance(words, dict) and words.get("native", True) is not False and not (words.get("style") or {}).get("front")


def _camera(resolved: Dict[str, Any], t: float) -> Tuple[float, float, float]:
    """(pixels per unit at the presenter's plane, look x, look y) at ``t``; the small sway is left out."""
    camera = resolved.get("camera") or {}
    distance = H / 200 / math.tan(math.radians(camera.get("fov", 30)) / 2)
    before = [k for k in camera.get("keys") or [] if k["at"] <= t] or (camera.get("keys") or [])[:1]
    if not before:
        return 100 * distance / (distance - 0.4), 0.0, 0.0
    pos, look = before[-1].get("pos") or [0, 0, distance], before[-1].get("look") or [0, 0, 0]
    return 100 * distance / max(1.0, pos[2] if len(pos) > 2 else distance), float(look[0]), float(look[1])


def text_clips(resolved: Dict[str, Any], spans: Sequence[Tuple[int, int]]) -> List[Dict[str, Any]]:
    """``{from, to, text, size, position, centre, color, font, style, tracking, leading, pop}`` for every wall page inside ``spans``."""
    words = resolved.get("words") or {}
    style, out = words.get("style") or {}, []
    font = str(style.get("font") or "Inter").split(",")[0].strip(" \"'")
    face = STYLES.get(int(style.get("weight", 900)), "Black")
    tracking = style.get("tracking", TRACKING)
    width, height = style.get("width", W / 200 * 1.88) * 100, style.get("height", 3.4) * 100
    for page in words.get("pages") or []:
        lines, leading = page["lines"], page.get("leading", style.get("leading", LEADING))
        fit = height / len(lines) / leading * 0.92
        size = min((page.get("size") or style.get("size") or fit / 100) * 100, fit)
        widest = max(text_width(line, size, font, face) + tracking * size * len(line) for line in lines)
        if widest > width * 0.97:
            size *= width * 0.97 / widest
        first, last = math.ceil((page["at"] - LEAD) * FPS - 1e-6), math.ceil((page["until"] - LEAD) * FPS - 1e-6)
        scale, look_x, look_y = _camera(resolved, page["at"])
        centre = [W / 2 + (style.get("x", 0) - look_x) * scale, H / 2 - (page.get("y", style.get("y", 6.3)) - look_y) * scale]
        size *= scale / 100
        base = centre[1] - (len(lines) - 1) / 2 * size * leading + CAP_MIDDLE * size + 0.04 * size
        for a, b in spans:
            lo, hi = max(first, a, 0), min(last, b)
            if hi > lo:
                out.append({
                    "from": lo, "to": hi, "text": "\n".join(lines), "size": round(size, 1), "position": [round(centre[0], 1), round(base, 1)],
                    "centre": [round(v, 1) for v in centre], "color": page.get("color", "#FFFFFF"), "font": font, "style": face,
                    "tracking": round(tracking * 1000), "leading": round((leading - FONT_LEADING) * size, 1),
                    "pop": style.get("anim", "pop") == "pop" and lo == first,
                })
    return out
