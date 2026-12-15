"""Fast pure-logic unit tests for M1 (project_manager + speech_align)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import project_manager as pm
from reels_craft_mcp import speech_align as sa


class TestProjectManager(unittest.TestCase):
    def test_init_project_default_layout_and_small_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "clip.mov"
            src.write_bytes(b"0" * 1024)
            res = pm.init_project("Test Reel!", source_path=str(src), projects_dir=str(root / "projs"))
            self.assertTrue(res["ok"])
            self.assertFalse(res["needsSourceDecision"])
            p_root = Path(res["projectRoot"])
            self.assertTrue((p_root / "edit_manifest.json").is_file())
            self.assertTrue((p_root / "01_source" / "clip.mov").is_file())
            self.assertTrue((p_root / "04_graphics").is_dir())
            self.assertTrue((p_root / "CREDITS.md").is_file())
            manifest = pm.load_manifest(p_root)
            self.assertEqual(manifest["slug"], "test-reel")
            self.assertEqual(manifest["source"]["relativePath"], "01_source/clip.mov")

    def test_large_source_triggers_g0_decision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "big.mov"
            src.write_bytes(b"1" * 2048)
            orig = pm.SOURCE_COPY_THRESHOLD_BYTES
            try:
                pm.SOURCE_COPY_THRESHOLD_BYTES = 1000
                res = pm.init_project("big-clip", source_path=str(src), projects_dir=str(root / "projs"))
                self.assertTrue(res["needsSourceDecision"])
                self.assertEqual(res["source"]["sourceMode"], "pending_decision")
                self.assertFalse((Path(res["projectRoot"]) / "01_source" / "big.mov").exists())
            finally:
                pm.SOURCE_COPY_THRESHOLD_BYTES = orig

    def test_register_graphic_versions_and_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            res = pm.init_project("gfx-test", mode="text", projects_dir=str(root))
            p_root = Path(res["projectRoot"])
            ec = p_root / "04_graphics" / "b01_hook" / "b01_hook.ecproj"
            rnd = p_root / "04_graphics" / "b01_hook" / "renders" / "b01_hook_v001.mov"
            ec.parent.mkdir(parents=True, exist_ok=True)
            rnd.parent.mkdir(parents=True, exist_ok=True)
            ec.write_text('{"comp":"hook"}', encoding="utf-8")
            rnd.write_bytes(b"mov")
            entry = pm.register_graphic(
                p_root, graphic_id="b01_hook", beat_id="b01",
                ecproj_path=ec, render_path=rnd, version=1, timeline_in=0.0, timeline_out=3.5,
            )
            self.assertEqual(entry["currentVersion"], 1)
            self.assertTrue(len(entry["ecprojSha256"]) == 64)
            self.assertEqual(entry["ecproj"], "04_graphics/b01_hook/b01_hook.ecproj")


class TestSpeechAlign(unittest.TestCase):
    def test_asymmetric_padding_and_merge(self) -> None:
        res = sa.apply_asymmetric_padding([(1.0, 2.0), (4.0, 5.0)], duration=6.0, pre_pad=0.06, post_pad=0.12)
        self.assertEqual(res, [(0.94, 2.12), (3.94, 5.12)])

    def test_detect_retakes_keeps_last_take(self) -> None:
        segs = [
            {"id": "seg_001", "sourceStart": 0.0, "sourceEnd": 3.0, "duration": 3.0, "text": "Hoy vamos a ver cómo funciona la IA"},
            {"id": "seg_002", "sourceStart": 4.0, "sourceEnd": 7.0, "duration": 3.0, "text": "Hoy vamos a ver como funciona la IA en investigación"},
            {"id": "seg_003", "sourceStart": 8.0, "sourceEnd": 11.0, "duration": 3.0, "text": "El primer paso es preparar los datos"},
        ]
        kept, retakes = sa.detect_retakes(segs)
        self.assertEqual([s["id"] for s in kept], ["seg_002", "seg_003"])
        self.assertEqual([r["id"] for r in retakes], ["seg_001"])
        self.assertEqual(retakes[0]["targetTrack"], "V4_alt")

    def test_detect_fillers_and_timeline_mapping(self) -> None:
        words = [
            {"word": "Eh", "start": 0.5, "end": 0.7},
            {"word": "hola", "start": 1.0, "end": 1.3},
            {"word": "mundo", "start": 1.35, "end": 1.8},
        ]
        fillers = sa.detect_fillers(words, language="es")
        self.assertEqual(len(fillers), 1)
        self.assertTrue(fillers[0]["cleanCut"])

        mapped = sa.map_words_to_timeline(
            words,
            [{"id": "seg_001", "start": 0.0, "end": 1.0, "sourceStart": 0.95, "sourceEnd": 1.95}],
        )
        self.assertEqual([w["word"] for w in mapped], ["hola", "mundo"])
        self.assertAlmostEqual(mapped[0]["start"], 0.05, places=2)

    def test_cuts_never_remove_words(self) -> None:
        words = [{"word": "reduce", "start": 1.0, "end": 1.5}, {"word": "three", "start": 1.55, "end": 1.8}, {"word": "weeks", "start": 1.9, "end": 2.3}, {"word": "alone", "start": 5.0, "end": 5.3}]
        out = sa.cover_words([(0.9, 1.52), (1.88, 2.4)], words, 8.0)
        self.assertEqual(out, [(0.9, 2.4), (4.94, 5.42)])
        self.assertEqual(sa.cover_words([(0.0, 6.0)], words, 8.0), [(0.9, 5.54)])

    def test_untranscribed_speech_is_kept(self) -> None:
        # The detector heard sound for 4 s but the transcriber only caught the first two
        # words: the remaining 3 s are quiet speech, not silence, and must stay.
        words = [{"word": "three", "start": 22.1, "end": 22.4}, {"word": "sources,", "start": 22.45, "end": 22.8}]
        self.assertEqual(sa.cover_words([(22.08, 26.07)], words, 60.0), [(22.08, 26.07)])

    def test_replace_phrase_keeps_timing(self) -> None:
        words = [{"word": "at", "start": 0.0, "end": 0.2}, {"word": "Stargaty,", "start": 0.2, "end": 0.8}]
        self.assertEqual(sa.replace_phrase(words, "stargaty", "Stargety,"), 1)
        self.assertEqual(words[1], {"word": "Stargety,", "start": 0.2, "end": 0.8})
        self.assertEqual(sa.replace_phrase(words, "ausente", "x"), 0)
        words = [{"word": "hand-ups", "start": 0.0, "end": 0.5}]
        self.assertEqual(sa.replace_phrase(words, "hand-ups", "hand-offs"), 1)

    def test_language_follows_the_audio(self) -> None:
        self.assertEqual(sa.choose_language("auto", "en", 0.99), ("en", ""))
        self.assertEqual(sa.choose_language("auto", "", 0.0), ("auto", ""))
        self.assertEqual(sa.choose_language("es", "es", 0.99), ("es", ""))
        language, warning = sa.choose_language("es", "en", 0.99)
        self.assertEqual(language, "es")
        self.assertIn("'en'", warning)


if __name__ == "__main__":
    unittest.main()
