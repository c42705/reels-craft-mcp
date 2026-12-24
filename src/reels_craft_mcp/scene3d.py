"""Optional 3D scenes: validate a JSON scene spec, anchor it to spoken words, and render it.

The drawing library lives in ``tools/scene3d``. Every moment in a spec is either seconds or an anchor such as
``{"word": "database", "occurrence": 1, "offset": 0.1}``, so a new cut moves the animation by itself.
The reel is drawn in short segments cached by content: only the segments that changed are drawn again.
"""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence

from reels_craft_mcp.config import SIDECAR_ROOT
from reels_craft_mcp.speech_align import map_words_to_timeline, normalize_text

TOOL_DIR = SIDECAR_ROOT / "tools" / "scene3d"
OBJECTS = {
    "block": "sólido con texto opcional", "sphere": "esfera", "cylinder": "cilindro", "discs": "pila de discos; pista value",
    "window": "ventana de aplicación; button, rows, frames (video), close; pista value", "card": "tarjeta; icon, text, rows, heading o band", "tag": "etiqueta con agujero o en píldora",
    "box": "caja de envío", "gear": "engranaje; spin, teeth; pista value (vueltas)", "calendar": "calendario; days; pista value", "clock": "reloj; speed",
    "gauge": "medidor; pista value", "chair": "silla", "figure": "persona esquemática", "bubble": "globo de chat", "chart": "panel de barras; values, stand, low; pista value", "board": "tablero de tareas; columns", "plug": "conector con dos clavijas",
    "checklist": "lista con marcas; items; pista value", "text": "palabras sueltas", "icon": "check, cross, plus, play, arrow, cursor",
    "ring": "aro", "cone": "cono", "gem": "gema facetada", "path": "tubo entre puntos (cable, ruta, línea); points; pista value", "picture": "secuencia de imágenes",
    "word3d": "texto 3D real: letras con volumen y material, animadas una a una (anim: cascade, spin, type, slam, drag); text, fontSize, depth, finish, accent (lados), wave",
    "vehicle": "vehículo de juguete; kind (car, sport, truck, scooter, bus), text (costados), plate, speed (giro de ruedas), lights; mira a cámara, gíralo con rot",
    "pump": "surtidor de gasolina; text; pista value (nivel)", "tank": "depósito de vidrio con líquido; color, text; pista value (nivel)", "roadsign": "señal de tráfico; shape (diamond, board, arrow), side, text",
}
ENTER = ("none", "drop", "rise", "pop", "slide", "snap", "spin", "zoom", "float")
EXIT = ("none", "trap", "fall", "collapse", "pop", "sink", "slide", "compress", "zoom")
ACTION = ("shake", "jump", "pulse", "squash", "swing", "recoil", "tremble", "turn")
TRACKS = ("value", "x", "y", "z", "rx", "ry", "rz", "scale", "glow", "color")
MODES = {"preview": ("single",), "final": ("back", "presenter", "front")}
SEGMENT_SEC = 2.0
EXIT_HOLD = 1.2  # seconds an object stays drawable after its exit starts; same default as lib/stage.js
CURVES = ("out", "linear", "in", "inOut", "back")
SOUNDS = ("thud", "whoosh", "pop", "click", "tone", "chime")
MAX_PARTICLES = 400
SDF_KINDS = {"tiles": "campo infinito de tarjetas de app que suben y bajan; algunas se encienden", "tunnel": "anillos en profundidad, la cámara los atraviesa",
             "blobs": "esferas blandas que se funden en una", "gyroid": "red porosa, compleja pero ordenada", "grid": "suelo infinito con líneas de luz",
             "city": "calle infinita entre edificios de juguete y árboles; night (0..1) enciende las ventanas, road = media anchura"}
SWARM_KINDS = {"flow": "corriente de puntos de from a to (datos, avisos, atención)", "dust": "motas flotando en una caja (aire, calma, luz visible)",
               "burst": "explosión desde pos que frena y cae", "orbit": "anillo girando alrededor de pos (distracción)", "rain": "rayas que caen (saturación, ruido)"}
FINISHES = ("matte", "paper", "gloss", "rubber", "metal", "satin", "glass", "crystal", "frosted", "iridescent", "chrome", "lacquer")
MAX_SWARM = 30000
MAX_OBJECTS = 400
CUTOUT_MARK = "cutout.json"  # written by presenter_cutout next to the frames
_TIME_KEYS = {"at", "until"}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class SceneError(ValueError):
    """The scene spec cannot be used; ``errors`` lists every problem in Spanish."""

    def __init__(self, errors: Sequence[str]):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


# --- anchors -----------------------------------------------------------------------------------------------------

def timeline_words(manifest: dict) -> list[dict]:
    """Words of the edited reel, with times on the timeline."""
    return map_words_to_timeline(manifest.get("words") or [], manifest.get("segments") or [])


def _tokens(words: Iterable[dict]) -> list[tuple[str, float, float]]:
    return [(tok, float(w["start"]), float(w["end"])) for w in words for tok in normalize_text(w["word"]).split()]


def _find(tokens: Sequence[tuple[str, float, float]], phrase: str, start: int = 0) -> list[int]:
    want = normalize_text(phrase).split()
    if not want:
        return []
    return [i for i in range(start, len(tokens) - len(want) + 1) if all(tokens[i + k][0] == w for k, w in enumerate(want))]


