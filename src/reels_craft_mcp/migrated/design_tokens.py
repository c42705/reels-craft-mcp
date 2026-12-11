#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""design_tokens — Accesibilidad WCAG, Safe Zones 9:16 y anti-huérfanas.

Módulo desacoplado (solo librería estándar) con utilidades de diseño que
`gemini` integrará en el motor creativo y de render (SPEC-03):

- Contraste WCAG 2.1 y elección automática de color de texto legible.
- Composición RGBA correcta (evita el bug de `ImageDraw.Draw(img, "RGBA")` que
  reemplaza píxeles en lugar de componer con alpha).
- Perfiles de Safe Zones para TikTok / Instagram Reels / YouTube Shorts.
- Detección de invasión de márgenes seguros con caja recortada.
- Limpieza de palabras huérfanas al final de titulares/subtítulos.

Ticket: RS-101.  No depende de ningún otro módulo del proyecto.
"""

from __future__ import annotations

import math
import re
from typing import Dict, Iterable, List, Tuple, Union

RGB = Tuple[int, int, int]
ColorLike = Union[str, RGB, List[int]]

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

# ---------------------------------------------------------------------------
# 1. Color y contraste WCAG 2.1
# ---------------------------------------------------------------------------


def parse_hex_color(color: str) -> RGB:
    """Convierte `#RGB`, `#RRGGBB` o `#RRGGBBAA` (con o sin `#`) a tupla RGB.

    El canal alpha se descarta. Lanza `ValueError` si el formato es inválido.
    """
    if not isinstance(color, str):
        raise ValueError(f"Color hexadecimal inválido: {color!r}")
    match = _HEX_RE.match(color.strip())
    if not match:
        raise ValueError(f"Color hexadecimal inválido: {color!r}")
    raw = match.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    raw = raw[:6]
    return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))


def _coerce_rgb(color: ColorLike) -> RGB:
    """Normaliza un color (hex o secuencia de 3 enteros) a tupla RGB 0..255."""
    if isinstance(color, str):
        return parse_hex_color(color)
    if isinstance(color, (tuple, list)) and len(color) == 3:
        out: List[int] = []
        for channel in color:
            if isinstance(channel, bool) or not isinstance(channel, (int, float)):
                raise ValueError(f"Componente de color inválido: {channel!r}")
            value = int(round(float(channel)))
            if value < 0 or value > 255:
                raise ValueError(f"Componente de color fuera de rango 0..255: {channel!r}")
            out.append(value)
        return (out[0], out[1], out[2])
    raise ValueError(f"Color inválido: {color!r}")


def _linearize(channel: int) -> float:
    cs = channel / 255.0
    if cs <= 0.04045:
        return cs / 12.92
    return ((cs + 0.055) / 1.055) ** 2.4


def relative_luminance(color: ColorLike) -> float:
    """Luminancia relativa WCAG 2.1 (sRGB linealizado) en rango 0.0..1.0."""
    r, g, b = _coerce_rgb(color)
    return 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)


def contrast_ratio(fg: ColorLike, bg: ColorLike) -> float:
    """Ratio de contraste WCAG entre `fg` y `bg`: `(max+0.05)/(min+0.05)`."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def pick_contrast_text(
    bg_color: ColorLike,
    dark: str = "#0B1120",
    light: str = "#FFFFFF",
    min_ratio: float = 4.5,
) -> dict:
    """Elige `dark` o `light` (el de mayor contraste) para texto sobre `bg_color`.

    Devuelve `{"color", "ratio", "passesAA", "passesAAA"}`.
    """
    bg = _coerce_rgb(bg_color)
    dark_ratio = contrast_ratio(dark, bg)
    light_ratio = contrast_ratio(light, bg)
    if dark_ratio >= light_ratio:
        color, ratio = dark, dark_ratio
    else:
        color, ratio = light, light_ratio
    return {
        "color": color,
        "ratio": round(ratio, 4),
        "passesAA": ratio >= min_ratio,
        "passesAAA": ratio >= 7.0,
    }


def composite_rgba(bg_color: ColorLike, fg_color: ColorLike, alpha: float) -> RGB:
    """Compone `fg` sobre `bg` con `alpha` (0.0..1.0) al estilo `alpha_composite`.

    Reemplaza el patrón incorrecto de dibujar RGBA directamente sobre un fondo
    (que perfora la capa en lugar de mezclar).
    """
    bg = _coerce_rgb(bg_color)
    fg = _coerce_rgb(fg_color)
    a = max(0.0, min(1.0, float(alpha)))
    return tuple(int(round(fg[i] * a + bg[i] * (1.0 - a))) for i in range(3))  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# 2. Safe Zones 9:16 (lienzo 1080x1920)
