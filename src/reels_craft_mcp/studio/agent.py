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
from reels_craft_mcp.studio.services import current_os, opencode_bin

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


OURS = {"reels-craft", "filmcraft", "effectcraft"}


def project_config(env: Dict[str, str], also_off: Iterable[str] = ()) -> Dict[str, Any]:
    main = env.get("REELS_MODEL_MAIN") or settings.CHEAP_MODEL
    others = {name: {"enabled": False} for name in [*_global_mcp_names(), *also_off] if name not in OURS}
    return {
        "$schema": "https://opencode.ai/config.json",
        "model": main,
        "small_model": env.get("REELS_MODEL_CHEAP") or settings.CHEAP_MODEL,
        "instructions": [str(RULES), str(settings.REPO / "skills" / "reels-craft" / "SKILL.md")],
        "mcp": {
            "reels-craft": {"type": "local", "command": [sys.executable, "-m", "reels_craft_mcp.mcp_server"],
                            "environment": {"PYTHONPATH": _python_path()}, "enabled": True},
            "filmcraft": {"type": "local", "command": _craft_command("filmcraft"), "enabled": True},
            "effectcraft": {"type": "local", "command": _craft_command("effectcraft"), "enabled": True},
            **others,
        },
        # The engine does the work through its tools: no code edits, and any shell command needs the user's OK.
        "permission": {"edit": "deny", "bash": "ask", "webfetch": "deny"},
    }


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
            extra = [name for name, st in (self._call("GET", "/mcp") or {}).items() if name not in OURS and (st or {}).get("status") != "disabled"]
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
