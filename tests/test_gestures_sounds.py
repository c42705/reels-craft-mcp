"""Moments that follow the hand, and the sound library."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reels_craft_mcp import creative_index, gestures, presenter_fx as fx, sfx_library as sfx, techniques  # noqa: E402

WORDS = [{"word": "discard", "start": 32.8, "end": 33.1}, {"word": "drama", "start": 33.4, "end": 33.9}]
SWIPE = {"start": 33.5, "peak": 33.6, "end": 33.8, "from": [0.55, 0.8], "to": [0.82, 0.63], "size": 0.4, "speed": 2.0, "direction": "up-right", "fingers": 4}
SMALL = {**SWIPE, "peak": 33.4, "size": 0.12, "speed": 1.0}
PILE = {"technique": "overload", "items": list("abcd"), "on": 0.2, "until": 1.5, "clearOn": {"word": "drama", "gesture": True}}


class Gestures(unittest.TestCase):
    def test_offset_counts_from_the_gesture(self):
        at = lambda **k: gestures.bind({"on": {"word": "drama", "gesture": True, **k}}, WORDS, [SMALL, SWIPE], 31.0, 35.0)["on"]  # noqa: E731
        self.assertAlmostEqual(at(offset=0.5), at() + 0.5, places=3)

    def test_moment_follows_the_strongest_hand_near_the_word(self):
        out = fx.resolve(PILE, WORDS, 31.0, 35.0, [SMALL, SWIPE])
        self.assertAlmostEqual(out["clearOn"], 2.6, places=2)
        dx, dy = out["clearOnWay"]
        self.assertGreater(dx, 0)
        self.assertLess(dy, 0)
        self.assertEqual(fx.validate({k: v for k, v in out.items() if k != "duration"}), [])

    def test_missing_gesture_is_explained(self):
        with self.assertRaisesRegex(ValueError, "gesto de la mano"):
            fx.resolve(PILE, WORDS, 31.0, 35.0, [])

    def test_gestures_move_with_the_cuts_and_the_crop(self):
        manifest = {"source": {"mediaInfo": {"width": 1080, "height": 1920}}, "gestures": {"gestures": [SWIPE]},
                    "segments": [{"start": 0.0, "end": 2.0, "sourceStart": 32.0, "sourceEnd": 34.0}]}
        self.assertAlmostEqual(gestures.on_timeline(manifest)[0]["peak"], 1.6)
        self.assertEqual(gestures.on_timeline(manifest)[0]["from"], [0.55, 0.8])
        manifest["segments"][0].update(sourceStart=40.0, sourceEnd=42.0)
        self.assertEqual(gestures.on_timeline(manifest), [])


class Sounds(unittest.TestCase):
    def test_every_named_sound_exists(self):
        for when, names in sfx.MOMENTS.values():
            self.assertTrue(when)
            for name in names:
                self.assertTrue((sfx.LIBRARY / f"{sfx.sounds()[name]['name']}.mp3").is_file(), name)

    def test_every_technique_sounds(self):
        rows = [{"text": "a", "label": "a", "value": 1, "on": t} for t in (0.5, 1.5, 2.5)]
        for name in fx.TECHNIQUES:
            p = {"technique": name, "text": "AB", "mark": "strike", "on": 0.5, "until": 1.5, "markOn": 1, "breakOn": 1, "left": {"on": 0}, "right": {"on": 1}}
            p["scenes" if name == "backdrop" else "items"] = rows
            self.assertTrue(all(m in sfx.MOMENTS for _, m in fx.cues(p)), name)
            self.assertTrue(fx.cues(p), name)

    def test_the_hit_falls_on_the_moment(self):
        for c in sfx.lay_out([(5.0, "tension"), (5.05, "golpe"), (7.0, "reverse-cymbal-crash"), (7.6, "golpe")], "p"):
            self.assertAlmostEqual(c["start"] + sfx.sounds()[c["name"]]["hit"] - c["in"], c["hit"], places=2)
        clips = sfx.lay_out([(0.1, "paper-crumple"), (0.5, "golpe"), (1.0, "papel")], "p")
        self.assertTrue(all(a["end"] <= b["start"] + 1e-6 for a, b in zip(clips, clips[1:])))

    def test_projects_sound_different_but_stable(self):
        self.assertEqual(sfx.pick("tarjeta", "a")["name"], sfx.pick("tarjeta", "a")["name"])
        self.assertGreater(len({sfx.pick("tarjeta", str(i))["name"] for i in range(20)}), 2)

    def test_plan_sounds_are_checked(self):
        self.assertIsNone(sfx.check([{"sound": "golpe", "at": 1}]))
        self.assertIn("no existe", sfx.check([{"sound": "nada", "at": 1}]))


class CreativeIndex(unittest.TestCase):
    def test_search_without_arguments_returns_the_map(self):
        out = creative_index.search()
        self.assertEqual(out["total"], len(creative_index.load()))
        self.assertEqual(sum(len(titles) for titles in out["categories"].values()), out["total"])

    def test_entries_point_to_tools_that_exist(self):
        others = {"scene", "broll", "sfx", "captions", "corte", "guion", "nuevo", "title", "list", "counter", "comparison", "steps", "callout"}
        for e in creative_index.load():
            kind, _, technique = e["con"].partition(":")
            self.assertTrue(technique in fx.TECHNIQUES if kind == "presenter" else technique in techniques.catalog() if kind == "creative" else kind in others, e["con"])
            self.assertEqual(e["hoy"] == "nuevo", e["con"] == "nuevo", e["tecnica"])
            self.assertTrue(e["cuando"] and e["senales"] and e["fuentes"])

    def test_script_lines_reach_the_right_technique(self):
        for said, tool in (("commitment evaporates", "presenter:shatter"), ("discard fast, without drama", "presenter:overload"),
                           ("the cost isn't research, it's the rework", "presenter:marker"), ("sales grew from 10 to 40 percent", "presenter:panel"), ("tres pasos para lanzar", "steps")):
            self.assertIn(tool, [r["con"] for r in creative_index.search(said, limit=5)["results"]], said)

    def test_approved_techniques_are_marked_and_found(self):
        for e in creative_index.load():
            self.assertEqual(bool(e.get("aprobada")), e["con"].startswith("creative:"), e["tecnica"])
        for said, tool in (("We have clients in Mexico, Spain and Colombia", "creative:world_map"), ("Revenue grew 40 percent last year", "creative:chart"),
                           ("First you collect, then you filter, finally you decide", "creative:flow"), ("Comment GUIDE and I'll send you the link", "creative:cta_button")):
            self.assertIn(tool, [r["con"] for r in creative_index.search(said, limit=5)["results"] if r["aprobada"]], said)

    def test_search_by_what_is_said(self):
        found = creative_index.search("before we had ten tools, after we had one")["results"]
        self.assertTrue({"comparison", "presenter:shoulder"} & {r["con"] for r in found})
        first = found[0]["tecnica"]
        self.assertNotIn(first, [r["tecnica"] for r in creative_index.search("before we had ten tools, after we had one", avoid=[first])["results"]])
        self.assertFalse([r for r in creative_index.search("mapa ruta país", limit=30)["results"] if r["hoy"] == "nuevo"])
        self.assertIn("creative:world_map", [r["con"] for r in creative_index.search("mapa ruta país")["results"]])
        self.assertEqual(creative_index.search("the hand throws it away, discard")["results"][0]["hoy"], "listo")


if __name__ == "__main__":
    unittest.main()
