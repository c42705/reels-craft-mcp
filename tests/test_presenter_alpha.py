"""The cut-out presenter as one transparent video, and what goes to Seafile."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import seafile_upload_project as sup  # noqa: E402

from reels_craft_mcp import presenter_cutout as pc  # noqa: E402
from reels_craft_mcp import tools_catalog  # noqa: E402


class TestAlphaVideo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = {"layout": {"cutouts": "05_cutouts", "exports": "08_exports"}}
        (self.root / "edit_manifest.json").write_text(json.dumps(self.manifest))
        self.frames = pc.folder(self.root, self.manifest)
        self.frames.mkdir(parents=True)

    def test_no_frames_no_video(self):
        self.assertIsNone(pc.alpha_video(self.root, self.manifest))

    def test_gaps_stay_transparent_and_only_the_video_is_uploaded(self):
        for n in (2, 3):
            pc._run(["-f", "lavfi", "-i", f"color=red:s={pc.WIDTH}x{pc.HEIGHT},format=yuva420p", "-frames:v", "1", "-c:v", "libwebp", str(self.frames / pc._name(n))])
        self.assertIn(self.frames / pc._name(2), sup.select(self.root)[0])  # without the video the frames are all there is
        video = pc.alpha_video(self.root, self.manifest)
        raw = subprocess.run([pc.FFMPEG, "-v", "error", "-c:v", "libvpx-vp9", "-i", str(video), "-vf", "extractplanes=a,crop=16:16", "-f", "rawvideo", "-"], capture_output=True).stdout
        alpha = [raw[i] for i in range(0, len(raw), 256)]
        self.assertEqual(len(alpha), 4)
        self.assertTrue(max(alpha[:2]) < 10 and min(alpha[2:]) > 245, alpha)
        self.assertEqual([f for f in sup.select(self.root)[0] if f.parent.parent.name == "05_cutouts" or f.parent.name == "05_cutouts"], [video])

    def test_cutout_tool_leaves_one_webm_and_no_heavy_files(self):
        work = self.root / "tmp" / "cutout_x_1"
        work.mkdir(parents=True)
        mov = work / "person_alpha.mov"
        pc._run(["-f", "lavfi", "-i", "color=red:s=90x160:r=30:d=0.2,format=argb", "-c:v", "qtrle", str(mov)])
        with mock.patch.object(tools_catalog, "run_clip_tool", return_value={"ok": True, "alphaMovPath": str(mov)}):
            res = tools_catalog._cutout({"mediaPath": "x.mp4", "projectDir": str(self.root)})
        self.assertEqual(Path(res["cutout"]), self.root.resolve() / "05_cutouts" / "cutout_x_1.webm")
        self.assertTrue(Path(res["cutout"]).is_file())
        self.assertFalse(mov.exists())
        self.assertEqual(list(self.root.rglob("*.png")), [])


if __name__ == "__main__":
    unittest.main()