def resolve_time(value: Any, words: Sequence[dict], duration: float, where: str = "at") -> float:
    """Seconds for a number, ``"start"``, ``"end"`` or a word anchor. Raises ``SceneError``."""
    if isinstance(value, bool):
        raise SceneError([f"{where}: el tiempo no es válido ({value!r})."])
    if isinstance(value, (int, float)) and math.isfinite(value):
        return round(float(value), 3)
    if value in ("start", "end"):
        return 0.0 if value == "start" else round(float(duration), 3)
    if not (isinstance(value, dict) and isinstance(value.get("word"), str)):
        raise SceneError([f'{where}: usa segundos, "start", "end" o {{"word": "palabra", "occurrence": 1, "offset": 0}}.'])
    unknown = set(value) - {"word", "occurrence", "offset", "edge"}
    if unknown:
        raise SceneError([f"{where}: campos desconocidos en el ancla: {', '.join(sorted(unknown))}."])
    phrase, n, offset, edge = value["word"], value.get("occurrence", 1), value.get("offset", 0), value.get("edge", "start")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise SceneError([f'{where}: "occurrence" debe ser un entero desde 1.'])
    if not isinstance(offset, (int, float)) or isinstance(offset, bool) or not math.isfinite(offset):
        raise SceneError([f'{where}: "offset" debe ser un número de segundos.'])
    if edge not in ("start", "end"):
        raise SceneError([f'{where}: "edge" debe ser "start" o "end".'])
    tokens = _tokens(words)
    hits = _find(tokens, phrase)
    if not hits:
        near = difflib.get_close_matches(normalize_text(phrase), sorted({t[0] for t in tokens}), n=3, cutoff=0.6)
        hint = f" ¿Quizá «{'», «'.join(near)}»?" if near else ""
        raise SceneError([f"{where}: «{phrase}» no aparece en la transcripción.{hint}"])
    if n > len(hits):
        raise SceneError([f"{where}: «{phrase}» aparece {len(hits)} vez/veces y se pidió la {n}."])
    first = hits[n - 1]
    last = first + len(normalize_text(phrase).split()) - 1
    return round(max(0.0, (tokens[first][1] if edge == "start" else tokens[last][2]) + float(offset)), 3)


def _resolve_tree(node: Any, words: Sequence[dict], duration: float, where: str, errors: list[str]) -> Any:
    if isinstance(node, list):
        return [_resolve_tree(v, words, duration, f"{where}[{i}]", errors) for i, v in enumerate(node)]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        path = f"{where}.{key}" if where else key
        if key in _TIME_KEYS:
            try:
                out[key] = resolve_time(value, words, duration, path)
            except SceneError as exc:
                errors.extend(exc.errors)
                out[key] = 0.0
        else:
            out[key] = _resolve_tree(value, words, duration, path, errors)
    return out


# --- words on the wall -------------------------------------------------------------------------------------------

def _split_lines(text: str, max_chars: int = 13) -> list[str]:
    parts = text.split()
    if len(text) <= max_chars or len(parts) == 1:
        return [text]
    cut = min(range(1, len(parts)), key=lambda i: max(len(" ".join(parts[:i])), len(" ".join(parts[i:]))))
    return [" ".join(parts[:cut]), " ".join(parts[cut:])]


def word_pages(config: dict, words: Sequence[dict], duration: float) -> list[dict]:
    """Pages ``{at, until, lines}`` from ``config``: automatic, or phrases the plan wrote (``"LINE|LINE"``)."""
    upper = (config.get("style") or {}).get("upper", True)
    pages: list[dict] = []
    given = config.get("pages")
    if given is None:
        limit, chunk = int(config.get("maxWords", 3)), []
        for i, w in enumerate(words):
            chunk.append(w)
            nxt = words[i + 1] if i + 1 < len(words) else None
            text = " ".join(c["word"] for c in chunk)
            if nxt is None or len(chunk) >= limit or len(text) >= 18 or re.search(r"[.,;:!?…]$", w["word"]) or nxt["start"] - w["end"] > 0.6:
                pages.append({"at": float(chunk[0]["start"]), "end": float(w["end"]), "lines": _split_lines(text)})
                chunk = []
    else:
        tokens, cursor, errors = _tokens(words), 0, []
        for i, item in enumerate(given):
            page = {"text": item} if isinstance(item, str) else dict(item)
            lines = [ln.strip() for ln in str(page.pop("text", "")).split("|") if ln.strip()]
            if not lines:
                errors.append(f"words.pages[{i}]: falta el texto.")
                continue
            if "at" not in page:
                hits = _find(tokens, " ".join(lines), cursor)
                if not hits:
                    errors.append(f"words.pages[{i}]: «{' '.join(lines)}» no aparece en la transcripción a partir de la página anterior.")
                    continue
                last = hits[0] + len(normalize_text(" ".join(lines)).split()) - 1
                page.update(at=tokens[hits[0]][1], end=tokens[last][2])
                cursor = last + 1
            pages.append({**page, "lines": lines})
        if errors:
            raise SceneError(errors)
    pages.sort(key=lambda p: p["at"])
    for i, p in enumerate(pages):
        end = p.pop("end", None)
        following = pages[i + 1]["at"] if i + 1 < len(pages) else duration + 1
        p["until"] = round(min(following, p.get("until", (end + 1.0) if end is not None else following)), 3)
        p["at"] = round(p["at"], 3)
        p["lines"] = [ln.upper() for ln in p["lines"]] if upper else p["lines"]
    return pages


def _ink(color: str) -> str:
    if not _HEX.match(color or ""):
        return "#15131F"
    r, g, b = (((int(color[i:i + 2], 16) / 255) + 0.055) / 1.055 for i in (1, 3, 5))
    return "#15131F" if 0.2126 * r ** 2.4 + 0.7152 * g ** 2.4 + 0.0722 * b ** 2.4 > 0.22 else "#FFFBF0"


# --- validation and resolution -----------------------------------------------------------------------------------

def _vec(value: Any, n: int = 3) -> bool:
    return isinstance(value, list) and len(value) == n and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)


