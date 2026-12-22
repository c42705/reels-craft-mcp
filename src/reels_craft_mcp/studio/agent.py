"""The studio's link to OpenCode: its own workspace, its own config, a background server, and only its own sessions.

The workspace lives in data/studio (per user, never in the repository). Keys reach OpenCode and the MCP servers as
environment variables taken from the user's .env; the config file itself holds none.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional

from reels_craft_mcp.studio import settings
from reels_craft_mcp.studio.services import agy_bin, context_mode_bin, current_os, opencode_bin

WORKSPACE = Path(os.environ.get("REELS_STUDIO_DIR") or (settings.REPO / "data" / "studio"))
SESSIONS = WORKSPACE / "sessions.json"
RULES = Path(__file__).resolve().parent / "studio_rules.md"


def _python_path() -> str:
    src = settings.REPO / "src"
    return os.pathsep.join(str(p) for p in (src, src / "reels_craft_mcp", src / "reels_craft_mcp" / "migrated"))


def _craft_command(app: str) -> List[str]:
    launcher = settings.REPO / "bin" / f"{app}-mcp"
    if current_os() != "windows" and launcher.is_file() and shutil.which("bash"):
        return [str(launcher)]  # handles Flatpak on Linux
    return [shutil.which(f"{app}-cli") or f"{app}-cli", "mcp"]


def _global_mcp_names() -> List[str]:
    """MCP servers in the user's global OpenCode config: switched off in the studio so the agent sees only reel tools."""
    names: List[str] = []
    for path in (Path.home() / ".config" / "opencode" / "opencode.json", Path.home() / ".config" / "opencode" / "opencode.jsonc"):
        try:
            names += list((json.loads(path.read_text(encoding="utf-8")).get("mcp") or {}).keys())
        except (OSError, ValueError):
            continue
    return names


ANTIGRAVITY_MCP = "@pymodel/antigravity-mcp@2.11.0"
REVIEW_MODEL = "openrouter/google/gemini-2.5-flash"
# The first start downloads the context-mode plugin and the Antigravity bridge (measured: ~200 s); later starts take seconds.
FIRST_START = 420

# The studio drives FilmCraft and EffectCraft headless: their live-window tools only cost tokens on every turn.
HEADLESS_OFF = {"filmcraft_ui_*": False, "effectcraft_script_ui": False}
# Tools the permissions already forbid still cost their description on every turn: take them out of the list.
FORBIDDEN_OFF = {"edit": False, "write": False, "patch": False, "webfetch": False}
# The reviewer only needs to look at files and give a second opinion; the rest of the Antigravity bridge is for delegating work.
ANTIGRAVITY_KEEP = ("analyze_files", "adversarial_review", "agy_status")

REVISOR_PROMPT = """Eres el revisor de reels-craft. No construyes ni editas nada: miras y comentas.
Revisa los fotogramas (render_frame / render_preview de FilmCraft y EffectCraft) y el informe qa_report del proyecto que te indiquen.
Busca: cortes bruscos o saltos, subtítulos desfasados o tapados, texto o caras fuera de cuadro, gráficos que no siguen el tema
del video, el verde #B2DD4C mal aplicado y fallos de audio que el informe marque.
Responde en español con una lista corta: qué está bien, qué falla (con el segundo exacto) y qué arreglarías. Sin jerga."""


def link_skills(workspace: Path) -> Path:
    """The repo's skills in the studio workspace, so OpenCode loads each one only when it needs it (fewer tokens per turn)."""
    target = workspace / ".opencode" / "skills"
    target.mkdir(parents=True, exist_ok=True)
    for src in sorted((settings.REPO / "skills").glob("*/SKILL.md")):
        dst = target / src.parent.name
        if dst.is_symlink() and dst.resolve() == src.parent.resolve():
            continue
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        elif dst.is_dir():
            shutil.rmtree(dst)
        try:
            dst.symlink_to(src.parent, target_is_directory=True)
        except OSError:  # Windows without developer mode: a copy, refreshed on every start
            shutil.copytree(src.parent, dst)
    return target


