"""Pure-logic unit tests for captions, QA checks and audit regressions."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import edit_plan as ep
from reels_craft_mcp import caption_pages as cp
from reels_craft_mcp import qa_checks as qa





# ---------------------------------------------------------------------------
# Caption pages
# ---------------------------------------------------------------------------

_SPANISH_WORDS = [
    {"word": "Hoy", "start": 0.0, "end": 0.3},
    {"word": "vamos", "start": 0.35, "end": 0.7},
    {"word": "a", "start": 0.75, "end": 0.82},
    {"word": "ver", "start": 0.85, "end": 1.0},
    {"word": "cómo", "start": 1.05, "end": 1.3},
    {"word": "funciona", "start": 1.35, "end": 1.8},
    {"word": "la", "start": 1.85, "end": 1.95},
    {"word": "inteligencia", "start": 2.0, "end": 2.8},
    {"word": "artificial.", "start": 2.85, "end": 3.4},
    {"word": "Primero", "start": 4.0, "end": 4.4},
    {"word": "los", "start": 4.45, "end": 4.6},
    {"word": "datos", "start": 4.65, "end": 4.95},
    {"word": "se", "start": 5.0, "end": 5.1},
    {"word": "recopilan", "start": 5.15, "end": 5.7},
    {"word": "y", "start": 5.75, "end": 5.82},
    {"word": "luego", "start": 5.85, "end": 6.1},
    {"word": "el", "start": 6.15, "end": 6.22},
    {"word": "modelo", "start": 6.25, "end": 6.6},
    {"word": "aprende", "start": 6.65, "end": 7.0},
    {"word": "patrones.", "start": 7.05, "end": 7.5},
    {"word": "Esto", "start": 8.0, "end": 8.25},
    {"word": "es", "start": 8.3, "end": 8.4},
    {"word": "lo", "start": 8.45, "end": 8.52},
    {"word": "que", "start": 8.55, "end": 8.65},
    {"word": "llamamos", "start": 8.7, "end": 9.1},
    {"word": "machine", "start": 9.15, "end": 9.5},
    {"word": "learning.", "start": 9.55, "end": 10.0},
    {"word": "El", "start": 10.5, "end": 10.6},
    {"word": "resultado", "start": 10.65, "end": 11.2},
    {"word": "es", "start": 11.25, "end": 11.35},
    {"word": "un", "start": 11.4, "end": 11.48},
    {"word": "sistema", "start": 11.5, "end": 11.9},
    {"word": "que", "start": 11.95, "end": 12.05},
    {"word": "puede", "start": 12.1, "end": 12.35},
    {"word": "predecir", "start": 12.4, "end": 12.85},
    {"word": "con", "start": 12.9, "end": 12.98},
    {"word": "alta", "start": 13.0, "end": 13.2},
    {"word": "precisión.", "start": 13.25, "end": 13.8},
    {"word": "Por", "start": 14.3, "end": 14.4},
    {"word": "ejemplo,", "start": 14.45, "end": 14.8},
    {"word": "cuando", "start": 14.85, "end": 15.1},
    {"word": "buscas", "start": 15.15, "end": 15.4},
    {"word": "en", "start": 15.45, "end": 15.52},
    {"word": "Google,", "start": 15.55, "end": 15.9},
    {"word": "hay", "start": 15.95, "end": 16.05},
    {"word": "una", "start": 16.1, "end": 16.2},
    {"word": "IA", "start": 16.25, "end": 16.4},
    {"word": "detrás", "start": 16.45, "end": 16.75},
    {"word": "eligiendo", "start": 16.8, "end": 17.2},
    {"word": "el", "start": 17.25, "end": 17.32},
    {"word": "mejor", "start": 17.35, "end": 17.6},
    {"word": "resultado.", "start": 17.65, "end": 18.2},
    {"word": "Ahora", "start": 18.7, "end": 19.0},
    {"word": "tú", "start": 19.05, "end": 19.15},
    {"word": "también", "start": 19.2, "end": 19.5},
    {"word": "puedes", "start": 19.55, "end": 19.8},
    {"word": "usarla.", "start": 19.85, "end": 20.3},
    {"word": "Empieza", "start": 20.8, "end": 21.2},
    {"word": "hoy.", "start": 21.25, "end": 21.5},
]


class TestCaptionPages(unittest.TestCase):
    def test_empty(self) -> None:
        self.assertEqual(cp.paginate([]), [])
        self.assertEqual(cp.paginate([], style="energico"), [])

    def test_educativo_max_4_words(self) -> None:
        words = [
            {"word": "uno", "start": 0.0, "end": 0.2},
            {"word": "dos", "start": 0.25, "end": 0.4},
            {"word": "tres", "start": 0.45, "end": 0.6},
            {"word": "cuatro", "start": 0.65, "end": 0.8},
            {"word": "cinco", "start": 0.85, "end": 1.0},
        ]
        pages = cp.paginate(words, style="educativo")
        self.assertEqual(len(pages), 2)
        # First page has 4 short words that fit on one line
        self.assertEqual(len(pages[0]["words"]), 4)
        self.assertEqual(pages[0]["text"], "uno dos tres cuatro")

    def test_energico_max_3_words_uppercase(self) -> None:
        words = [
            {"word": "uno", "start": 0.0, "end": 0.2},
            {"word": "dos", "start": 0.25, "end": 0.4},
            {"word": "tres", "start": 0.45, "end": 0.6},
            {"word": "cuatro", "start": 0.65, "end": 0.8},
        ]
        pages = cp.paginate(words, style="energico")
        self.assertEqual(len(pages), 2)
        self.assertTrue(pages[0]["text"].isupper())

    def test_sentence_end_triggers_new_page(self) -> None:
        words = [
            {"word": "Hola.", "start": 0.0, "end": 0.4},
            {"word": "Mundo.", "start": 0.5, "end": 0.9},
        ]
        pages = cp.paginate(words)
        self.assertEqual(len(pages), 2)

    def test_phrases_are_not_joined(self) -> None:
        words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate(["98%", "stay,", "zero", "gambles,", "hire", "judgment"])]
        self.assertEqual([p["text"] for p in cp.paginate(words, "energico")], ["98% STAY,", "ZERO GAMBLES,", "HIRE JUDGMENT"])

    def test_a_lone_word_before_a_comma(self) -> None:
        told = lambda *ws: [p["text"] for p in cp.paginate([{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate(ws)], "energico", None, lambda t: True)]  # noqa: E731
        self.assertEqual(told("Three", "hundred", "weeks", "later,", "amazing", "design,"), ["THREE HUNDRED WEEKS", "LATER,", "AMAZING DESIGN,"])
        self.assertEqual(told("Comment,", "DATA"), ["COMMENT, DATA"])

    def test_one_line_when_the_objects_arrive_mid_page(self) -> None:
        words = [{"word": "interesting", "start": 0.0, "end": 0.4}, {"word": "conversation", "start": 0.5, "end": 0.9}]
        self.assertEqual(len(cp.paginate(words, "energico", None, lambda t: t > 0.3)), 2)

    def test_gap_triggers_new_page(self) -> None:
        words = [
            {"word": "Hola", "start": 0.0, "end": 0.4},
            {"word": "mundo", "start": 1.5, "end": 1.9},
        ]
        pages = cp.paginate(words)
        self.assertEqual(len(pages), 2)

    def test_tail_word_moves_to_next_page(self) -> None:
        words = [
            {"word": "Vamos", "start": 0.0, "end": 0.3},
            {"word": "a", "start": 0.35, "end": 0.42},
            {"word": "ver", "start": 0.45, "end": 0.7},
            {"word": "el", "start": 0.75, "end": 0.82},
            {"word": "futuro", "start": 0.85, "end": 1.2},
        ]
        pages = cp.paginate(words)
        # "a" should not end page 0; "el" should not end page 1 (if page 1 exists)
        for p in pages:
            last_word = p["words"][-1]["word"].lower()
            self.assertNotIn(last_word, cp._TAIL_WORDS)

    def test_long_word_gets_own_line(self) -> None:
        words = [
            {"word": "supercalifragilisticoespialidoso", "start": 0.0, "end": 1.5},
            {"word": "corto", "start": 1.6, "end": 1.8},
        ]
        pages = cp.paginate(words)
        self.assertIn("\n", pages[0]["text"])

    def test_minimum_page_duration(self) -> None:
        words = [
            {"word": "Hola", "start": 0.0, "end": 0.05},
            {"word": "mundo", "start": 0.1, "end": 0.15},
        ]
        pages = cp.paginate(words)
        dur = pages[0]["end"] - pages[0]["start"]
        self.assertGreaterEqual(dur, 0.2)

    def test_no_overlap_between_pages(self) -> None:
        words = [
            {"word": f"w{i}", "start": i * 0.3, "end": i * 0.3 + 0.25}
            for i in range(20)
        ]
        pages = cp.paginate(words)
        for i in range(len(pages) - 1):
            self.assertLessEqual(pages[i]["end"], pages[i + 1]["start"])

    def test_every_word_appears_exactly_once(self) -> None:
        pages = cp.paginate(_SPANISH_WORDS)
        all_pw = []
        for p in pages:
            all_pw.extend(p["words"])
        self.assertEqual(len(all_pw), len(_SPANISH_WORDS))
        for i, (orig, pw) in enumerate(zip(_SPANISH_WORDS, all_pw)):
            self.assertIs(orig, pw, f"Word {i} mismatch")

    def test_60_word_spanish_invariants(self) -> None:
        pages = cp.paginate(_SPANISH_WORDS)
        self.assertGreater(len(pages), 1)
        # All words accounted for
        all_pw = []
        for p in pages:
            all_pw.extend(p["words"])
        self.assertEqual(len(all_pw), len(_SPANISH_WORDS))
        # Non-empty text
        for p in pages:
            self.assertTrue(p["text"].strip())
        # No overlapping pages
        for i in range(len(pages) - 1):
            self.assertLessEqual(pages[i]["end"], pages[i + 1]["start"])
        # Each page has at most 4 words (educativo)
        for p in pages:
            self.assertLessEqual(len(p["words"]), 4)
        # Each page has at most 2 lines
        for p in pages:
            self.assertLessEqual(p["text"].count("\n") + 1, 2)


# ---------------------------------------------------------------------------
# QA checks
# ---------------------------------------------------------------------------

class TestQAChecks(unittest.TestCase):
    def test_caption_coverage_pass(self) -> None:
        words = [{"word": "Hola", "start": 0.0, "end": 0.3}]
        pages = cp.paginate(words)
        result = qa.check_caption_coverage(words, pages)
        self.assertTrue(result["ok"])

    def test_caption_coverage_fail(self) -> None:
        words = [{"word": "Hola", "start": 0.0, "end": 0.3}]
        result = qa.check_caption_coverage(words, [])
        self.assertFalse(result["ok"])
        self.assertIn("Cobertura", result["detail"])

    def test_pauses_pass(self) -> None:
        words = [
            {"word": "a", "start": 0.0, "end": 0.2},
            {"word": "b", "start": 0.4, "end": 0.6},
        ]
        result = qa.check_pauses(words, max_gap=0.35)
        self.assertTrue(result["ok"])

    def test_pauses_fail(self) -> None:
        words = [
            {"word": "a", "start": 0.0, "end": 0.2},
            {"word": "b", "start": 1.0, "end": 1.2},
        ]
        result = qa.check_pauses(words, max_gap=0.35)
        self.assertFalse(result["ok"])
        self.assertIn("Pausas excesivas", result["detail"])

    def test_pauses_intentional_exempt(self) -> None:
        words = [
            {"word": "a", "start": 0.0, "end": 0.2},
            {"word": "b", "start": 1.0, "end": 1.2},
        ]
        result = qa.check_pauses(words, max_gap=0.35, intentional=((0.2, 1.2),))
        self.assertTrue(result["ok"])

    def test_visual_change_pass(self) -> None:
        result = qa.check_visual_change([0.5, 3.0, 6.0], duration=10.0)
        self.assertTrue(result["ok"])

    def test_visual_change_first_late(self) -> None:
        result = qa.check_visual_change([3.0], duration=10.0, first_by=2.0)
        self.assertFalse(result["ok"])

    def test_visual_change_static_too_long(self) -> None:
        result = qa.check_visual_change([0.5, 10.0], duration=12.0, max_static=5.0)
        self.assertFalse(result["ok"])
        self.assertIn("Intervalos", result["detail"])

    def test_visual_change_invalid_duration(self) -> None:
        result = qa.check_visual_change([0.5], duration=float("nan"))
        self.assertFalse(result["ok"])

    def test_safe_zones_pass(self) -> None:
        boxes = [{"id": "b1", "bbox": [100, 300, 200, 400]}]
        result = qa.check_safe_zones(boxes)
        self.assertTrue(result["ok"])

    def test_safe_zones_fail(self) -> None:
        boxes = [{"id": "b1", "bbox": [10, 10, 100, 300]}]
        result = qa.check_safe_zones(boxes)
        self.assertFalse(result["ok"])

    def test_safe_zones_invalid_bbox(self) -> None:
        for bad in [[], [1, 2, 3], None, "nope"]:
            result = qa.check_safe_zones([{"id": "x", "bbox": bad}])
            self.assertFalse(result["ok"])

    def test_loudness_pass(self) -> None:
        result = qa.check_loudness(-14.0, -2.0)
        self.assertTrue(result["ok"])

    def test_loudness_fail_lufs(self) -> None:
        result = qa.check_loudness(-20.0, -2.0)
        self.assertFalse(result["ok"])

    def test_loudness_fail_true_peak(self) -> None:
        result = qa.check_loudness(-14.0, -0.5)
        self.assertFalse(result["ok"])

    def test_loudness_nan_none(self) -> None:
        result = qa.check_loudness(float("nan"), None)
        self.assertFalse(result["ok"])
        result2 = qa.check_loudness(-14.0, float("nan"))
        self.assertFalse(result2["ok"])

    def test_duration_pass(self) -> None:
        result = qa.check_duration(45.0, [30, 60])
        self.assertTrue(result["ok"])

    def test_duration_fail(self) -> None:
        result = qa.check_duration(10.0, [30, 60])
        self.assertFalse(result["ok"])

    def test_duration_nan_target(self) -> None:
        result = qa.check_duration(float("nan"), [30, 60])
        self.assertFalse(result["ok"])
        result2 = qa.check_duration(45.0, [float("nan"), 60])
        self.assertFalse(result2["ok"])


class TestAuditRegressions(unittest.TestCase):
    """Defects found while auditing the first version of these modules."""

    def _plan(self, **beat):
        return {"title": "t", "mode": "text", "style": "educativo", "targetDurationSec": [20, 40],
                "hookVariants": ["a", "b", "c"], "beats": [{"id": "b01", "intent": "hook", "text": "hola", **beat}]}

    def test_malformed_beats_are_reported_not_raised(self):
        for bad in ({"intent": ["hook"]}, {"graphic": "title"}, {"broll": "x.mp4"}, {"graphic": {"template": "title", "params": []}},
                    {"graphic": {"template": "title", "start": 3, "end": 1}}, {"graphic": {"template": "title", "start": None}}):
            self.assertTrue(ep.validate_plan(self._plan(**bad), {"title"}), bad)
        self.assertEqual(ep.validate_plan(self._plan(), {"title"}), [])

    def test_coverage_survives_json_round_trip(self):
        words = [{"word": "hola", "start": 0.0, "end": 0.3}]
        pages = json.loads(json.dumps(cp.paginate(words)))
        self.assertTrue(qa.check_caption_coverage(words, pages)["ok"])

    def test_consecutive_tail_words_move_together(self):
        words = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.28} for i, w in enumerate("casa cerca de la playa azul".split())]
        self.assertEqual(cp.paginate(words)[0]["text"], "casa cerca")


if __name__ == "__main__":
    unittest.main()
