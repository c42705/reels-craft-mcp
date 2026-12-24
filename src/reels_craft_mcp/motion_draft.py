"""Moving draft of a plan, to choose and approve it: every beat at low resolution over the real voice, with captions and sounds.

Nothing of the project is built: the files live in ``09_review/borrador`` and only the beats that change are drawn again.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from reels_craft_mcp import gestures, graphics, native_scene, presenter_fx, sfx_library, techniques
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.craft_client import CraftClient, CraftError
from reels_craft_mcp.graphic_templates import FULLSCREEN
from reels_craft_mcp.voice_track import timeline_words

FPS = graphics.FPS
SIZES = {"third": (360, 640), "half": (540, 960)}
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS)]


def _ff(*args: Any) -> None:
    done = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"ffmpeg: {done.stderr.strip()[-400:]}")


def _key(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:12]


def _code(beat: Dict[str, Any]) -> str:
    """Changes when the code that draws the beat changes, so the draft never shows an old version."""
    spec = beat.get("graphic") or {}
    module = {"presenter": presenter_fx, "scene": native_scene, "creative": techniques.catalog().get((spec.get("params") or {}).get("technique"))}.get(spec.get("template"))
    return hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() if module else ""


def _captions(words: List[Dict[str, Any]], size: tuple[int, int], path: Path) -> None:
    """Short captions where the real ones go, so the layout can be judged."""
    stamp = lambda t: f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"  # noqa: E731
    rows: List[List[Dict[str, Any]]] = []
    for w in words:
        if not rows or len(rows[-1]) == 4 or w["start"] - rows[-1][-1]["end"] > 0.35 or rows[-1][-1]["word"][-1:] in ".?!,":
            rows.append([])
        rows[-1].append(w)
    head = (
        f"[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV\n"
        "Style: C,Inter,64,&H00FFFFFF,&H00101010,&H80000000,-1,1,5,0,8,90,90,1330\n[Events]\nFormat: Start,End,Style,Text\n"
    )
    lines = []
    for i, row in enumerate(rows):
        end = min(row[-1]["end"] + 0.15, rows[i + 1][0]["start"] if i + 1 < len(rows) else row[-1]["end"] + 0.3)
        text = " ".join(str(w["word"]) for w in row).replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: {stamp(row[0]['start'])},{stamp(end)},C,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


def _graphic(ec: CraftClient, comp: str, out: Path, opaque: bool, resolution: str) -> None:
    out.unlink(missing_ok=True)
    kind = {"format": "h264"} if opaque else {"format": "prores", "proresProfile": "4444", "channels": "rgba", "color": "straight"}
    ec.run("renderQueue.add", comp=comp, resolution=resolution, audio="off", output=str(out), **kind)
    res = ec.run("renderQueue.render", timeout=1800, wait=True)
    if res.get("failed") or not out.is_file():
        raise CraftError(f"EffectCraft no pudo dibujar el borrador de {comp}: {json.dumps(res)[:300]}")


def _voice_draft(root: Path, manifest: Dict[str, Any], voice: Optional[str]) -> Dict[str, Any]:
    """Draft of a reel that only has the voice: its 3D scene at 480p with the real voice and the sounds of the scene."""
    from reels_craft_mcp import scene_build, scene_sfx
    from reels_craft_mcp.voice_track import synthesize_plan_voice

    plan = manifest.get("editPlan") or {}
    missing = [b["id"] for b in plan.get("beats") or [] if b["id"] not in scene_build.scene_beats(plan)]
    if missing or not plan.get("scene3d"):
        raise ValueError(f"El borrador en movimiento sin video necesita la escena 3D en todos los beats (faltan: {', '.join(missing) or 'scene3d'}); para el resto usa graphic_stills")
    current = {c["voice"] for c in (manifest.get("voiceClips") or {}).values()}
    spoken = synthesize_plan_voice(str(root), voice or (current.pop() if len(current) == 1 else "es-MX-DaliaNeural"), draft=True)
    done = scene_build.render(str(root), "preview")
    manifest = pm.load_manifest(root)
    folder = root / manifest["layout"]["review"] / "borrador"
    folder.mkdir(parents=True, exist_ok=True)
    listing, sounds, out = folder / "escena.txt", folder / "sonidos.wav", root / manifest["layout"]["review"] / "borrador.mp4"
    listing.write_text("".join(f"file '{(root / p['videos']['single']).as_posix()}'\n" for p in done["parts"]), encoding="utf-8")
    scene_sfx.write_wav(scene_build.Scene(root, manifest).resolved, sounds)
    inputs: List[Any] = ["-f", "concat", "-safe", 0, "-i", listing, "-i", sounds]
    graph, mix = [], "[1:a]"
    for i, (bid, at) in enumerate(manifest["beatTimes"].items()):
        clip = manifest["voiceClips"][bid]
        inputs += ["-i", root / clip["path"]]
        graph.append(f"[{i + 2}:a]atrim={clip['sourceIn']}:{clip['sourceOut']},asetpts=PTS-STARTPTS,adelay={round(at['start'] * 1000)}:all=1[v{i}]")
        mix += f"[v{i}]"
    graph.append(f"{mix}amix=inputs={mix.count('[')}:duration=first:normalize=0,alimiter=limit=0.9[a]")
    _ff(*inputs, "-filter_complex", ";".join(graph), "-map", "0:v", "-map", "[a]", *X264, "-crf", "26", "-maxrate", "4M", "-bufsize", "8M", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out)
    return {"ok": True, "draft": out.relative_to(root).as_posix(), "seconds": spoken["duration"], "segments": done["segments"], "rendered": done["rendered"], "gl": done.get("gl"),
            "next": "Enséñalo con la tabla del plan y espera la aprobación explícita"}


def draft_preview(project_dir: str, beat_ids: Optional[Iterable[str]] = None, quality: str = "third", voice: Optional[str] = None) -> Dict[str, Any]:
    """Build ``09_review/borrador.mp4`` from the current plan, approved or not."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    if manifest["mode"] != "raw":
        return _voice_draft(root, manifest, voice)
    if quality not in SIZES:
        raise ValueError(f"quality debe ser {' o '.join(SIZES)}")
    w, h = SIZES[quality]
    wanted = set(beat_ids or [])
    folder = root / manifest["layout"]["review"] / "borrador"
    folder.mkdir(parents=True, exist_ok=True)
    words = timeline_words(manifest, graphics.beats_with_times(manifest))
    chin, brand = graphics.face_bottom(manifest), str(manifest.get("brandKit") or "stargety")
    planned = {g["beat"]["id"]: (gid, g) for gid, g in graphics.planned_graphics(manifest).items()}
    beats = [b for b in graphics.beats_with_times(manifest) if not wanted or b["id"] in wanted]
    if not beats:
        raise ValueError("Ningún beat del plan coincide con beatIds")
    fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={FPS}"
    hands = gestures.on_timeline(manifest) if manifest.get("gestures") else []
    clips, cues, drawn, keep = [], [], [], set()

    with CraftClient("effectcraft") as ec:
        for beat in beats:
            a, b = graphics.snap(beat["start"]), graphics.snap(beat["end"])
            gid, want = planned.get(beat["id"], (None, None))
            footage = presenter_fx.footage_key(root, manifest, a, b)
            clip = folder / f"{beat['id']}_{_key(beat, footage, quality, brand, _code(beat))}.mp4"
            side = clip.with_suffix(".json")
            clips.append(clip)
            keep |= {clip.name, side.name}
            if not (clip.is_file() and side.is_file()):
                base = folder / "base.mp4"
                shot = (beat.get("broll") or {}).get("path")
                if shot:
                    _ff("-stream_loop", -1, "-i", graphics._resolve(root, shot), "-t", f"{b - a:.4f}", "-an", "-vf", fit, *X264, base)
                else:
                    got = presenter_fx.room(root, manifest, f"borrador_{beat['id']}", a, b)
                    if got:
                        source = ["-i", got["room"]]
                    else:
                        raise ValueError("El borrador necesita que la persona llene el cuadro (framing distinto de fit)")
                    _ff(*source, "-t", f"{b - a:.4f}", "-an", "-vf", fit, *X264, base)
                    for junk in got["room"].parent.glob(f"borrador_{beat['id']}_*"):
                        junk.unlink()
                found: List[Any] = []
                if want:
                    start, end = want["range"]
                    params = graphics.resolve_reveals(want["spec"].get("params") or {}, words, start, end)
                    if chin is not None and want["spec"]["template"] in FULLSCREEN:
                        params = {"faceBottom": chin, **params}
                    made = graphics._compose(ec, root, manifest, gid, want, params, words, chin, brand)
                    seed = graphics.seed_key(root, manifest, gid, want, params, words, chin, brand)
                    graphics.save_seed(ec, root, manifest, gid, seed, made, want["spec"], params)
                    opaque = bool(made["fx"] or made["board"])
                    layer = folder / ("capa.mp4" if opaque else "capa.mov")
                    _graphic(ec, gid, layer, opaque, quality)
                    found = presenter_fx.cues(made["fx"]) if made["fx"] else techniques.cues(made["board"]) if made["board"] else []
                    _ff("-i", base, "-itsoffset", f"{start - a:.4f}", "-i", layer, "-filter_complex", f"[1]scale={w}:{h}[g];[0][g]overlay=eof_action=pass[v]", "-map", "[v]", "-t", f"{b - a:.4f}", *X264, clip)
                    found = [[round(start - a + t, 3), s] for t, s in found]
                    layer.unlink()
                    base.unlink()
                else:
                    base.replace(clip)
                side.write_text(json.dumps(found), encoding="utf-8")
                drawn.append(beat["id"])
            cues += [(a + t, s) for t, s in json.loads(side.read_text(encoding="utf-8"))]

    start = graphics.snap(beats[0]["start"])
    cues += sfx_library.planned(beats, words, hands)
    listing, subs = folder / "lista.txt", folder / "subtitulos.ass"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    spans = [(b["start"], b["end"]) for b in beats]
    out_words, shift = [], 0.0
    for lo, hi in spans:
        out_words += [{**x, "start": x["start"] - lo + shift, "end": x["end"] - lo + shift} for x in words if lo - 0.02 <= x["start"] < hi - 0.02]
        shift += hi - lo
    _captions(out_words, (w, h), subs)

    # Voice: the same cuts as the reel. Sounds: the ones each graphic brings.
    voice = root / str((manifest.get("audio") or {}).get("voiceCleanFull") or "")
    voice = voice if voice.is_file() else _source(root, manifest)
    graph, parts = [], 0
    for lo, hi in spans:
        for seg in manifest["segments"]:
            x, y = max(lo, seg["start"]), min(hi, seg["end"])
            if y - x > 0.005:
                at = seg["sourceStart"] + x - seg["start"]
                graph.append(f"[1:a]atrim={at:.4f}:{at + y - x:.4f},asetpts=PTS-STARTPTS[a{parts}]")
                parts += 1
    graph.append("".join(f"[a{i}]" for i in range(parts)) + f"concat=n={parts}:v=0:a=1,aresample=48000[voz]")
    inputs: List[Any] = ["-f", "concat", "-safe", 0, "-i", listing, "-i", voice]
    mix = "[voz]"
    if not wanted:
        for i, s in enumerate(sfx_library.lay_out(cues, str(manifest.get("projectId") or root.name))):
            inputs += ["-i", s["path"]]
            at = max(0.0, s["start"] - start)
            graph.append(f"[{i + 2}:a]atrim={s.get('in', 0):.3f}:{s.get('in', 0) + s['end'] - s['start']:.3f},asetpts=PTS-STARTPTS,aresample=48000,volume={-14}dB,adelay={int(at * 1000)}:all=1[s{i}]")
            mix += f"[s{i}]"
    graph.append(f"{mix}amix=inputs={mix.count('[')}:duration=first:normalize=0,alimiter=limit=0.9[a]")
    escaped = str(subs).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    graph.append(f"[0:v]ass='{escaped}'[v]")
    out = root / manifest["layout"]["review"] / "borrador.mp4"
    _ff(*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", *X264, "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", out)
    if not wanted:
        graphics.prune_seeds(root, manifest)
        for old in folder.iterdir():
            if old.name not in keep:
                old.unlink()
    return {"ok": True, "draft": out.relative_to(root).as_posix(), "seconds": round(shift, 2), "drawnAgain": drawn, "next": "Enséñalo con la tabla del plan y espera la aprobación explícita"}


def _source(root: Path, manifest: Dict[str, Any]) -> Path:
    from reels_craft_mcp import presenter_cutout

    return presenter_cutout.source_path(root, manifest)
