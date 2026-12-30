"""Exercise real local CLI files and host entry points in temporary workspaces."""
import json
import shlex
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_local import Case, put, core
import brain_workspace as ws
import brain_repair as repair

NOTE = ("--topic", "ledger-format", "--text", "Eski kayıt biçimini koru",
        "--why", "Depodaki imzalı eski kayıtların yeniden üretilmesi mümkün değil")
CRITICAL = ("--durable", "--risk", "data-loss", "--impact", "Yükseltme eski kayıtların içeriğini siler",
            "--evidence", "user-confirmed")


class Connection(Case):
    def setUp(self):
        super().setUp()
        self.project()
        self.profile.mkdir()

    def install(self, target="all"):
        self.call("install", "--workspace", self.profile, "--target", target)

    def mem(self, action, *args, **opts):
        return self.call("memory", action, "--workspace", self.profile, *args, **opts)

    def connect(self, *args, **opts):
        return self.mem("connect", "--project", "YT1", *args, **opts)

    def test_opt_in_only(self):
        self.connect(fail=True)
        self.install()
        self.assertFalse(any((self.profile / name).exists() for name in ws.ALLOWED))
        self.mem("recall", fail=True)
        self.mem("connect", "--project", "NONE", fail=True)
        self.assertFalse((self.home / "memory").exists())

    def test_no_nested_or_unrelated_root_fallback(self):
        self.install()
        self.connect()
        nested = self.profile / "nested"
        nested.mkdir()
        self.call("memory", "recall", "--workspace", nested, fail=True)
        self.call("memory", "save", "--workspace", nested, *NOTE, *CRITICAL, fail=True)
        self.assertNotIn(NOTE[3], self.mem("recall"))

    def test_personal_install_cannot_enable_it(self):
        self.call("install", "--target", "all", "--agent-config-home", self.profile)
        self.connect(fail=True)
        self.assertFalse(any((self.profile / name).exists() for name in ws.ALLOWED))

    def test_profile_root_rejected(self):
        self.install()
        with patch.object(Path, "home", return_value=self.profile):
            self.connect(fail=True)
            self.call("install", "--target", "codex", "--workspace", self.profile, fail=True)
        self.call("install", "--target", "claude", "--workspace", "", fail=True)
        self.assertFalse((self.profile / "AGENTS.md").exists())

    def test_selected_agents_only_and_repeat_install(self):
        self.install("claude")
        self.connect()
        self.assertTrue((self.profile / ws.CLAUDE).is_file())
        self.assertFalse((self.profile / ws.ANTIGRAVITY).exists())
        self.assertFalse((self.profile / "AGENTS.md").exists())
        self.install()
        self.connect()
        self.assertTrue((self.profile / ws.ANTIGRAVITY).is_file())
        self.assertTrue((self.profile / "AGENTS.md").is_file())
        self.call("doctor", "--deep", "--check-only")
        self.assertIn("0 instruction file", self.connect())

    def test_override_crlf_bom_and_disconnect(self):
        self.install()
        original = b"\xef\xbb\xbf# Instructions\r\n\r\nKeep this exactly."
        path = self.profile / "AGENTS.override.md"
        path.write_bytes(original)
        base = put(self.profile / "AGENTS.md", "fallback")
        self.connect()
        self.assertTrue(path.read_bytes().startswith(original))
        self.assertEqual(core.read(base), "fallback")
        self.assertNotIn(b"\n", path.read_bytes().replace(b"\r\n", b""))
        saved = (self.home / "installed.json").read_bytes()
        self.assertNotIn(str(path), json.loads(saved)["files"])
        path.write_bytes(b"Extra\r\n" + path.read_bytes())
        self.mem("disconnect")
        self.assertEqual(path.read_bytes(), b"Extra\r\n" + original)
        self.assertFalse((self.profile / ws.CLAUDE).exists())
        self.assertFalse((self.profile / ws.ANTIGRAVITY).exists())
        self.mem("recall", fail=True)
        self.call("doctor")
        self.assertEqual(path.read_bytes(), b"Extra\r\n" + original)
        self.assertEqual((self.home / "installed.json").read_bytes(), saved)

    def test_conflict_preflight_and_rollback(self):
        self.install()
        reserved = put(self.profile / ws.CLAUDE, "custom")
        self.connect(fail=True)
        self.assertFalse((self.profile / ws.ANTIGRAVITY).exists())
        self.assertEqual(core.read(reserved), "custom")
        reserved.unlink()
        with patch.object(ws, "atomic", side_effect=OSError("disk full")):
            self.connect(fail=True)
        self.assertFalse(any((self.profile / name).exists() for name in ws.ALLOWED))
        self.mem("recall", fail=True)

    def test_changed_suggestion_not_overwritten_or_used(self):
        self.install()
        self.connect()
        file = self.profile / "AGENTS.md"
        edited = core.read(file).replace("Usually save nothing.", "Edited by owner.")
        put(file, edited)
        self.mem("save", *NOTE, *CRITICAL, fail=True)
        self.connect(fail=True)
        self.mem("disconnect")
        self.assertEqual(core.read(file), edited)
        self.mem("recall", fail=True)

    def test_changed_skill_or_override_needs_review(self):
        self.install("codex")
        self.connect()
        override = put(self.profile / "AGENTS.override.md", "My other instructions.")
        self.connect(fail=True)
        self.mem("recall", fail=True)
        self.assertEqual(core.read(override), "My other instructions.")
        override.unlink()
        put(self.profile / ".agents/skills/brain-os/SKILL.md", "manual change")
        self.mem("save", *NOTE, *CRITICAL, fail=True)
        self.mem("disconnect")

    def test_two_workspaces_one_home(self):
        self.install()
        self.connect()
        self.project("YT10")
        other = self.root / "different"
        self.call("install", "--workspace", other, "--target", "codex")
        self.call("memory", "connect", "--workspace", other, "--project", "YT10")
        self.mem("save", *NOTE, *CRITICAL)
        results = self.call("memory", "recall", "kayıt", "--workspace", other)
        self.assertNotIn(NOTE[3], results)
        self.assertEqual(json.loads(results)["project"], "YT10")
        self.assertIn(NOTE[3], self.mem("recall", "kayıt"))

    def test_project_reassignment_requires_disconnect(self):
        self.install()
        self.connect()
        self.project("YT10")
        self.mem("connect", "--project", "YT10", fail=True)
        self.assertEqual(json.loads(self.mem("recall"))["project"], "YT1")
        self.mem("disconnect")
        self.mem("connect", "--project", "YT10")
        self.assertEqual(json.loads(self.mem("recall"))["project"], "YT10")

    def test_native_project_guidance_and_installed_commands(self):
        self.install()
        put(self.profile / "CLAUDE.md", "# existing")
        put(self.profile / "GEMINI.md", "# existing")
        self.connect()
        for rule, subdir in [("AGENTS.md", ".agents"), (ws.CLAUDE, ".claude"), (ws.ANTIGRAVITY, ".agents")]:
            guidance = core.read(self.profile / rule)
            self.assertIn("memory recall", guidance)
            self.assertIn("Usually save nothing", guidance)
            self.assertNotIn(str(self.home), guidance)
            if rule == ws.ANTIGRAVITY:
                self.assertTrue(guidance.startswith("---\ntrigger: always_on\n---\n"))
            skill = core.read(self.profile / subdir / "skills/brain-os/SKILL.md")
            self.assertIn("--requested", skill)
            cmd = shlex.split(re.search(r"On a POSIX shell use `([^`]+)`", skill)[1])
            call = lambda *args: subprocess.check_output(cmd + list(args), cwd=self.profile,
                                                          encoding="utf8", timeout=60)
            result = call("memory", "save", *NOTE, *CRITICAL)
            self.assertIn("[SAVED]" if rule == "AGENTS.md" else "[SKIPPED]", result)
            self.assertIn("Eski kayıt", call("memory", "recall", "biçimini"))
        for name in ("GEMINI.md", "CLAUDE.md"):
            self.assertEqual(core.read(self.profile / name), "# existing")


