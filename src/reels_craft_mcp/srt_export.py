"""Standard SRT subtitle writer for FilmCraft and EffectCraft imports."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List


def _fmt_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(float(seconds) * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_srt(cues: List[Dict[str, Any]], out_path: Path) -> Path:
    """Serialize cue dicts ({start, end, text, lines?}) into an UTF-8 SRT file."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    blocks: List[str] = []
    idx = 1
    for cue in cues:
        text = "\n".join(cue.get("lines") or []) if cue.get("lines") else str(cue.get("text") or "").strip()
        if not text:
            continue
        start = float(cue.get("start") or 0.0)
        end = max(start + 0.05, float(cue.get("end") or (start + 0.5)))
        blocks.append(f"{idx}\n{_fmt_srt_ts(start)} --> {_fmt_srt_ts(end)}\n{text}")
        idx += 1
    out.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return out
