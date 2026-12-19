"""Cut the presenter out of the A-roll: one transparent WebP per reel frame, in ``05_cutouts``.

Works in short chunks and deletes its heavy intermediates after each one. A frame that is already on disk is
never computed again, so an interrupted run continues where it stopped.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from reels_craft_mcp.scene3d import CUTOUT_MARK

FPS = 30
WIDTH, HEIGHT = 1080, 1920  # the presenter fills the frame: anything smaller looks soft in the final
CHUNK, PREROLL = 90, 12  # frames; the matting model needs a short run-up to settle
FRAME_BYTES = 200_000  # generous size of one finished frame
FLOOR_BYTES = 3_000_000_000  # always left free
ALPHA_VIDEO = "presenter_alpha.webm"
# The one format for a person without background: both editors read it and it is far smaller than any .mov with alpha.
ALPHA_CODEC = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "20", "-b:v", "0", "-g", str(FPS),
               "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", "-tile-columns", "2", "-an"]
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

Matte = Callable[[Path, Path], Any]


def frames(seconds: float) -> int:
    return round(float(seconds) * FPS)


def source_path(root: Path, manifest: dict) -> Path:
    source = manifest.get("source") or {}
    path = root / source["relativePath"] if source.get("relativePath") else Path(str(source.get("path") or ""))
    if not path.is_file():
        raise FileNotFoundError("No se encuentra el video original del proyecto")
    return path


def cutout_key(root: Path, manifest: dict) -> str:
    """Changes when the source, the cuts or the crop change: the frames on disk are then useless."""
    path = source_path(root, manifest)
    pieces = [[frames(s["start"]), frames(s["end"]), s["sourceStart"], _centre(manifest, s)] for s in manifest["segments"]]
    blob = json.dumps([path.name, path.stat().st_size, (manifest.get("source") or {}).get("sha256Head"), pieces, WIDTH, HEIGHT])
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def _centre(manifest: dict, seg: dict) -> float:
    """Horizontal centre of the face in a segment (0-1), from analyze_source."""
    analysis = manifest.get("sourceAnalysis") or {}
    if not any(s.get("face") for s in analysis.get("samples") or []):
        return 0.5
    from reels_craft_mcp.person_check import segment_track

    faces = {**analysis, "samples": [s for s in analysis["samples"] if s.get("face")]}
    return float(segment_track(faces, seg["sourceStart"], seg["sourceEnd"])["medianX"])


def pieces_between(segments: Sequence[dict], a: int, b: int) -> list[tuple[dict, float, int]]:
    """``(segment, source second, frame count)`` that fill the timeline frames [a, b), as FilmCraft places them."""
    out = []
    for seg in segments:
        start, end = frames(seg["start"]), frames(seg["end"])
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            out.append((seg, float(seg["sourceStart"]) + (lo - start) / FPS, hi - lo))
    return out


def _run(args: list[str]) -> None:
    done = subprocess.run([FFMPEG, "-y", "-v", "error", *args], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"ffmpeg falló al preparar el recorte: {done.stderr.strip()[-400:]}")


def _aroll(src: Path, manifest: dict, a: int, b: int, out: Path) -> None:
    """The edited A-roll between two timeline frames, 9:16 around the face, without sound."""
    pieces = pieces_between(manifest["segments"], a, b)
    if sum(n for _, _, n in pieces) != b - a:
        raise ValueError(f"Los cortes no cubren el tramo {a / FPS:.2f}-{b / FPS:.2f} s")
    inputs, graph = [], ""
    for i, (seg, at, n) in enumerate(pieces):
        inputs += ["-ss", f"{at:.4f}", "-t", f"{n / FPS + 0.5:.4f}", "-i", str(src)]
        graph += (
            f"[{i}:v:0]fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={WIDTH}:{HEIGHT}:'min(max(iw*{_centre(manifest, seg):.4f}-{WIDTH // 2},0),iw-{WIDTH})':(ih-{HEIGHT})/2,"
            f"setsar=1,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS[p{i}];"
        )
    graph += "".join(f"[p{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=0[v]"
    _run([*inputs, "-filter_complex", graph, "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)])


def _matte(clip: Path, out: Path) -> None:
    from reels_craft_mcp.config import sync_migrated_env
    import person_matting

    sync_migrated_env()
    person_matting.extract_person_alpha_video(clip, out, fps=FPS, work_width=720, work_height=1280, downsample_ratio=0.5)


def folder(root: Path, manifest: dict) -> Path:
    return root / manifest["layout"].get("cutouts", "05_cutouts") / "presenter"


def alpha_video_path(root: Path, manifest: dict) -> Path:
    return folder(root, manifest).parent / ALPHA_VIDEO


def alpha_video(root: Path, manifest: dict) -> Path | None:
    """All the cut-out frames as one transparent video that starts at second 0 of the reel; ``None`` without frames.

    It is the copy people keep and reuse; the frames are working files. VP9 because both editors read its alpha and
    it is about 25 times smaller than ProRes 4444, whose alpha FilmCraft and EffectCraft did not show reliably.
    """
    src, out = folder(root, manifest), alpha_video_path(root, manifest)
    made = {int(f.stem): f for f in src.glob("[0-9]*.webp")} if src.is_dir() else {}
    if not made:
        return out if out.is_file() else None
    if out.is_file() and out.stat().st_mtime >= max(f.stat().st_mtime for f in made.values()):
        return out
    part = out.with_name(f".{out.stem}.part.webm")
    with tempfile.TemporaryDirectory() as tmp:
        blank = Path(tmp) / "blank.webp"
        _run(["-i", str(next(iter(made.values()))), "-vf", "format=yuva420p,colorchannelmixer=aa=0", "-frames:v", "1", "-c:v", "libwebp", "-lossless", "1", str(blank)])
        for f in range(max(made) + 1):  # stretches without a cutout stay transparent, so times match the reel
            (Path(tmp) / _name(f)).symlink_to(made[f].resolve() if f in made else blank)
        _run(["-framerate", str(FPS), "-i", str(Path(tmp) / "%05d.webp"), *ALPHA_CODEC, str(part)])
    part.replace(out)
    return out


def to_alpha_webm(movie: Path, out: Path) -> Path:
    """Turn a movie with alpha into the WebM that is kept."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(f".{out.stem}.part.webm")
    _run(["-i", str(movie), *ALPHA_CODEC, str(part)])
    part.replace(out)
    return out


