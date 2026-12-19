"""Declarative motion-graphic templates rendered by EffectCraft.

A template turns editorial params into a list of `Element`s (text or shape
layers) laid out inside the `universal` safe zones. `graphics.py` writes those
elements as real, editable EffectCraft layers with keyframes.
"""

from __future__ import annotations

import functools
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from reels_craft_mcp import native_scene, presenter_fx, techniques

BRANDS: Dict[str, Dict[str, str]] = {
    "stargety": {"font": "Inter", "background": "#0B1120", "text": "#FFFFFF", "accent": "#B2DD4C", "muted": "#1E2A44"},
}
CENTER_X = 540  # frame centre, aligned with the captions
MAX_WIDTH = 800  # keeps both sides inside the safe area (140..940)

BBox = Tuple[float, float, float, float]


@dataclass
class Element:
    """One editable layer plus the moment it enters."""

    name: str
    kind: str  # "text" | "rounded" | "ellipse" | "rect"
    center: Tuple[float, float]
    size: Tuple[float, float]
    fill: str
    at: float = 0.0
    text: str = ""
    font_size: float = 0.0
    style: str = "Bold"
    leading: float = 0.0
    expression: str = ""
    motion: str = "rise"  # "rise" | "pop" | "grow_x" | "none"
    backdrop: bool = False  # full-frame background, ignored by layout checks
    justify: str = "center"
    stroke: str = ""  # outline colour for text placed straight on footage
    opacity: float = 100.0  # resting opacity (a translucent backdrop lets the speaker show through)

    @property
    def bbox(self) -> BBox:
        """Resting bounding box in comp pixels."""
        (cx, cy), (w, h) = self.center, self.size
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


@functools.lru_cache(maxsize=64)
def _font_file(family: str, style: str) -> Optional[str]:
    fc = shutil.which("fc-list")  # exact lookup: fc-match may silently return another family
    if not fc:
        return None
    proc = subprocess.run([fc, f"{family}:style={style}", "-f", "%{file}\n"], capture_output=True, text=True, timeout=10)
    files = sorted(f for f in proc.stdout.splitlines() if f.lower().endswith((".ttf", ".otf")))
    return files[0] if files else None


def text_width(text: str, size: float, family: str = "Inter", style: str = "Bold") -> float:
    """Measure one line of text; falls back to an average-width estimate."""
    path = _font_file(family, style)
    if path:
        try:
            from PIL import ImageFont

            return float(ImageFont.truetype(path, 200).getlength(text)) * size / 200.0
        except (ImportError, OSError):
            pass
    return len(text) * size * 0.62


def _wrap(words: List[str], max_width: float, size: float, family: str, style: str) -> List[str]:
    lines: List[str] = []
    for word in words:
        trial = f"{lines[-1]} {word}" if lines else word
        if lines and text_width(trial, size, family, style) <= max_width:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines


def fit_text(
    text: str, max_width: float, max_height: float, size: float, *,
    family: str = "Inter", style: str = "Bold", min_size: float = 40.0, max_lines: int = 3,
) -> Tuple[str, float, float, float]:
    """Wrap and shrink text to a box. Returns (wrapped, size, width, height)."""
    words = str(text).split()
    if not words:
        raise ValueError("El texto de un gráfico no puede estar vacío")
    while size >= min_size:
        lines = _wrap(words, max_width, size, family, style)
        if len(lines) > 1:  # balance: narrowest wrap with the same line count, so no word is left alone
            for pct in range(55, 100, 5):
                tighter = _wrap(words, max_width * pct / 100, size, family, style)
                if len(tighter) == len(lines):
                    lines = tighter
                    break
        width = max(text_width(line, size, family, style) for line in lines)
        height = len(lines) * size * 1.12
        if width <= max_width and height <= max_height and len(lines) <= max_lines:
            return "\n".join(lines), size, width, height
        size -= 2
    raise ValueError(f"El texto no cabe en el gráfico, acórtalo: {text[:60]!r}")


