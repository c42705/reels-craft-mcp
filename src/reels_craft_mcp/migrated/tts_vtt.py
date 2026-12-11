"""
TTS VTT — utilidades de segmentación y parseo de subtítulos (VTT/SRT).

Extraído de `tts_engine.py` (RS-112). `tts_engine.py` re-exporta estos símbolos.
"""

import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List  # noqa: F401

logger = logging.getLogger("reels-studio.tts")


def _split_long_cue(cue: dict, max_chars: int = 36, max_words: int = 6) -> List[dict]:
    """Split a long cue into natural, short subtitle chunks for vertical Reels."""
    text = cue.get("text", "").strip()
    words = text.split()
    if len(text) <= max_chars and len(words) <= max_words:
        return [cue]

    start = float(cue.get("start", 0.0))
    end = float(cue.get("end", start + 4.0))
    total_dur = max(0.4, end - start)
    total_chars = max(1, len(text))

    segments = []
    cur = []
    cur_len = 0
    for w in words:
        w_len = len(w) + (1 if cur else 0)
        if cur and (cur_len + w_len > max_chars or len(cur) >= max_words or cur[-1].endswith((".", ",", ";", "!", "?", ":"))):
            segments.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += w_len

    if cur:
        segments.append(" ".join(cur))

    if not segments:
        return [cue]

    result = []
    cur_t = start
    for idx, seg in enumerate(segments):
        seg_dur = total_dur * (len(seg) / total_chars)
        seg_end = round(cur_t + seg_dur, 3)
        if idx == len(segments) - 1:
            seg_end = end
        result.append({
            "start": round(cur_t, 3),
            "end": round(seg_end, 3),
            "start_cs": int(round(cur_t * 100)),
            "end_cs": int(round(seg_end * 100)),
            "text": seg,
            "lines": [seg],
        })
        cur_t = seg_end
    return result


# Horas opcionales -> soporta `HH:MM:SS.mmm` y `MM:SS.mmm`.
_TIME_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
)


def _hms_to_seconds(hours: str, minutes: str, seconds: str, millis: str) -> float:
    h = int(hours) if hours else 0
    return h * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000.0


def _parse_vtt_to_cues(vtt_text: str) -> List[dict]:
    """Parse VTT subtitle output from edge-tts into structured cue dictionaries."""
    cues = []
    blocks = re.split(r"\n\s*\n", (vtt_text or "").strip())

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        for idx, line in enumerate(lines):
            m = _TIME_RE.search(line)
            if m:
                g = m.groups()
                start_sec = _hms_to_seconds(g[0], g[1], g[2], g[3])
                end_sec = _hms_to_seconds(g[4], g[5], g[6], g[7])
                text = " ".join(lines[idx + 1:])
                # Clean VTT tags like <c.color> or <00:00:01.000>
                text = re.sub(r"<[^>]+>", "", text).strip()
                if text:
                    cues.append({
                        "start": round(start_sec, 3),
                        "end": round(end_sec, 3),
                        "start_cs": int(round(start_sec * 100)),
                        "end_cs": int(round(end_sec * 100)),
                        "text": text,
                        "lines": [text],
                    })
                break

    final_cues = []
    for c in cues:
        final_cues.extend(_split_long_cue(c))
    return final_cues


def _align_audio_with_whisper(audio_path: Path, reference_text: str = "") -> List[dict]:
    """Alinea timestamps y subtítulos ejecutando whisper.cpp sobre el audio generado."""
    whisper_bin = Path(__file__).resolve().parent / "bin" / "whisper-cli"
    models_dir = Path(__file__).resolve().parent / "models"

    if not whisper_bin.is_file() or not models_dir.exists():
        return []

    model = models_dir / "ggml-base.bin"
    if not model.is_file():
        candidates = sorted(models_dir.glob("ggml-*.bin"), key=lambda p: p.stat().st_size)
        if candidates:
            model = candidates[0]
        else:
            return []

    with tempfile.NamedTemporaryFile(suffix="_whisper", delete=False) as f_tmp:
        out_prefix = f_tmp.name

    expected_srt = Path(f"{out_prefix}.srt")
    try:
        cmd = [
            str(whisper_bin),
            "-m", str(model),
            "-f", str(audio_path),
            "-l", "es",
            "-osrt",
            "-of", out_prefix,
            "-ml", "36",
            "-sow",
            "-np",
            "-t", "2",
        ]
        subprocess.run(cmd, capture_output=True, timeout=120)
        if expected_srt.is_file():
            raw = expected_srt.read_text(encoding="utf-8-sig", errors="replace")
            return _parse_vtt_to_cues(raw)
    except Exception as e:
        logger.warning("Fallo en alineación con whisper: %s", e)
    finally:
        for p in (Path(out_prefix), expected_srt):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return []
