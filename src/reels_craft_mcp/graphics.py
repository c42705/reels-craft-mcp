"""Write motion-graphic templates as editable EffectCraft projects and alpha renders."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from reels_craft_mcp import edit_plan, gestures, native_scene, presenter_fx, techniques
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.craft_client import CraftClient, CraftError
from reels_craft_mcp import speech_align as sa
from reels_craft_mcp.graphic_templates import BRANDS, FULLSCREEN, TEMPLATES, Element, build_elements
from reels_craft_mcp.voice_track import timeline_words

FPS = 30
ENTER = 0.35  # motion tokens, SPECS §3.9
EXIT = 0.15
FADE_IN = 0.1  # short, so a scene change never leaves an empty frame
BACKGROUND_ID = "bg_fondo"


def snap(seconds: float) -> float:
    """Round to the frame grid."""
    return round(float(seconds) * FPS) / FPS


def _animate(ec: CraftClient, layer: int, path: str, t0: float, v0: Any, t1: float, v1: Any, ease_out: bool = True) -> None:
    ec.run("prop.addKey", layer=layer, path=path, time=snap(t0), value=v0)
    ec.run("prop.addKey", layer=layer, path=path, time=snap(t1), value=v1)
    eased, side = (t1, "in") if ease_out else (t0, "out")
    ec.run("keys.setEase", layer=layer, path=path, time=snap(eased), side=side, speed=0, influence=80)


def _add_element(ec: CraftClient, el: Element, font: str, duration: float, visible_at_start: bool) -> None:
    cx, cy = el.center
    if el.kind == "text":
        lines = el.text.count("\n") + 1
        pos = [cx if el.justify == "center" else cx - el.size[0] / 2, cy - (lines - 1) * el.leading / 2 + el.font_size * 0.364]
        extra: Dict[str, Any] = {}
        if el.stroke:
            extra = {"stroke": el.stroke, "applyStroke": True, "strokeWidth": 10, "strokeOverFill": False}
        layer = ec.run(
            "layer.newText", text=el.text, name=el.name, position=pos, font=font, style=el.style,
            size=el.font_size, leading=el.leading, fill=el.fill, justify=el.justify, **extra,
        )["layer"]
        if el.expression:
            ec.run("prop.setExpression", layer=layer, path="text/sourceText", expression=el.expression)
    else:
        pos = [cx, cy]
        layer = ec.run("layer.newShape", kind=el.kind, name=el.name, size=list(el.size), fill=el.fill, position=pos)["layer"]

    start, end = el.at, el.at + ENTER
    if not (visible_at_start and el.at == 0):
        _animate(ec, layer, "transform/opacity", start, 0, start + FADE_IN, el.opacity)
    if el.motion == "rise":
        _animate(ec, layer, "transform/position", start, [pos[0], pos[1] + 60], end, pos)
    elif el.motion == "pop":
        _animate(ec, layer, "transform/scale", start, [70, 70], end, [100, 100])
    elif el.motion == "grow_x":
        _animate(ec, layer, "transform/scale", start, [0, 100], end, [100, 100])
    ec.run("prop.addKey", layer=layer, path="transform/opacity", time=snap(duration - EXIT), value=el.opacity)
    ec.run("prop.addKey", layer=layer, path="transform/opacity", time=snap(duration - 1 / FPS), value=0)
    ec.run("keys.setEase", layer=layer, path="transform/opacity", time=snap(duration - EXIT), side="out", speed=0, influence=80)


RENDER_EXT = (".webm", ".mp4", ".mov")  # current formats first; .mov is the old ProRes
RENDER_QUALITY = 90  # visually the same as ProRes in FilmCraft, about 50 times lighter


def render_file(folder: Path, graphic_id: str, version: int, alpha: bool) -> Path:
    """Where a render goes: WebM VP9 keeps the transparency, H.264 is enough for an opaque layer."""
    return folder / f"{graphic_id}_v{version:03d}{'.webm' if alpha else '.mp4'}"


def has_alpha(video: Path) -> bool:
    """True when the render carries transparency (ProRes 4444 or WebM with an alpha channel)."""
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt:stream_tags=alpha_mode",
                           "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    stream = (json.loads(info).get("streams") or [{}])[0]
    return bool(re.match(r"(yuva|rgba|argb|bgra|abgr|gbrap|ya)", str(stream.get("pix_fmt", "")))) or str((stream.get("tags") or {}).get("alpha_mode")) == "1"


def _render(ec: CraftClient, comp: str, output: Path, alpha: bool = True) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    kind = ({"format": "webm", "webmCodec": "vp9", "channels": "rgba", "color": "straight"} if alpha
            else {"format": "h264", "rateControl": "quality", "channels": "rgb"})
    ec.run("renderQueue.add", comp=comp, quality=RENDER_QUALITY, includeProjectLink=True, audio="off", output=str(output), **kind)
    # A long 3D scene on a machine without a graphics card can pass half an hour
    res = ec.run("renderQueue.render", timeout=5400, wait=True)
    if res.get("failed") or not output.is_file():
        raise CraftError(f"EffectCraft no pudo renderizar {output.name}: {json.dumps(res)[:400]}")


def _new_comp(ec: CraftClient, name: str, duration: float) -> None:
    ec.tool("open_project", {"new": True})
    ec.run("comp.new", name=name, width=1080, height=1920, frameRate=FPS, duration=duration)


def beats_with_times(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Plan beats with resolved timeline times (text mode gets them from the voice)."""
    times = manifest.get("beatTimes") or {}
    out = []
    for beat in (manifest.get("editPlan") or {}).get("beats") or []:
        merged = {**beat, **(times.get(beat["id"]) or {})}
        if merged.get("start") is None or merged.get("end") is None:
            raise ValueError(f"El beat {beat['id']} no tiene tiempos: genera antes la voz con synthesize_plan_voice")
        out.append(merged)
    return out


