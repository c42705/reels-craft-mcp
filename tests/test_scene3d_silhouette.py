"""The presenter's outline, column by column, for the physics."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from reels_craft_mcp import scene3d


class SilhouetteTest(unittest.TestCase):
    def test_columns_follow_the_outline(self):
        root = Path(tempfile.mkdtemp())
        frames = root / "cut"
        frames.mkdir()
        for i in range(4):
            img = Image.new("RGBA", (90, 160), (0, 0, 0, 0))
            for x in range(30, 60):  # a body in the middle third, its head at a quarter of the height
                for y in range(40, 160):
                    img.putpixel((x, y), (200, 150, 120, 255))
            img.save(frames / f"{i:05d}.png")
        (frames / scene3d.CUTOUT_MARK).write_text(json.dumps({}), encoding="utf-8")
        resolved = {"presenter": {"frames": "cut", "collide": {"columns": 3, "every": 1}}, "objects": [], "duration": 4 / 30, "fps": 30}
        scene3d.attach_silhouette(resolved, root)
        tops = resolved["presenter"]["profile"]["tops"]
        self.assertEqual(len(tops), 4)
        self.assertEqual(tops[0][0], 1.0)  # empty column
        self.assertAlmostEqual(tops[0][1], 0.25, delta=0.02)

    def test_without_collide_nothing_is_added(self):
        resolved = {"presenter": {"frames": "cut"}, "objects": []}
        scene3d.attach_silhouette(resolved, Path("."))
        self.assertNotIn("profile", resolved["presenter"])


if __name__ == "__main__":
    unittest.main()
