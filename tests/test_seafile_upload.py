"""Deny rules of the Seafile uploader: credentials, sources and project internals never leave."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import seafile_upload as up  # noqa: E402


class TestUploadRules(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _file(self, *parts: str) -> Path:
        path = self.root.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        return path

    def test_deliverables_are_allowed(self) -> None:
        self.assertIsNone(up.check_local_file(self._file("08_exports", "final_v001.mp4")))
        self.assertIsNone(up.check_local_file(self._file("09_review", "informe.md")))

    def test_secrets_and_sources_are_blocked(self) -> None:
        for parts in (("ai_config.json",), (".env",), ("07_edit", "demo.fcproj"), ("08_exports", "raw.mov"),
                      ("05_cutouts", "frame.png"), ("01_source", "clip.mp4"), ("x", "model.onnx")):
            with self.subTest(parts=parts):
                self.assertIsNotNone(up.check_local_file(self._file(*parts)))

    def test_missing_file_is_blocked(self) -> None:
        self.assertIsNotNone(up.check_local_file(self.root / "nope.mp4"))

    def test_dry_run_uploads_nothing_and_blocked_stops(self) -> None:
        ok = self._file("08_exports", "final_v001.mp4")
        bad = self._file("07_edit", "demo.fcproj")
        self.assertEqual(up.main(["--library", "Reels", str(ok)]), 0)
        self.assertEqual(up.main(["--library", "Reels", "--yes", str(ok), str(bad)]), 2)


if __name__ == "__main__":
    unittest.main()
