"""AI Sidecar workflows: Raw first-cut, Idea-to-Reel, and Descript transcription."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import OUTPUTS_DIR, load_ai_config, media_url_for, resolve_media_path, sync_migrated_env
import broll_engine as be
import director_engine as de
import earshot_metrics as em
import gemini_engine as ge
import project_manager as pm
import speech_align as sa
import subtitle_layout as sl
import tts_engine as te

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
_RE_SILENCE_START = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_RE_SILENCE_END = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


def _parse_rate(raw: str, default: float = 30.0) -> float:
    text = str(raw or "").strip()
    if "/" in text:
        num, den = text.split("/", 1)
        return float(num or 0) / float(den) if float(den or 0) > 0 else default
    return float(text) if text else default


def probe_media(path: Path) -> Dict[str, Any]:
    """Probe duration, dimensions, fps, codec, VFR, HDR, and audio presence via ffprobe."""
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,color_transfer,color_space:format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=20,
    )
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = float((data.get("format") or {}).get("duration") or 0.0)
    r_fps = _parse_rate(str(v_stream.get("r_frame_rate") or "30/1"), 30.0)
    avg_fps = _parse_rate(str(v_stream.get("avg_frame_rate") or ""), r_fps)
    is_vfr = abs(r_fps - avg_fps) > 0.5 if avg_fps > 0 else False
    transfer = str(v_stream.get("color_transfer") or "").lower()
    is_hdr = transfer in {"arib-std-b67", "smpte2084", "hlg", "pq"}
    return {
        "duration": round(max(0.0, duration), 3),
        "width": int(v_stream.get("width") or 1080),
        "height": int(v_stream.get("height") or 1920),
        "fps": round(max(1.0, avg_fps if avg_fps > 1.0 else r_fps), 2),
        "rFps": round(max(1.0, r_fps), 2),
        "isVfr": is_vfr,
        "colorTransfer": transfer or "sdr",
        "isHdr": is_hdr,
        "videoCodec": str(v_stream.get("codec_name") or "").lower(),
        "hasAudio": has_audio,
    }


def detect_speech_segments(
    src_path: Path,
    duration: float,
    *,
    has_audio: bool = True,
    silence_db: float = -32.0,
    min_silence_dur: float = 0.45,
    pre_pad: float = 0.06,
    post_pad: float = 0.12,
) -> List[Tuple[float, float]]:
    """Detect active speech [start, end] intervals with asymmetric -60ms/+120ms padding."""
    dur = max(0.0, float(duration))
    if dur <= 0.0:
        return []
    if not has_audio or dur < 0.6:
        return [(0.0, round(dur, 3))]

    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(src_path), "-vn", "-af", f"silencedetect=noise={silence_db}dB:d={min_silence_dur}", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )
    silences: List[Tuple[float, float]] = []
    cur_start: Optional[float] = None
    for line in (proc.stderr or "").splitlines():
        if m_st := _RE_SILENCE_START.search(line):
            cur_start = float(m_st.group(1))
        elif (m_en := _RE_SILENCE_END.search(line)) and cur_start is not None:
            silences.append((cur_start, float(m_en.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, dur))
    if not silences:
        return [(0.0, round(dur, 3))]

    raw_active: List[Tuple[float, float]] = []
    cursor = 0.0
    for s_start, s_end in silences:
        if s_start - cursor > 0.12:
            raw_active.append((cursor, s_start))
        cursor = max(cursor, s_end)
    if dur - cursor > 0.12:
        raw_active.append((cursor, dur))
    if not raw_active:
        return [(0.0, round(dur, 3))]
    return sa.apply_asymmetric_padding(raw_active, dur, pre_pad=pre_pad, post_pad=post_pad)


def _words_from_segments(raw_cues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    tokens: List[Dict[str, Any]] = []
    for cue in raw_cues:
        if isinstance(cue.get("words"), list) and cue["words"]:
            for w in cue["words"]:
                txt = str(w.get("word") or w.get("w") or "").strip()
                if txt:
                    tokens.append({"w": txt, "start": float(w["start"]), "end": float(w["end"])})
            continue
        words = [w for w in str(cue.get("text") or "").split() if w.strip()]
        if not words:
            continue
        st = float(cue.get("start") or 0.0)
        en = max(st + 0.1, float(cue.get("end") or (st + 0.5)))
        step = (en - st) / len(words)
        for idx, word in enumerate(words):
            tokens.append({"w": word, "start": round(st + idx * step, 3), "end": round(st + (idx + 1) * step, 3)})
    return tokens


def _format_openreel_cues(raw_cues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    tokens = _words_from_segments(raw_cues)
    if not tokens:
        return []
    out: List[Dict[str, Any]] = []
    for idx, cue in enumerate(sl.group_word_cues(tokens)):
        words_fmt = [{"word": str(w["w"]), "start": float(w["start"]), "end": float(w["end"])} for w in (cue.get("words") or [])]
        out.append({
            "id": f"cue_{idx + 1:03d}",
            "start": float(cue["start"]),
            "end": float(cue["end"]),
            "text": str(cue["text"]),
            "lines": cue.get("lines") or [str(cue["text"])],
            "words": words_fmt,
        })
    return out


def _offline_fallback_cues(segments: List[Tuple[float, float]], fallback_text: str = "") -> List[Dict[str, Any]]:
    text = str(fallback_text or "").strip()
    if text:
        words = text.split()
        total_dur = sum(max(0.1, en - st) for st, en in segments) or 1.0
        step = total_dur / max(1, len(words))
        cursor, raw = 0.0, []
        for idx in range(0, len(words), 5):
            chunk = words[idx:idx + 5]
            st = round(cursor, 3)
            en = round(min(total_dur, cursor + len(chunk) * step), 3)
            raw.append({"start": st, "end": max(st + 0.2, en), "text": " ".join(chunk)})
            cursor = en
        return raw

    raw, t_cursor = [], 0.0
    for idx, (st, en) in enumerate(segments):
        dur = max(0.2, en - st)
        raw.append({"start": round(t_cursor, 3), "end": round(t_cursor + dur, 3), "text": f"Speech segment {idx + 1}"})
        t_cursor += dur
    return raw


def _transcribe_wav_chunked(
    wav_path: Path,
    duration: float,
    language: str,
    *,
    use_gemini: bool = True,
    chunk_sec: float = 25.0,
) -> Tuple[List[Dict[str, Any]], str]:
    if not (use_gemini and ge.is_configured()):
        return [], "offline-fallback"
    try:
        if duration <= chunk_sec:
            cues = ge.transcribe_audio_with_gemini(wav_path, duration, language=language)
            if cues:
                return cues, "gemini"
        else:
            all_cues: List[Dict[str, Any]] = []
            offset, idx = 0.0, 0
            with tempfile.TemporaryDirectory() as tmpd:
                while offset < duration - 0.05:
                    cdur = min(chunk_sec, duration - offset)
                    chunk_wav = Path(tmpd) / f"chunk_{idx:03d}.wav"
                    subprocess.run(
                        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{offset:.3f}", "-t", f"{cdur:.3f}",
                         "-i", str(wav_path), "-ar", "16000", "-ac", "1", str(chunk_wav)],
                        check=True, timeout=60,
                    )
                    for c in ge.transcribe_audio_with_gemini(chunk_wav, cdur, language=language):
                        all_cues.append({"start": round(float(c["start"]) + offset, 3), "end": round(float(c["end"]) + offset, 3), "text": c["text"]})
                    offset += cdur
                    idx += 1
            if all_cues:
                return all_cues, "gemini"
    except Exception:
        pass
    return [], "offline-fallback"


def _extract_clean_full_audio(src_path: Path, orig_dur: float, out_wav: Path, has_audio: bool) -> None:
    """Emit full-length cleaned/normalized speech WAV aligned 1:1 with source time."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if not has_audio:
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
             "anullsrc=channel_layout=stereo:sample_rate=48000", "-t", f"{max(0.1, orig_dur):.3f}",
             "-c:a", "pcm_s16le", str(out_wav)],
            check=True, timeout=60,
        )
        return
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src_path), "-vn",
         "-af", "highpass=f=80,afftdn=nf=-25,loudnorm=I=-14:TP=-1.5:LRA=11",
         "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True, timeout=180,
    )