def _name(frame: int) -> str:
    return f"{frame:05d}.webp"


def pending(directory: Path, ranges: Iterable[tuple[int, int]], chunk: int = CHUNK) -> list[tuple[int, int]]:
    """Chunks inside ``ranges`` with at least one frame missing."""
    todo = []
    for a, b in ranges:
        for lo in range(a, b, chunk):
            hi = min(b, lo + chunk)
            if any(not (directory / _name(f)).is_file() for f in range(lo, hi)):
                todo.append((lo, hi))
    return todo


def check_disk(directory: Path, todo: Sequence[tuple[int, int]], free: int | None = None) -> None:
    """Refuse before starting when the result plus the largest intermediate does not fit."""
    if not todo:
        return
    biggest = max(b - a for a, b in todo) + PREROLL
    need = biggest * WIDTH * HEIGHT * 4 + sum(b - a for a, b in todo) * FRAME_BYTES + FLOOR_BYTES
    free = shutil.disk_usage(directory).free if free is None else free
    if free < need:
        raise OSError(f"No hay espacio para recortar a la presentadora: hacen falta {need / 1e9:.1f} GB libres y quedan {free / 1e9:.1f} GB.")


def cut_presenter(root: Path, manifest: dict, ranges: Sequence[tuple[int, int]], *, matte: Matte = _matte, chunk: int = CHUNK) -> dict:
    """Make sure every frame in ``ranges`` (timeline frames) exists. Returns ``{folder, made, reused}``."""
    if manifest.get("mode") != "raw" or not manifest.get("segments"):
        raise ValueError("El recorte necesita un proyecto de video grabado con cortes (auto_cut_raw)")
    src, out = source_path(root, manifest), folder(root, manifest)
    key, mark = cutout_key(root, manifest), out / CUTOUT_MARK
    if out.is_dir():
        known = json.loads(mark.read_text(encoding="utf-8")).get("key") if mark.is_file() else None
        if known != key:
            if known is None and any(out.iterdir()):
                raise FileExistsError(f"{out.relative_to(root)} contiene archivos que no creó el motor: muévelos antes de recortar")
            shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    mark.write_text(json.dumps({"key": key, "fps": FPS, "size": [WIDTH, HEIGHT]}) + "\n", encoding="utf-8")
    for left in out.glob(".work-*"):  # from an interrupted run
        shutil.rmtree(left, ignore_errors=True)
    ranges = [(a, b) for a, b in ranges if b > a]
    todo = pending(out, ranges, chunk)
    check_disk(out, todo)
    made = 0
    for lo, hi in todo:
        check_disk(out, [(lo, hi)])
        first = max(0, lo - PREROLL)
        with tempfile.TemporaryDirectory(dir=out, prefix=".work-") as tmp:
            clip, alpha, done = Path(tmp) / "aroll.mp4", Path(tmp) / "alpha.mov", Path(tmp) / "frames"
            done.mkdir()
            _aroll(src, manifest, first, hi, clip)
            matte(clip, alpha)
            _run(["-i", str(alpha), "-vf", f"select='gte(n,{lo - first})',format=yuva420p", "-fps_mode", "passthrough", "-c:v", "libwebp", "-quality", "88", "-start_number", str(lo), str(done / "%05d.webp")])
            got = sorted(done.iterdir())
            if len(got) != hi - lo:
                raise RuntimeError(f"El recorte devolvió {len(got)} fotogramas y se esperaban {hi - lo}")
            for f in got:
                f.replace(out / f.name)
        made += hi - lo
    total = sum(b - a for a, b in ranges)
    return {"folder": out.relative_to(root).as_posix(), "made": made, "reused": total - made}
