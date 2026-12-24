"""Scene specs: anchors, validation, repetition, segment cache keys. No browser, no network."""

from __future__ import annotations

import copy
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reels_craft_mcp import scene3d as s3

WORDS = [{"word": w, "start": a, "end": a + 0.3} for a, w in
         [(0.0, "One"), (0.5, "idea,"), (1.0, "AI-native"), (2.0, "goes."), (4.0, "Another"), (5.0, "idea"), (6.0, "goes."), (9.0, "Canción")]]


def obj(**extra):
    return {"type": "block", "pos": [0, 0, 3], "enter": {"move": "drop", "at": {"word": "idea"}}, **extra}


class Anchors(unittest.TestCase):
    def test_words_phrases_and_offsets(self):
        t = lambda v: s3.resolve_time(v, WORDS, 10)  # noqa: E731
        self.assertEqual(t({"word": "idea"}), 0.5)
        self.assertEqual(t({"word": "Idea", "occurrence": 2, "offset": 0.1}), 5.1)
        self.assertEqual(t({"word": "another idea", "edge": "end"}), 5.3)
        self.assertEqual(t({"word": "native"}), 1.0)
        self.assertEqual(t({"word": "cancion"}), 9.0)
        self.assertEqual((t("start"), t("end"), t(3)), (0.0, 10.0, 3.0))

    def test_clear_errors(self):
        with self.assertRaisesRegex(s3.SceneError, "«ideas» no aparece.*«idea»"):
            s3.resolve_time({"word": "ideas"}, WORDS, 10)
        with self.assertRaisesRegex(s3.SceneError, "aparece 2 .* se pidió la 3"):
            s3.resolve_time({"word": "goes", "occurrence": 3}, WORDS, 10)
        for bad in (True, None, "idea", {"word": "idea", "occurrence": 0}, {"word": "idea", "ofset": 1}, float("nan")):
            with self.assertRaises(s3.SceneError):
                s3.resolve_time(bad, WORDS, 10)

    def test_all_missing_words_are_reported_together(self):
        with self.assertRaises(s3.SceneError) as ctx:
            s3.resolve_spec({"objects": [obj(enter={"move": "pop", "at": {"word": "zebra"}})], "acts": [{"at": {"word": "lion"}}]}, WORDS, 10)
        self.assertEqual(len(ctx.exception.errors), 2)
        self.assertIn("objects[0].enter.at", str(ctx.exception))

    def test_a_new_cut_moves_the_scene(self):
        later = [{**w, "start": w["start"] + 1, "end": w["end"] + 1} for w in WORDS]
        spec = {"objects": [obj()]}
        self.assertEqual(s3.resolve_spec(spec, later, 11)["objects"][0]["enter"]["at"], s3.resolve_spec(spec, WORDS, 10)["objects"][0]["enter"]["at"] + 1)


class Validation(unittest.TestCase):
    def test_unknown_names_and_shapes(self):
        errors = "\n".join(s3.validate_spec({"objects": [obj(type="dragon"), obj(enter={"move": "teleport", "at": 1}), obj(pos=[1, 2]), obj(tracks={"value": {"to": 1}})], "acts": [{"at": 0, "wall": "red"}]}))
        for text in ("'dragon'", "'teleport'", '"pos"', "tracks.value", "acts[0].wall"):
            self.assertIn(text, errors)

    def test_project_module_allows_new_names(self):
        self.assertEqual(s3.validate_spec({"module": "extra.js", "objects": [obj(type="dragon")]}), [])

    def test_paths_stay_inside_the_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("../secret", "/etc", "missing"):
                self.assertTrue(s3.validate_spec({"presenter": {"frames": bad}}, Path(tmp)), bad)

    def test_exit_before_enter(self):
        with self.assertRaisesRegex(s3.SceneError, "antes de entrar"):
            s3.resolve_spec({"objects": [obj(exit={"move": "pop", "at": 0.1})]}, WORDS, 10)

    def test_python_catalogue_matches_the_library(self):
        lib = s3.TOOL_DIR / "lib"
        body = (lib / "objects.js").read_text(encoding="utf-8").split("export const objects = {")[1].split("\n};")[0]
        extra = {n for f in ("type3d.js", "vehicles.js") for n in re.findall(r"^export function (\w+)\(p\)", (lib / f).read_text(encoding="utf-8"), re.M)}  # registered next to objects.js
        self.assertEqual(set(re.findall(r"^  (\w+)\(", body, re.M)) | extra, set(s3.OBJECTS))
        moves = (lib / "moves.js").read_text(encoding="utf-8")
        for name, names in (("enter", s3.ENTER), ("exit", s3.EXIT), ("action", s3.ACTION)):
            block = moves.split(f"export const {name} = {{")[1].split("\n};")[0]
            self.assertEqual(set(re.findall(r"^  (\w+)\(", block, re.M)), set(names), name)


