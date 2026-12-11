"""
24h search cache, media downloading, local caching, Ken Burns animation, and timeline import.
"""

import hashlib
import json
import re
import secrets
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List, Optional

from broll.config import (
    BROLL_CACHE_DIR,
    PROJECT_ROOT,
    SEARCH_CACHE_DIR,
    _call,
    _provider_key,
    _resolve_attr,
    ensure_dirs,
    is_image_path,
)


def _cache_file(cache_key: str) -> Path:
    digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()[:24]
    return Path(_resolve_attr("SEARCH_CACHE_DIR", SEARCH_CACHE_DIR)) / f"{digest}.json"


def _cache_get(cache_key: str, ttl_sec: int = 86400) -> Optional[List[dict]]:
    _call("ensure_dirs", ensure_dirs)
    path = _call("_cache_file", _cache_file, cache_key)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        ts = float(payload.get("ts") or 0.0)
        if time.time() - ts > ttl_sec:
            return None
        items = payload.get("items")
        if isinstance(items, list):
            return items
    except Exception:
        return None
    return None


def _cache_set(cache_key: str, items: List[dict]) -> None:
    _call("ensure_dirs", ensure_dirs)
    path = _call("_cache_file", _cache_file, cache_key)
    try:
        path.write_text(
            json.dumps({"ts": time.time(), "key": cache_key, "items": items}, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def _guess_image_ext(url: str, content_type: str = "") -> str:
    ct = (content_type or "").lower()
    if "png" in ct:
        return ".png"
    if "webp" in ct:
        return ".webp"
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    parsed_path = urllib.parse.urlparse(url or "").path.lower()
    for ext in (".png", ".webp", ".jpeg", ".jpg"):
        if parsed_path.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    return ".jpg"


def _trigger_unsplash_download(download_location: str) -> None:
    if not download_location:
        return
    key = _call("_provider_key", _provider_key, "unsplash")
    if not key:
        return
    try:
        req = urllib.request.Request(
            download_location,
            headers={"Authorization": f"Client-ID {key}", "User-Agent": "ReelsStudio/2.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as _:
            pass
    except Exception:
        pass


def download_broll_clip(video_item: dict) -> Path:
    """Download and cache a stock video or photo from any supported provider."""
    _call("ensure_dirs", ensure_dirs)
    cache_dir = Path(_resolve_attr("BROLL_CACHE_DIR", BROLL_CACHE_DIR))

    local_p = str(video_item.get("local_path") or "").strip()
    if local_p:
        lp = Path(local_p)
        if lp.is_file() and lp.stat().st_size > 1000:
            return lp

    clip_id = re.sub(r"[^\w\-]", "_", str(video_item.get("id") or "clip"))
    provider = str(video_item.get("provider") or "pexels").strip().lower()
    media_type = str(video_item.get("media_type") or "video").strip().lower()
    url = str(video_item.get("url") or "").strip()

    if url.startswith("/api/media?path="):
        rel = urllib.parse.unquote(url.split("path=", 1)[1])
        candidate = (PROJECT_ROOT / rel).resolve()
        if candidate.is_file() and candidate.stat().st_size > 1000:
            return candidate

    file_prefix = "" if clip_id.startswith(f"{provider}_") else f"{provider}_"
    if media_type == "photo":
        ext = _call("_guess_image_ext", _guess_image_ext, url)
        dest_path = cache_dir / f"{file_prefix}{clip_id}{ext}"
        min_bytes = 2000
    else:
        dest_path = cache_dir / f"{file_prefix}{clip_id}.mp4"
        min_bytes = 25000

    # Reuse any existing cached extension for this photo id
    if dest_path.is_file() and dest_path.stat().st_size > min_bytes:
        return dest_path
    if media_type == "photo":
        for alt_ext in (".jpg", ".png", ".webp"):
            alt_p = cache_dir / f"{file_prefix}{clip_id}{alt_ext}"
            if alt_p.is_file() and alt_p.stat().st_size > min_bytes:
                return alt_p

    if not url:
        raise RuntimeError(f"URL vacía para el recurso B-Roll ({clip_id}).")

    if provider == "unsplash" and video_item.get("download_location"):
        _call("_trigger_unsplash_download", _trigger_unsplash_download, str(video_item["download_location"]))

    temp_path = dest_path.with_suffix(f".tmp_{int(time.time() * 1000)}_{secrets.token_hex(3)}")
    req = urllib.request.Request(url, headers={"User-Agent": "ReelsStudio/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if media_type == "photo":
                real_ext = _call("_guess_image_ext", _guess_image_ext, url, resp.headers.get("Content-Type", ""))
                dest_path = cache_dir / f"{file_prefix}{clip_id}{real_ext}"
            with open(temp_path, "wb") as f:
                shutil.copyfileobj(resp, f)
        temp_path.replace(dest_path)
    except Exception as e:
        if temp_path.exists():
            temp_path.unlink()
        raise RuntimeError(f"Error al descargar recurso de {provider} ({clip_id}): {e}")

    return dest_path


def photo_to_video_clip(
    image_path: Path,
    duration: float,
    output_path: Path,
    width: int = 1080,
    height: int = 1920,
    motion: str = "zoom_in",
) -> Path:
    """
    Animate a still photo into a vertical 9:16 H.264 clip with subtle Ken Burns motion.
    NOTE: Passes single frame directly into `zoompan=d=<frames>` without `-loop 1` so
    FFmpeg produces the exact frame count quickly without duplicating cycles.
    """
    _call("ensure_dirs", ensure_dirs)
    dur = max(1.0, float(duration or 4.0))
    fps = 30
    frames = max(fps, int(round(dur * fps)))
    w = max(2, int(width) & ~1)
    h = max(2, int(height) & ~1)
    up_w = max(w + 64, int(round(w * 1.18)) & ~1)
    up_h = max(h + 64, int(round(h * 1.18)) & ~1)

    m = (motion or "zoom_in").strip().lower()
    if m == "zoom_out":
        zp_expr = "z='if(lte(on,1),1.08,max(1.0,zoom-0.0007))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif m == "pan_right":
        zp_expr = f"z='1.06':x='min(iw-iw/zoom,(iw-iw/zoom)*on/{frames})':y='ih/2-(ih/zoom/2)'"
    elif m == "pan_left":
        zp_expr = f"z='1.06':x='max(0,(iw-iw/zoom)*(1-on/{frames}))':y='ih/2-(ih/zoom/2)'"
    else:
        zp_expr = "z='min(zoom+0.0007,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"

    vf = (
        f"scale={up_w}:{up_h}:force_original_aspect_ratio=increase,"
        f"crop={up_w}:{up_h},setsar=1,"
        f"zoompan={zp_expr}:d={frames}:s={w}x{h}:fps={fps},"
        f"format=yuv420p"
    )
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(image_path),
        "-vf", vf,
        "-frames:v", str(frames),
        "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if res.returncode != 0 or not output_path.is_file():
        raise RuntimeError(f"FFmpeg Ken Burns falló para {image_path.name}: {res.stderr}")
    return output_path


def import_broll_item(
    item: dict,
    as_video: bool = True,
    duration: float = 4.0,
    motion: str = "zoom_in",
) -> dict:
    """
    Download a stock photo/video into local cache. When `as_video` is True and the
    item is a photo, renders a cached Ken Burns 9:16 MP4 ready for the timeline.
    """
    _call("ensure_dirs", ensure_dirs)
    cache_dir = Path(_resolve_attr("BROLL_CACHE_DIR", BROLL_CACHE_DIR))
    cached = _call("download_broll_clip", download_broll_clip, item)
    dur = max(1.0, float(item.get("duration") or duration or 4.0))
    if _call("is_image_path", is_image_path, cached):
        if as_video:
            m = re.sub(r"[^\w]", "_", (motion or "zoom_in").lower())
            kb_name = f"kb_{cached.stem}_{int(round(dur * 10))}_{m}.mp4"
            kb_path = cache_dir / kb_name
            if not (kb_path.is_file() and kb_path.stat().st_size > 10000):
                _call("photo_to_video_clip", photo_to_video_clip, cached, dur, kb_path, motion=motion)
            rel = f"data/broll_cache/{kb_path.name}"
            return {"ok": True, "path": str(kb_path), "relPath": rel, "mediaType": "video", "duration": dur}
        rel = f"data/broll_cache/{cached.name}"
        return {"ok": True, "path": str(cached), "relPath": rel, "mediaType": "photo", "duration": dur}

    rel = f"data/broll_cache/{cached.name}"
    return {"ok": True, "path": str(cached), "relPath": rel, "mediaType": "video", "duration": dur}
