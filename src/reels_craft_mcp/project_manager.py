"""Per-reel project folder layout and shared edit_manifest.json management."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from reels_craft_mcp.config import OUTPUTS_DIR, load_ai_config

SCHEMA_VERSION = 1
SOURCE_COPY_THRESHOLD_BYTES = 500 * 1024 * 1024  # 500 MB (SPECS §3.6)

DEFAULT_LAYOUT: Dict[str, str] = {
    "brief": "00_brief",
    "source": "01_source",
    "voice": "02_audio/voice",
    "music": "02_audio/music",
    "sfx": "02_audio/sfx",
    "broll": "03_broll",
    "graphics": "04_graphics",
    "cutouts": "05_cutouts",
    "captions": "06_captions",
    "edit": "07_edit",
    "exports": "08_exports",
    "review": "09_review",
}

CANONICAL_TRACKS: Dict[str, str] = {
    "V1": "V1_Aroll",
    "V2": "V2_Broll",
    "V3": "V3_Graphics",
    "V4_alt": "V4_alt",
    "A1": "A1_Voice",
    "A2": "A2_SFX",
    "A3": "A3_Music",
    "S1": "S1_Captions",
}

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(value: str, fallback: str = "reel") -> str:
    """Convert arbitrary text into a clean lowercase filesystem slug."""
    cleaned = _SLUG_RE.sub("-", str(value or "").strip().lower()).strip("-")
    return (cleaned[:48].rstrip("-")) or fallback


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def file_sha256(path: Path, max_bytes: Optional[int] = None) -> str:
    """Compute SHA-256 hex digest (full file or first max_bytes for large video)."""
    h = hashlib.sha256()
    remaining = max_bytes
    with path.open("rb") as fh:
        while True:
            chunk_size = 65536 if remaining is None else min(65536, remaining)
            if chunk_size <= 0:
                break
            buf = fh.read(chunk_size)
            if not buf:
                break
            h.update(buf)
            if remaining is not None:
                remaining -= len(buf)
    return h.hexdigest()


def resolve_projects_root(explicit_dir: Optional[str] = None) -> Path:
    """Resolve the projects root directory (explicit > config/env > fallback outputs)."""
    if explicit_dir and str(explicit_dir).strip():
        return Path(str(explicit_dir).strip()).expanduser().resolve()
    cfg = load_ai_config()
    if cfg.get("projectsDir"):
        return Path(str(cfg["projectsDir"])).expanduser().resolve()
    return OUTPUTS_DIR.resolve()


def _rel_if_inside(root: Path, target: Path) -> Optional[str]:
    try:
        return target.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def _ingest_source(
    project_root: Path,
    source_dir: Path,
    source_path: Path,
    action: str = "auto",
) -> Dict[str, Any]:
    """Apply SPECS §3.6 source ingestion rule (<=500MB hardlink/copy; >500MB ask in G0)."""
    src = source_path.expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source media not found: {src}")

    size_bytes = src.stat().st_size
    size_mb = round(size_bytes / (1024 * 1024), 2)
    act = (action or "auto").strip().lower()

    if act == "auto" and size_bytes > SOURCE_COPY_THRESHOLD_BYTES:
        return {
            "needsSourceDecision": True,
            "sourceMode": "pending_decision",
            "originalPath": str(src),
            "path": str(src),
            "relativePath": None,
            "sizeBytes": size_bytes,
            "sizeMb": size_mb,
            "thresholdMb": round(SOURCE_COPY_THRESHOLD_BYTES / (1024 * 1024), 1),
            "options": ["copy", "move", "reference"],
            "sha256Head": file_sha256(src, max_bytes=4 * 1024 * 1024),
        }

    dest = source_dir / src.name
    source_mode = "reference"
    final_path = src

    if act in {"auto", "hardlink", "copy", "move"}:
        source_dir.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.resolve() == src:
            source_mode = "in_place"
            final_path = dest
        elif act == "move":
            shutil.move(str(src), str(dest))
            source_mode = "moved"
            final_path = dest
        elif act in {"auto", "hardlink"}:
            try:
                if dest.exists():
                    dest.unlink()
                os.link(str(src), str(dest))
                source_mode = "hardlink"
                final_path = dest
            except OSError:
                shutil.copy2(str(src), str(dest))
                source_mode = "copied"
                final_path = dest
        else:
            shutil.copy2(str(src), str(dest))
            source_mode = "copied"
            final_path = dest

    return {
        "needsSourceDecision": False,
        "sourceMode": source_mode,
        "originalPath": str(src),
        "path": str(final_path),
        "relativePath": _rel_if_inside(project_root, final_path),
        "sizeBytes": size_bytes,
        "sizeMb": size_mb,
        "sha256Head": file_sha256(final_path, max_bytes=4 * 1024 * 1024),
    }


def init_project(
    slug: str,
    *,
    mode: str = "raw",
    source_path: Optional[str] = None,
    projects_dir: Optional[str] = None,
    project_dir: Optional[str] = None,
    custom_layout: Optional[Dict[str, str]] = None,
    source_action: str = "auto",
    include_cutouts: bool = True,
    brand_kit: str = "stargety",
    caption_preset: str = "educativo",
) -> Dict[str, Any]:
    """Create or adopt a structured per-reel project folder and edit_manifest.json."""
    clean_slug = slugify(slug)
    proj_mode = "text" if str(mode).strip().lower() == "text" else "raw"

    if project_dir and str(project_dir).strip():
        root = Path(str(project_dir).strip()).expanduser().resolve()
    else:
        date_prefix = datetime.now().strftime("%Y-%m-%d")
        root = resolve_projects_root(projects_dir) / f"{date_prefix}_{clean_slug}"

    layout = dict(DEFAULT_LAYOUT)
    if isinstance(custom_layout, dict):
        for role, rel in custom_layout.items():
            if role in layout and isinstance(rel, str) and rel.strip():
                layout[role] = rel.strip().strip("/")

    root.mkdir(parents=True, exist_ok=True)
    for role, rel in layout.items():
        if role == "source" and proj_mode == "text" and not source_path:
            continue
        if role == "cutouts" and not include_cutouts:
            continue
        (root / rel).mkdir(parents=True, exist_ok=True)

    source_info: Optional[Dict[str, Any]] = None
    if source_path and str(source_path).strip():
        source_info = _ingest_source(
            root,
            root / layout["source"],
            Path(str(source_path).strip()),
            action=source_action,
        )

    credits_file = root / "CREDITS.md"
    if not credits_file.exists():
        credits_file.write_text(
            f"# Credits & Licenses — {clean_slug}\n\n"
            "| Asset | Role | Source / Provider | License / Attribution |\n"
            "|---|---|---|---|\n",
            encoding="utf-8",
        )

    manifest_path = root / "edit_manifest.json"
    if manifest_path.is_file():
        manifest = load_manifest(root)
        manifest["updatedAt"] = _utc_now_iso()
        manifest["layout"] = layout
        if source_info:
            manifest["source"] = source_info
    else:
        now = _utc_now_iso()
        manifest = {
            "schemaVersion": SCHEMA_VERSION,
            "projectId": root.name,
            "slug": clean_slug,
            "mode": proj_mode,
            "brandKit": brand_kit,
            "captionPreset": caption_preset,
            "createdAt": now,
            "updatedAt": now,
            "layout": layout,
            "tracks": dict(CANONICAL_TRACKS),
            "source": source_info or {},
            "audio": {},
            "segments": [],
            "retakes": [],
            "fillers": [],
            "words": [],
            "cues": [],
            "editPlan": {"status": "draft", "beats": []},
            "graphics": {},
            "manualEdits": [],
            "credits": [],
        }

    save_manifest(root, manifest)
    return {
        "ok": True,
        "projectRoot": str(root),
        "manifestPath": str(manifest_path),
        "layout": layout,
        "source": manifest.get("source"),
        "needsSourceDecision": bool((source_info or {}).get("needsSourceDecision", False)),
    }


def load_manifest(project_dir: str | Path) -> Dict[str, Any]:
    """Load edit_manifest.json from a project folder."""
    root = Path(project_dir).expanduser().resolve()
    path = root / "edit_manifest.json"
    if not path.is_file():
        raise FileNotFoundError(f"edit_manifest.json not found in {root}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_manifest(project_dir: str | Path, manifest: Dict[str, Any]) -> Path:
    """Atomically save edit_manifest.json inside project_dir."""
    root = Path(project_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest["updatedAt"] = _utc_now_iso()
    path = root / "edit_manifest.json"
    tmp = root / ".edit_manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def update_manifest(project_dir: str | Path, patch: Dict[str, Any]) -> Dict[str, Any]:
    """Merge top-level keys into edit_manifest.json and persist."""
    manifest = load_manifest(project_dir)
    for k, v in (patch or {}).items():
        manifest[k] = v
    save_manifest(project_dir, manifest)
    return manifest


def register_graphic(
    project_dir: str | Path,
    *,
    graphic_id: str,
    beat_id: str,
    ecproj_path: str | Path,
    render_path: str | Path,
    version: int = 1,
    timeline_in: float = 0.0,
    timeline_out: float = 0.0,
    source_in: Optional[float] = None,
    source_out: Optional[float] = None,
    filmcraft_clip_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Record a versioned EffectCraft graphic (.ecproj -> alpha render -> V3 clip)."""
    root = Path(project_dir).expanduser().resolve()
    ec = Path(ecproj_path).expanduser().resolve()
    rnd = Path(render_path).expanduser().resolve()
    manifest = load_manifest(root)
    graphics = manifest.setdefault("graphics", {})
    entry = {
        "graphicId": graphic_id,
        "beatId": beat_id,
        "ecproj": _rel_if_inside(root, ec) or str(ec),
        "ecprojSha256": file_sha256(ec) if ec.is_file() else "",
        "currentVersion": int(version),
        "currentRender": _rel_if_inside(root, rnd) or str(rnd),
        "versions": [
            {
                "version": int(version),
                "render": _rel_if_inside(root, rnd) or str(rnd),
                "createdAt": _utc_now_iso(),
            }
        ],
        "timelineRange": [round(float(timeline_in), 3), round(float(timeline_out), 3)],
        "sourceRange": (
            [round(float(source_in), 3), round(float(source_out), 3)]
            if source_in is not None and source_out is not None
            else None
        ),
        "filmcraftClipId": filmcraft_clip_id,
    }
    prev = graphics.get(graphic_id)
    if isinstance(prev, dict) and isinstance(prev.get("versions"), list):
        entry["versions"] = prev["versions"] + entry["versions"]
    graphics[graphic_id] = entry
    save_manifest(root, manifest)
    return entry
