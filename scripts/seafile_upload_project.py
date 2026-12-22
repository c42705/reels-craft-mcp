#!/usr/bin/env python3
"""Upload a whole reel project to Seafile, keeping its folder structure, so it opens elsewhere.

    python3 scripts/seafile_upload_project.py data/outputs/soc_666 --soc SOC_666           # simulate
    python3 scripts/seafile_upload_project.py data/outputs/soc_666 --soc SOC_666 --yes     # upload

Goes to <library>/<root>/<SOC>/ (defaults: Public, /REEL-IA-CRAFT). Only the current
project is sent: superseded graphic renders, previews, .fcproj backups, logs and
anything that looks like a secret are left out. Credentials: .env or the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seafile_upload import SeafileClient, SeafileError, _read_dotenv  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SECRETS = re.compile(r"(?i)(^\.env|ai_config|gemini_config|credential|secret|token)")
RENDER = re.compile(r"_v\d{3}\.(mov|mp4|webm)$")


def select(project: Path) -> Tuple[List[Path], List[Tuple[Path, str]]]:
    """(files to send, [(file, why it stays local)])."""
    manifest = json.loads((project / "edit_manifest.json").read_text(encoding="utf-8"))
    current: Set[str] = {g.get("currentRender", "") for g in (manifest.get("graphics") or {}).values()}
    exports = sorted((project / manifest["layout"]["exports"]).glob("final_*.mp4"))
    latest_final = exports[-1] if exports else None
    cutouts = project / manifest["layout"].get("cutouts", "05_cutouts")
    keep, skip = [], []
    for f in sorted(p for p in project.rglob("*") if p.is_file()):
        rel = f.relative_to(project).as_posix()
        if SECRETS.search(f.name):
            skip.append((f, "posible secreto"))
        elif f.suffix == ".log" or f.name.endswith(".part") or "__pycache__" in rel or "/scene3d/cache/" in rel:
            skip.append((f, "temporal"))
        elif f.suffix == ".webp" and f.parent == cutouts / "presenter" and (cutouts / "presenter_alpha.webm").is_file():
            skip.append((f, "fotograma de trabajo: va el video con transparencia"))
        elif "_backup_" in f.name or "/copias_" in rel:
            skip.append((f, "copia de seguridad antigua"))
        elif "/renders/" in rel and RENDER.search(f.name) and rel not in current:
            skip.append((f, "render de una versión anterior"))
        elif f.parent.name == Path(manifest["layout"]["exports"]).name and f != latest_final:
            skip.append((f, "preview o export anterior"))
        else:
            keep.append(f)
    return keep, skip


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def main(argv: List[str] | None = None) -> int:
    env = _read_dotenv(REPO / ".env")
    get = lambda k, d="": (os.environ.get(k) or env.get(k) or d).strip()  # noqa: E731
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project", type=Path)
    p.add_argument("--soc", required=True, help="nombre de la carpeta remota, p. ej. SOC_666")
    p.add_argument("--library", default=get("SEAFILE_EXPORT_LIBRARY", "Public"))
    p.add_argument("--root", default=get("SEAFILE_EXPORT_ROOT", "/REEL-IA-CRAFT"))
    p.add_argument("--yes", action="store_true", help="subir de verdad (sin esto solo se simula)")
    p.add_argument("--prune-renders", action="store_true",
                   help="borrar en el servidor los renders de gráficos que el proyecto ya no usa (solo carpetas renders/)")
    args = p.parse_args(argv)

    project = args.project.expanduser().resolve()
    if not (project / "edit_manifest.json").is_file():
        print(f"{project} no es un proyecto (falta edit_manifest.json)", file=sys.stderr)
        return 2
    if not re.fullmatch(r"[A-Za-z0-9_\- ]+", args.soc):
        print("--soc solo admite letras, números, espacios, - y _", file=sys.stderr)
        return 2
    keep, skip = select(project)
    remote_base = f"{args.root.rstrip('/')}/{args.soc}"
    print(f"Destino: «{args.library}» {remote_base}/")
    for f in keep:
        print(f"  [SUBE] {f.relative_to(project)}  ({human(f.stat().st_size)})")
    for f, why in skip:
        print(f"  [LOCAL] {f.relative_to(project)}  — {why}")
    total = sum(f.stat().st_size for f in keep)
    print(f"{len(keep)} archivo(s), {human(total)}; {len(skip)} se quedan en local.")
    if not args.yes:
        print("Simulación: nada subido. Añade --yes para subir.")
        return 0

    base, token = get("SEAFILE_URL"), get("SEAFILE_TOKEN")
    if not base or not token:
        print("Faltan SEAFILE_URL y SEAFILE_TOKEN (entorno o .env).", file=sys.stderr)
        return 3
    client = SeafileClient(base, token)
    try:
        repo = client.library_id(args.library)
        folders: Dict[str, List[Path]] = {}
        for f in keep:
            remote_dir = f"{remote_base}/{f.parent.relative_to(project).as_posix()}".replace("/.", "").rstrip("/")
            folders.setdefault(remote_dir, []).append(f)
        done, missing, pruned = 0, [], []
        for remote_dir, files in folders.items():
            _retry(lambda: client.ensure_dir(repo, remote_dir))
            before = _retry(lambda: remote_files(client, repo, remote_dir))
            for f in files:
                if not already_there(f, before):
                    _retry(lambda: client.upload(repo, remote_dir, f))
                done += 1
                if done % 100 == 0 or f.stat().st_size > 5_000_000:
                    print(f"{done}/{len(keep)} {f.relative_to(project)}", flush=True)
            after = _retry(lambda: remote_files(client, repo, remote_dir))
            missing += [f for f in files if after.get(f.name, (-1, 0))[0] != f.stat().st_size]
            if args.prune_renders and remote_dir.endswith("/renders") and not missing:
                for name in sorted(set(after) - {f.name for f in files}):
                    if RENDER.search(name):
                        _retry(lambda: client.delete_file(repo, f"{remote_dir}/{name}"))
                        pruned.append(name)
    except SeafileError as exc:
        print(f"Error: {exc}\nVuelve a lanzarlo: sigue donde se quedó.", file=sys.stderr)
        return 1
    if missing:
        print(f"Faltan o no coinciden {len(missing)} archivo(s): {', '.join(f.name for f in missing[:10])}", file=sys.stderr)
        return 1
    print(f"Listo: {len(keep)} archivo(s) en «{args.library}» {remote_base}/, tamaños comprobados")
    if pruned:
        print(f"Borrados en el servidor {len(pruned)} render(s) que ya no se usan: {', '.join(pruned[:20])}")
    return 0


def remote_files(client: SeafileClient, repo: str, remote_dir: str) -> Dict[str, Tuple[int, int]]:
    """{name: (size, mtime)} of a remote folder."""
    listing = client._request("GET", f"{client.base}/api2/repos/{repo}/dir/?p={urllib.parse.quote(remote_dir)}")
    return {e["name"]: (int(e.get("size", -1)), int(e.get("mtime", 0))) for e in listing or [] if e.get("type") == "file"}


def already_there(f: Path, remote: Dict[str, Tuple[int, int]]) -> bool:
    """Same size and uploaded after the last local change: an edit that keeps the size is sent again."""
    size, mtime = remote.get(f.name, (-1, 0))
    return size == f.stat().st_size and mtime > f.stat().st_mtime


def _retry(call: Callable[[], Any], tries: int = 4) -> Any:
    for n in range(tries):
        try:
            return call()
        except (SeafileError, OSError) as exc:
            if n == tries - 1:
                raise exc if isinstance(exc, SeafileError) else SeafileError(str(exc)) from exc
            time.sleep(2 * 2 ** n)


if __name__ == "__main__":
    sys.exit(main())
