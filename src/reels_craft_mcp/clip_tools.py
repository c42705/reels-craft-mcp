"""On-demand CapCut Pro clip tools scoped strictly to a single clip's [inSec, outSec]."""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

from compute_router import ComputeRouter
from config import OUTPUTS_DIR, media_url_for, resolve_media_path, sync_migrated_env
import behind_person_graphics as bpg
import broll_engine as be
import earshot_metrics as em
import face_reframe
import person_matting as pm
from workflows import detect_speech_segments, probe_media

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def _resolve_range(payload: Dict[str, Any]) -> Tuple[Path, float, float, Dict[str, Any]]:
    raw_src = payload.get("mediaSrc") or payload.get("src") or payload.get("videoPath") or ""
    src_path = resolve_media_path(str(raw_src))
    if not src_path.is_file():
        raise FileNotFoundError(f"Clip media source not found: {raw_src}")

    info = probe_media(src_path)
    total_dur = max(0.1, float(info.get("duration") or 0.0))
    in_sec = max(0.0, float(payload.get("inSec") or 0.0))
    raw_out = payload.get("outSec")
    out_sec = total_dur if raw_out is None or float(raw_out) <= 0.0 else min(total_dur, float(raw_out))
    if out_sec <= in_sec:
        out_sec = min(total_dur, in_sec + max(0.1, total_dur - in_sec))
    return src_path, round(in_sec, 3), round(out_sec, 3), info


def _slice_clip(
    src_path: Path,
    in_sec: float,
    out_sec: float,
    out_path: Path,
    *,
    has_audio: bool = True,
) -> float:
    dur = max(0.08, round(out_sec - in_sec, 3))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{in_sec:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
    ]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd.append(str(out_path))
    subprocess.run(cmd, check=True, timeout=180)
    return dur


