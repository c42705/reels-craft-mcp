"""Hybrid word-level transcription, retake/filler detection, and source-time mapping."""

from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")

FILLER_WORDS = {
    "es": {"eh", "ehm", "em", "mmm", "mm", "este", "estee", "osea", "ah", "ahh", "umm", "um"},
    "en": {"uh", "um", "umm", "uhh", "erm", "hmm", "mm", "ah"},
}


def normalize_text(text: str) -> str:
    """Lowercase, strip accents and punctuation for robust similarity comparison."""
    nfkd = unicodedata.normalize("NFKD", str(text or "").lower())
    no_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = _PUNCT_RE.sub(" ", no_accents)
    return _SPACE_RE.sub(" ", cleaned).strip()


def apply_asymmetric_padding(
    raw_intervals: List[Tuple[float, float]],
    duration: float,
    *,
    pre_pad: float = 0.06,
    post_pad: float = 0.12,
    merge_gap: float = 0.15,
    min_dur: float = 0.12,
) -> List[Tuple[float, float]]:
    """Apply asymmetric -60ms / +120ms speech padding and merge close intervals."""
    dur = max(0.0, float(duration))
    padded: List[Tuple[float, float]] = []
    for st, en in raw_intervals:
        a_st = max(0.0, float(st) - pre_pad)
        a_en = min(dur, float(en) + post_pad)
        if a_en - a_st >= min_dur:
            padded.append((a_st, a_en))
    if not padded:
        return [(0.0, round(dur, 3))] if dur > 0 else []

    padded.sort(key=lambda x: x[0])
    merged: List[Tuple[float, float]] = [padded[0]]
    for st, en in padded[1:]:
        if st - merged[-1][1] <= merge_gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], en))
        else:
            merged.append((st, en))
    return [(round(st, 3), round(en, 3)) for st, en in merged if en - st >= min_dur]