# ---------------------------------------------------------------------------

SAFE_ZONES: Dict[str, Dict[str, object]] = {
    "tiktok": {
        "top": 120,
        "right": 136,
        "bottom": 500,
        "left": 64,
        "overlayBox": (64, 160, 944, 1180),
        "subtitleBandY": (1190, 1344),
    },
    "instagram_reels": {
        "top": 120,
        "right": 120,
        "bottom": 360,
        "left": 64,
        "overlayBox": (64, 160, 960, 1300),
        "subtitleBandY": (1305, 1460),
    },
    "youtube_shorts": {
        "top": 120,
        "right": 128,
        "bottom": 420,
        "left": 64,
        "overlayBox": (64, 160, 952, 1240),
        "subtitleBandY": (1250, 1400),
    },
}


def _safe_rect(platform: str, canvas: Tuple[int, int]) -> Tuple[int, int, int, int]:
    profile = SAFE_ZONES.get(platform)
    if profile is None:
        raise ValueError(f"Plataforma desconocida: {platform!r}")
    width, height = int(canvas[0]), int(canvas[1])
    left = int(profile["left"])  # type: ignore[arg-type]
    top = int(profile["top"])  # type: ignore[arg-type]
    right = width - int(profile["right"])  # type: ignore[arg-type]
    bottom = height - int(profile["bottom"])  # type: ignore[arg-type]
    return (left, top, max(left, right), max(top, bottom))


def check_safe_zone_overlap(
    bbox: Tuple[int, int, int, int],
    platform: str = "tiktok",
    canvas: Tuple[int, int] = (1080, 1920),
) -> dict:
    """Comprueba si `bbox=(x1,y1,x2,y2)` invade los márgenes seguros o el lienzo.

    Devuelve `{"ok", "platform", "violations": [{"side", "overlapPx"}], "clampedBox"}`.
    """
    if not isinstance(bbox, (tuple, list)) or len(bbox) != 4:
        raise ValueError(f"bbox inválido: {bbox!r}")
    x1, y1, x2, y2 = (int(round(float(v))) for v in bbox)
    x1, x2 = min(x1, x2), max(x1, x2)
    y1, y2 = min(y1, y2), max(y1, y2)

    sx1, sy1, sx2, sy2 = _safe_rect(platform, canvas)
    violations: List[dict] = []
    if x1 < sx1:
        violations.append({"side": "left", "overlapPx": sx1 - x1})
    if x2 > sx2:
        violations.append({"side": "right", "overlapPx": x2 - sx2})
    if y1 < sy1:
        violations.append({"side": "top", "overlapPx": sy1 - y1})
    if y2 > sy2:
        violations.append({"side": "bottom", "overlapPx": y2 - sy2})

    clamped = (
        max(x1, sx1),
        max(y1, sy1),
        min(x2, sx2),
        min(y2, sy2),
    )
    return {
        "ok": len(violations) == 0,
        "platform": platform,
        "violations": violations,
        "clampedBox": clamped,
    }


# ---------------------------------------------------------------------------
# 3. Anti-huérfanas (copy)
# ---------------------------------------------------------------------------

ORPHAN_WORDS = {
    "por", "para", "de", "del", "con", "sin", "si", "y", "o", "a", "en",
    "que", "la", "el", "los", "las", "un", "una", "al", "ni", "pero",
    "como", "su", "sus",
}

_TRIM_CHARS = "….,;:!?¡¿\"'()[]-–—"


def _word_core(token: str) -> str:
    return token.strip(_TRIM_CHARS).lower()


def strip_orphan_tail(text: str, max_chars: int = 64) -> str:
    """Recorta `text` sin partir palabras y elimina palabras huérfanas finales.

    - No corta palabras a la mitad (corta en el último espacio dentro del límite).
    - Si el resultado termina en preposición/conjunción huérfana (incluso tras
      puntos suspensivos), la elimina iterativamente.
    """
    s = str(text or "").strip()
    if not s:
        return ""

    if max_chars is not None and max_chars > 0 and len(s) > max_chars:
        cut = s[:max_chars]
        space = cut.rfind(" ")
        if space > 0:
            cut = cut[:space]
        s = cut.strip()

    words = s.split()
    while words and _word_core(words[-1]) in ORPHAN_WORDS:
        words.pop()

    return " ".join(words).strip()


__all__ = [
    "parse_hex_color",
    "relative_luminance",
    "contrast_ratio",
    "pick_contrast_text",
    "composite_rgba",
    "SAFE_ZONES",
    "check_safe_zone_overlap",
    "ORPHAN_WORDS",
    "strip_orphan_tail",
]
