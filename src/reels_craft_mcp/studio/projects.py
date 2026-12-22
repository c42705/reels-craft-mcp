"""Local projects as the studio shows them, and the long jobs it runs for the user (download, upload)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from reels_craft_mcp.studio import settings

# REELS_STUDIO_DATA points the studio at another data folder (a demo, for screenshots); paths shown keep the data/ form.
DATA = Path(os.environ.get("REELS_STUDIO_DATA") or (settings.REPO / "data"))
OUTPUTS = DATA / "outputs"
INBOX = DATA / "inbox"


def rel(path: Path) -> str:
    """data/... form of a path under the data folder, as the page and the agent see it."""
    return "data/" + Path(path).resolve().relative_to(DATA.resolve()).as_posix()


def absolute(rel_path: str) -> Path:
    rel_path = str(rel_path or "").replace("\\", "/")
    return (DATA / rel_path[5:]) if rel_path.startswith("data/") else (settings.REPO / rel_path)
LINK = "studio.json"  # in each project: which SOC and variant of the shared register it is


def project_dir(soc: str, letter: str) -> Path:
    base = soc.lower()
    return OUTPUTS / (base if letter == "A" else f"{base}_{letter.lower()}")


def link(project: Path) -> Dict[str, Any]:
    f = project / LINK
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))
    m = re.match(r"^soc_(\d+)(?:_([a-z]))?$", project.name)
    return {"soc": f"SOC_{m.group(1)}", "variant": (m.group(2) or "a").upper()} if m else {}


def write_link(project: Path, data: Dict[str, Any]) -> None:
    project.mkdir(parents=True, exist_ok=True)
    (project / LINK).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def state_of(manifest: Dict[str, Any]) -> str:
    exports = manifest.get("exports") or {}
    plan = manifest.get("editPlan") or {}
    if exports.get("final"):
        return "final listo"
    if manifest.get("edit"):
        return "en construcción"
    if plan.get("status") == "approved":
        return "plan aprobado"
    if plan:
        return "plan en borrador"
    return "preparando"


def list_projects() -> List[Dict[str, Any]]:
    out = []
    for manifest_file in sorted(OUTPUTS.glob("*/edit_manifest.json")):
        project = manifest_file.parent
        try:
            m = json.loads(manifest_file.read_text(encoding="utf-8"))
        except ValueError:
            continue
        exports = m.get("exports") or {}
        draft = project / "09_review" / "borrador.mp4"
        out.append({
            "dir": rel(project), "name": project.name, **link(project),
            "title": (m.get("editPlan") or {}).get("title") or "", "state": state_of(m), "updated": m.get("updatedAt") or "",
            "draft": rel(draft) if draft.is_file() else "",
            "preview": f"{rel(project)}/{exports['preview']}" if exports.get("preview") else "",
            "final": f"{rel(project)}/{exports['final']}" if exports.get("final") else "",
        })
    out.sort(key=lambda p: p["updated"], reverse=True)
    return out


REGISTER_STATE = {"plan en borrador": "borrador", "plan aprobado": "aprobado", "en construcción": "aprobado", "final listo": "aprobado"}


def states_to_sync(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Projects started from the studio whose state in the shared register is behind the local one."""
    out = []
    for p in items:
        project = absolute(p["dir"])
        info = link(project)
        wanted = REGISTER_STATE.get(p["state"])
        if info.get("folder") and wanted and info.get("registered") != wanted and info.get("registered") != "subido":
            out.append({"project": project, "soc": info["soc"], "variant": info["variant"], "state": wanted})
    return out


def mark_registered(project: Path, state: str) -> None:
    info = link(project)
    info["registered"] = state
    write_link(project, info)


def safe_media(rel_path: str) -> Optional[Path]:
    """A file under data/outputs or data/inbox, or None: the page cannot read anything else."""
    path = absolute(rel_path).resolve()
    for allowed in (OUTPUTS.resolve(), INBOX.resolve()):
        if allowed in path.parents and path.is_file():
            return path
    return None


# --- jobs ---

class Job:
    def __init__(self, title: str) -> None:
        self.id, self.title = uuid.uuid4().hex[:10], title
        self.lines: List[str] = []
        self.done, self.ok, self.result = False, False, {}

    def view(self) -> Dict[str, Any]:
        return {"id": self.id, "title": self.title, "lines": self.lines[-40:], "done": self.done, "ok": self.ok, "result": self.result}


JOBS: Dict[str, Job] = {}


def run_job(title: str, steps) -> Job:
    """steps(job) runs in a thread; it appends to job.lines and returns a result dict."""
    job = Job(title)
    JOBS[job.id] = job

    def go() -> None:
        try:
            job.result = steps(job) or {}
            job.ok = True
        except Exception as exc:
            job.lines.append(f"Error: {exc}")
        job.done = True

    threading.Thread(target=go, daemon=True).start()
    return job


def stream(job: Job, cmd: List[str]) -> None:
    env = settings.environment()
    proc = subprocess.Popen(cmd, cwd=settings.REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            job.lines.append(line[:300])
    if proc.wait() != 0:
        raise RuntimeError(f"{Path(cmd[1]).name} terminó con error")


def download(job: Job, soc: str) -> Path:
    job.lines.append(f"Descargando {soc} desde Seafile…")
    stream(job, [sys.executable, str(settings.REPO / "scripts" / "seafile_fetch.py"), "download", soc, "--yes"])
    folder = INBOX / soc
    videos = [p for p in folder.glob("*") if p.suffix.lower() in (".mp4", ".mov", ".m4v", ".mkv", ".webm")]
    if not videos:
        raise RuntimeError(f"No llegó ningún video a {folder}")
    return max(videos, key=lambda p: p.stat().st_size)


def upload(job: Job, project: Path, folder: str) -> None:
    """Upload a project to its Seafile folder (from the register), removing renders it no longer uses."""
    root, _, name = folder.rstrip("/").rpartition("/")
    job.lines.append(f"Subiendo {project.name} a {folder}…")
    stream(job, [sys.executable, str(settings.REPO / "scripts" / "seafile_upload_project.py"), str(project), "--root", root, "--soc", name,
                 "--yes", "--prune-renders"])


def first_message(user: str, soc: str, letter: str, project: Path, video: Path, others: List[Dict[str, Any]]) -> str:
    note = ""
    if others:
        who = ", ".join(f"{k} ({v.get('user') or 'sin nombre'}, {v.get('state')})" for k, v in others)
        note = f"\nEste SOC ya tiene otras variantes: {who}. Haz una propuesta visual distinta a las suyas."
    return (f"Soy {user}. Empezamos {soc}, variante {letter}.\n"
            f"Video grabado: {rel(video)}\nCarpeta del proyecto: {rel(project)}{note}\n"
            "Crea el proyecto y sigue el flujo hasta enseñarme el borrador en movimiento para aprobarlo.")
