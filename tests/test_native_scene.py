"""Native 3D scenes: description, word anchors and the face check. No rendering here."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reels_craft_mcp import native_scene as ns
from reels_craft_mcp.graphic_templates import build_elements
from reels_craft_mcp.reel_qa import _face_clear

WORDS = [{"word": "Only", "start": 9.0, "end": 9.2}, {"word": "five", "start": 10.5, "end": 10.8}, {"word": "users.", "start": 11.0, "end": 11.4}]


def scene(**extra):
    child = {"name": "Cabeza", "kind": "sphere", "radius": 40, **extra}
    return {"objects": [{"name": "Peón", "kind": "group", "children": [child]}]}


class FakeClient:
    def __init__(self):
        self.calls, self.next = [], 0

    def run(self, command, **params):
        self.calls.append((command, params))
        self.next += 1
        return {"layer": self.next}

    def tool(self, name, args=None, **_):
        self.calls.append((name, args))


class NativeSceneTests(unittest.TestCase):
    def test_anchors_are_relative_to_the_graphic(self):
        src = scene(keys={"scale": [[{"word": "users", "offset": 0.1}, [100] * 3], [{"word": "five"}, [0] * 3], ["end", [100] * 3]]})
        out = ns.resolve(src, WORDS, 10.0, 13.0)
        frames = out["objects"][0]["children"][0]["keys"]["scale"]
        self.assertEqual([round(t, 2) for t, _ in frames], [0.5, 1.1, 3.0])
        self.assertEqual(ns.moments(out), [0.5])
        self.assertIn("word", src["objects"][0]["children"][0]["keys"]["scale"][0][0])

    def test_unknown_word_is_reported(self):
        with self.assertRaises(ValueError):
            ns.resolve(scene(keys={"scale": [[{"word": "zebra"}, 1]]}), WORDS, 10.0, 13.0)

    def test_validation(self):
        self.assertEqual(ns.validate(scene()), [])
        for bad in (scene(kind="dragon"), scene(name="Peón"), scene(keys={"colour": [[0, 1]]}), scene(keys={"scale": [0]}), {"objects": []}, {"objects": ["x"]}):
            self.assertTrue(ns.validate(bad), bad)
        with self.assertRaises(ValueError):
            build_elements("scene", {"objects": []}, 4.0, footage=True)
        self.assertEqual(build_elements("scene", scene(), 4.0, footage=True), [])

    def test_every_object_is_a_named_layer_with_its_parent(self):
        ec = FakeClient()
        made = ns.build(ec, "x", {**scene(keys={"rotationY": [[0, 0], [1, 90]]}), "duration": 2.0})
        self.assertLessEqual({"Peón", "Cabeza", "Cámara"}, set(made))
        self.assertIn(("layer.setParent", {"layers": [made["Cabeza"]], "parent": made["Peón"], "compensate": False}), ec.calls)
        self.assertEqual(sum(c[0] == "prop.addKey" for c in ec.calls), 2)

    def test_native_beats_do_not_need_the_external_renderer(self):
        from reels_craft_mcp.scene_build import preflight, scene_beats

        plan = {"beats": [{"id": "b01", "graphic": {"template": "scene", "params": scene()}}, {"id": "b02", "graphic": None}],
                "creative": {"beats": [{"beatId": "b01", "resource": "3d"}, {"beatId": "b02", "resource": "3d"}]}}
        self.assertEqual(scene_beats(plan), ["b02"])
        self.assertFalse(preflight(Path("."), {"editPlan": plan})[0]["ok"])
        plan["creative"]["beats"].pop()
        self.assertEqual(preflight(Path("."), {"editPlan": plan}), [])

    def test_captions_stay_in_one_line_over_a_scene(self):
        from reels_craft_mcp.caption_pages import paginate

        words = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.3} for i, w in enumerate("the extraordinary validation protocol works".split())]
        self.assertTrue(any("\n" in p["text"] for p in paginate(words, "energico")))
        pages = paginate(words, "energico", None, lambda _t: True)
        self.assertFalse(any("\n" in p["text"] for p in pages))
        self.assertEqual(" ".join(p["text"] for p in pages).lower().split(), [w["word"] for w in words])

    def test_face_check(self):
        g = lambda top: {"g": {"template": "scene", "sceneTop": top, "faceBottom": 850}}  # noqa: E731
        self.assertTrue(_face_clear({}, g(900))["ok"])
        self.assertFalse(_face_clear({}, g(600))["ok"])


if __name__ == "__main__":
    unittest.main()
