"""reels-craft studio: a local web page to set the framework up and make reels by talking to the agent.

    reels-craft-studio            # opens http://127.0.0.1:8765 in the browser
    reels-craft-studio --no-open  # only the server

Listens on 127.0.0.1 only. Requests that change something must carry the X-Studio header, which a page from another
site cannot send without a CORS preflight this server never approves; the Host header must be local too.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import signal
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from reels_craft_mcp.studio import projects, services, settings
from reels_craft_mcp.studio.agent import AGENT

WEB = Path(__file__).resolve().parent / "web"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class _Team:
    """The shared register, read lazily and kept for a minute."""

    def __init__(self) -> None:
        self.cache: Dict[str, Any] = {"t": 0, "items": []}

    def registry(self):
        from reels_craft_mcp.studio.registry import Registry

        return Registry()

    def list(self, fresh: bool = False) -> Dict[str, Any]:
        demo = os.environ.get("REELS_STUDIO_DEMO_TEAM")  # a JSON list instead of Seafile, for screenshots
        if demo:
            return {"items": json.loads(Path(demo).read_text(encoding="utf-8")), "error": ""}
        if fresh or time.time() - self.cache["t"] > 60:
            try:
                self.cache = {"t": time.time(), "items": self.registry().list_all(), "error": ""}
            except Exception as exc:
                self.cache = {"t": time.time(), "items": [], "error": f"Sin acceso al registro de Seafile: {str(exc)[:160]}"}
        return {"items": self.cache["items"], "error": self.cache.get("error", "")}


    def sync(self, items) -> None:
        """Bring the shared register up to date with the local projects, in the background."""
        todo = projects.states_to_sync(items)
        if not todo or getattr(self, "_syncing", False):
            return
        self._syncing = True

        def go() -> None:
            try:
                reg = self.registry()
                user = settings.read_env().get("REELS_USER_NAME", "")
                for t in todo:
                    reg.set_state(t["soc"], t["variant"], t["state"], user)
                    projects.mark_registered(t["project"], t["state"])
                self.cache["t"] = 0
            except Exception:
                pass  # tried again at the next listing
            finally:
                self._syncing = False

        threading.Thread(target=go, daemon=True).start()


TEAM = _Team()


def start_soc(soc_text: str, as_variant: bool) -> Dict[str, Any]:
    from reels_craft_mcp.studio.registry import normalize_soc

    env = settings.read_env()
    user = env.get("REELS_USER_NAME") or "sin nombre"
    soc = normalize_soc(soc_text)
    reg = TEAM.registry()
    claim = reg.claim(soc, user, as_variant=as_variant)
    if claim["conflict"]:
        return {"conflict": True, "entry": claim["entry"]}
    letter = claim["variant"]
    entry = claim["entry"]
    project = projects.project_dir(soc, letter)

    def steps(job: projects.Job) -> Dict[str, Any]:
        job.lines.append(f"Registrado en Seafile: {soc}, variante {letter}, a tu nombre.")
        video = projects.download(job, soc)
        projects.write_link(project, {"soc": soc, "variant": letter, "folder": entry["variants"][letter]["folder"], "user": user})
        others = [(k, v) for k, v in entry["variants"].items() if k != letter]
        session = AGENT.new_session(f"{soc} {letter}", projects.rel(project))
        AGENT.send(session["id"], projects.first_message(user, soc, letter, project, video, others))
        job.lines.append("El director creativo ya está trabajando: sigue en el chat.")
        return {"session": session}

    job = projects.run_job(f"Empezar {soc} {letter}", steps)
    TEAM.cache["t"] = 0
    return {"conflict": False, "job": job.id, "variant": letter}


def upload_project(rel_dir: str) -> Dict[str, Any]:
    project = projects.absolute(rel_dir).resolve()
    if projects.OUTPUTS.resolve() not in project.parents or not (project / "edit_manifest.json").is_file():
        raise ValueError("Proyecto desconocido")
    info = projects.link(project)
    m = json.loads((project / "edit_manifest.json").read_text(encoding="utf-8"))
    if not (m.get("exports") or {}).get("final"):
        raise ValueError("Primero hace falta el final aprobado y exportado")
    folder = info.get("folder") or ""
    if not folder:
        entry = TEAM.registry().read(info.get("soc", "")) or {}
        folder = ((entry.get("variants") or {}).get(info.get("variant", "A")) or {}).get("folder", "")
    if not folder:
        raise ValueError("Este proyecto no está en el registro: empiézalo desde el estudio")

    def steps(job: projects.Job) -> Dict[str, Any]:
        projects.upload(job, project, folder)
        TEAM.registry().set_state(info["soc"], info["variant"], "subido", settings.read_env().get("REELS_USER_NAME", ""))
        projects.mark_registered(project, "subido")
        job.lines.append("Listo: subido y marcado como «subido» en el registro.")
        return {"folder": folder}

    return {"job": projects.run_job(f"Subir {project.name}", steps).id}


class Handler(BaseHTTPRequestHandler):
    server_version = "reels-craft-studio"

    def log_message(self, fmt: str, *args: Any) -> None:  # quiet console
        pass

    # --- helpers ---

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in LOCAL_HOSTS

    def _json(self, data: Any, code: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path: Path, ctype: Optional[str] = None) -> None:
        size = path.stat().st_size
        ctype = ctype or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        start, end = 0, size - 1
        rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if rng and (rng.group(1) or rng.group(2)):
            if rng.group(1):
                start = int(rng.group(1))
                end = int(rng.group(2)) if rng.group(2) else end
            else:
                start = max(0, size - int(rng.group(2)))
            end = min(end, size - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def _body(self) -> Dict[str, Any]:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}

    # --- routes ---

    def do_GET(self) -> None:
        if not self._host_ok():
            return self._json({"error": "Solo desde este equipo"}, 403)
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        path = url.path
        try:
            if path == "/":
                target = "/setup" if settings.missing_required() else "/studio"
                self.send_response(302)
                self.send_header("Location", target)
                return self.end_headers()
            if path in ("/setup", "/studio"):
                return self._file(WEB / f"{path[1:]}.html", "text/html; charset=utf-8")
            if path.startswith("/static/"):
                f = (WEB / path[len("/static/"):]).resolve()
                if WEB.resolve() in f.parents and f.is_file():
                    return self._file(f)
                return self._json({"error": "No existe"}, 404)
            if path == "/media":
                f = projects.safe_media((q.get("path") or [""])[0])
                return self._file(f) if f else self._json({"error": "No existe"}, 404)
            if path == "/api/schema":
                return self._json({"sections": settings.SECTIONS, "os": services.current_os()})
            if path == "/api/settings":
                return self._json({"values": settings.public_view(), "missing": settings.missing_required()})
            if path == "/api/machine":
                return self._json(services.check_machine((q.get("os") or [None])[0]))
            if path == "/api/models":
                return self._json(services.list_models())
            if path == "/api/projects":
                items = projects.list_projects()
                TEAM.sync(items)
                return self._json({"items": items})
            if path == "/api/team":
                return self._json(TEAM.list(fresh=bool(q.get("fresh"))))
            if path.startswith("/api/jobs/"):
                job = projects.JOBS.get(path.rsplit("/", 1)[1])
                return self._json(job.view() if job else {"error": "No existe"}, 200 if job else 404)
            if path == "/api/chat/sessions":
                return self._json({"items": AGENT.sessions(), "running": AGENT.running()})
            m = re.match(r"^/api/chat/([\w-]+)/messages$", path)
            if m:
                return self._json({"items": AGENT.messages(m.group(1))})
            if path == "/api/agent":
                AGENT.start()
                return self._json({"mcp": AGENT.mcp_status(), "model": settings.read_env().get("REELS_MODEL_MAIN") or settings.CHEAP_MODEL})
            if path == "/api/events":
                return self._events()
            return self._json({"error": "No existe"}, 404)
        except PermissionError as exc:
            return self._json({"error": str(exc)}, 403)
        except Exception as exc:
            return self._json({"error": str(exc)[:300]}, 500)

    def do_POST(self) -> None:
        if not self._host_ok() or self.headers.get("X-Studio") != "1":
            return self._json({"error": "Petición no permitida"}, 403)
        path = urllib.parse.urlparse(self.path).path
        try:
            data = self._body()
            if path == "/api/settings":
                values = settings.save_from_page(data)
                if AGENT.running() and any(k.startswith(("REELS_MODEL", "OPENROUTER", "GEMINI", "PEXELS", "PIXABAY", "UNSPLASH", "SEAFILE"))
                                           for k in (data.get("values") or {})):
                    AGENT.stop()  # takes the new keys at the next message
                return self._json({"values": values, "missing": settings.missing_required()})
            m = re.match(r"^/api/test/(\w+)$", path)
            if m:
                return self._json(services.run_test(m.group(1)))
            if path == "/api/soc/start":
                return self._json(start_soc(str(data.get("soc") or ""), bool(data.get("variant"))))
            if path == "/api/soc/upload":
                return self._json(upload_project(str(data.get("dir") or "")))
            if path == "/api/team/backfill":
                added = TEAM.registry().backfill()
                TEAM.cache["t"] = 0
                return self._json({"added": added})
            if path == "/api/chat/new":
                return self._json(AGENT.new_session(str(data.get("title") or "Conversación"), str(data.get("project") or "")))
            m = re.match(r"^/api/chat/([\w-]+)/(send|abort|permission)$", path)
            if m:
                sid, action = m.groups()
                if action == "send":
                    AGENT.send(sid, str(data.get("text") or ""), str(data.get("model") or ""))
                elif action == "abort":
                    AGENT.abort(sid)
                else:
                    AGENT.answer_permission(sid, str(data.get("id") or ""), bool(data.get("allow")))
                return self._json({"ok": True})
            if path == "/api/agent/restart":
                AGENT.restart()
                return self._json({"ok": True})
            return self._json({"error": "No existe"}, 404)
        except PermissionError as exc:
            return self._json({"error": str(exc)}, 403)
        except ValueError as exc:
            return self._json({"error": str(exc)}, 400)
        except Exception as exc:
            return self._json({"error": str(exc)[:300]}, 500)

    def _events(self) -> None:
        """Server-sent events: the agent's events for the studio's sessions, plus errors of messages that failed."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        seen = len(AGENT.errors)
        try:
            for event in AGENT.events():
                while seen < len(AGENT.errors):
                    self.wfile.write(f"data: {json.dumps({'type': 'studio.error', 'properties': AGENT.errors[seen]})}\n\n".encode())
                    seen += 1
                self.wfile.write(f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            try:
                self.wfile.write(f"data: {json.dumps({'type': 'studio.error', 'properties': {'error': str(exc)[:200]}})}\n\n".encode())
            except OSError:
                pass


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="Estudio web de reels-craft")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-open", action="store_true", help="no abrir el navegador")
    args = p.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Estudio de reels-craft en {url}  (Ctrl+C para cerrar)", flush=True)
    if not args.no_open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    def _stop(*_: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _stop)  # closing the studio also closes its OpenCode
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        AGENT.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
