#!/usr/bin/env python3
"""Download the model files the project needs and verify them (SHA-256). Idempotent.

    python3 scripts/fetch_models.py            # into models/
    python3 scripts/fetch_models.py --dest DIR
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = [
    {
        # YuNet face detector (OpenCV Zoo, MIT licence) used by analyze_source.
        "file": "face_detection_yunet.onnx",
        "url": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2026may.onnx",
        "sha256": "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0",
        "size": 229738,
    },
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(model: dict, dest: Path) -> bool:
    target = dest / model["file"]
    if target.is_file() and sha256(target) == model["sha256"]:
        print(f"  [OK]   {model['file']} ya está y es correcto")
        return True
    part = target.with_name(target.name + ".part")
    print(f"  [RUN]  descargando {model['file']} …", flush=True)
    try:
        with urllib.request.urlopen(model["url"], timeout=60) as resp, part.open("wb") as out:
            out.write(resp.read(model["size"] * 2))
    except OSError as exc:
        print(f"  [MISS] no se pudo descargar {model['file']}: {exc}")
        part.unlink(missing_ok=True)
        return False
    if sha256(part) != model["sha256"]:
        part.unlink(missing_ok=True)
        print(f"  [MISS] {model['file']}: la suma SHA-256 no coincide; descartado")
        return False
    part.replace(target)
    print(f"  [OK]   {model['file']} descargado y verificado")
    return True


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dest", type=Path, default=ROOT / "models")
    args = p.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    return 0 if all([fetch(m, args.dest) for m in MODELS]) else 1


if __name__ == "__main__":
    sys.exit(main())