def run_raw_workflow(video_rel_or_path: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Raw first-cut: asymmetric silence cut, 1:1 source-aligned voice WAV, hybrid word alignment, retakes."""
    cfg = sync_migrated_env(load_ai_config())
    opts = options or {}
    src_path = resolve_media_path(video_rel_or_path)
    if not src_path.is_file():
        raise FileNotFoundError(f"Video not found: {video_rel_or_path}")

    project_dir = Path(str(opts["projectDir"])).expanduser().resolve() if opts.get("projectDir") else None
    manifest: Optional[Dict[str, Any]] = pm.load_manifest(project_dir) if (project_dir and (project_dir / "edit_manifest.json").is_file()) else None
    voice_dir = (project_dir / (manifest or {}).get("layout", pm.DEFAULT_LAYOUT)["voice"]) if project_dir else OUTPUTS_DIR

    info = probe_media(src_path)
    orig_dur = float(info["duration"])
    raw_ranges = detect_speech_segments(
        src_path, orig_dur, has_audio=bool(info["hasAudio"]),
        silence_db=float(opts.get("silenceDb", -32.0)), min_silence_dur=float(opts.get("minSilenceDur", 0.45)),
    )

    voice_wav = voice_dir / ("voice_clean_full.wav" if project_dir else f"raw_{src_path.stem}_{int(time.time() * 1000)}_full.wav")
    _extract_clean_full_audio(src_path, orig_dur, voice_wav, bool(info["hasAudio"]))
    metrics = em.analyze_audio_ebur128(voice_wav)
    health = em.evaluate_audio_health(metrics)

    # Transcribe the untouched source audio: the denoised voice WAV (afftdn) erases a
    # lowered voice, and the transcriber then misses whole phrases. Same 1:1 timing.
    asr_wav = voice_wav.with_name(voice_wav.stem + "_asr16k.wav")
    if info["hasAudio"]:
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src_path), "-vn",
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(asr_wav)],
            check=True, timeout=180,
        )
    else:
        asr_wav = voice_wav
    language, language_warning = sa.choose_language(str(opts.get("language") or "auto"), *sa.detect_language(asr_wav))
    source_words, transcriber_used = sa.transcribe_words_hybrid(
        asr_wav, language=language,
        elevenlabs_key=str(cfg.get("elevenlabsApiKey") or ""),
        deepgram_key=str(cfg.get("deepgramApiKey") or ""),
    )
    if asr_wav != voice_wav:
        asr_wav.unlink(missing_ok=True)
    if not source_words and bool(opts.get("useGemini", True)):
        gem_cues, transcriber_used = _transcribe_wav_chunked(voice_wav, orig_dur, language, use_gemini=True)
        source_words = [{"word": w["w"], "start": w["start"], "end": w["end"]} for w in _words_from_segments(gem_cues)]

    raw_ranges = sa.cover_words(raw_ranges, source_words, orig_dur)
    raw_segments: List[Dict[str, Any]] = []
    for idx, (src_in, src_out) in enumerate(raw_ranges):
        raw_segments.append({
            "id": f"seg_{idx + 1:03d}", "sourceStart": src_in, "sourceEnd": src_out,
            "duration": round(max(0.05, src_out - src_in), 3),
            "text": sa.segment_text_from_words(source_words, src_in, src_out),
        })

    kept_segs, retakes = sa.detect_retakes(raw_segments) if bool(opts.get("detectRetakes", True)) else (raw_segments, [])
    segments: List[Dict[str, Any]] = []
    t_cursor = 0.0
    for seg in kept_segs:
        seg_dur = float(seg["duration"])
        segments.append({**seg, "start": round(t_cursor, 3), "end": round(t_cursor + seg_dur, 3)})
        t_cursor = round(t_cursor + seg_dur, 3)

    active_dur = round(t_cursor, 3)
    fillers = sa.detect_fillers(source_words, language=language) if source_words else []
    tl_words = sa.map_words_to_timeline(source_words, segments) if source_words else []
    if tl_words:
        cues = _format_openreel_cues([{"words": tl_words, "start": tl_words[0]["start"], "end": tl_words[-1]["end"]}])
    elif opts.get("fallbackText"):
        cues = _format_openreel_cues(_offline_fallback_cues([(s["sourceStart"], s["sourceEnd"]) for s in segments], str(opts.get("fallbackText") or "")))
    else:
        cues = []

    if project_dir and manifest is not None:
        manifest.setdefault("source", {})["mediaInfo"] = info
        manifest["audio"] = {"voiceCleanFull": pm._rel_if_inside(project_dir, voice_wav) or str(voice_wav), "health": {"metrics": metrics, **health}}
        manifest.update(language=language, segments=segments, retakes=retakes)
        manifest["fillers"] = fillers
        manifest["words"] = source_words
        manifest["cues"] = cues
        pm.save_manifest(project_dir, manifest)

    return {
        "ok": True, "workflow": "raw", "source": str(src_path), "mediaInfo": info,
        "videoCodec": info.get("videoCodec"), "voiceCleanFullPath": str(voice_wav),
        "normalizedAudioPath": str(voice_wav), "duration": active_dur, "originalDuration": orig_dur,
        "removedSec": round(max(0.0, orig_dur - active_dur), 3),
        "segments": segments, "retakes": retakes, "fillers": fillers,
        "words": source_words, "cues": cues, "audioHealth": {"metrics": metrics, **health},
        "language": language, "languageWarning": language_warning, "transcriber": transcriber_used,
        "manifestPath": str(project_dir / "edit_manifest.json") if (project_dir and manifest is not None) else None,
    }


def run_idea_workflow(prompt_or_script: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Plan an editable OpenReel timeline from a prompt or script via director/TTS/B-roll."""
    sync_migrated_env()
    opts = options or {}
    text = str(prompt_or_script or "").strip()
    if not text:
        raise ValueError("prompt_or_script cannot be empty.")

    brief: Dict[str, Any] = {
        "topic": text,
        "platform": str(opts.get("platform") or "tiktok"),
        "language": str(opts.get("language") or "es"),
        "tone": str(opts.get("tone") or "storytelling"),
        "duration": float(opts.get("duration") or 20.0),
        "voice": str(opts.get("voice") or "es-ES-AlvaroNeural"),
    }
    if "\n" in text or len(text.split()) > 25:
        brief["script"] = text

    graph = de.plan(brief, opts)
    scenes = graph.get("scenes") or []
    script_text = str(graph.get("script") or text)
    voice_path, voice_url, tts_warning = None, None, None
    raw_cues: List[Dict[str, Any]] = []

    if opts.get("generateVoice", True) and not opts.get("skipTts", False):
        try:
            tts_out = OUTPUTS_DIR / f"idea_voice_{int(time.time() * 1000)}.mp3"
            tts_res = te.synthesize_speech(script_text, voice=brief["voice"], output_path=tts_out)
            if tts_res.get("ok") and tts_res.get("audio_path"):
                vp = Path(tts_res["audio_path"])
                voice_path, voice_url = str(vp), media_url_for(vp)
                raw_cues = tts_res.get("cues") or []
            else:
                tts_warning = str(tts_res.get("error") or "TTS synthesis skipped.")
        except Exception as exc:
            tts_warning = f"TTS fallback (offline): {exc}"

    if not raw_cues:
        for sc in scenes:
            copy = sc.get("copy") or {}
            sc_txt = str(copy.get("text") or copy.get("title") or "").strip()
            if sc_txt:
                raw_cues.append({"start": float(sc.get("start") or 0.0), "end": float(sc.get("end") or 1.0), "text": sc_txt})
    cues = _format_openreel_cues(raw_cues)

    broll_clips: List[Dict[str, Any]] = []
    if opts.get("fetchBroll", True) and not opts.get("skipBroll", False):
        for sc in scenes:
            vis = sc.get("visual") or {}
            query = str(vis.get("searchQuery") or vis.get("prompt") or brief["topic"])[:80]
            try:
                items = (be.search_broll_media(query, provider="auto", media_type="all", count=1) or {}).get("items") or []
                if items:
                    broll_clips.append({"sceneId": sc.get("id"), "query": query, **items[0]})
            except Exception:
                continue

    duration = round(float(scenes[-1]["end"]) if scenes else brief["duration"], 3)
    return {
        "ok": True,
        "workflow": "idea",
        "planner": graph.get("planner", "offline"),
        "title": graph.get("title") or brief["topic"][:60],
        "script": script_text,
        "scenes": scenes,
        "voicePath": voice_path,
        "voiceUrl": voice_url,
        "ttsWarning": tts_warning,
        "cues": cues,
        "brollClips": broll_clips,
        "duration": duration,
        "timeline": {
            "duration": duration,
            "canvas": graph.get("canvas") or {"width": 1080, "height": 1920, "fps": 30},
            "tracks": [
                {"id": "v1", "type": "video", "name": "Visual Scenes", "clips": scenes},
                {"id": "a1", "type": "audio", "name": "Voiceover", "clips": ([{"id": "vo_01", "src": voice_url, "start": 0.0, "end": duration}] if voice_url else [])},
            ],
            "subtitles": cues,
        },
    }


def run_descript_transcribe(video_path: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return word-level Descript transcript for text-based clip trimming."""
    sync_migrated_env()
    opts = options or {}
    src = resolve_media_path(video_path)
    if not src.is_file():
        raise FileNotFoundError(f"Media not found: {video_path}")

    info = probe_media(src)
    duration = max(0.2, float(info["duration"]))
    language, language_warning = str(opts.get("language") or "auto"), ""
    use_gemini = bool(opts.get("useGemini", True))

    with tempfile.TemporaryDirectory() as tmpd:
        wav_path = Path(tmpd) / "transcript_16k.wav"
        source_words: List[Dict[str, Any]] = []
        if info["hasAudio"]:
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vn", "-ar", "16000", "-ac", "1", str(wav_path)],
                check=True, timeout=90,
            )
            cfg = load_ai_config()
            language, language_warning = sa.choose_language(language, *sa.detect_language(wav_path))
            source_words, used = sa.transcribe_words_hybrid(
                wav_path, language=language,
                elevenlabs_key=str(cfg.get("elevenlabsApiKey") or ""),
                deepgram_key=str(cfg.get("deepgramApiKey") or ""),
            )
            if source_words:
                raw_cues = [{"words": source_words, "start": source_words[0]["start"], "end": source_words[-1]["end"]}]
            else:
                raw_cues, used = _transcribe_wav_chunked(wav_path, duration, language, use_gemini=use_gemini)
        else:
            raw_cues, used = [], "none"

    if not raw_cues and opts.get("fallbackText"):
        raw_cues = _offline_fallback_cues([(0.0, duration)], str(opts.get("fallbackText") or ""))
    cues = _format_openreel_cues(raw_cues) if raw_cues else []
    return {
        "ok": True,
        "mediaUrl": media_url_for(src),
        "words": source_words,
        "cues": cues,
        "fullText": " ".join(c["text"] for c in cues).strip(),
        "language": language, "languageWarning": language_warning,
        "duration": round(duration, 3),
        "transcriber": used,
    }
