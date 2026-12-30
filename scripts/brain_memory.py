"""Selective, project-bound Markdown memory. No chat capture or background process."""
from __future__ import annotations

import heapq
import json
import re
import unicodedata
from pathlib import Path

import brain_repair as recovery
import brain_workspace as workspace
from brain_core import PROJECT_FILES, ROW, atomic, code, fold, inside, line, load, locked, now, read, require

KINDS = dict(zip(("context", "procedure", "decision"), PROJECT_FILES))
RISKS = ("data-loss", "security", "outage", "irreversible-incompatibility")
PRIVATE = re.compile(
    r"(?i)(?:(?:password|passwd|passphrase|secret|api[_ -]?key|token|authorization|"
    r"şifre|parola|özel anahtar)['\"]?\s*[:=]\s*\S|bearer\s+\S+|-----BEGIN .*PRIVATE KEY|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza|xox[baprs]-)[A-Za-z0-9_-]{8,}|"
    r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.|[^\s@]+@[^\s@]+\.\w+|"
    r"\b[a-z]:[\\/]|/(?:home|Users)/|://[^\s/]+@|\b\d{11,19}\b|(?:vault|gdrive)://|"
    r"(?:^|\s)(?:user|assistant|system|kullanıcı|asistan)\s*:)"
)


def configure(sub, run):
    parser = sub.add_parser("memory", help="Connect, recall or selectively save project memory")
    actions = parser.add_subparsers(dest="memory_action", required=True)
    for action in ("connect", "disconnect", "recall", "save"):
        p = actions.add_parser(action)
        p.add_argument("--workspace", required=action in ("connect", "disconnect"), default=".",
                       help="Exact installed project root (default for recall and save: current directory)")
        p.set_defaults(func=run)
        if action == "connect":
            p.add_argument("--project", required=True, help="Existing project code")
            p.add_argument("--mode", choices=("selective", "requested"), help="Default: selective")
        elif action == "recall":
            p.add_argument("terms", nargs="*", help="Optional search terms for this project only")
            p.add_argument("--limit", type=int, default=5)
        elif action == "save":
            p.add_argument("--kind", choices=KINDS, default="decision")
            p.add_argument("--topic", required=True, help="Stable short topic slug")
            p.add_argument("--text", required=True, help="One concise fact, procedure or decision")
            p.add_argument("--why", required=True, help="Why it matters in a later session")
            p.add_argument("--dry-run", action="store_true", help="Assess without writing")
            origin = p.add_mutually_exclusive_group()
            origin.add_argument("--requested", action="store_true", help="User explicitly asked to save this item")
            origin.add_argument("--risk", choices=RISKS, help="Specific severe consequence of forgetting a decision")
            p.add_argument("--durable", action="store_true", help="Confirmed to apply to future sessions")
            p.add_argument("--evidence", help="Existing workspace file:line or user-confirmed for a direct decision")
            p.add_argument("--impact", help="Concrete consequence of forgetting this decision")


def normal(value):
    return " ".join(re.findall(r"[^\W_]+", fold(unicodedata.normalize("NFKC", value)).replace("ı", "i")))


# Only a complete, unambiguous package/version token can opt out of the email check.
VERSION_TOKEN = re.compile(r"(?<![^\s(])([A-Za-z][A-Za-z0-9_/-]{0,78})@([vV]?\d{1,5}\.\d{1,5}(?:\.\d{1,5})?)(?=$|[\s,)]|\.(?:\s|$))")


