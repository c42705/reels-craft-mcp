"""Pure-logic unit tests for M2 modules (safe_zones, edit_plan)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import safe_zones as sz
from reels_craft_mcp import edit_plan as ep


# ---------------------------------------------------------------------------
# Safe zones
# ---------------------------------------------------------------------------

class TestSafeZones(unittest.TestCase):
    def test_load_zones_has_expected_keys(self) -> None:
        zones = sz.load_zones("universal")
        self.assertIn("canvas", zones)
        self.assertIn("safe", zones)
        self.assertIn("forbidden", zones)
        self.assertEqual(len(zones["safe"]), 3)
        self.assertEqual(len(zones["forbidden"]), 4)

    def test_zone_lookup_safe_and_forbidden(self) -> None:
        self.assertEqual(sz.zone("hook"), (80, 220, 940, 680))
        self.assertEqual(sz.zone("top"), (0, 0, 1080, 220))
        with self.assertRaises(KeyError):
            sz.zone("nonexistent")

    def test_violations_clean_bbox(self) -> None:
        # A bbox fully inside the safe hook zone
        self.assertEqual(sz.violations((100, 300, 200, 400)), [])

    def test_violations_canvas_overflow(self) -> None:
        viols = sz.violations((-100, 0, 200, 200))
        zones_hit = {v["zone"] for v in viols}
        self.assertIn("canvas", zones_hit)

    def test_violations_forbidden_overlap(self) -> None:
        # Overlaps top forbidden zone
        viols = sz.violations((100, 10, 500, 300))
        zones_hit = {v["zone"] for v in viols}
        self.assertIn("top", zones_hit)
        # Verify overlapPx
        top_v = next(v for v in viols if v["zone"] == "top")
        self.assertEqual(top_v["overlapPx"], [400, 210])  # w=400, h=220-10=210

    def test_violations_multiple_forbidden(self) -> None:
        # Overlaps both top and left
        viols = sz.violations((10, 10, 100, 300))
        zones_hit = {v["zone"] for v in viols}
        self.assertIn("top", zones_hit)
        self.assertIn("left", zones_hit)


# ---------------------------------------------------------------------------
# Edit plan — validation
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


class TestEditPlanValidation(unittest.TestCase):
    def test_valid_plan_passes(self) -> None:
        self.assertEqual(ep.validate_plan(_VALID_PLAN, templates={"t1"}), [])

    def test_not_a_dict(self) -> None:
        self.assertEqual(ep.validate_plan(None, []), ["El plan debe ser un diccionario."])
        self.assertEqual(ep.validate_plan([], []), ["El plan debe ser un diccionario."])

    def test_missing_title(self) -> None:
        plan = {**_VALID_PLAN, "title": ""}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("título" in e for e in errs))

    def test_bad_mode_and_style(self) -> None:
        plan = {**_VALID_PLAN, "mode": "invalid", "style": "invalid"}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("mode" in e for e in errs))
        self.assertTrue(any("style" in e for e in errs))

    def test_bad_target_duration(self) -> None:
        plan = {**_VALID_PLAN, "targetDurationSec": [60, 30]}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("mínimo" in e for e in errs))

    def test_target_duration_nan(self) -> None:
        plan = {**_VALID_PLAN, "targetDurationSec": [float("nan"), 60]}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("targetDurationSec" in e for e in errs))

    def test_hook_variants_count(self) -> None:
        plan = {**_VALID_PLAN, "hookVariants": ["a", "b"]}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("hookVariants" in e for e in errs))

    def test_no_beats(self) -> None:
        plan = {**_VALID_PLAN, "beats": []}
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("al menos un beat" in e for e in errs))

    def test_duplicate_id(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "hook", "start": 0.0, "end": 5.0},
                {"id": "b01", "intent": "point", "start": 5.0, "end": 10.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("duplicado" in e for e in errs))

    def test_invalid_id_format(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "beat1", "intent": "hook", "start": 0.0, "end": 5.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("id inválido" in e for e in errs))

    def test_invalid_intent(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "whatever", "start": 0.0, "end": 5.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("intent inválido" in e for e in errs))

    def test_first_beat_not_hook(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "cta", "start": 0.0, "end": 5.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("hook" in e for e in errs))

    def test_overlapping_beats(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "hook", "start": 0.0, "end": 10.0},
                {"id": "b02", "intent": "context", "start": 5.0, "end": 20.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("solapa" in e for e in errs))

    def test_end_not_greater_than_start(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "hook", "start": 10.0, "end": 10.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("mayor" in e for e in errs))

    def test_raw_missing_times(self) -> None:
        plan = {
            **_VALID_PLAN,
            "mode": "raw",
            "beats": [
                {"id": "b01", "intent": "hook"},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("start/end" in e for e in errs))

    def test_text_mode_empty_text(self) -> None:
        plan = {
            **_VALID_PLAN,
            "mode": "text",
            "beats": [
                {"id": "b01", "intent": "hook", "text": ""},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("texto narrativo" in e for e in errs))

    def test_unknown_graphic_template(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "hook", "start": 0.0, "end": 5.0,
                 "graphic": {"template": "unknown_tpl"}},
                {"id": "b02", "intent": "cta", "start": 5.0, "end": 10.0},
            ],
        }
        errs = ep.validate_plan(plan, templates={"known"})
        self.assertTrue(any("plantilla gráfica" in e for e in errs))

    def test_graphic_outside_beat(self) -> None:
        plan = {
            **_VALID_PLAN,
            "beats": [
                {"id": "b01", "intent": "hook", "start": 0.0, "end": 5.0,
                 "graphic": {"template": "t1", "start": 8.0}},
                {"id": "b02", "intent": "cta", "start": 5.0, "end": 10.0},
            ],
        }
        errs = ep.validate_plan(plan, templates={"t1"})
        self.assertTrue(any("después del beat" in e for e in errs))

    def test_duration_outside_target(self) -> None:
        plan = {
            **_VALID_PLAN,
            "targetDurationSec": [5, 10],
            "beats": [
                {"id": "b01", "intent": "hook", "start": 0.0, "end": 20.0},
            ],
        }
        errs = ep.validate_plan(plan, [])
        self.assertTrue(any("fuera del objetivo" in e for e in errs))

    def test_never_raises_on_malformed(self) -> None:
        for bad in [None, 42, "text", {"beats": [None]}]:
            try:
                ep.validate_plan(bad, [])
            except Exception as exc:
                self.fail(f"validate_plan raised {exc!r} on {bad!r}")


# ---------------------------------------------------------------------------
# Edit plan — hashing, approval
# ---------------------------------------------------------------------------

class TestEditPlanApproval(unittest.TestCase):
    def test_plan_hash_deterministic(self) -> None:
        h1 = ep.plan_hash(_VALID_PLAN)
        h2 = ep.plan_hash(_VALID_PLAN)
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)

    def test_plan_hash_ignores_approval_status(self) -> None:
        h1 = ep.plan_hash(_VALID_PLAN)
        approved = ep.approve(_VALID_PLAN, "tester")
        h2 = ep.plan_hash(approved)
        self.assertEqual(h1, h2)

    def test_approve_returns_new_dict(self) -> None:
        original = dict(_VALID_PLAN)
        approved = ep.approve(original, "Usuario")
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["approval"]["by"], "Usuario")
        self.assertIn("at", approved["approval"])
        self.assertIn("hash", approved["approval"])
        self.assertNotIn("status", original)
        self.assertNotIn("approval", original)

    def test_approve_blank_raises(self) -> None:
        with self.assertRaises(ValueError):
            ep.approve(_VALID_PLAN, "")
        with self.assertRaises(ValueError):
            ep.approve(_VALID_PLAN, "   ")

    def test_is_approved_true(self) -> None:
        approved = ep.approve(_VALID_PLAN, "tester")
        self.assertTrue(ep.is_approved(approved))

    def test_is_approved_no_status(self) -> None:
        self.assertFalse(ep.is_approved(_VALID_PLAN))

    def test_is_approved_wrong_status(self) -> None:
        plan = {**_VALID_PLAN, "status": "draft"}
        self.assertFalse(ep.is_approved(plan))

    def test_edit_invalidates_approval(self) -> None:
        approved = ep.approve(_VALID_PLAN, "tester")
        self.assertTrue(ep.is_approved(approved))
        modified = {**approved, "title": "Changed"}
        self.assertFalse(ep.is_approved(modified))

    def test_tampered_hash(self) -> None:
        approved = ep.approve(_VALID_PLAN, "tester")
        approved["approval"]["hash"] = "0" * 64
        self.assertFalse(ep.is_approved(approved))

    def test_require_approved_passes(self) -> None:
        approved = ep.approve(_VALID_PLAN, "tester")
        ep.require_approved(approved)  # does not raise

    def test_require_approved_raises(self) -> None:
        with self.assertRaises(PermissionError) as ctx:
            ep.require_approved(_VALID_PLAN)
        self.assertIn("aprobado", str(ctx.exception))

    def test_is_approved_handles_non_dict(self) -> None:
        self.assertFalse(ep.is_approved(None))
        self.assertFalse(ep.is_approved("string"))


if __name__ == "__main__":
    unittest.main()
