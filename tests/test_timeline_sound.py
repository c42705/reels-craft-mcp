import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reels_craft_mcp import timeline  # noqa: E402


class SoundEndTest(unittest.TestCase):
    def setUp(self):
        self.asm = timeline._Assembler(None, Path("."), {})
        self.placed = []
        self.asm._into_project = lambda path, kind: path
        self.asm.place = lambda path, track, start, end, name, source_in=0.0: self.placed.append((start, end))

    def test_a_sound_is_cut_at_the_end_of_the_reel(self):
        self.asm.end = 50.31
        self.asm.sound(Path("bell.wav"), 48.9, 51.4, "bell")
        self.assertEqual(self.placed, [(48.9, 50.31)])

    def test_a_sound_after_the_end_is_left_out(self):
        self.asm.end = 50.31
        self.asm.sound(Path("bell.wav"), 50.3, 51.0, "bell")
        self.assertEqual(self.placed, [])


if __name__ == "__main__":
    unittest.main()
