#!/usr/bin/env python3
"""Import the CC0 sounds of SoundKit (github.com/soundza/soundkit) from a local clone, without running its code.

Usage: python3 scripts/import_soundkit.py <clone> [--out skills/reels-craft/assets/sfx/library]
Writes one .mp3 per sound, all at a similar level, and ``index.json`` with its length and the moment of its hit.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = "registry/soundza/sounds/"


def parse(text: str) -> dict | None:
    def field(name: str) -> str | None:
        hit = re.search(rf"^  {name}: (.+),$", text, re.M)
        return hit[1] if hit and hit[1] != "null" else None

    audio = re.search(r'src: "data:audio/mpeg;base64,([A-Za-z0-9+/=]+)"', text)
    if not audio or "CC0 1.0" not in text or field("ai") != "false":
        return None  # only what is stated to be public domain and not AI made
    name = json.loads(field("name") or '""')
    if not re.fullmatch(r"[a-z0-9-]+", name):
        return None
    return {"name": name, "title": json.loads(field("title") or '""'), "duration": int(float(field("durationMs") or 0)) / 1000,
            "hit": int(float(field("syncMs") or 0)) / 1000, "loop": field("loop") == "true", "audio": base64.b64decode(audio[1])}


def level(audio: bytes, out: Path) -> None:
    """Bring peaks to -12 dB and the average to at most -22 dB: effects sit under the voice."""
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", "pipe:0", "-af", "volumedetect", "-f", "null", "-"], input=audio, capture_output=True, check=True).stderr.decode()
    mean, peak = (float(re.search(rf"{k}_volume: (-?[0-9.]+)", probe)[1]) for k in ("mean", "max"))
    gain = min(-12 - peak, -22 - mean)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "pipe:0", "-map", "0:a", "-map_metadata", "-1", "-af", f"volume={gain:.1f}dB", "-ar", "48000", "-c:a", "libmp3lame", "-q:a", "3", str(out)], input=audio, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clone", type=Path)
    ap.add_argument("--out", type=Path, default=REPO / "skills/reels-craft/assets/sfx/library")
    args = ap.parse_args()

    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", str(args.clone), "-c", "gc.auto=0", *a], capture_output=True, text=True, check=True).stdout

    args.out.mkdir(parents=True, exist_ok=True)
    index = []
    for path in git("ls-tree", "-r", "--name-only", "HEAD", FOLDER).split():
        sound = parse(git("show", f"HEAD:{path}"))
        if sound:
            level(sound.pop("audio"), args.out / f"{sound['name']}.mp3")
            index.append(sound)
    index.sort(key=lambda s: s["name"])
    (args.out / "index.json").write_text(json.dumps({"source": "https://github.com/soundza/soundkit", "license": "CC0 1.0", "commit": git("rev-parse", "HEAD").strip(), "sounds": index}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(index)} sonidos en {args.out}")


if __name__ == "__main__":
    main()