def _transcribe_elevenlabs_scribe(
    wav_path: Path,
    api_key: str,
    language: str = "es",
    timeout: int = 180,
) -> List[Dict[str, Any]]:
    """Call ElevenLabs Scribe STT API (word-level timestamps) with stdlib multipart."""
    boundary = f"----ReelsCraftBoundary{uuid.uuid4().hex}"
    fields = [
        ("model_id", "scribe_v1"),
        ("timestamps_granularity", "word"),
    ]
    if language and language != "auto":
        fields.append(("language_code", language[:2]))

    parts: List[bytes] = []
    for name, val in fields:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{val}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{wav_path.name}"\r\n'
        f"Content-Type: audio/wav\r\n\r\n".encode("utf-8")
    )
    parts.append(wav_path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/speech-to-text",
        data=body,
        headers={
            "xi-api-key": api_key,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    words: List[Dict[str, Any]] = []
    for item in data.get("words") or []:
        if item.get("type") and item.get("type") != "word":
            continue
        txt = str(item.get("text") or "").strip()
        if not txt:
            continue
        st = float(item.get("start") or 0.0)
        en = max(st + 0.02, float(item.get("end") or (st + 0.1)))
        words.append({"word": txt, "start": round(st, 3), "end": round(en, 3)})
    return words


def _transcribe_deepgram_nova(
    wav_path: Path,
    api_key: str,
    language: str = "es",
    timeout: int = 180,
) -> List[Dict[str, Any]]:
    """Call Deepgram Nova-3 API with native word-level timestamps."""
    qs = {
        "model": "nova-3",
        "smart_format": "true",
        "punctuate": "true",
    }
    if language and language != "auto":
        qs["language"] = language[:2]
    else:
        qs["detect_language"] = "true"
    url = "https://api.deepgram.com/v1/listen?" + urllib.parse.urlencode(qs)

    req = urllib.request.Request(
        url,
        data=wav_path.read_bytes(),
        headers={
            "Authorization": f"Token {api_key}",
            "Content-Type": "audio/wav",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    channels = (data.get("results") or {}).get("channels") or []
    alts = (channels[0].get("alternatives") or []) if channels else []
    raw_words = (alts[0].get("words") or []) if alts else []
    words: List[Dict[str, Any]] = []
    for item in raw_words:
        txt = str(item.get("punctuated_word") or item.get("word") or "").strip()
        if not txt:
            continue
        st = float(item.get("start") or 0.0)
        en = max(st + 0.02, float(item.get("end") or (st + 0.1)))
        words.append({"word": txt, "start": round(st, 3), "end": round(en, 3)})
    return words


def _words_from_segments(segments, min_probability: float = 0.0) -> List[Dict[str, Any]]:
    """Flatten faster-whisper segments into {"word","start","end"} dicts."""
    words: List[Dict[str, Any]] = []
    for seg in segments:
        for w in seg.words or []:
            prob = getattr(w, "probability", None)
            if min_probability and prob is not None and prob < min_probability:
                continue
            raw = str(w.word or "")
            txt = raw.strip()
            if not txt:
                continue
            st = float(w.start or 0.0)
            en = max(st + 0.02, float(w.end or (st + 0.1)))
            if words and (not raw.startswith(" ") or txt[0] in "-%"):  # "100" + " %", "top" + " -tier"
                words[-1] = {"word": words[-1]["word"] + txt, "start": words[-1]["start"], "end": round(en, 3)}
                continue
            words.append({"word": txt, "start": round(st, 3), "end": round(en, 3)})
    return words


def find_unheard_gaps(words, samples, sample_rate, min_gap: float = 0.8) -> List[Tuple[float, float]]:
    """Return (start, end) file-time holes where loud speech was transcribed as nothing.

    A hole is a stretch between two consecutive words (or before the first / after the
    last one) that lasts at least min_gap seconds and contains >= 0.25 s of 20 ms frames
    louder than (median RMS dB of the word frames, minus 15 dB). Plain silence is skipped.
    """
    import numpy as np

    if not words:
        return []
    samples = np.asarray(samples, dtype=np.float32)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    n = samples.size
    frame_len = max(1, int(round(float(sample_rate) * 0.020)))
    num_frames = n // frame_len
    if num_frames == 0:
        return []
    framed = samples[: num_frames * frame_len].reshape(num_frames, frame_len)
    rms = np.sqrt(np.mean(framed * framed, axis=1))
    db = 20.0 * np.log10(rms + 1e-9)
    frame_sec = frame_len / float(sample_rate)
    frame_mid = (np.arange(num_frames) + 0.5) * frame_sec

    covered = np.zeros(num_frames, dtype=bool)
    for w in words:
        covered |= (frame_mid >= float(w["start"])) & (frame_mid <= float(w["end"]))
    if not covered.any():
        return []
    loud = db > (np.median(db[covered]) - 15.0)

    ordered = sorted(words, key=lambda w: float(w["start"]))
    duration = n / float(sample_rate)
    gaps: List[Tuple[float, float]] = [(0.0, float(ordered[0]["start"]))]
    for a, b in zip(ordered, ordered[1:]):
        gaps.append((float(a["end"]), float(b["start"])))
    gaps.append((float(ordered[-1]["end"]), duration))

    holes: List[Tuple[float, float]] = []
    for st, en in gaps:
        if en - st < min_gap:
            continue
        inside = (frame_mid >= st) & (frame_mid < en)
        loud_sec = float(np.count_nonzero(inside & loud)) * frame_sec
        if loud_sec >= 0.25:
            holes.append((round(st, 3), round(en, 3)))
    return holes


def merge_gap_words(words, gap, found) -> List[Dict[str, Any]]:
    """Insert re-transcribed words that fall inside a hole, dropping edge duplicates."""
    gap_start, gap_end = float(gap[0]), float(gap[1])

    left = right = None
    for w in words:
        en, st = float(w["end"]), float(w["start"])
        if en <= gap_start + 1e-6 and (left is None or en > float(left["end"])):
            left = w
        if st >= gap_end - 1e-6 and (right is None or st < float(right["start"])):
            right = w

    kept: List[Dict[str, Any]] = []
    for w in found:
        st, en = float(w["start"]), float(w["end"])
        if not (gap_start < (st + en) / 2.0 < gap_end):
            continue
        kept.append({"word": w["word"], "start": max(st, gap_start), "end": min(en, gap_end)})
    kept.sort(key=lambda w: w["start"])

    def dup(edge: Dict[str, Any], nb: Dict[str, Any], side: str) -> bool:
        if not nb or not edge:
            return False
        if normalize_text(edge["word"]) != normalize_text(nb["word"]):
            return False
        return (edge["start"] - float(nb["end"]) < 0.3) if side == "left" else (float(nb["start"]) - edge["end"] < 0.3)

    if kept and dup(kept[0], left, "left"):
        kept = kept[1:]
    if kept and dup(kept[-1], right, "right"):
        kept = kept[:-1]

    out: List[Dict[str, Any]] = list(words) + kept
    out.sort(key=lambda w: float(w["start"]))
    return out


def _transcribe_faster_whisper(
    wav_path: Path,
    language: str = "es",
    model_size: str = "small",
) -> List[Dict[str, Any]]:
    """Optional lightweight local CPU fallback using faster-whisper."""
    from faster_whisper import WhisperModel  # type: ignore
    from faster_whisper.audio import decode_audio  # type: ignore

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    lang = None if not language or language == "auto" else language[:2]

    def transcribe(audio, language=lang):
        return model.transcribe(
            audio,
            language=language,
            word_timestamps=True,
            # Silero VAD drops quiet speech (a lowered voice mid-sentence vanished from SOC_666);
            # the silence cut already removes the pauses, so transcribe everything.
            vad_filter=False,
            beam_size=5,
            condition_on_previous_text=False,
        )

    segments, info = transcribe(str(wav_path))
    words = _words_from_segments(segments)

    # The small model can silently skip phrases; re-transcribe short windows around
    # each loud, wordless hole to recover them.
    sample_rate = 16000
    audio = decode_audio(str(wav_path), sampling_rate=sample_rate)
    duration = len(audio) / float(sample_rate)
    for gap_start, gap_end in find_unheard_gaps(words, audio, sample_rate):
        s = max(0.0, gap_start - 3.0)
        e = min(duration, gap_end + 3.0)
        chunk = audio[int(s * sample_rate): int(e * sample_rate)]
        found = _words_from_segments(transcribe(chunk, info.language)[0], min_probability=0.35)
        for w in found:
            w["start"], w["end"] = round(float(w["start"]) + s, 3), round(float(w["end"]) + s, 3)
        words = merge_gap_words(words, (gap_start, gap_end), found)
    return words


MAX_UNHEARD_TRIM = 1.0  # longest untranscribed edge of a speech range that is still treated as silence


def cover_words(
    ranges: List[Tuple[float, float]], words: List[Dict[str, Any]], duration: float, pad_in: float = 0.06, pad_out: float = 0.12,
) -> List[Tuple[float, float]]:
    """Grow the kept ranges so that a silence cut never removes a spoken word."""
    spans = [list(r) for r in ranges]
    for w in words:
        start, end = float(w["start"]), float(w["end"])
        if any(a <= start + 0.02 and end - 0.02 <= b for a, b in spans):
            continue
        lo, hi = max(0.0, start - pad_in), min(duration, end + pad_out)
        near = min(spans, key=lambda s: max(s[0] - hi, lo - s[1]), default=None)
        if near is not None and max(near[0] - hi, lo - near[1]) <= 0.3:
            near[0], near[1] = min(near[0], lo), max(near[1], hi)
        else:
            spans.append([lo, hi])
    merged: List[List[float]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1] + 0.02:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out = []
    for a, b in merged:  # trim leftover silence so joined cuts leave at most 0.35 s
        inside = [w for w in words if a - 0.02 <= float(w["start"]) and float(w["end"]) <= b + 0.02]
        if inside:
            # Only trim short margins: a long margin with no words is speech the
            # transcriber missed (quiet voice), and cutting it loses real content.
            first, last = float(inside[0]["start"]) - 0.1, float(inside[-1]["end"]) + 0.24
            if first - a <= MAX_UNHEARD_TRIM:
                a = max(a, first)
            if b - last <= MAX_UNHEARD_TRIM:
                b = min(b, last)
        out.append((round(a, 3), round(b, 3)))
    return out


def replace_phrase(words: List[Dict[str, Any]], old: str, new: str) -> int:
    """Correct a misheard phrase in place, keeping its time span. Returns how many were replaced."""
    def key(text: str) -> str:
        return normalize_text(text).replace(" ", "")  # "hand-ups" is one word but normalizes to two

    target, fresh, hits, i = [key(w) for w in old.split() if key(w)], new.split(), 0, 0
    if not target or not fresh:
        raise ValueError("Indica el texto que se oyó mal y su corrección")
    while i + len(target) <= len(words):
        if [key(str(w["word"])) for w in words[i:i + len(target)]] != target:
            i += 1
            continue
        start, end = float(words[i]["start"]), float(words[i + len(target) - 1]["end"])
        step = (end - start) / len(fresh)
        words[i:i + len(target)] = [{"word": w, "start": round(start + k * step, 3), "end": round(start + (k + 1) * step, 3)} for k, w in enumerate(fresh)]
        i += len(fresh)
        hits += 1
    return hits


def detect_language(wav_path: Path) -> Tuple[str, float]:
    """Spoken language and its probability, or ("", 0.0) when Whisper is unavailable."""
    try:
        from faster_whisper import WhisperModel  # type: ignore

        _segments, info = WhisperModel("small", device="cpu", compute_type="int8").transcribe(str(wav_path), vad_filter=True)
        return str(info.language), float(info.language_probability)
    except Exception:
        return "", 0.0


def choose_language(requested: str, detected: str, probability: float) -> Tuple[str, str]:
    """Language to transcribe in, plus a warning when the request contradicts the audio."""
    wanted = (requested or "auto").strip().lower()
    sure = bool(detected) and probability >= 0.8
    if wanted == "auto":
        return (detected if sure else "auto"), ""
    if sure and detected != wanted[:2]:
        return wanted, f"Se pidió '{wanted}', pero el audio parece '{detected}' ({probability:.0%}). Usa language=auto o los subtítulos saldrán mal."
    return wanted, ""


def transcribe_words_hybrid(
    wav_path: Path,
    *,
    language: str = "es",
    elevenlabs_key: str = "",
    deepgram_key: str = "",
    allow_local_whisper: bool = True,
) -> Tuple[List[Dict[str, Any]], str]:
    """Hybrid word-level transcriber: ElevenLabs Scribe -> Deepgram -> faster-whisper."""
    el_key = elevenlabs_key or os.environ.get("ELEVENLABS_API_KEY", "")
    dg_key = deepgram_key or os.environ.get("DEEPGRAM_API_KEY", "")

    if el_key:
        try:
            words = _transcribe_elevenlabs_scribe(wav_path, el_key, language=language)
            if words:
                return words, "elevenlabs-scribe"
        except Exception:
            pass

    if dg_key:
        try:
            words = _transcribe_deepgram_nova(wav_path, dg_key, language=language)
            if words:
                return words, "deepgram-nova3"
        except Exception:
            pass

    if allow_local_whisper:
        try:
            words = _transcribe_faster_whisper(wav_path, language=language)
            if words:
                return words, "faster-whisper"
        except Exception:
            pass

    return [], "none"


def segment_text_from_words(
    words: List[Dict[str, Any]],
    source_start: float,
    source_end: float,
) -> str:
    """Return text of all words whose midpoint falls inside [source_start, source_end]."""
    picked = []
    for w in words:
        mid = (float(w["start"]) + float(w["end"])) * 0.5
        if source_start - 0.05 <= mid <= source_end + 0.05:
            picked.append(str(w["word"]))
    return " ".join(picked).strip()


def detect_retakes(
    segments: List[Dict[str, Any]],
    *,
    similarity_threshold: float = 0.80,
    window_sec: float = 15.0,
    min_words: int = 3,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Identify consecutive repeated takes within window_sec; keep the last valid take."""
    if len(segments) < 2:
        return list(segments), []

    discarded_indices: Dict[int, Dict[str, Any]] = {}
    for i in range(len(segments)):
        txt_i = normalize_text(segments[i].get("text", ""))
        if len(txt_i.split()) < min_words:
            continue
        for j in range(i + 1, len(segments)):
            gap = float(segments[j]["sourceStart"]) - float(segments[i]["sourceEnd"])
            if gap > window_sec:
                break
            txt_j = normalize_text(segments[j].get("text", ""))
            if len(txt_j.split()) < min_words:
                continue
            sim = difflib.SequenceMatcher(None, txt_i, txt_j).ratio()
            # Also catch false-start prefix retake (e.g., first 4+ words repeated)
            prefix_match = txt_j.startswith(txt_i) and len(txt_i) >= 12
            if sim >= similarity_threshold or prefix_match:
                discarded_indices[i] = {
                    "supersededBy": segments[j]["id"],
                    "similarity": round(sim, 3),
                    "reason": "prefix_false_start" if prefix_match and sim < similarity_threshold else "retake",
                }
                break

    kept: List[Dict[str, Any]] = []
    retakes: List[Dict[str, Any]] = []
    for idx, seg in enumerate(segments):
        if idx in discarded_indices:
            retakes.append({**seg, **discarded_indices[idx], "targetTrack": "V4_alt"})
        else:
            kept.append(seg)
    return kept, retakes


def detect_fillers(
    words: List[Dict[str, Any]],
    *,
    language: str = "es",
    clean_gap_sec: float = 0.12,
) -> List[Dict[str, Any]]:
    """Detect hesitation fillers in source-time words and mark whether cut is clean."""
    lang = language[:2].lower() if language else "es"
    vocab = FILLER_WORDS.get(lang, FILLER_WORDS["es"])
    found: List[Dict[str, Any]] = []
    for idx, w in enumerate(words):
        norm = normalize_text(w.get("word", ""))
        if norm not in vocab:
            continue
        prev_end = float(words[idx - 1]["end"]) if idx > 0 else 0.0
        next_start = float(words[idx + 1]["start"]) if idx + 1 < len(words) else float(w["end"]) + 1.0
        gap_before = float(w["start"]) - prev_end
        gap_after = next_start - float(w["end"])
        clean_cut = gap_before >= clean_gap_sec or gap_after >= clean_gap_sec
        found.append({
            "word": w["word"],
            "sourceStart": float(w["start"]),
            "sourceEnd": float(w["end"]),
            "cleanCut": clean_cut,
        })
    return found


def map_words_to_timeline(
    words: List[Dict[str, Any]],
    active_segments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Project source-time words onto edited timeline timestamps via active_segments."""
    mapped: List[Dict[str, Any]] = []
    for seg in active_segments:
        s_in = float(seg["sourceStart"])
        s_out = float(seg["sourceEnd"])
        tl_start = float(seg["start"])
        tl_end = float(seg["end"])
        for w in words:
            w_st = float(w["start"])
            w_en = float(w["end"])
            mid = (w_st + w_en) * 0.5
            if s_in - 0.03 <= mid <= s_out + 0.03:
                t_st = max(tl_start, min(tl_end, tl_start + (w_st - s_in)))
                t_en = max(t_st + 0.02, min(tl_end, tl_start + (w_en - s_in)))
                mapped.append({
                    "word": w["word"],
                    "start": round(t_st, 3),
                    "end": round(t_en, 3),
                    "sourceStart": round(w_st, 3),
                    "sourceEnd": round(w_en, 3),
                })
    return mapped
