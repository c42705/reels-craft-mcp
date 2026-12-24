"""Reels that only have the voice: draft voice before the approval, and the draft of their 3D scene."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reels_craft_mcp import motion_draft, scene_sfx, voice_track
from reels_craft_mcp import project_manager as pm


def project(resource="3d"):
    root = Path(tempfile.mkdtemp()) / "p"
    pm.init_project("p", mode="text", project_dir=str(root))
    manifest = pm.load_manifest(root)
    manifest["editPlan"] = {"mode": "text", "status": "draft", "scene3d": {"objects": []}, "beats": [{"id": "b01", "intent": "hook", "text": "Hola"}],
                            "creative": {"beats": [{"beatId": "b01", "resource": resource}]}}
    pm.save_manifest(root, manifest)
    return root


class VoiceDraftTest(unittest.TestCase):
    def test_the_real_voice_still_needs_the_approval(self):
        with self.assertRaises(PermissionError):
            voice_track.synthesize_plan_voice(str(project()))

    def test_a_draft_voice_does_not_approve_the_plan(self):
        root = project()
        with mock.patch("reels_craft_mcp.migrated.tts_engine.synthesize_speech", return_value={"ok": False, "error": "sin red"}):
            with self.assertRaisesRegex(RuntimeError, "sin red"):  # it got past the approval, as far as the voice service
                voice_track.synthesize_plan_voice(str(root), draft=True)
        self.assertEqual(pm.load_manifest(root)["editPlan"]["status"], "draft")

    def test_every_beat_must_be_3d(self):
        with self.assertRaisesRegex(ValueError, "b01"):
            motion_draft.draft_preview(str(project("kinetic_type")))

    def test_muted_objects_make_no_sound(self):
        obj = {"enter": {"at": 1.0, "move": "drop"}}
        self.assertEqual(len(scene_sfx.events({"objects": [obj, {**obj, "mute": True}]})), 1)


if __name__ == "__main__":
    unittest.main()