def face_bottom(manifest: Dict[str, Any]) -> Optional[float]:
    """Chin height in the 1080x1920 comp from the YuNet samples (85th percentile), or None."""
    info = (manifest.get("source") or {}).get("mediaInfo") or {}
    samples = [s for s in ((manifest.get("sourceAnalysis") or {}).get("samples") or []) if s.get("face")]
    w, h = float(info.get("width") or 0), float(info.get("height") or 0)
    if not samples or not w or not h or manifest.get("framing") == "fit" or (manifest.get("editPlan") or {}).get("framing") == "fit":
        return None
    scale = max(1080 / w, 1920 / h)  # the source covers the frame
    # YuNet boxes are about 1.25 times taller than wide.
    bottoms = sorted(960 + (s["yRatio"] * h + 0.625 * s["wRatio"] * w - h / 2) * scale for s in samples)
    return round(bottoms[int(0.85 * (len(bottoms) - 1))] + 24, 1)


def resolve_reveals(params: Dict[str, Any], words: List[Dict[str, Any]], start: float, end: float) -> Dict[str, Any]:
    """Turn `revealOn` (spoken words, in order) into `revealAt` seconds inside the graphic."""
    cues = params.get("revealOn")
    if not cues:
        return params
    spoken = [(sa.normalize_text(w["word"]), w["start"]) for w in words if start - 0.05 <= w["start"] < end]
    times, cursor = [], 0
    for cue in cues:
        target = sa.normalize_text(str(cue)).split()
        hit = next((i for i in range(cursor, len(spoken) - len(target) + 1) if target and [s[0] for s in spoken[i:i + len(target)]] == target), None)
        if hit is None:
            raise ValueError(f"«{cue}» de revealOn no se dice en ese tramo, o no en ese orden")
        times.append(round(min(max(0.0, spoken[hit][1] - start - 0.1), end - start - 0.5), 3))
        cursor = hit + len(target)
    return {**params, "revealAt": times}


def _next_version(renders: Path) -> int:
    found = [int(p.stem.rsplit("_v", 1)[1]) for p in renders.glob("*_v*.*") if p.suffix in RENDER_EXT and p.stem.rsplit("_v", 1)[1].isdigit()]
    return max(found, default=0) + 1


