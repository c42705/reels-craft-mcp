"""Unit and integration tests for person_check (face detection + framing)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp.person_check import recommend_framing, segment_track

FFMPEG = shutil.which("ffmpeg")
_VENV_PYTHON = (
    Path(__file__).resolve().parent.parent / "tools" / "vision" / ".venv" / "bin" / "python"
)


class TestRecommendFraming(unittest.TestCase):
    def test_person_framing(self) -> None:
        """share >= 0.6 and medianFaceWidth >= 0.08 -> person"""
        result = {
            "frames": 10,
            "withFace": 7,
            "samples": [
                {"t": 0.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.10, "score": 0.9},
                {"t": 1.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.09, "score": 0.9},
                {"t": 2.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.08, "score": 0.9},
                {"t": 3.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.12, "score": 0.9},
                {"t": 4.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.11, "score": 0.9},
                {"t": 5.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.09, "score": 0.9},
                {"t": 6.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.10, "score": 0.9},
                {"t": 7.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 8.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 9.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
            ],
        }
        rec = recommend_framing(result)
        self.assertEqual(rec["framing"], "person")
        self.assertAlmostEqual(rec["share"], 0.7)
        self.assertGreater(rec["medianFaceWidth"], 0.08)

    def test_fit_framing(self) -> None:
        """share < 0.2 -> fit"""
        result = {
            "frames": 10,
            "withFace": 1,
            "samples": [
                {"t": 0.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 1.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 2.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.05, "score": 0.7},
                {"t": 3.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 4.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 5.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 6.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 7.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 8.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 9.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
            ],
        }
        rec = recommend_framing(result)
        self.assertEqual(rec["framing"], "fit")
        self.assertAlmostEqual(rec["share"], 0.1)

    def test_mixed_framing(self) -> None:
        """0.2 <= share < 0.6 -> mixed"""
        result = {
            "frames": 10,
            "withFace": 4,
            "samples": [
                {"t": 0.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.06, "score": 0.8},
                {"t": 1.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.07, "score": 0.8},
                {"t": 2.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.05, "score": 0.8},
                {"t": 3.0, "face": True, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.06, "score": 0.8},
                {"t": 4.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 5.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 6.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 7.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 8.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 9.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
            ],
        }
        rec = recommend_framing(result)
        self.assertEqual(rec["framing"], "mixed")
        self.assertAlmostEqual(rec["share"], 0.4)

    def test_empty_result(self) -> None:
        """Zero frames -> fit"""
        result = {"frames": 0, "withFace": 0, "samples": []}
        rec = recommend_framing(result)
        self.assertEqual(rec["framing"], "fit")
        self.assertEqual(rec["share"], 0.0)
        self.assertEqual(rec["medianFaceWidth"], 0.0)


class TestSegmentTrack(unittest.TestCase):
    def test_with_found_faces(self) -> None:
        result = {
            "frames": 5,
            "withFace": 3,
            "samples": [
                {"t": 0.0, "face": True, "xRatio": 0.3, "yRatio": 0.5, "wRatio": 0.1, "score": 0.9},
                {"t": 1.0, "face": True, "xRatio": 0.4, "yRatio": 0.5, "wRatio": 0.1, "score": 0.9},
                {"t": 2.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 3.0, "face": True, "xRatio": 0.6, "yRatio": 0.5, "wRatio": 0.1, "score": 0.9},
                {"t": 4.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
            ],
        }
        track = segment_track(result, 0.5, 3.5)
        self.assertIn("keyframes", track)
        self.assertIn("medianX", track)
        kfs = track["keyframes"]
        self.assertEqual(len(kfs), 3)  # t=1.0, 2.0, 3.0
        self.assertTrue(kfs[0]["found"])
        self.assertFalse(kfs[1]["found"])
        self.assertTrue(kfs[2]["found"])
        self.assertAlmostEqual(kfs[0]["time"], 0.5)  # 1.0 - 0.5

    def test_no_faces_in_range(self) -> None:
        result = {
            "frames": 3,
            "withFace": 0,
            "samples": [
                {"t": 0.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 1.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
                {"t": 2.0, "face": False, "xRatio": 0.5, "yRatio": 0.5, "wRatio": 0.0, "score": 0.0},
            ],
        }
        track = segment_track(result, 5.0, 10.0)
        kfs = track["keyframes"]
        self.assertEqual(len(kfs), 1)
        self.assertFalse(kfs[0]["found"])
        self.assertEqual(kfs[0]["xRatio"], 0.5)
        self.assertEqual(kfs[0]["time"], 0.0)


@unittest.skipUnless(FFMPEG and _VENV_PYTHON.is_file(), "ffmpeg or vision venv not available")
class TestDetectFacesIntegration(unittest.TestCase):
    def test_solid_color_video_no_faces(self) -> None:
        """Generate a 3 s solid-color video and verify detect_faces returns frames>0, withFace==0."""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "solid.mp4"
            subprocess.run(
                [
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=blue:size=640x480:rate=30:duration=3",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    str(src),
                ],
                capture_output=True, text=True, timeout=30, check=True,
            )
            from reels_craft_mcp.person_check import detect_people

            result = detect_people(src, in_sec=0.0, out_sec=3.0, fps=1.0)
            self.assertGreater(result["frames"], 0)
            self.assertEqual(result["withFace"], 0)


if __name__ == "__main__":
    unittest.main()