def _tool_person_cutout(payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    src_path, in_sec, out_sec, info = _resolve_range(payload)
    dur = round(max(0.08, out_sec - in_sec), 3)
    force_local = bool(payload.get("forceLocal", False))
    stamp = int(time.time() * 1000)
    work_dir = OUTPUTS_DIR / f"cutout_{src_path.stem[:18]}_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)

    def _local() -> Dict[str, Any]:
        sliced = work_dir / "slice.mp4"
        _slice_clip(src_path, in_sec, out_sec, sliced, has_audio=bool(info["hasAudio"]))
        out_mov = work_dir / "person_alpha.mov"
        build_webm = bool(payload.get("buildPreviewWebm", True))
        out_webm = work_dir / "person_alpha.webm" if build_webm else None
        out_chroma = work_dir / "person_chroma.mp4" if bool(payload.get("buildChromaPreview", True)) else None

        mat_res = pm.extract_person_alpha_video(
            sliced,
            out_mov,
            preview_webm=out_webm,
            preview_chroma_mp4=out_chroma,
            fps=int(payload.get("fps") or min(30, max(10, int(round(info["fps"]))))),
            work_width=int(payload.get("workWidth") or 360),
            work_height=int(payload.get("workHeight") or 640),
            downsample_ratio=float(payload.get("downsampleRatio") or 0.5),
        )
        head_band = mat_res.get("headBand") or {"headMidRatio": 0.24}
        y_ratio = float(payload.get("yRatio") or head_band.get("headMidRatio") or 0.24)

        behind_url: Optional[str] = None
        behind_text = str(payload.get("behindText") or "").strip()
        if behind_text and bool(payload.get("renderBehindMov", False)):
            behind_mov = work_dir / "behind_text.mov"
            bpg.render_behind_headline_mov(
                behind_text,
                behind_mov,
                duration=dur,
                fps=int(mat_res.get("fps") or 30),
                width=int(mat_res.get("width") or info["width"]),
                height=int(mat_res.get("height") or info["height"]),
                accent=str(payload.get("accentColor") or "#B2DD4C"),
                text_color=str(payload.get("textColor") or "#FFFFFF"),
                y_ratio=y_ratio,
            )
            behind_url = media_url_for(behind_mov)

        return {
            "ok": True,
            "tool": "person_cutout",
            "inSec": in_sec,
            "outSec": out_sec,
            "duration": dur,
            "alphaMovPath": str(out_mov),
            "alphaMovUrl": media_url_for(out_mov),
            "alphaPreviewUrl": media_url_for(out_webm) if (out_webm and out_webm.is_file()) else None,
            "alphaChromaUrl": media_url_for(out_chroma) if (out_chroma and out_chroma.is_file()) else None,
            "behindTextUrl": behind_url,
            "headBand": head_band,
            "yRatio": y_ratio,
            "frames": mat_res.get("frames", 0),
        }

    return router.dispatch(
        "person_cutout",
        {"mediaSrc": str(src_path), "inSec": in_sec, "outSec": out_sec, **payload},
        clip_duration=dur,
        force_local=force_local,
        local_fn=_local,
    )


def _tool_voice_enhance(payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    src_path, in_sec, out_sec, info = _resolve_range(payload)
    dur = round(max(0.08, out_sec - in_sec), 3)
    stamp = int(time.time() * 1000)

    def _local() -> Dict[str, Any]:
        raw_slice = OUTPUTS_DIR / f"voice_in_{src_path.stem[:16]}_{stamp}.wav"
        enhanced = OUTPUTS_DIR / f"voice_enh_{src_path.stem[:16]}_{stamp}.mp4"
        if info["hasAudio"]:
            subprocess.run(
                [
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{in_sec:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path),
                    "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(raw_slice),
                ],
                check=True, timeout=90,
            )
            before = em.analyze_audio_ebur128(raw_slice)
            subprocess.run(
                [
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{in_sec:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-af", "highpass=f=80,afftdn=nf=-25,loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-c:a", "aac", "-b:a", "192k", str(enhanced),
                ],
                check=True, timeout=180,
            )
            after = em.analyze_audio_ebur128(enhanced)
        else:
            before = {"ok": False, "integratedLufs": None, "loudnessRangeLu": None, "truePeakDbfs": None}
            _slice_clip(src_path, in_sec, out_sec, enhanced, has_audio=False)
            after = dict(before)

        if raw_slice.exists():
            raw_slice.unlink()

        return {
            "ok": True,
            "tool": "voice_enhance",
            "inSec": in_sec,
            "outSec": out_sec,
            "duration": dur,
            "outputPath": str(enhanced),
            "outputUrl": media_url_for(enhanced),
            "beforeMetrics": before,
            "afterMetrics": after,
            "audioHealth": em.evaluate_audio_health(after),
        }

    return router.dispatch("voice_enhance", payload, clip_duration=dur, local_fn=_local)


def _tool_auto_reframe(payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    src_path, in_sec, out_sec, info = _resolve_range(payload)
    dur = round(max(0.08, out_sec - in_sec), 3)
    target_w = int(payload.get("targetWidth") or 1080)
    target_h = int(payload.get("targetHeight") or 1920)
    bias_x = max(0.0, min(1.0, float(payload.get("biasX") if payload.get("biasX") is not None else 0.5)))
    track_face = payload.get("trackFace") is not False
    stamp = int(time.time() * 1000)

    def _local() -> Dict[str, Any]:
        out_mp4 = OUTPUTS_DIR / f"reframe_{src_path.stem[:16]}_{stamp}.mp4"
        if track_face:
            reframed = face_reframe.render_reframed_clip(
                src_path,
                out_mp4,
                in_sec=in_sec,
                out_sec=out_sec,
                out_w=target_w,
                out_h=target_h,
            )
            return {
                "ok": True,
                "tool": "auto_reframe",
                "inSec": in_sec,
                "outSec": out_sec,
                "duration": reframed.get("duration", dur),
                "width": target_w,
                "height": target_h,
                "outputPath": str(out_mp4),
                "outputUrl": media_url_for(out_mp4),
                "panKeyframes": reframed.get("keyframes", []),
                "cropExpr": reframed.get("cropExpr", ""),
            }

        src_w = max(16, int(info["width"]))
        src_h = max(16, int(info["height"]))
        target_ratio = target_w / float(target_h)
        if (src_w / float(src_h)) > target_ratio:
            crop_w = max(2, int(round(src_h * target_ratio)) // 2 * 2)
            crop_x = max(0, min(src_w - crop_w, int(round((src_w - crop_w) * bias_x))))
            vf = f"crop={crop_w}:{src_h}:{crop_x}:0,scale={target_w}:{target_h}:flags=lanczos,setsar=1"
        else:
            vf = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={target_w}:{target_h},setsar=1"

        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{in_sec:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        ]
        cmd += (["-c:a", "aac", "-b:a", "192k"] if info["hasAudio"] else ["-an"])
        cmd.append(str(out_mp4))
        subprocess.run(cmd, check=True, timeout=180)

        return {
            "ok": True,
            "tool": "auto_reframe",
            "inSec": in_sec,
            "outSec": out_sec,
            "duration": dur,
            "width": target_w,
            "height": target_h,
            "outputPath": str(out_mp4),
            "outputUrl": media_url_for(out_mp4),
            "panKeyframes": [
                {"time": 0.0, "xRatio": round(bias_x, 3)},
                {"time": dur, "xRatio": round(bias_x, 3)},
            ],
            "cropExpr": vf,
        }

    return router.dispatch("auto_reframe", payload, clip_duration=dur, local_fn=_local)


def _tool_object_mask_or_inpaint(tool: str, payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    src_path, in_sec, out_sec, info = _resolve_range(payload)
    dur = round(max(0.08, out_sec - in_sec), 3)
    bbox = payload.get("bbox")
    local_fn = None

    if tool == "object_mask" and not router.has_gpu_provider() and isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        def _local_bbox_preview() -> Dict[str, Any]:
            w, h = int(info["width"]), int(info["height"])
            bx, by, bw, bh = [float(v) for v in bbox]
            if max(bx, by, bw, bh) <= 1.0:
                x0, y0, x1, y1 = int(bx * w), int(by * h), int((bx + bw) * w), int((by + bh) * h)
            else:
                x0, y0, x1, y1 = int(bx), int(by), int(bx + bw), int(by + bh)
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rectangle([x0, y0, max(x0 + 1, x1), max(y0 + 1, y1)], fill=255)
            out_png = OUTPUTS_DIR / f"mask_preview_{int(time.time() * 1000)}.png"
            mask.save(out_png)
            return {
                "ok": True,
                "status": "local_preview",
                "tool": "object_mask",
                "maskPath": str(out_png),
                "maskUrl": media_url_for(out_png),
                "inSec": in_sec,
                "outSec": out_sec,
                "setupHint": "Local bounding-box mask preview generated; configure GPU provider for SAM/video segmentation.",
            }
        local_fn = _local_bbox_preview

    return router.dispatch(
        tool,
        {"mediaSrc": str(src_path), "inSec": in_sec, "outSec": out_sec, **payload},
        clip_duration=dur,
        force_local=bool(payload.get("forceLocal", False)),
        local_fn=local_fn,
    )


def _tool_broll(payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    query = str(payload.get("query") or payload.get("prompt") or "creative studio technology").strip()
    provider = str(payload.get("provider") or "auto")
    media_type = str(payload.get("mediaType") or "all")
    count = max(1, min(8, int(payload.get("count") or 3)))

    def _local() -> Dict[str, Any]:
        if payload.get("generateImage"):
            try:
                gen = be.generate_gemini_broll_photo(query)
                items = [gen] if gen else []
                return {"ok": bool(items), "tool": "broll", "query": query, "items": items, "providerUsed": "gemini"}
            except Exception as exc:
                return {"ok": False, "tool": "broll", "query": query, "items": [], "error": str(exc)}
        try:
            res = be.search_broll_media(query, provider=provider, media_type=media_type, count=count)
            return {
                "ok": True,
                "tool": "broll",
                "query": query,
                "items": res.get("items") or [],
                "providerUsed": res.get("provider_used"),
            }
        except Exception as exc:
            return {"ok": False, "tool": "broll", "query": query, "items": [], "error": str(exc)}

    return router.dispatch("broll", payload, local_fn=_local)


def _tool_auto_cut_clip(payload: Dict[str, Any], router: ComputeRouter) -> Dict[str, Any]:
    src_path, in_sec, out_sec, info = _resolve_range(payload)
    dur = round(max(0.08, out_sec - in_sec), 3)

    def _local() -> Dict[str, Any]:
        sliced = OUTPUTS_DIR / f"autocut_tmp_{int(time.time() * 1000)}.mp4"
        try:
            _slice_clip(src_path, in_sec, out_sec, sliced, has_audio=bool(info["hasAudio"]))
            ranges = detect_speech_segments(
                sliced, dur,
                has_audio=bool(info["hasAudio"]),
                silence_db=float(payload.get("silenceDb", -32.0)),
                min_silence_dur=float(payload.get("minSilenceDur", 0.45)),
            )
        finally:
            if sliced.exists():
                sliced.unlink()

        segments: List[Dict[str, Any]] = []
        active_dur = 0.0
        for idx, (st, en) in enumerate(ranges):
            seg_dur = round(max(0.05, en - st), 3)
            segments.append({
                "id": f"clip_seg_{idx + 1:03d}",
                "sourceIn": round(in_sec + st, 3),
                "sourceOut": round(min(out_sec, in_sec + en), 3),
                "duration": seg_dur,
            })
            active_dur += seg_dur

        return {
            "ok": True,
            "tool": "auto_cut_clip",
            "inSec": in_sec,
            "outSec": out_sec,
            "originalDuration": dur,
            "activeDuration": round(active_dur, 3),
            "removedSec": round(max(0.0, dur - active_dur), 3),
            "segments": segments,
        }

    return router.dispatch("auto_cut_clip", payload, clip_duration=dur, local_fn=_local)


def run_clip_tool(
    tool: str,
    payload: Dict[str, Any],
    router: Optional[ComputeRouter] = None,
) -> Dict[str, Any]:
    """Execute an on-demand CapCut Pro tool scoped to a clip's [inSec, outSec]."""
    sync_migrated_env()
    active_router = router or ComputeRouter()
    norm = str(tool or "").strip().lower()

    if norm == "person_cutout":
        return _tool_person_cutout(payload, active_router)
    if norm == "voice_enhance":
        return _tool_voice_enhance(payload, active_router)
    if norm == "auto_reframe":
        return _tool_auto_reframe(payload, active_router)
    if norm in ("object_mask", "inpaint"):
        return _tool_object_mask_or_inpaint(norm, payload, active_router)
    if norm in ("broll", "broll_search_or_generate"):
        return _tool_broll(payload, active_router)
    if norm in ("auto_cut_clip", "auto_cut"):
        return _tool_auto_cut_clip(payload, active_router)
    raise ValueError(f"Unknown clip tool: {tool}")
