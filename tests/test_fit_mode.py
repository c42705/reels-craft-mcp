"""Unit tests for fit_background (fit_scale_percent, needs_fit, make_blur_background)."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp.fit_background import fit_scale_percent, make_blur_background, needs_fit

FFMPEG = shutil.which("ffmpeg")


class TestFitScalePercent(unittest.TestCase):
    def test_standard_hd(self) -> None:
        self.assertEqual(fit_scale_percent(1920), 56.25)

    def test_ultrawide(self) -> None:
        self.assertAlmostEqual(fit_scale_percent(2560), 42.19, places=2)

    def test_narrower_than_target(self) -> None:
        self.assertGreater(fit_scale_percent(720), 100.0)


class TestNeedsFit(unittest.TestCase):
    def test_empty_keyframes(self) -> None:
        self.assertTrue(needs_fit({"keyframes": []}))

    def test_missing_keyframes(self) -> None:
        self.assertTrue(needs_fit({}))

    def test_all_centered(self) -> None:
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.5}, {"time": 1.0, "xRatio": 0.5}, {"time": 2.0, "xRatio": 0.5}]}
        self.assertTrue(needs_fit(track))

    def test_static_near_center(self) -> None:
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.505}, {"time": 1.0, "xRatio": 0.502}, {"time": 2.0, "xRatio": 0.498}]}
        self.assertTrue(needs_fit(track))

    def test_face_displaced(self) -> None:
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.3}, {"time": 1.0, "xRatio": 0.35}, {"time": 2.0, "xRatio": 0.7}]}
        self.assertFalse(needs_fit(track))

    def test_single_keyframe_centered(self) -> None:
        self.assertTrue(needs_fit({"keyframes": [{"time": 0.0, "xRatio": 0.5}]}))

    def test_single_keyframe_offset(self) -> None:
        self.assertFalse(needs_fit({"keyframes": [{"time": 0.0, "xRatio": 0.3}]}))

    def test_two_keyframes_centered(self) -> None:
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.5}, {"time": 1.0, "xRatio": 0.5}]}
        self.assertTrue(needs_fit(track))

    def test_two_keyframes_offset(self) -> None:
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.3}, {"time": 1.0, "xRatio": 0.7}]}
        self.assertFalse(needs_fit(track))


@unittest.skipUnless(FFMPEG, "ffmpeg not available")
class TestMakeBlurBackground(unittest.TestCase):
    def test_generates_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src.mp4"
            out = Path(tmp) / "blur_bg.mp4"
            # Generate a 3 s test clip
            import subprocess
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "testsrc=duration=3:size=1920x1080:rate=30",
                 "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                 str(src)],
                capture_output=True, text=True, timeout=30, check=True,
            )
            result = make_blur_background(src, out)
            self.assertEqual(result, out)
            self.assertTrue(out.is_file())
            self.assertGreater(out.stat().st_size, 1000)
            mtime1 = out.stat().st_mtime
            # Idempotent: second call returns same path without re-encoding
            result2 = make_blur_background(src, out)
            self.assertEqual(result2, out)
            self.assertEqual(out.stat().st_mtime, mtime1)


if __name__ == "__main__":
    unittest.main()


class TestExplicitSubjectSignal(unittest.TestCase):
    def test_no_subject_frames_means_fit(self) -> None:
        from reels_craft_mcp.fit_background import needs_fit
        track = {"keyframes": [{"time": i, "xRatio": 0.1 + 0.2 * (i % 4), "found": False} for i in range(10)]}
        self.assertTrue(needs_fit(track))

    def test_real_subject_means_reframe(self) -> None:
        from reels_craft_mcp.fit_background import needs_fit
        track = {"keyframes": [{"time": i, "xRatio": 0.4, "found": i % 2 == 0} for i in range(10)]}
        self.assertFalse(needs_fit(track))
