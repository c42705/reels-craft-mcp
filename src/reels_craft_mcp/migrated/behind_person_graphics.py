#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""behind_person_graphics — Tipografía XXL transparente para ir DETRÁS de la persona.

Genera un overlay `.mov` con canal alfa (`qtrle`, `pix_fmt=argb`) con titulares
animados pensados para colocarse en el tercio de cabeza/hombros (`y_ratio`),
de modo que la silueta recortada de la persona (capa alfa superior) tape parte
del texto y quede el efecto "texto detrás de la cabeza".

Ticket: RS-403.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont

_MIN_SIZE = 88
_MAX_SIZE = 156
_DEFAULT_TEXT = "MOTION"


def _font(size: int):
    for cand in (
        Path(__file__).resolve().parent / "fonts" / "Inter-ExtraBold.otf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ):
        if cand.is_file():
            try:
                return ImageFont.truetype(str(cand), size=max(10, int(size)))
            except Exception:
                pass
    return ImageFont.load_default()


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return max(0, bbox[2] - bbox[0])


def _wrap_two_lines(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> Optional[List[str]]:
    words = str(text or "").split()
    if not words:
        return None
    lines: List[str] = []
    cur = ""
    for word in words:
        cand = (cur + " " + word).strip()
        if not cur:
            cur = cand
            continue
        if _text_width(draw, cand, font) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = word
            if len(lines) >= 2:
                return None
    if cur:
        lines.append(cur)
    return lines if len(lines) <= 2 else None


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def compute_headline_layout(
    text: str, width: int = 1080, height: int = 1920, y_ratio: float = 0.24
) -> dict:
    """Ajusta el titular a ≤2 líneas con el mayor tamaño de fuente que encaje."""
    txt = str(text or "").strip() or _DEFAULT_TEXT
    max_w = int(width * 0.86)
    draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))

    chosen_size = _MIN_SIZE
    chosen_lines: Optional[List[str]] = None
    for size in range(_MAX_SIZE, _MIN_SIZE - 1, -2):
        lines = _wrap_two_lines(draw, txt, _font(size), max_w)
        if lines:
            chosen_size, chosen_lines = size, lines
            break

    if chosen_lines is None:
        words = txt.split()
        mid = max(1, len(words) // 2)
        chosen_lines = [" ".join(words[:mid]), " ".join(words[mid:])][:2]

    font = _font(chosen_size)
    line_h = int(chosen_size * 1.12)
    widths = [_text_width(draw, line, font) for line in chosen_lines]
    box_w = max(widths) if widths else 0
    box_h = line_h * len(chosen_lines)
    y = int(height * y_ratio)
    return {
        "text": txt,
        "lines": chosen_lines,
        "fontSize": int(chosen_size),
        "lineHeight": line_h,
        "box": {"x": (width - box_w) // 2, "y": y, "width": box_w, "height": box_h},
        "centerX": width // 2,
        "y": y,
    }


def _draw_frame(
    layout: dict, width: int, height: int, p: float,
    accent: str, text_color: str, glow_color: str, style: str,
) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    font = _font(layout["fontSize"])
    line_h = layout["lineHeight"]
    center_x = layout["centerX"]

    enter = _ease_out_cubic(min(1.0, p / 0.18))
    alpha = int(255 * enter)
    y_off = int((1.0 - enter) * 44)
    float_y = int(math.sin(p * math.pi * 2.0) * 6)
    base_y = layout["y"] + y_off + float_y

    def _fill(color: str, a: int):
        from PIL import ImageColor
        r, g, b = ImageColor.getrgb(color)
        return (r, g, b, max(0, min(255, a)))

    for idx, line in enumerate(layout["lines"]):
        lw = _text_width(draw, line, font)
        x = center_x - lw // 2
        y = base_y + idx * line_h
        # Halo/glow oscuro (varias pasadas desplazadas) para legibilidad sobre video.
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (3, 3), (-3, -3)):
            draw.text((x + dx, y + dy), line, font=font, fill=_fill(glow_color, int(alpha * 0.55)))
        draw.text((x, y), line, font=font, fill=_fill(text_color, alpha))

    # Barra de acento bajo el bloque (refuerza el estilo).
    bar_w = int(min(layout["box"]["width"], width * 0.5) * enter)
    bar_y = base_y + len(layout["lines"]) * line_h + 10
    draw.rounded_rectangle(
        [center_x - bar_w // 2, bar_y, center_x + bar_w // 2, bar_y + 12],
        radius=6, fill=_fill(accent, alpha),
    )
    _ = style  # "reveal_slide" es el único estilo por ahora.
    return img


def render_behind_headline_mov(
    text: str,
    out_mov,
    *,
    duration: float = 3.2,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    accent: str = "#B2DD4C",
    text_color: str = "#FFFFFF",
    glow_color: str = "#0B1120",
    y_ratio: float = 0.24,
    style: str = "reveal_slide",
) -> Path:
    """Renderiza el titular animado a un `.mov` transparente (`qtrle/argb`)."""
    out = Path(out_mov).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)

    layout = compute_headline_layout(text, width, height, y_ratio)
    n_frames = max(6, int(round(max(0.1, float(duration)) * max(1, int(fps)))))
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{int(width)}x{int(height)}", "-framerate", str(max(1, int(fps))),
        "-i", "pipe:0",
        "-c:v", "qtrle", "-pix_fmt", "argb",
        str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for frame_idx in range(n_frames):
            p = frame_idx / max(1, n_frames - 1)
            frame = _draw_frame(layout, width, height, p, accent, text_color, glow_color, style)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
    except Exception:
        proc.kill()
        raise
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    if proc.stderr is not None:
        proc.stderr.close()
    if proc.wait() != 0 or not out.is_file():
        raise RuntimeError(f"ffmpeg qtrle falló: {stderr[-300:]}")
    return out


__all__ = ["compute_headline_layout", "render_behind_headline_mov"]
