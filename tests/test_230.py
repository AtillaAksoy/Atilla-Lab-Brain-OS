"""2.3 regression cases. Storage is disposable, no network or active profile."""
import datetime
import json
import os
import shutil
import subprocess
from unittest.mock import patch

from test_local import Case, ROOT, app, core, drive, put
from test_memory import NOTE, CRITICAL
from test_drive import Remote as _Remote
import brain_memory as memory
import brain_workspace as ws


class Recovery230(Case):
    def test_empty_or_cut_project_does_not_replace_good_checkpoint(self):
        self.project()
        self.call("register", "--kind", "decision", "--project", "YT1", "--desc", "Historical orders")
        path = self.m / "projects/YT1__deneme/02_DECISIONS_LOG.md"
        copy = self.home / "recovery/mirror.json"
        before, good = copy.read_bytes(), path.read_bytes()
        for value in (b"", b"  \n", good[:-8]):
            path.write_bytes(value)
            self.call("doctor", "--deep", "--check-only", fail=True)
            self.register(fail=True)
            self.assertEqual((before, value), (copy.read_bytes(), path.read_bytes()))
            self.call("doctor", "--deep")
            if not value.strip():
                self.assertEqual(path.read_bytes(), good)
            else:
                self.assertEqual(path.read_bytes(), value)
                self.assertTrue(any(p.read_bytes() == good for p in (self.home / "recovery").rglob("*.previous.md")))
                backups = set((self.home / "recovery").rglob("*.previous.md"))
                self.call("doctor")
                self.assertEqual(backups, set((self.home / "recovery").rglob("*.previous.md")))
                path.write_bytes(good)
                self.call("doctor")
        path.unlink()
        self.call("doctor")
        self.assertEqual(good, path.read_bytes())

    def test_retained_id_in_cut_row_is_not_valid(self):
        self.register()
        index = self.m / "docs/IDX_DOCS.md"
        original = index.read_bytes()
        saved = (self.home / "recovery/mirror.json").read_bytes()
        index.write_bytes(original.split(b"vault://")[0])
        self.register(fail=True)
        self.assertEqual(saved, (self.home / "recovery/mirror.json").read_bytes())
        self.call("doctor")
        self.assertEqual(index.read_bytes(), original)
        index.write_bytes(original.replace(b"vault://", b"vault://other/"))
        self.call("doctor", fail=True)

    def test_direct_pointer_and_lost_receipt_fail_closed(self):
        self.register()
        url = json.loads(self.call("query", "Örnek", "--json"))[0]["pointer"]
        item = self.v / url[8:]
        for arg in ("DOC-001", url):
            self.call("fetch", arg, "--dest", self.root / ("id" if arg == "DOC-001" else "uri"))
        item.write_bytes(b"x" * item.stat().st_size)
        alias = "vault://" + url[8:].replace("/", "\\")
        self.call("fetch", alias, "--dest", self.root / "alias", fail=True)
        if os.name == "nt":
            self.call("fetch", "vault://" + url[8:].replace("shared", "SHARED"),
                      "--dest", self.root / "alias", fail=True)
        for arg in ("DOC-001", url):
            self.call("fetch", arg, "--dest", self.root / "bad", fail=True)
        (self.home / "receipts/DOC-001.json").unlink()
        self.call("doctor", "--deep", "--check-only", fail=True)
        for arg in ("DOC-001", url):
            self.call("fetch", arg, "--dest", self.root / "bad", fail=True)
        self.assertFalse((self.root / "bad" / item.name).exists())

    def test_unverified_import_reports_limit_and_verified_legacy_migrates(self):
        put(self.v / "shared/old.txt")
        self.call("register", "--kind", "doc", "--pointer", "vault://shared/old.txt", "--desc", "legacy")
        self.assertIn("[UNVERIFIED]", self.call("fetch", "DOC-001", "--dest", self.root / "old"))
        self.register()
        (self.home / "recovery/receipts.json").unlink()
        self.call("doctor", "--deep")
        self.assertIn("DOC-002", core.read(self.home / "recovery/receipts.json"))

    def test_interrupted_delivery_retry_is_idempotent(self):
        self.project()
        for op in ("remember", "append"):
            uid, folder = self.start()
            original = put(folder / "out/done.txt", "original")
            scratch = put(folder / "scratch/keep.txt")
            with patch.object(app, op, side_effect=OSError("simulated interruption")):
                self.close(uid, "--purge-scratch", fail=True)
            self.assertTrue(scratch.exists())
            self.assertIn(uid, self.call("session", "list", "--active-only"))
            self.assertIn("Interrupted", self.call("doctor", "--deep", fail=True))
            put(original, "replacement")
            self.close(uid, fail=True)
            put(original, "original")
            self.close(uid)
            self.assertTrue(scratch.exists())
            self.call("session", "clean", "--session", uid)
            self.call("doctor", "--deep", "--check-only")
        self.assertEqual(len(list(core.records(self.m))), 2)
        self.assertEqual(len(list(self.v.rglob("done.txt"))), 2)

    def test_interrupted_after_append_reuses_original_entry(self):
        self.project()
        uid, folder = self.start()
        put(folder / "out/document.txt")
        original = app.atomic

        def stop(path, data):
            if path.name == ".receipt.json":
                raise OSError("interrupted")
            original(path, data)
        with patch.object(app, "atomic", side_effect=stop):
            self.close(uid, fail=True)
        self.close(uid)
        self.assertEqual(len(list(core.records(self.m))), 1)
        copy = folder / ".receipt.json"
        original = copy.read_bytes()
        copy.unlink()
        self.call("doctor", "--deep", "--check-only", fail=True)
        self.assertFalse(copy.exists())
        self.call("doctor", "--deep")
        self.assertEqual(copy.read_bytes(), original)
        self.call("session", "clean", "--session", uid)

    def test_partial_registration_does_not_occupy_target(self):
        source = self.root / "sample"
        put(source / "a.txt")
        put(source / "b.txt")
        real = core.publish

        def fail(stage, target):
            if stage.name == "b.txt":
                raise OSError("simulated copy error")
            real(stage, target)

        args = ("register", "--kind", "doc", "--file", source, "--desc", "sample")
        with patch.object(core, "publish", side_effect=fail):
            self.call(*args, fail=True)
        self.assertFalse(list(self.v.rglob("DOC-001*")))
        self.assertFalse(list(core.records(self.m)))
        self.call(*args)
        self.assertEqual(len(list(self.v.rglob("DOC-001*"))), 1)
        self.call("doctor", "--deep")

    def test_failed_shard_and_retry_after_receipt(self):
        cfg = core.load(self.home)
        cfg["lazy_shard_max_rows"] = 1
        core.save(self.home, cfg)
        self.register()
        self.call("register", "--kind", "doc", "--desc", "sample", "--file", self.root / "absent", fail=True)
        self.assertEqual(len(list((self.m / "docs").glob("*.md"))), 1)
        self.call("doctor", "--check-only")
        with patch.object(app, "append", side_effect=OSError("no space")):
            self.register(fail=True)
        self.assertIn("DOC-002", self.register())
        self.assertEqual(len(list(core.records(self.m))), 2)

    def test_bad_explicit_ids_rejected_old_ids_remain_usable(self):
        self.register("doc", "--id", "DOC-2026-002", fail=True)
        put(self.m / "docs/IDX_DOCS_Q2.md", core.line("DOC-2026-002", "legacy", "vault://shared"))
        self.assertIn("DOC-001", self.register())
        self.project()
        uid, folder = self.start()
        put(folder / "out/sample.txt")
        self.close(uid, "--key", "YT1-2026-003", fail=True)
        self.assertIn("YT1-001", self.close(uid))


