"""Contract tests for Antigravity gdrive, without network or real credentials."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from test_local import Case, put, core, drive


class Remote(Case):
    def initialize(self):
        self.nodes = {}
        self.logs = []
        self.break_size = False
        self.mutate_bytes = False
        self.checksums = True
        self.counter = 0
        replacement = patch.object(drive, "run", side_effect=self.transport)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.bootstrap()

    def bootstrap(self, home=None):
        self.call("init", "--backend", "gdrive", "--gdrive-root-id", "root", "--bootstrap-gdrive", home=home)

    def add(self, name, parent, data=None):
        self.counter += 1
        uid = f"fake{self.counter}"
        self.nodes[uid] = {"name": name, "id": uid, "parent": parent,
                           "mimeType": drive.FOLDER if data is None else "text/plain", "data": data}
        return uid

    def meta(self, uid):
        node = self.nodes[uid]
        info = {k: v for k, v in node.items() if k != "data"}
        if node["data"] is not None:
            if not self.break_size:
                info["size"] = str(len(node["data"]))
            if self.checksums:
                info["sha256Checksum"] = hashlib.sha256(node["data"]).hexdigest()
        return info

    def transport(self, *args):
        self.logs.append(args)
        mode, action, item, *rest = args
        if mode == "readonly":
            if action == "ls":
                self.assertEqual(rest, ["--max", "0", "--json"])
                return json.dumps({"files": [self.meta(k) for k, v in self.nodes.items() if v["parent"] == item]})
            if action == "info":
                return json.dumps(self.meta(item))
            if action == "download":
                self.assertEqual(rest[0], "--out")
                Path(rest[1]).write_bytes(self.nodes[item]["data"])
                return ""
        if mode == "mutate":
            if action == "mkdir":
                return json.dumps({"id": self.add(item, rest[1])})
            if action == "upload":
                data = Path(item).read_bytes()
                if self.mutate_bytes:
                    data = bytes(len(data))
                return json.dumps({"id": self.add(Path(item).name, rest[1], data)})
            if action == "update":
                self.nodes[item]["data"] = Path(rest[0]).read_bytes()
                return ""
        self.fail(f"Unexpected Drive action {args}")

    def find(self, name):
        return next(x for x in self.nodes.values() if x["name"] == name)

    def test_idempotent_bootstrap(self):
        self.bootstrap()
        self.assertEqual(len(self.nodes), 3)
        another = self.root / "elsewhere"
        self.bootstrap(another)
        self.assertEqual(len(self.nodes), 3)

    def test_drive_layout_and_download(self):
        self.project()
        uid, session = self.start()
        put(session / "out/one/clip.txt", "one")
        put(session / "out/two/clip.txt", "two")
        temp = put(session / "scratch/junk")
        self.close(uid, "--purge-scratch")
        self.assertFalse(temp.exists())
        remote = self.find("meta.md")
        parent = self.nodes[remote["parent"]]
        self.assertIn("gdrive://" + parent["id"], remote["data"].decode())
        self.assertNotIn(b"pending", remote["data"])
        for ancestor in ("deliverables", "YT1__deneme", "01_PROJECTS"):
            parent = self.nodes[parent["parent"]]
            if ancestor == "deliverables":
                parent = self.nodes[parent["parent"]]
            self.assertEqual(parent["name"], ancestor)
        path = self.root / "restore"
        self.call("fetch", "YT1-001", "--dest", path)
        self.assertEqual(core.read(path / "YT1-001__ilk-bölüm/one/clip.txt"), "one")
        self.assertEqual(core.read(path / "YT1-001__ilk-bölüm/two/clip.txt"), "two")
        self.call("fetch", "YT1-001", "--dest", path, fail=True)

    def test_size_omitted(self):
        self.project()
        uid, s = self.start()
        put(s / "out/item")
        temp = put(s / "scratch/mine")
        self.break_size = True
        self.close(uid, "--purge-scratch", fail=True)
        self.assertTrue(temp.exists())
        self.assertIn(uid, self.call("session", "list", "--active-only"))
        self.assertFalse(list(core.records(self.m)))

    def test_empty_sync_skips_unchanged_hashes(self):
        self.call("sync")
        self.logs.clear()
        self.call("sync")
        self.assertEqual([a[1] for a in self.logs], ["ls"])

    def test_clean_rechecks_drive(self):
        self.project()
        uid, session = self.start()
        local = put(session / "out/test-file.txt", "data")
        self.close(uid)
        remote = self.find("test-file.txt")
        remote["data"] = b"junk"
        self.call("session", "clean", "--session", uid, "--purge-out", fail=True)
        self.assertTrue(local.exists())
        remote["data"] = b"data"
        self.call("session", "clean", "--session", uid, "--purge-out")
        self.assertFalse(local.exists())

    def test_bad_json_and_partial_listing(self):
        with patch.object(drive, "run", return_value="not json"):
            self.register(fail=True)
        with patch.object(drive, "run", return_value='{"files":[],"nextPageToken":"more"}'):
            self.call("sync", fail=True)

    def test_download_verification_fallback(self):
        self.checksums = False
        self.register()
        self.assertTrue(any(entry[1] == "download" for entry in self.logs))
        self.mutate_bytes = True
        self.register(fail=True)
        self.assertEqual(len(list(core.records(self.m))), 1)

    def test_metadata_size_mismatch(self):
        with patch.object(drive, "info", return_value={"size": 999}):
            self.register(fail=True)
        self.assertFalse(list(core.records(self.m)))

    def test_sync_decisions_and_sessions_without_local_paths(self):
        self.project()
        self.call("register", "--kind", "decision", "--project", "YT1", "--desc", "Dikey")
        self.assertIn(b"Dikey", self.find("projects~YT1__deneme~02_DECISIONS_LOG.md")["data"])
        uid, session = self.start()
        feed = next(v["data"] for v in self.nodes.values() if v["name"].startswith("sessions~"))
        self.assertNotIn(str(session).encode(), feed)
        self.assertIn(uid.encode(), feed)
        self.call("sync")
        other = self.root / "second"
        self.bootstrap(other)
        self.call("sync", home=other)
        self.assertIn("Dikey", self.call("query", "Dikey", "--scope", "decisions", home=other))
        self.assertFalse(self.call("session", "list", home=other))
        self.assertIn("YT1", self.call("project", "list", home=other))

    def test_more_than_fifty_remote_catalogs(self):
        parent = self.find("00_INDEXES")["id"]
        for n in range(61):
            self.add(f"IDX_TEST{n}_2026.md", parent, b"# test\n")
        self.call("sync")
        self.assertEqual(len(list((self.m / "content").glob("*.md"))), 61)

    def test_conflicting_edits_keep_both(self):
        self.project()
        target = self.m / "projects/YT1__deneme/01_SOP_PLAYBOOK.md"
        remote = self.find("projects~YT1__deneme~01_SOP_PLAYBOOK.md")
        put(target, "local change")
        remote["data"] = b"remote change"
        self.assertIn("conflict", self.call("sync", fail=True))
        self.assertEqual(core.read(target), "local change")
        self.assertEqual(remote["data"], b"remote change")

    def test_drive_round_trip_asset_and_doctor(self):
        self.register("image")
        self.call("fetch", "IMG-001", "--dest", self.root / "fetch")
        self.assertEqual(next((self.root / "fetch").iterdir()).read_bytes(), self.src.read_bytes())
        with patch.object(drive, "executable", return_value="test"):
            self.call("doctor", "--online")
        with patch.object(drive, "executable", return_value=None):
            self.call("doctor", fail=True)

    def test_doctor_stays_local_and_does_not_replace_cloud_data(self):
        self.project()
        self.logs.clear()
        (self.m / "_MASTER_MAP.md").unlink()
        with patch.object(drive, "executable", return_value="test"):
            self.call("doctor", "--deep")
            self.assertFalse(self.logs)
            self.assertFalse((self.home / "recovery/mirror.json").exists())
            index = self.m / "docs/IDX_DOCS.md"
            index.unlink()
            self.call("doctor", fail=True)
            self.assertFalse(index.exists())
            self.assertFalse(self.logs)

    def test_connected_memory_never_uploads_to_drive(self):
        self.project()
        self.call("install", "--target", "all", "--workspace", self.profile)
        opts = ("--workspace", self.profile)
        self.call("memory", "connect", *opts, "--project", "YT1")
        self.logs.clear()
        before = core.contents(self.home)
        for flags in ((), ("--requested",)):
            result = self.call("memory", "save", *opts, "--topic", "sample", "--text", "Keep this",
                               "--why", "Needed for later", *flags)
            self.assertIn("[SKIPPED]", result)
        self.assertIn("Evren", self.call("memory", "recall", *opts))
        self.assertEqual(before, core.contents(self.home))
        self.assertFalse(self.logs)
