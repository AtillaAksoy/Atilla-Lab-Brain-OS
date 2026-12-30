"""Install independent, opt-in skills. Never edit an assistant's global instructions."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from brain_core import ROOT, VERSION, atomic, digest, inside, linked, read, require

TARGETS = {
    "codex": ".agents/skills",
    "claude": ".claude/skills",
    "antigravity": ".gemini/config/skills",
    "cursor": ".cursor/skills",
    "generic": ".agents/skills",
}
SKILLS = ("brain-os", "brain-project-architect", "brain-session-isolation")


def workspace_root(value):
    require(str(value).strip(), "Provide a nonempty project path.")
    root = Path(os.path.abspath(Path(value).expanduser()))
    personal = Path.home().resolve()
    require(not linked(root) and root == root.resolve(), "Choose the real workspace path without links.")
    require(root != personal and root not in personal.parents and root.parent != root
            and not {s.lower() for s in root.parts} & {".codex", ".agents", ".claude", ".gemini", ".cursor"},
            "Choose a project, not a personal profile or home directory.")
    return root.resolve()


def profile(args):
    if args.workspace is not None:
        return workspace_root(args.workspace)
    require(args.agent_config_home is None or str(args.agent_config_home).strip(), "Empty agent profile.")
    return Path(args.agent_config_home or Path.home()).expanduser().resolve()


def targets(args):
    targets = ["codex", "claude", "antigravity", "cursor"] if args.target == "all" else [args.target]
    for target in targets:
        sub = TARGETS[target]
        if args.workspace and target == "antigravity":
            sub = ".agents/skills"
        yield target, inside(profile(args), sub)


def runtime_plan(home):
    runtime = inside(home, "runtime")
    files = {}
    for folder, pattern in (("scripts", "brain_*.py"), ("templates", "*"), ("skills", "*.md")):
        for source in (ROOT / folder).rglob(pattern):
            if source.is_file() and "__pycache__" not in source.parts:
                target = inside(runtime, source.relative_to(ROOT).as_posix())
                files[target] = source.read_bytes()
    require(runtime / "scripts/brain_os.py" in files, "Runtime sources missing.")
    return files


def plan(args):
    home = args.home
    cli = inside(home, "runtime/scripts/brain_os.py")
    files = runtime_plan(home)
    for target, base in targets(args):
        for name in SKILLS:
            src = ROOT / "skills" / name
            require((src / "SKILL.md").is_file(), f"Missing skill: {name}")
            for p in src.rglob("*.md"):
                dest = inside(base, p.relative_to(ROOT / "skills").as_posix())
                content = read(p)
                for placeholder, value in (("<BRAIN_OS_CLI>", cli), ("<BRAIN_OS_HOME>", home),
                                           ("<PYTHON>", Path(sys.executable))):
                    content = content.replace(placeholder, value.as_posix())
                files[dest] = content.encode("utf-8")
    return files


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest(home):
    path = inside(home, "installed.json")
    return json.loads(read(path)) if path.exists() else {"files": {}, "targets": {}}


def check_plan(args):
    files = plan(args)
    known = manifest(args.home)["files"]
    for path, data in files.items():
        if path.exists() or linked(path):
            require(path.is_file() and not linked(path), f"Occupied destination: {path}")
            current = digest(path)
            require(current in {sha(data), known.get(str(path))},
                    f"Existing custom file preserved: {path}. Choose a different profile or back it up manually.")
    return files


def install(args):
    files = check_plan(args)
    state = manifest(args.home)
    old = {}
    try:
        for path, data in files.items():
            previous = path.read_bytes() if path.exists() else None
            if previous != data:
                if previous is not None:
                    require(sha(previous) == state["files"].get(str(path)), f"File changed during install: {path}")
                if previous is None:
                    path.parent.mkdir(exist_ok=True, parents=True)
                    with path.open("xb") as out:
                        out.write(data)
                else:
                    atomic(path, data)
                old[path] = previous
            state["files"][str(path)] = sha(data)
        for name, base in targets(args):
            state["targets"][name] = str(base)
        if args.workspace:
            scoped = state.setdefault("workspaces", {})
            root = str(profile(args))
            scoped[root] = sorted(set(scoped.get(root, [])) | {key for key, _ in targets(args)})
        state["version"] = VERSION
        atomic(args.home / "installed.json", json.dumps(state, indent=2, ensure_ascii=False))
    except Exception:
        for path, data in reversed(list(old.items())):
            if data is None:
                if path.is_file() and digest(path) == sha(files[path]):
                    path.unlink()
            else:
                atomic(path, data)
        raise
    for name, base in targets(args):
        print(f"[OK] {name}: {base}")
    print(f"[OK] {len(old)} file(s) written. Runtime: {args.home / 'runtime'}")


def inspect(home, workspace=None, strict=False):
    state = manifest(home)
    selected = workspace_root(workspace) if workspace else None
    ignored = set()
    for folder in state.get("workspaces", {}):
        root = Path(folder)
        if selected and root != selected:
            ignored.add(root)
        elif not selected and not strict and not root.exists():
            print(f"[WARNING] Former workspace unavailable: {root}. Use doctor --all-workspaces to audit.")
            ignored.add(root)

    def elsewhere(path):
        # Ignore only recognized skill directories of another installation.
        return any(path.is_relative_to(root / area) for root in ignored
                   for area in (".agents/skills", ".claude/skills", ".cursor/skills"))

    for filename, checksum in state["files"].items():
        path = Path(filename)
        if elsewhere(path):
            continue
        require(path.is_file() and not linked(path) and digest(path) == checksum, f"Changed or missing: {path}")
    for target, location in state["targets"].items():
        if elsewhere(Path(location)):
            continue
        for name in SKILLS:
            path = Path(location) / name / "SKILL.md"
            content = read(path)
            require(content.startswith(f"---\nname: {name}\ndescription: ") and "<BRAIN_OS_" not in content
                    and (home / "runtime/scripts/brain_os.py").as_posix() in content
                    and home.as_posix() in content, f"Invalid skill contract: {path}")
        print(f"[OK] {target}: 3 skills verified")