def _resolve(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    path = path if path.is_absolute() else root / path
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo del gráfico: {path}")
    return path.resolve()


def _record(root: Path, gid: str, beat_id: str, ecproj: Path, render: Path, version: int, span: List[float], extra: Dict[str, Any]) -> Dict[str, Any]:
    pm.register_graphic(
        root, graphic_id=gid, beat_id=beat_id, ecproj_path=ecproj, render_path=render,
        version=version, timeline_in=span[0], timeline_out=span[1],
    )
    manifest = pm.load_manifest(root)
    manifest["graphics"][gid].update(extra)
    pm.save_manifest(root, manifest)
    return manifest["graphics"][gid]


def planned_graphics(manifest: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Graphics the current plan asks for, keyed by id, with their timeline range."""
    out = {}
    for beat in beats_with_times(manifest):
        spec = beat.get("graphic")
        if spec:
            gid = f"{beat['id']}_{spec['template'].replace('_', '-')}"
            span = [snap(spec.get("start", beat["start"])), snap(spec.get("end", beat["end"]))]
            out[gid] = {"beat": beat, "spec": spec, "range": span}
    return out


def sync_graphics(manifest: Dict[str, Any], root: Optional[Path] = None) -> List[str]:
    """Match built graphics to the plan: move them, retire dropped ones, return the beats to rebuild."""
    planned, built, outdated = planned_graphics(manifest), manifest["graphics"], []
    for gid in [g for g in built if g != BACKGROUND_ID and g not in planned]:
        manifest.setdefault("retiredGraphics", {})[gid] = built.pop(gid)
    for gid, want in planned.items():
        have = built.get(gid)
        length = want["range"][1] - want["range"][0]
        if not have or have.get("planParams") != (want["spec"].get("params") or {}) or abs(have["timelineRange"][1] - have["timelineRange"][0] - length) > 0.5 / FPS:
            outdated.append(want["beat"]["id"])
        elif have.get("footageKey") and root and have["footageKey"] != presenter_fx.footage_key(root, manifest, *want["range"]):
            outdated.append(want["beat"]["id"])  # it carries the presenter inside: moving it would break the lip sync
        else:
            have["timelineRange"] = [round(v, 3) for v in want["range"]]
    return outdated


def human_edited(root: Path, entry: Dict[str, Any]) -> bool:
    """True when the .ecproj no longer matches the version that was rendered."""
    path = root / str(entry.get("ecproj") or "")
    return path.is_file() and pm.file_sha256(path) != entry.get("ecprojSha256")


def _compose(ec: CraftClient, root: Path, manifest: Dict[str, Any], gid: str, want: Dict[str, Any], params: Dict[str, Any], words: List[Dict[str, Any]], chin: Optional[float], brand_id: str) -> Dict[str, Any]:
    """Build one planned graphic in the open EffectCraft process, without saving it."""
    hands = gestures.on_timeline(manifest) if manifest.get("gestures") else []
    beat, spec, (start, end) = want["beat"], want["spec"], want["range"]
    brand = BRANDS.get(brand_id, BRANDS["stargety"])
    elements = build_elements(spec["template"], params, end - start, brand_id, footage=manifest["mode"] == "raw")
    native = native_scene.resolve(gestures.bind(params, words, hands, start, end), words, start, end) if spec["template"] == "scene" else None
    fx = presenter_fx.resolve(params, words, start, end, hands) if spec["template"] == "presenter" else None
    board = techniques.resolve(params, words, start, end, hands) if spec["template"] == "creative" else None
    media: Dict[str, Any] = {}
    if fx or board and techniques.needs_person(board):
        media = presenter_fx.footage(root, manifest, gid, start, end)
    elif board and board.get("speaker") is not False and chin:
        media = presenter_fx.room(root, manifest, gid, start, end) or {}
    levels = presenter_fx.loudness(root, manifest, start, end) if board and getattr(techniques.catalog()[board["technique"]], "VOICE", False) and manifest["mode"] == "raw" else []
    if native:
        native_scene.build(ec, gid, native)
    elif fx:
        presenter_fx.build(ec, gid, fx, media, brand, chin, lambda path: _resolve(root, path))
    elif board:
        techniques.build(ec, gid, board, brand, lambda path: _resolve(root, path), media, chin, levels)
    else:
        _new_comp(ec, gid, end - start)
    for el in elements:
        _add_element(ec, el, brand["font"], end - start, visible_at_start=beat["intent"] == "hook")
    if spec["template"] == "text_behind":
        person = _resolve(root, str(params.get("cutout") or params.get("cutoutFirstFrame") or ""))
        still = {"sequence": True, "frameRate": FPS} if person.suffix == ".png" else {}  # plans made before the WebM
        item = ec.run("file.import", paths=[str(person)], **still)
        ids = item.get("items") if isinstance(item, dict) else item
        layer = ec.run("layer.addItem", item=ids[0], index=1, time=0.0)["layer"]
        ec.run("layer.rename", layer=layer, name="IMG · Persona recortada")
    return {"elements": elements, "native": native, "fx": fx, "board": board, "media": media}


SEEDS = "semillas"  # under 09_review: graphics the draft composed, saved so the build does not compose them again


def _code_hash(spec: Dict[str, Any]) -> str:
    """Changes when the code that composes this graphic changes, so an old seed is never reused."""
    module = {"presenter": presenter_fx, "scene": native_scene, "creative": techniques.catalog().get((spec.get("params") or {}).get("technique"))}.get(spec.get("template"))
    files = [Path(__file__), Path(build_elements.__code__.co_filename)] + ([Path(module.__file__)] if module else [])
    return hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()


def seed_key(root: Path, manifest: Dict[str, Any], gid: str, want: Dict[str, Any], params: Dict[str, Any], words: List[Dict[str, Any]], chin: Optional[float], brand_id: str) -> str:
    """Everything the composition of one graphic depends on."""
    start, end = want["range"]
    spoken = [w for w in words if start - 0.5 <= w["start"] < end + 0.5]
    footage = presenter_fx.footage_key(root, manifest, start, end) if manifest["mode"] == "raw" else ""
    parts = [gid, want["spec"], want["range"], want["beat"].get("intent"), params, spoken, chin, brand_id, manifest["mode"],
             manifest.get("gestures"), footage, _code_hash(want["spec"])]
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _extra(made: Dict[str, Any], spec: Dict[str, Any], params: Dict[str, Any], gid: str) -> Dict[str, Any]:
    """What the manifest keeps about a composed graphic (all but what depends on its render)."""
    native, fx, board, elements, media = made["native"], made["fx"], made["board"], made["elements"], made["media"]
    return {
        "template": spec["template"], "alpha": not (fx or board), "params": params, "planParams": spec.get("params") or {},
        "reveals": native_scene.moments(native) if native else presenter_fx.moments(fx) if fx else techniques.moments(board) if board else sorted({round(el.at, 2) for el in elements if el.at > 0.5}),
        **({"cues": presenter_fx.cues(fx) if fx else techniques.cues(board)} if fx or board else {}),
        **({"footageKey": media["key"]} if media else {}),
        "boxes": [{"id": f"{gid}/{el.name}", "bbox": [round(v, 1) for v in el.bbox]} for el in elements if not el.backdrop],
        "native": bool(native),
    }


def save_seed(ec: CraftClient, root: Path, manifest: Dict[str, Any], gid: str, key: str, made: Dict[str, Any], spec: Dict[str, Any], params: Dict[str, Any]) -> None:
    """Keep the graphic just composed (call it before queueing any render)."""
    folder = root / manifest["layout"]["review"] / SEEDS
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{gid}__*"):
        old.unlink()
    ec.tool("save_project", {"path": str(folder / f"{gid}__{key}.ecproj")})
    (folder / f"{gid}__{key}.json").write_text(json.dumps(_extra(made, spec, params, gid), ensure_ascii=False), encoding="utf-8")


def take_seed(ec: CraftClient, root: Path, manifest: Dict[str, Any], gid: str, key: str) -> Optional[Dict[str, Any]]:
    """Open the draft's composition of this graphic if nothing it depends on changed; None otherwise."""
    folder = root / manifest["layout"]["review"] / SEEDS
    project, meta = folder / f"{gid}__{key}.ecproj", folder / f"{gid}__{key}.json"
    if not (project.is_file() and meta.is_file()):
        return None
    try:
        ec.tool("open_project", {"path": str(project)})
    except CraftError:
        return None
    return json.loads(meta.read_text(encoding="utf-8"))


def prune_seeds(root: Path, manifest: Dict[str, Any]) -> None:
    """Delete the seeds of graphics the plan no longer has."""
    folder = root / manifest["layout"]["review"] / SEEDS
    planned = set(planned_graphics(manifest))
    for old in folder.glob("*__*.*") if folder.is_dir() else []:
        if old.stem.split("__")[0] not in planned:
            old.unlink()


def graphic_stills(project_dir: str, beat_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Storyboard of the planned graphics, to show with the plan before its approval. Builds nothing in the project."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    wanted = set(beat_ids or [])
    words = timeline_words(manifest, beats_with_times(manifest))
    chin = face_bottom(manifest) if manifest["mode"] == "raw" else None
    folder = root / manifest["layout"]["review"] / "stills"
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    with CraftClient("effectcraft") as ec:
        for gid, want in planned_graphics(manifest).items():
            if wanted and want["beat"]["id"] not in wanted:
                continue
            start, end = want["range"]
            params = resolve_reveals(want["spec"].get("params") or {}, words, start, end)
            if chin is not None and want["spec"]["template"] in FULLSCREEN:
                params = {"faceBottom": chin, **params}
            made = _compose(ec, root, manifest, gid, want, params, words, chin, str(manifest.get("brandKit") or "stargety"))
            hits = presenter_fx.moments(made["fx"]) if made["fx"] else techniques.moments(made["board"]) if made["board"] else native_scene.moments(made["native"]) if made["native"] else [el.at for el in made["elements"]]
            last = end - start - 2 / FPS
            times = sorted({snap(min(last, t + 0.3)) for t in hits} | {snap(last)})
            times = times if len(times) <= 4 else [times[round(i * (len(times) - 1) / 3)] for i in range(4)]
            path = folder / f"{gid}.png"
            ec.tool("render_frame", {"times": times, "columns": len(times), "max_side": 640, "path": str(path), "inline": False})
            out.append({"graphicId": gid, "image": path.relative_to(root).as_posix(), "seconds": [round(start + t, 2) for t in times]})
    return {"ok": True, "stills": out}


def build_graphics(project_dir: str, beat_ids: Optional[Iterable[str]] = None, overwrite_edited: bool = False) -> Dict[str, Any]:
    """Create `.ecproj` + light render for every planned graphic, opening the draft's composition when it is still valid."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    plan = manifest.get("editPlan") or {}
    edit_plan.require_approved(plan)
    brand_id = str(manifest.get("brandKit") or "stargety")
    wanted = set(beat_ids or [])
    built, skipped, reused = [], [], []
    todo = {gid: g for gid, g in planned_graphics(manifest).items() if not wanted or g["beat"]["id"] in wanted}
    unknown = wanted - {g["beat"]["id"] for g in todo.values()}
    if unknown:
        raise ValueError(f"Sin gráfico planificado: {', '.join(sorted(unknown))}")
    graphics_dir = root / manifest["layout"]["graphics"]
    words = timeline_words(manifest, beats_with_times(manifest))
    chin = face_bottom(manifest) if manifest["mode"] == "raw" else None
    with CraftClient("effectcraft") as ec:
        for gid, want in todo.items():
            beat, spec, (start, end) = want["beat"], want["spec"], want["range"]
            params = spec.get("params") or {}
            previous = manifest["graphics"].get(gid)
            if previous and human_edited(root, previous) and not overwrite_edited:
                skipped.append({"graphicId": gid, "reason": "El .ecproj tiene cambios manuales; usa refresh_graphic_render"})
                continue
            params = resolve_reveals(params, words, start, end)
            if chin is not None and spec["template"] in FULLSCREEN and "faceBottom" not in params:
                params = {**params, "faceBottom": chin}
            key = seed_key(root, manifest, gid, want, params, words, chin, brand_id)
            extra = take_seed(ec, root, manifest, gid, key)
            if extra:
                reused.append(gid)
            else:
                extra = _extra(_compose(ec, root, manifest, gid, want, params, words, chin, brand_id), spec, params, gid)
            native = extra.pop("native")
            folder = graphics_dir / gid
            folder.mkdir(parents=True, exist_ok=True)
            ecproj = folder / f"{gid}.ecproj"
            ec.tool("save_project", {"path": str(ecproj)})
            version = _next_version(folder / "renders")
            alpha = extra["alpha"]
            render = render_file(folder / "renders", gid, version, alpha)
            _render(ec, gid, render, alpha=alpha)
            entry = _record(root, gid, beat["id"], ecproj, render, version, [start, end], {
                **extra, **({"sceneTop": native_scene.top_in_centre(render), "faceBottom": chin} if native else {}),
            })
            for used in (root / manifest["layout"]["review"] / SEEDS).glob(f"{gid}__{key}.*"):
                used.unlink()
            built.append({"graphicId": gid, "ecproj": entry["ecproj"], "render": entry["currentRender"], "range": [start, end]})
    # reusedFromDraft: graphics opened as the draft composed them, instead of composing them again
    return {"ok": not skipped, "built": built, "skipped": skipped, "reusedFromDraft": reused, "templates": sorted(TEMPLATES)}


def build_background(project_dir: str, duration: float) -> Dict[str, Any]:
    """Animated brand background for text-mode reels (opaque, editable)."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    duration = snap(duration)
    previous = manifest["graphics"].get(BACKGROUND_ID)
    if previous and abs(previous["timelineRange"][1] - duration) < 1 / FPS:
        return previous
    brand = BRANDS.get(str(manifest.get("brandKit")), BRANDS["stargety"])
    folder = root / manifest["layout"]["graphics"] / BACKGROUND_ID
    folder.mkdir(parents=True, exist_ok=True)
    with CraftClient("effectcraft") as ec:
        _new_comp(ec, BACKGROUND_ID, duration)
        ec.run("layer.newSolid", name="BG · Base", color=brand["background"], width=1080, height=1920)
        drift = (("BG · Forma 1", 1300, [140, 260], [420, 520]), ("BG · Forma 2", 1000, [980, 1650], [680, 1380]))
        for name, size, a, b in drift:
            layer = ec.run("layer.newShape", kind="ellipse", name=name, size=[size, size], fill=brand["muted"], position=a)["layer"]
            ec.run("prop.set", layer=layer, path="transform/opacity", value=45)
            ec.run("prop.addKey", layer=layer, path="transform/position", time=0, value=a)
            ec.run("prop.addKey", layer=layer, path="transform/position", time=duration, value=b)
        ecproj = folder / f"{BACKGROUND_ID}.ecproj"
        ec.tool("save_project", {"path": str(ecproj)})
        version = _next_version(folder / "renders")
        render = render_file(folder / "renders", BACKGROUND_ID, version, False)
        _render(ec, BACKGROUND_ID, render, alpha=False)
    return _record(root, BACKGROUND_ID, "bg", ecproj, render, version, [0.0, duration], {"template": "background", "alpha": False, "params": {}, "boxes": []})


def refresh_graphic_render(project_dir: str, graphic_id: str) -> Dict[str, Any]:
    """Render the (possibly hand-edited) `.ecproj` as a new version and relink it in the `.fcproj`."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    entry = manifest["graphics"].get(graphic_id)
    if not entry:
        raise ValueError(f"Gráfico desconocido: {graphic_id}. Disponibles: {', '.join(manifest['graphics']) or 'ninguno'}")
    ecproj, old = root / entry["ecproj"], root / entry["currentRender"]
    edited = human_edited(root, entry)
    version = _next_version(old.parent)
    alpha = entry["alpha"] if "alpha" in entry else (has_alpha(old) if old.is_file() else entry.get("template") != "background")
    render = render_file(old.parent, graphic_id, version, alpha)
    with CraftClient("effectcraft") as ec:
        ec.tool("open_project", {"path": str(ecproj)})
        _render(ec, graphic_id, render, alpha=alpha)
    extra = {k: entry[k] for k in ("template", "params", "planParams", "boxes", "reveals", "cues", "footageKey") if k in entry}
    extra["alpha"] = alpha
    if entry.get("template") == "scene":
        extra.update(sceneTop=native_scene.top_in_centre(render), faceBottom=entry.get("faceBottom"))
    if edited:
        extra["boxesStale"] = True
        if graphic_id not in manifest["manualEdits"]:
            manifest["manualEdits"].append(graphic_id)
            pm.save_manifest(root, manifest)
    relinked = False
    fcproj = (manifest.get("edit") or {}).get("fcproj")
    if fcproj and (root / fcproj).is_file():
        from reels_craft_mcp.timeline import relink_media

        relink_media(root, old, render)
        relinked = True
    new = _record(root, graphic_id, entry["beatId"], ecproj, render, version, entry["timelineRange"], extra)
    return {"ok": True, "graphicId": graphic_id, "version": version, "render": new["currentRender"], "manualEdit": edited, "relinked": relinked}
