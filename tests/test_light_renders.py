import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reels_craft_mcp import graphics, lighten  # noqa: E402


def _clip(path: Path, alpha: bool) -> Path:
    src = "color=c=black@0.0:s=64x64:d=1:r=30,format=rgba" if alpha else "color=c=navy:s=64x64:d=1:r=30"
    codec = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"] if alpha else ["-c:v", "prores_ks", "-profile:v", "1"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, *codec, str(path)], check=True)
    return path


class LightRendersTest(unittest.TestCase):
    def test_render_file_picks_the_format_by_transparency(self):
        self.assertEqual(graphics.render_file(Path("r"), "b01_scene", 3, True).name, "b01_scene_v003.webm")
        self.assertEqual(graphics.render_file(Path("r"), "b02_creative", 1, False).name, "b02_creative_v001.mp4")

    def test_next_version_counts_every_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("g_v001.mov", "g_v002.webm", "g_v003.mp4", "notes.txt"):
                (Path(tmp) / name).touch()
            self.assertEqual(graphics._next_version(Path(tmp)), 4)

    def test_convert_keeps_transparency_and_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            alpha, opaque = _clip(Path(tmp) / "a_v001.mov", True), _clip(Path(tmp) / "o_v001.mov", False)
            self.assertTrue(graphics.has_alpha(alpha))
            self.assertFalse(graphics.has_alpha(opaque))
            light_a, light_o = lighten.convert(alpha), lighten.convert(opaque)
            self.assertEqual((light_a.suffix, light_o.suffix), (".webm", ".mp4"))
            self.assertTrue(graphics.has_alpha(light_a))
            self.assertFalse(graphics.has_alpha(light_o))
            self.assertEqual(lighten._frames(light_a), 30)

    def test_upload_leaves_old_light_renders_too(self):
        import seafile_upload_project as up
        self.assertTrue(up.RENDER.search("b01_scene_v002.webm"))
        self.assertTrue(up.RENDER.search("b01_creative_v001.mp4"))
        self.assertFalse(up.RENDER.search("final_v001.mp4.part"))


if __name__ == "__main__":
    unittest.main()