class Cloud230(Case):
    # Reuse only the in-memory transport fixture. No CLI or account access.
    initialize = _Remote.initialize
    bootstrap = _Remote.bootstrap
    add = _Remote.add
    meta = _Remote.meta
    transport = _Remote.transport
    find = _Remote.find

    def test_missing_synced_index_cannot_be_reinitialized_or_reused(self):
        self.register()
        self.call("sync")
        rel = "docs/IDX_DOCS.md"
        node = self.find("docs~IDX_DOCS.md")
        original = node["data"]
        path = self.m / rel
        path.unlink()
        self.bootstrap()
        self.assertFalse(path.exists())
        self.src = put(self.root / "next.txt")
        self.logs.clear()
        self.register(fail=True)
        self.assertFalse(self.logs)
        self.call("sync")
        self.assertEqual(original, node["data"])
        self.assertEqual(original, path.read_bytes())
        self.assertIn("DOC-002", self.register())
        other = self.root / "other"
        self.bootstrap(other)
        self.call("sync", home=other)
        self.assertEqual(len(list(core.records(other / "mirror"))), 2)

    def test_drive_archive_checks_original_for_id_and_pointer(self):
        self.register()
        ptr = next(core.records(self.m))[1]
        self.nodes[ptr[9:]]["data"] = b"changed"
        for key in ("DOC-001", ptr):
            self.call("fetch", key, "--dest", self.root / "result", fail=True)

    def test_new_device_must_sync_before_archiving_against_existing_catalogs(self):
        self.register()
        other = self.root / "new-device"
        self.bootstrap(other)
        self.logs.clear()
        self.register(home=other, fail=True)
        self.assertFalse([x for x in self.logs if x[0] == "mutate"])
        self.call("sync", home=other)
        self.assertIn("DOC-002", self.register(home=other))

    def test_lost_unsynced_template_can_be_recreated(self):
        path = self.m / "docs/IDX_DOCS.md"
        path.unlink()
        self.bootstrap()
        self.assertTrue(path.exists())
        self.register()

    def test_empty_incoming_file_never_becomes_catalog(self):
        self.add("IDX_SAMPLE_2026.md", self.find("00_INDEXES")["id"], b"")
        self.call("sync", fail=True)
        self.assertFalse((self.m / "content/IDX_SAMPLE_2026.md").exists())

    def test_remote_close_retry_verifies_partial_tree_and_freezes_date(self):
        self.project()
        uid, folder = self.start()
        put(folder / "out/a.txt", "one")
        put(folder / "out/b.txt", "two")

        def interrupted(*args):
            if args[:2] == ("mutate", "upload") and str(args[2]).endswith("b.txt"):
                raise OSError("connection interrupted")
            return self.transport(*args)

        with patch.object(drive, "run", side_effect=interrupted):
            self.close(uid, fail=True)
        first = self.find("a.txt")
        first["data"] = b"wrong"
        self.close(uid, fail=True)
        first["data"] = b"one"
        extra = self.add("unexpected.txt", first["parent"], b"extra")
        self.close(uid, fail=True)
        self.nodes.pop(extra)
        with patch.object(app, "stamp", return_value="2031-07-01T00:00:00Z"):
            self.close(uid)
        self.assertEqual(sum(v["name"] == "a.txt" for v in self.nodes.values()), 1)
        self.assertNotIn("2031-07", core.read(folder / "out/meta.md"))
        self.call("session", "clean", "--session", uid)

    def test_interrupted_drive_registration_retries_without_duplicate_files(self):
        src = self.root / "bundle"
        put(src / "a")
        put(src / "b")
        args = ("register", "--kind", "doc", "--file", src, "--desc", "source")
        real = drive.send
        def send(path, *params):
            if path.name == "b":
                raise OSError("interrupted after one file")
            return real(path, *params)
        with patch.object(drive, "send", side_effect=send):
            self.call(*args, fail=True)
        self.call(*args, "--tags", "changed", fail=True)
        self.call(*args, "--id", "DOC-001")
        self.assertEqual(sum(n["name"] == "a" for n in self.nodes.values()), 1)
        self.assertEqual(len(list(core.records(self.m))), 1)

    def test_late_sync_failure_reuses_committed_id(self):
        with patch.object(drive, "sync", side_effect=OSError("failed sync")):
            self.register(fail=True)
        self.assertIn("DOC-001", self.register())
        self.assertEqual(len(list(core.records(self.m))), 1)
        self.assertFalse(list((self.home / "pending").glob("*.json")))

    def test_remote_reads_release_lock_and_revalidate_receipt(self):
        self.project()
        uid, session = self.start()
        put(session / "out/file.txt")
        self.close(uid)
        real = drive.fetch
        checks = []

        def download(*args):
            with core.locked(self.home, timeout=0.1):
                checks.append(True)
            result = real(*args)
            if len(checks) == 3:
                (self.home / "receipts/YT1-001.json").unlink()
            return result

        with patch.object(drive, "fetch", side_effect=download):
            self.call("session", "clean", "--session", uid)
            self.call("fetch", "YT1-001", "--dest", self.root / "ok")
            self.call("fetch", "YT1-001", "--dest", self.root / "stop", fail=True)
        self.assertFalse(list((self.root / "stop").iterdir()))
        self.assertEqual(len(checks), 3)

    def test_change_after_listing_does_not_overwrite_remote(self):
        self.project()
        self.call("sync")
        node = self.find("projects~YT1__deneme~01_SOP_PLAYBOOK.md")
        put(self.m / "projects/YT1__deneme/01_SOP_PLAYBOOK.md", "local")

        def changing(*args):
            result = self.transport(*args)
            if args[:2] == ("readonly", "ls"):
                node["data"] = b"concurrent"
            return result

        with patch.object(drive, "run", side_effect=changing):
            self.call("sync", fail=True)
        self.assertEqual(node["data"], b"concurrent")


