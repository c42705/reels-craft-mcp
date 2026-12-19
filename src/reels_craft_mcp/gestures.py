"""Hand gestures of the presenter: found once in the source, usable as moments of the plan.

A moment written as ``{"word": "drama", "gesture": true}`` happens at the strongest hand movement next to that word,
and the effect receives the direction of the hand.
"""

from __future__ import annotations

import copy
import json
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Sequence

from reels_craft_mcp import project_manager as pm

REPO = Path(__file__).resolve().parents[2]
PYTHON = REPO / "tools" / "vision" / ".venv-hands" / "bin" / "python"
SCRIPT = REPO / "tools" / "vision" / "detect_hands.py"
NEAR = 0.7  # seconds between the word and its gesture
STRONG = 0.3  # travel, in frame widths, worth telling the director about


def detect(video: Path) -> Dict[str, Any]:
    if not PYTHON.is_file():
        raise RuntimeError("Falta el detector de manos (opcional): ejecuta ./scripts/install.sh --hands")
    done = subprocess.run([str(PYTHON), str(SCRIPT), "--video", str(video)], capture_output=True, text=True, timeout=3600)
    if done.returncode:
        raise RuntimeError(f"No se pudieron detectar las manos: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def on_timeline(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The gestures that survive the cuts, in seconds of the reel and fractions of the 9:16 frame."""
    from reels_craft_mcp.presenter_cutout import _centre

    info = (manifest.get("source") or {}).get("mediaInfo") or {}
    w, h = float(info.get("width") or 1080), float(info.get("height") or 1920)
    seen = w * max(1080 / w, 1920 / h) / 1080  # width of the shot once it covers the frame, in frames
    out = []
    for seg in manifest.get("segments") or []:
        shift = min(max(seen * _centre(manifest, seg) - 0.5, 0.0), seen - 1)
        for g in (manifest.get("gestures") or {}).get("gestures") or []:
            if seg["sourceStart"] <= g["peak"] < seg["sourceEnd"]:
                move = seg["start"] - seg["sourceStart"]
                out.append({**g, "start": round(max(seg["start"], g["start"] + move), 3), "peak": round(g["peak"] + move, 3), "end": round(min(seg["end"], g["end"] + move), 3),
                            "from": [round(g["from"][0] * seen - shift, 3), g["from"][1]], "to": [round(g["to"][0] * seen - shift, 3), g["to"][1]], "size": round(g["size"] * seen, 3),
                            "path": [[round(t + move, 3), round(x * seen - shift, 3), y] for t, x, y in g.get("path") or [[g["start"], *g["from"]], [g["end"], *g["to"]]]]})
    return sorted(out, key=lambda g: g["peak"])


def analyze(project_dir: str) -> Dict[str, Any]:
    """Detect and store the gestures; returns the strong ones with the word said at that moment."""
    from reels_craft_mcp.presenter_cutout import source_path

    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    if manifest.get("mode") != "raw" or not manifest.get("segments"):
        raise ValueError("analyze_gestures necesita un video grabado con cortes (auto_cut_raw)")
    manifest["gestures"] = detect(source_path(root, manifest))
    pm.save_manifest(root, manifest)
    found = on_timeline(manifest)
    words = manifest.get("timelineWords") or []
    strong = []
    for g in found:
        if g["size"] >= STRONG:
            said = min(words, key=lambda w: abs((w["start"] + w["end"]) / 2 - g["peak"]), default=None)
            strong.append({"at": g["peak"], "word": said["word"] if said else None, "direction": g["direction"], "size": g["size"], "fingers": g["fingers"]})
    return {"ok": True, "handsVisible": manifest["gestures"]["withHands"], "gestures": len(found), "strong": strong,
            "next": "Usa {\"word\": \"...\", \"gesture\": true} en los momentos del plan que deban seguir a la mano"}


def nearest(found: Sequence[Dict[str, Any]], at: float) -> Dict[str, Any] | None:
    close = [g for g in found if abs(g["peak"] - at) <= NEAR]
    return max(close, key=lambda g: g["size"] * g["speed"] / (1 + 2 * abs(g["peak"] - at)), default=None)


def way(g: Dict[str, Any]) -> List[float]:
    dx, dy = g["to"][0] - g["from"][0], (g["to"][1] - g["from"][1]) * 16 / 9
    size = math.hypot(dx, dy) or 1.0
    return [round(dx / size, 3), round(dy / size, 3)]


def bind(tree: Any, words: Sequence[Dict[str, Any]], found: Sequence[Dict[str, Any]], start: float, end: float) -> Any:
    """Copy of the params where gesture moments are seconds of the graphic; their direction goes in ``<key>Way`` and the path of the
    hand, ``[second, x, y]`` in fractions of the frame, in ``<key>Hand``."""
    from reels_craft_mcp.scene3d import resolve_time

    local = [{**w, "start": w["start"] - start, "end": w["end"] - start} for w in words if start - 0.05 <= w["start"] < end]

    def is_gesture(v: Any) -> bool:
        return isinstance(v, dict) and "gesture" in v

    def find(v: Dict[str, Any], where: str) -> tuple[float, Dict[str, Any]]:
        at = resolve_time({k: x for k, x in v.items() if k not in ("gesture", "offset")}, local, end - start, where)
        g = nearest(found, start + at)
        if v["gesture"] is not True or g is None:
            raise ValueError(f"{where}: no hay un gesto de la mano cerca de «{v.get('word')}»; ejecuta analyze_gestures o quita \"gesture\"")
        return round(min(max(0.0, g["peak"] + float(v.get("offset") or 0) - start), end - start), 3), g

    def walk(node: Any, where: str) -> Any:
        if isinstance(node, list):
            return [find(v, where)[0] if is_gesture(v) else walk(v, where) for v in node]
        if isinstance(node, dict):
            out = {}
            for key, v in node.items():
                if is_gesture(v):
                    out[key], g = find(v, f"{where}.{key}")
                    out[f"{key}Way"] = way(g)
                    out[f"{key}Hand"] = [[round(max(0.0, t - start), 3), x, y] for t, x, y in g.get("path") or []]
                else:
                    out[key] = walk(v, f"{where}.{key}")
            return out
        return copy.deepcopy(node)

    return walk(tree, "gesto")