def _reviewer(env: Dict[str, str]) -> str:
    choice = env.get("REELS_REVIEWER") or "antigravity"
    if choice == "antigravity" and not (agy_bin() and shutil.which("npx")):
        return "ninguno"  # not on this machine: the wizard's «Revisor» step explains the alternatives
    return choice if choice in ("antigravity", "opencode") else "ninguno"


def project_config(env: Dict[str, str], also_off: Iterable[str] = ()) -> Dict[str, Any]:
    main = env.get("REELS_MODEL_MAIN") or settings.CHEAP_MODEL
    reviewer = _reviewer(env)
    ctx = context_mode_bin()
    mcp: Dict[str, Any] = {
        "reels-craft": {"type": "local", "command": [sys.executable, "-m", "reels_craft_mcp.mcp_server"],
                        "environment": {"PYTHONPATH": _python_path()}, "enabled": True},
        "filmcraft": {"type": "local", "command": _craft_command("filmcraft"), "enabled": True},
        "effectcraft": {"type": "local", "command": _craft_command("effectcraft"), "enabled": True},
    }
    if reviewer == "antigravity":
        mcp["antigravity"] = {"type": "local", "command": [shutil.which("npx") or "npx", "-y", ANTIGRAVITY_MCP], "enabled": True}
    off = [*_global_mcp_names(), *also_off]
    mcp.update({name: {"enabled": False} for name in off if name not in mcp})
    config: Dict[str, Any] = {
        "$schema": "https://opencode.ai/config.json",
        "model": main,
        "small_model": env.get("REELS_MODEL_CHEAP") or settings.CHEAP_MODEL,
        "instructions": [str(RULES), str(settings.REPO / "skills" / "reels-craft" / "SKILL.md")],
        "mcp": mcp,
        "tools": {**HEADLESS_OFF, **FORBIDDEN_OFF},
        # The engine does the work through its tools: no code edits, and any shell command needs the user's OK.
        # Only the reel skills are offered: skills from other tools on the machine would only add tokens to every turn.
        "permission": {"edit": "deny", "bash": "ask", "webfetch": "deny", "skill": {"*": "deny", "reel*": "allow"}},
    }
    if ctx:
        # The plugin brings its own ctx_* tools and the hooks that route long output through the sandbox. Its MCP server
        # would add the same tools a second time (more tokens every turn), so a global context-mode MCP stays switched off.
        config["plugin"] = ["context-mode"]
    if reviewer == "antigravity":
        config["tools"].update({"antigravity_*": False, **{f"antigravity_{name}": True for name in ANTIGRAVITY_KEEP}})
    if reviewer != "opencode":
        config["tools"]["task"] = False  # no subagent to hand work to
    if reviewer == "opencode":
        config["agent"] = {"revisor": {
            "description": "Revisa fotogramas, renders y el qa_report antes de pedir una aprobación. No edita nada.",
            "mode": "subagent", "model": env.get("REELS_REVIEW_MODEL") or REVIEW_MODEL, "prompt": REVISOR_PROMPT,
            "tools": {"edit": False, "write": False, "bash": False},
        }}
    config["instructions"].append(str(RULES.with_name(f"reviewer_{reviewer}.md")))
    return config


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class OpenCode:
    """One `opencode serve` for the studio, started on demand and stopped with it."""

    def __init__(self) -> None:
        self.proc: Optional[subprocess.Popen] = None
        self.port = 0
        self.lock = threading.Lock()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self) -> None:
        with self.lock:
            if self.running():
                return
            self._launch(())
            # MCP servers that come from elsewhere (plugins, other config files): switch them off and start again once.
            mine = {n for n, c in json.loads((WORKSPACE / "opencode.json").read_text(encoding="utf-8"))["mcp"].items() if c.get("enabled")}
            extra = [name for name, st in (self._call("GET", "/mcp", timeout=FIRST_START) or {}).items() if name not in mine and (st or {}).get("status") != "disabled"]
            if extra:
                self._kill()
                self._launch(extra)

    def _kill(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def _launch(self, also_off: Iterable[str]) -> None:
        exe = opencode_bin()
        if not exe:
            raise RuntimeError("OpenCode no está instalado: vuelve al asistente, paso «Tu equipo».")
        env = settings.environment()
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        link_skills(WORKSPACE)
        (WORKSPACE / "opencode.json").write_text(json.dumps(project_config(env, also_off), indent=2, ensure_ascii=False), encoding="utf-8")
        self.port = _free_port()
        log = open(WORKSPACE / "opencode.log", "ab")
        self.proc = subprocess.Popen([exe, "serve", "--port", str(self.port), "--hostname", "127.0.0.1"], cwd=WORKSPACE, env=env,
                                     stdout=log, stderr=log)
        for _ in range(120):
            try:
                self._call("GET", "/global/health", timeout=2)
                return
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError("OpenCode se cerró al arrancar; mira data/studio/opencode.log")
                time.sleep(0.5)
        raise RuntimeError("OpenCode no respondió a tiempo")

    def restart(self) -> None:
        self.stop()
        self.start()

    def stop(self) -> None:
        with self.lock:
            self._kill()

    def _call(self, method: str, path: str, body: Any = None, timeout: float = 60) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else None

    def call(self, method: str, path: str, body: Any = None, timeout: float = 60) -> Any:
        self.start()
        return self._call(method, path, body, timeout)

    # --- sessions of the studio only ---

    def sessions(self) -> List[Dict[str, Any]]:
        return json.loads(SESSIONS.read_text(encoding="utf-8")) if SESSIONS.is_file() else []

    def _save_sessions(self, items: List[Dict[str, Any]]) -> None:
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        SESSIONS.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")

    def new_session(self, title: str, project: str = "") -> Dict[str, Any]:
        s = self.call("POST", "/session", {"title": title})
        item = {"id": s["id"], "title": title, "project": project, "created": time.time()}
        self._save_sessions([item] + self.sessions())
        return item

    def owns(self, session_id: str) -> bool:
        return any(s["id"] == session_id for s in self.sessions())

    def messages(self, session_id: str) -> List[Dict[str, Any]]:
        if not self.owns(session_id):
            raise PermissionError("Esa conversación no es del estudio")
        return self.call("GET", f"/session/{session_id}/message") or []

    def send(self, session_id: str, text: str, model: str = "") -> None:
        """Send in the background; the answer arrives through the event stream."""
        if not self.owns(session_id):
            raise PermissionError("Esa conversación no es del estudio")
        body: Dict[str, Any] = {"parts": [{"type": "text", "text": text}]}
        if model and "/" in model:
            provider, _, model_id = model.partition("/")
            body["model"] = {"providerID": provider, "modelID": model_id}

        def go() -> None:
            try:
                self.call("POST", f"/session/{session_id}/message", body, timeout=3 * 3600)
            except Exception as exc:  # shown to the user through the stream
                self.errors.append({"sessionID": session_id, "error": str(exc)[:300], "time": time.time()})

        threading.Thread(target=go, daemon=True).start()

    errors: List[Dict[str, Any]] = []

    def abort(self, session_id: str) -> None:
        if self.owns(session_id):
            self.call("POST", f"/session/{session_id}/abort", {})

    def answer_permission(self, session_id: str, permission_id: str, allow: bool) -> None:
        if not self.owns(session_id):
            raise PermissionError("Esa conversación no es del estudio")
        reply = "once" if allow else "reject"
        try:
            self.call("POST", f"/permission/{permission_id}/reply", {"reply": reply})
        except urllib.error.HTTPError:
            self.call("POST", f"/session/{session_id}/permissions/{permission_id}", {"response": reply})

    def events(self) -> Iterator[Dict[str, Any]]:
        """OpenCode events of the studio's sessions only."""
        self.start()
        mine = {s["id"] for s in self.sessions()}
        with urllib.request.urlopen(self.base + "/event", timeout=None) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[5:])
                except json.JSONDecodeError:
                    continue
                props = event.get("properties") or {}
                sid = props.get("sessionID") or (props.get("part") or {}).get("sessionID") or (props.get("info") or {}).get("sessionID") \
                    or (props.get("info") or {}).get("id")
                if sid and sid not in mine:
                    mine = {s["id"] for s in self.sessions()}  # a session created after the stream started
                    if sid not in mine:
                        continue
                yield event

    def mcp_status(self) -> Dict[str, Any]:
        return self.call("GET", "/mcp") or {}


AGENT = OpenCode()
