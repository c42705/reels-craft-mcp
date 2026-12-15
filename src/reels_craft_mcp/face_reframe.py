"""Subject-aware 9:16 video reframing via skin + contrast saliency tracking."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
_TARGET_ASPECT = 9.0 / 16.0
_MIN_DURATION = 0.08
_SAMPLE_WIDTH = 160
_MAX_LINEAR_KEYFRAMES = 32


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _even_int(value: float, minimum: int = 2) -> int:
    return max(minimum, int(round(value / 2.0)) * 2)


def _probe_video(video_path: Path) -> dict[str, Any]:
    """Probe video dimensions, duration, and audio stream presence."""
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    cmd = [
        FFPROBE, "-v", "error",
        "-show_entries", "stream=codec_type,width,height,duration:format=duration",
        "-of", "json", str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {video_path}: {proc.stderr.strip()}")
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v_stream:
        raise RuntimeError(f"No video stream found in {video_path}")
    raw_dur = (data.get("format") or {}).get("duration") or v_stream.get("duration") or 0.0
    return {
        "srcWidth": max(2, int(v_stream.get("width") or 0)),
        "srcHeight": max(2, int(v_stream.get("height") or 0)),
        "duration": max(_MIN_DURATION, float(raw_dur)),
        "hasAudio": any(s.get("codec_type") == "audio" for s in streams),
    }


def _clamp_clip_range(in_sec: float, out_sec: float | None, total_duration: float) -> tuple[float, float]:
    """Clamp [in_sec, out_sec] to [0, total_duration] enforcing >= 0.08s duration."""
    dur = max(_MIN_DURATION, float(total_duration))
    start = max(0.0, min(float(in_sec), dur))
    end = dur if out_sec is None else max(0.0, min(float(out_sec), dur))
    if end - start < _MIN_DURATION:
        if start > dur - _MIN_DURATION:
            start, end = max(0.0, dur - _MIN_DURATION), dur
        else:
            end = min(dur, start + _MIN_DURATION)
    return round(start, 4), max(_MIN_DURATION, round(end - start, 4))


def _compute_crop_size(src_w: int, src_h: int) -> tuple[int, int]:
    """Compute even 9:16 crop dimensions fitting inside src_w x src_h."""
    if (src_w / src_h) > _TARGET_ASPECT:
        crop_h = max(2, (src_h // 2) * 2)
        crop_w = min(max(2, (src_w // 2) * 2), _even_int(crop_h * _TARGET_ASPECT))
    else:
        crop_w = max(2, (src_w // 2) * 2)
        crop_h = min(max(2, (src_h // 2) * 2), _even_int(crop_w / _TARGET_ASPECT))
    return crop_w, crop_h


def _resolve_sample_height(raw_len: int, src_w: int, src_h: int) -> int:
    """Resolve exact RGB24 frame height produced by ffmpeg scale=160:-2."""
    predicted = _even_int(src_h * _SAMPLE_WIDTH / max(1, src_w))
    row_bytes = _SAMPLE_WIDTH * 3
    for cand in (predicted, max(2, predicted - 2), predicted + 2):
        if raw_len % (cand * row_bytes) == 0:
            return cand
    return predicted


def _sample_rgb_frames(
    video_path: Path,
    start_sec: float,
    duration: float,
    src_w: int,
    src_h: int,
    sample_fps: float,
) -> list[tuple[float, np.ndarray]]:
    """Sample scaled RGB24 frames via ffmpeg, falling back to 1 frame on short clips."""
    fps = max(0.1, float(sample_fps))
    base = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_sec:.3f}", "-t", f"{duration:.3f}", "-i", str(video_path),
    ]
    raw_flags = ["-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    proc = subprocess.run(
        base + ["-vf", f"fps={fps:.4f},scale={_SAMPLE_WIDTH}:-2"] + raw_flags,
        capture_output=True, timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg frame sampling failed: {proc.stderr.decode('utf-8', errors='replace').strip()}")

    raw, used_fallback = proc.stdout, False
    if not raw:
        used_fallback = True
        fb = subprocess.run(base + ["-frames:v", "1", "-vf", f"scale={_SAMPLE_WIDTH}:-2"] + raw_flags, capture_output=True, timeout=30)
        if fb.returncode == 0:
            raw = fb.stdout
    if not raw:
        return []

    sample_h = _resolve_sample_height(len(raw), src_w, src_h)
    frame_bytes = _SAMPLE_WIDTH * sample_h * 3
    n_frames = len(raw) // frame_bytes
    frames: list[tuple[float, np.ndarray]] = []
    for idx in range(n_frames):
        buf = np.frombuffer(raw, dtype=np.uint8, count=frame_bytes, offset=idx * frame_bytes)
        t = 0.0 if used_fallback else min(duration, round(idx / fps, 3))
        frames.append((t, buf.reshape((sample_h, _SAMPLE_WIDTH, 3))))
    return frames


def _estimate_subject(
    rgb_frame: np.ndarray,
    detector_fn: Callable[[np.ndarray], float | None] | None = None,
) -> tuple[float, bool]:
    """Return (normalized subject x in [0, 1], whether a real subject was found).

    `found` is True only for a detector hit or a skin-tone subject. The contrast
    fallback always returns a point, so it reports found=False: slides and
    graphics are not people.
    """
    if detector_fn is not None:
        detected = detector_fn(rgb_frame)
        if detected is not None and not isinstance(detected, bool):
            val = float(detected)
            if math.isfinite(val):
                return _clamp01(val), True

    arr = np.asarray(rgb_frame, dtype=np.float32)
    if arr.ndim < 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        return 0.5, False
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=-1)
    elif arr.shape[2] < 3:
        return 0.5, False

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    skin_mask = (cb >= 77.0) & (cb <= 127.0) & (cr >= 133.0) & (cr <= 173.0) & (y > 40.0)

    height, width = y.shape
    x_coords = (np.arange(width, dtype=np.float32) + 0.5) / float(width)

    median_luma = float(np.median(y))
    grad_x = np.abs(np.gradient(y, axis=1)) if width > 1 else np.zeros_like(y)
    contrast = np.abs(y - median_luma) + grad_x
    max_contrast = float(np.max(contrast))
    contrast_sal = (contrast / max_contrast) ** 2 if max_contrast > 1e-6 else np.zeros_like(y)
    contrast_cols = contrast_sal.sum(axis=0)
    contrast_sum = float(contrast_cols.sum())
    x_contrast = float((contrast_cols * x_coords).sum() / contrast_sum) if contrast_sum > 1e-6 else None

    skin_count = int(skin_mask.sum())
    if skin_count >= max(8, int(0.004 * height * width)):
        skin_cols = skin_mask.astype(np.float32).sum(axis=0)
        x_skin = float((skin_cols * x_coords).sum() / float(skin_count))
        return _clamp01(x_skin if x_contrast is None else (0.8 * x_skin + 0.2 * x_contrast)), True

    return (_clamp01(x_contrast) if x_contrast is not None else 0.5), False


def estimate_subject_center_x(
    rgb_frame: np.ndarray,
    detector_fn: Callable[[np.ndarray], float | None] | None = None,
) -> float:
    """Estimate normalized horizontal subject center in [0.0, 1.0]."""
    return _estimate_subject(rgb_frame, detector_fn)[0]


def analyze_reframe_track(
    video_path: str | Path,
    in_sec: float = 0.0,
    out_sec: float | None = None,
    sample_fps: float = 2.0,
    smooth_alpha: float = 0.25,
    detector_fn: Callable[[np.ndarray], float | None] | None = None,
) -> dict[str, Any]:
    """Analyze a video clip and produce smoothed 9:16 horizontal reframe keyframes."""
    path = Path(video_path)
    probe = _probe_video(path)
    src_w, src_h = int(probe["srcWidth"]), int(probe["srcHeight"])
    start_sec, duration = _clamp_clip_range(in_sec, out_sec, probe["duration"])
    crop_w, crop_h = _compute_crop_size(src_w, src_h)

    samples = _sample_rgb_frames(path, start_sec, duration, src_w, src_h, sample_fps)
    alpha = _clamp01(smooth_alpha)
    keyframes: list[dict[str, float]] = []
    prev_x: float | None = None

    for t, frame in samples:
        raw_x, found = _estimate_subject(frame, detector_fn=detector_fn)
        smoothed = _clamp01(raw_x if prev_x is None else (alpha * raw_x + (1.0 - alpha) * prev_x))
        prev_x = smoothed
        keyframes.append({"time": round(float(t), 3), "xRatio": round(smoothed, 4), "found": found})

    if not keyframes:
        keyframes.append({"time": 0.0, "xRatio": 0.5})

    median_x = round(float(np.median([kf["xRatio"] for kf in keyframes])), 4)
    return {
        "srcWidth": src_w,
        "srcHeight": src_h,
        "cropWidth": crop_w,
        "cropHeight": crop_h,
        "keyframes": keyframes,
        "medianX": median_x,
        "duration": round(duration, 3),
        "hasAudio": bool(probe["hasAudio"]),
    }


def _build_piecewise_x_expr(keyframes: list[dict[str, Any]], median_x: float) -> str:
    """Build FFmpeg escaped piecewise-linear horizontal crop expression."""
    cleaned: list[tuple[float, float]] = []
    for kf in sorted(keyframes, key=lambda item: float(item["time"])):
        t, x = max(0.0, float(kf["time"])), _clamp01(float(kf["xRatio"]))
        if cleaned and t <= cleaned[-1][0]:
            cleaned[-1] = (cleaned[-1][0], x)
        else:
            cleaned.append((t, x))

    if len(cleaned) < 2 or (max(p[1] for p in cleaned) - min(p[1] for p in cleaned)) < 0.03:
        return f"min(iw-ow\\,max(0\\,round((iw-ow)*{_clamp01(median_x):.4f})))"

    segments: list[tuple[float, str]] = []
    for idx in range(len(cleaned) - 1):
        t0, x0 = cleaned[idx]
        t1, x1 = cleaned[idx + 1]
        dx, dt = x1 - x0, t1 - t0
        lerp = f"{x0:.4f}" if abs(dx) < 1e-6 else f"({x0:.4f}+({dx:.4f})*(t-{t0:.3f})/{dt:.3f})"
        segments.append((t1, lerp))
    tail_val = f"{cleaned[-1][1]:.4f}"

    if len(cleaned) <= _MAX_LINEAR_KEYFRAMES:
        ratio_expr = tail_val
        for t_end, lerp in reversed(segments):
            ratio_expr = f"if(lt(t\\,{t_end:.3f})\\,{lerp}\\,{ratio_expr})"
    else:
        nodes: list[tuple[float | None, str]] = segments + [(None, tail_val)]

        def _tree(items: list[tuple[float | None, str]]) -> str:
            if len(items) == 1:
                return items[0][1]
            mid = len(items) // 2
            t_split = items[mid - 1][0]
            assert t_split is not None
            return f"if(lt(t\\,{t_split:.3f})\\,{_tree(items[:mid])}\\,{_tree(items[mid:])})"

        ratio_expr = _tree(nodes)

    if cleaned[0][0] > 1e-6:
        t0, x0 = cleaned[0]
        ratio_expr = f"if(lt(t\\,{t0:.3f})\\,{x0:.4f}\\,{ratio_expr})"
    return f"min(iw-ow\\,max(0\\,round((iw-ow)*({ratio_expr}))))"


def build_reframe_crop_expr(track_info: dict[str, Any], out_w: int = 1080, out_h: int = 1920) -> str:
    """Build FFmpeg -vf filtergraph string for static or animated 9:16 crop."""
    out_w, out_h = int(out_w), int(out_h)
    src_w = max(1, int(track_info.get("srcWidth") or out_w))
    src_h = max(1, int(track_info.get("srcHeight") or out_h))

    if (src_w / src_h) <= (out_w / out_h):
        return f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={out_w}:{out_h},setsar=1"

    keyframes = list(track_info.get("keyframes") or [])
    if "medianX" in track_info:
        median_x = float(track_info["medianX"])
    elif keyframes:
        median_x = float(np.median([float(kf["xRatio"]) for kf in keyframes]))
    else:
        median_x = 0.5

    x_expr = _build_piecewise_x_expr(keyframes, median_x)
    return f"scale=-2:{out_h}:flags=lanczos,crop={out_w}:{out_h}:{x_expr}:0,setsar=1"


def render_reframed_clip(
    video_path: str | Path,
    out_mp4: str | Path,
    in_sec: float = 0.0,
    out_sec: float | None = None,
    out_w: int = 1080,
    out_h: int = 1920,
    sample_fps: float = 2.0,
    smooth_alpha: float = 0.25,
) -> dict[str, Any]:
    """Analyze subject motion and render a reframed 9:16 MP4 clip via ffmpeg."""
    track = analyze_reframe_track(
        video_path, in_sec=in_sec, out_sec=out_sec, sample_fps=sample_fps, smooth_alpha=smooth_alpha
    )
    crop_expr = build_reframe_crop_expr(track, out_w=out_w, out_h=out_h)
    out_path = Path(out_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    start_sec = max(0.0, float(in_sec))
    duration = max(_MIN_DURATION, float(track["duration"]))
    src_path = Path(video_path)
    if start_sec > 0.0 and src_path.is_file():
        probe = _probe_video(src_path)
        start_sec, duration = _clamp_clip_range(in_sec, out_sec, probe["duration"])

    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_sec:.3f}", "-t", f"{duration:.3f}", "-i", str(video_path),
        "-vf", crop_expr,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
    ]
    cmd += ["-c:a", "aac", "-b:a", "192k"] if track.get("hasAudio") else ["-an"]
    cmd.append(str(out_path))

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg render failed: {proc.stderr.strip()}")

    return {
        "ok": True,
        "path": str(out_path),
        "duration": track["duration"],
        "width": int(out_w),
        "height": int(out_h),
        "keyframes": track["keyframes"],
        "cropExpr": crop_expr,
    }
