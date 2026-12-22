import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reels_craft_mcp.studio import projects, registry, server, settings  # noqa: E402


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = Path(self.tmp.name) / ".env"
        self.env.write_text("# mis notas\nSEAFILE_URL=https://ejemplo\nOTRA_COSA=1\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_secrets_never_go_back_to_the_page(self):
        settings.save_from_page({"values": {"OPENROUTER_API_KEY": "sk-secreta-123", "REELS_USER_NAME": "Ana"}}, self.env)
        view = settings.public_view(self.env)
        self.assertEqual(view["OPENROUTER_API_KEY"], {"set": True})
        self.assertNotIn("sk-secreta-123", json.dumps(view))
        self.assertEqual(view["REELS_USER_NAME"]["value"], "Ana")

    def test_empty_secret_keeps_the_stored_one_and_other_lines_stay(self):
        settings.save_from_page({"values": {"GEMINI_API_KEY": "g-1"}}, self.env)
        settings.save_from_page({"values": {"GEMINI_API_KEY": "", "REELS_USER_NAME": "Ana María"}}, self.env)
        env = settings.read_env(self.env)
        self.assertEqual(env["GEMINI_API_KEY"], "g-1")
        self.assertEqual(env["REELS_USER_NAME"], "Ana María")
        self.assertEqual(env["OTRA_COSA"], "1")
        self.assertIn("# mis notas", self.env.read_text(encoding="utf-8"))

    def test_clear_and_unknown_keys(self):
        settings.save_from_page({"values": {"PEXELS_API_KEY": "p", "PATH": "/malo"}}, self.env)
        settings.save_from_page({"clear": ["PEXELS_API_KEY"]}, self.env)
        env = settings.read_env(self.env)
        self.assertNotIn("PEXELS_API_KEY", env)
        self.assertNotIn("PATH", env)

    def test_no_line_breaks_in_values(self):
        with self.assertRaises(ValueError):
            settings.write_env({"REELS_USER_NAME": "Ana\nSEAFILE_TOKEN=x"}, self.env)

    def test_only_the_user_can_read_the_file(self):
        settings.save_from_page({"values": {"REELS_USER_NAME": "Ana"}}, self.env)
        if os.name == "posix":
            self.assertEqual(self.env.stat().st_mode & 0o077, 0)


class FakeSeafile:
    """Enough of SeafileClient for the register: one folder of JSON files in memory."""

    base = "https://fake"

    def __init__(self):
        self.files = {}

    def library_id(self, name):
        return "repo"

    def ensure_dir(self, repo, path):
        pass

    def upload(self, repo, folder, local):
        self.files[f"{folder}/{Path(local).name}"] = Path(local).read_text(encoding="utf-8")

    def _request(self, method, url):
        path = urllib.request.unquote(url.split("?p=", 1)[1])
        if "/dir/" in url:
            prefix = path.rstrip("/") + "/"
            names = {k[len(prefix):].split("/")[0] for k in self.files if k.startswith(prefix)}
            return [{"type": "file" if f"{prefix}{n}" in self.files else "dir", "name": n} for n in sorted(names)]
        if path not in self.files:
            raise RuntimeError("HTTP 404")
        return "data:" + path


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.sea = FakeSeafile()
        self.reg = registry.Registry({"SEAFILE_EXPORT_ROOT": "/REEL-IA-CRAFT"}, client=self.sea)
        self.reg._download = lambda path: json.loads(self.sea.files[path]) if path in self.sea.files else None
        patcher = mock.patch.object(registry.time, "sleep", lambda s: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_first_claim_is_variant_a(self):
        r = self.reg.claim("664", "Ana")
        self.assertFalse(r["conflict"])
        self.assertEqual(r["variant"], "A")
        self.assertEqual(r["entry"]["variants"]["A"]["folder"], "/REEL-IA-CRAFT/SOC_664/A")

    def test_second_person_sees_the_conflict_then_makes_a_variant(self):
        self.reg.claim("SOC_664", "Ana")
        r = self.reg.claim("664", "Luis")
        self.assertTrue(r["conflict"])
        self.assertEqual(r["entry"]["variants"]["A"]["user"], "Ana")
        r = self.reg.claim("664", "Luis", as_variant=True)
        self.assertEqual(r["variant"], "B")
        self.assertEqual(set(self.reg.read("SOC_664")["variants"]), {"A", "B"})

    def test_the_same_person_again_keeps_their_variant(self):
        self.reg.claim("664", "Ana")
        again = self.reg.claim("664", "Ana")
        self.assertFalse(again["conflict"])
        self.assertEqual(again["variant"], "A")
        self.assertEqual(list(self.reg.read("SOC_664")["variants"]), ["A"])

    def test_states(self):
        self.reg.claim("664", "Ana")
        e = self.reg.set_state("SOC_664", "A", "subido")
        self.assertEqual(e["variants"]["A"]["state"], "subido")
        with self.assertRaises(ValueError):
            self.reg.set_state("SOC_664", "A", "perdido")

    def test_backfill_registers_existing_folders(self):
        self.sea.files["/REEL-IA-CRAFT/SOC_658/A/x.mp4"] = ""
        self.sea.files["/REEL-IA-CRAFT/SOC_658/B/x.mp4"] = ""
        self.sea.files["/REEL-IA-CRAFT/SOC_666/edit_manifest.json"] = ""
        self.assertEqual(sorted(self.reg.backfill()), ["SOC_658", "SOC_666"])
        self.assertEqual(set(self.reg.read("SOC_658")["variants"]), {"A", "B"})
        self.assertEqual(self.reg.read("SOC_666")["variants"]["A"]["folder"], "/REEL-IA-CRAFT/SOC_666")

    def test_merge_keeps_both_when_two_people_take_the_same_letter(self):
        a = {"soc": "SOC_1", "variants": {"A": {"user": "Ana", "started": "1", "updated": "1"}}}
        b = {"soc": "SOC_1", "variants": {"A": {"user": "Luis", "started": "2", "updated": "2"}}}
        merged = registry.merge(a, b)
        self.assertEqual({v["user"] for v in merged["variants"].values()}, {"Ana", "Luis"})

    def test_stale_claims_are_flagged(self):
        old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 9 * 86400))
        e = registry.with_flags({"soc": "SOC_1", "variants": {"A": {"state": "en_proceso", "updated": old}, "B": {"state": "subido", "updated": old}}})
        self.assertTrue(e["variants"]["A"]["stale"])
        self.assertFalse(e["variants"]["B"]["stale"])

    def test_soc_numbers(self):
        self.assertEqual(registry.normalize_soc("soc-0664"), "SOC_664")
        with self.assertRaises(ValueError):
            registry.normalize_soc("hola")


class MediaTest(unittest.TestCase):
    def test_only_project_media_is_served(self):
        self.assertIsNone(projects.safe_media("../.env"))
        self.assertIsNone(projects.safe_media(".env"))
        self.assertIsNone(projects.safe_media("data/outputs/../../.env"))

    def test_variant_folders(self):
        self.assertEqual(projects.project_dir("SOC_664", "A").name, "soc_664")
        self.assertEqual(projects.project_dir("SOC_664", "B").name, "soc_664_b")


class ServerGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def _req(self, path, body=None, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", **(headers or {})}, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_changes_need_the_studio_header(self):
        code, _ = self._req("/api/settings", {"values": {"REELS_USER_NAME": "x"}})
        self.assertEqual(code, 403)

    def test_other_hosts_are_refused(self):
        code, _ = self._req("/api/schema", headers={"Host": "evil.example:8765"})
        self.assertEqual(code, 403)

    def test_schema_has_no_secret_values(self):
        code, data = self._req("/api/schema")
        self.assertEqual(code, 200)
        self.assertTrue(any(s["id"] == "seafile" for s in data["sections"]))


if __name__ == "__main__":
    unittest.main()
