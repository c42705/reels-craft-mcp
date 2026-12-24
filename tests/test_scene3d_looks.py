"""New looks of the 3D scenes: post, raymarched backdrops, swarms, beams, physics and 3D type."""

import unittest

from reels_craft_mcp import scene3d

WORDS = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate("close that tab right now your stack".split())]


def spec(**extra):
    return {"stage": {"wall": False}, "objects": [], **extra}


class LooksTest(unittest.TestCase):
    def test_new_fields_are_accepted_and_anchored_to_words(self):
        s = spec(post={"bloom": {"strength": .6}, "keys": [{"at": {"word": "now"}, "saturation": .5}], "hits": [{"at": {"word": "tab"}, "glitch": 1}]},
                 sdf=[{"kind": "tiles", "at": 0, "until": {"word": "your"}}], swarms=[{"kind": "orbit", "at": {"word": "stack"}, "count": 9000}],
                 beams=[{"at": 1, "from": [0, 15, 3], "to": [0, -6, 3]}], physics={"kicks": [{"at": {"word": "stack"}}]},
                 objects=[{"type": "word3d", "params": {"text": "STACK"}, "enter": {"at": {"word": "stack"}, "move": "none"}, "physics": {"drop": 8}}])
        r = scene3d.resolve_spec(s, WORDS, 4.0)
        self.assertEqual(r["post"]["keys"][0]["at"], 2.0)
        self.assertEqual(r["sdf"][0]["until"], 2.5)
        self.assertEqual(r["swarms"][0]["at"], 3.0)

    def test_bad_values_are_explained(self):
        errors = scene3d.validate_spec(spec(sdf=[{"kind": "fractal"}], swarms=[{"kind": "orbit", "at": 0, "count": 10 ** 6}], beams=[{"from": [0, 1]}]))
        self.assertEqual(len(errors), 3)

    def test_a_physical_object_stays_in_every_later_segment(self):
        s = spec(objects=[{"id": "a", "type": "block", "enter": {"at": 0.2, "move": "none"}, "exit": {"at": 1.0, "move": "fall"}, "physics": {}},
                          {"id": "b", "type": "block", "enter": {"at": 0.2, "move": "drop"}, "exit": {"at": 1.0, "move": "fall"}}])
        late = scene3d.segment_spec(scene3d.resolve_spec(s, WORDS, 8.0), 6.0, 8.0)
        self.assertEqual([o["id"] for o in late["objects"]], ["a"])  # b left the stage; a still pushes the others in the simulation

    def test_backdrops_and_swarms_only_where_they_are_seen(self):
        s = spec(sdf=[{"kind": "grid", "at": 0, "until": 1}, {"kind": "tunnel", "at": 1, "until": 3}], swarms=[{"kind": "burst", "at": 0.1, "dur": 0.5}])
        part = scene3d.segment_spec(scene3d.resolve_spec(s, WORDS, 4.0), 2.0, 4.0)
        self.assertEqual([d["kind"] for d in part["sdf"]], ["tunnel"])
        self.assertEqual(part["swarms"], [])


if __name__ == "__main__":
    unittest.main()
