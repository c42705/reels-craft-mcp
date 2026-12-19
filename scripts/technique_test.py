#!/usr/bin/env python3
"""Build a technique with its SAMPLE and render a small test video (360x640) plus a contact sheet.

    PYTHONPATH=src python3 scripts/technique_test.py chart --out /tmp/pruebas [--seconds 6] [--params otro.json] [--frames]

``--frames`` draws only the contact sheet, much faster while designing. ``--media`` is a folder with fondo.mp4 and
persona.webm, for techniques that contain the presenter.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reels_craft_mcp import techniques  # noqa: E402
from reels_craft_mcp.craft_client import CraftClient  # noqa: E402
from reels_craft_mcp.graphic_templates import BRANDS  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("technique")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=6)
    ap.add_argument("--params", type=Path)
    ap.add_argument("--media", type=Path, default=None)
    ap.add_argument("--frames", action="store_true")
    ap.add_argument("--project", action="store_true", help="save also the .ecproj")
    args = ap.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    mod = techniques.catalog()[args.technique]
    p = {"technique": args.technique, **(json.loads(args.params.read_text()) if args.params else mod.SAMPLE)}
    errors = techniques.validate(p)
    if errors:
        raise SystemExit("\n".join(errors))
    hands = json.loads((args.media / "manos.json").read_text()) if args.media and (args.media / "manos.json").is_file() else {}
    p = techniques.resolve(p, hands.get("words") or [], 0, args.seconds, hands.get("gestures") or [])
    media = None
    if techniques.needs_person(p):
        if not args.media:
            raise SystemExit("Esta técnica contiene a la persona: usa --media")
    if args.media:
        media = {"room": args.media / "fondo.mp4", "person": args.media / "persona.webm"}
    samples = Path(__file__).resolve().parents[1] / "tests" / "media"
    find = lambda v: Path(v) if Path(v).is_absolute() else samples / v  # noqa: E731
    began = time.time()
    with CraftClient("effectcraft", timeout=900) as ec:
        techniques.build(ec, args.technique, p, BRANDS["stargety"], find, media, hands.get("chin"), hands.get("levels") or [])
        built = time.time()
        last = args.seconds - 0.1
        times = [round(0.1 + (last - 0.1) * i / 9, 2) for i in range(10)]
        ec.tool("render_frame", {"times": times, "columns": 5, "max_side": 640, "path": str(out / f"{args.technique}.png"), "inline": False})
        if args.project:
            ec.tool("save_project", {"path": str(out / f"{args.technique}.ecproj")})
        if not args.frames:
            video = out / f"{args.technique}.mp4"
            video.unlink(missing_ok=True)
            ec.run("renderQueue.add", comp=args.technique, format="h264", resolution="third", audio="off", output=str(video))
            res = ec.run("renderQueue.render", timeout=900, wait=True)
            if res.get("failed") or not video.is_file():
                raise SystemExit(json.dumps(res)[:500])
    print(json.dumps({"technique": args.technique, "buildSeconds": round(built - began, 1), "totalSeconds": round(time.time() - began, 1), "sheet": str(out / f"{args.technique}.png")}))


if __name__ == "__main__":
    main()
