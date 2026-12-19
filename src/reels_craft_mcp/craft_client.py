"""Minimal stdio MCP client used to drive the FilmCraft and EffectCraft CLIs."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class CraftError(RuntimeError):
    """A FilmCraft/EffectCraft command failed or the server stopped answering."""


class CraftClient:
    """Context manager around one headless `*craft-cli mcp` process."""

    def __init__(self, app: str, timeout: float = 180.0) -> None:
        if app not in ("filmcraft", "effectcraft"):
            raise ValueError(f"Unknown ArtCraft app: {app}")
        self.app = app
        self.timeout = timeout
        self._id = 0
        self._lines: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stderr: List[str] = []
        self._proc: Optional[subprocess.Popen[str]] = None

    def __enter__(self) -> "CraftClient":
        try:
            self._start({})
        except CraftError as exc:
            if "GPU" not in str(exc):
                raise
            # The graphics card is missing or full (other projects open): slower, but it works without it.
            self._id, self._lines, self._stderr = 0, queue.Queue(), []
            self._start({"REELS_CRAFT_NO_GPU": "1"})
        return self

    def _start(self, env: Dict[str, str]) -> None:
        cmd = os.environ.get(f"REELS_CRAFT_{self.app.upper()}_MCP") or str(REPO_ROOT / "bin" / f"{self.app}-mcp")
        self._proc = subprocess.Popen(
            [cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, env={**os.environ, **env},
        )
        threading.Thread(target=self._pump_stdout, args=(self._proc, self._lines), daemon=True).start()
        threading.Thread(target=self._pump_stderr, args=(self._proc, self._stderr), daemon=True).start()
        try:
            self._rpc("initialize", {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "reels-craft", "version": "0.1.0"},
            })
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except BaseException:
            self.close()
            raise

    def __exit__(self, *_exc: Any) -> None:
        self.close()

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    @staticmethod
    def _pump_stdout(proc: "subprocess.Popen[str]", lines: "queue.Queue[Optional[str]]") -> None:
        if proc.stdout:
            for line in proc.stdout:
                lines.put(line)
        lines.put(None)

    @staticmethod
    def _pump_stderr(proc: "subprocess.Popen[str]", kept: List[str]) -> None:
        if proc.stderr:
            for line in proc.stderr:
                kept.append(line)
                del kept[:-40]

    def _send(self, msg: Dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise CraftError(f"{self.app} is not running")
        try:
            self._proc.stdin.write(json.dumps(msg) + "\n")
            self._proc.stdin.flush()
        except OSError as exc:
            raise CraftError(f"{self.app} stopped: {''.join(self._stderr)[-800:]}") from exc

    def _rpc(self, method: str, params: Dict[str, Any], timeout: Optional[float] = None) -> Dict[str, Any]:
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        deadline = time.monotonic() + (timeout or self.timeout)
        while True:
            try:
                line = self._lines.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                raise CraftError(f"{self.app} timed out on {method}") from None
            if line is None:
                raise CraftError(f"{self.app} exited: {''.join(self._stderr)[-800:]}")
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("id") != self._id:
                continue
            if "error" in msg:
                raise CraftError(f"{self.app} {method}: {msg['error']}")
            return msg.get("result") or {}

    def tool(self, name: str, args: Optional[Dict[str, Any]] = None, timeout: Optional[float] = None) -> Any:
        """Call an MCP tool and return its parsed JSON (or raw text) payload."""
        res = self._rpc("tools/call", {"name": name, "arguments": args or {}}, timeout)
        text = "\n".join(c.get("text", "") for c in res.get("content") or [] if c.get("type") == "text")
        if res.get("isError"):
            raise CraftError(f"{self.app} {name} {json.dumps(args, ensure_ascii=False)[:300]}: {text[:800]}")
        try:
            return json.loads(text)
        except ValueError:
            return text

    def run(self, command: str, timeout: Optional[float] = None, **params: Any) -> Any:
        """Run one engine command."""
        return self.tool("command_run", {"id": command, "params": params}, timeout)
