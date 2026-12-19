"""Techniques that mix the presenter with graphics, as native EffectCraft layers (template ``presenter``).

The plan names a technique and the spoken words that trigger it. The engine cuts the presenter out of that stretch,
so a graphic can sit between the person and the room, and every piece stays an editable layer.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp.craft_client import CraftClient

FPS = 30
W, H = 1080, 1920
LEAD = 2 / FPS  # a hit lands just before its word
TIMES = ("on", "markOn", "breakOn", "until", "clearOn")
MARKS = ("circle", "underline", "strike")
TOP = 215.0  # nothing important above: the apps draw their own buttons there
PAPER, INK = "#F4F1EA", "#0B1120"

# technique -> (required fields, optional fields, what it is for)
TECHNIQUES: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...], str]] = {
    "word_behind": (("text", "on"), (), "una palabra gigante detrás de la persona, con la sala a oscuras"),
    "orbit": (("items",), (), "de 3 a 6 tarjetas {text, on} que giran alrededor de la persona"),
    "freeze": (("text", "on"), (), "la imagen se congela, la sala pierde el color y la persona queda con contorno"),
    "panel": (("title", "items"), (), "la cabeza sobresale de un panel con barras {label, value, on}; solo cifras dichas o confirmadas"),
    "shoulder": (("left", "right"), (), "tarjetas {title, text, on} a cada lado de la cabeza: antes y después"),
    "backdrop": (("scenes",), (), "la sala cambia detrás de la persona: {image o color, text?, on}"),
    "shape_match": (("items",), (), "un objeto se convierte en otro con la misma forma: {image o text, color, on}"),
    "marker": (("text", "on", "mark", "markOn"), ("replacement",), "texto marcado a mano: circle, underline o strike"),
    "overload": (("items", "on", "until"), ("clearOn",), "avisos que se acumulan alrededor de la persona"),
    "shatter": (("text", "on", "breakOn"), (), "una palabra que se rompe en pedazos"),
    "paper": (("text", "on"), (), "collage de papel con movimiento a saltos y letras pegadas una a una"),
}
ITEMS: Dict[str, Tuple[str, int, int, Tuple[str, ...]]] = {  # list field, min, max, required in each entry
    "orbit": ("items", 3, 6, ("text", "on")),
    "panel": ("items", 2, 5, ("label", "value", "on")),
    "backdrop": ("scenes", 1, 5, ("on",)),
    "shape_match": ("items", 2, 5, ("color", "on")),
    "overload": ("items", 4, 10, ()),
}


def validate(p: Dict[str, Any]) -> List[str]:
    name = p.get("technique")
    if name not in TECHNIQUES:
        return [f"technique debe ser una de {', '.join(TECHNIQUES)}"]
    required, optional, _ = TECHNIQUES[name]
    errors = [f"{name}: falta {k}" for k in required if p.get(k) in (None, "", [])]
    errors += [f"{name}: no existe el campo «{k}»" for k in p if k not in {"technique", *required, *optional} and not k.endswith(("Way", "Hand"))]
    if name in ITEMS:
        field, low, high, needs = ITEMS[name]
        rows = p.get(field)
        if not isinstance(rows, list) or not low <= len(rows) <= high:
            errors.append(f"{name}: {field} necesita de {low} a {high} elementos")
        elif needs:
            for i, row in enumerate(rows):
                missing = [k for k in needs if not isinstance(row, dict) or row.get(k) in (None, "")]
                if missing:
                    errors.append(f"{name}.{field}[{i}]: falta {', '.join(missing)}")
                elif name == "panel" and (isinstance(row["value"], bool) or not isinstance(row["value"], (int, float)) or row["value"] < 0):
                    errors.append(f"panel.items[{i}]: value debe ser un número")
                elif name == "backdrop" and not (row.get("image") or row.get("color")):
                    errors.append(f"backdrop.scenes[{i}]: falta image o color")
                elif name == "shape_match" and not (row.get("image") or row.get("text")):
                    errors.append(f"shape_match.items[{i}]: falta image o text")
        elif not all(isinstance(r, str) and r.strip() for r in rows):
            errors.append(f"{name}: {field} debe ser una lista de textos")
    if name == "shoulder":
        for side in ("left", "right"):
            card = p.get(side)
            if not isinstance(card, dict) or any(card.get(k) in (None, "") for k in ("title", "text", "on")):
                errors.append(f"shoulder.{side}: necesita title, text y on")
    if name == "marker" and p.get("mark") not in MARKS:
        errors.append(f"marker: mark debe ser {', '.join(MARKS)}")
    if name == "paper" and not 2 <= len(str(p.get("text") or "").replace(" ", "")) <= 9:
        errors.append("paper: text necesita de 2 a 9 letras")
    return errors


def images(p: Dict[str, Any]) -> List[str]:
    return [str(r["image"]) for r in [*(p.get("items") or []), *(p.get("scenes") or [])] if isinstance(r, dict) and r.get("image")]


def resolve(p: Dict[str, Any], words: Sequence[Dict[str, Any]], start: float, end: float, hands: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """Copy of the params with every moment in seconds from the start of the graphic."""
    from reels_craft_mcp import gestures
    from reels_craft_mcp.scene3d import resolve_time

    local = [{**w, "start": w["start"] - start, "end": w["end"] - start} for w in words if start - 0.05 <= w["start"] < end]
    out = gestures.bind(p, words, hands, start, end)

    def walk(node: Any, where: str) -> None:
        if isinstance(node, list):
            for i, row in enumerate(node):
                walk(row, f"{where}[{i}]")
        elif isinstance(node, dict):
            for key, value in node.items():
                if key in TIMES and value is not None:
                    at = resolve_time(value, local, end - start, f"{where}.{key}") - (LEAD if isinstance(value, dict) else 0)
                    if at > end - start - 0.2:
                        raise ValueError(f"{where}.{key}: ocurre cuando el gráfico ya termina; alarga el tramo")
                    node[key] = _snap(max(0.0, at))
                else:
                    walk(value, f"{where}.{key}")

    walk(out, str(p.get("technique")))
    for a, b in (("on", "markOn"), ("on", "breakOn"), ("on", "until"), ("until", "clearOn")):
        if out.get(a) is not None and out.get(b) is not None and out[b] <= out[a]:
            raise ValueError(f"{p['technique']}: {b} debe ocurrir después de {a}")
    rows = out.get("items") or out.get("scenes") or []
    moments_ = [r["on"] for r in rows if isinstance(r, dict)]
    if moments_ != sorted(moments_):
        raise ValueError(f"{p['technique']}: los elementos deben ir en el orden en que se dicen")
    if p.get("technique") == "orbit":
        orbit_speed(moments_)
    return {**out, "duration": end - start}


def moments(p: Dict[str, Any]) -> List[float]:
    """When something happens: used for the sounds and the visual rhythm check."""
    found: set = set()

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for row in node:
                walk(row)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key in TIMES and isinstance(value, (int, float)):
                    found.add(round(float(value), 3))
                else:
                    walk(value)

    walk(p)
    return sorted(found)


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    """``(second, moment of the sound library)`` for resolved params."""
    name, rows = p["technique"], [r["on"] for r in (p.get("items") or p.get("scenes") or []) if isinstance(r, dict)]
    if name in ("orbit", "panel", "shape_match"):
        return [(t, "tarjeta") for t in rows]
    if name == "backdrop":
        return [(t, "entrada") for t in rows]
    if name == "shoulder":
        return [(p["left"]["on"], "entrada"), (p["right"]["on"], "entrada")]
    if name == "marker":
        return [(p["on"], "papel"), (p["markOn"], "error" if p["mark"] == "strike" else "acierto")]
    if name == "overload":
        count = min(4, len(p["items"]))
        return [(p["on"] + (p["until"] - p["on"]) * i / count, "aviso") for i in range(count)] + ([(p["clearOn"], "barrido")] if p.get("clearOn") is not None else [])
    if name == "shatter":
        return [(p["on"], "golpe"), (p["breakOn"], "romper")]
    if name == "paper":
        return [(p["on"] + i * 0.3, "papel") for i in range(2)]
    return [(p["on"], {"word_behind": "apagar", "freeze": "foto"}[name])]


def orbit_speed(at: Sequence[float]) -> float:
    """Degrees per second that bring each card to the front on its word without two cards overlapping."""
    def gap(speed: float) -> float:
        angles = [speed * t % 360 for t in at]
        return min(min(abs(a - b), 360 - abs(a - b)) for i, a in enumerate(angles) for b in angles[:i])

    best = max(range(60, 151, 2), key=lambda s: (min(gap(s), 52), -abs(s - 90)))
    if gap(best) < 44:
        raise ValueError("orbit: hay palabras demasiado seguidas y las tarjetas se encimarían; usa menos tarjetas")
    return float(best)


# --- footage ---------------------------------------------------------------------------------------------------


def footage_key(root: Path, manifest: Dict[str, Any], a: float, b: float) -> str:
    """Changes when the stretch shows other images: the presenter inside the graphic would be out of sync."""
    from reels_craft_mcp import presenter_cutout as pc

    lo, hi = pc.frames(a), pc.frames(b)
    pieces = [[round(at, 3), n, pc._centre(manifest, seg)] for seg, at, n in pc.pieces_between(manifest["segments"], lo, hi)]
    src = pc.source_path(root, manifest)
    return hashlib.sha256(json.dumps([src.name, src.stat().st_size, pieces]).encode()).hexdigest()[:24]


def room(root: Path, manifest: Dict[str, Any], gid: str, a: float, b: float) -> Optional[Dict[str, Any]]:
    """Only the edited shot, for the presenter's face in a circle. None when the picture is not filled by the person."""
    from reels_craft_mcp import presenter_cutout as pc

    if manifest.get("mode") != "raw" or not manifest.get("segments") or "fit" in (manifest.get("framing"), (manifest.get("editPlan") or {}).get("framing")):
        return None
    folder = root / manifest["layout"].get("cutouts", "05_cutouts")
    folder.mkdir(parents=True, exist_ok=True)
    key, video, mark = footage_key(root, manifest, a, b), folder / f"{gid}_fondo.mp4", folder / f"{gid}_fondo.json"
    known = json.loads(mark.read_text(encoding="utf-8")).get("key") if mark.is_file() else None
    if known != key or not video.is_file():
        pc._aroll(pc.source_path(root, manifest), manifest, pc.frames(a), pc.frames(b), video)
        mark.write_text(json.dumps({"key": key}) + "\n", encoding="utf-8")
    return {"room": video, "key": key}


