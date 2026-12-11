#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""person_matting — Recorte temporal de persona con canal alfa transparente (RVM ONNX).

Genera un `.mov` (`qtrle/argb`) de la persona hablante recortada manteniendo
su fondo original debajo (`v1`), para insertar tipografía o elementos gráficos
animados **detrás de su cabeza/cuerpo** (`v1 fondo → o_behind → o_person_alpha → s1 subtítulos`).

Ticket: RS-405.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(os.environ.get("REELS_ROOT") or Path(__file__).resolve().parent).resolve()
MODELS_DIR = ROOT / "models"
FONTS_DIR = ROOT / "fonts"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

RVM_MODEL_NAME = "rvm_mobilenetv3_fp32.onnx"
RVM_MODEL_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx"


def ensure_rvm_model(models_dir: Optional[Path] = None, timeout: int = 120) -> Path:
    """Garantiza que `rvm_mobilenetv3_fp32.onnx` exista en `models/`; si falta, lo descarga."""
    mdir = Path(models_dir or MODELS_DIR)
    mdir.mkdir(parents=True, exist_ok=True)
    target = mdir / RVM_MODEL_NAME
    if target.is_file() and target.stat().st_size > 1_000_000:
        return target
    tmp_path = target.with_suffix(".onnx.part")
    req = urllib.request.Request(RVM_MODEL_URL, headers={"User-Agent": "ReelsStudio/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp_path.open("wb") as fh:
        shutil.copyfileobj(resp, fh, length=256 * 1024)
    if tmp_path.stat().st_size < 1_000_000:
        raise RuntimeError("El archivo ONNX descargado está incompleto.")
    tmp_path.replace(target)
    return target


def clean_alpha_matte(pha: np.ndarray, low_clip: float = 0.08, high_clip: float = 0.92) -> np.ndarray:
    """Limpia halos suaves del fondo y mantiene bordes naturales en cabello/gafas."""
    span = max(0.05, float(high_clip) - float(low_clip))
    scaled = np.clip((pha - float(low_clip)) / span, 0.0, 1.0)
    return (scaled * 255.0 + 0.5).astype(np.uint8)


def estimate_head_band(alpha_mask: np.ndarray, threshold: float = 0.5) -> Dict[str, float]:
    """Calcula banda vertical de cabeza/hombros de la persona para posicionar texto detrás."""
    arr = np.asarray(alpha_mask, dtype=np.float32)
    if arr.max() > 1.5:
        arr = arr / 255.0
    h, w = arr.shape[:2]
    fg = arr >= threshold
    if not fg.any():
        return {"topRatio": 0.12, "headMidRatio": 0.24, "shouldersRatio": 0.42, "centerXRatio": 0.5}
    ys, xs = np.where(fg)
    top_y = float(ys.min()) / max(1, h)
    bot_y = float(ys.max()) / max(1, h)
    span_y = max(0.25, bot_y - top_y)
    head_mid = round(min(0.45, top_y + span_y * 0.19), 4)
    shoulders = round(min(0.65, top_y + span_y * 0.38), 4)
    cx = round(float(xs.mean()) / max(1, w), 4)
    return {
        "topRatio": round(top_y, 4),
        "headMidRatio": head_mid,
        "shouldersRatio": shoulders,
        "centerXRatio": cx,
    }


def _probe_video(path: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate:format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=15,
    )
    import json
    data = json.loads(proc.stdout or "{}")
    s0 = (data.get("streams") or [{}])[0]
    dur = float((data.get("format") or {}).get("duration") or 0.0)
    return {
        "width": int(s0.get("width") or 1080),
        "height": int(s0.get("height") or 1920),
        "duration": dur,
    }


def _build_session(model_path: Path):
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(2, min(8, os.cpu_count() or 4))
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(model_path), sess_options=opts, providers=["CPUExecutionProvider"])


def extract_person_alpha_video(
    video_path: Path,
    out_mov: Path,
    preview_webm: Optional[Path] = None,
    *,
    preview_chroma_mp4: Optional[Path] = None,
    fps: int = 30,
    work_width: int = 432,
    work_height: int = 768,
    downsample_ratio: float = 0.5,
    log: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Extrae a la persona hablante con alfa transparente (`qtrle/argb`) en streaming pipe."""
    t0 = time.time()
    src = Path(video_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Video no encontrado para recorte: {video_path}")

    info = _probe_video(src)
    out_w, out_h = int(info["width"]), int(info["height"])
    work_w = max(144, int(round(work_width // 2 * 2)))
    work_h = max(256, int(round(work_height // 2 * 2)))

    model_path = ensure_rvm_model()
    sess = _build_session(model_path)
    out_names = [o.name for o in sess.get_outputs()]
    rec_names = ("r1i", "r2i", "r3i", "r4i")
    recs: Dict[str, np.ndarray] = {name: np.zeros((1, 1, 1, 1), dtype=np.float32) for name in rec_names}

    ds_meta = next((i for i in sess.get_inputs() if i.name == "downsample_ratio"), None)
    ds_shape = tuple(ds_meta.shape) if (ds_meta and ds_meta.shape) else (1,)
    ds_val = np.full(
        [d if isinstance(d, int) and d > 0 else 1 for d in ds_shape],
        float(downsample_ratio),
        dtype=np.float32,
    )

    out_mov = Path(out_mov)
    out_mov.parent.mkdir(parents=True, exist_ok=True)

    dec_cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src), "-vf", f"fps={fps}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ]
    enc_cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{out_w}x{out_h}", "-framerate", str(fps),
        "-i", "pipe:0", "-c:v", "qtrle", "-pix_fmt", "argb", str(out_mov),
    ]
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert dec.stdout is not None and enc.stdin is not None

    frame_bytes = out_w * out_h * 3
    frames = 0
    alpha_samples: List[np.ndarray] = []
    rgba_buf = np.empty((out_h, out_w, 4), dtype=np.uint8)

    try:
        while True:
            raw = dec.stdout.read(frame_bytes)
            if not raw or len(raw) < frame_bytes:
                break
            rgb = np.frombuffer(raw, dtype=np.uint8).reshape((out_h, out_w, 3))
            small = Image.fromarray(rgb).resize((work_w, work_h), Image.Resampling.BILINEAR)
            src_tensor = (
                np.asarray(small, dtype=np.float32).transpose(2, 0, 1)[None, ...] / 255.0
            )
            feed = {"src": src_tensor, **recs, "downsample_ratio": ds_val}
            outputs = sess.run(out_names, feed)
            out_map = dict(zip(out_names, outputs))
            pha = np.squeeze(out_map["pha"])
            for idx_r, rname in enumerate(rec_names):
                out_r = f"r{idx_r + 1}o"
                if out_r in out_map:
                    recs[rname] = out_map[out_r]

            alpha_small = clean_alpha_matte(pha)
            if frames % 30 == 0 and len(alpha_samples) < 8:
                alpha_samples.append(pha.copy())
            alpha_full = np.asarray(
                Image.fromarray(alpha_small, mode="L").resize((out_w, out_h), Image.Resampling.BILINEAR),
                dtype=np.uint8,
            )
            rgba_buf[..., :3] = rgb
            rgba_buf[..., 3] = alpha_full
            enc.stdin.write(rgba_buf.tobytes())
            frames += 1
    finally:
        dec.stdout.close()
        enc.stdin.close()
        dec.wait(timeout=30)
        enc_rc = enc.wait(timeout=120)

    if enc_rc != 0 or not out_mov.is_file() or out_mov.stat().st_size < 1000:
        err = (enc.stderr.read().decode("utf-8", errors="replace") if enc.stderr else "")[-300:]
        raise RuntimeError(f"FFmpeg falló al codificar alfa de persona: {err}")

    if preview_webm is not None:
        preview_webm = Path(preview_webm)
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(out_mov),
             "-vf", "scale=540:-2,format=yuva420p",
             "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0",
             "-metadata:s:v:0", "alpha_mode=1",
             "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1",
             "-b:v", "650k", "-an", str(preview_webm)],
            timeout=120,
        )

    if preview_chroma_mp4 is not None:
        preview_chroma_mp4 = Path(preview_chroma_mp4)
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(out_mov),
             "-f", "lavfi", "-i", f"color=c=0x00FF00:s={out_w}x{out_h}:r={fps}",
             "-filter_complex", "[1:v][0:v]overlay=shortest=1:eof_action=endall:format=auto,scale=720:-2,format=yuv420p[v]",
             "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
             "-movflags", "+faststart", "-an", str(preview_chroma_mp4)],
            timeout=120,
        )

    avg_alpha = np.mean(alpha_samples, axis=0) if alpha_samples else np.zeros((work_h, work_w), dtype=np.float32)
    head_band = estimate_head_band(avg_alpha)
    elapsed = round(time.time() - t0, 2)
    if log:
        log(f"[matting] Persona recortada ({frames} frames en {elapsed}s) headMidY={head_band['headMidRatio']}")
    return {
        "ok": True,
        "path": str(out_mov),
        "previewPath": str(preview_webm) if (preview_webm and preview_webm.is_file()) else None,
        "chromaPreviewPath": str(preview_chroma_mp4) if (preview_chroma_mp4 and preview_chroma_mp4.is_file()) else None,
        "frames": frames,
        "width": out_w,
        "height": out_h,
        "fps": fps,
        "elapsedSec": elapsed,
        "headBand": head_band,
    }


def render_behind_text_overlay(
    text: str,
    out_mov: Path,
    *,
    duration: float = 3.2,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    y_ratio: float = 0.24,
    accent: str = "#B2DD4C",
    text_color: str = "#FFFFFF",
) -> Path:
    """Genera título XXL transparente animado para pasar DETRÁS de la persona recortada."""
    try:
        import behind_person_graphics as bpg
        return bpg.render_behind_headline_mov(
            text=text, out_mov=out_mov, duration=duration, fps=fps,
            width=width, height=height, accent=accent, text_color=text_color, y_ratio=y_ratio,
        )
    except Exception:
        pass

    out_mov = Path(out_mov)
    out_mov.parent.mkdir(parents=True, exist_ok=True)
    font_path = next((p for p in (FONTS_DIR / "Inter-ExtraBold.otf", FONTS_DIR / "Inter-Bold.ttf") if p.is_file()), None)
    words = str(text or "AI RESEARCH").upper().split()
    lines = [" ".join(words[:2]), " ".join(words[2:5])] if len(words) >= 3 else [" ".join(words)]
    lines = [ln.strip() for ln in lines if ln.strip()]

    font_size = 138 if max((len(l) for l in lines), default=8) <= 12 else 108
    font = ImageFont.truetype(str(font_path), font_size) if font_path else ImageFont.load_default()
    small_font = ImageFont.truetype(str(font_path), 36) if font_path else ImageFont.load_default()

    n_frames = max(6, int(round(max(0.4, duration) * fps)))
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{width}x{height}", "-framerate", str(fps),
        "-i", "pipe:0", "-c:v", "qtrle", "-pix_fmt", "argb", str(out_mov),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    acc_rgb = tuple(int(accent.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) if len(accent.lstrip("#")) == 6 else (178, 221, 76)
    txt_rgb = tuple(int(text_color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) if len(text_color.lstrip("#")) == 6 else (255, 255, 255)
    base_y = int(round(height * max(0.14, min(0.45, y_ratio))))

    try:
        for fi in range(n_frames):
            p = fi / max(1, n_frames - 1)
            enter = min(1.0, p / 0.22)
            ease = 1.0 - (1.0 - enter) ** 3
            fade_out = 1.0 if p < 0.85 else max(0.0, (1.0 - p) / 0.15)
            alpha = int(round(255 * ease * fade_out))
            slide_y = int(round((1.0 - ease) * 70))

            img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Barra de acento ancha que cruza detrás del torso/cuello
            bar_w = int(round(880 * ease))
            bx0 = (width - bar_w) // 2
            by0 = base_y + len(lines) * (font_size + 12) + 12 + slide_y
            draw.rounded_rectangle([bx0, by0, bx0 + max(8, bar_w), by0 + 12], radius=6, fill=(*acc_rgb, int(alpha * 0.92)))

            for li, ln in enumerate(lines):
                bb = draw.textbbox((0, 0), ln, font=font)
                tw = bb[2] - bb[0]
                lx = (width - tw) // 2
                ly = base_y + li * (font_size + 12) + slide_y
                draw.text((lx + 6, ly + 8), ln, font=font, fill=(8, 13, 23, int(alpha * 0.65)))
                draw.text((lx, ly), ln, font=font, fill=(*txt_rgb, alpha) if li == 0 else (*acc_rgb, alpha))
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        proc.wait(timeout=60)
    return out_mov


def _materialize_base_video(video_clips: List[Dict[str, Any]], out_mp4: Path, width: int, height: int, fps: int) -> Path:
    """Materializa los cortes activos de `v1` en un único MP4 sincronizado (video + audio)."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if len(video_clips) == 1:
        c0 = video_clips[0]
        src = Path(str(c0["src"]))
        src = src if src.is_absolute() else (ROOT / src)
        in_pt = max(0.0, float(c0.get("in") or 0.0))
        out_pt = float(c0.get("out") or 0.0)
        dur = max(0.2, out_pt - in_pt) if out_pt > in_pt else 0.0
        if in_pt <= 0.02 and dur <= 0.0 and src.suffix.lower() == ".mp4":
            return src
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{in_pt:.3f}"]
        if dur > 0:
            cmd += ["-t", f"{dur:.3f}"]
        cmd += ["-i", str(src), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(out_mp4)]
        subprocess.run(cmd, check=True, timeout=180)
        return out_mp4

    in_args: List[str] = []
    v_filters: List[str] = []
    a_filters: List[str] = []
    v_nodes: List[str] = []
    a_nodes: List[str] = []
    for idx, c in enumerate(video_clips):
        src = Path(str(c["src"]))
        src = src if src.is_absolute() else (ROOT / src)
        if not src.is_file():
            continue
        in_pt = max(0.0, float(c.get("in") or 0.0))
        out_pt = float(c.get("out") or (in_pt + 4.0))
        dur = max(0.1, out_pt - in_pt)
        k = len(v_nodes)
        in_args += ["-ss", f"{in_pt:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
        v_filters.append(f"[{k}:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,crop={width}:{height},setsar=1,fps={fps},setpts=PTS-STARTPTS[v{k}]")
        a_filters.append(f"[{k}:a]aresample=48000,asetpts=PTS-STARTPTS[a{k}]")
        v_nodes.append(f"[v{k}]")
        a_nodes.append(f"[a{k}]")
    if not v_nodes:
        raise ValueError("No hay clips de video válidos para recorte de persona.")
    n = len(v_nodes)
    graph = v_filters + a_filters + [
        f"{''.join(v_nodes)}concat=n={n}:v=1:a=0[vout]",
        f"{''.join(a_nodes)}concat=n={n}:v=0:a=1[aout]",
    ]
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *in_args,
         "-filter_complex", ";".join(graph), "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", str(out_mp4)],
        check=True, timeout=240,
    )
    return out_mp4


def apply_person_cutout_to_project(project_id: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Recorta la persona del video activo y arma capas `fondo → texto detrás → persona alfa`."""
    import project_engine as pe

    body = body if isinstance(body, dict) else {}
    project = pe.load_project(project_id)
    canvas = project.get("canvas") or {}
    width = int(canvas.get("width") or 1080)
    height = int(canvas.get("height") or 1920)
    fps = int(canvas.get("fps") or 30)
    render = project.get("render") or {}
    accent = str(render.get("accentColor") or "#B2DD4C")
    primary = str(render.get("primaryColor") or "#FFFFFF")

    tracks = [t for t in (project.get("tracks") or []) if isinstance(t, dict)]
    v_track = next((t for t in tracks if t.get("type") == "video" and (t.get("clips") or [])), None)
    if not v_track:
        raise ValueError("El proyecto no tiene clips de video para recortar.")
    v_clips = sorted((c for c in v_track["clips"] if isinstance(c, dict) and c.get("src")), key=lambda c: float(c.get("start") or 0.0))
    if not v_clips:
        raise ValueError("Pista de video sin archivo fuente.")

    out_dir = ROOT / "data" / "ai_assets" / f"cutout_{project_id[:24]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    base_mp4 = _materialize_base_video(v_clips, out_dir / "base_synced.mp4", width, height, fps)
    dur_info = _probe_video(base_mp4)
    total_dur = max(1.0, float(dur_info.get("duration") or project.get("duration") or 10.0))

    mat_res = extract_person_alpha_video(
        base_mp4,
        out_dir / "person_cutout.mov",
        preview_webm=out_dir / "person_cutout.webm" if bool(body.get("buildPreviewWebm", True)) else None,
        fps=fps,
        work_width=int(body.get("workWidth") or 360),
        work_height=int(body.get("workHeight") or 640),
        downsample_ratio=float(body.get("downsampleRatio") or 0.5),
    )

    head_band = mat_res.get("headBand") or {}
    y_ratio = float(body.get("yRatio") or head_band.get("headMidRatio") or 0.24)
    behind_specs = body.get("behindClips") if isinstance(body.get("behindClips"), list) else None
    if not behind_specs:
        raw_txt = str(body.get("behindText") or project.get("name") or "AI IN RESEARCH").strip()
        b_start = float(body.get("behindStart") or 0.4)
        b_end = min(total_dur, float(body.get("behindEnd") or min(total_dur, 4.4)))
        behind_specs = [{"text": raw_txt, "start": b_start, "end": max(b_start + 1.0, b_end)}]

    behind_clips: List[Dict[str, Any]] = []
    for idx, spec in enumerate(behind_specs):
        if not isinstance(spec, dict) or not str(spec.get("text") or "").strip():
            continue
        bs = max(0.0, float(spec.get("start") or 0.0))
        be = min(total_dur, max(bs + 0.8, float(spec.get("end") or (bs + 3.2))))
        mov_p = render_behind_text_overlay(
            str(spec["text"]).strip(),
            out_dir / f"behind_{idx:02d}.mov",
            duration=round(be - bs, 3),
            fps=fps,
            width=width,
            height=height,
            y_ratio=float(spec.get("yRatio") or y_ratio),
            accent=accent,
            text_color=primary,
        )
        behind_clips.append({
            "id": f"bh_{idx:02d}",
            "src": os.path.relpath(mov_p, ROOT).replace("\\", "/"),
            "start": round(bs, 3),
            "end": round(be, 3),
            "x": 0.5,
            "y": 0.5,
            "scale": 1.0,
            "text": str(spec["text"]).strip()[:48],
        })

    # Reconstruye orden limpio: v1 (order 1) -> o_behind (order 2) -> o_person (order 3) -> s1 (order 4) -> a1 (order 5)
    other_tracks = [t for t in tracks if t.get("id") not in ("v1", "o_behind", "o_person", "s1") and not (t.get("type") == "video" and t is v_track) and t.get("type") != "subtitles"]
    sub_track = next((t for t in tracks if t.get("type") == "subtitles"), {"id": "s1", "type": "subtitles", "name": "Subtítulos", "clips": []})
    base_rel = os.path.relpath(base_mp4, ROOT).replace("\\", "/")
    person_rel = os.path.relpath(mat_res["path"], ROOT).replace("\\", "/")
    person_clip: Dict[str, Any] = {
        "id": "person_alpha_01",
        "src": person_rel,
        "start": 0.0,
        "in": 0.0,
        "out": round(total_dur, 3),
        "end": round(total_dur, 3),
        "x": 0.5,
        "y": 0.5,
        "scale": 1.0,
        "role": "person_cutout",
    }
    if mat_res.get("previewPath"):
        person_clip["previewSrc"] = os.path.relpath(mat_res["previewPath"], ROOT).replace("\\", "/")

    project["duration"] = round(total_dur, 3)
    project["tracks"] = [
        {"id": "v1", "type": "video", "name": "Fondo Original", "order": 1, "clips": [
            {"id": "base_01", "src": base_rel, "start": 0.0, "in": 0.0, "out": round(total_dur, 3), "end": round(total_dur, 3)}
        ]},
        {"id": "o_behind", "type": "overlay", "name": "Texto Detrás", "order": 2, "clips": behind_clips},
        {"id": "o_person", "type": "overlay", "name": "Persona Recortada (Alfa)", "order": 3, "clips": [person_clip]},
        {**sub_track, "order": 4},
        *[{**ot, "order": 5 + i} for i, ot in enumerate(other_tracks)],
    ]
    saved = pe.save_project(project_id, project)
    return {
        "ok": True,
        "project": saved,
        "matting": mat_res,
        "behindCount": len(behind_clips),
        "baseVideo": base_rel,
        "personCutout": person_rel,
    }


__all__ = [
    "ensure_rvm_model",
    "clean_alpha_matte",
    "estimate_head_band",
    "extract_person_alpha_video",
    "render_behind_text_overlay",
    "apply_person_cutout_to_project",
]
