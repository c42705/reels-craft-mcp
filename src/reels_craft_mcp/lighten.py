"""Make a project lighter without losing what can be edited.

The editable parts are the .ecproj (EffectCraft) and the .fcproj (FilmCraft). The graphic renders are only pictures of
those projects: old ProRes renders become WebM VP9 (with transparency) or H.264 (opaque), which look the same in FilmCraft
and weigh about fifty times less. Nothing the edit still uses is deleted.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.graphics import RENDER_EXT, has_alpha

ALPHA = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "18", "-b:v", "0", "-row-mt", "1", "-cpu-used", "4", "-auto-alt-ref", "0"]
OPAQUE = ["-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p"]


def _size(paths: List[Path]) -> int:
    return sum(p.stat().st_size for p in paths if p.is_file())


def _frames(video: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
                          "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True).stdout
    return int(out.strip().splitlines()[0])


def convert(src: Path) -> Path:
    """The same render in the light format, next to the original."""
    alpha = has_alpha(src)
    dest = src.with_suffix(".webm" if alpha else ".mp4")
    part = dest.with_name(f".{dest.stem}.part{dest.suffix}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), *(ALPHA if alpha else OPAQUE), "-an", str(part)], check=True)
    if _frames(part) != _frames(src):
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{src.name}: la copia ligera no tiene los mismos fotogramas")
    part.replace(dest)
    return dest


def lighten_project(project_dir: str, dry_run: bool = False) -> Dict[str, Any]:
    """Convert ProRes graphic renders, relink them in the .fcproj and delete renders and caches nothing uses."""
    from reels_craft_mcp.timeline import media_in_edit, relink_many

    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    graphics_dir = root / manifest["layout"]["graphics"]
    renders = sorted(p for p in graphics_dir.glob("*/renders/*") if p.is_file())
    before = _size(renders) + _size(list((root / "09_review" / "borrador").glob("*")))
    heavy = {gid: root / g["currentRender"] for gid, g in manifest["graphics"].items() if g["currentRender"].endswith(".mov")}
    if dry_run:
        return {"ok": True, "dryRun": True, "toConvert": sorted(heavy), "rendersMB": round(before / 1e6, 1)}
    done = {gid: convert(src) for gid, src in heavy.items() if src.is_file()}
    if done and (manifest.get("edit") or {}).get("fcproj"):
        relink_many(root, [(heavy[gid], new) for gid, new in done.items()])
    manifest = pm.load_manifest(root)
    for gid, new in done.items():
        entry, rel = manifest["graphics"][gid], new.relative_to(root).as_posix()
        entry["currentRender"], entry["alpha"] = rel, new.suffix == ".webm"
        for v in entry.get("versions") or []:
            if v.get("render", "").endswith(heavy[gid].name):
                v["render"] = rel
    pm.save_manifest(root, manifest)
    used = set(media_in_edit(root)) | {(root / g["currentRender"]).resolve() for g in manifest["graphics"].values()}
    removed = [p for p in graphics_dir.glob("*/renders/*") if p.is_file() and p.suffix in RENDER_EXT and p.resolve() not in used]
    for p in removed:
        p.unlink()
    cache = root / "09_review" / "borrador"
    if cache.is_dir():
        shutil.rmtree(cache)
    after = _size([p for p in graphics_dir.glob("*/renders/*") if p.is_file()])
    return {"ok": True, "converted": sorted(done), "removed": [p.relative_to(root).as_posix() for p in removed],
            "rendersMB": {"before": round(before / 1e6, 1), "after": round(after / 1e6, 1)}}
