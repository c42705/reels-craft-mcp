"""Build a 3D scene from a description as an EffectCraft project whose objects all stay editable.

A scene is ``{duration, camera, lights, objects}``. Every object becomes one named layer, or a null with
its children when it has ``children``. ``keys`` animates any property: ``{"position": [[t, value], ...]}``.
"""

from __future__ import annotations

import copy
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from reels_craft_mcp.craft_client import CraftClient

FPS = 30
PRIMITIVES = {"cube", "sphere", "plane", "torus", "cone", "cylinder"}
KINDS = PRIMITIVES | {"text", "slab", "group"}
PROPS = {
    "position": "transform/position", "scale": "transform/scale", "opacity": "transform/opacity", "orientation": "transform/orientation",
    "rotationX": "transform/rotationX", "rotationY": "transform/rotationY", "rotationZ": "transform/rotation", "anchor": "transform/anchor",
}
SIZES = ("width", "height", "depth", "radius", "tubeRadius", "segments", "rings")


def validate(scene: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    names: set = set()

    def check(objects: Any, where: str) -> None:
        if not isinstance(objects, list) or not objects:
            errors.append(f"{where}: debe ser una lista con al menos un objeto")
            return
        for i, obj in enumerate(objects):
            at = f"{where}[{i}]"
            if not isinstance(obj, dict):
                errors.append(f"{at}: debe ser un objeto")
                continue
            name = obj.get("name")
            if not isinstance(name, str) or not name.strip():
                errors.append(f"{at}: falta name (es el nombre de la capa)")
            elif name in names:
                errors.append(f"{at}: el nombre «{name}» se repite")
            else:
                names.add(name)
            if obj.get("kind") not in KINDS:
                errors.append(f"{at}: kind debe ser uno de {', '.join(sorted(KINDS))}")
            if obj.get("kind") == "text" and not str(obj.get("text") or "").strip():
                errors.append(f"{at}: falta text")
            keys = obj.get("keys") or {}
            if not isinstance(keys, dict):
                errors.append(f"{at}: keys debe ser un objeto")
                keys = {}
            for prop, frames in keys.items():
                if prop not in PROPS:
                    errors.append(f"{at}: no se puede animar «{prop}»")
                elif not isinstance(frames, list) or not all(isinstance(k, (list, tuple)) and len(k) == 2 and isinstance(k[0], (int, float, dict, str)) for k in frames):
                    errors.append(f"{at}: keys.{prop} debe ser [[segundo o ancla de palabra, valor], ...]")
            if obj.get("kind") == "group":
                check(obj.get("children"), f"{at}.children")

    check(scene.get("objects"), "objects")
    return errors


def resolve(scene: Dict[str, Any], words: Sequence[Dict[str, Any]], start: float, end: float) -> Dict[str, Any]:
    """Copy of the scene with word anchors turned into seconds from the start of the graphic."""
    from reels_craft_mcp.scene3d import resolve_time

    local = [{**w, "start": w["start"] - start, "end": w["end"] - start} for w in words if start - 0.05 <= w["start"] < end]
    out = copy.deepcopy(scene)

    def walk(objects: List[Dict[str, Any]]) -> None:
        for obj in objects:
            for prop, frames in (obj.get("keys") or {}).items():
                obj["keys"][prop] = sorted(([resolve_time(t, local, end - start, f"{obj['name']}.{prop}"), v] for t, v in frames), key=lambda k: k[0])
            walk(obj.get("children") or [])

    walk(out["objects"])
    return {**out, "duration": end - start}


def moments(scene: Dict[str, Any]) -> List[float]:
    """Seconds at which something starts to move, for the visual rhythm check."""
    found: set = set()

    def walk(objects: List[Dict[str, Any]]) -> None:
        for obj in objects:
            for frames in (obj.get("keys") or {}).values():
                found.update(round(float(a[0]), 2) for a, b in zip(frames, frames[1:]) if a[1] != b[1])
            walk(obj.get("children") or [])

    walk(scene["objects"])
    return sorted(found)


def top_in_centre(video: Path) -> float:
    """Highest row (1920 px scale) that the scene covers in the middle of the frame, where the face is. A scene with its own
    background replaces the shot on purpose, so it covers nothing."""
    import numpy as np

    codec = ["-c:v", "libvpx-vp9"] if video.suffix == ".webm" else []  # the default decoder ignores the alpha
    raw = subprocess.run(["ffmpeg", "-v", "error", *codec, "-i", str(video), "-vf", "fps=6,alphaextract,crop=iw*0.4:ih,scale=54:192", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    solid = np.frombuffer(raw, np.uint8).reshape(-1, 192, 54) > 128
    if solid.mean() > 0.97:
        return 1920.0
    rows = solid.sum(axis=2) > 2
    covered = np.flatnonzero(rows.any(axis=0))
    return float(covered[0] * 10) if len(covered) else 1920.0


def _snap(t: float) -> float:
    return round(float(t) * FPS) / FPS


def _set(ec: CraftClient, layer: int, path: str, value: Any) -> None:
    ec.tool("set_property", {"layer": layer, "path": path, "value": value})


def _create(ec: CraftClient, obj: Dict[str, Any]) -> int:
    kind, name, pos = obj["kind"], obj["name"], list(obj.get("position") or [0, 0, 0])
    if kind == "group":
        layer = ec.run("layer.newNull", name=name)["layer"]
        ec.run("layer.setSwitch", layers=[layer], switch="threeD", value=True)
        _set(ec, layer, "transform/anchor", [0, 0, 0])
    elif kind in PRIMITIVES:
        extra = {k: obj[k] for k in SIZES if k in obj}
        layer = ec.run("layer.newPrimitive", kind=kind, name=name, baseColor=obj.get("color", "#FFFFFF"), roughness=obj.get("roughness", 0.55),
                       metallic=obj.get("metallic", 0), castsShadows=obj.get("castsShadows", True), acceptsShadows=True, acceptsLights=True, **extra)["layer"]
    else:
        if kind == "text":
            layer = ec.run("layer.newText", text=obj["text"], name=name, position=[540, 960], font=obj.get("font", "Inter"), style=obj.get("style", "Black"),
                           size=obj.get("size", 120), fill=obj.get("color", "#FFFFFF"), justify="center")["layer"]
            _set(ec, layer, "transform/anchor", [0, -0.364 * obj.get("size", 120), 0])
        else:
            layer = ec.run("layer.newShape", kind="rounded", name=name, size=[obj["width"], obj["height"]], fill=obj.get("color", "#FFFFFF"), position=[540, 960])["layer"]
        ec.run("layer.setSwitch", layers=[layer], switch="threeD", value=True)
        _set(ec, layer, "geometryOptions/extrusionDepth", obj.get("depth", 24))
        if obj.get("bevel", 4):
            _set(ec, layer, "geometryOptions/bevelStyle", 3)  # 0 none, 1 angular, 2 concave, 3 convex
            _set(ec, layer, "geometryOptions/bevelDepth", obj.get("bevel", 4))
        _set(ec, layer, "materialOptions/castsShadows", 1 if obj.get("castsShadows", True) else 0)
    _set(ec, layer, "transform/position", pos)
    for prop in ("scale", "orientation", "rotationX", "rotationY", "rotationZ", "opacity"):
        if prop in obj:
            _set(ec, layer, PROPS[prop], obj[prop])
    return layer


def _animate(ec: CraftClient, layer: int, keys: Dict[str, Any]) -> None:
    for prop, frames in keys.items():
        for i, (t, value) in enumerate(frames):
            ec.run("prop.addKey", layer=layer, path=PROPS[prop], time=_snap(t), value=value)
        for i, (t, _value) in enumerate(frames):
            if i:
                ec.run("keys.setEase", layer=layer, path=PROPS[prop], time=_snap(t), side="in", speed=0, influence=75)


def _add(ec: CraftClient, objects: List[Dict[str, Any]], parent: Optional[int], made: Dict[str, int]) -> None:
    for obj in objects:
        layer = made[obj["name"]] = _create(ec, obj)
        if parent is not None:
            ec.run("layer.setParent", layers=[layer], parent=parent, compensate=False)
        _animate(ec, layer, obj.get("keys") or {})
        _add(ec, obj.get("children") or [], layer, made)


def build(ec: CraftClient, name: str, scene: Dict[str, Any]) -> Dict[str, int]:
    """Create the composition in the open EffectCraft process. Returns layer ids by name."""
    errors = validate(scene)
    if errors:
        raise ValueError("Escena no válida: " + "; ".join(errors))
    ec.tool("open_project", {"new": True})
    ec.run("comp.new", name=name, width=1080, height=1920, frameRate=FPS, duration=_snap(scene["duration"]))
    ec.run("comp.renderer", renderer="advanced3d")  # slabs and text have volume only there
    made: Dict[str, int] = {}
    cam = scene.get("camera") or {}
    made["Cámara"] = ec.run("layer.newCamera", name="Cámara", type="twoNode", position=cam.get("position", [540, 500, -2600]), poi=cam.get("poi", [540, 1250, 0]),
                            zoom=cam.get("zoom", 2667))["layer"]
    for i, light in enumerate(scene.get("lights") or [{"kind": "Ambient", "intensity": 55}, {"kind": "Parallel", "intensity": 80, "position": [100, -600, -1400], "poi": [540, 1400, 0], "castsShadows": True}]):
        params = {"name": f"Luz {i + 1}", **light}
        diffusion = params.pop("shadowDiffusion", None)
        made[params["name"]] = ec.run("layer.newLight", **params)["layer"]
        if diffusion is not None:
            _set(ec, made[params["name"]], "lightOptions/shadowDiffusion", diffusion)
    _add(ec, scene["objects"], None, made)
    return made
