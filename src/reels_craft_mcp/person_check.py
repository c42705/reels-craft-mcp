"""Person detection via YuNet face detector — framing recommendation for raw video."""

from __future__ import annotations

import json
import statistics
import subprocess
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_VENV_PYTHON = _REPO_ROOT / "tools" / "vision" / ".venv" / "bin" / "python"
_DETECT_SCRIPT = _REPO_ROOT / "tools" / "vision" / "detect_faces.py"
_DEFAULT_MODEL = _REPO_ROOT / "models" / "face_detection_yunet.onnx"


def _venv_python() -> Path:
    if not _VENV_PYTHON.is_file():
        raise RuntimeError(
            f"Vision venv not found. Create it with: "
            f"python3 -m venv {_VENV_PYTHON.parent.parent} && "
            f"{_VENV_PYTHON.parent.parent}/bin/pip install opencv-python-headless numpy"
        )
    return _VENV_PYTHON


def detect_people(
    video: Path,
    in_sec: float | None = None,
    out_sec: float | None = None,
    fps: float = 1.0,
) -> dict[str, Any]:
    """Run face detection on a video segment and return the JSON result."""
    video = Path(video).expanduser().resolve()
    if not video.is_file():
        raise FileNotFoundError(f"Video not found: {video}")

    start = 0.0 if in_sec is None else float(in_sec)
    end = out_sec if out_sec is not None else None

    if end is None:
        # Probe duration via ffprobe
        import shutil
        ffprobe = shutil.which("ffprobe") or "ffprobe"
        probe_cmd = [
            ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video),
        ]
        proc = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=20)
        if proc.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {proc.stderr.strip()}")
        end = float(proc.stdout.strip() or "0")

    cmd = [
        str(_venv_python()), str(_DETECT_SCRIPT),
        "--video", str(video),
        "--in", str(start),
        "--out", str(end),
        "--fps", str(fps),
        "--model", str(_DEFAULT_MODEL),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"Face detection failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def recommend_framing(result: dict[str, Any]) -> dict[str, Any]:
    """Recommend framing mode based on face detection results."""
    frames = int(result.get("frames", 0))
    with_face = int(result.get("withFace", 0))
    samples = result.get("samples") or []

    if frames == 0:
        return {
            "framing": "fit",
            "share": 0.0,
            "medianFaceWidth": 0.0,
            "reason": "No se pudo muestrear ningún fotograma del vídeo.",
        }

    share = with_face / frames

    face_widths = [s["wRatio"] for s in samples if s.get("face")]
    median_face_width = statistics.median(face_widths) if face_widths else 0.0

    if share >= 0.6 and median_face_width >= 0.08:
        return {
            "framing": "person",
            "share": round(share, 4),
            "medianFaceWidth": round(median_face_width, 4),
            "reason": (
                f"Persona detectada en el {share * 100:.0f} % de los fotogramas "
                f"con un ancho medio de cara del {median_face_width * 100:.1f} %. "
                f"Se recomienda encuadre centrado en la persona."
            ),
        }
    elif share < 0.2:
        return {
            "framing": "fit",
            "share": round(share, 4),
            "medianFaceWidth": round(median_face_width, 4),
            "reason": (
                f"Persona detectada solo en el {share * 100:.0f} % de los fotogramas. "
                f"Se recomienda encuadre fit (escalar para que quepa todo el ancho)."
            ),
        }
    else:
        return {
            "framing": "mixed",
            "share": round(share, 4),
            "medianFaceWidth": round(median_face_width, 4),
            "reason": (
                f"Persona detectada en el {share * 100:.0f} % de los fotogramas, "
                f"un valor intermedio. Se recomienda revisar manualmente el encuadre."
            ),
        }


def segment_track(
    result: dict[str, Any],
    seg_start: float,
    seg_end: float,
) -> dict[str, Any]:
    """Extract keyframes for a segment, matching analyze_reframe_track output shape."""
    samples = result.get("samples") or []
    keyframes: list[dict[str, Any]] = []

    for s in samples:
        t = float(s["t"])
        if seg_start <= t <= seg_end:
            kf: dict[str, Any] = {
                "time": round(t - seg_start, 3),
                "xRatio": float(s.get("xRatio", 0.5)),
                "found": bool(s.get("face", False)),
            }
            keyframes.append(kf)

    if not keyframes:
        keyframes.append({"time": 0.0, "xRatio": 0.5, "found": False})

    median_x = round(
        statistics.median([kf["xRatio"] for kf in keyframes]), 4
    )

    return {
        "keyframes": keyframes,
        "medianX": median_x,
    }
