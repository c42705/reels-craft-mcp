"""Magazine page: a serif headline and a pull quote that lights up word by word."""

from __future__ import annotations

from typing import Any, Dict, List

from reels_craft_mcp.techniques.kit import INK, LEFT, MONO, PAPER, RIGHT, SERIF, WHITE, Board, soft

ABOUT = "página de revista con titular de serif y cita que se enciende palabra a palabra"
WHEN = "presenta una idea editorial, una cita o un titular de magazine"
FIELDS = {"section": "text:24", "headline": "text:80", "quote?": "text:70", "quoteOn?": "time", "author?": "text:40", "source?": "text:40", "number?": "text:8"}
SAMPLE = {"section": "Design", "headline": "The quiet power of white space", "quote": "Less is more when every element earns its place.", "quoteOn": 2.0, "author": "The Studio", "source": "Design Notes", "number": "07"}


def build(k: Board, p: Dict[str, Any]) -> None:
    accent, quote_on = k.b["accent"], p.get("quoteOn", 2.0)
    k.bg(PAPER)
    band = k.box("Banda · Sección", (540, 275), (900, 90), INK, radius=0)
    k.grow(band, 0.2, 0.5, axis="x")
    section = k.label(p["section"].upper(), (200, 275), (500, 60), 34, WHITE, align="left", style="Bold")
    k.slide(section, 0.5, dx=-40)
    number = k.label(f"Nº {p.get('number', '01')}", (900, 275), (160, 60), 34, accent, align="right", style="Bold")
    k.pop(number, 0.6)
    k.line("Regla · Cabecera", [(LEFT, 340), (RIGHT, 340)], soft(INK, PAPER, 0.6), 2, at=0.9, dur=0.4)
    headline = k.label(p["headline"], (540, 560), (900, 380), 90, INK, font=SERIF, style="Black", lines=3)
    k.slide(headline, 0.7, dy=60)
    k.line("Regla · Cita", [(LEFT, 790), (RIGHT, 790)], soft(INK, PAPER, 0.6), 2, at=1.2, dur=0.4)
    if p.get("quote"):
        quote = k.label(p["quote"], (540, 930), (820, 240), 64, INK, font=SERIF, style="Italic", lines=3)
        k.ec.run("layer.addTextAnimator", layer=quote, properties=["fillColor"])
        k.set(quote, "text/animators/animator/properties/fillColor", accent)
        k.set(quote, "text/animators/animator/selectors/rangeSelector/advanced/basedOn", 2)
        k.set(quote, "text/animators/animator/selectors/rangeSelector/end", 0)
        k.keys(quote, "text/animators/animator/selectors/rangeSelector/end", [(quote_on, 0), (quote_on + 1.6, 100)])
        k.slide(quote, max(0.0, quote_on - 0.2), dy=40)
    if p.get("author"):
        author = k.label(f"— {p['author']}", (540, 1110), (820, 50), 34, soft(INK, PAPER, 0.3), font=SERIF, style="Italic", align="right")
        k.slide(author, quote_on + 1.8, dy=30)
    k.line("Regla · Pie", [(LEFT, 1160), (RIGHT, 1160)], soft(INK, PAPER, 0.6), 2, at=quote_on + 1.9, dur=0.4)
    if p.get("source"):
        source = k.label(p["source"], (540, 1200), (820, 40), 30, soft(INK, PAPER, 0.5), font=MONO, align="left")
        k.slide(source, quote_on + 2.0, dy=20)


def cues(p: Dict[str, Any]) -> List[Any]:
    on = p.get("quoteOn", 2.0)
    return [(0.2, "entrada"), (0.7, "papel"), (on, "brillo"), (on + 1.8, "tarjeta")]
