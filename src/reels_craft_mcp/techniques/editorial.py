"""Magazine page: a serif headline and a pull quote highlighted in accent green."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import INK, LEFT, MONO, PAPER, RIGHT, SERIF, WHITE, Board, soft

ABOUT = "página de revista con titular de serif y cita resaltada en verde"
WHEN = "presenta una idea editorial, una cita o un titular de magazine"
FIELDS = {
    "section": "text:24",
    "headline": "text:80",
    "quote?": "text:70",
    "quoteOn?": "time",
    "author?": "text:40",
    "source?": "text:40",
    "number?": "text:8",
}
SAMPLE = {
    "section": "Design",
    "headline": "The quiet power of white space",
    "quote": "Less is more when every element earns its place.",
    "quoteOn": 2.0,
    "author": "The Studio",
    "source": "Design Notes",
    "number": "07",
}


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, quote_on = k.b["accent"], p.get("quoteOn", 2.0)
    k.bg(PAPER)
    band = k.box("Banda · Sección", (540, 275), (900, 90), INK, radius=0)
    k.grow(band, 0.15, 0.45, axis="x")
    section = k.label(p["section"].upper(), (420, 275), (600, 60), 36, WHITE, align="left", style="Bold")
    k.slide(section, 0.45, dx=-30, dy=0)
    number = k.label(f"Nº {p.get('number', '01')}", (875, 275), (170, 60), 36, accent, align="right", style="Bold")
    k.pop(number, 0.55)
    k.line("Regla · Cabecera", [(LEFT, 338), (RIGHT, 338)], soft(INK, PAPER, 0.55), 3, at=0.65, dur=0.4)
    headline = k.label(p["headline"], (540, 565), (900, 420), 124, INK, font=SERIF, style="Black", lines=4)
    k.slide(headline, 0.6, dy=55)
    k.line("Regla · Cita", [(LEFT, 795), (RIGHT, 795)], soft(INK, PAPER, 0.55), 3, at=1.1, dur=0.4)
    if p.get("quote"):
        quote = k.label(p["quote"], (540, 935), (840, 240), 62, INK, font=SERIF, style="Italic", lines=3)
        wrapped = k.ec.tool("get_property", {"layer": quote, "path": "text/sourceText"})
        text = wrapped.get("value", wrapped) if isinstance(wrapped, dict) else str(wrapped)
        lines = text.split("\n")
        rows = len(lines)
        fs = min(62.0, 240.0 / (rows * 1.18))
        lead = fs * 1.16
        max_len = max(len(ln) for ln in lines) or 1
        step = 1.2 / rows
        for r, ln in enumerate(lines):
            bw = min(860, max(240, 820 * (len(ln) / max_len) * 0.92 + 40))
            ry = 935 + (r - (rows - 1) / 2) * lead
            hl = k.box(f"Resaltado · Cita {r + 1}", (540, ry), (bw, fs * 0.95), accent, radius=8)
            k.grow(hl, quote_on + r * step, step * 0.85, axis="x")
        k.front(quote)
        k.slide(quote, max(0.0, quote_on - 0.25), dy=35)
    if p.get("author"):
        author = k.label(f"— {p['author']}", (540, 1108), (840, 54), 38, soft(INK, PAPER, 0.25), font=SERIF, style="Italic", align="right")
        k.slide(author, quote_on + 1.4, dy=25)
    k.line("Regla · Pie", [(LEFT, 1155), (RIGHT, 1155)], soft(INK, PAPER, 0.55), 3, at=quote_on + 1.5, dur=0.4)
    if p.get("source"):
        source = k.label(p["source"], (540, 1200), (840, 46), 34, soft(INK, PAPER, 0.35), font=MONO, align="left")
        k.slide(source, quote_on + 1.6, dy=20)


def cues(p: Dict[str, Any]) -> List[Any]:
    on = p.get("quoteOn", 2.0)
    return [(0.2, "entrada"), (0.6, "papel"), (on, "brillo"), (on + 1.4, "tarjeta")]
