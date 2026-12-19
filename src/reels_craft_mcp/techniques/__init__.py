"""Creative techniques, one file each. A new file in this folder is a new technique; nothing else has to change.

A technique module defines:

``ABOUT``  what it shows (Spanish, one line)      ``WHEN``  what the script says when it fits (Spanish)
``FIELDS`` its parameters (see ``check``)          ``SAMPLE`` working parameters for a 5-8 s test, in seconds
``build(k, p)`` draws it with a ``kit.Board``; every moment in ``p`` is already in seconds
``SHRINK`` (optional) False when the drawing must not be reduced to make room for the presenter's face
``VOICE`` (optional) True to receive in ``k.levels`` how loud the voice is, 12 values per second, 0..1
``PERSON`` (optional) True when it contains the presenter    ``cues(p)`` (optional) its sounds
``verify(p)`` (optional) returns a list of problems that the fields cannot express
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

FPS = 30
COMMON = ("technique", "duration", "speaker", "background")  # accepted by every technique
COLOR = re.compile(r"#[0-9a-fA-F]{6}$")


@lru_cache(maxsize=1)
def catalog() -> Dict[str, ModuleType]:
    found = {m.name: importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if m.name != "kit"}
    return {name: mod for name, mod in sorted(found.items()) if hasattr(mod, "build")}


def _value(kind: Any, v: Any, where: str) -> List[str]:
    if isinstance(kind, tuple):
        return [] if v in kind else [f"{where}: usa uno de {', '.join(map(str, kind))}"]
    if isinstance(kind, dict):
        return check(kind, v, where) if isinstance(v, dict) else [f"{where}: debe ser un objeto"]
    name, _, limit = kind.partition(":")
    if name == "text":
        if not isinstance(v, str) or not v.strip():
            return [f"{where}: falta el texto"]
        return [f"{where}: máximo {limit} caracteres"] if limit and len(v) > int(limit) else []
    if name == "number":
        return [] if isinstance(v, (int, float)) and not isinstance(v, bool) else [f"{where}: debe ser un número"]
    if name == "bool":
        return [] if isinstance(v, bool) else [f"{where}: debe ser true o false"]
    if name == "color":
        return [] if isinstance(v, str) and COLOR.match(v) else [f"{where}: usa un color #RRGGBB"]
    if name == "file":
        return [] if isinstance(v, str) and v.strip() else [f"{where}: falta la ruta del archivo"]
    if name == "point":  # fractions of the picture: 0,0 top left, 1,1 bottom right
        return [] if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in v) else [f"{where}: usa [x, y] entre 0 y 1"]
    if name == "area":
        return [] if isinstance(v, (list, tuple)) and len(v) == 4 and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in v) and v[2] > 0 and v[3] > 0 else [f"{where}: usa [x, y, ancho, alto] entre 0 y 1"]
    if name == "time":
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 or isinstance(v, dict) and isinstance(v.get("word"), str) or v in ("start", "end")
        return [] if ok else [f'{where}: usa segundos o {{"word": "palabra"}}']
    raise ValueError(f"Tipo de campo desconocido: {kind}")


def check(fields: Dict[str, Any], p: Dict[str, Any], where: str = "") -> List[str]:
    """Problems of ``p``. Field names: ``x`` required, ``x?`` optional, ``x[2-5]`` list, ``x[2-5]?`` optional list.

    Types: ``text:N`` (max length), ``number``, ``bool``, ``color``, ``file``, ``point``, ``area``, ``time``, a tuple of
    choices, or a dict for nested objects.
    """
    errors, known = [], set()
    for spec, kind in fields.items():
        name, low, high, optional = re.fullmatch(r"(\w+)(?:\[(\d+)-(\d+)\])?(\?)?", spec).groups()
        known.add(name)
        at, v = f"{where}.{name}".lstrip("."), p.get(name)
        if v is None:
            errors += [] if optional else [f"{at}: es obligatorio"]
        elif low is not None:
            if not isinstance(v, list) or not int(low) <= len(v) <= int(high):
                errors.append(f"{at}: debe tener de {low} a {high} elementos")
            else:
                errors += [e for i, row in enumerate(v) for e in _value(kind, row, f"{at}[{i}]")]
        else:
            errors += _value(kind, v, at)
    extra = [k for k in p if k not in known and not k.endswith(("Way", "Hand"))]
    return errors + ([f"{where or 'params'}: campos desconocidos: {', '.join(sorted(extra))}"] if extra else [])


def validate(p: Dict[str, Any]) -> List[str]:
    mod = catalog().get(str(p.get("technique")))
    if not mod:
        return [f"technique debe ser una de: {', '.join(catalog())}"]
    params = {k: v for k, v in p.items() if k not in COMMON}
    errors = check(mod.FIELDS, params)
    if p.get("speaker") not in (None, False, "left", "center", "right"):
        errors.append("speaker: usa left, center, right o false (sin la cara de la persona)")
    if p.get("background") is not None:
        errors += _value("color", p["background"], "background")
    return errors or _verify(mod, params)


def _verify(mod: ModuleType, params: Dict[str, Any]) -> List[str]:
    """The technique's own rules. Those that compare moments wait until ``resolve`` turns words into seconds."""
    try:
        return list(mod.verify(params)) if hasattr(mod, "verify") else []
    except TypeError:
        return []


