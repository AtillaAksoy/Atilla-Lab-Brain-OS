"""Shared file contracts. All paths are under a user-selected Brain OS home."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path

VERSION = "2.3.0"
ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    "skill": ("skills/IDX_SKILLS.md", "SKL", "shared/skills"),
    "doc": ("docs/IDX_DOCS.md", "DOC", "shared/docs"),
    "video": ("assets/ASSET_VIDEOS.md", "VID", "shared/assets/videos"),
    "motion": ("assets/ASSET_MOTION.md", "MOT", "shared/assets/motion"),
    "image": ("assets/ASSET_IMAGES.md", "IMG", "shared/assets/images"),
    "audio": ("assets/ASSET_AUDIO.md", "AUD", "shared/assets/audio"),
    "code": ("assets/ASSET_CODE.md", "MOD", "shared/assets/code"),
}
CODE = re.compile(r"[A-Z0-9]{2,10}")
KEY = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,62}-[0-9]{1,12}")
ROW = re.compile(r"^- `([^`]+)` \| (.*)$")
PROJECT_FILES = ("00_PROJECT_BIBLE.md", "01_SOP_PLAYBOOK.md", "02_DECISIONS_LOG.md")
SESSIONS = "sessions/ACTIVE_SESSIONS.md"


class BrainError(Exception):
    """A user-actionable error. The CLI converts this to a nonzero exit."""


def require(ok, message):
    if not ok:
        raise BrainError(message)


def now():
    return dt.datetime.now(dt.timezone.utc)


def stamp():
    return now().strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(s):
    v = str(s).strip()
    require(v and not re.search(r"[\x00-\x1f|`]", v), "Expected a single nonempty field without pipes or backticks.")
    return v


def fold(s):
    return unicodedata.normalize("NFC", s).casefold().replace("i\u0307", "i")


def slug(s):
    return re.sub(r"[\W_]+", "-", fold(s)).strip("-") or "untitled"


def tags(s):
    return ",".join(dict.fromkeys(slug(clean(x)) for x in s.split(",") if x.strip())) or "general"


def code(s):
    value = s.strip().upper()
    require(CODE.fullmatch(value), "Project code must have 2-10 ASCII letters or digits.")
    require(value not in {v[1] for v in KINDS.values()} and value not in {"SES", "GLOBAL"}, "Reserved project code.")
    safe_name(value)
    return value


def safe_name(name):
    require(name and name not in (".", "..") and name == name.strip().rstrip(".")
            and not re.search(r'[\x00-\x1f/\\:*?"<>|`]', name)
            and not re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name),
            f"Invalid path component: {name!r}")
    return name


def linked(path):
    if path.is_symlink():
        return True
    try:
        return bool(getattr(path.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024))
    except FileNotFoundError:
        return False


def inside(root, relative):
    require(not Path(relative).is_absolute(), "Relative path required.")
    path = root
    for part in str(relative).replace("\\", "/").split("/"):
        path = path / safe_name(part)
        require(not linked(path), f"Link or reparse point refused: {path}")
    require(root.resolve() in path.resolve().parents, "Path outside storage.")
    return path


def disjoint(a, b):
    a, b = a.resolve(), b.resolve()
    require(a != b and a not in b.parents and b not in a.parents, f"Overlapping locations: {a} and {b}")


def tree(root):
    require(not linked(root), f"Link or reparse point refused: {root}")
    if root.is_dir():
        for child in sorted(root.iterdir()):
            safe_name(child.name)
            yield from tree(child)
    else:
        require(root.is_file(), f"Not a regular file: {root}")
    yield root


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def contents(path):
    return {p.relative_to(path).as_posix(): digest(p) if p.is_file() else None for p in tree(path)}


def read(path):
    require(not linked(path), f"Refusing linked file: {path}")
    return path.read_text(encoding="utf-8")


def atomic(path, data):
    require(not linked(path), f"Refusing linked file: {path}")
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def append(path, row):
    original = read(path) if path.exists() else f"# Index · {path.stem}\n"
    atomic(path, original + ("" if not original or original.endswith("\n") else "\n") + row + "\n")


def publish(stage, target):
    """Exclusive creation, also when another process starts a fetch concurrently."""
    require(not target.exists() and not linked(target), f"Destination exists, choose an empty location: {target}")
    if stage.is_file():
        with stage.open("rb") as f, target.open("xb") as out:
            shutil.copyfileobj(f, out)
        shutil.copystat(stage, target)
    else:
        target.mkdir()
        for child in stage.iterdir():
            publish(child, target / child.name)


def verified_copy(src, dst):
    disjoint(src, dst)
    require(not dst.exists() and not linked(dst), f"Destination exists: {dst}")
    expected = contents(src)
    dst.parent.mkdir(exist_ok=True, parents=True)
    publish(src, dst)
    require(contents(dst) == expected == contents(src), f"Verification failed. Source retained: {src}")


@contextmanager
def locked(home, timeout=45):
    """Kernel locks are automatically released on exit, including interrupted runs."""
    home.mkdir(exist_ok=True, parents=True)
    lock = inside(home, ".brain.lock")
    with lock.open("a+b") as f:
        if f.tell() == 0:
            f.write(b"0")
            f.flush()
        deadline = time.monotonic() + timeout
        while True:
            f.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise BrainError("Another Brain OS writer is busy. Retry later.") from exc
                time.sleep(.05)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)


def resolve_home(value=None):
    return Path(value or os.getenv("BRAIN_OS_HOME") or "~/.brain-os").expanduser().resolve()


def load(home):
    path = home / "config.json"
    require(path.is_file(), f"No config at {home}. Run init first.")
    cfg = json.loads(read(path))
    require(isinstance(cfg, dict) and cfg.get("backend") in ("gdrive", "local"), "Invalid config.")
    require(Path(cfg["home"]) == home, "Unexpected home. Check config.json.")
    for key, name in (("mirror_dir", "mirror"), ("workspaces_dir", "workspaces")):
        require(Path(cfg[key]) == inside(home, name), f"Unexpected {key}. Check config.json.")
    require(Path(cfg["vault_dir"]).is_absolute(), "Expected absolute vault path.")
    return cfg


def save(home, cfg):
    atomic(home / "config.json", json.dumps(cfg, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def render(path, values):
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values[m[1]], read(ROOT / "templates" / path))


def rows(path):
    for ln in read(path).splitlines():
        m = ROW.match(ln.strip())
        if m:
            yield [m[1], *[x.strip() for x in m[2].split("|")]]


def line(*cols):
    return "- `" + clean(cols[0]) + "` | " + " | ".join(clean(c) for c in cols[1:])


def catalogs(mirror):
    for part in ("content", "skills", "docs", "assets"):
        yield from sorted(inside(mirror, part).glob("*.md"))


def records(mirror):
    for p in catalogs(mirror):
        for row in rows(p):
            yield row[0].upper(), row[-1]


def new_id(mirror, prefix, explicit=None):
    existing = {key for key, _ in records(mirror)}
    existing.update(p.stem for p in inside(mirror.parent, "receipts").glob("*.json"))
    existing.update(p.stem for p in inside(mirror.parent, "pending").glob("*.json"))
    if explicit:
        key = explicit.strip().upper()
        require(re.fullmatch(re.escape(prefix) + r"-[0-9]{1,12}", key), f"Expected {prefix}-NNN.")
        require(key not in existing, f"Duplicate ID: {key}")
        return key
    # Historical custom keys remain fetchable, but cannot break the numeric sequence.
    pattern = re.compile(re.escape(prefix) + r"-([0-9]{1,12})")
    nums = [int(m[1]) for k in existing if (m := pattern.fullmatch(k))]
    number = max(nums, default=0) + 1
    require(number < 10**12, f"ID range exhausted for {prefix}.")
    return f"{prefix}-{number:03d}"


def shard(mirror, base, limit):
    require(1 <= limit <= 100000, "Invalid shard size.")
    path = inside(mirror, base)
    i = 0
    while path.exists() and sum(1 for _ in rows(path)) >= limit:
        i += 1
        period = f"_Q{(now().month - 1)//3+1}" + (f"_{i}" if i > 1 else "")
        path = path.with_name(Path(base).stem + period + ".md")
    # Planning a write must not create an empty shard on failure.
    return path