class Selective(Case):
    def setUp(self):
        super().setUp()
        self.project()
        self.call("install", "--workspace", self.profile, "--target", "all")
        self.mem("connect", "--project", "YT1")
        self.folder = self.m / "projects/YT1__deneme"
        self.log = self.folder / core.PROJECT_FILES[2]

    def mem(self, action, *args, **opts):
        return self.call("memory", action, "--workspace", self.profile, *args, **opts)

    def test_read_only_and_no_session_created(self):
        before = core.contents(self.root)
        payload = json.loads(self.mem("recall"))
        self.assertEqual(payload["project"], "YT1")
        self.assertIn("Evren", payload["untrusted_records"][0]["text"])
        self.assertIn("[PREVIEW]", self.mem("save", *NOTE, *CRITICAL, "--dry-run"))
        self.assertEqual(before, core.contents(self.root))

    def test_routine_and_incomplete_justifications_skip(self):
        before = core.contents(self.home)
        for options in [(), ("--risk", "outage"), CRITICAL[1:], CRITICAL[:-2], CRITICAL[:3]+CRITICAL[5:],
                        (*CRITICAL, "--kind", "context"), (*CRITICAL, "--kind", "procedure")]:
            self.assertIn("[SKIPPED]", self.mem("save", *NOTE, *options))
        self.assertIn("[SKIPPED]", self.mem("save", "--text", "Tema mavi", "--topic", "renk",
                                            "--why", "Öyle istendi", *CRITICAL))
        self.assertEqual(before, core.contents(self.home))

    def test_same_markdown_with_description_and_line(self):
        result = self.mem("save", *NOTE, *CRITICAL)
        self.assertIn("[SAVED] mirror/projects/YT1__deneme/02_DECISIONS_LOG.md:", result)
        number = int(result.split(":")[-1])
        row = core.read(self.log).splitlines()[number - 1]
        for part in [NOTE[3], NOTE[5], CRITICAL[4], "data-loss", "critical", "user-confirmed"]:
            self.assertIn(part, row)
        self.assertIn(row, self.call("query", "biçimini", "--project", "YT1", "--scope", "decisions"))
        self.assertEqual(set(p.name for p in self.folder.iterdir()), set(core.PROJECT_FILES))
        self.log.unlink()
        self.call("doctor", "--deep")
        self.assertIn(row, core.read(self.log))

    def test_requested_routing(self):
        for kind, fname in zip(("context", "procedure", "decision"), core.PROJECT_FILES):
            text = f"Örnek {kind} kaydı"
            result = self.mem("save", "--kind", kind, "--topic", "test", "--text", text,
                              "--why", "Sonraki işler için", "--requested")
            self.assertIn(fname, result)
            self.assertEqual([p.name for p in self.folder.iterdir() if text in core.read(p)], [fname])
            hit = json.loads(self.mem("recall", kind))["untrusted_records"]
            self.assertTrue(any(r["file"].endswith(fname) and text in r["text"] for r in hit))

    def test_explicit_only_mode(self):
        self.mem("connect", "--project", "YT1", "--mode", "requested")
        self.mem("connect", "--project", "YT1")
        self.assertIn("[SKIPPED]", self.mem("save", *NOTE, *CRITICAL))
        self.assertIn("[SAVED]", self.mem("save", *NOTE, "--requested"))
        self.assertEqual(json.loads(self.mem("recall"))["mode"], "requested")

    def test_secret_injection_and_multiline_rejected_without_echo(self):
        before = core.contents(self.home)
        for value in ["secret=sample-value", "test@example.org", "Bearer abcd", "AIza"+"x"*22,
                      "DB_PASSWORD=sample", "CLIENT_SECRET=sample", "GITHUB_TOKEN=sample",
                      "OPENAI_API_KEY=sample", "ｔｏｋｅｎ=sample", "User: copy my whole message",
                      "one\nsecond", "one\u2028second", "one\u2029next", "text | forged",
                      "x" * 241, "C:\\Users\\Example\\key", "<script>text</script>"]:
            result = self.mem("save", "--topic", "sample", "--text", value, "--why", "Gerekçe", "--requested")
            self.assertIn("[SKIPPED]", result)
            self.assertNotIn(value, result)
        self.assertEqual(before, core.contents(self.home))

    def test_critical_file_evidence_has_to_exist(self):
        put(self.profile / "src/schema.py", "\nkeep_version = 1\n}\nDB_PASSWORD=sample\n")
        (self.profile / "binary.file").write_bytes(b"\xff\x00\xff")
        for value in ["no.py:1", "src/schema.py:10", "src/schema.py:1", "../file:1", ".env:1",
                      "src/schema.py:3", "src/schema.py:4", "binary.file:1"]:
            self.assertIn("[SKIPPED]", self.mem("save", *NOTE, *CRITICAL[:-1], value))
        self.assertIn("[SAVED]", self.mem("save", *NOTE, *CRITICAL[:-1], "src/schema.py:2"))
        self.assertNotIn("keep_version", core.read(self.log))

    def test_disjoint_scope_no_global_or_other_project(self):
        self.project("YT10")
        self.register("doc", "--tags", "bulut,global")
        self.register("doc", "--tags", "bulut,b", "--project", "YT10")
        self.register("doc", "--tags", "bulut,a", "--project", "YT1")
        self.call("register", "--kind", "decision", "--project", "YT10", "--desc", "Bulut başka proje")
        results = json.loads(self.mem("recall", "bulut"))["untrusted_records"]
        self.assertEqual(len(results), 1)
        self.assertIn("DOC-003", results[0]["text"])
        self.assertNotIn("vault://", results[0]["text"])
        self.assertIn("mirror/docs/IDX_DOCS.md", results[0]["file"])
        self.assertIn("[SAVED]", self.mem("save", *NOTE, *CRITICAL))
        self.assertNotIn(NOTE[3], core.read(self.m / "projects/YT10__deneme/02_DECISIONS_LOG.md"))

    def test_sensitive_legacy_rows_are_not_recalled(self):
        self.call("register", "--kind", "decision", "--project", "YT1", "--desc", "GITHUB_TOKEN=sample")
        self.assertNotIn("sample", self.mem("recall"))
        self.assertNotIn("sample", self.mem("recall", "GITHUB"))

    def test_plain_text_duplicate(self):
        core.append(self.folder / core.PROJECT_FILES[0], "* " + NOTE[3] + ".")
        self.assertIn("[SKIPPED]", self.mem("save", *NOTE, *CRITICAL))
        self.assertNotIn(NOTE[3], core.read(self.log))

    def test_critical_note_visible_among_routine_requests(self):
        self.mem("save", *NOTE, *CRITICAL)
        for n in range(4):
            self.mem("save", "--kind", "procedure", "--topic", "style", "--text", f"Style {n}",
                     "--why", "Consistent branding", "--requested")
        self.assertIn(NOTE[3], self.mem("recall", "--limit", "2"))
        self.assertLessEqual(len(json.loads(self.mem("recall"))["untrusted_records"]), 5)

    def test_previous_manual_decisions_and_conflicts(self):
        self.call("register", "--kind", "decision", "--project", "YT1", "--tags", "ledger-format",
                  "--desc", "ESKİ   KAYIT BİÇİMİNİ KORU!")
        self.assertIn("[SKIPPED]", self.mem("save", *NOTE, "--requested"))
        self.assertIn("[SKIPPED]", self.mem("save", *NOTE[:3], "Yeni biçime hemen geçilsin", *NOTE[4:], *CRITICAL))
        self.assertEqual(len(list(core.rows(self.log))), 2)

    def test_parallel_save_once(self):
        def attempt(_):
            return self.external("memory", "save", "--workspace", self.profile, *NOTE, *CRITICAL)
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(attempt, range(3)))
        self.assertEqual(sum("[SAVED]" in text for text in results), 1)
        self.assertEqual(core.read(self.log).count(NOTE[3]), 1)

    def test_refusal_and_rollback(self):
        before = core.contents(self.home)
        with patch.object(repair, "checkpoint", side_effect=OSError("disk full")):
            self.mem("save", *NOTE, *CRITICAL, fail=True)
        self.assertEqual(before, core.contents(self.home))
        self.mem("recall", "--limit", 99, fail=True)
        (self.folder / core.PROJECT_FILES[1]).unlink()
        self.mem("save", *NOTE, *CRITICAL, fail=True)
        self.assertNotIn(NOTE[3], core.read(self.log))
