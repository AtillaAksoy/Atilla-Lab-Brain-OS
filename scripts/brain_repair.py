"""Local, lock-protected repairs. Never learn new checksums from a damaged archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import brain_drive as drive
import brain_install as agents
import brain_workspace as workspace_rules
from brain_core import (
    KEY, KINDS, ROW, SESSIONS, atomic, contents, digest, inside, linked, load, read,
    require, verified_copy,
)

CHECKPOINT = "recovery/mirror.json"
MIRROR_DIRS = ("projects", "content", "sessions", "assets", "docs", "skills")


def checksum(device, files):
    data = json.dumps([device, files], sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def mirror_path(mirror, rel):
    # The checkpoint is data, never a list of arbitrary filesystem destinations.
    require(isinstance(rel, str) and (rel == SESSIONS or (
        "/" in rel and "~" not in rel and drive.decode_name(rel.replace("/", "~")) == rel
    )), f"Unexpected recovery path: {rel}")
    return inside(mirror, rel)


def saved_files(home, cfg):
    if cfg["backend"] != "local":
        return {}
    src = inside(home, CHECKPOINT)
    if not src.exists():
        return {}
    doc = json.loads(read(src))
    require(isinstance(doc, dict) and isinstance(doc.get("files"), dict)
            and doc.get("sha256") == checksum(cfg["device"], doc["files"])
            and all(isinstance(text, str) for text in doc["files"].values()),
            "Invalid recovery checkpoint. Restore a trusted backup before continuing.")
    return doc["files"]


def check_rows(rel, original, current):
    """Protect editable notes without accepting an empty or cut-off replacement."""
    if current == original:
        return
    if rel.startswith("projects/"):
        old = original.replace("\r\n", "\n").rstrip()
        new = current.replace("\r\n", "\n").rstrip()
        require(new and not (len(new) < len(old) and old.startswith(new)),
                f"Possible truncated project note: {rel}. Review the saved copy before writing.")
        return

    def entries(text):
        return [raw.strip() for raw in text.splitlines() if ROW.match(raw.strip())]

    prior, actual = entries(original), entries(current)
    require(current.strip() and len(actual) >= len(prior),
            f"Catalog lost records: {rel}. Run doctor before writing.")
    for before, after in zip(prior, actual):
        if before != after:
            fields = before.split(" | ")
            require(rel == SESSIONS and len(fields) == 6 and fields[3] == "ACTIVE"
                    and " | ".join(fields[:3] + ["CLOSED"] + fields[4:]) == after,
                    f"Changed catalog row: {rel}. Run doctor or review the backup.")
    if rel != SESSIONS:
        for raw in actual[len(prior):]:
            require(raw.rsplit(" | ", 1)[-1].startswith(("vault://", "gdrive://")),
                    f"Incomplete catalog row: {rel}.")


def preflight(home, allow_cloud_recovery=False):
    """Avoid replacing an absent index with an empty one on a later write."""
    if not inside(home, "config.json").is_file():
        require(not inside(home, CHECKPOINT).exists(), "Missing config. Restore a trusted backup.")
        return
    cfg = load(home)
    mirror = Path(cfg["mirror_dir"])
    if cfg["backend"] == "gdrive":
        if not allow_cloud_recovery:
            for rel in cfg["gdrive"].get("synced", {}):
                path = mirror_path(mirror, rel)
                require(path.is_file() and path.stat().st_size,
                        f"Missing synced catalog: {rel}. Run sync before writing.")
        return
    for rel, text in saved_files(home, cfg).items():
        path = mirror_path(mirror, rel)
        require(path.is_file(), f"Missing {rel}. Run doctor before writing.")
        check_rows(rel, text, path.read_bytes().decode("utf-8"))


def checkpoint(home, reviewed=None):
    """One local snapshot of Markdown metadata, never payloads or cloud data."""
    cfg = load(home)
    if cfg["backend"] != "local":
        return
    mirror = Path(cfg["mirror_dir"])
    files = {}
    for p in [inside(mirror, SESSIONS), *drive.local_catalogs(mirror)]:
        rel = p.relative_to(mirror).as_posix()
        files[rel] = mirror_path(mirror, rel).read_bytes().decode("utf-8")
    previous = saved_files(home, cfg)
    require(previous.keys() <= files.keys(), "Missing catalog. Recovery checkpoint preserved.")
    for rel, old in previous.items():
        if reviewed and rel in reviewed:
            require(files[rel] == reviewed[rel], "Note changed during review. Retry doctor.")
        else:
            check_rows(rel, old, files[rel])
    if files != previous:
        data = {"files": files, "sha256": checksum(cfg["device"], files)}
        atomic(inside(home, CHECKPOINT), json.dumps(data, sort_keys=True, ensure_ascii=False))


def create_file(path, data):
    """Exclusive creation also protects an edit made after the initial scan."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


