"""Reels Craft MCP: AI video workflows and ArtCraft (FilmCraft/EffectCraft) bridge."""

from __future__ import annotations

import sys
from pathlib import Path

_PKG_DIR = Path(__file__).resolve().parent
_MIGRATED_DIR = _PKG_DIR / "migrated"
for _p in (str(_PKG_DIR), str(_MIGRATED_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

__version__ = "0.1.0"
