"""Preflight (G1) and automatic quality report (G3)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from reels_craft_mcp import creative_direction, edit_plan, qa_checks, scene_build
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.craft_client import CraftClient, CraftError
from reels_craft_mcp import gestures, native_scene, presenter_fx, sfx_library, techniques
from reels_craft_mcp.voice_track import timeline_words
from reels_craft_mcp.graphic_templates import BELOW_FACE, BRANDS, FULLSCREEN, TEMPLATES, build_elements
from reels_craft_mcp.graphics import BACKGROUND_ID, human_edited
from reels_craft_mcp.migrated.design_tokens import contrast_ratio
from reels_craft_mcp.safe_zones import zone
from reels_craft_mcp.timeline import caption_boxes
from reels_craft_mcp.workflows import probe_media

MIN_FREE_GB = 3.0


# Longest allowed static stretch per planned pacing (a calm video may hold a shot longer).
_PACING_QA = {"calmado": 7.5, "medio": 5.0, "rapido": 3.5}

def _check(cid: str, ok: bool, detail: str, blocking: bool = True) -> Dict[str, Any]:
    return {"id": cid, "ok": ok, "detail": detail, "blocking": blocking}


def preflight_check(project_dir: str) -> Dict[str, Any]:
    """Confirm the plan can be built before asking the user to approve it."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    plan = manifest.get("editPlan") or {}
    errors = edit_plan.validate_plan(plan, set(TEMPLATES))
    checks = [_check("plan", not errors, "; ".join(errors) or "Plan válido")]
    if not errors:
        checks += _check_plan_assets(root, manifest, plan)
        checks += scene_build.preflight(root, manifest)
        missing, advice = creative_direction.review_techniques(plan, root)
        checks.append(_check("technique_choice", not missing, "; ".join(missing) or "Técnicas elegidas con su motivo"))
        if advice:
            checks.append(_check("technique_variety", False, "; ".join(advice), blocking=False))
    if plan.get("mode") == "raw":
        rel = (manifest.get("source") or {}).get("path")
        if rel and Path(rel).is_file():
            info = probe_media(Path(rel))
            checks.append(_check("media", info["duration"] > 0 and info["hasAudio"], f"{info['videoCodec']} {info['width']}x{info['height']} {info['duration']} s, audio: {info['hasAudio']}"))
            if info["isVfr"] or info["isHdr"]:
                checks.append(_check("media_format", False, f"VFR: {info['isVfr']}, HDR: {info['isHdr']}: revisa sincronía y color en el preview", blocking=False))
        else:
            checks.append(_check("media", False, "No se encuentra el vídeo original"))
        checks.append(_check("cuts", bool(manifest.get("segments")), f"{len(manifest.get('segments') or [])} cortes de auto_cut_raw"))
    free = shutil.disk_usage(root).free / 1e9
    checks.append(_check("disk", free >= MIN_FREE_GB, f"{free:.1f} GB libres (mínimo {MIN_FREE_GB:g})"))
    for app in ("filmcraft", "effectcraft"):
        try:
            with CraftClient(app, timeout=60):
                checks.append(_check(app, True, "Responde"))
        except (CraftError, OSError) as exc:
            checks.append(_check(app, False, str(exc)[:200]))
    music = manifest.get("music")
    if music:
        checks.append(_check("music_license", bool(music.get("license")), music.get("license") or "Falta la licencia de la música"))
    return {"ok": all(c["ok"] or not c["blocking"] for c in checks), "checks": checks}


