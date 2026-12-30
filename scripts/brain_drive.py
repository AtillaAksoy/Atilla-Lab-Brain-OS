"""Google Antigravity gdrive transport. All Drive writes are explicit and verified."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from brain_core import (BrainError, PROJECT_FILES, ROOT, SESSIONS, atomic, contents, digest,
                        inside, linked, publish, read, require, safe_name, save)

FOLDER = "application/vnd.google-apps.folder"
LAYOUT = {"indexes_fid": "00_INDEXES", "shared_assets_fid": "00_SHARED_ASSETS", "projects_fid": "01_PROJECTS"}


def executable():
    explicit = os.getenv("BRAIN_OS_GDRIVE")
    if explicit:
        return str(Path(explicit).expanduser()) if Path(explicit).expanduser().is_file() else None
    candidate = shutil.which("gdrive")
    if candidate and Path(candidate).suffix.lower() not in (".cmd", ".bat"):
        return candidate
    local = Path.home() / ".gemini/antigravity/plugin_data/gdrive/bin"
    builds = [p for p in local.glob("gdrive-*") if re.fullmatch(r"gdrive-\d+(\.exe)?", p.name)]
    return str(max(builds, key=lambda p: p.stat().st_mtime)) if builds else None


def fid(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", value), "Invalid Drive ID.")
    return value


def run(*args):
    exe = executable()
    require(exe and Path(exe).suffix.lower() not in (".cmd", ".bat"), "Set BRAIN_OS_GDRIVE to an Antigravity gdrive executable.")
    for attempt in range(4):
        p = subprocess.run([exe, *map(str, args)], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=1800)
        if not p.returncode:
            return p.stdout.strip()
        err = p.stderr or p.stdout
        if attempt < 3 and any(s in err for s in ("429", "rateLimitExceeded", "RATE_LIMIT_EXCEEDED")):
            time.sleep(10)
            continue
        raise BrainError(f"Drive {args[1]} failed: {err[:500]}")


def mutation(*args):
    result = run("mutate", *args, "--json")
    try:
        data = json.loads(result)
    except json.JSONDecodeError:
        match = re.search(r"\bID:\s*([a-zA-Z0-9_-]+)\b", result)
        return fid(match[1] if match else None)
    require(isinstance(data, dict), "Missing Drive response.")
    record = data.get("file", data)
    require(isinstance(record, dict), "Unexpected Drive response.")
    return fid(record.get("id"))


def info(item):
    obj = json.loads(run("readonly", "info", fid(item), "--json"))
    require(isinstance(obj, dict), "Invalid Drive metadata.")
    data = obj.get("file", obj)
    require(isinstance(data, dict) and data.get("id", item) == item and not data.get("trashed"), "Invalid Drive item.")
    return data


def children(parent):
    # ls auto-paginates the selected folder. Never silently advance past a partial result.
    obj = json.loads(run("readonly", "ls", fid(parent), "--max", "0", "--json"))
    if isinstance(obj, dict):
        require(not obj.get("nextPageToken") and not obj.get("incompleteSearch"), "Incomplete Drive listing.")
        obj = obj.get("files", obj.get("items"))
    require(isinstance(obj, list), "Invalid Drive listing.")
    result = {}
    for data in obj:
        require(isinstance(data, dict), "Invalid Drive child.")
        name = safe_name(data["name"])
        fid(data["id"])
        require(name not in result, f"Duplicate Drive name: {name}")
        result[name] = data
    return result


def folder(parent, name, exclusive=False):
    old = children(parent).get(safe_name(name))
    if old:
        require(not exclusive and old.get("mimeType") == FOLDER, f"Drive destination exists: {name}")
        return old["id"]
    return mutation("mkdir", name, "--parent", fid(parent))


def bootstrap(cfg):
    gd = cfg["gdrive"]
    root = fid(gd.get("root_fid"))
    for field, name in LAYOUT.items():
        if not gd.get(field):
            gd[field] = folder(root, name)


def check_size(meta, path):
    size = str(meta.get("size", ""))
    require(size.isdecimal() and path.stat().st_size == int(size), f"Unverified Drive size for {path.name}.")


def download(item, path, meta=None):
    meta = meta or info(item)
    require(not path.exists() and not linked(path), f"Destination exists: {path}")
    if meta.get("mimeType") == FOLDER:
        path.mkdir()
        for name, child in children(item).items():
            download(child["id"], inside(path, name))
        return
    run("readonly", "download", fid(item), "--out", str(path))
    require(path.is_file() and not linked(path), f"Missing download: {path.name}")
    check_size(meta, path)
    if meta.get("sha256Checksum"):
        require(digest(path) == meta["sha256Checksum"].lower(), "Downloaded content differs.")


def send(path, parent, existing=None):
    before = digest(path)
    if existing:
        item = fid(existing)
        run("mutate", "update", item, str(path), "--mime-type", "text/markdown")
    else:
        item = mutation("upload", str(path), "--parent", fid(parent))
    meta = info(item)
    check_size(meta, path)
    remote = meta.get("sha256Checksum")
    if not remote:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "verified"
            download(item, copy, meta)
            remote = digest(copy)
    require(before == remote.lower() == digest(path), f"Drive content verification failed: {path.name}")
    return item


def remote_digest(item):
    meta = info(item)
    if meta.get("sha256Checksum"):
        return meta["sha256Checksum"].lower()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "remote"
        download(item, path, meta)
        return digest(path)


def verify_file(path, item):
    """Resume only a byte-identical file. Never update an existing payload."""
    require(item.get("mimeType") != FOLDER, f"Unexpected Drive folder: {path.name}")
    meta = info(item["id"])
    check_size(meta, path)
    require(digest(path) == remote_digest(item["id"]), f"Drive retry differs: {path.name}")
    return item["id"]


def upload_tree(path, parent):
    expected = contents(path)
    children_here = sorted(path.iterdir())
    remote = children(parent)
    require(remote.keys() <= {p.name for p in children_here}, "Unexpected files in interrupted Drive folder.")
    for child in children_here:
        old = remote.get(child.name)
        if child.is_dir():
            upload_tree(child, folder(parent, child.name))
        elif old:
            verify_file(child, old)
        else:
            send(child, parent)
    require(contents(path) == expected, "Local files changed during Drive upload.")
    require(children(parent).keys() == {p.name for p in children_here}, "Drive tree changed during upload.")


def fetch(item, dest, expected=None):
    meta = info(item)
    name = safe_name(meta["name"])
    target = inside(dest, name)
    require(not target.exists(), f"Destination exists: {target}")
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp) / name
        download(item, stage, meta)
        if expected is not None:
            require(contents(stage) == expected, "Drive archive differs from receipt.")
        publish(stage, target)
        require(contents(stage) == contents(target), "Retrieved content differs.")
    return target


def catalog_path(name):
    if name in PROJECT_FILES:
        return False
    return bool(re.fullmatch(r"(?:IDX_[A-Z0-9_]+|ASSET_[A-Z0-9_]+)\.md", name))


def local_catalogs(mirror):
    for sub in ("docs", "skills", "assets", "content"):
        for path in inside(mirror, sub).glob("*.md"):
            if catalog_path(path.name):
                yield path
    for name in PROJECT_FILES:
        yield from inside(mirror, "projects").glob("*/" + name)


def remote_name(rel):
    return rel.replace("/", "~")


def decode_name(name):
    if "~" in name:
        parts = name.split("~")
        if len(parts) == 3 and parts[0] == "projects" and parts[2] in PROJECT_FILES:
            require(re.fullmatch(r"[A-Z0-9]{2,10}__[\w-]+", parts[1]), "Invalid remote project.")
            return "/".join(parts)
        if len(parts) == 2 and parts[0] in ("skills", "docs", "assets", "content") and catalog_path(parts[1]):
            return "/".join(parts)
    if catalog_path(name):
        for prefix, sub in (("IDX_SKILLS", "skills"), ("IDX_DOCS", "docs"), ("ASSET_", "assets"), ("IDX_", "content")):
            if name.startswith(prefix):
                return sub + "/" + name
    return None


def session_snapshot(home, cfg):
    """Each device owns one status feed. Never import another host's workspace paths."""
    gd = cfg["gdrive"]
    path = Path(cfg["mirror_dir"]) / SESSIONS
    name = "sessions~" + cfg["device"] + ".md"
    lines = [row.rsplit(" | ", 1)[0] for row in read(path).splitlines() if row.startswith("- `")]
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / name
        atomic(scratch, "# Session status\n" + "\n".join(lines) + "\n")
        if gd.get("session_hash") == digest(scratch):
            return
        old = children(gd["indexes_fid"]).get(name)
        send(scratch, gd["indexes_fid"], old["id"] if old else None)
        gd["session_hash"] = digest(scratch)
        save(home, cfg)


