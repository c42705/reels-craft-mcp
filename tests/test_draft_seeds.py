"""The draft keeps each graphic it composes, so the build opens it instead of composing it again."""

import json
import tempfile
import unittest
from pathlib import Path

from reels_craft_mcp import graphics


class Craft:
    def __init__(self):
        self.calls = []

    def tool(self, name, args=None, **_):
        self.calls.append((name, args))
        if name == "save_project":
            Path(args["path"]).write_text("{}", encoding="utf-8")
        return {}


def manifest():
    beat = {"id": "b01", "intent": "hook", "start": 0.0, "end": 2.0, "graphic": {"template": "title", "params": {"text": "Hola"}}}
    return {"mode": "text", "layout": {"review": "09_review"}, "editPlan": {"beats": [beat]}, "graphics": {}}


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.m = manifest()
        self.gid, self.want = next(iter(graphics.planned_graphics(self.m).items()))
        made = {"elements": [], "native": None, "fx": None, "board": None, "media": {}}
        self.key = graphics.seed_key(self.root, self.m, self.gid, self.want, {"text": "Hola"}, [], None, "stargety")
        graphics.save_seed(Craft(), self.root, self.m, self.gid, self.key, made, self.want["spec"], {"text": "Hola"})

    def test_same_plan_opens_the_seed(self):
        craft = Craft()
        extra = graphics.take_seed(craft, self.root, self.m, self.gid, self.key)
        self.assertEqual(extra["template"], "title")
        self.assertTrue(extra["alpha"])
        self.assertEqual(craft.calls[0][0], "open_project")

    def test_any_change_misses(self):
        other = graphics.seed_key(self.root, self.m, self.gid, self.want, {"text": "Adiós"}, [], None, "stargety")
        self.assertNotEqual(other, self.key)
        self.assertIsNone(graphics.take_seed(Craft(), self.root, self.m, self.gid, other))
        words = [{"word": "hola", "start": 0.5, "end": 0.8}]
        self.assertNotEqual(graphics.seed_key(self.root, self.m, self.gid, self.want, {"text": "Hola"}, words, None, "stargety"), self.key)

    def test_saving_again_replaces_and_prune_drops_removed_graphics(self):
        folder = self.root / "09_review" / graphics.SEEDS
        made = {"elements": [], "native": None, "fx": None, "board": None, "media": {}}
        graphics.save_seed(Craft(), self.root, self.m, self.gid, "otro", made, self.want["spec"], {})
        self.assertEqual(sorted(p.name for p in folder.iterdir()), [f"{self.gid}__otro.ecproj", f"{self.gid}__otro.json"])
        (folder / "b09_list__x.json").write_text(json.dumps({}), encoding="utf-8")
        graphics.prune_seeds(self.root, self.m)
        self.assertEqual(len(list(folder.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