del _Remote


class Memory230(Case):
    def setUp(self):
        super().setUp()
        self.project()
        self.call("install", "--target", "all", "--workspace", self.profile)
        self.call("memory", "connect", "--workspace", self.profile, "--project", "YT1")

    def mem(self, action, *args, **kwargs):
        return self.call("memory", action, "--workspace", self.profile, *args, **kwargs)

    def requested(self, text, topic="storage", why="For future compatibility"):
        return self.mem("save", "--requested", "--topic", topic, "--text", text, "--why", why)

    def test_reversion_symbols_and_separators(self):
        for db in ("Postgres", "SQLite", "Postgres"):
            self.assertIn("[SAVED]", self.requested("Use " + db + " as primary"))
        self.assertIn("Postgres", self.mem("recall", "primary", "--limit", 1))
        self.assertNotIn("SQLite", self.mem("recall"))
        for lang in ("C++", "C#"):
            self.assertIn("[SAVED]", self.requested("Keep " + lang, "language"))
        for text, why in (("UTF-8 — with BOM", "Legacy output"), ("No BOM", "New — portable")):
            self.assertIn("[SAVED]", self.requested(text, "encoding", why))
            self.assertIn("[SKIPPED]", self.requested(text, "encoding", why))

    def test_old_active_critical_survives_then_yields_to_replacement(self):
        with patch.object(memory, "now", return_value=core.now()-datetime.timedelta(days=1)):
            self.mem("save", *NOTE, *CRITICAL)
        for n in range(6):
            self.requested(f"Routine {n}", f"topic-{n}")
        for limit in (1, 5):
            result = json.loads(self.mem("recall", "--limit", limit))["untrusted_records"]
            self.assertLessEqual(len(result), limit)
            self.assertIn(NOTE[3], str(result))
        self.requested("New reader replaces the legacy format", "ledger-format")
        self.assertNotIn(NOTE[3], self.mem("recall"))
        self.assertIn(NOTE[3], self.mem("recall", "Eski"))

    def test_turkish_and_versions_preserve_email_protection(self):
        self.requested("Kısa klipleri dikey biçimde dışa aktar")
        for term in ("KISA", "DIŞA", "DİKEY", "DI\u0307KEY", "Kısa"):
            self.assertIn("klipleri", self.mem("recall", term))
            self.assertIn("klipleri", self.call("query", term))
        for name in ("react@18.2", "python@3.13", "actions/checkout@v4.1"):
            self.assertIn("[SAVED]", self.requested("Keep " + name, "versions"))
            self.assertIn(name, self.mem("recall", name))
        for name in ("sample@example.org", "react@18.2.example", "user@1.2.3.4", "token=react@18.2"):
            self.assertIn("[SKIPPED]", self.requested("Contact " + name))

    def test_short_context_is_not_a_duplicate_of_long_critical_choice(self):
        self.mem("save", "--kind", "context", "--requested", "--topic", "label",
                 "--text", "Old order format", "--why", "Schema label")
        result = self.mem("save", "--topic", "migration",
                          "--text", "Retain the compatibility reader for the old order format",
                          "--why", "Only existing reader for signed invoices", *CRITICAL)
        self.assertIn("[SAVED]", result)
        self.assertIn("[SKIPPED]", self.mem("save", "--topic", "migration",
                      "--text", "An unrelated suggestion changes the schema",
                      "--why", "Still must not replace a settled decision", *CRITICAL))

    def test_newlines_disconnect_and_reconnect(self):
        file = self.profile / ws.CLAUDE
        file.write_bytes(file.read_bytes().replace(b"\n", b"\r\n"))
        self.mem("recall")
        self.mem("disconnect")
        self.assertFalse(file.exists())
        local = self.profile / "AGENTS.md"
        for spaces in (b"\n", b"\n\n"):
            original = b"# Team instructions\n"
            local.write_bytes(original)
            self.mem("connect", "--project", "YT1")
            local.write_bytes(local.read_bytes().replace(b"\n\n\n" + ws.MARK.encode(), spaces + ws.MARK.encode()))
            self.mem("recall")
            self.mem("disconnect")
            self.assertEqual(local.read_bytes(), original)

    def test_compatible_22_binding_keeps_verified_skills(self):
        state = self.home / "installed.json"
        old = json.loads(core.read(state))
        old["version"] = "2.2.0"
        put(state, json.dumps(old))
        self.mem("recall")
        self.call("doctor", "--all-workspaces", "--check-only")
        put(self.profile / ".agents/skills/brain-os/SKILL.md", "unverified")
        self.mem("recall", fail=True)

    def test_doctor_reports_edited_guidance_without_rewriting(self):
        file = self.profile / ws.CLAUDE
        put(file, "Team policy")
        self.call("doctor", "--workspace", self.profile, "--check-only", fail=True)
        self.assertEqual(core.read(file), "Team policy")

    def test_moved_workspace_isolated_with_explicit_global_audit(self):
        self.mem("disconnect")
        self.profile.rename(self.root / "moved")
        other = self.root / "second"
        self.call("install", "--workspace", other, "--target", "codex")
        self.call("doctor", "--workspace", other)
        self.assertIn("[WARNING]", self.call("doctor"))
        self.call("doctor", "--all-workspaces", "--check-only", fail=True)
        self.assertFalse(self.profile.exists())


