"""Full-screen graphics over a talking head: chin detection, row comparison, lead-in."""

import unittest

from reels_craft_mcp.graphic_templates import BACKDROP_OPACITY, build_elements
from reels_craft_mcp.graphics import face_bottom

CMP = {"leftTitle": "Not", "leftText": "A lack of budget", "rightTitle": "It's", "rightText": "Evidence nobody reads"}


class FootageLayoutTest(unittest.TestCase):
    def test_face_bottom_from_samples(self) -> None:
        m = {"source": {"mediaInfo": {"width": 720, "height": 1280}},
             "sourceAnalysis": {"samples": [{"face": True, "yRatio": 0.3, "wRatio": 0.37}] * 5}}
        chin = face_bottom(m)
        self.assertIsNotNone(chin)
        self.assertTrue(700 < chin < 1000)
        self.assertIsNone(face_bottom({**m, "framing": "fit"}))
        self.assertIsNone(face_bottom({"source": {}, "sourceAnalysis": {}}))

    def test_comparison_goes_side_by_side_under_the_chin(self) -> None:
        els = build_elements("comparison", {**CMP, "faceBottom": 850.0}, 5.0, footage=True)
        cards = [e for e in els if e.name.startswith("SHP · Tarjeta")]
        self.assertEqual(round(cards[0].center[1]), round(cards[1].center[1]))
        self.assertGreaterEqual(min(e.bbox[1] for e in els if not e.backdrop), 849)

    def test_backdrop_is_translucent_and_waits_for_first_item(self) -> None:
        els = build_elements("list", {"title": "T", "items": ["a", "b"], "revealAt": [2.0, 3.0]}, 5.0, footage=True)
        bg = next(e for e in els if e.backdrop)
        self.assertEqual(bg.opacity, BACKDROP_OPACITY)
        self.assertAlmostEqual(bg.at, 1.3)
        self.assertTrue(all(e.at >= 1.3 for e in els))


if __name__ == "__main__":
    unittest.main()