class Resolution(unittest.TestCase):
    def test_repeat_tracks_and_inheritance(self):
        r = s3.resolve_spec({"acts": [{"at": 5, "floor": "#111111"}, {"at": 0, "wall": "#222222"}],
                             "objects": [obj(id="a", repeat={"count": 3, "step": [1, 0, 0], "stagger": 0.1, "colors": ["#111111", "#222222"]}, tracks={"value": {"from": 0, "to": 1, "at": 2, "dur": 1}}, impact=0.1)]}, WORDS, 10)
        self.assertEqual([o["pos"][0] for o in r["objects"]], [0, 1, 2])
        self.assertEqual([o["enter"]["at"] for o in r["objects"]], [0.5, 0.6, 0.7])
        self.assertEqual(r["objects"][2]["params"]["color"], "#111111")
        self.assertEqual(r["objects"][0]["tracks"]["value"][1], {"at": 2.0, "value": 1, "ease": 1})
        self.assertEqual(r["acts"][1]["wall"], "#222222")
        self.assertEqual(len(r["impacts"]), 3)

    def test_pages_automatic_and_written(self):
        auto = s3.word_pages({}, WORDS, 10)
        self.assertEqual(" ".join(" ".join(p["lines"]) for p in auto), " ".join(w["word"] for w in WORDS).upper())
        self.assertTrue(all(p["at"] < p["until"] for p in auto))
        own = s3.word_pages({"pages": ["idea,|AI-native", "another idea"]}, WORDS, 10)
        self.assertEqual([p["at"] for p in own], [0.5, 4.0])
        self.assertEqual(own[0]["lines"], ["IDEA,", "AI-NATIVE"])
        with self.assertRaisesRegex(s3.SceneError, r"pages\[1\]"):
            s3.word_pages({"pages": ["another", "one"]}, WORDS, 10)

    def test_input_is_not_modified(self):
        spec = {"objects": [obj(repeat={"count": 2})], "words": {}}
        before = copy.deepcopy(spec)
        s3.resolve_spec(spec, WORDS, 10)
        self.assertEqual(spec, before)


class Extras(unittest.TestCase):
    """Blows, lamps, written sounds, gestures of the presenter and texts that change."""

    SPEC = {
        "version": 1,
        "objects": [obj(params={"text": [{"at": {"word": "One"}, "text": "1"}, {"at": {"word": "Another"}, "text": "2"}]}, impact=0.1)],
        "impacts": [{"at": {"word": "goes"}, "strength": 0.2}],
        "lamps": [{"pos": [0, 0, 5], "keys": [{"at": {"word": "goes"}, "value": 60, "ease": 0}, {"at": "start", "value": 0}]}],
        "presenter": {"poses": [{"at": "start"}], "actions": [{"move": "recoil", "at": {"word": "goes"}}]},
        "sounds": {"cues": [{"at": {"word": "Another"}, "sound": "thud", "gain": 0.4}]},
    }

    def test_every_moment_is_anchored_to_words(self):
        r = s3.resolve_spec(self.SPEC, WORDS, 10)
        self.assertEqual([k["at"] for k in r["objects"][0]["params"]["text"]], [0.0, 4.0])
        self.assertEqual(r["impacts"], [[0.5, 0.1], [2.0, 0.2]])
        self.assertEqual([k["at"] for k in r["lamps"][0]["keys"]], [0.0, 2.0])
        self.assertEqual((r["presenter"]["actions"][0]["at"], r["sounds"]["cues"][0]["at"]), (2.0, 4.0))

    def test_mistakes_are_named(self):
        for change, message in (
            ({"impacts": [{"strength": 1}]}, "impacts"), ({"lamps": [{"pos": [1]}]}, "lamps"),
            ({"sounds": {"cues": [{"at": 0, "sound": "boom"}]}}, "sounds.cues"), ({"presenter": {"actions": [{"at": 0, "move": "dance"}]}}, "presenter.actions"),
            ({"camera": {"keys": [{"at": 0, "curve": "zigzag"}]}}, "curve"),
        ):
            self.assertTrue(any(message in e for e in s3.validate_spec({**self.SPEC, **change})), change)
        self.assertEqual(s3.validate_spec(self.SPEC), [])

    def test_a_lamp_keeps_its_light_in_later_segments(self):
        late = s3.segment_spec(s3.resolve_spec(self.SPEC, WORDS, 10), 8, 10)
        self.assertEqual(late["lamps"][0]["keys"][-1]["value"], 60)
        self.assertEqual(late["presenter"]["actions"], [])