def reset_template(rel, here, last):
    template = ROOT / "templates/mirror" / rel
    return bool(here and last and here != last and template.is_file() and digest(template) == here)


def before_write(cfg):
    """Do not allocate a local ID against a stale or uninitialized cloud view."""
    gd = cfg["gdrive"]
    base = gd.get("synced", {})
    mirror = Path(cfg["mirror_dir"])
    seen = set()
    for name, item in children(gd["indexes_fid"]).items():
        rel = decode_name(name)
        if not rel:
            continue
        require(rel not in seen, f"Ambiguous remote catalog: {rel}")
        seen.add(rel)
        path = inside(mirror, rel)
        require(path.is_file(), f"New remote catalog: {rel}. Run sync before writing.")
        here = digest(path)
        there = (item.get("sha256Checksum") or "").lower() or remote_digest(item["id"])
        require(there in (here, base.get(rel)) and not reset_template(rel, here, base.get(rel)),
                f"Remote catalog changed: {rel}. Run sync before writing.")


def sync(home, cfg, only=None):
    """Three-way checks. Missing files are restored. Divergent edits stop before transfer."""
    gd = cfg["gdrive"]
    mirror = Path(cfg["mirror_dir"])
    parent = fid(gd.get("indexes_fid"))
    base = gd.setdefault("synced", {})
    seeds = gd.setdefault("seeds", {})
    local = {p.relative_to(mirror).as_posix() for p in local_catalogs(mirror)}
    remote = {}
    for name, child in children(parent).items():
        rel = decode_name(name)
        if rel:
            require(rel not in remote, f"Ambiguous remote catalog: {rel}")
            remote[rel] = child
    actions = []
    with tempfile.TemporaryDirectory() as tmp:
        for n, rel in enumerate(sorted(local | remote.keys() | base.keys())):
            if only is not None and rel not in only:
                continue
            require(decode_name(remote_name(rel)) == rel, "Invalid synced catalog path.")
            path = inside(mirror, rel)
            here = digest(path) if path.exists() else None
            child = remote.get(rel)
            there = None
            staged = Path(tmp) / str(n)
            last = base.get(rel, seeds.get(rel))
            reset = reset_template(rel, here, last)
            if child:
                checksum = (child.get("sha256Checksum") or "").lower()
                if here and checksum == here:
                    check_size(child, path)
                    base[rel] = here
                    seeds.pop(rel, None)
                    continue
                if checksum and last == checksum and here and not reset:
                    there = last
                else:
                    download(child["id"], staged)
                    require(read(staged).strip(), f"Empty remote catalog: {rel}. Check backups.")
                    there = digest(staged)
            require(here or there, f"Both copies missing: {rel}. Restore a backup.")
            if here == there:
                base[rel] = here
                seeds.pop(rel, None)
                continue
            if here and there and last not in (here, there):
                raise BrainError(f"Catalog conflict: {rel}. Both copies retained. Reconcile before sync.")
            pull = there and (not here or here == last or reset)
            if not pull:
                require(read(path).strip(), f"Empty catalog: {rel}. Restore a verified copy.")
            actions.append((rel, path, staged, child, pull, here, there))
        for rel, path, staged, child, pull, here, there in actions:
            require((digest(path) if path.exists() else None) == here, "Local catalog changed during sync.")
            if pull:
                atomic(path, staged.read_bytes())
            else:
                outbound = Path(tmp) / remote_name(rel)
                shutil.copyfile(path, outbound)
                require(digest(outbound) == here, "Catalog changed before upload.")
                if child:
                    require(remote_digest(child["id"]) == there, f"Remote catalog changed during sync: {rel}")
                send(outbound, parent, child["id"] if child else None)
            expected = there if pull else here
            require(digest(path) == expected, f"Catalog changed during transfer: {rel}")
            seeds.pop(rel, None)
            base[rel] = expected
            save(home, cfg)
    save(home, cfg)
    return len(actions)
