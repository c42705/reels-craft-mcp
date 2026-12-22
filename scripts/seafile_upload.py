#!/usr/bin/env python3
"""Upload reel deliverables to a private Seafile library (Seafile Web API v2.1).

Standard library only. Simulates by default: nothing leaves the machine unless --yes is given.

Credentials come from the environment, never from the repo:
  SEAFILE_URL    e.g. https://seafile.example.com
  SEAFILE_TOKEN  API token of the user (Seafile web > Settings > Web API token)

Examples:
  python3 scripts/seafile_upload.py --library "Reels" --remote-dir /SOC_602 \
      data/outputs/demo_raw/08_exports/final_v001.mp4 data/outputs/demo_raw/09_review/informe.md
  python3 scripts/seafile_upload.py --library "Reels" --remote-dir /SOC_602 ... --yes
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List

# Never uploaded, whatever the caller asks for: secrets, models, raw media, project internals.
DENY_NAMES = {"ai_config.json", ".env", "gemini_config.json"}
DENY_SUFFIXES = {".onnx", ".pth", ".fcproj", ".ecproj", ".mov", ".wav", ".log"}
DENY_PARTS = {"05_cutouts", "01_source", "02_audio", "03_broll", "04_graphics"}
MAX_BYTES = 2 * 1024**3  # Seafile upload limit guard (2 GB per file)


class SeafileError(RuntimeError):
    pass


def check_local_file(path: Path) -> str | None:
    """Return the reason a local file must not be uploaded, or None if it is allowed."""
    if not path.is_file():
        return "no existe o no es un archivo"
    if path.name in DENY_NAMES or path.name.startswith(".env"):
        return "archivo de credenciales"
    if path.suffix.lower() in DENY_SUFFIXES:
        return f"tipo no permitido ({path.suffix})"
    if DENY_PARTS & set(path.parts):
        return "carpeta interna del proyecto (fuentes, recortes o gráficos de trabajo)"
    if path.stat().st_size > MAX_BYTES:
        return "supera 2 GB"
    return None


class SeafileClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base = base_url.rstrip("/")
        self.token = token

    def _request(self, method: str, url: str, data: bytes | None = None, headers: Dict[str, str] | None = None) -> Any:
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"Token {self.token}")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = resp.read().decode("utf-8") or "null"
        except urllib.error.HTTPError as exc:
            raise SeafileError(f"HTTP {exc.code} en {url.split('?')[0]}: {exc.read().decode('utf-8', 'replace')[:200]}") from exc
        except urllib.error.URLError as exc:
            raise SeafileError(f"No se pudo conectar con {self.base}: {exc.reason}") from exc
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return body  # some endpoints answer plain text (an id or a link)

    def library_id(self, name: str) -> str:
        repos = self._request("GET", f"{self.base}/api2/repos/")
        # The same library can be listed twice (own and shared with a group): dedupe by id.
        matches = list({r["id"]: r for r in repos if r.get("name") == name}.values())
        if not matches:
            raise SeafileError(f"No hay ninguna biblioteca llamada «{name}»")
        if len(matches) > 1:
            raise SeafileError(f"Hay varias bibliotecas llamadas «{name}»; renombra una")
        return matches[0]["id"]

    def ensure_dir(self, repo_id: str, remote_dir: str) -> None:
        """Create each folder of remote_dir that does not exist yet."""
        current = ""
        for part in [p for p in remote_dir.strip("/").split("/") if p]:
            parent, current = current or "/", current + "/" + part
            # Some servers answer mkdir on an existing folder by creating "name (1)": look first.
            listing = self._request("GET", f"{self.base}/api2/repos/{repo_id}/dir/?p={urllib.parse.quote(parent)}")
            if any(e.get("type") == "dir" and e.get("name") == part for e in listing or []):
                continue
            url = f"{self.base}/api2/repos/{repo_id}/dir/?p={urllib.parse.quote(current)}"
            try:
                self._request("POST", url, data=urllib.parse.urlencode({"operation": "mkdir"}).encode(),
                              headers={"Content-Type": "application/x-www-form-urlencoded"})
            except SeafileError as exc:
                if "HTTP 400" not in str(exc) and "HTTP 409" not in str(exc):  # already exists
                    raise

    def delete_file(self, repo_id: str, remote_path: str) -> None:
        self._request("DELETE", f"{self.base}/api2/repos/{repo_id}/file/?p={urllib.parse.quote(remote_path)}")

    def upload(self, repo_id: str, remote_dir: str, local: Path) -> Dict[str, Any]:
        link = self._request("GET", f"{self.base}/api2/repos/{repo_id}/upload-link/?p={urllib.parse.quote(remote_dir)}")
        boundary = uuid.uuid4().hex
        mime = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
        head = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"parent_dir\"\r\n\r\n{remote_dir}\r\n"
            # replace=1: uploading again overwrites instead of creating "name (1).ext"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"replace\"\r\n\r\n1\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{local.name}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n"
        ).encode()
        tail = f"\r\n--{boundary}--\r\n".encode()
        body = head + local.read_bytes() + tail  # reels are <= a few hundred MB: fine in memory
        result = self._request("POST", f"{link}?ret-json=1", data=body,
                               headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        return {"file": local.name, "response": result}


def _read_dotenv(path: Path) -> Dict[str, str]:
    """KEY=value lines from the git-ignored .env; the environment still wins."""
    values: Dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", type=Path, help="archivos locales a subir")
    p.add_argument("--library", required=True, help="nombre de la biblioteca de Seafile")
    p.add_argument("--remote-dir", default="/", help="carpeta remota, p. ej. /SOC_602")
    p.add_argument("--yes", action="store_true", help="subir de verdad (sin esto solo se simula)")
    return p


def main(argv: List[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    remote_dir = "/" + args.remote_dir.strip("/") if args.remote_dir.strip("/") else "/"

    blocked, allowed = [], []
    for f in args.files:
        reason = check_local_file(f.expanduser().resolve())
        (blocked if reason else allowed).append((f, reason))
    for f, reason in blocked:
        print(f"  [NO] {f}: {reason}")
    for f, _ in allowed:
        print(f"  [OK] {f} -> {remote_dir}")
    if blocked:
        print("Se detiene: hay archivos no permitidos. Quítalos de la lista.")
        return 2
    if not args.yes:
        print(f"Simulación: {len(allowed)} archivo(s) hacia la biblioteca «{args.library}», {remote_dir}. Nada se ha subido.")
        print("Para subirlos de verdad añade --yes.")
        return 0

    dotenv = _read_dotenv(Path(__file__).resolve().parent.parent / ".env")
    base = (os.environ.get("SEAFILE_URL") or dotenv.get("SEAFILE_URL", "")).strip()
    token = (os.environ.get("SEAFILE_TOKEN") or dotenv.get("SEAFILE_TOKEN", "")).strip()
    if not base or not token:
        print("Faltan SEAFILE_URL y SEAFILE_TOKEN (entorno o .env). Usa scripts/seafile_token.py. No se ha subido nada.", file=sys.stderr)
        return 3
    client = SeafileClient(base, token)
    try:
        repo = client.library_id(args.library)
        client.ensure_dir(repo, remote_dir)
        for f, _ in allowed:
            out = client.upload(repo, remote_dir, f.expanduser().resolve())
            print(f"  subido: {out['file']}")
    except SeafileError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