def loudness(root: Path, manifest: Dict[str, Any], a: float, b: float, rate: int = 12) -> List[float]:
    """How loud the voice is through the stretch, 0..1, ``rate`` values per second."""
    import numpy as np

    voice = root / str((manifest.get("audio") or {}).get("voiceCleanFull") or "")
    if not voice.is_file():
        return []
    out: List[float] = []
    for seg in manifest.get("segments") or []:
        lo, hi = max(a, seg["start"]), min(b, seg["end"])
        if hi - lo < 1 / rate:
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seg['sourceStart'] + lo - seg['start']:.3f}", "-t", f"{hi - lo:.3f}", "-i", str(voice), "-ac", "1", "-ar", "12000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
        wave = np.frombuffer(raw, np.int16).astype(float)
        size = 12000 // rate
        out += [float(np.sqrt(np.mean(wave[i:i + size] ** 2))) for i in range(0, len(wave) - size // 2, size)]
    top = float(np.percentile(out, 95)) if out else 0.0
    return [round(min(1.0, v / top), 3) for v in out] if top else []


def footage(root: Path, manifest: Dict[str, Any], gid: str, a: float, b: float) -> Dict[str, Any]:
    """``{room, person, key}`` for the stretch: the edited shot and one transparent WebM of the presenter."""
    from reels_craft_mcp import presenter_cutout as pc

    if manifest.get("mode") != "raw" or not manifest.get("segments"):
        raise ValueError("presenter necesita un video grabado con cortes (auto_cut_raw)")
    if "fit" in (manifest.get("framing"), (manifest.get("editPlan") or {}).get("framing")):
        raise ValueError("presenter necesita que la persona llene el cuadro (framing cover)")
    folder = root / manifest["layout"].get("cutouts", "05_cutouts")
    folder.mkdir(parents=True, exist_ok=True)
    key = footage_key(root, manifest, a, b)
    room, person, mark = folder / f"{gid}_fondo.mp4", folder / f"{gid}_persona.webm", folder / f"{gid}.json"
    known = json.loads(mark.read_text(encoding="utf-8")).get("key") if mark.is_file() else None
    if known != key or not room.is_file() or not person.is_file():
        lo, hi = pc.frames(a), pc.frames(b)
        pc.check_disk(folder, [(lo, hi)])
        pc._aroll(pc.source_path(root, manifest), manifest, lo, hi, room)
        with tempfile.TemporaryDirectory(dir=folder, prefix=".work-") as tmp:
            pc._matte(room, Path(tmp) / "alpha.mov")
            pc.to_alpha_webm(Path(tmp) / "alpha.mov", person)
        mark.write_text(json.dumps({"key": key}) + "\n", encoding="utf-8")
    return {"room": room, "person": person, "key": key}


def head_top(person: Path) -> float:
    """Highest point of the hair (1920 px scale) through the clip."""
    import numpy as np

    raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(person), "-vf", "fps=5,alphaextract,crop=iw*0.4:ih,scale=54:192", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    rows = (np.frombuffer(raw, np.uint8).reshape(-1, 192, 54) > 128).sum(axis=2) > 4
    tops = [int(np.flatnonzero(r)[0]) * 10 for r in rows if r.any()]
    return float(np.percentile(tops, 15)) if tops else 360.0


# --- layers ----------------------------------------------------------------------------------------------------


def _snap(t: float) -> float:
    return round(float(t) * FPS) / FPS


class Kit:
    """Small vocabulary shared by the techniques. New layers always go on top."""

    def __init__(self, ec: CraftClient, duration: float, media: Dict[str, Any], brand: Dict[str, str], top: float, chin: float, find: Callable[[str], Path]):
        self.ec, self.d, self.media, self.b, self.top, self.chin, self.find = ec, duration, media, brand, top, chin, find

    def set(self, layer: int, path: str, value: Any) -> None:
        self.ec.tool("set_property", {"layer": layer, "path": path, "value": value})

    def keys(self, layer: int, path: str, frames: Sequence[Tuple[float, Any]], ease: int = 75) -> None:
        clean: List[Tuple[float, Any]] = []
        for t, v in frames:
            t = _snap(max(0.0, t))
            if clean and t <= clean[-1][0]:
                t = _snap(clean[-1][0] + 1 / FPS)
            clean.append((t, v))
        for t, v in clean:
            self.ec.run("prop.addKey", layer=layer, path=path, time=t, value=v)
        for t, _ in clean[1:] if ease else []:
            self.ec.run("keys.setEase", layer=layer, path=path, time=t, side="in", speed=0, influence=ease)

    def show(self, layer: int, at: float, value: float = 100, hide: Optional[float] = None) -> None:
        """Hard cut in (and out): things arrive moving, not fading."""
        frames: List[Tuple[float, Any]] = [] if at <= 0 else [(at - 1 / FPS, 0), (at, value)]
        if hide is not None:
            frames += [*([] if frames else [(0, value)]), (hide - 1 / FPS, value), (hide, 0)]
        if frames:
            self.keys(layer, "transform/opacity", frames, ease=0)

    def effect(self, layer: int, name: str, n: int, **values: Any) -> None:
        self.ec.run("effect.apply", effect=name, layers=[layer])
        for path, value in values.items():
            self.set(layer, f"effects/#{n}/{path.replace('__', '/')}", value)

    def front(self, layer: int) -> int:
        self.ec.run("layer.arrange", layers=[layer], to="front")
        return layer

    def clip(self, path: Path, name: str, at: float = 0.0) -> int:
        item = self.ec.run("file.import", paths=[str(path)])["items"][0]
        layer = self.ec.run("layer.addItem", item=item, index=1, time=0.0, **({"in": _snap(at)} if at else {}))["layer"]
        self.ec.run("layer.rename", layer=layer, name=name)
        return self.front(layer)

    def room(self, name: str = "VID · Sala", at: float = 0.0) -> int:
        return self.clip(self.media["room"], name, at)

    def person(self, name: str = "VID · Persona recortada", at: float = 0.0) -> int:
        return self.clip(self.media["person"], name, at)

    def solid(self, name: str, color: str) -> int:
        return self.front(self.ec.run("layer.newSolid", name=name, color=color, width=W, height=H)["layer"])

    def shape(self, name: str, kind: str, size: Sequence[float], color: str, at: Sequence[float]) -> int:
        return self.front(self.ec.run("layer.newShape", kind=kind, name=name, size=list(size), fill=color, position=list(at))["layer"])

    def text(self, name: str, text: str, box: Sequence[float], size: float, color: str, at: Sequence[float], lines: int = 1) -> int:
        from reels_craft_mcp.graphic_templates import _text

        el = _text(name, text, tuple(at), tuple(box), size, color, at=0.0, font=self.b["font"], style="Black", max_lines=lines, min_size=24)
        rows = el.text.count("\n") + 1
        pos = [at[0], at[1] - (rows - 1) * el.leading / 2 + el.font_size * 0.364]
        return self.front(self.ec.run("layer.newText", text=el.text, name=name, position=pos, font=self.b["font"], style=el.style, size=el.font_size, leading=el.leading, fill=color, justify="center")["layer"])

    def image(self, path: str, name: str, width: float, height: float, at: Sequence[float], start: float = 0.0) -> Tuple[int, float]:
        """A picture that covers a box. Returns the layer and the scale that covers it."""
        from reels_craft_mcp.workflows import probe_media

        file = self.find(path)
        info = probe_media(file)
        scale = 100 * max(width / info["width"], height / info["height"])
        layer = self.clip(file, name, start)
        self.set(layer, "transform/position", list(at))
        self.set(layer, "transform/scale", [scale, scale])
        return layer, scale

    def carry(self, parent: int, *children: int) -> None:
        for child in children:
            self.ec.run("layer.setParent", layers=[child], parent=parent, compensate=True)

    def null(self, name: str, at: Sequence[float]) -> int:
        layer = self.ec.run("layer.newNull", name=name)["layer"]
        self.set(layer, "transform/position", list(at))
        return layer

    def place(self, layer: int, scale: float, top: float) -> None:
        """Resize the presenter so that the hair starts at ``top``."""
        self.set(layer, "transform/scale", [scale * 100, scale * 100])
        self.set(layer, "transform/position", [W / 2, top + (H / 2 - self.top) * scale])

    def outline(self, layer: int, size: float) -> None:
        self.ec.run("layer.style.add", style="stroke", layers=[layer])
        self.set(layer, "layerStyles/stroke/color", [1, 1, 1, 1])
        self.set(layer, "layerStyles/stroke/size", size)


def _slam(k: Kit, layer: int, at: float, big: float = 145) -> None:
    """Arrive oversized and settle."""
    k.keys(layer, "transform/scale", [(at, [big, big]), (at + 0.2, [100, 100])])
    k.show(layer, at)


def _behind_y(k: Kit) -> float:
    """Centre of a word behind the head: the hair covers about a quarter of the letters."""
    return max(TOP + 55, k.top - 50)


def word_behind(k: Kit, p: Dict[str, Any]) -> None:
    on = p["on"]
    room = k.room()
    k.effect(room, "Exposure", 1)
    k.keys(room, "effects/#1/master/exposure", [(on - 0.45, 0.0), (on, -3.0)])
    word = k.text("TXT · Palabra", p["text"], (1000, 260), 300, k.b["accent"], (W / 2, _behind_y(k)))
    k.ec.run("layer.style.add", style="outerGlow", layers=[word])
    k.set(word, "layerStyles/outerGlow/color", _rgb(k.b["accent"]))
    k.set(word, "layerStyles/outerGlow/size", 45)
    k.keys(word, "transform/scale", [(on - 0.16, [18, 18]), (on + 0.28, [100, 100]), (k.d, [105, 105])])
    k.show(word, on - 0.16)
    k.person()


def orbit(k: Kit, p: Dict[str, Any]) -> None:
    ec, speed, r = k.ec, orbit_speed([i["on"] for i in p["items"]]), 440
    k.room()
    person = k.person()
    ring = k.null("Anillo (gira)", (0, 0))
    ec.run("layer.setSwitch", layers=[person, ring], switch="threeD", value=True)
    k.set(ring, "transform/anchor", [0, 0, 0])
    k.set(ring, "transform/position", [W / 2, min(1115.0, k.chin + 190), 0])
    k.set(ring, "transform/orientation", [352, 0, 0])
    k.keys(ring, "transform/rotationY", [(0, 0), (k.d, speed * k.d)], ease=0)
    for n, item in enumerate(p["items"]):
        on, color = item["on"], k.b["accent"] if n == 0 else PAPER
        angle = math.radians(-speed * on)
        card = k.shape(f"Tarjeta {n + 1}", "rounded", (390, 150), color, (W / 2, H / 2))
        label = k.text(f"TXT · {item['text']}", item["text"], (340, 120), 58, INK, (W / 2, H / 2), lines=2)
        k.carry(card, label)
        ec.run("layer.setSwitch", layers=[card, label], switch="threeD", value=True)
        at = ec.tool("get_property", {"layer": label, "path": "transform/position"})
        at = list(at.get("value", at) if isinstance(at, dict) else at)
        k.set(label, "transform/position", [at[0], at[1], -3])
        ec.run("layer.setParent", layers=[card], parent=ring, compensate=False)
        k.set(card, "transform/position", [-r * math.sin(angle), 0, -r * math.cos(angle)])
        k.keys(card, "transform/rotationY", [(0, 0), (k.d, -speed * k.d)], ease=0)
        k.keys(card, "transform/scale", [(on - 0.16, [140, 140, 140]), (on + 0.06, [100, 100, 100])])
        k.show(card, on - 0.16)
        k.show(label, on - 0.16)


def freeze(k: Kit, p: Dict[str, Any]) -> None:
    ec, on = k.ec, p["on"]
    k.room("VID · En movimiento")

    def still(layer: int) -> int:
        ec.run("time.set", time=on)
        ec.run("layer.freezeFrame", layers=[layer])
        return layer

    room = still(k.room("VID · Sala congelada", on))
    k.effect(room, "Hue/Saturation", 1, saturation=-100)
    k.effect(room, "Exposure", 2, master__exposure=-1.6)
    k.effect(room, "Gaussian Blur", 3, blurriness=70, repeatEdge=True)
    drop = max(0.0, 480 - k.top) * 0.9  # makes room for the word above the hair
    word = k.text("TXT · Palabra", p["text"], (1000, 260), 300, k.b["accent"], (W / 2, max(TOP + 110, k.top + drop - 115)))
    _slam(k, word, on)
    person = still(k.person("VID · Persona congelada", on))
    k.outline(person, 14)
    k.keys(person, "transform/scale", [(on, [100, 100]), (on + 0.13, [107, 107]), (k.d, [109, 109])])
    k.keys(person, "transform/position", [(on, [W / 2, H / 2]), (on + 0.13, [W / 2, H / 2 + drop])])


SMALL, SMALL_TOP = 0.78, 660.0  # the presenter under a chart: large enough to reach the bottom edge


def panel(k: Kit, p: Dict[str, Any]) -> None:
    k.solid("BG · Fondo", k.b["background"])
    k.text("TXT · Título", p["title"], (900, 100), 72, k.b["text"], (W / 2, TOP + 55))
    rows, floor, tallest = p["items"], 800.0, 320.0
    high = max(r["value"] for r in rows) or 1
    slot = 900 / len(rows)
    for n, row in enumerate(rows):
        x, on = 90 + slot * (n + 0.5), row["on"]
        height = max(24.0, tallest * row["value"] / high)
        color = k.b["accent"] if row["value"] == high else "#8B93A3"
        bar = k.shape(f"SHP · Barra {row['label']}", "rect", (slot * 0.62, height), color, (x, floor - height / 2))
        k.set(bar, "transform/anchor", [_anchor(k, bar)[0], _anchor(k, bar)[1] + height / 2])
        k.set(bar, "transform/position", [x, floor])
        k.keys(bar, "transform/scale", [(on - 0.05, [100, 0]), (on + 0.3, [100, 100])])
        number = k.text(f"TXT · Valor {row['label']}", str(row.get("display") or f"{row['value']:g}"), (slot - 10, 84), 76, k.b["text"], (x, floor - height - 100))
        label = k.text(f"TXT · {row['label']}", row["label"], (slot - 10, 54), 42, k.b["text"], (x, floor - height - 34))
        k.show(number, on + 0.1)
        k.show(label, on + 0.1)
    # The room only shows inside the panel; the head comes out over its edge.
    edge = SMALL_TOP + (k.chin - k.top) * SMALL * 0.45
    left = W * SMALL
    room = k.room()
    k.place(room, SMALL, SMALL_TOP)
    matte = k.shape("SHP · Recorte del panel", "rounded", (left, H), "#FFFFFF", (W / 2, edge + H / 2))
    k.ec.run("layer.setTrackMatte", layer=room, matte=matte, kind="alpha")
    person = k.person()
    k.place(person, SMALL, SMALL_TOP)


def _anchor(k: Kit, layer: int) -> List[float]:
    value = k.ec.tool("get_property", {"layer": layer, "path": "transform/anchor"})
    return list(value.get("value", value) if isinstance(value, dict) else value)


def shoulder(k: Kit, p: Dict[str, Any]) -> None:
    first = min(p["left"]["on"], p["right"]["on"])
    pivot = k.null("Cámara (acercamiento)", (W / 2, k.chin))
    room = k.room()
    k.effect(room, "Gaussian Blur", 1, repeatEdge=True)
    k.keys(room, "effects/#1/blurriness", [(first - 0.2, 0), (first + 0.15, 28)])
    person = k.person()  # behind the cards: a head that leans would hide the words
    cards = []
    for side, x, color, ink in (("left", 180, "#1B2436", "#FFFFFF"), ("right", W - 180, k.b["accent"], INK)):
        card, on = p[side], p[side]["on"]
        y = k.top + 40
        box = k.shape(f"Tarjeta {card['title']}", "rounded", (320, 270), color, (x, y))
        title = k.text(f"TXT · {card['title']}", card["title"], (280, 50), 42, ink, (x, y - 85))
        body = k.text(f"TXT · {card['text']}", card["text"], (270, 150), 84, ink, (x, y + 28), lines=2)
        k.carry(box, title, body)
        for layer in (box, title, body):
            k.show(layer, on - 0.1)
        out = -420 if side == "left" else W + 420
        k.keys(box, "transform/position", [(on - 0.1, [out, y]), (on + 0.22, [x, y])])
        cards.append(box)
    k.carry(pivot, room, person)
    k.keys(pivot, "transform/scale", [(first - 0.2, [100, 100]), (first + 0.2, [108, 108]), (k.d, [112, 112])])


def backdrop(k: Kit, p: Dict[str, Any]) -> None:
    k.room()
    scenes = p["scenes"]
    for n, s in enumerate(scenes):
        on = s["on"]
        if s.get("image"):
            layer, scale = k.image(s["image"], f"IMG · Escenario {n + 1}", W, H, (W / 2, H / 2))
        else:
            layer, scale = k.solid(f"BG · Escenario {n + 1}", s["color"]), 100.0
        k.show(layer, on)
        if s.get("onWay"):  # pushed in by the hand
            dx, dy = s["onWay"]
            k.keys(layer, "transform/position", [(on, [W / 2 - dx * W * 0.9, H / 2 - dy * H * 0.9]), (on + 0.2, [W / 2, H / 2])])
        k.keys(layer, "transform/scale", [(on, [scale * 1.22] * 2), (on + 0.25, [scale * 1.06] * 2), (scenes[n + 1]["on"] if n + 1 < len(scenes) else k.d, [scale * 1.0] * 2)])
        if s.get("text"):
            color = s.get("textColor") or ("#FFFFFF" if s.get("image") or _dark(s["color"]) else INK)
            word = k.text(f"TXT · {s['text']}", s["text"], (1000, 250), 260, color, (W / 2, _behind_y(k)))
            k.keys(word, "transform/scale", [(on, [130, 130]), (on + 0.2, [100, 100])])
            k.show(word, on, hide=scenes[n + 1]["on"] if n + 1 < len(scenes) else None)
    k.person()


def shape_match(k: Kit, p: Dict[str, Any]) -> None:
    y, size = 395.0, 360.0
    rows = p["items"]
    for n, row in enumerate(rows):
        on = row["on"] if n else 0.0
        hide = rows[n + 1]["on"] if n + 1 < len(rows) else None
        k.show(k.solid(f"BG · Color {n + 1}", row["color"]), on)
        ink = "#FFFFFF" if _dark(row["color"]) else INK
        disc = k.shape(f"SHP · Disco {n + 1}", "ellipse", (size, size), ink, (W / 2, y))
        turn = [(on, -14), (on + 0.25, 0)]
        if row.get("image"):
            obj, scale = k.image(row["image"], f"IMG · Objeto {n + 1}", size, size, (W / 2, y))
            k.ec.run("layer.setTrackMatte", layer=obj, matte=disc, kind="alpha")
            k.keys(obj, "transform/scale", [(on, [scale * 1.2] * 2), (on + 0.25, [scale] * 2)])
        else:
            obj = k.text(f"TXT · Objeto {n + 1}", row["text"], (size * 0.86, size * 0.62), 130, row["color"], (W / 2, y), lines=2)
            k.show(disc, on, hide=hide)
            k.keys(disc, "transform/scale", [(on, [112, 112]), (on + 0.2, [100, 100])])
        k.keys(obj, "transform/rotation", turn)
        k.show(obj, on, hide=hide)
    k.place(k.person(), 1.0, max(600.0, k.top))  # full size: smaller, the edges of the shot would show


def marker(k: Kit, p: Dict[str, Any]) -> None:
    k.room()
    k.person("VID · Persona recortada")
    band = (k.chin + 20, 1195.0)
    y, accent = (band[0] + band[1]) / 2, k.b["accent"]
    from reels_craft_mcp.graphic_templates import _text

    size = _text("m", p["text"], (W / 2, y), (760, 130), 130, INK, at=0.0, font=k.b["font"], style="Black", max_lines=1, min_size=24).size
    half_w, half_h = size[0] / 2, size[1] / 2
    card = k.shape("SHP · Papel", "rect", (size[0] + 130, size[1] + 100), PAPER, (W / 2, y))
    word = k.text("TXT · Palabra", p["text"], (760, 130), 130, INK, (W / 2, y))
    k.carry(card, word)
    k.set(card, "transform/rotation", -2)
    k.keys(card, "transform/scale", [(p["on"], [130, 130]), (p["on"] + 0.18, [100, 100])])
    k.show(card, p["on"])
    k.show(word, p["on"])
    at, cx, cy = p["markOn"], W / 2, y
    color = {"circle": "#E0342B", "strike": "#E0342B", "underline": accent}[p["mark"]]
    if p["mark"] == "circle":
        turns = [math.radians(-110 + 395 * i / 12) for i in range(13)]
        pts = [[cx + (half_w + 34 + 10 * i / 12) * math.cos(a), cy + (half_h + 24 + 12 * i / 12) * math.sin(a)] for i, a in enumerate(turns)]
    else:
        base = cy if p["mark"] == "strike" else cy + half_h + 8
        pts = [[cx - half_w - 20 + (2 * half_w + 40) * i / 5, base + (-7 if i % 2 else 5)] for i in range(6)]
    tangent = [[(pts[min(i + 1, len(pts) - 1)][j] - pts[max(i - 1, 0)][j]) / 6 for j in (0, 1)] for i in range(len(pts))]
    line = k.ec.run("shape.newPath", vertices=pts, outTangents=tangent, inTangents=[[-a, -b] for a, b in tangent], closed=False, space="comp", fill=False, stroke=color, strokeWidth=14, name="SHP · Trazo a mano")["layer"]
    k.front(line)
    if p["mark"] == "circle":
        k.effect(line, "Radial Wipe", 1, center=[cx, cy], startAngle=-20)
    else:
        k.effect(line, "Linear Wipe", 1, angle=-90)
    full = (cx - half_w - 40) / W * 100, (cx + half_w + 40) / W * 100
    k.keys(line, "effects/#1/completion", [(at, 100), (at + 0.35, 0)] if p["mark"] == "circle" else [(at, 100 - full[0]), (at + 0.25, 100 - full[1])])
    k.show(line, at)
    if p.get("replacement"):
        new = k.text("TXT · Reemplazo", p["replacement"], (760, 130), 130, accent, (W / 2, y))
        swap = _snap(min(at + 0.55, k.d - 0.4))
        for layer in (card, word, line):
            k.ec.run("prop.addKey", layer=layer, path="transform/opacity", time=_snap(swap - 1 / FPS), value=100)
            k.ec.run("prop.addKey", layer=layer, path="transform/opacity", time=_snap(swap), value=0)
        plate = k.shape("SHP · Papel nuevo", "rect", (900, 210), INK, (W / 2, y))
        k.front(new)
        for layer in (plate, new):
            _slam(k, layer, swap, 125)


def overload(k: Kit, p: Dict[str, Any]) -> None:
    on, until, clear, n = p["on"], p["until"], p.get("clearOn"), len(p["items"])
    room = k.room()
    k.effect(room, "Exposure", 1)
    dark = [(on, 0.0), (until, -2.0)]
    k.keys(room, "effects/#1/master/exposure", dark + ([(clear, -2.0), (clear + 0.2, 0.0)] if clear is not None else []), ease=0)

    def notice(i: int) -> None:
        # They come faster and faster, filling from the top down on both sides.
        at = on + (until - on) * (1 - (1 - i / max(1, n - 1)) ** 1.6) if n > 1 else on
        left = i % 2 == 0
        rows = math.ceil(n / 2)
        y = TOP + 70 + (1120 - TOP - 70) * (i // 2) / max(1, rows - 1)
        x = 195 + 14 * (i % 3) if left else W - 195 - 14 * (i % 3)
        box = k.shape(f"Aviso {i + 1}", "rounded", (350, 130), PAPER, (x, y))
        dot = k.shape(f"Aviso {i + 1} · punto", "ellipse", (34, 34), k.b["accent"] if i % 3 else "#E0342B", (x - 138, y))
        label = k.text(f"TXT · Aviso {i + 1}", p["items"][i], (250, 100), 40, INK, (x + 22, y), lines=2)
        k.carry(box, dot, label)
        tilt = (-5, 4, -2, 6, -4)[i % 5]
        if clear is None:
            k.set(box, "transform/rotation", tilt)
        move = [(at, [x + (-500 if left else 500), y]), (at + 0.2, [x, y])]
        if clear is not None:
            # With a gesture they all leave the way the hand goes, the ones it meets first before the rest.
            dx, dy = p.get("clearOnWay") or (-1.0 if left else 1.0, -0.13)
            wait = 0.3 * min(1.0, max(0.0, 0.5 + (x / W - 0.5) * dx + (y / H - 0.35) * dy)) if p.get("clearOnWay") else 0.0
            move += [(clear + wait, [x, y]), (clear + wait + 0.45, [x + dx * 1700, y + dy * 1700])]
            k.keys(box, "transform/rotation", [(clear + wait, tilt), (clear + wait + 0.45, tilt + (70 if dx > 0 else -70))], ease=40)
        k.keys(box, "transform/position", move, ease=45)
        for layer in (box, dot, label):
            k.show(layer, at)

    for i in range(n):
        notice(i)
    k.person()


def shatter(k: Kit, p: Dict[str, Any]) -> None:
    k.room()
    word = k.text("TXT · Palabra que se rompe", p["text"], (1000, 260), 300, k.b["accent"], (W / 2, _behind_y(k)))
    _slam(k, word, p["on"])
    y = _behind_y(k)
    dx, dy = p.get("breakOnWay") or (0.0, 0.0)  # the hand hits from where it comes
    k.effect(word, "Shatter", 1, shape__repetitions=26, shape__extrusionDepth=0.0, force1__force1Position=[W / 2 - dx * 320, y - dy * 160], force1__force1Depth=0.15, force1__force1Strength=4.0,
             force1__force1Radius=0.0, physics__rotationSpeed=0.6, physics__randomness=0.5, physics__gravity=4.0)
    k.set(word, "effects/#1/view", 0)
    k.keys(word, "effects/#1/force1/force1Radius", [(p["breakOn"] - 1 / FPS, 0.0), (p["breakOn"] + 0.15, 0.9)], ease=0)
    k.person()


def paper(k: Kit, p: Dict[str, Any]) -> None:
    k.solid("BG · Papel", "#EFE9DC")
    for i in range(24):
        k.shape(f"SHP · Renglón {i + 1}", "rect", (W, 3), "#C9D3DE", (W / 2, 120 + i * 76))
    k.shape("SHP · Margen", "rect", (4, H), "#E3A6A0", (120, H / 2))
    drop = max(0.0, 560 - k.top)
    person = k.person("VID · Persona de papel")
    k.effect(person, "Posterize Time", 1, frameRate=12)
    k.outline(person, 22)
    steps = range(0, int(k.d * FPS), 5)
    for prop, value in (("position", lambda i: [W / 2 + (0, 5, -4, 3)[i % 4], H / 2 + drop + (0, -4, 3, 5)[i % 4]]), ("rotation", lambda i: (0, 0.7, -0.6, 0.3)[i % 4])):
        frames: List[Tuple[float, Any]] = []
        for i, f in enumerate(steps):  # stop motion: each pose is held, then jumps
            frames += [(f / FPS, value(i)), ((f + 4) / FPS, value(i))]
        k.keys(person, f"transform/{prop}", frames, ease=0)
    text = " ".join(str(p["text"]).upper().split())
    columns, column = [], 0.0  # a space is half a letter wide
    for char in text:
        columns.append(column)
        column += 0.5 if char == " " else 1
    letters = [(char, at) for char, at in zip(text, columns) if char != " "]
    slot = min(190.0, 960 / column)
    looks = ((INK, "#FFFFFF"), (k.b["accent"], INK), ("#FFFFFF", INK), ("#E0342B", "#FFFFFF"))
    for i, (char, where) in enumerate(letters):
        at = p["on"] + i * 3 / FPS
        x, y = W / 2 + (where - (column - 1) / 2) * slot, 385 + (-14, 12, -4, 16)[i % 4]
        plate, ink = looks[i % 4]
        scrap = k.shape(f"SHP · Recorte {i + 1}", "rect", (slot * 0.94, slot * 1.2), plate, (x, y))
        glyph = k.text(f"TXT · Letra {i + 1}", char, (slot * 0.9, slot * 1.15), slot * 0.95, ink, (x, y))
        k.carry(scrap, glyph)
        k.set(scrap, "transform/rotation", (-6, 4, -3, 7)[i % 4])
        k.keys(scrap, "transform/scale", [(at, [150, 150]), (at + 2 / FPS, [100, 100])], ease=0)
        k.show(scrap, at)
        k.show(glyph, at)


def _rgb(color: str) -> List[float]:
    return [*(int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)), 1.0]


def _dark(color: str) -> bool:
    r, g, b, _ = _rgb(color)
    return 0.3 * r + 0.59 * g + 0.11 * b < 0.5


BUILDERS: Dict[str, Callable[[Kit, Dict[str, Any]], None]] = {
    "word_behind": word_behind, "orbit": orbit, "freeze": freeze, "panel": panel, "shoulder": shoulder, "backdrop": backdrop,
    "shape_match": shape_match, "marker": marker, "overload": overload, "shatter": shatter, "paper": paper,
}


def build(ec: CraftClient, name: str, p: Dict[str, Any], media: Dict[str, Any], brand: Dict[str, str], chin: Optional[float], find: Callable[[str], Path]) -> None:
    """Create the composition in the open EffectCraft process from resolved params."""
    errors = validate({key: v for key, v in p.items() if key != "duration"})
    if errors:
        raise ValueError("; ".join(errors))
    top = head_top(media["person"])
    ec.tool("open_project", {"new": True})
    ec.run("comp.new", name=name, width=W, height=H, frameRate=FPS, duration=_snap(p["duration"]))
    BUILDERS[p["technique"]](Kit(ec, p["duration"], media, brand, top, chin or top + 520, find), p)
