"""3D scene of a project: from ``editPlan.scene3d`` to stills, renders and the layers the timeline places.

The scene is shown only in the beats whose creative resource is ``3d``; a plan without them never gets here.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp import edit_plan, presenter_cutout, scene3d, scene_text
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.graphics import FPS, beats_with_times
from reels_craft_mcp.scene3d import SceneError
from reels_craft_mcp.speech_align import normalize_text
from reels_craft_mcp.voice_track import timeline_words

PREVIEW_SCALE = 4 / 9  # 480x854
LAYER_BYTES_SEC = {"single": 2_000_000, "back": 2_000_000, "presenter": 4_000_000, "front": 4_000_000}  # generous, one second at 1080x1920
FLOOR_BYTES = 3_000_000_000
STALE_WORK_SEC = 6 * 3600
Span = Tuple[int, int]


def scene_beats(plan: Dict[str, Any]) -> List[str]:
    """Ids of the beats the creative direction gave to 3D."""
    beats = (plan.get("creative") or {}).get("beats") or []
    # A beat with a native EffectCraft scene is already solved: it does not need the external renderer.
    native = {b.get("id") for b in plan.get("beats") or [] if isinstance(b, dict) and isinstance(b.get("graphic"), dict) and b["graphic"].get("template") == "scene"}
    return [b["beatId"] for b in beats if isinstance(b, dict) and b.get("resource") == "3d" and b.get("beatId") and b["beatId"] not in native]


def spans(plan: Dict[str, Any], beats: Sequence[Dict[str, Any]], duration: float) -> List[Span]:
    """Frame stretches [a, b) with 3D on screen; neighbouring beats become one."""
    wanted, out = set(scene_beats(plan)), []
    total = round(duration * FPS)
    for beat in beats:
        if beat["id"] not in wanted:
            continue
        a, b = max(0, round(beat["start"] * FPS)), min(total, round(beat["end"] * FPS))
        if b <= a:
            continue
        if out and a - out[-1][1] <= 1:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


class Scene:
    """Everything that decides how the scene of a project looks, read once."""

    def __init__(self, root: Path, manifest: Dict[str, Any], spec: Optional[Dict[str, Any]] = None) -> None:
        self.root, self.manifest, self.plan = root, manifest, manifest.get("editPlan") or {}
        self.spec = copy.deepcopy(spec if spec is not None else self.plan.get("scene3d"))
        if not self.spec:
            raise SceneError(['El plan no tiene escena: añade "scene3d" al plan o pasa "spec".'])
        errors = edit_plan.validate_scene(self.spec)
        if errors:
            raise SceneError(errors)
        raw = manifest.get("mode") == "raw"
        if raw and not manifest.get("segments"):
            raise SceneError(["El proyecto no tiene cortes: ejecuta antes auto_cut_raw."])
        self.beats = beats_with_times(manifest)
        self.words = timeline_words(manifest, self.beats)
        self.duration = float(manifest["segments"][-1]["end"] if raw else self.beats[-1]["end"])
        self.spans = spans(self.plan, self.beats, self.duration)
        self.out = root / manifest["layout"]["graphics"] / "scene3d"
        # A presenter without "frames" is the speaker of this video, cut out by the engine.
        self.auto_presenter = isinstance(self.spec.get("presenter"), dict) and not self.spec["presenter"].get("frames")
        if self.auto_presenter and not raw:
            raise SceneError(['"presenter" sin "frames" necesita un video grabado: en modo texto indica la carpeta de fotogramas o quítalo.'])
        self.resolved = scene3d.resolve_spec(self.spec, self.words, self.duration, root)  # every anchor, before any slow work

    def fingerprint(self) -> str:
        """Changes when an existing render no longer matches the plan, the words or the cuts."""
        module = self.spec.get("module")
        drawn = self.spec
        if scene_text.is_native(drawn):  # native words are not in the render: changing them does not age it
            drawn = {k: v for k, v in drawn.items() if k != "words"}
        blob = [drawn, self.words, self.spans, self.duration,
                pm.file_sha256(self.root / module) if module else None,
                presenter_cutout.cutout_key(self.root, self.manifest) if self.auto_presenter else None]
        return hashlib.sha256(json.dumps(blob, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]

    def with_presenter(self, ranges: Sequence[Span]) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        """The spec with its presenter frames on disk, and what the cutout did."""
        if not self.auto_presenter:
            return self.spec, None
        cut = presenter_cutout.cut_presenter(self.root, self.manifest, ranges)
        return {**self.spec, "presenter": {**self.spec["presenter"], "frames": cut["folder"]}}, cut


def open_scene(project_dir: str, spec: Optional[Dict[str, Any]] = None) -> Scene:
    root = Path(project_dir).expanduser().resolve()
    return Scene(root, pm.load_manifest(root), spec)


def _check_machine() -> None:
    missing = scene3d.requirements()
    if missing:
        raise SceneError(missing)


def catalog() -> Dict[str, Any]:
    """Pieces and moves the creative direction can combine."""
    return {
        "ok": True,
        "objects": scene3d.OBJECTS, "enter": list(scene3d.ENTER), "exit": list(scene3d.EXIT),
        "actions": list(scene3d.ACTION), "tracks": list(scene3d.TRACKS),
        "guide": str(scene3d.TOOL_DIR / "README.md"),
        "missing": scene3d.requirements(),
        "next": 'Usa 3D solo si el guion gana con ello. La escena va en plan.scene3d y se ve en los beats con recurso "3d" de plan.creative. Prueba con scene3d_stills.',
    }


def stills(project_dir: str, times: Optional[Sequence[Any]] = None, spec: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sample frames, before the plan is approved. ``times`` accepts seconds or word anchors."""
    scene = open_scene(project_dir, spec)
    _check_machine()
    last = max(0.0, scene.duration - 1 / FPS)
    if times:
        at = [min(last, scene3d.resolve_time(t, scene.words, scene.duration, f"times[{i}]")) for i, t in enumerate(times)]
    else:
        at = [round((a + (b - a) * k) / FPS, 3) for a, b in scene.spans or [(0, round(scene.duration * FPS))] for k in (0.25, 0.75)]
    if len(at) > 12:
        raise SceneError(["Pide como mucho 12 fotogramas por llamada."])
    frames = sorted({min(round(t * FPS), max(0, round(scene.duration * FPS) - 1)) for t in at})
    spec_, cut = scene.with_presenter([(f, f + 1) for f in frames])
    out = scene.root / scene.manifest["layout"]["review"] / "escena3d"
    for old in out.glob("still_*"):
        old.unlink()
    paths = scene3d.render_stills(scene.root, spec_, scene.words, scene.duration, out, [f / FPS for f in frames])
    return {"ok": True, "stills": [{"t": round(f / FPS, 3), "path": p} for f, p in zip(frames, paths)], "cutout": cut, "spans": _seconds(scene.spans)}