def _curves(node: Any) -> list[Any]:
    """Every ``curve`` written anywhere in the spec."""
    if isinstance(node, dict):
        return ([node["curve"]] if "curve" in node else []) + [c for v in node.values() for c in _curves(v)]
    return [c for v in node for c in _curves(v)] if isinstance(node, list) else []


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _inside(root: Path, rel: Any) -> Path | None:
    if not isinstance(rel, str) or not rel or Path(rel).is_absolute():
        return None
    full = (root / rel).resolve()
    return full if full.is_relative_to(root.resolve()) else None


def validate_spec(spec: Any, root: Path | None = None) -> list[str]:
    """Structural problems of a spec, in Spanish. Anchors are checked by ``resolve_spec``."""
    if not isinstance(spec, dict):
        return ["La escena debe ser un objeto JSON."]
    errors: list[str] = []
    unknown = set(spec) - {"version", "stage", "acts", "camera", "presenter", "words", "objects", "particles", "fonts", "module", "fps", "width", "height", "impacts", "lamps", "sounds", "post", "sdf", "swarms", "beams", "physics"}
    if unknown:
        errors.append(f"Campos desconocidos en la escena: {', '.join(sorted(unknown))}.")
    for key, kind in (("stage", dict), ("camera", dict), ("presenter", dict), ("words", dict), ("acts", list), ("objects", list), ("particles", list), ("fonts", list), ("impacts", list), ("lamps", list), ("sounds", dict), ("post", dict), ("sdf", list), ("swarms", list), ("beams", list), ("physics", dict)):
        if spec.get(key) is not None and not isinstance(spec[key], kind):
            errors.append(f'"{key}" debe ser {"una lista" if kind is list else "un objeto"}.')
    if errors:
        return errors
    for key, low, high in (("fps", 1, 120), ("width", 64, 4096), ("height", 64, 4096)):
        if key in spec and not (isinstance(spec[key], int) and low <= spec[key] <= high):
            errors.append(f'"{key}" debe ser un entero entre {low} y {high}.')
    custom = bool(spec.get("module"))  # a project module may add names this list does not know

    def known(name: Any, names: Iterable[str], where: str, what: str) -> None:
        if name not in names and not (custom and isinstance(name, str) and name):
            errors.append(f"{where}: {what} desconocido ({name!r}). Disponibles: {', '.join(names)}.")

    for i, act in enumerate(spec.get("acts") or []):
        if not isinstance(act, dict) or "at" not in act:
            errors.append(f'acts[{i}]: cada acto necesita "at".')
            continue
        for key in ("wall", "floor", "text"):
            if key in act and not (isinstance(act[key], str) and _HEX.match(act[key])):
                errors.append(f"acts[{i}].{key}: usa un color #RRGGBB.")
    for group_, rows in (("camera.keys", (spec.get("camera") or {}).get("keys")), ("presenter.poses", (spec.get("presenter") or {}).get("poses"))):
        for i, row in enumerate(rows or []):
            if not isinstance(row, dict) or "at" not in row:
                errors.append(f'{group_}[{i}]: falta "at".')
            elif any(k in row and not _vec(row[k]) for k in ("pos", "look")):
                errors.append(f'{group_}[{i}]: "pos" y "look" son listas de 3 números.')
    for value in _curves(spec):
        if value not in CURVES:
            errors.append(f'curve {value!r} no existe: usa {", ".join(CURVES)}.')
    for i, hit in enumerate(spec.get("impacts") or []):
        if not isinstance(hit, dict) or "at" not in hit or not _num(hit.get("strength", 0.2)):
            errors.append(f'impacts[{i}]: usa {{"at", "strength"}}.')
    for i, lamp in enumerate(spec.get("lamps") or []):
        if not isinstance(lamp, dict) or ("pos" in lamp and not _vec(lamp["pos"])) or not all(isinstance(k, dict) and "at" in k and _num(k.get("value")) for k in lamp.get("keys") or []):
            errors.append(f'lamps[{i}]: usa "pos" (3 números), "color", "reach" y "keys" ({{"at", "value"}}).')
    for i, cue in enumerate((spec.get("sounds") or {}).get("cues") or []):
        if not isinstance(cue, dict) or "at" not in cue or cue.get("sound") not in SOUNDS or not all(_num(cue[k]) for k in ("gain", "f", "d", "grit") if k in cue):
            errors.append(f'sounds.cues[{i}]: usa "at", "sound" ({", ".join(SOUNDS)}) y, si hace falta, "gain", "f", "d", "grit" o "notes".')
    for i, act in enumerate((spec.get("presenter") or {}).get("actions") or []):
        if not isinstance(act, dict) or "at" not in act:
            errors.append(f'presenter.actions[{i}]: necesita "move" y "at".')
        else:
            known(act.get("move"), ACTION, f"presenter.actions[{i}]", "gesto")
    ids: set[str] = set()
    for i, obj in enumerate(spec.get("objects") or []):
        where = f"objects[{i}]"
        if not isinstance(obj, dict):
            errors.append(f"{where}: debe ser un objeto.")
            continue
        if obj.get("id"):
            where += f" ({obj['id']})"
            if obj["id"] in ids:
                errors.append(f"{where}: id repetido.")
            ids.add(obj["id"])
        known(obj.get("type"), OBJECTS, where, "tipo")
        for key in ("pos", "rot"):
            if key in obj and not _vec(obj[key]):
                errors.append(f'{where}: "{key}" es una lista de 3 números.')
        if obj.get("params") is not None and not isinstance(obj["params"], dict):
            errors.append(f'{where}: "params" debe ser un objeto.')
        if obj.get("on", "floor") not in ("floor", "free"):
            errors.append(f'{where}: "on" debe ser "floor" o "free".')
        if obj.get("layer") not in (None, "front", "back"):
            errors.append(f'{where}: "layer" debe ser "front" o "back".')
        for key, names in (("enter", ENTER), ("exit", EXIT)):
            move = obj.get(key)
            if move is not None:
                if not isinstance(move, dict) or "at" not in move:
                    errors.append(f'{where}.{key}: necesita "move" y "at".')
                else:
                    known(move.get("move"), names, f"{where}.{key}", "movimiento")
        for j, act in enumerate(obj.get("actions") or []):
            if not isinstance(act, dict) or "at" not in act:
                errors.append(f'{where}.actions[{j}]: necesita "move" y "at".')
            else:
                known(act.get("move"), ACTION, f"{where}.actions[{j}]", "gesto")
        for name, track in (obj.get("tracks") or {}).items():
            known(name, TRACKS, f"{where}.tracks", "pista")
            if isinstance(track, dict):
                if not {"from", "to", "at"} <= set(track):
                    errors.append(f'{where}.tracks.{name}: usa {{"from", "to", "at", "dur"}} o una lista de {{"at", "value"}}.')
            elif not (isinstance(track, list) and track and all(isinstance(k, dict) and {"at", "value"} <= set(k) for k in track)):
                errors.append(f'{where}.tracks.{name}: usa una lista de {{"at", "value"}}.')
        rep = obj.get("repeat")
        if rep is not None and not (isinstance(rep, dict) and isinstance(rep.get("count"), int) and 1 <= rep["count"] <= 60 and ("step" not in rep or _vec(rep["step"]))):
            errors.append(f'{where}.repeat: "count" de 1 a 60 y "step" con 3 números.')
    if sum(o.get("repeat", {}).get("count", 1) if isinstance(o, dict) and isinstance(o.get("repeat"), dict) and isinstance(o["repeat"].get("count"), int) else 1 for o in spec.get("objects") or []) > MAX_OBJECTS:
        errors.append(f"La escena supera {MAX_OBJECTS} objetos.")
    for i, p in enumerate(spec.get("particles") or []):
        if not isinstance(p, dict) or "at" not in p or ("pos" in p and not _vec(p["pos"])):
            errors.append(f'particles[{i}]: necesita "at" y, si lleva "pos", 3 números.')
        elif not (isinstance(p.get("count", 36), int) and 0 < p.get("count", 36) <= MAX_PARTICLES):
            errors.append(f"particles[{i}]: entre 1 y {MAX_PARTICLES} partículas.")
    for i, d in enumerate(spec.get("sdf") or []):
        if not isinstance(d, dict) or d.get("kind") not in SDF_KINDS:
            errors.append(f'sdf[{i}]: "kind" debe ser {", ".join(SDF_KINDS)}.')
    for i, w in enumerate(spec.get("swarms") or []):
        if not isinstance(w, dict) or w.get("kind") not in SWARM_KINDS or "at" not in w:
            errors.append(f'swarms[{i}]: necesita "at" y "kind" ({", ".join(SWARM_KINDS)}).')
        elif not (isinstance(w.get("count", 2000), int) and 0 < w.get("count", 2000) <= MAX_SWARM) or any(k in w and not _vec(w[k]) for k in ("pos", "from", "to", "box")):
            errors.append(f"swarms[{i}]: entre 1 y {MAX_SWARM} puntos; pos, from, to y box son listas de 3 números.")
    for i, b in enumerate(spec.get("beams") or []):
        if not isinstance(b, dict) or any(k in b and not _vec(b[k]) for k in ("from", "to")):
            errors.append(f'beams[{i}]: "from" y "to" son listas de 3 números.')
    for i, k in enumerate((spec.get("physics") or {}).get("kicks") or []):
        if not isinstance(k, dict) or "at" not in k or ("pos" in k and not _vec(k["pos"])):
            errors.append(f'physics.kicks[{i}]: necesita "at" y, si lleva "pos", 3 números.')
    post = spec.get("post") or {}
    for group_ in ("keys", "hits"):
        if any(not isinstance(k, dict) or "at" not in k for k in post.get(group_) or []):
            errors.append(f'post.{group_}: cada fila necesita "at".')
    if root is not None:
        def need(rel: Any, where: str, folder: bool) -> None:
            full = _inside(root, rel)
            if full is None:
                errors.append(f"{where}: la ruta debe ser relativa y quedar dentro del proyecto ({rel!r}).")
            elif not (full.is_dir() if folder else full.is_file()):
                errors.append(f"{where}: no existe ({rel}).")
        if spec.get("module"):
            need(spec["module"], "module", False)
        for i, font in enumerate(spec.get("fonts") or []):
            if not (isinstance(font, dict) and font.get("family")):
                errors.append(f'fonts[{i}]: necesita "family" y "file".')
            else:
                need(font.get("file"), f"fonts[{i}]", False)
        if (spec.get("presenter") or {}).get("frames"):
            need(spec["presenter"]["frames"], "presenter.frames", True)
        for i, obj in enumerate(spec.get("objects") or []):
            if isinstance(obj, dict) and isinstance(obj.get("params"), dict) and obj["params"].get("frames"):
                need(obj["params"]["frames"], f"objects[{i}].params.frames", True)
    return errors