class Doctor:
    def __init__(self, args, cfg):
        self.home = args.home
        self.check_only = args.check_only
        self.cfg = cfg
        self.mirror = Path(cfg["mirror_dir"])
        self.changes = 0
        self.reviewed = {}

    def report(self, message):
        self.changes += 1
        print(f"[REPAIRED] {message}")

    def directory(self, path):
        require(not linked(path), f"Refusing linked directory: {path}")
        if not path.exists():
            require(not self.check_only, f"Missing folder: {path}")
            path.mkdir(parents=True)
            self.report(f"Recreated directory {path} (structure only)")
        require(path.is_dir(), f"Expected directory: {path}")

    def missing(self, path, data):
        require(not linked(path), f"Refusing linked file: {path}")
        if not path.exists():
            require(not self.check_only, f"Missing file: {path}")
            create_file(path, data)
            require(digest(path) == agents.sha(data), f"Restore failed: {path}")
            self.report(f"Restored {path}")
        require(path.is_file(), f"Expected regular file: {path}")

    def storage(self):
        saved = saved_files(self.home, self.cfg)
        # Validate every destination before restoring anything from the snapshot.
        targets = [(rel, mirror_path(self.mirror, rel), text) for rel, text in saved.items()]
        for sub in MIRROR_DIRS:
            self.directory(inside(self.mirror, sub))
        for rel, path, text in targets:
            data = text.encode("utf-8")
            self.missing(path, data)
            current = path.read_bytes()
            if rel.startswith("projects/"):
                value = current.decode("utf-8")
                old = text.replace("\r\n", "\n").rstrip()
                new = value.replace("\r\n", "\n").rstrip()
                if old and len(new) < len(old) and old.startswith(new):
                    require(not self.check_only, f"Shortened project note: {rel}. Inspect both versions.")
                    prior = self.backup(path)
                    require(current == prior.read_bytes() == path.read_bytes(), "Note changed during repair.")
                    if not new:
                        atomic(path, data)
                        require(path.read_bytes() == data, "Project note recovery failed.")
                        self.report(f"Recovered empty note {rel}")
                    else:
                        # Respect intentional edits while retaining the full, validated previous text.
                        full = prior.with_suffix(".previous.md")
                        create_file(full, data)
                        require(full.read_bytes() == data, "Could not preserve previous note.")
                        self.reviewed[rel] = value
                        print(f"[WARNING] Kept shorter note {rel}. Compare previous version: {full}")
                continue
            if current != data and data.startswith(current):
                require(not self.check_only, f"Truncated catalog: {rel}")
                prior = self.backup(path)
                require(prior.read_bytes() == path.read_bytes() == current, "Catalog changed during repair.")
                atomic(path, data)
                require(path.read_bytes() == data, f"Catalog verification failed: {rel}")
                self.report(f"Recovered truncated catalog {rel}")
            else:
                check_rows(rel, text, current.decode("utf-8"))
        for rel in (SESSIONS, *(kind[0] for kind in KINDS.values())):
            require(inside(self.mirror, rel).is_file(),
                    f"Missing catalog: {rel}. No local copy available. Restore a backup.")
        self.directory(inside(self.home, "workspaces"))
        vault = Path(self.cfg["vault_dir"])
        require(not linked(vault) and vault.resolve() == vault, "Invalid vault path.")
        if vault == self.home / "vault" and self.cfg["backend"] == "local":
            for part in ("projects", "shared"):
                self.directory(inside(vault, part))
        require(vault.is_dir(), "Vault unavailable. Check the configured storage location.")

    def backup(self, path):
        folder = inside(self.home, "recovery/backups")
        folder.mkdir(exist_ok=True, parents=True)
        dest = Path(tempfile.mkdtemp(dir=folder)) / path.name
        verified_copy(path, dest)
        print(f"[BACKUP] {dest}")
        return dest

    def master_map(self, text):
        target = inside(self.mirror, "_MASTER_MAP.md")
        if not target.exists():
            self.missing(target, text.encode("utf-8"))
        elif target.read_bytes() != text.encode("utf-8"):
            require(not self.check_only, "Outdated or damaged master map.")
            prior = self.backup(target)
            require(digest(prior) == digest(target), "Master map changed during repair.")
            atomic(target, text)
            self.report("Rebuilt master map")
        require(read(target) == text, "Master map verification failed.")

    def installation(self, workspace, strict=False):
        known = agents.manifest(self.home)["files"]
        require(isinstance(known, dict), "Invalid installation manifest.")
        if not known:
            return
        # Only use paths derived from the trusted distribution and the explicit
        # workspace. Never write to an arbitrary filename from installed.json.
        if workspace:
            root = Path(os.path.abspath(Path(workspace).expanduser()))
            require(root.is_dir() and root.resolve() == root and not linked(root),
                    "Select an existing unlinked workspace.")
            plan = agents.plan(argparse.Namespace(home=self.home, target="all", workspace=str(root)))
        else:
            plan = agents.runtime_plan(self.home)
        for path, data in plan.items():
            if not path.exists() and known.get(str(path)) == agents.sha(data):
                self.missing(path, data)
        agents.inspect(self.home, workspace, strict)
        if workspace:
            roots = [root]
        elif strict:
            roots = [Path(name) for name in agents.manifest(self.home).get("workspaces", {})]
        else:
            roots = [Path(name) for name in agents.manifest(self.home).get("workspaces", {})
                     if Path(name).is_dir()]
        for root in roots:
            if workspace_rules.binding_path(self.home, root).exists():
                workspace_rules.binding(self.home, root)

    def delivery(self, key, pointer, sessions, deep):
        """Only the original session output can repair a local archived delivery."""
        if not KEY.fullmatch(key) or not pointer.startswith("vault://projects/"):
            return
        vault = Path(self.cfg["vault_dir"])
        if vault != self.home / "vault" or self.cfg["backend"] != "local":
            return
        rel = pointer[len("vault://"):]
        target = inside(vault, rel)
        if target.exists() and not deep:
            return
        record = inside(self.home, f"receipts/{key}.json")
        if not record.is_file():
            return
        receipt = json.loads(read(record))
        require(isinstance(receipt, dict) and receipt.get("key") == key
                and receipt.get("pointer") == pointer, f"Receipt mismatch: {key}")
        expected = receipt["manifest"]
        current = contents(target) if target.exists() else None
        if current is not None and current == expected:
            return True
        require(not self.check_only, f"Missing or damaged archive: {key}")
        uid = receipt.get("session")
        require(uid in sessions, f"No matching closed session for {key}. Restore a verified backup.")
        folder, project = sessions[uid]
        require(re.fullmatch(rf"projects/{re.escape(project)}/deliverables/\d{{4}}-\d{{2}}/{re.escape(key)}__[\w-]+", rel),
                f"Unexpected delivery path: {key}")
        copy = inside(folder, ".receipt.json")
        source = inside(folder, "out")
        require(copy.is_file() and json.loads(read(copy)) == receipt and source.is_dir()
                and "meta.md" in expected and contents(source) == expected,
                f"No verified output for {key}. Restore from a trusted backup.")
        if current is None:
            verified_copy(source, target)
            self.report(f"Restored delivery {key} from {uid}")
        else:
            require(target.is_dir() and current.keys() <= expected.keys()
                    and all((value is None) == (expected[k] is None) for k, value in current.items()),
                    f"Unexpected files or file types in {key}. Review manually.")
            for name, value in sorted(expected.items()):
                if name in current and current[name] == value:
                    continue
                dst = inside(target, name)
                if value is None:
                    self.directory(dst)
                    continue
                src = inside(source, name)
                if name not in current:
                    verified_copy(src, dst)
                else:
                    prior = self.backup(dst)
                    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
                        staged = Path(tmp) / "verified"
                        verified_copy(src, staged)
                        require(digest(staged) == value and digest(dst) == digest(prior) == current[name],
                                "File changed during repair.")
                        os.replace(staged, dst)
                self.report(f"Restored {key}/{name}")
        require(contents(target) == expected, f"Delivery verification failed: {key}")
        return True
