"""MCP tools for the gated plan -> graphics -> timeline -> QA pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from reels_craft_mcp import edit_plan, reel_qa
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp import speech_align as sa
from reels_craft_mcp.graphic_templates import TEMPLATE_PARAMS, TEMPLATES
from reels_craft_mcp.graphics import build_graphics, refresh_graphic_render
from reels_craft_mcp.timeline import assemble_reel, export_reel
from reels_craft_mcp.voice_track import synthesize_plan_voice

Args = Dict[str, Any]


def _dir(args: Args) -> str:
    value = str(args.get("projectDir") or "").strip()
    if not value:
        raise ValueError("projectDir es obligatorio")
    return value


def _save_plan(args: Args) -> Dict[str, Any]:
    root, plan = Path(_dir(args)).expanduser().resolve(), args.get("plan")
    errors = edit_plan.validate_plan(plan, set(TEMPLATES))
    manifest = pm.load_manifest(root)
    if not errors and plan["mode"] != manifest["mode"]:
        errors = [f"El proyecto es de modo {manifest['mode']}, no {plan['mode']}"]
    if errors:
        return {"ok": False, "errors": errors, "templates": TEMPLATE_PARAMS}
    draft = {k: v for k, v in plan.items() if k not in ("approval", "status")}
    draft["status"] = "draft"
    manifest["editPlan"] = draft
    pm.save_manifest(root, manifest)
    _write_plan(root, manifest)
    return {"ok": True, "status": "draft", "next": "Ejecuta preflight_check, muestra el plan al usuario y espera su aprobación explícita"}


def _write_plan(root: Path, manifest: Dict[str, Any]) -> None:
    brief = root / manifest["layout"]["brief"]
    brief.mkdir(parents=True, exist_ok=True)
    plan = manifest["editPlan"]
    (brief / "edit_plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if plan["mode"] == "text":
        body = "\n\n".join(f"## {b['id']} · {b['intent']}\n\n{b['text']}" for b in plan["beats"])
        (brief / "guion.md").write_text(f"# {plan['title']}\n\n{body}\n", encoding="utf-8")


_FRAMING_FROM_DETECTION = {"person": "reframe", "fit": "fit", "mixed": "auto"}


def _analyze_source(args: Args) -> Dict[str, Any]:
    """Raw mode, before planning: is there a person on screen? Stores the answer in the manifest."""
    from reels_craft_mcp import person_check

    root = Path(_dir(args)).expanduser().resolve()
    manifest = pm.load_manifest(root)
    source = manifest.get("source") or {}
    src = root / source["relativePath"] if source.get("relativePath") else Path(str(source.get("path") or ""))
    result = person_check.detect_people(src, fps=float(args.get("fps") or 1.0))
    rec = person_check.recommend_framing(result)
    framing = _FRAMING_FROM_DETECTION.get(rec["framing"], "auto")
    manifest["sourceAnalysis"] = {
        "detector": "yunet",
        "frames": result.get("frames", 0),
        "withFace": result.get("withFace", 0),
        "share": rec["share"],
        "medianFaceWidth": rec["medianFaceWidth"],
        "recommendedFraming": framing,
        "reason": rec["reason"],
        "samples": result.get("samples") or [],
    }
    pm.save_manifest(root, manifest)
    return {
        "ok": True,
        "personDetected": rec["share"] >= 0.2,
        "share": rec["share"],
        "recommendedFraming": framing,
        "reason": rec["reason"],
        "next": (
            "Decide en el plan 'framing' (auto|reframe|fit) según el guion, no solo la detección: "
            "recorta (reframe) cuando la persona y su expresión importan; usa fit si hay texto, "
            "pantallas o planos abiertos. Añade 'personality' (tone, pacing calmado|medio|rapido, "
            "punchIns, captionStyle) acorde con lo que se dice."
        ),
    }


def _approve(args: Args) -> Dict[str, Any]:
    root = Path(_dir(args)).expanduser().resolve()
    check = reel_qa.preflight_check(str(root))
    if not check["ok"]:
        return {"ok": False, "error": "El preflight tiene fallos que bloquean", "checks": check["checks"]}
    manifest = pm.load_manifest(root)
    manifest["editPlan"] = edit_plan.approve(manifest["editPlan"], str(args.get("approvedBy") or ""))
    pm.save_manifest(root, manifest)
    _write_plan(root, manifest)
    return {"ok": True, "status": "approved", "approval": manifest["editPlan"]["approval"], "checks": check["checks"]}


def _correct(args: Args) -> Dict[str, Any]:
    root = Path(_dir(args)).expanduser().resolve()
    manifest = pm.load_manifest(root)
    done = {}
    for fix in args.get("corrections") or []:
        done[fix["heard"]] = sa.replace_phrase(manifest["words"], str(fix["heard"]), str(fix["correct"]))
    missing = [k for k, n in done.items() if not n]
    if not done or missing:
        return {"ok": False, "error": f"No aparece en la transcripción: {', '.join(missing) or 'lista vacía'}"}
    for seg in manifest["segments"]:
        seg["text"] = sa.segment_text_from_words(manifest["words"], seg["sourceStart"], seg["sourceEnd"])
    pm.save_manifest(root, manifest)
    return {"ok": True, "replaced": done}


def _set_music(args: Args) -> Dict[str, Any]:
    root = Path(_dir(args)).expanduser().resolve()
    path, licence = Path(str(args.get("path") or "")).expanduser(), str(args.get("license") or "").strip()
    if not path.is_file():
        raise FileNotFoundError(f"No existe la música: {path}")
    if not licence:
        raise ValueError("Indica la licencia o el permiso de uso de la música")
    pm.update_manifest(root, {"music": {"path": str(path.resolve()), "license": licence}})
    _credit(root, path.name, "Música", str(args.get("source") or "Aportada por el usuario"), licence)
    return {"ok": True, "music": path.name}


def _credit(root: Path, asset: str, role: str, source: str, licence: str) -> Dict[str, Any]:
    cells = [c.replace("|", "/").replace("\n", " ").strip() for c in (asset, role, source, licence)]
    if not all(cells):
        raise ValueError("asset, role, source y license son obligatorios")
    path = root / "CREDITS.md"
    text = path.read_text(encoding="utf-8")
    row = f"| {' | '.join(cells)} |\n"
    if row not in text:
        path.write_text(text + row, encoding="utf-8")
    return {"ok": True, "credit": row.strip()}


def _schema(required: List[str], **props: Any) -> Dict[str, Any]:
    return {"type": "object", "required": ["projectDir", *required], "properties": {"projectDir": {"type": "string"}, **props}}


_STR, _BOOL, _IDS = {"type": "string"}, {"type": "boolean", "default": False}, {"type": "array", "items": {"type": "string"}}
REEL_TOOLS: List[Tuple[str, str, Dict[str, Any], Callable[[Args], Dict[str, Any]]]] = [
    ("analyze_source", "Raw mode, run after auto_cut_raw and BEFORE writing the plan: YuNet face detection over the source. Says whether a person is on screen and recommends framing (reframe|fit|auto). The plan then decides framing and personality from the script.", _schema([], fps={"type": "number", "default": 1.0}), _analyze_source),
    ("save_edit_plan", "G1: validate and save the beat plan as a draft (beats, 3-5 hook variants, graphics per beat). Saving always clears a previous approval. Templates: " + "; ".join(f"{k}({v})" for k, v in TEMPLATE_PARAMS.items()), _schema(["plan"], plan={"type": "object"}), _save_plan),
    ("preflight_check", "G1: check plan, media, disk, safe zones, licences and FilmCraft/EffectCraft before asking for approval.", _schema([]), lambda a: reel_qa.preflight_check(_dir(a))),
    ("approve_edit_plan", "G1: record the USER's explicit approval. Never call it without the user having approved this exact plan.", _schema(["approvedBy"], approvedBy=_STR), _approve),
    ("synthesize_plan_voice", "Text mode: one voice clip per beat with word timings. beatIds regenerates only those beats. Voices: edge-tts names or gemini:<voice>.", _schema([], voice={"type": "string", "default": "es-ES-AlvaroNeural"}, beatIds=_IDS), lambda a: synthesize_plan_voice(_dir(a), str(a.get("voice") or "es-ES-AlvaroNeural"), a.get("beatIds"))),
    ("build_graphics", "G2: create an editable EffectCraft .ecproj and a ProRes 4444 alpha render for each planned graphic. Keeps hand-edited projects.", _schema([], beatIds=_IDS, overwriteEdited=_BOOL), lambda a: build_graphics(_dir(a), a.get("beatIds"), bool(a.get("overwriteEdited")))),
    ("correct_transcript", "Raw mode: fix misheard names or terms (captions use the corrected words). corrections=[{heard, correct}].", _schema(["corrections"], corrections={"type": "array", "items": {"type": "object", "required": ["heard", "correct"], "properties": {"heard": _STR, "correct": _STR}}}), _correct),
    ("set_music", "Attach a licensed music file (A3, with editable ducking keyframes) and credit it.", _schema(["path", "license"], path=_STR, license=_STR, source=_STR), _set_music),
    ("add_credit", "Add an attribution row to CREDITS.md for stock, music or images.", _schema(["asset", "role", "source", "license"], asset=_STR, role=_STR, source=_STR, license=_STR), lambda a: _credit(Path(_dir(a)).expanduser().resolve(), *(str(a.get(k) or "") for k in ("asset", "role", "source", "license")))),
    ("assemble_reel", "G2: build the editable FilmCraft .fcproj (A-roll, B-roll, alpha graphics, SFX, music, native captions, markers). Refuses to overwrite manual edits.", _schema([], overwriteEdited=_BOOL), lambda a: assemble_reel(_dir(a), bool(a.get("overwriteEdited")))),
    ("refresh_graphic_render", "Render an edited .ecproj as the next version and relink it in the .fcproj, keeping position and length.", _schema(["graphicId"], graphicId=_STR), lambda a: refresh_graphic_render(_dir(a), str(a.get("graphicId") or ""))),
    ("export_reel", "Export a versioned MP4 (preview or final) at -14 LUFS from the current .fcproj.", _schema([], kind={"type": "string", "enum": ["preview", "final"], "default": "preview"}), lambda a: export_reel(_dir(a), str(a.get("kind") or "preview"))),
    ("qa_report", "G3: run every quality check and write qa_report.json, a contact sheet and informe.md in 09_review.", _schema([]), lambda a: reel_qa.qa_report(_dir(a))),
]
