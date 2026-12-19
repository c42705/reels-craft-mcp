"""Unit tests for creative_direction: validation, similarity and sibling scan."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import creative_direction as cd
from reels_craft_mcp import edit_plan as ep
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp.tools_reel import _save_plan

# ---------------------------------------------------------------------------
# Reusable fixtures
# ---------------------------------------------------------------------------

BEAT_IDS = ["b01", "b02", "b03", "b04"]


def make_creative(resource: str = "kinetic_type", palette=("#111111", "#B2DD4C")) -> dict:
    return {
        "concept": {"topic": "contratar diseñadores UX", "title": "El engranaje", "metaphor": "una máquina que encaja", "why": "Claro"},
        "palette": list(palette),
        "alternatives": [
            {"title": "Pizarra", "uses3d": False, "whyNot": "muy escolar"},
            {"title": "Maqueta 3D", "uses3d": True, "whyNot": "caro de render"},
        ],
        "beats": [
            {"beatId": "b01", "resource": resource, "why": "gancho visual"},
            {"beatId": "b02", "resource": "broll", "why": "personas"},
            {"beatId": "b03", "resource": "infographic", "why": "proceso"},
            {"beatId": "b04", "resource": "presenter", "why": "cierre íntimo"},
        ],
    }


def make_plan(creative=None) -> dict:
    plan = {
        "title": "Cómo funciona la IA",
        "mode": "raw",
        "style": "educativo",
        "targetDurationSec": [30, 60],
        "hookVariants": ["La IA en 60s", "¿Sabes cómo funciona?", "Te lo explico"],
        "beats": [
            {"id": "b01", "intent": "hook", "start": 0.0, "end": 5.0, "text": "Hook"},
            {"id": "b02", "intent": "context", "start": 5.0, "end": 15.0, "text": "Context"},
            {"id": "b03", "intent": "point", "start": 15.0, "end": 25.0, "text": "Point"},
            {"id": "b04", "intent": "cta", "start": 25.0, "end": 35.0, "text": "CTA"},
        ],
    }
    if creative is not None:
        plan["creative"] = creative
    return plan


class TestValidateCreative(unittest.TestCase):
    def test_valid_passes(self) -> None:
        self.assertEqual(cd.validate_creative(make_creative(), BEAT_IDS), [])

    def test_not_dict(self) -> None:
        self.assertEqual(
            cd.validate_creative(None, BEAT_IDS), ["El campo 'creative' debe ser un diccionario."]
        )

    def test_title_and_why_non_empty(self) -> None:
        c = make_creative()
        c["concept"]["title"] = "   "
        c["concept"]["why"] = ""
        errs = cd.validate_creative(c, BEAT_IDS)
        self.assertTrue(any("title" in e for e in errs))
        self.assertTrue(any("why" in e for e in errs))

    def test_at_least_one_alternative(self) -> None:
        c = make_creative()
        c["alternatives"] = []
        self.assertTrue(any("alternativa" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_3d_requires_a_non_3d_alternative(self) -> None:
        c = make_creative(resource="3d")
        c["alternatives"] = [{"title": "A", "uses3d": True, "whyNot": "x"}]
        errs = cd.validate_creative(c, BEAT_IDS)
        self.assertTrue(any("único recurso" in e for e in errs))

    def test_all_3d_chosen_alts_not_3d_ok(self) -> None:
        c = make_creative(resource="3d")
        # keeps one non-3d alternative -> valid
        self.assertEqual(cd.validate_creative(c, BEAT_IDS), [])

    def test_beat_id_not_in_plan(self) -> None:
        c = make_creative()
        c["beats"][0]["beatId"] = "b99"
        self.assertTrue(any("no existe" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_duplicate_beat_id(self) -> None:
        c = make_creative()
        c["beats"][1]["beatId"] = "b01"
        self.assertTrue(any("duplicado" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_missing_beat_coverage(self) -> None:
        c = make_creative()
        c["beats"] = c["beats"][:1]
        self.assertTrue(any("Falta la decisión" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_invalid_resource(self) -> None:
        c = make_creative()
        c["beats"][0]["resource"] = "fireworks"
        self.assertTrue(any("resource" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_beat_why_empty(self) -> None:
        c = make_creative()
        c["beats"][0]["why"] = ""
        self.assertTrue(any("why" in e for e in cd.validate_creative(c, BEAT_IDS)))

    def test_palette_invalid_hex(self) -> None:
        c = make_creative()
        c["palette"] = ["#B2DD4C", "notacolor", "#12345"]
        errs = cd.validate_creative(c, BEAT_IDS)
        self.assertTrue(any("#RRGGBB" in e for e in errs))

    def test_never_raises(self) -> None:
        for bad in [None, 3, "x", {"beats": "nope", "alternatives": None, "palette": None}]:
            try:
                cd.validate_creative(bad, BEAT_IDS)
            except Exception as exc:
                self.fail(f"raised {exc!r}")


class TestOptionalCreativeKey(unittest.TestCase):
    def test_plan_without_creative_stays_valid(self) -> None:
        self.assertEqual(ep.validate_plan(make_plan(), set()), [])

    def test_plan_with_creative_passes(self) -> None:
        self.assertEqual(ep.validate_plan(make_plan(make_creative()), set()), [])

    def test_plan_with_bad_creative_fails(self) -> None:
        c = make_creative()
        c["beats"][0]["resource"] = "nope"
        errs = ep.validate_plan(make_plan(c), set())
        self.assertTrue(any("resource" in e for e in errs))


class TestSimilarity(unittest.TestCase):
    def test_same_is_one(self) -> None:
        self.assertAlmostEqual(cd.similarity(make_creative(), make_creative()), 1.0)

    def test_different_is_low(self) -> None:
        a = make_creative(resource="kinetic_type", palette=("#000000", "#111111"))
        b = make_creative(resource="presenter", palette=("#aa0000", "#00aa00"))
        b["concept"]["metaphor"] = "un jardín tranquilo"
        self.assertLess(cd.similarity(a, b), 0.6)

    def test_green_is_ignored(self) -> None:
        a = make_creative(palette=("#B2DD4C", "#FF0000"))
        b = make_creative(palette=("#B2DD4C", "#B2DD4C", "#FF0000"))
        # same non-green palette, same metaphor, same resources -> 1.0
        self.assertEqual(cd.similarity(a, b), 1.0)

    def test_deterministic(self) -> None:
        a, b = make_creative(), make_creative()
        self.assertEqual(cd.similarity(a, b), cd.similarity(a, b))

    def test_range(self) -> None:
        for other in [make_creative(), make_creative(resource="3d")]:
            s = cd.similarity(make_creative(), other)
            self.assertTrue(0.0 <= s <= 1.0)


class TestSimilarProjects(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _init(self, slug: str) -> Path:
        res = pm.init_project(slug, mode="raw", projects_dir=str(self.root))
        return Path(res["projectRoot"])

    def test_sibling_similar_and_broken_files_skipped(self) -> None:
        main = self._init("main")
        # Similar sibling with the same creative
        sim = self._init("similar")
        creative = make_creative()
        man = pm.load_manifest(sim)
        man["editPlan"]["creative"] = creative
        pm.save_manifest(sim, man)
        # Broken sibling: no edit_manifest.json (or invalid JSON)
        broken = self.root / "broken"
        broken.mkdir()
        (broken / "edit_manifest.json").write_text("{not json", encoding="utf-8")

        results = cd.similar_projects(creative, main)
        self.assertIn(sim.name, [r["project"] for r in results])
        self.assertNotIn(main.name, [r["project"] for r in results])
        self.assertNotIn(broken.name, [r["project"] for r in results])

    def test_skips_self_and_none_when_no_sibling_creative(self) -> None:
        main = self._init("solo")
        results = cd.similar_projects(make_creative(), main)
        self.assertEqual(results, [])


class TestSavePlanWarnings(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        res = pm.init_project("warn", mode="raw", projects_dir=str(self.root))
        self.proj = Path(res["projectRoot"])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_missing_creative_warns_but_does_not_block(self) -> None:
        res = _save_plan({"projectDir": str(self.proj), "plan": make_plan()})
        self.assertTrue(res["ok"])
        self.assertTrue(any("creative" in w for w in res["warnings"]))

    def test_similar_sibling_warns(self) -> None:
        other = pm.init_project("other", mode="raw", projects_dir=str(self.root))
        other_root = Path(other["projectRoot"])
        creative = make_creative()
        man = pm.load_manifest(other_root)
        man["editPlan"]["creative"] = creative
        pm.save_manifest(other_root, man)
        res = _save_plan({"projectDir": str(self.proj), "plan": make_plan(creative)})
        self.assertTrue(res["ok"])
        self.assertTrue(any("se parece" in w for w in res["warnings"]))

    def test_valid_creative_no_warnings(self) -> None:
        res = _save_plan({"projectDir": str(self.proj), "plan": make_plan(make_creative())})
        self.assertTrue(res["ok"])
        self.assertNotIn("warnings", res)


class MalformedSiblingTests(unittest.TestCase):
    def test_incomplete_sibling_data_never_raises(self) -> None:
        import json
        import tempfile
        from pathlib import Path

        from reels_craft_mcp.creative_direction import similar_projects

        mine = {"concept": {"metaphor": "x"}, "palette": [], "beats": [{"beatId": "b1", "resource": "broll"}]}
        with tempfile.TemporaryDirectory() as tmp:
            for name, plan in (("me", {}), ("a", ["not a dict"]), ("b", {"creative": {"beats": [{"beatId": "b1"}]}})):
                (Path(tmp) / name).mkdir()
                (Path(tmp) / name / "edit_manifest.json").write_text(json.dumps({"editPlan": plan}), encoding="utf-8")
            self.assertEqual(similar_projects(mine, Path(tmp) / "me"), [])


class TestTechniqueChoice(unittest.TestCase):
    """The rule of the creative director: every technique has a reason and videos do not repeat each other."""

    def plan(self, *names, creative=None):
        plan = make_plan(creative)
        for beat, name in zip(plan["beats"], names):
            if name:
                family, technique = name.split(":")
                beat["graphic"] = {"template": family, "params": {"technique": technique}}
        return plan

    def test_a_full_screen_technique_needs_its_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocking, _ = cd.review_techniques(self.plan("creative:chart"), tmp)
            self.assertIn("b01 (creative:chart)", blocking[0])
            self.assertEqual(cd.review_techniques(self.plan("creative:chart", creative=make_creative()), tmp)[0], [])
            self.assertEqual(cd.review_techniques(self.plan("presenter:marker"), tmp), ([], []))

    def test_the_topic_is_required_and_broll_needs_its_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            creative = make_creative()
            plan = self.plan("creative:chart", creative=creative)
            del creative["concept"]["topic"]
            self.assertIn("concept.topic", cd.review_techniques(plan, tmp)[0][0])
            creative["concept"]["topic"] = "UX"
            creative["beats"] = [b for b in creative["beats"] if b["beatId"] != "b02"]
            plan["beats"][1]["broll"] = {"path": "team.mp4"}
            self.assertIn("b02 (B-roll)", cd.review_techniques(plan, tmp)[0][0])

    def test_repetition_and_long_runs_are_advised(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.plan("creative:chart", "creative:flow", "creative:chart", creative=make_creative())
            advice = " ".join(cd.review_techniques(run, tmp)[1])
            self.assertIn("se repite en b01, b03", advice)
            self.assertIn("3 técnicas de pantalla completa seguidas", advice)
            spaced = self.plan("creative:chart", "creative:flow", None, "creative:chat", creative=make_creative())
            self.assertEqual(cd.review_techniques(spaced, tmp)[1], [])

    def test_other_videos_are_remembered(self):
        with tempfile.TemporaryDirectory() as tmp:
            me, other, broken = (Path(tmp) / n for n in ("me", "other", "broken"))
            for d in (me, other, broken):
                d.mkdir()
            (other / "edit_manifest.json").write_text(json.dumps({"editPlan": self.plan("creative:chart")}))
            (broken / "edit_manifest.json").write_text("{")
            advice = cd.review_techniques(self.plan("creative:chart", "creative:flow", creative=make_creative()), me)[1]
            self.assertEqual(advice, ["El proyecto other ya usa creative:chart"])


if __name__ == "__main__":
    unittest.main()
