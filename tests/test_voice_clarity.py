"""The voice clean-up must not dull a quiet recording."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reels_craft_mcp.workflows import _extract_clean_full_audio


def _level(path: Path, band: str) -> float:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"{band},volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float(re.search(r"mean_volume: (-?[\d.]+)", out)[1])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
class VoiceClarityTest(unittest.TestCase):
    def test_quiet_treble_survives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src.wav", Path(tmp) / "out.wav"
            # quiet voice-like body plus a much fainter, breathy treble
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=400:d=6:r=48000", "-f", "lavfi",
                            "-i", "anoisesrc=d=6:c=white:a=0.004:r=48000:seed=1", "-filter_complex",
                            "[0]volume=0.5[a];[1]highpass=f=4000[b];[a][b]amix=inputs=2:normalize=0", str(src)], check=True)
            _extract_clean_full_audio(src, 6.0, out, True)
            low, high = "lowpass=f=1000", "highpass=f=5000,highpass=f=5000"
            change = (_level(out, high) - _level(out, low)) - (_level(src, high) - _level(src, low))
            self.assertGreater(change, -3.0)


if __name__ == "__main__":
    unittest.main()