def _seconds(found: Sequence[Span]) -> List[List[float]]:
    return [[round(a / FPS, 3), round(b / FPS, 3)] for a, b in found]


def _check_disk(out: Path, seconds: float, layers: Sequence[str], scale: float, free: Optional[int] = None) -> None:
    """Every layer is stored twice: by segments, to reuse them, and joined."""
    need = seconds * 2 * sum(LAYER_BYTES_SEC[k] for k in layers) * scale ** 2 + FLOOR_BYTES
    free = shutil.disk_usage(out).free if free is None else free
    if free < need:
        raise OSError(f"No hay espacio para el render 3D: hacen falta {need / 1e9:.1f} GB libres y quedan {free / 1e9:.1f} GB.")


def render(project_dir: str, mode: str = "preview", scale: Optional[float] = None) -> Dict[str, Any]:
    """Draw the stretches with 3D. ``final`` writes layers and sound for the timeline and needs the approved plan."""
    if mode not in scene3d.MODES:
        raise ValueError("mode debe ser preview o final")
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    if mode == "final":
        edit_plan.require_approved(manifest.get("editPlan") or {})
    elif scale is not None and scale > PREVIEW_SCALE + 1e-6:
        raise ValueError("El preview llega a 480p (scale 0.444); para más resolución usa mode=final con el plan aprobado")
    scene = Scene(root, manifest)
    if not scene.spans:
        raise SceneError(['Ningún beat de plan.creative tiene el recurso "3d": la escena no se vería.'])
    _check_machine()
    factor = scale if scale is not None else (PREVIEW_SCALE if mode == "preview" else 1.0)
    cache = scene.out / "cache" / mode
    cache.mkdir(parents=True, exist_ok=True)
    for left in cache.glob(".work-*"):  # from an interrupted run; a recent one may still be in use
        if time.time() - left.stat().st_mtime > STALE_WORK_SEC:
            shutil.rmtree(left, ignore_errors=True)
    length = sum(b - a for a, b in scene.spans) / FPS
    _check_disk(scene.out, length, [k for k in scene3d.MODES[mode] if k != "presenter" or scene.spec.get("presenter")], factor)
    print_ = scene.fingerprint()
    spec, cut = scene.with_presenter(scene.spans)
    if mode == "final" and scene_text.is_native(spec):
        spec = {k: v for k, v in spec.items() if k != "words"}  # the timeline adds them as FilmCraft text
    done = scene3d.render_scene(root, spec, scene.words, scene.duration, scene.out, mode=mode, scale=factor, ranges=scene.spans, gl="auto")
    parts = [{"from": p["from"], "to": p["to"], "videos": {k: _rel(root, v) for k, v in p["videos"].items()}} for p in done["parts"]]
    result = {"ok": True, "mode": mode, "parts": parts, "spans": _seconds(scene.spans), "cutout": cut, "gl": done.get("gl"), **{k: done[k] for k in ("segments", "rendered", "reused", "frames")}}
    if mode == "final":
        from reels_craft_mcp import scene_sfx

        wav = root / manifest["layout"]["sfx"] / "scene3d.wav"
        if scene.auto_presenter and (video := presenter_cutout.alpha_video(root, manifest)):
            result["presenterVideo"] = _rel(root, video)
        result["sounds"] = scene_sfx.write_wav(scene.resolved, wav)
        # Read again: the render can take long and another tool may have written the manifest meanwhile.
        manifest = pm.load_manifest(root)
        manifest["scene3d"] = {"fingerprint": print_, "scale": round(factor, 4), "parts": parts, "sfx": _rel(root, wav)}
        pm.save_manifest(root, manifest)
        result["next"] = "Ejecuta assemble_reel: coloca cada capa en su pista"
    return result


