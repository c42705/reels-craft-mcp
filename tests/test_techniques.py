"""Every creative technique: valid sample, known sounds, resolvable moments. Nothing is rendered here."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reels_craft_mcp import sfx_library, techniques  # noqa: E402
from reels_craft_mcp.graphic_templates import build_elements  # noqa: E402

HAND = [{"start": t - 0.2, "peak": t, "end": t + 0.1, "from": [0.3, 0.8], "to": [0.6, 0.6], "size": 0.4, "speed": 2.0, "path": [[t - 0.2, 0.3, 0.8], [t, 0.6, 0.6]]} for t in (1.0, 2.5, 4.0)]


def words_of(sample):
    """Words that a sample waits for, one every 1.5 s."""
    found = []

    def walk(v):
        if isinstance(v, dict):
            if isinstance(v.get("word"), str):
                found.append(v["word"])
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(sample)
    return [{"word": w, "start": 1.0 + 1.5 * i, "end": 1.3 + 1.5 * i} for i, w in enumerate(found)]


class Techniques(unittest.TestCase):
    def test_rules_between_moments_work_with_words(self):
        words = [{"word": "hire", "start": 10.0, "end": 10.4}, {"word": "judgment", "start": 11.0, "end": 11.6}]
        good = {"technique": "particles", "text": "A", "on": {"word": "hire"}, "outOn": {"word": "judgment"}}
        self.assertEqual(techniques.validate(good), [])
        techniques.resolve(good, words, 9.5, 13.0)
        with self.assertRaisesRegex(ValueError, "posterior"):
            techniques.resolve({**good, "on": good["outOn"], "outOn": good["on"]}, words, 9.5, 13.0)

    def test_samples(self):
        for name, mod in techniques.catalog().items():
            with self.subTest(name):
                self.assertTrue(mod.ABOUT and mod.WHEN)
                p = {"technique": name, **mod.SAMPLE}
                self.assertEqual(techniques.validate(p), [])
                self.assertEqual(build_elements("creative", p, 6.0), [])
                ready = techniques.resolve(p, words_of(mod.SAMPLE), 0, 6.0, HAND)
                self.assertEqual(techniques.validate(ready), [])
                cues = techniques.cues({k: v for k, v in ready.items()})
                self.assertTrue(all(sound in sfx_library.MOMENTS or sound in sfx_library.sounds() for _, sound in cues), cues)
                self.assertTrue(all(0 <= t <= 6.5 for t, _ in cues), cues)
                self.assertTrue(techniques.moments(ready))

    def test_errors_are_explained(self):
        self.assertIn("technique", techniques.validate({"technique": "nada"})[0])
        self.assertIn("items", techniques.validate({"technique": "chart", "kind": "line", "items": []})[0])
        self.assertIn("desconocidos", techniques.validate({"technique": "chart", "kind": "line", "items": [{"label": "a", "value": 1}, {"label": "b", "value": 2}], "x": 1})[0])
        self.assertIn("speaker", techniques.validate({"technique": "chart", "speaker": "up", **techniques.catalog()["chart"].SAMPLE})[0])

    def test_a_hand_object_needs_a_real_gesture(self):
        p = {"technique": "hand_object", "objects": [{"text": "Tool", "as": "card", "action": "throw", "on": {"word": "buy"}}]}
        self.assertIn("gesture", techniques.validate(p)[0])
        p["objects"][0]["on"]["gesture"] = True
        with self.assertRaisesRegex(ValueError, "gesto"):
            techniques.resolve(p, [{"word": "buy", "start": 1.0, "end": 1.2}], 0, 5.0, [])
        ready = techniques.resolve(p, [{"word": "buy", "start": 1.0, "end": 1.2}], 0, 5.0, HAND)
        self.assertEqual(len(ready["objects"][0]["onHand"]), 2)


if __name__ == "__main__":
    unittest.main()
