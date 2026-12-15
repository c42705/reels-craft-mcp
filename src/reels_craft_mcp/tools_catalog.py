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
import project_manager as pm
from srt_export import write_srt
from reels_craft_mcp.tools_reel import REEL_TOOLS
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


def _init_project(args: Dict[str, Any]) -> Dict[str, Any]:
    return pm.init_project(
        str(args.get("slug") or "reel"),
        mode=str(args.get("mode") or "raw"),
        source_path=args.get("sourcePath"),
        projects_dir=args.get("projectsDir"),
        project_dir=args.get("projectDir"),
        custom_layout=args.get("customLayout"),
        source_action=str(args.get("sourceAction") or "auto"),
        include_cutouts=bool(args.get("includeCutouts", True)),
        brand_kit=str(args.get("brandKit") or "stargety"),
        caption_preset=str(args.get("captionPreset") or "educativo"),
    )


def _get_manifest(args: Dict[str, Any]) -> Dict[str, Any]:
    pdir = str(args.get("projectDir") or "").strip()
    if not pdir:
        raise ValueError("projectDir is required")
    return {"ok": True, "manifest": pm.load_manifest(pdir)}


def _auto_cut(args: Dict[str, Any]) -> Dict[str, Any]:
    project_dir = str(args.get("projectDir") or "").strip() or None
    res = run_raw_workflow(str(args.get("mediaPath") or ""), {
        "language": str(args.get("language") or "auto"),
        "silenceDb": float(args.get("silenceDb", -32.0)),
        "minSilenceDur": float(args.get("minSilenceDur", 0.45)),
        "useGemini": bool(args.get("useGemini", True)),
        "fallbackText": str(args.get("fallbackText") or ""),
        "detectRetakes": bool(args.get("detectRetakes", True)),
        "projectDir": project_dir,
    })
    src = Path(str(res["source"]))
    if project_dir:
        p_root = Path(project_dir).expanduser().resolve()
        layout = (pm.load_manifest(p_root) if (p_root / "edit_manifest.json").is_file() else {}).get("layout", pm.DEFAULT_LAYOUT)
        srt_path = p_root / layout["captions"] / "captions.srt"
    else:
        srt_path = OUTPUTS_DIR / f"{src.stem[:40]}_{int(time.time() * 1000)}.srt"
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    write_srt(res.get("cues") or [], srt_path)
    return {
        "ok": True,
        "source": res["source"],
        "mediaInfo": res.get("mediaInfo"),
        "originalDuration": res["originalDuration"],
        "activeDuration": res["duration"],
        "removedSec": res["removedSec"],
        "voiceCleanFullPath": res.get("voiceCleanFullPath"),
        "normalizedAudioPath": res["normalizedAudioPath"],
        "srtPath": str(srt_path),
        "segments": res["segments"],
        "retakes": res.get("retakes") or [],
        "fillers": res.get("fillers") or [],
        "wordsCount": len(res.get("words") or []),
        "cues": res["cues"],
        "language": res.get("language"),
        "languageWarning": res.get("languageWarning"),
        "audioHealth": res.get("audioHealth"),
        "transcriber": res.get("transcriber"),
        "manifestPath": res.get("manifestPath"),
    }


def _transcribe(args: Dict[str, Any]) -> Dict[str, Any]:
    media_path = str(args.get("mediaPath") or "")
    res = run_descript_transcribe(media_path, {
        "language": str(args.get("language") or "auto"),
        "useGemini": bool(args.get("useGemini", True)),
        "fallbackText": str(args.get("fallbackText") or ""),
    })
    src = resolve_media_path(media_path)
    srt_path = OUTPUTS_DIR / f"{src.stem[:40]}_{int(time.time() * 1000)}_transcript.srt"
    write_srt(res.get("cues") or [], srt_path)
    return {
        "ok": True, "source": str(src), "duration": res["duration"],
        "language": res["language"], "languageWarning": res["languageWarning"], "transcriber": res["transcriber"],
        "fullText": res["fullText"], "srtPath": str(srt_path), "cues": res["cues"],
    }