def _fill(rows: list[dict], fields: Sequence[str]) -> list[dict]:
    """Sort keyframes and let each one inherit the fields it leaves out."""
    last: dict = {}
    out = []
    for row in sorted(rows, key=lambda r: r["at"]):
        last = {**last, **{k: row[k] for k in fields if k in row}}
        out.append({**last, **row})
    return out


def _expand(obj: dict) -> list[dict]:
    rep = obj.pop("repeat", None)
    if not rep:
        return [obj]
    step, copies = rep.get("step", [0, 0, 0]), []
    per_row, row = rep.get("columns"), rep.get("row", [0, 0, 0])
    for i in range(rep["count"]):
        o = copy.deepcopy(obj)
        a, b = (i % per_row, i // per_row) if per_row else (i, 0)
        base = o.get("pos", [0, 0, 3])
        o["pos"] = [round(base[k] + step[k] * a + row[k] * b, 4) for k in range(3)]
        o["index"] = i
        if o.get("id"):
            o["id"] = f"{o['id']}#{i + 1}"
        for key, gap in (("enter", rep.get("stagger", 0)), ("exit", rep.get("exitStagger", 0))):
            if o.get(key):
                o[key]["at"] = round(o[key]["at"] + i * gap, 3)
        for key, values in (("color", rep.get("colors")), ("text", rep.get("texts"))):
            if values:
                o.setdefault("params", {})[key] = values[i % len(values)]
        if rep.get("jitter"):
            rot = o.get("rot", [0, 0, 0])
            o["rot"] = [rot[0], rot[1], round(rot[2] + rep["jitter"] * (((i * 37) % 11) / 5 - 1), 3)]
        copies.append(o)
    return copies


def resolve_spec(spec: dict, words: Sequence[dict], duration: float, root: Path | None = None) -> dict:
    """Validated copy of ``spec`` with every time in seconds and repetitions written out. Raises ``SceneError``."""
    errors = validate_spec(spec, root)
    if errors:
        raise SceneError(errors)
    raw = copy.deepcopy(spec)
    words_cfg = raw.pop("words", None)
    out = _resolve_tree(raw, words, duration, "", errors)
    if words_cfg is not None:
        cfg = _resolve_tree(words_cfg, words, duration, "words", errors)
        try:
            out["words"] = {"style": cfg.get("style") or {}, "pages": word_pages(cfg, words, duration)}
        except SceneError as exc:
            errors.extend(exc.errors)
    if errors:
        raise SceneError(errors)
    out["acts"] = _fill(out.get("acts") or [{"at": 0.0}], ("wall", "floor", "light", "text"))
    if (out.get("camera") or {}).get("keys"):
        out["camera"]["keys"] = _fill(out["camera"]["keys"], ("pos", "look"))
    if (out.get("presenter") or {}).get("poses"):
        out["presenter"]["poses"] = _fill(out["presenter"]["poses"], ("x", "y", "scale", "tilt"))
    for lamp in out.get("lamps") or []:
        lamp["keys"] = sorted(lamp.get("keys") or [{"at": 0.0, "value": 40}], key=lambda k: k["at"])
    for page in (out.get("words") or {}).get("pages", []):
        act = [a for a in out["acts"] if page["at"] >= a["at"] - 0.01][-1:] or out["acts"][:1]
        page.setdefault("color", act[0].get("text") or out["words"]["style"].get("color") or _ink(act[0].get("wall", "#E9E2D2")))
    objects = []
    for i, obj in enumerate(o for o in out.get("objects") or []):
        tracks = obj.get("tracks") or {}
        for name, track in tracks.items():
            if isinstance(track, dict):
                tracks[name] = [{"at": -1e6, "value": track["from"]}, {"at": track["at"], "value": track["to"], "ease": track.get("dur", 0.6), **({"curve": track["curve"]} if "curve" in track else {})}]
            else:
                tracks[name] = sorted(track, key=lambda k: k["at"])
        for item in _expand(obj):
            if item.get("enter") and item.get("exit") and item["exit"]["at"] < item["enter"]["at"]:
                errors.append(f"objects[{i}]{' (' + obj['id'] + ')' if obj.get('id') else ''}: sale ({item['exit']['at']} s) antes de entrar ({item['enter']['at']} s).")
            objects.append(item)
    if errors:
        raise SceneError(errors)
    out["objects"] = objects
    out["impacts"] = sorted([[o["enter"]["at"], float(o["impact"])] for o in objects if o.get("impact") and o.get("enter")] + [[h["at"], float(h.get("strength", 0.2))] for h in out.get("impacts") or []])
    out.update(fps=spec.get("fps", 30), width=spec.get("width", 1080), height=spec.get("height", 1920), duration=round(float(duration), 3))
    return out


# --- segments and cache ------------------------------------------------------------------------------------------

def _keys_for(rows: Sequence[dict], a: float, b: float) -> list[dict]:
    """Keyframes that can influence [a, b): the two last ones before it (a blend needs both) and those inside."""
    before = [r for r in rows if r["at"] <= a]
    return before[-2:] + [r for r in rows if a < r["at"] < b]


def _life(obj: dict) -> tuple[float, float]:
    enter, leave = obj.get("enter"), obj.get("exit")
    start = enter["at"] - max(1.0, float(enter.get("dur", 0))) if enter else -math.inf
    return start, leave["at"] + float(leave.get("hold", EXIT_HOLD)) if leave else math.inf


def segment_spec(resolved: dict, a: float, b: float) -> dict:
    """The part of a resolved scene that can be seen in [a, b). It is all the renderer receives, so it is also the cache key."""
    out = {k: copy.deepcopy(resolved[k]) for k in ("stage", "camera", "presenter") if k in resolved}
    out["acts"] = _keys_for(resolved["acts"], a, b)
    if (out.get("camera") or {}).get("keys"):
        out["camera"]["keys"] = _keys_for(out["camera"]["keys"], a, b)
    if (out.get("presenter") or {}).get("poses"):
        out["presenter"]["poses"] = _keys_for(out["presenter"]["poses"], a, b)
    if (out.get("presenter") or {}).get("actions"):
        out["presenter"]["actions"] = [g for g in out["presenter"]["actions"] if a - 3 < g["at"] < b]
    if resolved.get("lamps"):
        out["lamps"] = [{**lamp, "keys": _keys_for(lamp["keys"], a, b) or lamp["keys"][:1]} for lamp in resolved["lamps"]]
    if resolved.get("words"):
        out["words"] = {"style": resolved["words"]["style"], "pages": [p for p in resolved["words"]["pages"] if p["at"] - 0.1 < b and p["until"] > a - 0.1]}
    out["objects"] = [o for o in resolved["objects"] if _life(o)[0] < b and _life(o)[1] > a]
    out["particles"] = [p for p in resolved.get("particles") or [] if p["at"] < b and (p.get("until", math.inf) if p.get("move") == "settle" else p["at"] + p.get("dur", 1.1)) > a]
    out["impacts"] = [i for i in resolved["impacts"] if i[0] < b and i[0] + 1 > a]
    # A physical object pushes the others until the end: every one that has appeared goes in, so a frame is the same in any segment.
    physical = [o for o in resolved["objects"] if o.get("physics") is not None and (o.get("enter") or {}).get("at", 0) < b]
    if physical:
        out["objects"] = [o for o in resolved["objects"] if o in physical or (o.get("physics") is None and o in out["objects"])]
        out["physics"] = copy.deepcopy(resolved.get("physics") or {})
    if resolved.get("post"):
        out["post"] = copy.deepcopy(resolved["post"])
    for key in ("sdf", "beams"):
        if resolved.get(key):
            out[key] = [x for x in resolved[key] if x.get("at", -math.inf) < b and x.get("until", math.inf) > a]
    if resolved.get("swarms"):
        out["swarms"] = [x for x in resolved["swarms"] if x["at"] < b and x.get("until", x["at"] + x.get("dur", 2.5) if x.get("kind") == "burst" else math.inf) > a]
    return out


def _hash_file(path: Path, memo: dict[Path, str]) -> str:
    if path not in memo:
        memo[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    return memo[path]


def _media(resolved: dict, root: Path) -> dict[str, list[str]]:
    folders = [(resolved.get("presenter") or {}).get("frames")] + [(o.get("params") or {}).get("frames") for o in resolved["objects"]]
    media = {}
    for rel in {f for f in folders if f}:
        files = sorted(p.name for p in (root / rel).iterdir() if p.suffix.lower() in (".webp", ".png", ".jpg", ".jpeg"))
        if not files:
            raise SceneError([f"{rel}: la carpeta no tiene imágenes."])
        media[rel] = files
    frames = (resolved.get("presenter") or {}).get("frames")
    if frames and (root / frames / CUTOUT_MARK).is_file():  # made by presenter_cutout: names are frame numbers, with gaps
        media[frames] = _dense(media[frames], max(1, round(resolved["duration"] * resolved["fps"])))
    return media


def attach_silhouette(resolved: dict, root: Path) -> None:
    """With ``presenter.collide``, the height of her outline in columns, every other frame: the physics treats her as solid.

    ``profile.tops`` holds, per sampled frame, the top of each column from 0 (top of the frame) to 1 (empty column).
    """
    presenter = resolved.get("presenter") or {}
    if not presenter.get("collide") or not presenter.get("frames"):
        return
    from PIL import Image

    cfg = presenter["collide"] if isinstance(presenter["collide"], dict) else {}
    columns, every, rows = int(cfg.get("columns", 24)), int(cfg.get("every", 2)), 96
    names, cache, tops = _media(resolved, root)[presenter["frames"]], {}, []
    for f in range(0, len(names), every):
        name = names[f]
        if name not in cache:
            with Image.open(root / presenter["frames"] / name) as img:
                alpha = img.convert("RGBA").getchannel("A").resize((columns, rows), Image.BOX)
            px = alpha.load()
            cache[name] = [round(next((y / rows for y in range(rows) if px[c, y] > 115), 1.0), 3) for c in range(columns)]
        tops.append(cache[name])
    presenter["profile"] = {"columns": columns, "every": every, "tops": tops}


def _dense(files: Sequence[str], total: int) -> list[str]:
    """One name per reel frame; a frame that was not cut out borrows the closest earlier one."""
    named, out, last = {int(Path(f).stem): f for f in files}, [], files[0]
    for i in range(total):
        last = named.get(i, last)
        out.append(last)
    return out


def library_hash(tool_dir: Path = TOOL_DIR) -> str:
    files = [tool_dir / "page.html", tool_dir / "render.js", tool_dir / "package.json", *sorted((tool_dir / "lib").glob("*.js"))]
    digest = hashlib.sha256()
    for f in files:
        digest.update(f.name.encode() + b"\0" + f.read_bytes())
    return digest.hexdigest()


def plan_segments(resolved: dict, root: Path, *, mode: str, scale: float, gl: str = "software", segment_sec: float = SEGMENT_SEC, lib: str | None = None,
                  ranges: Sequence[tuple[int, int]] | None = None) -> list[dict]:
    """Segments ``{key, from, to, part, spec}``; ``key`` covers everything that affects their pixels.

    ``ranges`` limits the drawing to those frames; ``part`` says which range a segment belongs to.
    """
    fps, total = resolved["fps"], max(1, round(resolved["duration"] * resolved["fps"]))
    step, media, memo = max(1, round(segment_sec * fps)), _media(resolved, root), {}
    shared = {"lib": lib or library_hash(), "mode": mode, "scale": round(scale, 5), "gl": gl, "fps": fps, "size": [resolved["width"], resolved["height"]],
              "module": _hash_file(root / resolved["module"], memo) if resolved.get("module") else None,
              "fonts": [[f, _hash_file(root / f["file"], memo)] for f in resolved.get("fonts") or []]}
    segments = []
    grid = [(n, max(a, g), min(b, g + step, total)) for n, (a, b) in enumerate(ranges if ranges is not None else [(0, total)]) for g in range(a // step * step, min(b, total), step)]
    for n, first, last in grid:
        part = segment_spec(resolved, first / fps, last / fps)
        used = {}
        presenter = (part.get("presenter") or {}).get("frames")
        if presenter:
            names = media[presenter]
            used["presenter"] = [_hash_file(root / presenter / names[min(i, len(names) - 1)], memo) for i in range(first, last)]
        for rel in sorted({(o.get("params") or {}).get("frames") for o in part["objects"]} - {None}):
            used[rel] = [_hash_file(root / rel / n, memo) for n in media[rel]]
        blob = json.dumps([shared, first, last, part, used], sort_keys=True, ensure_ascii=False)
        segments.append({"key": hashlib.sha256(blob.encode()).hexdigest()[:24], "from": first, "to": last, "part": n, "spec": part})
    return segments


# --- rendering ---------------------------------------------------------------------------------------------------

def find_chrome() -> str | None:
    """Chrome, Chromium or Edge: REELS_CHROME first, then PATH, then the usual places of each system."""
    custom = os.environ.get("REELS_CHROME")
    if custom:
        return custom if Path(custom).is_file() else shutil.which(custom)
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    places: list[Path] = []
    if sys.platform == "darwin":
        places = [base / f"{n}.app/Contents/MacOS/{n}" for base in (Path("/Applications"), Path.home() / "Applications") for n in ("Google Chrome", "Chromium", "Microsoft Edge")]
    elif os.name == "nt":
        places = [Path(os.environ[v]) / p for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if os.environ.get(v) for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    places += sorted((SIDECAR_ROOT / "tools" / "motion" / "node_modules" / ".remotion").glob("chrome-headless-shell/**/chrome-headless-shell*"))
    return next((str(p) for p in places if p.is_file()), None)


def requirements() -> list[str]:
    """What is missing to render on this machine, in Spanish (empty when ready)."""
    missing = []
    if not (os.environ.get("REELS_NODE") or shutil.which("node")):
        missing.append("Falta Node.js 18 o posterior.")
    if not (TOOL_DIR / "node_modules" / "three").is_dir() or not (TOOL_DIR / "node_modules" / "puppeteer-core").is_dir():
        missing.append("Faltan las dependencias 3D: ejecuta «npm ci» en tools/scene3d.")
    if not find_chrome():
        missing.append("Falta Chrome o Chromium (o indica su ruta en REELS_CHROME).")
    if not shutil.which("ffmpeg"):
        missing.append("Falta ffmpeg.")
    return missing


GPU_TOLERANCE = 0.005  # share of clearly different pixels; antialiased edges stay well below, a missing object well above


def default_workers() -> int:
    return max(1, min(4, (os.cpu_count() or 2) // 2))


def _run(job: dict, work: Path, on_segment) -> None:
    missing = requirements()
    if missing:
        raise SceneError(missing)
    job_file, log = work / "job.json", work / "render.log"
    job_file.write_text(json.dumps({**job, "chrome": find_chrome()}, ensure_ascii=False), encoding="utf-8")
    error = None
    with log.open("w", encoding="utf-8") as err:
        proc = subprocess.Popen([os.environ.get("REELS_NODE") or "node", str(TOOL_DIR / "render.js"), str(job_file)], stdout=subprocess.PIPE, stderr=err, text=True, encoding="utf-8")
        try:
            for line in proc.stdout:
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if "segment" in msg:
                    on_segment(msg)
                error = msg.get("error", error)
            proc.wait()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=20)
    if error or proc.returncode:
        raise SceneError([f"El render 3D falló: {error or log.read_text(encoding='utf-8')[-600:].strip() or proc.returncode}"])


def _job(resolved: dict, root: Path, out: Path, scale: float, passes: Sequence[str], segments: list[dict], workers: int, gl: str) -> dict:
    return {"root": str(root), "out": str(out), "width": resolved["width"], "height": resolved["height"], "fps": resolved["fps"], "scale": scale, "media": _media(resolved, root),
            "module": resolved.get("module"), "fonts": resolved.get("fonts"), "gl": gl, "workers": workers, "passes": list(passes), "segments": segments}


def _ffmpeg(*args: str) -> None:
    done = subprocess.run(["ffmpeg", "-y", "-v", "error", *args], capture_output=True, text=True)
    if done.returncode:
        raise SceneError([f"ffmpeg falló: {done.stderr.strip()[-400:]}"])


def _encode(frames: Path, name: str, target: Path, fps: int) -> None:
    alpha = name in ("presenter", "front")
    # VP9 and not ProRes 4444: FilmCraft drops a whole ProRes frame, without a warning, when its alpha is as busy as hair.
    codec = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "14", "-b:v", "0", "-g", str(fps), "-deadline", "good", "-cpu-used", "4", "-row-mt", "1"] if alpha else ["-c:v", "libx264", "-crf", "16", "-preset", "fast", "-bf", "0", "-pix_fmt", "yuv420p"]
    tmp = target.with_name(f".{target.name}.part{target.suffix}")
    _ffmpeg("-framerate", str(fps), "-i", str(frames / f"{name}_%05d.{'png' if alpha else 'jpg'}"), "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", *codec, str(tmp))
    tmp.replace(target)


def _gpu_matches(resolved: dict, root: Path, work: Path, scale: float, passes: Sequence[str], segments: Sequence[dict]) -> bool:
    """Draw three frames of this very scene with Vulkan and in software: a driver may silently skip objects."""
    import numpy as np
    from PIL import Image

    fps, picks = resolved["fps"], [segments[i] for i in sorted({0, len(segments) // 2, len(segments) - 1})]
    probes = []
    for i, seg in enumerate(picks):
        f = (seg["from"] + seg["to"]) // 2
        spec = segment_spec(resolved, f / fps, (f + 1) / fps)
        if spec.get("post"):  # film grain and glitch are noise: each card draws its own, and that is not a fault
            spec["post"] = {**{k: v for k, v in spec["post"].items() if k not in ("keys", "hits")}, "grain": 0, "glitch": 0}
        probes.append({"key": f"probe_{i}", "from": f, "to": f + 1, "spec": spec})
    for gl in ("software", "vulkan"):
        (work / gl).mkdir(parents=True, exist_ok=True)
        try:
            _run(_job(resolved, root, work / gl, scale, passes, probes, 1, gl), work / gl, lambda msg: None)
        except SceneError:
            if gl == "software":
                raise
            return False
    for good in sorted((work / "software").glob("probe_*/*")):
        a, b = (np.asarray(Image.open(p).convert("RGBA").reduce(3), dtype=np.int16) for p in (good, work / "vulkan" / good.parent.name / good.name))
        if a.shape != b.shape or (np.abs(a - b).max(axis=2) > 40).mean() > GPU_TOLERANCE:
            return False
    return True


def render_scene(root: Path, spec: dict, words: Sequence[dict], duration: float, out_dir: Path, *, mode: str = "preview", scale: float | None = None,
                 workers: int | None = None, gl: str = "software", prune: bool = True, ranges: Sequence[tuple[int, int]] | None = None) -> dict:
    """Draw the scene as video without sound. ``preview``: one flat video. ``final``: back, presenter and front layers.

    Segments whose content did not change are taken from ``out_dir/cache``. With ``ranges`` (frames), only those
    stretches are drawn and each one gives its own files, listed in ``parts``.
    """
    if mode not in MODES:
        raise SceneError([f"Modo desconocido: {mode!r} (preview o final)."])
    scale = scale if scale is not None else (4 / 9 if mode == "preview" else 1.0)
    if not 0.1 <= scale <= 2:
        raise SceneError(['"scale" debe estar entre 0.1 y 2.'])
    root, out_dir = Path(root).resolve(), Path(out_dir).resolve()
    resolved = resolve_spec(spec, words, duration, root)
    if not (resolved.get("presenter") or {}).get("frames"):
        resolved.pop("presenter", None)
    passes = [p for p in MODES[mode] if p != "presenter" or resolved.get("presenter")]
    attach_silhouette(resolved, root)
    auto, gl = gl == "auto", "vulkan" if gl == "auto" else gl
    segments = plan_segments(resolved, root, mode=mode, scale=scale, gl=gl, ranges=ranges)
    if not segments:
        raise SceneError(["No hay ningún tramo que dibujar."])
    cache = out_dir / "cache" / mode
    cache.mkdir(parents=True, exist_ok=True)
    ext = {p: ".webm" if p in ("presenter", "front") else ".mp4" for p in passes}
    stored = lambda key, p: cache / f"{key}_{p}{ext[p]}"  # noqa: E731
    pending = lambda segs: [s for s in segs if not all(stored(s["key"], p).is_file() for p in passes)]  # noqa: E731
    todo = pending(segments)
    if todo and auto:
        with tempfile.TemporaryDirectory(dir=cache, prefix=".work-") as tmp:
            if not _gpu_matches(resolved, root, Path(tmp), scale, passes, todo):
                gl = "software"
                segments = plan_segments(resolved, root, mode=mode, scale=scale, gl=gl, ranges=ranges)
                todo = pending(segments)
    if todo:
        with tempfile.TemporaryDirectory(dir=cache, prefix=".work-") as tmp:
            def keep(msg: dict) -> None:
                frames = Path(tmp) / msg["segment"]
                for p in passes:
                    _encode(frames, p, stored(msg["segment"], p), resolved["fps"])
                shutil.rmtree(frames)
            _run(_job(resolved, root, Path(tmp), scale, passes, todo, workers or default_workers(), gl), Path(tmp), keep)
    parts = []
    for n in sorted({seg["part"] for seg in segments}):
        mine, videos = [seg for seg in segments if seg["part"] == n], {}
        for p in passes:
            target = out_dir / f"scene_{mode}{'' if p == 'single' else '_' + p}{'' if ranges is None else f'_{n + 1:02d}'}{ext[p]}"
            listing = cache / f".{p}.txt"
            listing.write_text("".join(f"file '{stored(seg['key'], p).name}'\n" for seg in mine), encoding="utf-8")
            _ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(target))
            listing.unlink()
            videos[p] = str(target)
        parts.append({"from": mine[0]["from"], "to": mine[-1]["to"], "videos": videos})
    if prune:
        keys = {s["key"] for s in segments}
        for old in cache.glob("*_*.*"):
            if old.name.split("_")[0] not in keys:
                old.unlink()
        written = {Path(v) for part in parts for v in part["videos"].values()}
        for old in out_dir.glob(f"scene_{mode}*.*"):
            if old not in written:
                old.unlink()
    return {"ok": True, "mode": mode, "gl": gl, "videos": parts[0]["videos"], "parts": parts, "segments": len(segments), "rendered": len(todo), "reused": len(segments) - len(todo), "frames": sum(seg["to"] - seg["from"] for seg in segments)}


def render_stills(root: Path, spec: dict, words: Sequence[dict], duration: float, out_dir: Path, times: Sequence[float], *, scale: float = 0.34, mode: str = "preview", gl: str = "software") -> list[str]:
    """A few frames to look at before paying for a render. ``mode="final"`` also writes every layer."""
    root, out_dir = Path(root).resolve(), Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    resolved = resolve_spec(spec, words, duration, root)
    if not (resolved.get("presenter") or {}).get("frames"):
        resolved.pop("presenter", None)
    passes = [p for p in MODES[mode] if p != "presenter" or resolved.get("presenter")]
    attach_silhouette(resolved, root)
    fps, segments = resolved["fps"], []
    for i, t in enumerate(times):
        f = min(max(0, round(t * fps)), max(0, round(duration * fps) - 1))
        segments.append({"key": f"still_{i:03d}", "from": f, "to": f + 1, "spec": segment_spec(resolved, f / fps, (f + 1) / fps)})
    paths: list[str] = []
    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".work-") as tmp:
        _run(_job(resolved, root, Path(tmp), scale, passes, segments, min(2, default_workers()), gl), Path(tmp), lambda msg: None)
        for s in segments:
            for frame in sorted((Path(tmp) / s["key"]).iterdir()):
                target = out_dir / f"{s['key']}_{frame.name.split('_')[0]}{frame.suffix}"
                shutil.move(frame, target)
                paths.append(str(target))
    return paths
