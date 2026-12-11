"""TTS Engine for Reels Studio — fachada de síntesis (RS-112).

La lógica vive en `tts_voices.py` (voces/config/clonación) y `tts_vtt.py`
(subtítulos); este módulo añade la síntesis (edge-tts / Gemini TTS / VoiceStudio)
y re-exporta todos los símbolos de los submódulos (`import tts_engine as te`).
"""

import asyncio
import base64
import json
import logging
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional  # noqa: F401

from tts_voices import (  # noqa: F401
    DATA_DIR,
    VOICE_CACHE_DIR,
    VOICE_CONFIG_FILE,
    CLONED_VOICES_FILE,
    GEMINI_CONFIG_FILE,
    DEFAULT_VOICES,
    ensure_dirs,
    _get_gemini_config,
    list_cloned_voices,
    save_cloned_voice,
    delete_cloned_voice,
    _normalize_audio_for_gemini,
    clone_voice_with_gemini,
    design_voice_with_gemini,
    load_tts_config,
    save_tts_config,
    check_voicestudio_status,
    get_available_voices,
    list_available_voices,
)
from tts_vtt import (  # noqa: F401
    _split_long_cue,
    _parse_vtt_to_cues,
    _align_audio_with_whisper,
)

logger = logging.getLogger("reels-studio.tts")


def _synthesize_with_gemini(
    text: str,
    voice: str,
    output_path: Path,
    style: str = "dynamic and engaging for vertical reels",
) -> List[dict]:
    """Sintetiza voz con Gemini 3.8 Flash TTS (tanto voces clonadas como voces oficiales Gemini)."""
    cfg = _get_gemini_config()
    api_key = cfg.get("apiKey")
    if not api_key:
        raise RuntimeError("No hay API Key de Gemini configurada.")

    clean_voice = voice.replace("gemini:", "").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/interactions?key={api_key}"
    payload = {
        "model": "gemini-3.8-flash-tts",
        "input": [{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": text,
                "annotations": [{
                    "type": "speech_metadata",
                    "style": style,
                }],
            }],
        }],
        "response_format": {"type": "audio"},
        "generation_config": {
            "speech_config": [{"voice": clean_voice}],
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "ReelsStudio/1.0"},
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_msg)
            msg = err_json.get("error", {}).get("message") or err_msg
        except Exception:
            msg = err_msg
        raise RuntimeError(f"Error Gemini TTS: {msg}")

    audio_b64 = None
    for step in data.get("steps", []):
        if step.get("type") == "model_output":
            for c in step.get("content", []):
                if c.get("type") == "audio" and c.get("data"):
                    audio_b64 = c["data"]
                    break

    if not audio_b64:
        raise RuntimeError("Gemini no devolvió audio en la respuesta.")

    wav_bytes = base64.b64decode(audio_b64)
    ffmpeg = shutil.which("ffmpeg")

    if str(output_path).lower().endswith(".mp3") and ffmpeg:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f_wav:
            tmp_wav = Path(f_wav.name)
        try:
            tmp_wav.write_bytes(wav_bytes)
            subprocess.run([
                ffmpeg, "-y", "-i", str(tmp_wav), "-vn", "-b:a", "192k", str(output_path)
            ], check=True, capture_output=True)
        finally:
            if tmp_wav.exists():
                tmp_wav.unlink()
    else:
        output_path.write_bytes(wav_bytes)

    # Alinear subtítulos con whisper
    cues = _align_audio_with_whisper(output_path, text)
    return cues