def _text(
    name: str, text: str, center: Tuple[float, float], box: Tuple[float, float], size: float, fill: str, *,
    at: float, font: str, style: str = "Bold", max_lines: int = 3, motion: str = "rise", min_size: float = 40.0,
    stroke: str = "", justify: str = "center",
) -> Element:
    wrapped, fs, w, h = fit_text(text, box[0], box[1], size, family=font, style=style, max_lines=max_lines, min_size=min_size)
    return Element(name, "text", center, (w, h), fill, at, wrapped, fs, style, round(fs * 1.12, 1), motion=motion, stroke=stroke, justify=justify)


def _str(params: Dict[str, Any], key: str) -> str:
    value = str(params.get(key) or "").strip()
    if not value:
        raise ValueError(f"Falta el parámetro «{key}» del gráfico")
    return value


def _items(params: Dict[str, Any], key: str, low: int, high: int) -> List[str]:
    raw = params.get(key)
    items = [str(x).strip() for x in raw if str(x).strip()] if isinstance(raw, (list, tuple)) else []
    if not low <= len(items) <= high:
        raise ValueError(f"«{key}» necesita entre {low} y {high} elementos")
    return items


def _reveals(params: Dict[str, Any], count: int, duration: float, first: float) -> List[float]:
    """Per-item entry times: explicit `revealAt` (seconds in the graphic) or evenly spread."""
    given = params.get("revealAt")
    if isinstance(given, (list, tuple)) and len(given) == count:
        times = [float(t) for t in given]
        if times != sorted(times) or times[0] < 0 or times[-1] > duration - 0.5:
            raise ValueError("«revealAt» debe estar ordenado y terminar 0,5 s antes del final")
        return times
    span = max(0.0, duration * 0.6 - first)
    return [round(first + span * i / count, 3) for i in range(count)]


