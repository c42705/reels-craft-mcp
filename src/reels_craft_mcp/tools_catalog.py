"""MCP tool handlers and JSON Schemas for Reels Craft."""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from clip_tools import run_clip_tool
from compute_router import ComputeRouter
from config import (
    MODELS_DIR,
    OUTPUTS_DIR,
    ensure_sidecar_dirs,
    load_ai_config,
    public_config,
    resolve_media_path,
)
from provider_check import test_sidecar_providers
from srt_export import write_srt
from workflows import probe_media as _probe_media
from workflows import run_descript_transcribe, run_raw_workflow


def _which_cli(binary: str, flatpak_app: str) -> Dict[str, Any]:
    native = shutil.which(binary)
    if native:
        return {"available": True, "mode": "native", "path": native}
    flatpak = shutil.which("flatpak")
    if flatpak:
        proc = subprocess.run([flatpak, "info", flatpak_app], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            return {"available": True, "mode": "flatpak", "appId": flatpak_app}
    return {"available": False, "mode": None}


def _health(_args: Dict[str, Any]) -> Dict[str, Any]:
    ensure_sidecar_dirs()
    cfg = load_ai_config()
    deps = {}
    for mod in ("onnxruntime", "PIL", "numpy"):
        try:
            __import__(mod)
            deps[mod] = True
        except Exception:
            deps[mod] = False
    return {
        "ok": True,
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "pythonDeps": deps,
        "onnxModelPresent": (MODELS_DIR / "rvm_mobilenetv3_fp32.onnx").is_file(),
        "modelsDir": str(MODELS_DIR),
        "outputsDir": str(OUTPUTS_DIR),
        "artcraft": {
            "filmcraft": _which_cli("filmcraft-cli", "ai.storyteller.filmcraft"),
            "effectcraft": _which_cli("effectcraft-cli", "ai.storyteller.effectcraft"),
        },
        "config": public_config(cfg),
        "capabilities": ComputeRouter(cfg).capabilities(),
    }


def _probe(args: Dict[str, Any]) -> Dict[str, Any]:
    src = resolve_media_path(str(args.get("mediaPath") or ""))
    if not src.is_file():
        raise FileNotFoundError(f"Media file not found: {src}")
    return {"ok": True, "path": str(src), "sizeBytes": src.stat().st_size, **_probe_media(src)}


def _auto_cut(args: Dict[str, Any]) -> Dict[str, Any]:
    res = run_raw_workflow(str(args.get("mediaPath") or ""), {
        "language": str(args.get("language") or "es"),
        "silenceDb": float(args.get("silenceDb", -32.0)),
        "minSilenceDur": float(args.get("minSilenceDur", 0.45)),
        "useGemini": bool(args.get("useGemini", True)),
        "fallbackText": str(args.get("fallbackText") or ""),
    })
    src = Path(str(res["source"]))
    srt_path = OUTPUTS_DIR / f"{src.stem[:40]}_{int(time.time() * 1000)}.srt"
    write_srt(res.get("cues") or [], srt_path)
    return {
        "ok": True,
        "source": res["source"],
        "originalDuration": res["originalDuration"],
        "activeDuration": res["duration"],
        "removedSec": res["removedSec"],
        "normalizedAudioPath": res["normalizedAudioPath"],
        "srtPath": str(srt_path),
        "segments": res["segments"],
        "cues": res["cues"],
        "audioHealth": res.get("audioHealth"),
        "transcriber": res.get("transcriber"),
    }


def _transcribe(args: Dict[str, Any]) -> Dict[str, Any]:
    media_path = str(args.get("mediaPath") or "")
    res = run_descript_transcribe(media_path, {
        "language": str(args.get("language") or "es"),
        "useGemini": bool(args.get("useGemini", True)),
        "fallbackText": str(args.get("fallbackText") or ""),
    })
    src = resolve_media_path(media_path)
    srt_path = OUTPUTS_DIR / f"{src.stem[:40]}_{int(time.time() * 1000)}_transcript.srt"
    write_srt(res.get("cues") or [], srt_path)
    return {
        "ok": True, "source": str(src), "duration": res["duration"],
        "language": res["language"], "transcriber": res["transcriber"],
        "fullText": res["fullText"], "srtPath": str(srt_path), "cues": res["cues"],
    }


def _cutout(args: Dict[str, Any]) -> Dict[str, Any]:
    res = run_clip_tool("person_cutout", {
        "mediaSrc": str(args.get("mediaPath") or ""),
        "inSec": float(args.get("inSec", 0.0)),
        "outSec": args.get("outSec"),
        "fps": args.get("fps"),
        "workWidth": int(args.get("workWidth", 360)),
        "workHeight": int(args.get("workHeight", 640)),
        "downsampleRatio": float(args.get("downsampleRatio", 0.5)),
        "behindText": str(args.get("behindText") or ""),
        "renderBehindMov": bool(args.get("renderBehindMov", False)),
        "buildPreviewWebm": bool(args.get("buildPreviewWebm", False)),
        "buildChromaPreview": False,
        "forceLocal": bool(args.get("forceLocal", False)),
    })
    return {
        "ok": bool(res.get("ok", True)), "alphaMovPath": res.get("alphaMovPath"),
        "behindTextPath": res.get("behindTextUrl"), "inSec": res.get("inSec"),
        "outSec": res.get("outSec"), "duration": res.get("duration"),
        "headBand": res.get("headBand"), "yRatio": res.get("yRatio"),
        "frames": res.get("frames"), "mode": res.get("mode", "local"),
    }


def _reframe(args: Dict[str, Any]) -> Dict[str, Any]:
    return run_clip_tool("auto_reframe", {
        "mediaSrc": str(args.get("mediaPath") or ""),
        "inSec": float(args.get("inSec", 0.0)), "outSec": args.get("outSec"),
        "targetWidth": int(args.get("targetWidth", 1080)), "targetHeight": int(args.get("targetHeight", 1920)),
        "sampleFps": float(args.get("sampleFps", 4.0)), "smoothingAlpha": float(args.get("smoothingAlpha", 0.18)),
    })


def _voice(args: Dict[str, Any]) -> Dict[str, Any]:
    return run_clip_tool("voice_enhance", {
        "mediaSrc": str(args.get("mediaPath") or ""),
        "inSec": float(args.get("inSec", 0.0)), "outSec": args.get("outSec"),
    })


def _broll(args: Dict[str, Any]) -> Dict[str, Any]:
    return run_clip_tool("broll", {
        "query": str(args.get("query") or ""), "provider": str(args.get("provider") or "auto"),
        "mediaType": str(args.get("mediaType") or "video"), "count": int(args.get("count", 3)),
        "download": bool(args.get("download", True)),
    })


def _obj_mask(args: Dict[str, Any]) -> Dict[str, Any]:
    return run_clip_tool("object_mask", {
        "mediaSrc": str(args.get("mediaPath") or ""), "inSec": float(args.get("inSec", 0.0)),
        "outSec": args.get("outSec"), "bbox": args.get("bbox") or [0.25, 0.2, 0.5, 0.6],
    })


def _inpaint(args: Dict[str, Any]) -> Dict[str, Any]:
    return run_clip_tool("inpaint", {
        "mediaSrc": str(args.get("mediaPath") or ""), "inSec": float(args.get("inSec", 0.0)),
        "outSec": args.get("outSec"), "prompt": str(args.get("prompt") or ""),
    })


def _test_prov(args: Dict[str, Any]) -> Dict[str, Any]:
    return test_sidecar_providers(str(args.get("provider") or "all"))


_MP = {"type": "object", "required": ["mediaPath"], "properties": {"mediaPath": {"type": "string"}}}
_RANGE = {
    "type": "object",
    "required": ["mediaPath"],
    "properties": {"mediaPath": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}},
}

