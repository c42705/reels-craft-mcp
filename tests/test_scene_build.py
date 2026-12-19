"""3D integration: spans, approval, wall words, timeline tracks, cutout resume, sound. No browser, no FilmCraft."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import numpy as np

from reels_craft_mcp import edit_plan, presenter_cutout, reel_qa, scene3d, scene_build, scene_sfx, scene_text, timeline, tools_reel
from reels_craft_mcp import project_manager as pm

SAID = "hola esto es una base de datos que cae sobre la mesa y se rompe".split()
WORDS = [{"word": w, "start": round(0.2 + i * 0.5, 2), "end": round(0.6 + i * 0.5, 2)} for i, w in enumerate(SAID)]
SCENE = {
    "acts": [{"at": "start", "wall": "#223344"}],
    "words": {"pages": ["base de datos", "cae|sobre la mesa"]},
    "objects": [{"type": "block", "enter": {"move": "drop", "at": {"word": "base"}}, "exit": {"move": "trap", "at": {"word": "mesa"}}, "impact": 1}],
}


def make_plan(**extra) -> dict:
    return {
        "title": "Prueba", "mode": "raw", "style": "educativo", "targetDurationSec": [5, 10], "hookVariants": ["a", "b", "c"],
        "beats": [
            {"id": "b01", "intent": "hook", "start": 0.0, "end": 1.6}, {"id": "b02", "intent": "point", "start": 1.6, "end": 4.6},
            {"id": "b03", "intent": "point", "start": 4.6, "end": 6.0}, {"id": "b04", "intent": "cta", "start": 6.0, "end": 8.0},
        ],
        **extra,
    }


def creative(**resources) -> dict:
    return {
        "concept": {"title": "Mesa", "metaphor": "una mesa que no aguanta", "why": "el guion habla de peso"}, "palette": ["#223344", "#B2DD4C"],
        "alternatives": [{"title": "Cocina", "uses3d": False, "whyNot": "menos claro"}, {"title": "Puerto", "uses3d": False, "whyNot": "más lejano"}],
        "beats": [{"beatId": f"b{i:02d}", "resource": resources.get(f"b{i:02d}", "presenter"), "why": "lo pide el guion"} for i in range(1, 5)],
    }


class Project(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        pm.init_project("prueba", project_dir=str(self.root))
        (self.root / "01_source" / "src.mp4").write_bytes(b"video")
        (self.root / "02_audio" / "voice.wav").write_bytes(b"voz")

    def save(self, plan: dict, approved: bool = True) -> dict:
        m = pm.load_manifest(self.root)
        m.update(words=WORDS, source={"relativePath": "01_source/src.mp4", "path": "x"}, audio={"voiceCleanFull": "02_audio/voice.wav"}, segments=[
            {"id": "s1", "start": 0.0, "end": 4.0, "sourceStart": 0.0, "sourceEnd": 4.0, "text": "uno"}, {"id": "s2", "start": 4.0, "end": 8.0, "sourceStart": 4.0, "sourceEnd": 8.0, "text": "dos"}],
            retakes=[{"id": "r1", "sourceStart": 9.0, "sourceEnd": 10.0, "text": "otra", "supersededBy": "s2"}],
            editPlan=edit_plan.approve(plan, "Ana") if approved else plan)
        pm.save_manifest(self.root, m)
        return m

    def rendered(self) -> dict:
        """As if scene3d_render had finished."""
        m = pm.load_manifest(self.root)
        scene = scene_build.Scene(self.root, m)
        parts = []
        for n, (a, b) in enumerate(scene.spans, 1):
            videos = {k: f"04_graphics/scene3d/scene_final_{k}_{n:02d}.mov" for k in ("back", "front")}
            for rel in videos.values():
                (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
                (self.root / rel).write_bytes(rel.encode())
            parts.append({"from": a, "to": b, "videos": videos})
        (self.root / "02_audio/sfx/scene3d.wav").write_bytes(b"sfx")
        m["scene3d"] = {"fingerprint": scene.fingerprint(), "scale": 1.0, "parts": parts, "sfx": "02_audio/sfx/scene3d.wav"}
        pm.save_manifest(self.root, m)
        return m


class FakeCraft:
    """Records every command the assembler sends."""

    log: list = []

    def __init__(self, *_a, **_k) -> None:
        FakeCraft.log = []
        self.ids = 0

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def tool(self, name, args=None, timeout=None):
        self.ids += 1
        self.log.append((name, copy.deepcopy(args)))
        return {"items": [f"{Path(args['paths'][0]).name}"]}

    def run(self, command, timeout=None, **params):
        self.log.append((command, copy.deepcopy(params)))
        if command == "file.saveAs":
            Path(params["path"]).write_text("{}", encoding="utf-8")
        if command == "media.status":
            return []
        self.ids += 1
        return {"clip": self.ids, "clips": [self.ids]}


INFO = {"duration": 8.0, "width": 1080, "height": 1920, "hasAudio": True}


def assemble(root: Path) -> tuple[dict, list]:
    with patch.object(timeline, "CraftClient", FakeCraft), patch.object(timeline, "probe_media", lambda p: dict(INFO)):
        result = timeline.assemble_reel(str(root), overwrite_edited=True)
    return result, FakeCraft.log


def placed(log: list) -> dict:
    out: dict = {}
    for name, p in log:
        if name == "timeline.place":
            out.setdefault(p["track"], []).append(p)
    return out


class TestPlanAndGates(Project):
    def test_scene_is_validated_and_covered_by_the_approval(self) -> None:
        plan = make_plan(creative=creative(b02="3d"), scene3d=SCENE)
        self.assertEqual(edit_plan.validate_plan(plan, set()), [])
        self.assertTrue(any("fps" in e for e in edit_plan.validate_plan({**plan, "scene3d": {**SCENE, "fps": 24}}, set())))
        self.assertTrue(any("scene3d" in e for e in edit_plan.validate_plan({**plan, "scene3d": {"objects": [{"type": "dragón"}]}}, set())))
        done = edit_plan.approve(plan, "Ana")
        done["scene3d"] = {**SCENE, "camera": {"fov": 40}}
        self.assertFalse(edit_plan.is_approved(done))

    def test_neighbouring_beats_are_one_span(self) -> None:
        plan = make_plan(creative=creative(b02="3d", b03="3d"), scene3d=SCENE)
        self.assertEqual(scene_build.Scene(self.root, self.save(plan)).spans, [(48, 180)])
        plan = make_plan(creative=creative(b01="3d", b03="3d"), scene3d=SCENE)
        self.assertEqual(scene_build.Scene(self.root, self.save(plan)).spans, [(0, 48), (138, 180)])

    def test_final_needs_approval_and_stills_do_not(self) -> None:
        self.save(make_plan(creative=creative(b02="3d"), scene3d=SCENE), approved=False)
        with self.assertRaises(PermissionError):
            scene_build.render(str(self.root), "final")
        with self.assertRaises(ValueError):
            scene_build.render(str(self.root), "preview", 1.0)
        with patch.object(scene3d, "requirements", return_value=[]), patch.object(scene3d, "render_stills", side_effect=lambda *a, **k: [f"{t}.png" for t in a[5]]):
            got = scene_build.stills(str(self.root), [1.0, {"word": "mesa"}])
            self.assertEqual([s["t"] for s in got["stills"]], [1.0, 5.7])
            with self.assertRaises(scene_build.SceneError):
                scene_build.stills(str(self.root), [{"word": "elefante"}])

    def test_final_render_registers_layers_and_sound(self) -> None:
        self.save(make_plan(creative=creative(b02="3d"), scene3d=SCENE))

        def fake(root, spec, words, duration, out, **k):
            self.assertEqual((k["mode"], k["ranges"]), ("final", [(48, 138)]))
            videos = {}
            for layer in ("back", "front"):
                f = out / f"scene_final_{layer}_01.mov"
                f.write_bytes(b"v")
                videos[layer] = str(f)
            return {"parts": [{"from": 48, "to": 138, "videos": videos}], "segments": 3, "rendered": 3, "reused": 0, "frames": 90}

        with patch.object(scene3d, "requirements", return_value=[]), patch.object(scene3d, "render_scene", side_effect=fake), patch.object(scene_build, "_check_disk"):
            result = scene_build.render(str(self.root), "final")
        self.assertGreater(result["sounds"], 0)
        self.assertIsNotNone(scene_build.layers(self.root, pm.load_manifest(self.root)))
        self.assertNotIn(str(self.root), json.dumps(pm.load_manifest(self.root)["scene3d"]))

    def test_disk_guard(self) -> None:
        with self.assertRaises(OSError):
            scene_build._check_disk(self.root, 75, ("back", "presenter", "front"), 1.0, free=4_000_000_000)
        scene_build._check_disk(self.root, 5, ("single",), 0.4, free=5_000_000_000)

    def test_preflight(self) -> None:
        with patch.object(scene3d, "requirements", return_value=[]):
            self.assertEqual(scene_build.preflight(self.root, self.save(make_plan())), [])
            missing = scene_build.preflight(self.root, self.save(make_plan(creative=creative(b02="3d"))))
            self.assertTrue(missing[0]["blocking"] and not missing[0]["ok"])
            module = {**SCENE, "module": "04_graphics/pieza.js"}
            (self.root / module["module"]).write_text("export default () => {}", encoding="utf-8")
            checks = {c["id"]: c for c in scene_build.preflight(self.root, self.save(make_plan(creative=creative(b02="3d"), scene3d=module)))}
            self.assertTrue(checks["scene3d"]["ok"])
            self.assertFalse(checks["scene3d_module"]["ok"] or checks["scene3d_module"]["blocking"])
            self.assertIn("04_graphics/pieza.js", checks["scene3d_module"]["detail"])
            bad = {"objects": [{"type": "block", "enter": {"move": "drop", "at": {"word": "elefante"}}}]}
            checks = {c["id"]: c for c in scene_build.preflight(self.root, self.save(make_plan(creative=creative(b02="3d"), scene3d=bad)))}
            self.assertIn("elefante", checks["scene3d"]["detail"])

    def test_tools(self) -> None:
        tools = {t[0]: t for t in tools_reel.REEL_TOOLS}
        self.assertIn("gem", tools["scene3d_catalog"][3]({})["objects"])
        self.save(make_plan())
        answer = tools["scene3d_stills"][3]({"projectDir": str(self.root), "spec": {"objects": [{"type": "dragón"}]}})
        self.assertFalse(answer["ok"])


class TestTimeline(Project):
    def test_plan_without_3d_is_assembled_as_before(self) -> None:
        self.save(make_plan(creative=creative()))
        result, log = assemble(self.root)
        tracks = [(p["track"], p["name"]) for n, p in log if n == "timeline.setTrack" and "name" in p]
        self.assertEqual(tracks, [("V1", "V1_Aroll"), ("V2", "V2_Broll"), ("V3", "V3_Graphics"), ("V4", "V4_alt"), ("A1", "A1_Voice"), ("A2", "A2_SFX"), ("A3", "A3_Music")])
        sequence = next(p for n, p in log if n == "file.newSequence")
        self.assertEqual((sequence["video"], sequence["audio"]), (4, 3))
        self.assertEqual([p for n, p in log if n == "timeline.setTrack" and "name" not in p], [{"track": "V4", "enabled": False}, {"track": "A2", "volumeDb": timeline.SFX_DB}])
        self.assertEqual(set(placed(log)), {"V1", "A1", "V4"})
        self.assertNotIn("scene3d", result)
        self.assertNotIn("scene3d", pm.load_manifest(self.root)["edit"])

    def test_layers_go_only_over_their_beats(self) -> None:
        self.save(make_plan(creative=creative(b02="3d"), scene3d=SCENE))
        self.rendered()
        result, log = assemble(self.root)
        clips = placed(log)
        for track in ("V3", "V6", "A4"):
            self.assertEqual([(c["seconds"], c["duration"]["seconds"]) for c in clips[track]], [(1.6, 3.0)])
        self.assertEqual(clips["A4"][0]["sourceIn"], {"seconds": 1.6})
        self.assertEqual(clips["V3"][0]["sourceIn"], {"seconds": 0.0})
        self.assertNotIn("V5", clips)  # no presenter in this scene
        self.assertIn("V8", clips)  # discarded take
        self.assertIn({"track": "V8", "enabled": False}, [p for n, p in log if n == "timeline.setTrack"])
        self.assertEqual(result["scene3d"], [[1.6, 4.6]])
        self.assertTrue({1.6, 4.6} <= set(result["visualChanges"]))

    def test_wall_words_are_not_captioned_twice(self) -> None:
        self.save(make_plan(creative=creative(b02="3d"), scene3d=SCENE))
        self.rendered()
        _, log = assemble(self.root)
        m = pm.load_manifest(self.root)
        wall = [WORDS[i]["word"] for i in m["edit"]["scene3d"]["wallWords"]]
        self.assertEqual(wall, ["base", "de", "datos", "cae"])  # "sobre la mesa" is said after the 3D beat ends
        shown = " ".join(p["text"] for n, p in log if n == "captions.add").split()
        self.assertEqual(shown, [w["word"] for i, w in enumerate(WORDS) if i not in m["edit"]["scene3d"]["wallWords"]])
        srt = (self.root / "06_captions" / "captions.srt").read_text(encoding="utf-8")
        self.assertIn("datos", srt)

    def test_old_render_is_refused(self) -> None:
        self.save(make_plan(creative=creative(b02="3d"), scene3d=SCENE))
        with self.assertRaisesRegex(ValueError, "scene3d_render"):
            assemble(self.root)
        m = self.rendered()
        m["segments"][1].update(end=7.5, sourceEnd=7.5)
        pm.save_manifest(self.root, m)
        with self.assertRaisesRegex(ValueError, "scene3d_render"):
            assemble(self.root)

    def test_qa_names_the_track_that_is_missing(self) -> None:
        m = {"edit": {"scene3d": {"texts": 0}}, "scene3d": {"parts": [{"videos": {"back": "a", "front": "b"}}]}}
        ok, detail = reel_qa._scene_tracks({"V3_3D_Fondo": {"items": [1]}}, m)
        self.assertFalse(ok)
        self.assertIn("V6_3D_Objetos", detail)


class TestCutout(Project):
    def video(self) -> dict:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:r=30:d=8", "-pix_fmt", "yuv420p", str(self.root / "01_source/src.mp4")], check=True)
        m = self.save(make_plan())
        m["segments"] = [{"start": 0.0, "end": 1.0, "sourceStart": 2.0, "sourceEnd": 3.0}, {"start": 1.0, "end": 2.0, "sourceStart": 5.0, "sourceEnd": 6.0}]
        return m

    @staticmethod
    def matte(clip: Path, out: Path) -> None:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-vf", "scale=90:160,format=argb", "-c:v", "qtrle", str(out)], check=True)

    def test_pieces_follow_the_cuts(self) -> None:
        m = self.video()
        got = [(at, n) for _, at, n in presenter_cutout.pieces_between(m["segments"], 20, 45)]
        self.assertEqual([(round(at, 3), n) for at, n in got], [(2.667, 10), (5.0, 15)])

    def test_chunks_resume_and_leave_nothing_behind(self) -> None:
        m, calls = self.video(), []

        def broken(clip, out):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("corte de luz")
            self.matte(clip, out)

        with patch.object(presenter_cutout, "check_disk"):
            with self.assertRaises(RuntimeError):
                presenter_cutout.cut_presenter(self.root, m, [(10, 50)], matte=broken, chunk=20)
            folder = presenter_cutout.folder(self.root, m)
            self.assertEqual(len(list(folder.glob("*.webp"))), 20)
            done = presenter_cutout.cut_presenter(self.root, m, [(10, 50)], matte=self.matte, chunk=20)
            self.assertEqual((done["made"], done["reused"]), (20, 20))
            self.assertEqual(sorted(p.name for p in folder.iterdir()), [f"{i:05d}.webp" for i in range(10, 50)] + [scene3d.CUTOUT_MARK])
            m["segments"][1]["sourceStart"] = 4.5  # another cut: nothing is valid any more
            again = presenter_cutout.cut_presenter(self.root, m, [(10, 50)], matte=self.matte, chunk=20)
            self.assertEqual(again["made"], 40)

    def test_foreign_folder_is_not_deleted(self) -> None:
        m = self.video()
        folder = presenter_cutout.folder(self.root, m)
        folder.mkdir(parents=True)
        (folder / "mio.png").write_bytes(b"x")
        with self.assertRaises(FileExistsError):
            presenter_cutout.cut_presenter(self.root, m, [(0, 5)], matte=self.matte)
        self.assertTrue((folder / "mio.png").is_file())

    def test_disk_guard(self) -> None:
        with self.assertRaises(OSError):
            presenter_cutout.check_disk(self.root, [(0, 90)], free=3_500_000_000)
        presenter_cutout.check_disk(self.root, [(0, 90)], free=5_000_000_000)
        presenter_cutout.check_disk(self.root, [], free=0)

    def test_missing_frames_borrow_the_previous_one(self) -> None:
        self.assertEqual(scene3d._dense(["00002.webp", "00004.webp"], 6), ["00002.webp"] * 4 + ["00004.webp"] * 2)


class TestNativeWords(unittest.TestCase):
    def resolved(self, **style) -> dict:
        pages = [{"at": 0.0, "until": 1.0, "lines": ["HELLO"], "color": "#112233"}, {"at": 1.0, "until": 3.0, "lines": ["TWO", "LINES"], "size": 1.5, "y": 5}]
        return {"words": {"style": style, "pages": pages}}

    def test_pages_are_consecutive_and_stay_inside_the_spans(self) -> None:
        one, two = scene_text.text_clips(self.resolved(), [(0, 75)])
        self.assertEqual((one["from"], one["to"], two["from"], two["to"]), (0, 30, 30, 75))
        self.assertEqual((one["color"], two["text"]), ("#112233", "TWO\nLINES"))
        self.assertEqual(scene_text.text_clips(self.resolved(), [(100, 120)]), [])

    def test_a_wide_line_is_made_smaller(self) -> None:
        small = scene_text.text_clips(self.resolved(width=3), [(0, 75)])[0]
        self.assertLess(small["size"], scene_text.text_clips(self.resolved(), [(0, 75)])[0]["size"])

    def test_words_in_front_or_kept_in_3d_are_not_native(self) -> None:
        self.assertTrue(scene_text.is_native({"words": {}}))
        for words in ({"native": False}, {"style": {"front": True}}, None):
            self.assertFalse(scene_text.is_native({"words": words}))


class TestRangesAndSound(Project):
    def test_written_sounds_replace_the_automatic_ones(self) -> None:
        resolved = self.resolved({**SCENE, "sounds": {"auto": False, "cues": [{"at": 1.0, "sound": "pop", "gain": 0.4, "repeat": {"count": 3, "every": 0.5}}]}})
        self.assertEqual([c["at"] for c in scene_sfx.cues(resolved)], [1.0, 1.5, 2.0])
        wav = Path(self.tmp.name) / "a.wav" if hasattr(self, "tmp") else self.root / "a.wav"
        self.assertEqual(scene_sfx.write_wav(resolved, wav), 3)

    def resolved(self, scene: dict = SCENE) -> dict:
        return scene3d.resolve_spec(scene, WORDS, 8.0, self.root)

    def test_only_the_ranges_are_drawn(self) -> None:
        got = scene3d.plan_segments(self.resolved(), self.root, mode="final", scale=1, ranges=[(48, 138), (180, 190)], lib="x")
        self.assertEqual([(s["part"], s["from"], s["to"]) for s in got], [(0, 48, 60), (0, 60, 120), (0, 120, 138), (1, 180, 190)])

    def test_sounds_fall_on_the_movements(self) -> None:
        found = scene_sfx.events(self.resolved())
        hits = {(e["at"], e["sound"]) for e in found}
        self.assertIn((2.2, "thud"), hits)  # "base": drop and impact
        self.assertIn((5.7, "whoosh"), hits)  # "mesa": trapdoor
        self.assertEqual(scene_sfx.events(self.resolved({"objects": [{"type": "gem"}]})), [])

    def test_same_scene_gives_the_same_wav(self) -> None:
        a, b = self.root / "a.wav", self.root / "b.wav"
        scene_sfx.write_wav(self.resolved(), a)
        scene_sfx.write_wav(self.resolved(), b)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        with wave.open(str(a)) as w:
            self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (1, 48000, 8 * 48000))
            data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        self.assertEqual(int(np.abs(data[: int(1.5 * 48000)]).max()), 0)  # silence before the first move
        self.assertTrue(500 < np.abs(data).max() <= 0.91 * 32767)


if __name__ == "__main__":
    unittest.main()