def title(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Hook headline with an accent bar and optional subtitle."""
    has_sub = bool(str(p.get("subtitle") or "").strip())
    out = [
        _text("TXT · Título", _str(p, "title"), (CENTER_X, 400), (MAX_WIDTH, 290), 118, b["text"], at=0.0, font=b["font"], style="Black", stroke=b["background"]),
        Element("SHP · Acento", "rounded", (CENTER_X, 572), (220, 14), b["accent"], 0.15, motion="grow_x"),
    ]
    if has_sub:
        out.append(_text("TXT · Subtítulo", p["subtitle"], (CENTER_X, 632), (MAX_WIDTH, 84), 58, b["accent"], at=0.25, font=b["font"], max_lines=1, stroke=b["background"]))
    return out


def _heading(p: Dict[str, Any], b: Dict[str, str], y: float) -> Element:
    return _text("TXT · Encabezado", _str(p, "title"), (CENTER_X, y), (MAX_WIDTH, 170), 84, b["text"], at=0.0, font=b["font"], style="Black", max_lines=2, stroke=b["background"])


def bullet_list(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Heading plus 2-4 numbered cards revealed progressively."""
    items = _items(p, "items", 2, 4)
    out = [_heading(p, b, 560)]
    left, text_left, text_width_max = CENTER_X - MAX_WIDTH / 2, CENTER_X - MAX_WIDTH / 2 + 125, MAX_WIDTH - 160
    for i, (item, at) in enumerate(zip(items, _reveals(p, len(items), duration, 0.4))):
        y = 755 + i * 128
        label = _text(f"TXT · Punto {i + 1}", item, (0, y), (text_width_max, 100), 50, b["text"], at=at, font=b["font"], max_lines=2, min_size=36, justify="left")
        label.center = (text_left + label.size[0] / 2, y)
        out += [
            Element(f"SHP · Tarjeta {i + 1}", "rounded", (CENTER_X, y), (MAX_WIDTH, 112), b["muted"], at),
            Element(f"SHP · Punto {i + 1}", "ellipse", (left + 66, y), (68, 68), b["accent"], at),
            _text(f"TXT · Número {i + 1}", str(i + 1), (left + 66, y), (60, 60), 40, b["background"], at=at, font=b["font"], style="Black", max_lines=1),
            label,
        ]
    return out


def counter(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Big number that counts up, with a label."""
    try:
        value, start = float(p["value"]), float(p.get("from") or 0)
    except (KeyError, TypeError, ValueError):
        raise ValueError("«value» debe ser un número") from None
    decimals = max(0, min(2, int(p.get("decimals") or 0)))
    prefix, suffix = str(p.get("prefix") or ""), str(p.get("suffix") or "")
    final = f"{prefix}{value:.{decimals}f}{suffix}"
    number = _text("TXT · Cifra", final.replace(" ", " "), (CENTER_X, 860), (720, 230), 210, b["accent"], at=0.0, font=b["font"], style="Black", max_lines=1)
    end = min(1.4, max(0.5, duration * 0.5))
    quoted = [s.replace("\\", "\\\\").replace('"', '\\"') for s in (prefix, suffix)]
    number.expression = f'"{quoted[0]}"+ease(time,0.15,{end:.2f},{start:g},{value:g}).toFixed({decimals})+"{quoted[1]}"'
    return [
        Element("SHP · Tarjeta", "rounded", (CENTER_X, 940), (MAX_WIDTH, 460), b["muted"], 0.0),
        number,
        _text("TXT · Etiqueta", _str(p, "label"), (CENTER_X, 1065), (720, 130), 54, b["text"], at=0.0, font=b["font"], max_lines=2),
    ]


def comparison(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Two stacked cards: before/after or A/B."""
    out: List[Element] = []
    second = _reveals(p, 1, duration, duration * 0.4)[0]
    if p.get("arrange") == "row":  # side by side: short enough to sit under the speaker's chin
        card_w = (MAX_WIDTH - 24) / 2
        for tag, k1, k2, x, card, ink, at in (("A", "leftTitle", "leftText", CENTER_X - card_w / 2 - 12, b["muted"], b["text"], 0.0), ("B", "rightTitle", "rightText", CENTER_X + card_w / 2 + 12, b["accent"], b["background"], second)):
            out += [
                Element(f"SHP · Tarjeta {tag}", "rounded", (x, 1000), (card_w, 250), card, at, motion="pop"),
                _text(f"TXT · Título {tag}", _str(p, k1), (x, 935), (card_w - 40, 70), 56, ink, at=at, font=b["font"], style="Black", max_lines=1, min_size=36),
                _text(f"TXT · Detalle {tag}", _str(p, k2), (x, 1030), (card_w - 40, 130), 42, ink, at=at, font=b["font"], max_lines=3, min_size=34),
            ]
        return out
    rows = (("A", "leftTitle", "leftText", 800, b["muted"], b["text"], b["text"], 0.0), ("B", "rightTitle", "rightText", 1065, b["accent"], b["background"], b["background"], second))
    for tag, k1, k2, y, card, c1, c2, at in rows:
        out += [
            Element(f"SHP · Tarjeta {tag}", "rounded", (CENTER_X, y), (MAX_WIDTH, 235), card, at),
            _text(f"TXT · Título {tag}", _str(p, k1), (CENTER_X, y - 58), (730, 80), 62, c1, at=at, font=b["font"], style="Black", max_lines=1),
            _text(f"TXT · Detalle {tag}", _str(p, k2), (CENTER_X, y + 42), (730, 110), 46, c2, at=at, font=b["font"], max_lines=2, min_size=34),
        ]
    return out


def steps(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Heading plus a vertical process diagram with connectors."""
    items = _items(p, "steps", 2, 4)
    out: List[Element] = [_heading(p, b, 560)]
    gap = {2: 190, 3: 160, 4: 130}[len(items)]
    for i, (item, at) in enumerate(zip(items, _reveals(p, len(items), duration, 0.4))):
        y = 755 + i * gap
        if i:
            out.append(Element(f"SHP · Conector {i}", "rounded", (CENTER_X, y - gap / 2), (12, gap - 96), b["accent"], at))
        out += [
            Element(f"SHP · Paso {i + 1}", "rounded", (CENTER_X, y), (MAX_WIDTH, 104), b["muted"], at),
            _text(f"TXT · Paso {i + 1}", item, (CENTER_X, y), (MAX_WIDTH - 70, 84), 54, b["text"], at=at, font=b["font"], max_lines=1, min_size=36),
        ]
    return out


def callout(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Highlighted label; with `target`, a pointer to that point of the footage."""
    label = _text("TXT · Etiqueta", _str(p, "text"), (CENTER_X, 760), (720, 170), 72, b["background"], at=0.0, font=b["font"], style="Black", max_lines=2)
    height = label.size[1] + 60
    out = [Element("SHP · Etiqueta", "rounded", (CENTER_X, 760), (label.size[0] + 80, height), b["accent"], 0.0), label]
    target = p.get("target")
    if target is None:
        return out
    try:
        tx, ty = float(target[0]), float(target[1])
    except (TypeError, ValueError, IndexError, KeyError):
        raise ValueError("«target» debe ser [x, y]") from None
    if not (110 <= tx <= 910 and 980 <= ty <= 1190):
        raise ValueError("«target» debe quedar en x 110-910, y 980-1190")
    top = 760 + height / 2 + 12
    return out + [
        Element("SHP · Línea", "rounded", (tx, (top + ty) / 2), (10, ty - top), b["accent"], 0.2),
        Element("SHP · Objetivo", "ellipse", (tx, ty), (54, 54), b["accent"], 0.2, motion="pop"),
    ]


def text_behind(p: Dict[str, Any], b: Dict[str, str], duration: float) -> List[Element]:
    """Headline placed behind the person cutout (added on top by graphics.py)."""
    # Centred on the top of the head: hair covers part of the letters, the face covers none.
    y = min(600.0, max(310.0, float(p.get("headTop") or 0.2) * 1920))
    return [_text("TXT · Detrás", _str(p, "text"), (CENTER_X, y), (MAX_WIDTH, 300), 190, b["accent"], at=0.0, font=b["font"], style="Black", max_lines=2)]


def scene(p: Dict[str, Any], b: Dict[str, str], d: float) -> List[Element]:
    """Native 3D scene: validated here, built layer by layer by native_scene.py."""
    errors = native_scene.validate(p)
    if errors:
        raise ValueError("Escena no válida: " + "; ".join(errors))
    return []


def presenter(p: Dict[str, Any], b: Dict[str, str], d: float) -> List[Element]:
    """Presenter mixed with graphics: validated here, built layer by layer by presenter_fx.py."""
    errors = presenter_fx.validate(p)
    if errors:
        raise ValueError("; ".join(errors))
    return []


def creative(p: Dict[str, Any], b: Dict[str, str], d: float) -> List[Element]:
    """One of the techniques in ``techniques/``: validated here, drawn by its own file."""
    errors = techniques.validate(p)
    if errors:
        raise ValueError("; ".join(errors))
    return []


Template = Callable[[Dict[str, Any], Dict[str, str], float], List[Element]]
TEMPLATES: Dict[str, Template] = {
    "title": title, "list": bullet_list, "counter": counter, "comparison": comparison,
    "steps": steps, "callout": callout, "text_behind": text_behind, "scene": scene, "presenter": presenter,
    "creative": creative,
}
TEMPLATE_PARAMS: Dict[str, str] = {
    "title": "title, subtitle?",
    "list": "title, items[2-4], revealOn?[palabra o frase dicha por punto] o revealAt?[s]",
    "counter": "value, label, from?, prefix?, suffix?, decimals?",
    "comparison": "leftTitle, leftText, rightTitle, rightText, revealOn?[palabra que muestra la segunda tarjeta]",
    "steps": "title, steps[2-4], revealOn?[palabra o frase dicha por paso] o revealAt?[s]",
    "callout": "text, target?[x,y] (solo si hay algo que señalar en la imagen)",
    "scene": "objects[{name, kind: cube|sphere|cylinder|cone|torus|plane|text|slab|group, color?, position?, keys?: {position|scale|rotationY|...: [[s o {word}, valor]]}, children?}], camera?, lights? (3D nativo de EffectCraft: cada objeto es una capa editable)",
    "presenter": "technique + sus campos; el motor recorta a la persona. " + "; ".join(f"{k}({', '.join([*need, *(o + '?' for o in extra)])}): {what}" for k, (need, extra, what) in presenter_fx.TECHNIQUES.items()) + ". on/markOn/breakOn/until/clearOn: segundo o {word}",
    "creative": "technique + sus campos; pantalla completa. Los campos y cuándo usar cada una: creative_techniques",
    "text_behind": "text, cutout (WebM de person_cutout_alpha), headTop (headBand.topRatio de esa tool)",
}


FULLSCREEN = {"list", "comparison", "steps"}
BACKDROP_OPACITY = 84.0  # speaker stays visible, dimmed, behind full-screen cards
LEAD_IN = 0.7  # the panel arrives this long before its first spoken item
FULL_TOP = 700.0  # full-screen cards start under the chin so the dimmed face stays readable


def _fit_band(elements: List[Element], top: float, bottom: float) -> bool:
    """Scale and centre *elements* inside [top, bottom]; False (untouched) if text would get too small."""
    y1, y2 = min(e.bbox[1] for e in elements), max(e.bbox[3] for e in elements)
    scale = min(1.0, (bottom - top) / (y2 - y1))
    if scale <= 0 or any(e.kind == "text" and e.font_size * scale < 34 for e in elements):
        return False
    shift = (top + bottom) / 2
    for e in elements:
        e.center = (CENTER_X + (e.center[0] - CENTER_X) * scale, shift + (e.center[1] - (y1 + y2) / 2) * scale)
        e.size = (e.size[0] * scale, e.size[1] * scale)
        e.font_size, e.leading = round(e.font_size * scale, 1), round(e.leading * scale, 1)
    return True
BELOW_FACE = (890.0, 1205.0)  # default free band under the face of a 9:16 talking head


def _adapt_to_footage(template: str, elements: List[Element], p: Dict[str, Any], b: Dict[str, str]) -> List[Element]:
    """Keep the speaker's face clear: tall graphics go full screen, compact ones under the chin."""
    if template in ("text_behind", "scene", "presenter", "creative") or p.get("target") is not None:
        return elements
    layout = str(p.get("layout") or ("fullscreen" if template in FULLSCREEN else "below_face"))
    if layout == "fullscreen":
        # Do not cover the speaker with a half-empty panel: everything waits until just
        # before the first item that is revealed on a spoken word.
        items = [e.at for e in elements if not e.name.startswith("TXT · Encabezado")]
        lead = max(0.0, min(items, default=0.0) - LEAD_IN)
        for e in elements:
            e.at = max(e.at, lead)
        # Under the detected chin when the cards still read well there, else the default band.
        if not (p.get("faceBottom") and _fit_band(elements, float(p["faceBottom"]), BELOW_FACE[1])):
            _fit_band(elements, FULL_TOP, BELOW_FACE[1])
        backdrop = Element("BG · Fondo", "rect", (540, 960), (1080, 1920), b["background"], lead, motion="none", backdrop=True, opacity=BACKDROP_OPACITY)
        return [backdrop, *elements]
    if layout != "below_face":
        raise ValueError("«layout» debe ser below_face o fullscreen")
    if not _fit_band(elements, float(p.get("faceBottom") or BELOW_FACE[0]), BELOW_FACE[1]):
        raise ValueError("El gráfico no cabe debajo de la cara: usa layout=fullscreen o acorta el texto")
    return elements


def build_elements(template: str, params: Dict[str, Any], duration: float, brand: str = "stargety", footage: bool = False) -> List[Element]:
    """Lay out one template, validating its params. `footage` keeps the speaker's face clear."""
    if template not in TEMPLATES:
        raise ValueError(f"Plantilla desconocida: {template!r}. Disponibles: {', '.join(TEMPLATES)}")
    if duration < 1.0:
        raise ValueError("Un gráfico necesita al menos 1 s")
    colors = BRANDS.get(brand, BRANDS["stargety"])
    params = params or {}
    if footage and template == "comparison" and params.get("faceBottom") and "arrange" not in params:
        params = {**params, "arrange": "row"}  # stacked cards would cover the face
    elements = TEMPLATES[template](params, colors, duration)
    return _adapt_to_footage(template, elements, params, colors) if footage else elements