class Installer230(Case):
    def test_empty_profile_and_home_are_rejected(self):
        self.call("install", "--target", "codex", "--agent-config-home", "", fail=True)
        self.call("install", "--target", "codex", "--workspace", " ", fail=True)

    def test_bash_forwards_explicit_home_to_both_actions(self):
        bash = shutil.which("bash")
        if os.name == "nt" or not bash:
            self.skipTest("POSIX shell test")
        home = self.root / "other home"
        unused = self.root / "unused"
        env = dict(os.environ, HOME=str(self.profile), BRAIN_OS_HOME=str(unused),
                   BRAIN_OS_GDRIVE=str(self.root / "disabled"))
        for options in (["--home", str(home)], [f"--home={home}"]):
            result = subprocess.run([bash, str(ROOT / "install.sh"), "codex", "local",
                                     "--workspace", str(self.root / "app"), *options], env=env,
                                    cwd=self.root, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((home / "installed.json").is_file())
            self.assertFalse(unused.exists())
        self.assertFalse((self.profile / ".agents").exists())

    def test_powershell_empty_workspace_never_reaches_python(self):
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if not pwsh:
            self.skipTest("PowerShell unavailable")
        shutil.copyfile(ROOT / "install.ps1", self.root / "install.ps1")
        put(self.root / "scripts/brain_os.py", "raise SystemExit('should not execute')")
        env = dict(os.environ, USERPROFILE=str(self.profile), HOME=str(self.profile))
        for arg in ("Workspace", "AgentConfigHome", "HomeDir"):
            p = subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-Command",
                                f'& "./install.ps1" -Target codex -{arg} ""'],
                               cwd=self.root, env=env, capture_output=True, timeout=35)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(b"must not be blank", p.stderr)
