"""
FFmpeg B-Roll Assembly & Cutaways (handles both Video clips and Photos -> Ken Burns).
"""

import concurrent.futures
import math
import secrets
import shutil
import subprocess
import time
from pathlib import Path
from typing import List, Optional, Tuple

from broll.config import _call, _resolve_attr, ensure_dirs, is_image_path, logger
from broll.media_io import download_broll_clip, photo_to_video_clip

_MOTIONS = ("zoom_in", "zoom_out", "pan_right", "pan_left")


def apply_broll_cutaways(
    base_video: Path,
    scenes_data: List[dict],
    output_path: Path,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """
    Inserta clips o fotos animadas de B-Roll (cutaways) sobre un video existente.
    Conserva al 100% la pista de audio original del video base.
    """
    _call("ensure_dirs", ensure_dirs)
    if not scenes_data:
        raise ValueError("No hay escenas de cutaway especificadas.")

    motions = _resolve_attr("_MOTIONS", _MOTIONS)
    temp_dir = output_path.parent / f"cutaways_tmp_{int(time.time() * 1000)}_{secrets.token_hex(2)}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    def _fetch_cutaway(idx_sc: Tuple[int, dict]) -> Optional[dict]:
        idx, sc = idx_sc
        clip_info = sc.get("selected_clip") or sc
        clip_id = str(clip_info.get("id") or "")
        url = clip_info.get("url") or ""
        local_p = clip_info.get("local_path") or ""
        st = float(sc.get("start_time", 0.0))
        en = float(sc.get("end_time", st + float(sc.get("duration", 3.5))))
        if en <= st or (not clip_id and not local_p) or (not url and not local_p):
            return None
        dur = max(1.0, en - st)
        cached_clip = _call("download_broll_clip", download_broll_clip, dict(clip_info, duration=dur))
        if _call("is_image_path", is_image_path, cached_clip):
            anim_path = temp_dir / f"kb_cut_{idx:02d}.mp4"
            _call(
                "photo_to_video_clip", photo_to_video_clip,
                cached_clip,
                duration=dur,
                output_path=anim_path,
                width=width,
                height=height,
                motion=motions[idx % len(motions)],
            )
            cached_clip = anim_path
        return {
            "cached_path": cached_clip,
            "start": round(st, 3),
            "end": round(en, 3),
            "dur": round(dur, 3),
        }

    try:
        workers = min(4, max(1, len(scenes_data)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            fetched = list(executor.map(_fetch_cutaway, list(enumerate(scenes_data))))

        valid_cutaways = [f for f in fetched if f is not None]
        if not valid_cutaways:
            logger.warning("No se pudieron descargar recursos para cutaways; manteniendo video base.")
            shutil.copy2(base_video, output_path)
            return output_path

        valid_cutaways.sort(key=lambda x: x["start"])

        ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
        temp_script = temp_dir / "fc_cutaways.txt"

        cmd = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-i", str(base_video)]
        for c in valid_cutaways:
            cmd += ["-i", str(c["cached_path"])]

        chains = [
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=30,setsar=1[vbase]"
        ]
        v_prev = "[vbase]"

        for idx, c in enumerate(valid_cutaways, start=1):
            st = c["start"]
            en = c["end"]
            b_label = f"[broll{idx}]"
            v_next = f"[vcut{idx}]"
            chains.append(
                f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps=30,setpts=PTS-STARTPTS+{st:.3f}/TB{b_label}"
            )
            chains.append(
                f"{v_prev}{b_label}overlay=0:0:enable='between(t,{st:.3f},{en:.3f})'{v_next}"
            )
            v_prev = v_next

        chains.append(f"{v_prev}format=yuv420p[vout]")
        temp_script.write_text(";\n".join(chains), encoding="utf-8")

        cmd += [
            "-filter_complex_script", str(temp_script),
            "-map", "[vout]",
            "-map", "0:a?",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21",
            "-c:a", "copy",
            str(output_path),
        ]

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if res.returncode != 0:
            cmd[-2] = "aac"
            cmd.insert(-1, "-b:a")
            cmd.insert(-1, "192k")
            subprocess.run(cmd, check=True, timeout=240)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return output_path


def assemble_storyboard_scenes(
    scenes_data: List[dict],
    target_duration: float,
    output_path: Path,
) -> Path:
    """
    Downloads chosen clips or photos in parallel and stitches them into a vertical 9:16 video.
    """
    _call("ensure_dirs", ensure_dirs)
    if not scenes_data:
        raise ValueError("No hay escenas de B-Roll especificadas.")

    def _fetch_clip(sc: dict) -> Optional[Tuple[Path, float]]:
        dur = float(sc.get("duration", 4.0))
        clip_info = sc.get("selected_clip") or sc
        clip_id = str(clip_info.get("id") or "")
        url = clip_info.get("url") or ""
        local_p = clip_info.get("local_path") or ""

        if (not clip_id and not local_p) or (not url and not local_p):
            return None

        cached_file = _call("download_broll_clip", download_broll_clip, dict(clip_info, duration=dur))
        return (cached_file, dur)

    workers = min(6, max(1, len(scenes_data)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(_fetch_clip, scenes_data))

    scene_clips = [r for r in results if r is not None]
    if not scene_clips:
        raise RuntimeError("No se pudo descargar ningún recurso para el Storyboard.")

    return _call(
        "assemble_broll_background", assemble_broll_background,
        scene_clips=scene_clips,
        target_duration=target_duration,
        output_path=output_path,
    )


def assemble_broll_background(
    scene_clips: List[Tuple[Path, float]],
    target_duration: float,
    output_path: Path,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """
    Assembles, crops to 9:16, trims (or animates photos with Ken Burns), and concatenates
    B-roll assets with FFmpeg in parallel.
    """
    _call("ensure_dirs", ensure_dirs)
    if not scene_clips:
        raise ValueError("No hay clips de B-Roll para ensamblar.")

    motions = _resolve_attr("_MOTIONS", _MOTIONS)
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    temp_dir = output_path.parent / f"broll_tmp_{int(time.time() * 1000)}_{secrets.token_hex(3)}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    prepared_parts = []
    try:
        def _process_part(item: Tuple[int, Tuple[Path, float]]) -> Optional[Tuple[int, Path]]:
            idx, (clip_p, dur) = item
            part_out = temp_dir / f"part_{idx:02d}.mp4"
            dur = max(1.5, float(dur))
            clip_p = Path(clip_p)
            if _call("is_image_path", is_image_path, clip_p):
                try:
                    _call(
                        "photo_to_video_clip", photo_to_video_clip,
                        clip_p,
                        duration=dur,
                        output_path=part_out,
                        width=width,
                        height=height,
                        motion=motions[idx % len(motions)],
                    )
                    return (idx, part_out)
                except Exception as e:
                    logger.error("Error animating photo part %d: %s", idx, e)
                    return None

            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},"
                f"fps=30"
            )
            cmd = [
                ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "0",
                "-t", f"{dur:.2f}",
                "-i", str(clip_p),
                "-vf", vf,
                "-an",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                "-threads", "2",
                "-pix_fmt", "yuv420p",
                str(part_out),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if res.returncode == 0 and part_out.is_file():
                return (idx, part_out)
            logger.error("Error preparing B-roll part %d: %s", idx, res.stderr)
            return None

        workers = min(4, max(1, len(scene_clips)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            indexed = list(enumerate(scene_clips))
            raw_parts = list(executor.map(_process_part, indexed))
            valid = [p for p in raw_parts if p is not None]
            valid.sort(key=lambda x: x[0])
            prepared_parts = [p[1] for p in valid]

        if not prepared_parts:
            raise RuntimeError("FFmpeg no pudo procesar ninguno de los recursos de B-Roll.")

        concat_list_file = temp_dir / "concat_list.txt"
        total_dur = sum(dur for _, dur in scene_clips)
        loops_needed = max(1, int(math.ceil(target_duration / max(1.0, total_dur))))
        with open(concat_list_file, "w", encoding="utf-8") as f:
            for _ in range(loops_needed):
                for p in prepared_parts:
                    f.write(f"file '{p.resolve().as_posix()}'\n")

        concat_cmd = [
            ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list_file),
            "-t", f"{target_duration:.2f}",
            "-c:v", "copy",
            str(output_path),
        ]
        subprocess.run(concat_cmd, check=True, timeout=60)

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return output_path