def _synthesize_with_edge_tts(
    text: str,
    voice: str,
    output_mp3: Path,
    output_vtt: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> dict:
    """Run edge-tts async generator to produce MP3 audio and synchronized VTT subtitles."""
    import edge_tts

    async def _run():
        communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
        sub_maker = edge_tts.SubMaker()
        with open(output_mp3, "wb") as file:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    file.write(chunk["data"])
                elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    sub_maker.feed(chunk)
        with open(output_vtt, "w", encoding="utf-8") as file:
            file.write(sub_maker.get_srt())

    asyncio.run(_run())
    return {"ok": True}


def _synthesize_with_voicestudio(
    text: str,
    voice: str,
    output_path: Path,
    base_url: str = "http://127.0.0.1:3900/v1",
    api_key: str = "local",
) -> dict:
    """Generate audio via VoiceStudio's OpenAI-compatible POST /v1/audio/speech."""
    clean_voice = voice.replace("vs:", "")
    url = f"{base_url.rstrip('/')}/audio/speech"
    payload = {
        "model": "tts-1",
        "voice": clean_voice,
        "input": text,
        "response_format": "mp3",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "ReelsStudio/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        output_path.write_bytes(resp.read())
    return {"ok": True}


def synthesize_speech(
    text: str,
    voice: str = "es-ES-AlvaroNeural",
    output_path: Optional[Path] = None,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> dict:
    """
    Main entry point: Synthesizes speech from script text.
    Returns: {
        "ok": True,
        "audio_path": str,
        "duration": float,
        "cues": list,
        "provider": str,
        "voice": str
    }
    """
    ensure_dirs()
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "El texto del guion está vacío."}

    cfg = load_tts_config()
    voice = voice or cfg.get("default_voice", "es-ES-AlvaroNeural")

    ts = int(time.time() * 1000)
    if not output_path:
        output_path = VOICE_CACHE_DIR / f"speech_{ts}.mp3"
    vtt_path = VOICE_CACHE_DIR / f"speech_{ts}.vtt"

    provider = "edge"
    if voice.startswith("gemini:") or voice.startswith("voice_") or voice.startswith("voicekey_"):
        provider = "gemini"
    elif voice.startswith("vs:"):
        provider = "voicestudio"

    try:
        if provider == "gemini":
            cues = _synthesize_with_gemini(
                text=text,
                voice=voice,
                output_path=output_path,
            )
        elif provider == "voicestudio":
            _synthesize_with_voicestudio(
                text=text,
                voice=voice,
                output_path=output_path,
                base_url=cfg.get("voicestudio_url", "http://127.0.0.1:3900/v1"),
                api_key=cfg.get("voicestudio_api_key", "local"),
            )
            cues = []
        else:
            # Default edge-tts (ultra-fast, zero-GPU server execution)
            _synthesize_with_edge_tts(
                text=text,
                voice=voice,
                output_mp3=output_path,
                output_vtt=vtt_path,
                rate=rate,
                pitch=pitch,
            )
            vtt_content = vtt_path.read_text(encoding="utf-8") if vtt_path.is_file() else ""
            cues = _parse_vtt_to_cues(vtt_content)

        # Probe duration with ffprobe
        duration = 0.0
        ffprobe_bin = shutil.which("ffprobe")
        if ffprobe_bin and output_path.is_file():
            try:
                proc = subprocess.run(
                    [
                        ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(output_path),
                    ],
                    capture_output=True, text=True, timeout=10,
                )
                duration = float(proc.stdout.strip())
            except Exception:
                duration = cues[-1]["end"] if cues else 0.0

        if not cues and duration > 0:
            # Fallback: divide el texto en segmentos breves proporcionales (nunca un solo bloque masivo)
            pseudo_cue = {
                "start": 0.0,
                "end": round(duration, 3),
                "text": text,
            }
            cues = _split_long_cue(pseudo_cue, max_chars=36, max_words=6)

        return {
            "ok": True,
            "audio_path": str(output_path),
            "vtt_path": str(vtt_path) if vtt_path.is_file() else None,
            "duration": round(duration, 2),
            "cues": cues,
            "provider": provider,
            "voice": voice,
            "words_count": len(text.split()),
        }

    except Exception as e:
        logger.exception("Error synthesizing speech: %s", e)
        return {"ok": False, "error": f"Error al generar voz: {str(e)}"}
