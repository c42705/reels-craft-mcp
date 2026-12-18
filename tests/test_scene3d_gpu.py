"""The graphics card is only used when it draws the same picture as software."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reels_craft_mcp import scene3d as s3


class GpuProbeTests(unittest.TestCase):
    def probe(self, vulkan) -> bool:
        def run(job, work, on_segment):
            if job["gl"] == "vulkan" and vulkan == "crash":
                raise s3.SceneError(["sin Vulkan"])
            for seg in job["segments"]:
                img = Image.new("RGB", (100, 100), "white")
                if job["gl"] == "software" or vulkan == "same":
                    ImageDraw.Draw(img).rectangle((10, 10, 40, 40), fill="black")
                (Path(job["out"]) / seg["key"]).mkdir(parents=True)
                img.save(Path(job["out"]) / seg["key"] / "single_00000.png")

        segments = [{"from": i * 10, "to": i * 10 + 10} for i in range(5)]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "_run", run), mock.patch.object(s3, "_job", lambda r, root, out, sc, ps, segs, w, gl: {"gl": gl, "out": out, "segments": segs}), mock.patch.object(s3, "segment_spec", lambda *a: {}):
            return s3._gpu_matches({"fps": 30}, Path(tmp), Path(tmp), 1.0, ["single"], segments)

    def test_same_picture_uses_the_card(self) -> None:
        self.assertTrue(self.probe("same"))

    def test_missing_object_falls_back(self) -> None:
        self.assertFalse(self.probe("missing"))

    def test_card_that_cannot_start_falls_back(self) -> None:
        self.assertFalse(self.probe("crash"))


if __name__ == "__main__":
    unittest.main()
