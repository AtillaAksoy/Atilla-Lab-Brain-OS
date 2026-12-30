"""Local end-to-end and regression tests. No real assistant profile or cloud access."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CLI = SCRIPTS / "brain_os.py"
sys.path.insert(0, str(SCRIPTS))
import brain_os as app
import brain_core as core
import brain_drive as drive
import brain_install as agents


def put(path, body="contents"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.home = self.root / "home"
        self.profile = self.root / "user name"
        self.m = self.home / "mirror"
        self.v = self.home / "vault"
        self.src = put(self.root / "şablon.txt", "İçerik · Işık · 中文")
        self.parser = app.build_parser()
        parser = patch.object(app, "build_parser", return_value=self.parser)
        parser.start()
        self.addCleanup(parser.stop)
        protect = patch.object(drive, "run", side_effect=AssertionError("Unexpected Drive call"))
        protect.start()
        self.addCleanup(protect.stop)
        self.initialize()

    def initialize(self):
        self.call("init")

    def call(self, *args, fail=False, home=None):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = app.main(["--home", str(home or self.home), *map(str, args)])
        self.assertEqual(rc, int(fail), (args, buf.getvalue()))
        return buf.getvalue().strip()

    def external(self, *args):
        p = subprocess.run([sys.executable, "-B", "-I", str(CLI), "--home", str(self.home), *map(str, args)],
                           capture_output=True, encoding="utf-8", timeout=90)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def project(self, name="YT1", **options):
        return self.call("project", "create", "--code", name, "--slug", "deneme",
                         "--title", "Başlık", "--summary", "Evren öyküsü", **options)

    def start(self):
        text = self.call("session", "start", "--project", "YT1", "--task", "ışık", "--chat-id", "same")
        uid = re.search(r"SES-\S+", text)[0]
        return uid, Path(text.split("Session Dir : ")[1].splitlines()[0])

    def close(self, uid, *args, **options):
        return self.call("session", "close", "--session", uid, "--title", "İlk bölüm", *args, **options)

    def register(self, kind="doc", *args, **options):
        return self.call("register", "--kind", kind, "--file", self.src, "--desc", "Örnek", *args, **options)


class Local(Case):
    def test_init_idempotent_and_no_silent_migration(self):
        self.project()
        before = core.read(self.home / "config.json")
        self.call("init")
        self.assertEqual(before, core.read(self.home / "config.json"))
        self.call("init", "--vault", self.root / "other", fail=True)
        self.call("init", "--backend", "gdrive", fail=True)
        self.assertEqual(before, core.read(self.home / "config.json"))

    def test_custom_vault_and_env(self):
        h = self.root / "two"
        v = self.root / "shared vault"
        self.call("init", "--vault", v, home=h)
        self.register(home=h)
        self.assertTrue((v / "shared/docs/DOC-001__şablon.txt").is_file())
        self.call("init", home=h)
        self.assertEqual(Path(core.load(h)["vault_dir"]), v)
        with patch.dict(os.environ, BRAIN_OS_HOME=str(h)):
            self.assertEqual(core.resolve_home(), h)
            self.assertEqual(core.resolve_home(self.home), self.home)

    def test_project(self):
        self.project()
        self.project(fail=True)
        self.project("DOC", fail=True)
        self.assertIn("YT1", self.call("project", "list"))
        self.assertIn("YT1", core.read(self.m / "_MASTER_MAP.md"))
        self.assertIn("Evren", self.call("query", "evren", "--scope", "all"))

    def test_decision_and_search(self):
        self.project()
        self.call("register", "--kind", "decision", "--project", "YT1", "--desc", "Işık açısı", "--tags", "ışık,ölçü")
        res = json.loads(self.call("query", "ölçü", "--scope", "decisions", "--json"))
        self.assertEqual(res[0]["pointer"], "")
        self.assertIn("ışık,ölçü", res[0]["record"])
        self.call("register", "--kind", "decision", "--desc", "no project", fail=True)

    def test_every_asset_kind_and_exact_scope(self):
        for project in ("YT1", "YT10"):
            self.project(project)
        for kind in core.KINDS:
            self.register(kind, "--project", "YT1", "--tags", "ışık,ölçü")
            self.register(kind, "--project", "YT10", "--tags", "ışık,ölçü")
        for project in ("YT1", "YT10"):
            hits = json.loads(self.call("query", "ışık", "--project", project, "--json"))
            self.assertEqual(len(hits), 7)
            self.assertTrue(all(f" | {project} | " in hit["record"] for hit in hits))
        self.assertIn("İçerik", core.read(self.v / "shared/docs/DOC-001__şablon.txt"))
        self.register("code", "--tags", "global-tag")
        self.assertIn("GLOBAL", self.call("query", "global-tag", "--project", "YT1"))

    def test_corrupt_resource_is_not_returned(self):
        self.register()
        item = next((self.v / "shared/docs").iterdir())
        item.write_bytes(b"X" * item.stat().st_size)
        destination = self.root / "fresh"
        self.call("fetch", "DOC-001", "--dest", destination, fail=True)
        self.assertFalse((destination / item.name).exists())
        self.call("doctor", "--deep", fail=True)

    def test_duplicate_explicit_fails(self):
        self.register()
        self.register("doc", "--id", "DOC-001", fail=True)
        self.register("image", "--id", "DOC-002", fail=True)
        self.assertEqual(len(list(core.records(self.m))), 1)

    def test_full_rollover_and_new_year(self):
        for _ in range(151):
            self.register()
        self.assertIn("DOC-151", self.call("query", "DOC-151"))
        self.assertEqual(len({k for k, v in core.records(self.m)}), 151)
        self.assertEqual(len(list((self.m / "docs").glob("*.md"))), 2)
        self.project()
        put(self.m / "content/IDX_YT1_2000.md", "- `YT1-099` | prior | vault://x")
        self.assertEqual(core.new_id(self.m, "YT1"), "YT1-100")

    def test_multiple_shards_and_search_limit(self):
        cfg = core.load(self.home)
        cfg["lazy_shard_max_rows"] = 2
        core.save(self.home, cfg)
        for _ in range(7):
            self.register()
        sizes = [len(list(core.rows(p))) for p in (self.m / "docs").glob("*.md")]
        self.assertEqual(sorted(sizes), [1, 2, 2, 2])
        self.assertEqual(len(json.loads(self.call("query", "örnek", "--limit", 3, "--json"))), 3)
        self.call("query", "x", "--limit", -1, fail=True)

    def test_fetch_never_replaces_directory(self):
        put(self.root / "dir/data/part.txt", "preserve")
        self.call("register", "--kind", "doc", "--file", self.root / "dir", "--desc", "dir")
        dst = self.root / "work"
        self.call("fetch", "DOC-001", "--dest", dst)
        extra = put(dst / "DOC-001__dir/my edit.txt")
        self.call("fetch", "DOC-001", "--dest", dst, fail=True)
        self.assertTrue(extra.exists())

    def test_fetch_never_replaces_file(self):
        self.register()
        dst = self.root / "f"
        self.call("fetch", "DOC-001", "--dest", dst)
        current = put(next(dst.iterdir()), "changed")
        self.call("fetch", "DOC-001", "--dest", dst, fail=True)
        self.assertEqual(core.read(current), "changed")

    def test_legacy_ambiguity_fails_closed(self):
        self.register()
        put(self.m / "docs/IDX_DOCS_Q1.md", core.read(self.m / "docs/IDX_DOCS.md"))
        self.call("fetch", "DOC-001", "--dest", self.root / "dst", fail=True)
        self.call("doctor", fail=True)

    def test_validation(self):
        self.register("code", "--tags", "ok|bad", fail=True)
        self.call("register", "--kind", "doc", "--desc", "a\nb", "--file", self.src, fail=True)
        self.call("fetch", "vault://../data", "--dest", self.root / "work", fail=True)
        self.call("register", "--kind", "doc", "--pointer", "vault://missing", "--desc", "X", fail=True)
        self.call("register", "--kind", "doc", "--file", self.home, "--desc", "overlap", fail=True)
        self.assertFalse(list(core.records(self.m)))

    def test_two_sessions_and_id_close(self):
        self.project()
        a, sa = self.start()
        b, sb = self.start()
        self.assertNotEqual(a, b)
        self.assertNotEqual(sa, sb)
        for s in (sa, sb):
            put(s / "scratch/tmp")
            put(s / "work/source.txt")
            put(s / "out/alt/f.txt", "Türkçe")
        self.close("same", fail=True)
        self.close(a, "--purge-scratch", "--bom", "MOT-001")
        self.assertIn(b, self.call("session", "list", "--active-only"))
        self.assertFalse((sa / "scratch/tmp").exists())
        self.assertTrue((sb / "scratch/tmp").exists())
        self.assertTrue((sa / "work/source.txt").exists())
        self.assertIn(a, core.read(sa / "out/meta.md"))
        self.assertIn("MOT-001", core.read(sa / "out/meta.md"))
        self.call("fetch", "YT1-001", "--dest", sb / "work")
        self.assertEqual(core.read(sb / "work/YT1-001__ilk-bölüm/alt/f.txt"), "Türkçe")
        self.close(a, fail=True)
        self.close(sb)
        self.assertFalse(self.call("session", "list", "--active-only"))
        self.call("sync")

    def test_empty_milestone_and_metadata(self):
        self.project()
        uid, s = self.start()
        self.close(uid, fail=True)
        self.close(uid, "--milestone", "--purge-scratch", fail=True)
        self.close(uid, "--milestone")
        self.assertIn("NOTE", core.read(s / "out/meta.md"))
        uid, s = self.start()
        protected = put(s / "out/meta.md", "owned")
        self.close(uid, fail=True)
        self.assertEqual(core.read(protected), "owned")

    def test_failed_verification_retains_scratch(self):
        self.project()
        uid, s = self.start()
        temp = put(s / "scratch/test")
        put(s / "out/test")
        with patch.object(app, "verified_copy", side_effect=core.BrainError("verification failed")):
            self.close(uid, "--purge-scratch", fail=True)
        self.assertTrue(temp.exists())
        self.assertIn(uid, self.call("session", "list", "--active-only"))

    def test_same_size_corruption_detected(self):
        self.project()
        uid, s = self.start()
        put(s / "out/file.txt", "AAAA")
        self.close(uid)
        put(next(self.v.rglob("file.txt")), "BBBB")
        self.call("doctor", "--deep", "--check-only", fail=True)
        self.call("sync", fail=True)
        self.assertIn("[REPAIRED]", self.call("doctor", "--deep"))
        self.assertEqual(core.read(next(self.v.rglob("file.txt"))), "AAAA")
        self.assertEqual(core.read(next((self.home / "recovery/backups").rglob("file.txt"))), "BBBB")
        self.call("sync")

    def test_verified_cleanup_and_protected_drafts(self):
        self.project()
        uid, session = self.start()
        out = put(session / "out/final.txt", "archived")
        work = put(session / "work/draft", "unsaved")
        temp = put(session / "scratch/tmp")
        cmd = ("session", "clean", "--session", uid)
        self.call(*cmd, "--purge-out", fail=True)
        self.close(uid)
        self.call(*cmd)
        self.assertTrue(out.exists())
        self.call(*cmd, "--purge-scratch", "--purge-work", fail=True)
        self.assertTrue(work.exists() and temp.exists())
        put(work, "archived")
        self.call(*cmd, "--purge-scratch", "--purge-work", "--purge-out")
        self.assertFalse(work.exists() or temp.exists() or out.exists())
        self.assertTrue(next(self.v.rglob("final.txt")).exists())

    def test_modified_output_never_cleaned(self):
        self.project()
        uid, session = self.start()
        out = put(session / "out/final.txt", "original")
        self.close(uid)
        put(out, "modified")
        self.call("session", "clean", "--session", uid, "--purge-out", fail=True)
        self.assertEqual(core.read(out), "modified")

    def test_same_second_parallel_cli(self):
        self.project()
        def submit(i):
            return self.external("register", "--kind", "doc", "--file", self.src, "--desc", f"Parallel {i}")
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(submit, range(10)))
            opened = list(pool.map(lambda _: self.external("session", "start", "--project", "YT1",
                                                         "--task", "one", "--chat-id", "one"), range(6)))
        self.assertEqual(len(set(opened)), 6)
        self.assertEqual(len(list(core.rows(self.m / core.SESSIONS))), 6)
        self.assertEqual(len({k for k, _ in core.records(self.m)}), 10)
        self.call("doctor")


class Install(Case):
    def connect(self, target="all", **opts):
        return self.call("install", "--target", target, "--agent-config-home", self.profile, **opts)

    def test_individual_targets(self):
        for t, sub in agents.TARGETS.items():
            self.connect(t)
            for skill in agents.SKILLS:
                target = self.profile / sub / skill / "SKILL.md"
                body = core.read(target)
                self.assertIn(f"name: {skill}\n", body)
                self.assertNotIn("<BRAIN_OS_", body)
                self.assertIn(self.home.as_posix(), body)
                self.assertNotIn("<PYTHON>", body)
        self.call("doctor")

    def test_repeat_and_runtime(self):
        self.connect()
        self.assertIn("0 file(s)", self.connect())
        installed = self.home / "runtime/scripts/brain_os.py"
        out = subprocess.run([sys.executable, "-I", "-B", str(installed), "--home", str(self.home), "doctor"],
                             capture_output=True, encoding="utf-8", timeout=25)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("3 skills verified", out.stdout)

    def test_workspace_only(self):
        self.call("install", "--target", "all", "--workspace", self.profile)
        self.assertTrue((self.profile / ".agents/skills/brain-os/SKILL.md").is_file())
        self.assertTrue((self.profile / ".claude/skills/brain-os/SKILL.md").is_file())
        self.assertFalse((self.profile / ".gemini").exists())

    def test_existing_custom_skill_and_managed_edits_protected(self):
        original = put(self.profile / ".claude/skills/brain-os/SKILL.md", "custom")
        self.connect(fail=True)
        self.assertEqual(core.read(original), "custom")
        self.assertFalse((self.profile / ".agents").exists())
        self.connect("codex")
        managed = put(self.profile / ".agents/skills/brain-os/SKILL.md", "personal edit")
        self.connect("codex", fail=True)
        self.call("doctor", fail=True)
        self.assertEqual(core.read(managed), "personal edit")