def needs_person(p: Dict[str, Any]) -> bool:
    return bool(getattr(catalog()[p["technique"]], "PERSON", False))


def _is_time(fields: Dict[str, Any], key: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    for spec, kind in fields.items():
        if re.match(r"\w+", spec)[0] == key:
            return kind == "time", kind if isinstance(kind, dict) else None
    return False, None


def resolve(p: Dict[str, Any], words: Sequence[Dict[str, Any]], start: float, end: float, hands: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """Copy of the params with every moment in seconds from the start of the graphic."""
    from reels_craft_mcp import gestures
    from reels_craft_mcp.scene3d import resolve_time

    local = [{**w, "start": w["start"] - start, "end": w["end"] - start} for w in words if start - 0.05 <= w["start"] < end]
    out = gestures.bind(p, words, hands, start, end)

    def moment(v: Any, where: str) -> float:
        at = resolve_time(v, local, end - start, where) - (2 / FPS if isinstance(v, dict) else 0)  # the hit lands just before the word
        if at > end - start - 0.2:
            raise ValueError(f"{where}: ocurre cuando el gráfico ya termina; alarga el tramo")
        return round(max(0.0, at) * FPS) / FPS

    def walk(node: Dict[str, Any], fields: Dict[str, Any], where: str) -> None:
        for key, v in list(node.items()):
            timed, inner = _is_time(fields, key)
            if timed and v is not None:
                node[key] = [moment(x, f"{where}.{key}") for x in v] if isinstance(v, list) else moment(v, f"{where}.{key}")
            elif inner and isinstance(v, list):
                for i, row in enumerate(v):
                    walk(row, inner, f"{where}.{key}[{i}]")
            elif inner and isinstance(v, dict):
                walk(v, inner, f"{where}.{key}")

    mod = catalog()[p["technique"]]
    walk(out, mod.FIELDS, str(p["technique"]))
    errors = _verify(mod, {k: v for k, v in out.items() if k not in ("technique", *COMMON)})
    if errors:
        raise ValueError("; ".join(errors))
    return {**out, "duration": end - start}


def moments(p: Dict[str, Any]) -> List[float]:
    """Seconds at which something arrives."""
    found: List[float] = []

    def walk(node: Dict[str, Any], fields: Dict[str, Any]) -> None:
        for key, v in node.items():
            timed, inner = _is_time(fields, key)
            if timed and v is not None:
                found.extend(v if isinstance(v, list) else [v])
            elif inner:
                for row in v if isinstance(v, list) else [v]:
                    if isinstance(row, dict):
                        walk(row, inner)

    walk(p, catalog()[p["technique"]].FIELDS)
    return sorted({round(t, 3) for t in found}) or [0.0]


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    """``(second, moment of the sound library)``."""
    mod = catalog()[p["technique"]]
    return mod.cues(p) if hasattr(mod, "cues") else [(t, "tarjeta") for t in moments(p)]


def files(p: Dict[str, Any]) -> List[str]:
    """Paths that the params point to."""
    found: List[str] = []

    def walk(node: Dict[str, Any], fields: Dict[str, Any]) -> None:
        for spec, kind in fields.items():
            v = node.get(re.match(r"\w+", spec)[0])
            for row in v if isinstance(v, list) else [v]:
                if kind == "file" and isinstance(row, str):
                    found.append(row)
                elif isinstance(kind, dict) and isinstance(row, dict):
                    walk(row, kind)

    if p.get("technique") in catalog():
        walk(p, catalog()[p["technique"]].FIELDS)
    return found


def build(ec: Any, name: str, p: Dict[str, Any], brand: Dict[str, str], find: Callable[[str], Path], media: Optional[Dict[str, Any]] = None, chin: Optional[float] = None, levels: Sequence[float] = ()) -> None:
    """Create the composition in the open EffectCraft process from resolved params."""
    from reels_craft_mcp.techniques.kit import H, W, Board

    errors = validate(p)
    if errors:
        raise ValueError("; ".join(errors))
    top = 0.0
    if media and needs_person(p):
        from reels_craft_mcp.presenter_fx import head_top
        top = head_top(media["person"])
    ec.tool("open_project", {"new": True})
    ec.run("comp.new", name=name, width=W, height=H, frameRate=FPS, duration=round(p["duration"] * FPS) / FPS)
    board = Board(ec, p["duration"], media or {}, brand, top, chin or top + 520, find)
    board.levels = list(levels)
    board.backdrop = p.get("background")
    catalog()[p["technique"]].build(board, {k: v for k, v in p.items() if k not in COMMON})
    if media and not needs_person(p) and p.get("speaker") is not False:
        board.speaker(str(p.get("speaker") or "center"), shrink=getattr(catalog()[p["technique"]], "SHRINK", True))


def guide(names: Sequence[str] = ()) -> Dict[str, Any]:
    """What the agent that writes the plan needs to know."""
    found = catalog()
    unknown = [n for n in names if n not in found]
    if unknown:
        raise ValueError(f"No existe {', '.join(unknown)}; usa una de: {', '.join(found)}")
    if not names:
        return {"ok": True, "techniques": {n: {"about": m.ABOUT, "when": m.WHEN, "person": bool(getattr(m, "PERSON", False))} for n, m in found.items()}}
    return {"ok": True, "techniques": {n: {"about": found[n].ABOUT, "when": found[n].WHEN, "fields": found[n].FIELDS, "example": found[n].SAMPLE} for n in names}}