def _rel(root: Path, path: str | Path) -> str:
    return Path(path).resolve().relative_to(root).as_posix()


# --- what the timeline needs -------------------------------------------------------------------------------------

def layers(root: Path, manifest: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Rendered layers, wall words and visual changes; ``None`` when the plan has no 3D beats."""
    plan = manifest.get("editPlan") or {}
    if not scene_beats(plan):
        return None
    if not plan.get("scene3d"):
        raise ValueError('El plan reserva beats para 3D pero no tiene "scene3d": añade la escena o cambia su recurso')
    scene, made = Scene(root, manifest), manifest.get("scene3d") or {}
    files = [root / rel for p in made.get("parts") or [] for rel in p["videos"].values()] + ([root / made["sfx"]] if made.get("sfx") else [])
    if not files or made.get("fingerprint") != scene.fingerprint() or not all(f.is_file() for f in files):
        raise ValueError("La escena 3D no está renderizada o cambió el plan, los cortes o las palabras: ejecuta scene3d_render con mode=final")
    return {"parts": made["parts"], "sfx": made["sfx"], "wallWords": wall_words(scene), "changes": _changes(scene),
            "texts": scene_text.text_clips(scene.resolved, scene.spans) if scene_text.is_native(scene.spec) else []}


def _inside(scene: Scene, t: float) -> bool:
    return any(a / FPS - 1e-6 <= t < b / FPS for a, b in scene.spans)


def wall_words(scene: Scene) -> List[int]:
    """Indexes of the spoken words that can be read on the wall while they are said."""
    pages = [(p["at"], p["until"], set(normalize_text(" ".join(p["lines"])).split())) for p in (scene.resolved.get("words") or {}).get("pages") or []]
    out = []
    for i, word in enumerate(scene.words):
        middle, tokens = (word["start"] + word["end"]) / 2, normalize_text(word["word"]).split()
        if tokens and _inside(scene, middle) and any(a - 0.05 <= middle < b and shown.issuperset(tokens) for a, b, shown in pages):
            out.append(i)
    return out


def _changes(scene: Scene) -> List[float]:
    """Moments when the picture changes inside the scene."""
    r = scene.resolved
    times = [a["at"] for a in r["acts"]] + [p["at"] for p in (r.get("words") or {}).get("pages") or []] + [k["at"] for k in (r.get("camera") or {}).get("keys") or []]
    for obj in r["objects"]:
        times += [obj[k]["at"] for k in ("enter", "exit") if obj.get(k)] + [a["at"] for a in obj.get("actions") or []]
    edges = [e / FPS for span in scene.spans for e in span]
    return sorted({round(t, 3) for t in times if _inside(scene, t)} | {round(e, 3) for e in edges})


def preflight(root: Path, manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Checks for a plan with 3D; nothing for a plan without it."""
    plan = manifest.get("editPlan") or {}
    ids, spec = scene_beats(plan), plan.get("scene3d")
    if not ids and not spec:
        return []

    def check(cid: str, ok: bool, detail: str, blocking: bool = True) -> Dict[str, Any]:
        return {"id": cid, "ok": ok, "detail": detail, "blocking": blocking}

    if not spec:
        return [check("scene3d", False, f'Beats con recurso 3D ({", ".join(ids)}) sin escena: usa un gráfico "scene" (nativo, editable) o, si no alcanza, "scene3d"')]
    if not ids:
        return [check("scene3d", False, 'El plan tiene "scene3d" pero ningún beat de "creative" usa el recurso 3d: no se vería', blocking=False)]
    out = []
    try:
        scene = Scene(root, manifest)
        out.append(check("scene3d", True, f"Escena 3D en {', '.join(ids)} ({sum(b - a for a, b in scene.spans) / FPS:.1f} s, {len(scene.resolved['objects'])} objetos)"))
    except (SceneError, ValueError, KeyError, OSError) as exc:
        out.append(check("scene3d", False, "; ".join(getattr(exc, "errors", None) or [str(exc)])))
    if isinstance(spec, dict) and spec.get("module"):
        out.append(check("scene3d_module", False, f"La escena ejecuta código propio del video: revisa {spec['module']} antes de aprobar", blocking=False))
    missing = scene3d.requirements()
    out.append(check("scene3d_tools", not missing, " ".join(missing) or "Chrome, Node y la biblioteca 3D están listos"))
    covered = [b["id"] for b in plan.get("beats") or [] if b.get("id") in ids and b.get("broll")]
    if covered:
        out.append(check("scene3d_broll", False, f"La escena 3D taparía el B-roll de {', '.join(covered)}", blocking=False))
    return out