class Cache(unittest.TestCase):
    def keys(self, spec, root=Path("."), **kw):
        return [s["key"] for s in s3.plan_segments(s3.resolve_spec(spec, WORDS, 10), root, **{"mode": "preview", "scale": 0.5, "lib": "x", **kw})]

    def changed(self, a, b):
        return [i for i, (x, y) in enumerate(zip(self.keys(a), self.keys(b))) if x != y]

    def test_only_touched_segments_change(self):
        base = {"acts": [{"at": 0, "wall": "#111111"}], "objects": [obj(exit={"move": "pop", "at": 2.5}), obj(enter={"move": "drop", "at": 7})], "words": {}}
        self.assertEqual(len(self.keys(base)), 5)
        self.assertEqual(self.keys(base), self.keys(copy.deepcopy(base)))
        first = copy.deepcopy(base)
        first["objects"][0]["params"] = {"color": "#ABCDEF"}
        self.assertEqual(self.changed(base, first), [0, 1])
        late = copy.deepcopy(base)
        late["objects"][1]["pos"] = [1, 0, 3]
        self.assertEqual(self.changed(base, late), [3, 4])
        act = copy.deepcopy(base)
        act["acts"].append({"at": 8.5, "wall": "#222222"})
        self.assertEqual(self.changed(base, act)[0], 4)

    def test_render_settings_are_part_of_the_key(self):
        spec = {"objects": [obj()]}
        for kw in ({"scale": 1.0}, {"mode": "final"}, {"gl": "gpu"}, {"lib": "y"}):
            self.assertNotEqual(self.keys(spec)[0], self.keys(spec, **kw)[0], kw)

    def test_replacing_one_presenter_frame_touches_one_segment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "me").mkdir()
            for i in range(300):
                (root / "me" / f"{i:04d}.webp").write_bytes(str(i).encode())
            spec = {"presenter": {"frames": "me"}}
            a = self.keys(spec, root)
            (root / "me" / "0130.webp").write_bytes(b"new")
            self.assertEqual([i for i, (x, y) in enumerate(zip(a, self.keys(spec, root))) if x != y], [2])

    def test_second_render_reuses_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            calls = []

            def run(job, work, done):
                calls.append(len(job["segments"]))
                for s in job["segments"]:
                    (Path(job["out"]) / s["key"]).mkdir(parents=True)
                    done({"segment": s["key"]})

            with mock.patch.object(s3, "_run", run), mock.patch.object(s3, "_encode", lambda f, n, t, fps: t.write_bytes(b"v")), mock.patch.object(s3, "_ffmpeg", lambda *a: None):
                spec = {"objects": [obj(exit={"move": "pop", "at": 2.5})]}
                first = s3.render_scene(Path(tmp), spec, WORDS, 10, out)
                again = s3.render_scene(Path(tmp), spec, WORDS, 10, out)
                spec["objects"][0]["pos"] = [1, 0, 3]
                fix = s3.render_scene(Path(tmp), spec, WORDS, 10, out)
            self.assertEqual((first["rendered"], again["rendered"], fix["rendered"]), (5, 0, 2))
            self.assertEqual(calls, [5, 2])
            self.assertEqual(len(list((out / "cache" / "preview").glob("*.mp4"))), 5)


class Environment(unittest.TestCase):
    def test_browser_is_configurable_and_never_guessed(self):
        with tempfile.NamedTemporaryFile() as f, mock.patch.dict("os.environ", {"REELS_CHROME": f.name}):
            self.assertEqual(s3.find_chrome(), f.name)
        with mock.patch.dict("os.environ", {"REELS_CHROME": "/no/such/browser"}):
            self.assertIsNone(s3.find_chrome())
            self.assertTrue(any("REELS_CHROME" in m for m in s3.requirements()))


if __name__ == "__main__":
    unittest.main()
