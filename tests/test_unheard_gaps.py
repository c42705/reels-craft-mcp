"""Pure-logic tests for speech_align.find_unheard_gaps and merge_gap_words."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp.speech_align import find_unheard_gaps, merge_gap_words

SR = 16000
TONE_AMP = 0.5


def _build(duration, spans):
    """Synthetic mono audio: a 220 Hz tone over each (start, end), silence elsewhere."""
    out = np.zeros(int(round(SR * duration)), dtype=np.float32)
    t = np.arange(out.size) / SR
    for st, en in spans:
        m = (t >= st) & (t < en)
        out[m] = (TONE_AMP * np.sin(2 * np.pi * 220 * t[m])).astype(np.float32)
    return out


class TestFindUnheardGaps(unittest.TestCase):
    def test_loud_hole_found(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "b", "start": 3.0, "end": 3.5}]
        audio = _build(4.0, [(0.5, 1.0), (1.5, 2.0), (3.0, 3.5)])
        gaps = find_unheard_gaps(words, audio, SR)
        self.assertEqual([(1.0, 3.0)], gaps)

    def test_silent_pause_not_found(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "b", "start": 3.0, "end": 3.5}]
        audio = _build(4.0, [(0.5, 1.0), (3.0, 3.5)])
        self.assertEqual([], find_unheard_gaps(words, audio, SR))

    def test_hole_before_first_and_after_last(self) -> None:
        words = [{"word": "a", "start": 2.0, "end": 2.5}]
        audio = _build(5.0, [(0.5, 1.0), (2.0, 2.5), (4.0, 4.5)])
        gaps = find_unheard_gaps(words, audio, SR)
        self.assertEqual([(0.0, 2.0), (2.5, 5.0)], gaps)

    def test_short_gap_ignored(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "b", "start": 1.4, "end": 1.9}]
        audio = _build(2.0, [(0.5, 1.0), (1.1, 1.4), (1.4, 1.9)])
        self.assertEqual([], find_unheard_gaps(words, audio, SR))

    def test_no_words(self) -> None:
        audio = _build(1.0, [(0.2, 0.8)])
        self.assertEqual([], find_unheard_gaps([], audio, SR))


class TestMergeGapWords(unittest.TestCase):
    def test_words_inserted_in_order(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "c", "start": 3.0, "end": 3.5}]
        found = [
            {"word": "later", "start": 2.0, "end": 2.5},
            {"word": "first", "start": 1.3, "end": 1.7},
        ]
        merged = merge_gap_words(words, (1.0, 3.0), found)
        self.assertEqual(["a", "first", "later", "c"], [w["word"] for w in merged])
        self.assertEqual([w["start"] for w in merged], sorted(w["start"] for w in merged))

    def test_edge_duplicate_skipped(self) -> None:
        words = [{"word": "hello", "start": 0.5, "end": 1.0}, {"word": "world", "start": 3.0, "end": 3.5}]
        found = [
            {"word": "hello", "start": 0.9, "end": 1.2},
            {"word": "needle", "start": 1.7, "end": 2.2},
            {"word": "world", "start": 2.8, "end": 3.1},
        ]
        merged = merge_gap_words(words, (1.0, 3.0), found)
        self.assertEqual(["hello", "needle", "world"], [w["word"] for w in merged])

    def test_words_outside_gap_ignored(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "c", "start": 3.0, "end": 3.5}]
        found = [
            {"word": "before", "start": 0.0, "end": 0.4},
            {"word": "inside", "start": 1.5, "end": 2.0},
            {"word": "after", "start": 4.0, "end": 4.5},
        ]
        merged = merge_gap_words(words, (1.0, 3.0), found)
        self.assertEqual(["a", "inside", "c"], [w["word"] for w in merged])

    def test_clamps_to_gap(self) -> None:
        words = [{"word": "a", "start": 0.5, "end": 1.0}, {"word": "c", "start": 3.0, "end": 3.5}]
        found = [{"word": "needle", "start": 0.7, "end": 3.6}]  # midpoint inside, edges out
        merged = merge_gap_words(words, (1.0, 3.0), found)
        needle = [w for w in merged if w["word"] == "needle"][0]
        self.assertEqual((1.0, 3.0), (needle["start"], needle["end"]))


if __name__ == "__main__":
    unittest.main()