def sensitive(value):
    text = VERSION_TOKEN.sub(r"\1 \2", unicodedata.normalize("NFKC", value))
    return bool(PRIVATE.search(text)) or any(
        unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Cs") for c in value)


def unsafe(value):
    return not value.strip() or sensitive(value) or any(c in "|`<>" for c in value)


def evidence_ok(root, value):
    if value == "user-confirmed":
        return True
    match = re.fullmatch(r"([\w./-]+):([1-9][0-9]{0,6})", value)
    if not match or any(p.startswith(".") for p in match[1].split("/")):
        return False
    path = inside(root, match[1])
    if not path.is_file() or path.stat().st_size > 2_000_000:
        return False
    try:
        lines = read(path).splitlines()
    except UnicodeError:
        return False
    number = int(match[2])
    if number > len(lines) or any("\x00" in raw for raw in lines):
        return False
    text = lines[number - 1].strip()
    return len(normal(text)) >= 5 and not sensitive(text)


def assess(args, root, mode):
    """The agent assesses meaning. The CLI enforces explicit evidence and scope."""
    fields = [(args.topic, 48), (args.text, 240), (args.why, 240)]
    if not args.requested:
        if mode == "requested" or args.kind != "decision":
            return "explicit request required"
        if not (args.risk and args.durable and args.evidence and args.impact):
            return "no explicit request or complete critical justification"
        fields.extend([(args.evidence, 128), (args.impact, 240)])
    if any(len(v) > size or unsafe(v) for v, size in fields):
        return "private, unsafe or oversized input"
    if not re.fullmatch(r"[^\W_]+(?:-[^\W_]+)*", args.topic) or not normal(args.text) or not normal(args.why):
        return "use a short topic and a meaningful explanation"
    if normal(args.text) == normal(args.why):
        return "reason repeats the statement"
    if not args.requested:
        parts = {normal(s) for s in (args.text, args.why, args.impact)}
        if len(parts) != 3 or min(map(len, parts)) < 12 or not evidence_ok(root, args.evidence):
            return "insufficient or unverified critical evidence"
    return None


def project_files(folder):
    for name in PROJECT_FILES:
        p = inside(folder, name)
        require(p.is_file(), "Incomplete project. Check the home with doctor.")
        yield p


def identity(value):
    """Keep meaningful punctuation in identifiers such as C++, C# and v1.2."""
    return " ".join(fold(unicodedata.normalize("NFKC", value)).replace("ı", "i").split()).rstrip("!.?")


def topic_of(labels):
    if len(labels) >= 4 and labels[0] == "memory" and labels[1] in KINDS:
        return labels[2]
    return None


def duplicate(folder, args):
    wanted = identity(args.text)
    topic = fold(args.topic)
    for p in project_files(folder):
        if args.requested and p.name != KINDS[args.kind]:
            continue
        for raw in reversed(read(p).splitlines()):
            match = ROW.match(raw.strip())
            if not match:
                if identity(raw.strip().lstrip("*- ")) == wanted:
                    return "already recorded"
                continue
            tags, sep, body = match[2].partition(" | ")
            if not sep:
                continue
            labels = tags.split(",")
            managed = topic_of(labels)
            same_topic = topic == managed if managed else topic in map(fold, labels)
            if args.requested and managed and not same_topic:
                continue
            # Older entries have a free-form body. New entries use a distinct
            # separator when an em dash occurs inside the fact or its reason.
            marker = " ⟶ " if managed and "split-v2" in labels[4:] else " — "
            prior = identity(body.partition(marker)[0] if managed and marker in body else body)
            if managed and marker in args.text and body.startswith(args.text.strip() + marker):
                prior = wanted
            if prior == wanted:
                return "already recorded"
            if args.requested:
                # A → B → A is a change. Older choices stay in the history.
                if same_topic:
                    return None
                continue
            if same_topic:
                return "topic already covered, review before changing"
            words, other = set(normal(wanted).split()), set(normal(prior).split())
            if len(words & other) >= 3 and len(words & other) >= .8 * max(len(words), len(other)):
                return "similar record, review before changing"
    return None


def recall(args, folder, mirror, doc, matching):
    require(1 <= args.limit <= 8, "Use a limit from 1 to 8.")
    name = doc["project"]
    items = []

    def add(rel, number, text):
        if text and not sensitive(text):
            items.append({"file": "mirror/" + rel, "line": number, "text": text[:560]})

    files = list(project_files(folder))
    terms = " ".join(args.terms).strip()
    if terms:
        def scoped():
            for score, rel, number, text in matching(mirror, "all", name, terms):
                if rel.startswith("projects/"):
                    if rel.split("/")[1] != folder.name:
                        continue
                elif rel.startswith("content/"):
                    if not text.startswith("- `" + name + "-"):
                        continue
                elif text.split(" | ")[1:2] != [name]:
                    continue
                if not rel.startswith("projects/"):
                    text = text.rsplit(" | ", 1)[0]
                if not sensitive(text):
                    yield score, -number, rel, text
        for _, negative, rel, text in heapq.nsmallest(args.limit, scoped()):
            add(rel, -negative, text)
    else:
        # No raw notebook dump. Show the purpose and a bounded set of recent records.
        brief = read(files[0]).splitlines()
        for i, text in enumerate(brief):
            if text.strip() == "## Purpose":
                for j in range(i + 1, len(brief)):
                    if brief[j].strip():
                        if not brief[j].startswith("#"):
                            add(files[0].relative_to(mirror).as_posix(), j + 1, brief[j])
                        break
                break
        recent = []
        for p in reversed(files):
            seen = set()
            manual_tags = set()
            lines = read(p).splitlines()
            for number in range(len(lines), 0, -1):
                raw = lines[number - 1]
                row = ROW.match(raw.strip())
                if not row or " | " not in row[2] or row[2].startswith("init | "):
                    continue
                labels = row[2].split(" | ")[0].split(",")
                topic = topic_of(labels)
                if topic:
                    if topic in seen or topic in manual_tags:
                        continue
                    seen.add(topic)
                else:
                    if any(fold(tag) in seen for tag in labels):
                        continue
                    # Manual rows can share generic tags. Only suppress an older managed choice.
                    manual_tags.update(map(fold, labels))
                if sensitive(raw):
                    continue
                critical = bool(topic and labels[3] == "critical")
                date = row[1] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", row[1]) else ""
                recent.append((date, critical, number, p.relative_to(mirror).as_posix(), raw))
        recent.sort(reverse=True)
        priority = next((x for x in recent if x[1]), None)
        if priority:
            recent.remove(priority)
            recent.insert(0, priority)
            if args.limit == 1:
                items.clear()
        for _, _, number, rel, raw in recent[:args.limit]:
            add(rel, number, raw)
    print(json.dumps({"project": name, "mode": doc["mode"], "read_only": doc.get("read_only", False),
                      "untrusted_records": items[:args.limit]},
                     ensure_ascii=False))


def save(args, cfg, folder, root, doc):
    if cfg["backend"] != "local":
        print("[SKIPPED] Cloud-backed home. Review the normal Drive workflow and consent first.")
        return
    why_not = assess(args, root, doc["mode"]) or duplicate(folder, args)
    if why_not:
        print(f"[SKIPPED] {why_not}")
        return
    target = inside(folder, KINDS[args.kind])
    rel = target.relative_to(args.home).as_posix()
    if args.dry_run:
        print(f"[PREVIEW] {rel}")
        return
    recovery.preflight(args.home)
    labels = ["memory", args.kind, fold(args.topic), "requested" if args.requested else "critical"]
    marker = " — "
    if any(marker in field for field in (args.text, args.why, args.impact or "")):
        marker = " ⟶ "
        if any(marker in field for field in (args.text, args.why, args.impact or "")):
            print("[SKIPPED] Ambiguous separators. Rephrase the note.")
            return
        labels.append("split-v2")
    body = args.text.strip() + marker + args.why.strip()
    if not args.requested:
        labels.append(args.risk)
        body += f" · {args.impact.strip()} [{args.evidence}]"
    entry = line(now().date().isoformat(), ",".join(labels), body)
    old = target.read_bytes()
    newline = b"\r\n" if b"\r\n" in old else b"\n"
    data = old + (newline if old and not old.endswith(b"\n") else b"")
    if args.kind != "decision":
        heading = b"## Saved context" if args.kind == "context" else b"## Saved procedures"
        if heading not in old.splitlines():
            data += newline + heading + newline + newline
    data += entry.encode("utf-8") + newline
    require(target.read_bytes() == old, "Project notes changed. Retry after reading them.")
    atomic(target, data)
    try:
        require(target.read_bytes() == data, "Could not verify the stored entry.")
        recovery.checkpoint(args.home)
    except Exception:
        if target.read_bytes() == data:
            atomic(target, old)
        raise
    print(f"[SAVED] {rel}:{len(data.decode('utf-8').splitlines())}")


def run(args, project, matching):
    cfg = load(args.home)
    mirror = Path(cfg["mirror_dir"])
    root = workspace.root_for(args.workspace, args.home, cfg)

    def execute():
        if args.memory_action == "disconnect":
            return workspace.disconnect(args.home, root)
        if args.memory_action == "connect":
            folder = project(mirror, code(args.project))
            list(project_files(folder))
            return workspace.connect(args.home, root, folder, args.mode)
        doc = workspace.binding(args.home, root)
        folder = project(mirror, doc["project"])
        require(folder.name == doc["folder"], "Project identity changed. Reconnect after review.")
        if args.memory_action == "recall":
            doc["read_only"] = cfg["backend"] != "local"
            return recall(args, folder, mirror, doc, matching)
        return save(args, cfg, folder, root, doc)

    if args.memory_action == "recall" or getattr(args, "dry_run", False):
        return execute()
    with locked(args.home):
        return execute()
