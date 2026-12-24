"""Text mode: one voice clip per beat, with word timings taken from the real audio."""

from __future__ import annotations

import difflib
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from reels_craft_mcp import edit_plan
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp import speech_align as sa
from reels_craft_mcp.config import load_ai_config, sync_migrated_env

PAD_IN, PAD_OUT = 0.06, 0.12  # SPECS §3.8 B
BEAT_GAP = 0.1


def align_script_words(script: str, heard: List[Dict[str, Any]], duration: float) -> List[Dict[str, Any]]:
    """Give every script word a time, using recognised words as anchors."""
    words = script.split()
    if not words:
        return []
    a, b = [sa.normalize_text(w) for w in words], [sa.normalize_text(str(w["word"])) for w in heard]
    times: List[Optional[List[float]]] = [None] * len(words)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            times[i + k] = [float(heard[j + k]["start"]), float(heard[j + k]["end"])]
    i = 0
    while i < len(words):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(words) and times[j] is None:
            j += 1
        left = times[i - 1][1] if i else (float(heard[0]["start"]) if heard else 0.0)
        right = times[j][0] if j < len(words) else (float(heard[-1]["end"]) if heard else duration)
        right = max(right, left)
        weights = [len(w) + 1 for w in words[i:j]]
        cursor = left
        for k, weight in enumerate(weights):
            step = (right - left) * weight / sum(weights)
            times[i + k] = [cursor, cursor + step]
            cursor += step
        i = j
    return [{"word": w, "start": round(t[0], 3), "end": round(t[1], 3)} for w, t in zip(words, times) if t]


def synthesize_plan_voice(project_dir: str, voice: str = "es-ES-AlvaroNeural", beat_ids: Optional[Iterable[str]] = None, draft: bool = False) -> Dict[str, Any]:
    """Create or replace the voice clips of the approved plan and lay the beats out in time.

    ``draft`` is for ``draft_preview``: the user hears the voice before approving. Building and exporting still need the approval.
    """
    sync_migrated_env()
    from reels_craft_mcp.migrated.tts_engine import synthesize_speech

    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    plan = manifest.get("editPlan") or {}
    if not draft:
        edit_plan.require_approved(plan)
    if plan.get("mode") != "text":
        raise ValueError("synthesize_plan_voice solo se usa en modo texto")
    cfg = load_ai_config()
    out_dir = root / manifest["layout"]["voice"]
    out_dir.mkdir(parents=True, exist_ok=True)
    clips = manifest.setdefault("voiceClips", {})
    wanted = set(beat_ids or [])
    unknown = wanted - {b["id"] for b in plan["beats"]}
    if unknown:
        raise ValueError(f"Beats desconocidos: {', '.join(sorted(unknown))}")
    made = []
    for beat in plan["beats"]:
        bid, current = beat["id"], clips.get(beat["id"])
        fresh = current and current["text"] == beat["text"] and (not draft or current["voice"] == voice) and (root / current["path"]).is_file()
        if fresh and bid not in wanted:
            continue
        raw = out_dir / f".{bid}_tts.mp3"
        res = synthesize_speech(beat["text"], voice=voice, output_path=raw)
        if not res.get("ok"):
            raise RuntimeError(f"Voz del beat {bid}: {res.get('error')}")
        version = int((current or {}).get("version") or 0) + 1
        wav = out_dir / f"{bid}_voz_v{version:03d}.wav"
        subprocess.run(
            [shutil.which("ffmpeg") or "ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", "highpass=f=70,loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "1", str(wav)],
            check=True, timeout=120,
        )
        raw.unlink(missing_ok=True)
        heard, aligner = sa.transcribe_words_hybrid(
            wav, language=str(plan.get("language") or "es"),
            elevenlabs_key=str(cfg.get("elevenlabsApiKey") or ""), deepgram_key=str(cfg.get("deepgramApiKey") or ""),
        )
        words = align_script_words(beat["text"], heard, float(res["duration"]))
        clips[bid] = {
            "path": str(wav.relative_to(root)), "text": beat["text"], "voice": voice, "provider": res.get("provider"),
            "version": version, "words": words, "aligner": aligner if heard else "proporcional",
            "sourceIn": round(max(0.0, words[0]["start"] - PAD_IN), 3),
            "sourceOut": round(min(float(res["duration"]), words[-1]["end"] + PAD_OUT), 3),
        }
        made.append(bid)
    cursor, times = 0.0, {}
    for beat in plan["beats"]:
        clip = clips[beat["id"]]
        length = round((clip["sourceOut"] - clip["sourceIn"] + BEAT_GAP) * 30) / 30
        times[beat["id"]] = {"start": round(cursor, 4), "end": round(cursor + length, 4)}
        cursor += length
    manifest["beatTimes"] = times
    pm.save_manifest(root, manifest)
    return {"ok": True, "generated": made, "duration": round(cursor, 3), "beatTimes": times, "aligners": {k: v["aligner"] for k, v in clips.items()}}


def timeline_words(manifest: Dict[str, Any], beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if manifest["mode"] == "raw":
        return sa.map_words_to_timeline(manifest["words"], manifest["segments"])
    out = []
    for beat in beats:
        clip = manifest["voiceClips"][beat["id"]]
        shift = beat["start"] - clip["sourceIn"]
        out += [{"word": w["word"], "start": round(w["start"] + shift, 3), "end": round(w["end"] + shift, 3)} for w in clip["words"]]
    return out
