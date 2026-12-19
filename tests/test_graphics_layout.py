"""Every template must fit the safe zones for short, long and multi-item content."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import graphics
from reels_craft_mcp.graphic_templates import BELOW_FACE, TEMPLATES, _font_file, build_elements
from reels_craft_mcp.qa_checks import check_safe_zones
from reels_craft_mcp.safe_zones import zone

CASES = {
    "title": [{"title": "IA"}, {"title": "Tres errores que arruinan tus resultados", "subtitle": "y cómo evitarlos"}],
    "list": [{"title": "Errores", "items": ["Uno", "Dos"]}, {"title": "Un encabezado bastante largo aquí", "items": ["Guardar todo lo que funciona bien"] * 4}],
    "counter": [{"value": 87, "suffix": "%", "label": "de ahorro"}, {"value": 1250000, "prefix": "$", "label": "ingresos recuperados en un año"}],
    "comparison": [{"leftTitle": "Antes", "leftText": "3 semanas", "rightTitle": "Después", "rightText": "Escribe un correo breve para un cliente"}],
    "steps": [{"title": "Pasos", "steps": ["A", "B"]}, {"title": "Pasos", "steps": ["Revisa antes de usar"] * 4}],
    "callout": [{"text": "Guarda este video"}, {"text": "Mira este detalle importante", "target": [300, 1100]}],
    "text_behind": [{"text": "AI CASE STUDY", "headTop": 0.2}],
}


class TestGraphicsLayout(unittest.TestCase):
    def test_every_template_respects_safe_zones_and_captions(self) -> None:
        self.assertEqual(set(CASES), set(TEMPLATES) - {"scene", "presenter", "creative"})
        captions_top = zone("captions")[1]
        for name, cases in CASES.items():
            for params in cases:
                elements = build_elements(name, params, 4.0)
                result = check_safe_zones([{"id": e.name, "bbox": e.bbox} for e in elements])
                self.assertTrue(result["ok"], f"{name}: {result['detail']}")
                self.assertLessEqual(max(e.bbox[3] for e in elements), captions_top, name)

    def test_graphics_over_footage_never_cover_the_face(self) -> None:
        for name, cases in CASES.items():
            for params in cases:
                if name == "text_behind" or "target" in params:
                    continue
                elements = build_elements(name, params, 4.0, footage=True)
                if not elements[0].backdrop:
                    self.assertGreaterEqual(min(e.bbox[1] for e in elements), BELOW_FACE[0] - 1, name)
                self.assertLessEqual(max(e.bbox[3] for e in elements if not e.backdrop), zone("captions")[1], name)

    def test_font_lookup_never_returns_another_family(self) -> None:
        self.assertIsNone(_font_file("Familia Que No Existe", "Bold"))
        found = _font_file("Inter", "Bold")
        self.assertTrue(found is None or "inter" in found.lower())

    def test_bad_params_are_rejected(self) -> None:
        for name, params in (("list", {"title": "x", "items": ["solo uno"]}), ("counter", {"value": "muchos", "label": "x"}), ("callout", {"text": "x", "target": [5000, 1]}), ("title", {}), ("nope", {})):
            with self.assertRaises(ValueError):
                build_elements(name, params, 4.0)

    def test_reveals_follow_the_spoken_words(self) -> None:
        words = [{"word": w, "start": 10 + i, "end": 10.8 + i} for i, w in enumerate(["Pedir,", "y", "no", "guardar"])]
        params = graphics.resolve_reveals({"revealOn": ["pedir", "no guardar"]}, words, 10.0, 15.0)
        self.assertEqual(params["revealAt"], [0.0, 1.9])
        with self.assertRaises(ValueError):
            graphics.resolve_reveals({"revealOn": ["ausente"]}, words, 10.0, 15.0)

    def test_graphics_follow_plan_changes(self) -> None:
        beats = [{"id": "b01", "start": 0.0, "end": 4.0, "graphic": {"template": "title", "params": {"title": "x"}}}, {"id": "b02", "start": 4.0, "end": 8.0, "graphic": {"template": "callout", "params": {"text": "y"}}}]
        built = {g: {"timelineRange": [a, a + 4.0], "planParams": p} for g, a, p in (("b01_title", 0.0, {"title": "x"}), ("b02_callout", 3.0, {"text": "y"}), ("b02_list", 3.0, {}))}
        manifest = {"editPlan": {"beats": beats}, "graphics": built}
        self.assertEqual(graphics.sync_graphics(manifest), [])
        self.assertEqual(manifest["graphics"]["b02_callout"]["timelineRange"], [4.0, 8.0])
        self.assertEqual(list(manifest["retiredGraphics"]), ["b02_list"])
        beats[1]["end"] = 9.0
        beats[0]["graphic"]["params"] = {"title": "z"}
        self.assertEqual(graphics.sync_graphics(manifest), ["b01", "b02"])


if __name__ == "__main__":
    unittest.main()