def _cutout(args: Dict[str, Any]) -> Dict[str, Any]:
    res = run_clip_tool("person_cutout", {
        "mediaSrc": str(args.get("mediaPath") or ""),
        "inSec": float(args.get("inSec", 0.0)),
        "outSec": args.get("outSec"),
        "fps": args.get("fps"),
        "workWidth": int(args.get("workWidth", 540)),
        "workHeight": int(args.get("workHeight", 960)),
        "downsampleRatio": float(args.get("downsampleRatio", 0.5)),
        "behindText": str(args.get("behindText") or ""),
        "renderBehindMov": bool(args.get("renderBehindMov", False)),
        "buildPreviewWebm": bool(args.get("buildPreviewWebm", False)),
        "buildChromaPreview": False,
        "forceLocal": bool(args.get("forceLocal", False)),
    })
    alpha_mov = Path(str(res.get("alphaMovPath") or ""))
    png_first: str | None = None
    project_dir = str(args.get("projectDir") or "").strip()
    if alpha_mov.is_file() and bool(args.get("exportPngSequence", True)):
        if project_dir:
            p_root = Path(project_dir).expanduser().resolve()
            layout = (pm.load_manifest(p_root) if (p_root / "edit_manifest.json").is_file() else {}).get("layout", pm.DEFAULT_LAYOUT)
            frames_dir = p_root / layout["cutouts"] / f"{alpha_mov.parent.name}_frames"
        else:
            frames_dir = alpha_mov.parent / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
        subprocess.run(
            [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-i", str(alpha_mov), str(frames_dir / "frame_%04d.png")],
            check=True, timeout=120,
        )
        first = frames_dir / "frame_0001.png"
        if first.is_file():
            png_first = str(first)
    return {
        "ok": bool(res.get("ok", True)), "alphaMovPath": res.get("alphaMovPath"),
        "pngSequenceFirstFrame": png_first,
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
    ("init_project", "Create or adopt a structured per-reel project folder and edit_manifest.json (<=500MB auto copy/hardlink, >500MB asks in G0).", {
        "type": "object", "required": ["slug"],
        "properties": {
            "slug": {"type": "string"}, "mode": {"type": "string", "default": "raw"},
            "sourcePath": {"type": "string"}, "projectsDir": {"type": "string"},
            "projectDir": {"type": "string"}, "customLayout": {"type": "object"},
            "sourceAction": {"type": "string", "default": "auto"},
            "includeCutouts": {"type": "boolean", "default": True},
            "brandKit": {"type": "string", "default": "stargety"},
            "captionPreset": {"type": "string", "default": "educativo"},
        },
    }, _init_project),
    ("get_project_manifest", "Read edit_manifest.json from a reel project directory.", {
        "type": "object", "required": ["projectDir"],
        "properties": {"projectDir": {"type": "string"}},
    }, _get_manifest),
    ("probe_media", "Probe local video/audio metadata (duration, width, height, fps, isVfr, isHdr, videoCodec, hasAudio).", _MP, _probe),
    ("auto_cut_raw", "Asymmetric silence removal, 1:1 source-aligned voice WAV, hybrid word alignment, retake/filler detection, and SRT export.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {
            "mediaPath": {"type": "string"}, "projectDir": {"type": "string"},
            "language": {"type": "string", "default": "auto"}, "silenceDb": {"type": "number", "default": -32.0},
            "minSilenceDur": {"type": "number", "default": 0.45}, "useGemini": {"type": "boolean", "default": True},
            "detectRetakes": {"type": "boolean", "default": True}, "fallbackText": {"type": "string"},
        },
    }, _auto_cut),
    ("transcribe_media", "Generate word-timed transcript cues (ElevenLabs Scribe / Deepgram / faster-whisper / Gemini) and .srt.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "language": {"type": "string", "default": "auto"}, "useGemini": {"type": "boolean", "default": True}, "fallbackText": {"type": "string"}},
    }, _transcribe),
    ("person_cutout_alpha", "Extract RGBA person cutout (qtrle MOV + EffectCraft-ready RGBA PNG sequence) + head ratio.", {
        "type": "object", "required": ["mediaPath"],
        "properties": {"mediaPath": {"type": "string"}, "projectDir": {"type": "string"}, "inSec": {"type": "number", "default": 0.0}, "outSec": {"type": "number"}, "fps": {"type": "integer"}, "workWidth": {"type": "integer", "default": 540}, "exportPngSequence": {"type": "boolean", "default": True}, "behindText": {"type": "string"}, "renderBehindMov": {"type": "boolean", "default": False}},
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
TOOLS += REEL_TOOLS
TOOL_MAP: Dict[str, ToolHandler] = {name: fn for name, _, _, fn in TOOLS}
