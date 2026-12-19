"""Presenter techniques: plan validation, word anchors and lip sync."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reels_craft_mcp import graphics, presenter_fx as fx  # noqa: E402
from reels_craft_mcp.graphic_templates import TEMPLATE_PARAMS, build_elements  # noqa: E402

WORDS = [{"word": w, "start": 10 + i * 0.8, "end": 10.5 + i * 0.8} for i, w in enumerate(["agility", "scope", "delivery", "efficiency"])]
ORBIT = {"technique": "orbit", "items": [{"text": w["word"].upper(), "on": {"word": w["word"]}} for w in WORDS[:3]]}


class PresenterFx(unittest.TestCase):
    def test_every_technique_has_a_builder_and_is_documented(self):
        self.assertEqual(set(fx.TECHNIQUES), set(fx.BUILDERS))
        for name in fx.TECHNIQUES:
            self.assertIn(name, TEMPLATE_PARAMS["presenter"])

    def test_wrong_plans_are_explained(self):
        for params, hint in (
            ({"technique": "nope"}, "technique"),
            ({"technique": "freeze", "text": "X"}, "falta on"),
            ({"technique": "freeze", "text": "X", "on": 1, "colour": "red"}, "colour"),
            ({"technique": "orbit", "items": [{"text": "A", "on": 1}]}, "de 3 a 6"),
            ({"technique": "panel", "title": "T", "items": [{"label": "A", "value": "12", "on": 0}, {"label": "B", "value": 2, "on": 1}]}, "número"),
            ({"technique": "backdrop", "scenes": [{"on": 1}]}, "image o color"),
        ):
            with self.assertRaisesRegex(ValueError, hint):
                build_elements("presenter", params, 3.0)
        self.assertEqual(build_elements("presenter", ORBIT, 3.0), [])

    def test_hits_land_just_before_the_word(self):
        out = fx.resolve(ORBIT, WORDS, 9.5, 13.5)
        self.assertAlmostEqual(out["items"][1]["on"], 1.3 - fx.LEAD, delta=0.02)
        self.assertEqual(len(fx.moments(out)), 3)
        self.assertEqual(ORBIT["items"][0]["on"], {"word": "agility"})  # the plan is not touched

    def test_moments_out_of_order_or_too_late_are_refused(self):
        with self.assertRaisesRegex(ValueError, "orden"):
            fx.resolve({"technique": "orbit", "items": ORBIT["items"][::-1]}, WORDS, 9.5, 13.5)
        with self.assertRaisesRegex(ValueError, "después"):
            fx.resolve({"technique": "shatter", "text": "X", "on": 2, "breakOn": 1}, [], 0, 4)
        with self.assertRaisesRegex(ValueError, "termina"):
            fx.resolve({"technique": "freeze", "text": "X", "on": 3.9}, [], 0, 4)
        with self.assertRaisesRegex(ValueError, "no aparece"):
            fx.resolve({"technique": "freeze", "text": "X", "on": {"word": "banana"}}, WORDS, 9.5, 13.5)

    def test_orbit_cards_do_not_overlap(self):
        self.assertGreaterEqual(fx.orbit_speed([0.4, 1.7, 2.9, 3.6]), 60)
        with self.assertRaisesRegex(ValueError, "seguidas"):
            fx.orbit_speed([0.4, 0.5, 0.6])

    def test_moving_or_recutting_the_stretch_rebuilds_it(self):
        spec = {"template": "presenter", "params": ORBIT}
        manifest = {"editPlan": {"beats": [{"id": "b01", "start": 9.5, "end": 13.5, "intent": "point", "graphic": spec}]},
                    "graphics": {"b01_presenter": {"planParams": ORBIT, "timelineRange": [9.5, 13.5], "footageKey": "a"}}}
        with mock.patch.object(fx, "footage_key", return_value="a"):
            self.assertEqual(graphics.sync_graphics(manifest, Path(".")), [])
        with mock.patch.object(fx, "footage_key", return_value="b"):
            self.assertEqual(graphics.sync_graphics(manifest, Path(".")), ["b01"])


if __name__ == "__main__":
    unittest.main()
