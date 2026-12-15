"""Safe-zone definitions for 9:16 vertical video (1080×1920).

The single source of truth lives in :file:`safe_zones.json`.  These helpers
read that file and expose rectangle lookups plus forbidden-zone overlap
detection used by the QA checks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_JSON_PATH = Path(__file__).with_name("safe_zones.json")


def load_zones(preset: str = "universal") -> dict[str, Any]:
    """Return the full safe-zone dictionary for *preset*."""
    with open(_JSON_PATH, encoding="utf-8") as fh:
        data = json.load(fh)
    return data[preset]


def zone(name: str, preset: str = "universal") -> tuple[int, int, int, int]:
    """Return the ``(x1, y1, x2, y2)`` rectangle of a named zone."""
    zones = load_zones(preset)
    for group in ("safe", "forbidden"):
        if name in zones[group]:
            return tuple(zones[group][name])  # type: ignore[return-value]
    raise KeyError(f"Zona desconocida {name!r} en el preset {preset!r}")


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> tuple[int, int]:
    """Return ``(width, height)`` of the intersection of two rects (>= 0)."""
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return w, h


def violations(
    bbox: tuple[int, int, int, int], preset: str = "universal"
) -> list[dict[str, Any]]:
    """List forbidden-zone overlaps for *bbox* ``(x1, y1, x2, y2)``.

    Returns one dict ``{"zone", "overlapPx": [w, h]}`` per forbidden rect the
    bbox intersects with positive area, plus ``{"zone": "canvas"}`` when the
    bbox extends outside the canvas.
    """
    zones = load_zones(preset)
    canvas = tuple(zones["canvas"])
    result: list[dict[str, Any]] = []

    bw = bbox[2] - bbox[0]
    bh = bbox[3] - bbox[1]
    cw, ch = _overlap(bbox, canvas)
    if cw < bw or ch < bh:
        result.append({"zone": "canvas", "overlapPx": [bw, bh]})

    for name, rect in zones["forbidden"].items():
        ow, oh = _overlap(bbox, tuple(rect))
        if ow > 0 and oh > 0:
            result.append({"zone": name, "overlapPx": [ow, oh]})

    return result