def _check_plan_assets(root: Path, manifest: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    problems, boxes = [], []
    for beat in plan["beats"]:
        graphic = beat.get("graphic")
        if graphic:
            span = float(graphic.get("end", beat.get("end", 4.0))) - float(graphic.get("start", beat.get("start", 0.0)))
            params = graphic.get("params") or {}
            try:
                elements = build_elements(graphic["template"], params, span, str(manifest.get("brandKit")), footage=plan["mode"] == "raw")
                if graphic["template"] in ("scene", "presenter", "creative") and plan["mode"] == "raw":  # text mode has no word times yet
                    at = float(graphic.get("start", beat["start"]))
                    hands, spoken = gestures.on_timeline(manifest), timeline_words(manifest, [])
                    if graphic["template"] == "scene":
                        native_scene.resolve(gestures.bind(params, spoken, hands, at, at + span), spoken, at, at + span)
                    elif graphic["template"] == "creative":
                        techniques.resolve(params, spoken, at, at + span, hands)
                    else:
                        presenter_fx.resolve(params, spoken, at, at + span, hands)
                if graphic["template"] == "creative":
                    if techniques.needs_person(params) and plan["mode"] != "raw":
                        raise ValueError(f"{params['technique']} solo funciona con un video grabado")
                    for used in techniques.files(params):
                        if not (Path(used).is_file() or (root / used).is_file()):
                            raise ValueError(f"no existe el archivo {used}")
                if graphic["template"] == "presenter":
                    if plan["mode"] != "raw":
                        raise ValueError("presenter solo funciona con un video grabado")
                    for image in presenter_fx.images(params):
                        file = Path(image).expanduser()
                        if not (file if file.is_absolute() else root / file).is_file():
                            raise ValueError(f"no existe la imagen {file.name}")
                boxes += [{"id": f"{beat['id']}/{e.name}", "bbox": list(e.bbox)} for e in elements if not e.backdrop]
            except (ValueError, TypeError) as exc:
                problems.append(f"{beat['id']}: {exc}")
            if graphic["template"] == "text_behind":
                frame = Path(str(params.get("cutout") or params.get("cutoutFirstFrame") or "")).expanduser()
                if not (frame if frame.is_absolute() else root / frame).is_file():
                    problems.append(f"{beat['id']}: falta cutout (el video de person_cutout_alpha)")
        if beat.get("sfx"):
            problem = sfx_library.check(beat["sfx"])
            try:
                if not problem and plan["mode"] == "raw":
                    sfx_library.planned([beat], timeline_words(manifest, []), gestures.on_timeline(manifest))
            except ValueError as exc:
                problem = str(exc)
            if problem:
                problems.append(f"{beat['id']}: {problem}")
        broll = beat.get("broll")
        if broll:
            path = Path(broll["path"]).expanduser()
            if not (path if path.is_absolute() else root / path).is_file():
                problems.append(f"{beat['id']}: no existe el B-roll {path.name}")
    zones = qa_checks.check_safe_zones(boxes)
    return [_check("assets", not problems, "; ".join(problems) or "Gráficos y B-roll listos"), _check("safe_zones", zones["ok"], zones["detail"])]


def measure_loudness(path: Path) -> Tuple[Optional[float], Optional[float]]:
    """Integrated LUFS and true peak of a finished file."""
    proc = subprocess.run(
        [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, timeout=600,
    )
    tail = proc.stderr[proc.stderr.rfind("Summary:"):]
    lufs, peak = re.search(r"I:\s+(-?[\d.]+) LUFS", tail), re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (float(lufs[1]) if lufs else None), (float(peak[1]) if peak else None)


def contact_sheet(root: Path, manifest: Dict[str, Any], video: Path, duration: float) -> Path:
    """One frame at 0 s and 1.5 s, per beat, and at the middle of each graphic."""
    from PIL import Image, ImageDraw

    times = {0.0, min(1.5, duration / 2)}
    beat_times = manifest.get("beatTimes") or {}
    for beat in manifest["editPlan"]["beats"]:
        t = {**beat, **beat_times.get(beat["id"], {})}
        times.add(round((t["start"] + t["end"]) / 2, 2))
    for gid, g in manifest["graphics"].items():
        if gid != BACKGROUND_ID:
            times.add(round(sum(g["timelineRange"]) / 2 + (g["timelineRange"][1] - g["timelineRange"][0]) * 0.35, 2))
    shots = sorted(t for t in times if t < duration)
    cols, w, h = 4, 360, 640
    sheet = Image.new("RGB", (cols * w, -(-len(shots) // cols) * (h + 26)), "#202020")
    draw = ImageDraw.Draw(sheet)
    for i, t in enumerate(shots):
        proc = subprocess.run(
            [shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True, timeout=60,
        )
        if len(proc.stdout) != w * h * 3:
            continue
        x, y = (i % cols) * w, (i // cols) * (h + 26)
        sheet.paste(Image.frombytes("RGB", (w, h), proc.stdout), (x, y + 26))
        draw.text((x + 8, y + 6), f"t = {t:.2f} s", fill="white")
    out = root / manifest["layout"]["review"] / "hoja_contactos.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _project_checks(root: Path, manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    with CraftClient("filmcraft") as fc:
        fc.run("file.open", path=str(root / manifest["edit"]["fcproj"]))
        media = fc.run("media.status")
        sequence = fc.tool("sequence_inspect")
    bad = [m["name"] for m in media if m.get("status") != "online"]
    outside = [m["name"] for m in media if not Path(m["path"]).resolve().is_relative_to(root)]
    tracks = {t["name"]: t for t in sequence["video"] + sequence["audio"]}
    scene = manifest["edit"].get("scene3d")
    alt_name, graphics_name = ("V8_alt", "V7_Graphics") if scene else ("V4_alt", "V3_Graphics")
    alt = tracks.get(alt_name) or {}
    on_v3 = [c["duration"] / 254_016_000_000 for c in (tracks.get(graphics_name) or {}).get("items", [])]
    expected = [g for k, g in manifest["graphics"].items() if k != BACKGROUND_ID]
    paths = {str(Path(m["path"]).resolve()) for m in media}
    unlinked = [k for k, g in manifest["graphics"].items() if str((root / g["currentRender"]).resolve()) not in paths]
    return [
        _check("media_offline", not bad, f"Media sin conexión: {', '.join(bad)}" if bad else f"{len(media)} archivos en línea"),
        _check("portable", not outside, f"Fuera de la carpeta: {', '.join(outside)}" if outside else "Todo está dentro de la carpeta del proyecto"),
        _check("alternatives", not alt.get("enabled", True), f"{alt_name} deshabilitada" if not alt.get("enabled", True) else f"{alt_name} está activa y se vería en el vídeo"),
        _check("graphics_on_timeline", len(on_v3) >= len(expected) and not unlinked, f"{len(on_v3)} de {len(expected)} gráficos en {graphics_name[:2]}" + (f"; sin vincular: {', '.join(unlinked)}" if unlinked else "")),
        *([_check("scene3d_on_timeline", *_scene_tracks(tracks, manifest))] if scene else []),
    ]


def _scene_tracks(tracks: Dict[str, Any], manifest: Dict[str, Any]) -> Tuple[bool, str]:
    """Every rendered 3D layer has its clip."""
    missing = []
    for layer, name in (("back", "V3_3D_Fondo"), ("presenter", "V5_3D_Presentadora"), ("front", "V6_3D_Objetos")):
        want = sum(layer in p["videos"] for p in (manifest.get("scene3d") or {}).get("parts") or [])
        have = len((tracks.get(name) or {}).get("items", []))
        if have < want:
            missing.append(f"{name} ({have} de {want})")
    want, have = manifest["edit"]["scene3d"].get("texts", 0), len((tracks.get("V4_3D_Textos") or {}).get("items", []))
    if have < want:
        missing.append(f"V4_3D_Textos ({have} de {want})")
    return not missing, f"Faltan capas 3D: {', '.join(missing)}" if missing else "Fondo, textos, presentadora y objetos en sus pistas"


def _hook_visible(graphics: List[Dict[str, Any]], spans: List[List[float]]) -> Dict[str, Any]:
    if graphics:
        return _check("hook_visible", min(g["timelineRange"][0] for g in graphics) <= 1 / 30, "El gráfico del hook empieza en el fotograma 0")
    if spans and spans[0][0] <= 1 / 30:
        return _check("hook_visible", True, "El hook abre con la escena 3D en el fotograma 0")
    return _check("hook_visible", False, "El hook no tiene texto en pantalla")


def _scene_visible(root: Path, manifest: Dict[str, Any], video: Path) -> Dict[str, Any]:
    """The exported picture really shows each 3D layer: an editor can drop one without an error."""
    import numpy as np

    W_, H_ = 270, 480

    def frame(path: Path, t: float) -> Any:
        codec = ["-c:v", "libvpx-vp9"] if path.suffix == ".webm" else []  # the default decoder ignores the alpha
        raw = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", *codec, "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1", "-vf", f"scale={W_}:{H_}", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, timeout=120).stdout
        return np.frombuffer(raw, np.uint8).reshape(H_, W_, 4).astype(float) if len(raw) == W_ * H_ * 4 else None

    bad = []
    for part in (manifest.get("scene3d") or {}).get("parts") or []:
        middle = (part["from"] + part["to"]) // 2
        shown = frame(video, middle / 30)
        layers = {k: frame(root / rel, (middle - part["from"]) / 30) for k, rel in part["videos"].items()}
        if shown is None or any(v is None for v in layers.values()):
            bad.append(f"no se pudo leer {middle / 30:.1f} s")
            continue
        free = np.ones((H_, W_), bool)  # what no layer above covers
        for name in ("front", "presenter", "back"):
            if name not in layers:
                continue
            solid = (layers[name][..., 3] > 250) & free
            free &= layers[name][..., 3] < 5
            # The median ignores captions and titles on top.
            if solid.sum() > 400 and float(np.median(np.abs(shown[..., :3] - layers[name][..., :3])[solid])) > 25:
                bad.append(f"{name} en {middle / 30:.1f} s")
    return _check("scene3d_visible", not bad, f"Capas 3D que no se ven en el vídeo: {', '.join(bad)}" if bad else "Las capas 3D se ven en el vídeo")


def _spoken_words_kept(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Raw mode: every recognised word is in a kept segment or in a discarded take."""
    spans = [(s["sourceStart"], s["sourceEnd"]) for s in manifest["segments"] + manifest["retakes"]]
    lost = [w["word"] for w in manifest["words"] if not any(a - 0.05 <= (w["start"] + w["end"]) / 2 <= b + 0.05 for a, b in spans)]
    return _check("words_kept", not lost, f"Palabras cortadas: {', '.join(lost[:8])}" if lost else "Ningún corte elimina palabras")


def _face_clear(manifest: Dict[str, Any], graphics: Dict[str, Any]) -> Dict[str, Any]:
    """Raw mode: overlays stay below the face unless they take the whole screen."""
    bad = []
    for gid, g in graphics.items():
        p = g.get("params") or {}
        if g["template"] == "scene":
            if float(g.get("sceneTop", 1920)) < float(g.get("faceBottom") or BELOW_FACE[0]) - 1:
                bad.append(gid)
            continue
        overlay = g["template"] not in FULLSCREEN | {"text_behind", "presenter", "creative"} and p.get("layout") != "fullscreen" and p.get("target") is None
        if overlay and min((b["bbox"][1] for b in g.get("boxes") or []), default=1920) < float(p.get("faceBottom") or BELOW_FACE[0]) - 1:
            bad.append(gid)
    return _check("face_clear", not bad, f"Tapan la cara: {', '.join(bad)}" if bad else "Ningún gráfico tapa la cara")


def _caption_layout(manifest: Dict[str, Any], graphics: Dict[str, Any]) -> Dict[str, Any]:
    """Captions stay in their band and never cover a graphic shown at the same time."""
    left, top, right, bottom = zone("captions")
    issues = []
    for cap in caption_boxes(manifest["captionPages"], manifest["editPlan"]["style"]):
        x1, y1, x2, y2 = cap["bbox"]
        if x1 < left or x2 > right or y1 < top or y2 > bottom:
            issues.append(f"{cap['id']} sale de su zona")
        for gid, g in graphics.items():
            if cap["start"] < g["timelineRange"][1] and cap["end"] > g["timelineRange"][0]:
                for b in g.get("boxes") or []:
                    gx1, gy1, gx2, gy2 = b["bbox"]
                    if min(x2, gx2) > max(x1, gx1) and min(y2, gy2) > max(y1, gy1):
                        issues.append(f"{cap['id']} tapa {b['id']}")
    return _check("caption_layout", not issues, "; ".join(issues[:5]) or "Subtítulos en su zona, sin tapar gráficos")


def qa_report(project_dir: str) -> Dict[str, Any]:
    """Evaluate the project and its latest export; writes qa_report.json, the sheet and informe.md."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    plan = manifest.get("editPlan") or {}
    exports = manifest.get("exports") or {}
    rel = exports.get("final") or exports.get("preview")
    if not manifest.get("edit") or not rel:
        raise ValueError("Primero ejecuta assemble_reel y export_reel")
    video = root / rel
    info = probe_media(video)
    words, pages = manifest["timelineWords"], manifest["captionPages"]
    scene = manifest["edit"].get("scene3d") or {"spans": [], "wallWords": []}
    on_wall = set(scene["wallWords"])
    own = {k: g for k, g in manifest["graphics"].items() if k != BACKGROUND_ID}
    hook = plan["beats"][0]
    hook_g = [g for g in own.values() if g["beatId"] == hook["id"]]
    boxes = [b for g in own.values() if not g.get("boxesStale") for b in g.get("boxes") or []]
    # Natural pauses inside a take are kept by design; only the joins between cuts are judged.
    joins = [s["start"] for s in manifest["segments"]] if manifest["mode"] == "raw" else [t["start"] for t in manifest["beatTimes"].values()]
    inside = [[a["end"], b["start"]] for a, b in zip(words, words[1:]) if not any(a["end"] - 0.05 <= j <= b["start"] + 0.05 for j in joins)]
    stale = [k for k, g in manifest["graphics"].items() if human_edited(root, g)]
    brand = BRANDS.get(str(manifest.get("brandKit")), BRANDS["stargety"])
    pairs = [(brand["text"], brand["background"]), (brand["accent"], brand["background"]), (brand["text"], brand["muted"])]
    worst = min(contrast_ratio(a, b) for a, b in pairs)
    credits = (root / "CREDITS.md").read_text(encoding="utf-8") if (root / "CREDITS.md").is_file() else ""
    external = [Path(b["broll"]["path"]).name for b in plan["beats"] if b.get("broll")] + ([Path(manifest["music"]["path"]).name] if manifest.get("music") else [])
    uncredited = [n for n in external if n not in credits]
    lufs, peak = measure_loudness(video)
    checks = [
        _hook_visible(hook_g, scene["spans"]),
        qa_checks.check_visual_change(
            manifest["edit"]["visualChanges"], manifest["edit"]["duration"],
            max_static=_PACING_QA.get(str(((manifest.get("editPlan") or {}).get("personality") or {}).get("pacing") or "medio"), 5.0),
        ),
        qa_checks.check_pauses(words, intentional=inside),
        qa_checks.check_caption_coverage([w for i, w in enumerate(words) if i not in on_wall], pages),
        qa_checks.check_safe_zones(boxes),
        _caption_layout(manifest, own),
        _check("contrast", worst >= 4.5, f"Contraste mínimo {worst:.1f}:1 (AA pide 4,5)"),
        qa_checks.check_loudness(lufs, peak),
        qa_checks.check_duration(info["duration"], plan["targetDurationSec"]),
        _check("sync", abs(info["duration"] - manifest["edit"]["duration"]) <= 0.2, f"Exportado {info['duration']} s, timeline {manifest['edit']['duration']} s"),
        _check("renders_updated", not stale, f"Con cambios sin renderizar (refresh_graphic_render): {', '.join(stale)}" if stale else "Renders al día"),
        _check("credits", not uncredited, f"Sin atribución en CREDITS.md: {', '.join(uncredited)}" if uncredited else "Atribuciones completas"),
        *_project_checks(root, manifest),
    ]
    if scene["spans"]:
        checks.append(_scene_visible(root, manifest, video))
    if manifest["mode"] == "raw":
        checks += [_spoken_words_kept(manifest), _face_clear(manifest, own)]
    sheet = contact_sheet(root, manifest, video, info["duration"])
    notes = [f"{r['id']}: toma descartada en {r['sourceStart']:.1f}-{r['sourceEnd']:.1f} s de la fuente, disponible en V4_alt" for r in manifest.get("retakes") or []]
    notes += [f"{k}: posiciones editadas a mano; revisa las safe zones a ojo" for k, g in own.items() if g.get("boxesStale")]
    if on_wall:
        notes.append(f"{len(on_wall)} palabras se leen en la pared de la escena 3D y no se repiten en los subtítulos (captions.srt las incluye todas)")
    approximate = [k for k, c in (manifest.get("voiceClips") or {}).items() if c.get("aligner") == "proporcional"]
    if approximate:
        notes.append(f"Subtítulos con tiempos aproximados en: {', '.join(approximate)}")
    ok = all(c["ok"] for c in checks)
    report = {"ok": ok, "video": rel, "checks": checks, "notes": notes, "contactSheet": str(sheet.relative_to(root))}
    review = root / manifest["layout"]["review"]
    (review / "qa_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_review(review / "informe.md", manifest, report)
    return {**report, "project": manifest["edit"]["fcproj"]}


def _write_review(path: Path, manifest: Dict[str, Any], report: Dict[str, Any]) -> None:
    plan, times = manifest["editPlan"], manifest.get("beatTimes") or {}
    lines = [f"# Informe de revisión: {plan['title']}", "", f"- Proyecto: `{manifest['edit']['fcproj']}`", f"- Vídeo: `{report['video']}`", f"- QA: {'aprobado' if report['ok'] else 'con fallos'}", "", "## Beats", "", "| Beat | Tiempo | Intención | Tratamiento | Gráfico editable |", "|---|---|---|---|---|"]
    for beat in plan["beats"]:
        t = {**beat, **times.get(beat["id"], {})}
        gfx = ", ".join(f"`{g['ecproj']}`" for g in manifest["graphics"].values() if g["beatId"] == beat["id"]) or "ninguno"
        lines.append(f"| {beat['id']} | {t['start']:.1f}-{t['end']:.1f} s | {beat['intent']} | {beat.get('treatment') or ''} | {gfx} |")
    lines += ["", "## Control de calidad", ""] + [f"- {'OK' if c['ok'] else 'FALLO'} · {c['id']}: {c['detail']}" for c in report["checks"]]
    if report["notes"]:
        lines += ["", "## Conviene revisar", ""] + [f"- {n}" for n in report["notes"]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