ToolHandler = Callable[[Dict[str, Any]], Dict[str, Any]]
TOOLS: List[Tuple[str, str, Dict[str, Any], ToolHandler]] = [
    ("health_and_doctor", "Check ffmpeg, Python AI deps, RVM ONNX model, FilmCraft/EffectCraft CLIs, and masked API key status.", {"type": "object", "properties": {}}, _health),
    ("probe_media", "Probe local video/audio metadata (duration, width, height, fps, videoCodec, hasAudio).", _MP, _probe),
    ("auto_cut_raw", "Silence removal, -14 LUFS speech WAV normalization, Gemini word transcript, and SRT export.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "language": {"type": "string", "default": "es"}, "silenceDb": {"type": "number", "default": -32.0}, "minSilenceDur": {"type": "number", "default": 0.45}, "useGemini": {"type": "boolean", "default": True}, "fallbackText": {"type": "string"}},
    }, _auto_cut),
    ("transcribe_media", "Generate word-timed transcript cues and an .srt file using Gemini.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "language": {"type": "string", "default": "es"}, "useGemini": {"type": "boolean", "default": True}, "fallbackText": {"type": "string"}},
    }, _transcribe),
    ("person_cutout_alpha", "Extract lossless RGBA QuickTime alpha video (qtrle/argb) + head ratio for EffectCraft/FilmCraft.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}, "fps": {"type": "integer"}, "behindText": {"type": "string"}, "renderBehindMov": {"type": "boolean", "default": False}},
    }, _cutout),
    ("auto_reframe_9x16", "Track speaker face and crop footage smoothly into a vertical 9:16 MP4.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}, "targetWidth": {"type": "integer", "default": 1080}, "targetHeight": {"type": "integer", "default": 1920}},
    }, _reframe),
    ("voice_enhance_lufs", "Apply speech cleanup and -14 LUFS loudness normalization to a clip range.", _RANGE, _voice),
    ("search_broll", "Search and download stock B-roll clips locally (Pexels/Pixabay/Unsplash) for FilmCraft import.", {
        "type": "object", "required": ["query"],
        "properties": {"query": {"type": "string"}, "provider": {"type": "string", "default": "auto"}, "mediaType": {"type": "string", "default": "video"}, "count": {"type": "integer", "default": 3}, "download": {"type": "boolean", "default": True}},
    }, _broll),
    ("object_mask", "Detect/mask an object via GrabCut fallback or configured remote GPU endpoint.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}, "bbox": {"type": "array", "items": {"type": "number"}}},
    }, _obj_mask),
    ("inpaint_clip", "Remove unwanted objects via configured remote GPU provider.", {
        "type": "object", "required": ["mediaPath", "prompt"],
        "properties": {"mediaPath": {"type": "string"}, "prompt": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}},
    }, _inpaint),
    ("test_providers", "Test live connectivity to Gemini, Pexels/stock, or remote GPU providers.", {
        "type": "object", "properties": {"provider": {"type": "string", "default": "all"}},
    }, _test_prov),
]
TOOL_MAP: Dict[str, ToolHandler] = {name: fn for name, _, _, fn in TOOLS}
