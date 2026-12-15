"""Unit tests for framing, personality validation, timeline assembly, and source analysis."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import edit_plan as ep
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.timeline import _Assembler, FPS, H, W, MAX_STATIC, PACING_STATIC, PUNCH
from reels_craft_mcp.tools_reel import _analyze_source, _FRAMING_FROM_DETECTION

# ---------------------------------------------------------------------------
# Reusable valid plan fixture (same style as test_m2_logic.py)
# ---------------------------------------------------------------------------

_VALID_PLAN: dict = {
    "title": "Cómo funciona la IA",
    "mode": "raw",
    "style": "educativo",
    "targetDurationSec": [30, 60],
    "hookVariants": ["La IA en 60s", "¿Sabes cómo funciona?", "Te lo explico"],
    "beats": [
        {"id": "b01", "intent": "hook", "start": 0.0, "end": 5.0, "text": "Hook text"},
        {"id": "b02", "intent": "context", "start": 5.0, "end": 15.0, "text": "Context"},
        {"id": "b03", "intent": "point", "start": 15.0, "end": 25.0, "text": "Point"},
        {"id": "b04", "intent": "cta", "start": 25.0, "end": 35.0, "text": "CTA"},
    ],
}


# ---------------------------------------------------------------------------
# 1. edit_plan.validate_plan — framing & personality
# ---------------------------------------------------------------------------

class TestEditPlanFramingPersonality(unittest.TestCase):
    """validate_plan: optional framing and personality fields."""

    def test_framing_accepts_valid_values(self) -> None:
        for val in ("auto", "reframe", "fit"):
            plan = {**_VALID_PLAN, "framing": val}
            self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_framing_rejects_invalid(self) -> None:
        plan = {**_VALID_PLAN, "framing": "zoom"}
        errs = ep.validate_plan(plan, set())
        self.assertTrue(any("framing" in e for e in errs))

    def test_framing_none_is_ok(self) -> None:
        plan = {**_VALID_PLAN, "framing": None}
        self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_personality_must_be_dict(self) -> None:
        plan = {**_VALID_PLAN, "personality": "energetic"}
        errs = ep.validate_plan(plan, set())
        self.assertTrue(any("personality" in e for e in errs))

    def test_personality_none_is_ok(self) -> None:
        plan = {**_VALID_PLAN, "personality": None}
        self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_pacing_accepts_valid(self) -> None:
        for val in ("calmado", "medio", "rapido"):
            plan = {**_VALID_PLAN, "personality": {"pacing": val}}
            self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_pacing_rejects_invalid(self) -> None:
        plan = {**_VALID_PLAN, "personality": {"pacing": "lento"}}
        errs = ep.validate_plan(plan, set())
        self.assertTrue(any("pacing" in e for e in errs))

    def test_pacing_none_is_ok(self) -> None:
        plan = {**_VALID_PLAN, "personality": {"pacing": None}}
        self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_punch_ins_must_be_bool(self) -> None:
        plan = {**_VALID_PLAN, "personality": {"punchIns": "yes"}}
        errs = ep.validate_plan(plan, set())
        self.assertTrue(any("punchIns" in e for e in errs))

    def test_punch_ins_bool_true_ok(self) -> None:
        plan = {**_VALID_PLAN, "personality": {"punchIns": True}}
        self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_punch_ins_bool_false_ok(self) -> None:
        plan = {**_VALID_PLAN, "personality": {"punchIns": False}}
        self.assertEqual(ep.validate_plan(plan, set()), [])

    def test_valid_plan_without_framing_or_personality_still_passes(self) -> None:
        self.assertEqual(ep.validate_plan(_VALID_PLAN, set()), [])


# ---------------------------------------------------------------------------
# 2. _Assembler — _framing, _track, _reframe, _punch_ins
# ---------------------------------------------------------------------------

class TestAssemblerFraming(unittest.TestCase):
    """_Assembler._framing priority chain."""

    def _make_asm(self, manifest: dict) -> _Assembler:
        asm = _Assembler.__new__(_Assembler)
        asm.m = manifest
        return asm

    def test_plan_framing_wins(self) -> None:
        m = {
            "editPlan": {"framing": "reframe"},
            "framing": "fit",
            "sourceAnalysis": {"recommendedFraming": "auto"},
        }
        self.assertEqual(self._make_asm(m)._framing(), "reframe")

    def test_manifest_framing_fallback(self) -> None:
        m = {
            "editPlan": {},
            "framing": "fit",
            "sourceAnalysis": {"recommendedFraming": "auto"},
        }
        self.assertEqual(self._make_asm(m)._framing(), "fit")

    def test_source_analysis_fallback(self) -> None:
        m = {
            "editPlan": {},
            "sourceAnalysis": {"recommendedFraming": "reframe"},
        }
        self.assertEqual(self._make_asm(m)._framing(), "reframe")

    def test_defaults_to_auto(self) -> None:
        m: dict = {}
        self.assertEqual(self._make_asm(m)._framing(), "auto")

    def test_empty_plan_and_analysis(self) -> None:
        m = {"editPlan": {}, "sourceAnalysis": {}}
        self.assertEqual(self._make_asm(m)._framing(), "auto")


class TestAssemblerTrack(unittest.TestCase):
    """_Assembler._track uses segment_track when samples exist."""

    def test_uses_segment_track_when_samples_present(self) -> None:
        asm = _Assembler.__new__(_Assembler)
        asm.m = {
            "sourceAnalysis": {
                "samples": [{"t": 0.0, "xRatio": 0.5, "face": True}],
            }
        }
        with patch("reels_craft_mcp.person_check.segment_track") as mock_st:
            mock_st.return_value = {"keyframes": [], "medianX": 0.5}
            result = asm._track(Path("/fake/src.mp4"), {"sourceStart": 0.0, "sourceEnd": 5.0})
            mock_st.assert_called_once()
            self.assertEqual(result, {"keyframes": [], "medianX": 0.5})

    def test_falls_back_to_face_reframe_when_no_samples(self) -> None:
        asm = _Assembler.__new__(_Assembler)
        asm.m = {"sourceAnalysis": {}}
        with patch("reels_craft_mcp.face_reframe.analyze_reframe_track") as mock_art:
            mock_art.return_value = {"keyframes": [], "medianX": 0.5}
            result = asm._track(Path("/fake/src.mp4"), {"sourceStart": 0.0, "sourceEnd": 5.0})
            mock_art.assert_called_once()
            self.assertEqual(result, {"keyframes": [], "medianX": 0.5})


class TestAssemblerReframe(unittest.TestCase):
    """_Assembler._reframe: ignores found=False when any found=True."""

    def _make_asm(self) -> _Assembler:
        asm = _Assembler.__new__(_Assembler)
        asm.param = MagicMock()
        asm.m = {}
        return asm

    def test_ignores_not_found_when_any_found(self) -> None:
        asm = self._make_asm()
        track = {
            "keyframes": [
                {"time": 0.0, "xRatio": 0.3, "found": True},
                {"time": 1.0, "xRatio": 0.5, "found": False},
                {"time": 2.0, "xRatio": 0.7, "found": True},
            ]
        }
        seg = {"start": 0.0, "end": 5.0}
        asm._reframe(1, seg, 1920.0, track)
        # Should have called param only for the two found=True keyframes
        # (the found=False at time 1.0 is filtered out)
        calls = asm.param.call_args_list
        # With 2 keyframes, len(keys) > 1, so each call includes a time arg
        self.assertEqual(len(calls), 2)
        # param(clip, name, value, at) — positional args
        # First call: time 0.0, xRatio 0.3
        self.assertAlmostEqual(calls[0][0][2][0], W / 2 + (0.5 - 0.3) * 1920.0, places=1)
        # Second call: time 2.0, xRatio 0.7
        self.assertAlmostEqual(calls[1][0][2][0], W / 2 + (0.5 - 0.7) * 1920.0, places=1)

    def test_keeps_all_when_none_found(self) -> None:
        asm = self._make_asm()
        track = {
            "keyframes": [
                {"time": 0.0, "xRatio": 0.3, "found": False},
                {"time": 1.0, "xRatio": 0.7, "found": False},
            ]
        }
        seg = {"start": 0.0, "end": 5.0}
        asm._reframe(1, seg, 1920.0, track)
        # Both keyframes kept (none have found=True, so filter is skipped)
        self.assertEqual(len(asm.param.call_args_list), 2)

    def test_single_keyframe_no_time_arg(self) -> None:
        asm = self._make_asm()
        track = {"keyframes": [{"time": 0.0, "xRatio": 0.4, "found": True}]}
        seg = {"start": 0.0, "end": 5.0}
        asm._reframe(1, seg, 1920.0, track)
        # Single keyframe: at=None — param(clip, name, value, None)
        call = asm.param.call_args_list[0]
        self.assertIsNone(call[0][3])  # at is None


class TestAssemblerPunchIns(unittest.TestCase):
    """_Assembler._punch_ins: punchIns=False and pacing behaviour."""

    def _make_asm(self, personality: dict | None = None) -> _Assembler:
        asm = _Assembler.__new__(_Assembler)
        asm.param = MagicMock()
        asm.changes = []
        asm.m = {"editPlan": {"personality": personality}} if personality else {}
        return asm

    def test_punch_ins_false_only_one_scale_call(self) -> None:
        asm = self._make_asm({"punchIns": False})
        seg = {"start": 0.0, "end": 12.0}
        result = asm._punch_ins(1, seg, 100.0, [], False)
        # Only the initial scale call, no extra keyframes
        self.assertEqual(asm.param.call_count, 1)
        self.assertFalse(result)  # zoomed stays False

    def test_punch_ins_false_no_extra_keyframes(self) -> None:
        asm = self._make_asm({"punchIns": False})
        seg = {"start": 0.0, "end": 12.0}
        asm._punch_ins(1, seg, 100.0, [], True)
        self.assertEqual(asm.param.call_count, 1)
        # param(clip, name, value) — positional args
        self.assertEqual(asm.param.call_args_list[0][0][2], round(100.0 * PUNCH, 2))

    def test_rapido_more_keyframes_than_calmado_no_words(self) -> None:
        seg = {"start": 0.0, "end": 12.0}
        words: list = []  # no word starts

        asm_calmado = self._make_asm({"pacing": "calmado"})
        asm_calmado._punch_ins(1, seg, 100.0, words, False)
        calmado_calls = asm_calmado.param.call_count

        asm_rapido = self._make_asm({"pacing": "rapido"})
        asm_rapido._punch_ins(1, seg, 100.0, words, False)
        rapido_calls = asm_rapido.param.call_count

        # rapido (max_static=3.0) should produce more calls than calmado (max_static=7.0)
        self.assertGreater(rapido_calls, calmado_calls)

    def test_default_pacing_is_medio(self) -> None:
        asm = self._make_asm({"pacing": "medio"})
        seg = {"start": 0.0, "end": 12.0}
        asm._punch_ins(1, seg, 100.0, [], False)
        # medio = MAX_STATIC = 4.5, so on 12s: 12 > 4.5 -> at=4.5, then 12-4.5=7.5>4.5 -> at=9.0, then 12-9=3<=4.5 stop
        # That's 2 punch-ins = 4 extra calls + 1 initial = 5 total
        self.assertEqual(asm.param.call_count, 5)

    def test_punch_ins_with_words_uses_word_starts(self) -> None:
        asm = self._make_asm({"pacing": "medio"})
        seg = {"start": 0.0, "end": 12.0}
        words = [{"start": 3.0}, {"start": 6.0}, {"start": 9.0}]
        asm._punch_ins(1, seg, 100.0, words, False)
        # Should use word starts when they fall in range
        self.assertGreater(asm.param.call_count, 1)


# ---------------------------------------------------------------------------
# 3. _analyze_source — person_check mocked
# ---------------------------------------------------------------------------

class TestAnalyzeSource(unittest.TestCase):
    """_analyze_source stores sourceAnalysis with correct recommendedFraming mapping."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # Create a minimal manifest
        self.manifest = {
            "schemaVersion": 1,
            "slug": "test-reel",
            "mode": "raw",
            "layout": {"brief": "00_brief"},
            "source": {"path": str(self.root / "fake.mp4")},
            "segments": [],
            "words": [],
        }
        # Create the fake source file
        (self.root / "fake.mp4").write_text("fake video content")
        pm.save_manifest(self.root, self.manifest)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _fake_detect(self, share: float, median_w: float, framing: str) -> dict:
        """Build a fake detect_people result."""
        frames = 100
        with_face = int(frames * share)
        samples = []
        for i in range(frames):
            has_face = i < with_face
            samples.append({
                "t": float(i),
                "xRatio": 0.5,
                "wRatio": median_w if has_face else 0.0,
                "face": has_face,
            })
        return {"frames": frames, "withFace": with_face, "samples": samples}

    def test_person_maps_to_reframe(self) -> None:
        fake_result = self._fake_detect(0.7, 0.1, "person")
        with patch("reels_craft_mcp.person_check.detect_people", return_value=fake_result):
            result = _analyze_source({"projectDir": str(self.root), "fps": 1.0})
        self.assertTrue(result["ok"])
        self.assertTrue(result["personDetected"])
        self.assertEqual(result["recommendedFraming"], "reframe")

        # Check manifest was updated
        manifest = pm.load_manifest(self.root)
        self.assertEqual(manifest["sourceAnalysis"]["recommendedFraming"], "reframe")

    def test_fit_maps_to_fit(self) -> None:
        fake_result = self._fake_detect(0.1, 0.0, "fit")
        with patch("reels_craft_mcp.person_check.detect_people", return_value=fake_result):
            result = _analyze_source({"projectDir": str(self.root), "fps": 1.0})
        self.assertTrue(result["ok"])
        self.assertFalse(result["personDetected"])
        self.assertEqual(result["recommendedFraming"], "fit")

        manifest = pm.load_manifest(self.root)
        self.assertEqual(manifest["sourceAnalysis"]["recommendedFraming"], "fit")

    def test_mixed_maps_to_auto(self) -> None:
        fake_result = self._fake_detect(0.4, 0.05, "mixed")
        with patch("reels_craft_mcp.person_check.detect_people", return_value=fake_result):
            result = _analyze_source({"projectDir": str(self.root), "fps": 1.0})
        self.assertTrue(result["ok"])
        self.assertTrue(result["personDetected"])  # share >= 0.2
        self.assertEqual(result["recommendedFraming"], "auto")

        manifest = pm.load_manifest(self.root)
        self.assertEqual(manifest["sourceAnalysis"]["recommendedFraming"], "auto")

    def test_stores_all_source_analysis_fields(self) -> None:
        fake_result = self._fake_detect(0.7, 0.1, "person")
        with patch("reels_craft_mcp.person_check.detect_people", return_value=fake_result):
            _analyze_source({"projectDir": str(self.root), "fps": 1.0})

        manifest = pm.load_manifest(self.root)
        sa = manifest["sourceAnalysis"]
        self.assertEqual(sa["detector"], "yunet")
        self.assertIn("frames", sa)
        self.assertIn("withFace", sa)
        self.assertIn("share", sa)
        self.assertIn("medianFaceWidth", sa)
        self.assertIn("recommendedFraming", sa)
        self.assertIn("reason", sa)
        self.assertIn("samples", sa)

    def test_framing_mapping_complete(self) -> None:
        """Verify _FRAMING_FROM_DETECTION covers all recommend_framing outputs."""
        self.assertEqual(_FRAMING_FROM_DETECTION["person"], "reframe")
        self.assertEqual(_FRAMING_FROM_DETECTION["fit"], "fit")
        self.assertEqual(_FRAMING_FROM_DETECTION["mixed"], "auto")


if __name__ == "__main__":
    unittest.main()
