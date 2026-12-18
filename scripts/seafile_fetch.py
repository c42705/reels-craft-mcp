#!/usr/bin/env python3
"""Find and download raw videos from Seafile by their SOC id (read-only on the server).

Credentials: SEAFILE_URL / SEAFILE_TOKEN from the environment or the git-ignored .env
(see scripts/seafile_token.py). Nothing is ever deleted or changed on the server.

    python3 scripts/seafile_fetch.py list                     # what is in the raw folder
    python3 scripts/seafile_fetch.py find SOC_602             # where SOC_602 is
    python3 scripts/seafile_fetch.py download SOC_602         # simulate
    python3 scripts/seafile_fetch.py download SOC_602 --yes   # download to data/inbox/SOC_602/

The default library and folder are the recorded-videos folder; change them with
--library / --path or SEAFILE_RAW_LIBRARY / SEAFILE_RAW_PATH in .env.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seafile_upload import SeafileClient, SeafileError, _read_dotenv  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts", ".webm"}
DEFAULT_LIBRARY = "Public"
DEFAULT_PATH = "/"  # set SEAFILE_RAW_PATH in .env: folder names are private to each team
SPACE_MARGIN = 2 * 1024**3  # keep 2 GB free after the download


def soc_pattern(soc: str) -> re.Pattern[str]:
    """SOC_602 matches 'SOC_602', 'soc-602 intro.mp4'; never 'SOC_6020'."""
    m = re.fullmatch(r"(?i)soc[_\- ]?(\d+)", soc.strip())
    if not m:
        raise SeafileError(f"«{soc}» no parece un id SOC (ejemplo: SOC_602)")
    return re.compile(rf"(?i)(?<![A-Za-z0-9])soc[_\- ]?0*{int(m.group(1))}(?!\d)")


class Fetcher(SeafileClient):
    def entries(self, repo: str, path: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"{self.base}/api2/repos/{repo}/dir/?p={urllib.parse.quote(path)}")

    def find(self, repo: str, root: str, soc: str, depth: int = 2) -> List[Dict[str, Any]]:
        """Videos whose own name or parent folder carries the SOC id, up to *depth* folders down."""
        pat, hits = soc_pattern(soc), []

        def walk(path: str, level: int, inherited: bool) -> None:
            for e in self.entries(repo, path):
                full = f"{path.rstrip('/')}/{e['name']}"
                tagged = inherited or bool(pat.search(e["name"]))
                if e.get("type") == "dir":
                    if level < depth or tagged:
                        walk(full, level + 1, tagged)
                elif tagged and Path(e["name"]).suffix.lower() in VIDEO_EXT:
                    hits.append({"path": full, "name": e["name"], "size": int(e.get("size") or 0)})

        walk(root, 1, False)
        return hits

    def download(self, repo: str, remote: str, dest: Path) -> None:
        link = self._request("GET", f"{self.base}/api2/repos/{repo}/file/?p={urllib.parse.quote(remote)}")
        part = dest.with_name(dest.name + ".part")
        with urllib.request.urlopen(urllib.request.Request(str(link)), timeout=120) as resp, part.open("wb") as out:
            shutil.copyfileobj(resp, out, length=8 * 1024 * 1024)
        part.replace(dest)


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} GB"


def main(argv: List[str] | None = None) -> int:
    env = _read_dotenv(REPO / ".env")
    get = lambda k, d="": (os.environ.get(k) or env.get(k) or d).strip()  # noqa: E731
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["list", "find", "download"])
    p.add_argument("soc", nargs="?", help="id del vídeo, p. ej. SOC_602")
    p.add_argument("--library", default=get("SEAFILE_RAW_LIBRARY", DEFAULT_LIBRARY))
    p.add_argument("--path", default=get("SEAFILE_RAW_PATH", DEFAULT_PATH))
    p.add_argument("--dest", type=Path, help="carpeta local (por defecto data/inbox/<SOC>)")
    p.add_argument("--yes", action="store_true", help="descargar de verdad (sin esto solo se simula)")
    p.add_argument("--json", action="store_true", help="salida JSON")
    args = p.parse_args(argv)

    base, token = get("SEAFILE_URL"), get("SEAFILE_TOKEN")
    if not base or not token:
        print("Faltan SEAFILE_URL y SEAFILE_TOKEN (entorno o .env). Usa scripts/seafile_token.py.", file=sys.stderr)
        return 3
    client = Fetcher(base, token)
    try:
        repo = client.library_id(args.library)
        if args.action == "list":
            rows = client.entries(repo, args.path)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            for e in sorted(rows, key=lambda e: e["name"]):
                kind = "carpeta" if e.get("type") == "dir" else human(int(e.get("size") or 0))
                print(f"  {e['name']}  ({kind})")
            return 0
        if not args.soc:
            print("Indica el id, p. ej. SOC_602", file=sys.stderr)
            return 2
        hits = client.find(repo, args.path, args.soc)
        if args.json:
            print(json.dumps(hits, ensure_ascii=False, indent=2))
        if not hits:
            print(f"No encontré vídeos de {args.soc} en «{args.library}» {args.path}")
            return 1
        for h in hits:
            print(f"  {h['path']}  ({human(h['size'])})")
        if args.action == "find":
            return 0

        soc = args.soc.strip().upper().replace("-", "_").replace(" ", "_")
        dest = (args.dest or REPO / "data" / "inbox" / soc).expanduser().resolve()
        total = sum(h["size"] for h in hits)
        dest.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(dest).free
        todo = [h for h in hits if not ((dest / h["name"]).is_file() and (dest / h["name"]).stat().st_size == h["size"])]
        need = sum(h["size"] for h in todo)
        print(f"Total {human(total)}; por bajar {human(need)}; libre {human(free)} -> {dest}")
        if need + SPACE_MARGIN > free:
            print("No hay espacio suficiente (se dejan 2 GB libres). No se ha descargado nada.", file=sys.stderr)
            return 4
        if not args.yes:
            print("Simulación: nada descargado. Añade --yes para descargar.")
            return 0
        for h in todo:
            print(f"Descargando {h['name']} …", flush=True)
            client.download(repo, h["path"], dest / h["name"])
        print(f"Listo: {len(hits)} archivo(s) en {dest}")
        return 0
    except SeafileError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
