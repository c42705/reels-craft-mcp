#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""earshot_metrics — Métricas de audio deterministas (ffmpeg ebur128).

Módulo desacoplado (solo stdlib) que parsea la salida Summary de
`ffmpeg -af ebur128=peak=true` para obtener loudness integrado (LUFS), rango de
loudness (LRA) y true peak (dBFS), y evalúa la salud del audio **sin falsos
bloqueos por LRA** (el habla real suele dar `~4.6 LU`).

Ticket: RS-401.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

# Claves públicas de métricas.
_METRIC_KEYS = ("integratedLufs", "loudnessRangeLu", "truePeakDbfs")

_RE_I = re.compile(r"\bI:\s*(-?\d+(?:[.,]\d+)?)\s*LUFS", re.IGNORECASE)
_RE_LRA = re.compile(r"\bLRA:\s*(-?\d+(?:[.,]\d+)?)\s*LU\b", re.IGNORECASE)
_RE_PEAK = re.compile(r"\bPeak:\s*(-?\d+(?:[.,]\d+)?)\s*dBFS", re.IGNORECASE)


def _to_float(raw: str) -> Optional[float]:
    try:
        return float(str(raw).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _last_float(pattern: "re.Pattern[str]", text: str) -> Optional[float]:
    matches = pattern.findall(text or "")
    if not matches:
        return None
    return _to_float(matches[-1])


def parse_ebur128_output(raw_stderr: str) -> dict:
    """Extrae `integratedLufs`, `loudnessRangeLu` y `truePeakDbfs` de la salida ebur128."""
    text = str(raw_stderr or "")
    return {
        "integratedLufs": _last_float(_RE_I, text),
        "loudnessRangeLu": _last_float(_RE_LRA, text),
        "truePeakDbfs": _last_float(_RE_PEAK, text),
    }


def analyze_audio_ebur128(path, timeout: int = 60) -> dict:
    """Ejecuta `ffmpeg -af ebur128=peak=true` sobre `path` y devuelve las métricas."""
    result: Dict[str, Any] = {key: None for key in _METRIC_KEYS}
    result["ok"] = False

    src = Path(path).expanduser()
    if not src.is_file():
        return result

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(src), "-vn",
             "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(1, int(timeout)),
        )
    except Exception:
        return result

    parsed = parse_ebur128_output(proc.stderr or "")
    result.update(parsed)
    result["ok"] = parsed.get("integratedLufs") is not None
    return result


def evaluate_audio_health(
    metrics: dict,
    target_lufs: float = -14.0,
    max_true_peak_db: float = -0.8,
) -> dict:
    """Evalúa la salud del audio: solo bloquea por clipping severo o silencio total."""
    data = metrics if isinstance(metrics, dict) else {}
    integrated = data.get("integratedLufs")
    true_peak = data.get("truePeakDbfs")

    warnings: List[str] = []
    blocking_reasons: List[str] = []

    clipping = isinstance(true_peak, (int, float)) and float(true_peak) > 0.0
    if clipping:
        blocking_reasons.append(
            f"Clipping severo: true peak {float(true_peak):.1f} dBFS > 0.0 dBFS."
        )
    elif isinstance(true_peak, (int, float)) and float(true_peak) > max_true_peak_db:
        warnings.append(
            f"True peak {float(true_peak):.1f} dBFS cerca de 0 (objetivo <= {max_true_peak_db:.1f} dBFS)."
        )

    if isinstance(integrated, (int, float)) and float(integrated) < -55.0:
        blocking_reasons.append(
            f"Silencio total: loudness integrado {float(integrated):.1f} LUFS < -55.0 LUFS."
        )

    loudness_warning = (
        isinstance(integrated, (int, float))
        and (float(integrated) < target_lufs - 8.0 or float(integrated) > target_lufs + 4.0)
    )
    if loudness_warning:
        warnings.append(
            f"Loudness integrado {float(integrated):.1f} LUFS fuera de rango "
            f"(objetivo {target_lufs:.1f} +/- [ -8 / +4 ])."
        )

    # Nota: el LRA bajo (habla real ~4.6 LU) NUNCA bloquea ni avisa como error.
    return {
        "loudnessWarning": bool(loudness_warning),
        "clipping": bool(clipping),
        "warnings": warnings,
        "blockingReasons": blocking_reasons,
    }


__all__ = ["parse_ebur128_output", "analyze_audio_ebur128", "evaluate_audio_health"]
