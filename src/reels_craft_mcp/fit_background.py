"""Fit mode: detect horizontal no-face material and generate blurred background."""

from __future__ import annotations

import shutil
import statistics
import subprocess
from pathlib import Path
from typing import Any

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

W, H = 1080, 1920


def fit_scale_percent(src_w: float) -> float:
    """Scale % so the source width fits exactly into 1080 px."""
    return round(100.0 * W / float(src_w), 2)


def needs_fit(track: dict[str, Any]) -> bool:
    """True when the reframe track shows no meaningful subject motion.

    Returns True if there are no keyframes, all xRatio values are 0.5,
    or the dispersion is very low and the median is near 0.5.
    """
    kfs: list[dict[str, Any]] = track.get("keyframes") or []
    if not kfs:
        return True
    if any("found" in kf for kf in kfs):
        # Explicit signal from face_reframe: fit unless a real subject shows up in >= 20 % of frames.
        share = sum(1 for kf in kfs if kf.get("found")) / len(kfs)
        return share < 0.2
    ratios = [float(kf["xRatio"]) for kf in kfs]
    if all(r == 0.5 for r in ratios):
        return True
    if len(ratios) >= 3:
        stdev = statistics.stdev(ratios)
        median = statistics.median(ratios)
        if stdev < 0.03 and abs(median - 0.5) < 0.02:
            return True
    return False


def make_blur_background(src: Path, out: Path) -> Path:
    """Generate a 1080×1920 blurred background from *src*.  Idempotent.

    Does nothing if *out* already exists and is newer than *src*.
    """
    if out.is_file() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,"
              "crop=1080:1920,boxblur=25:3,eq=brightness=-0.12",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-an",
        str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg blur background failed: {proc.stderr.strip()}")
    return out
