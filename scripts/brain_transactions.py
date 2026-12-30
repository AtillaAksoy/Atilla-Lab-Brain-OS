"""Recoverable local publication and evidence for archived Brain OS files."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from brain_core import KEY, atomic, contents, digest, disjoint, inside, linked, read, require, verified_copy


def signature(args):
    # Retain no user-supplied description, source path or conversation in the journal.
    values = {k: v for k, v in vars(args).items()
              if k not in ("func", "home", "purge_scratch", "session")}
    if values.get("file"):
        values["file"] = str(Path(values["file"]).expanduser().resolve())
    # A retry may specify the already allocated ID explicitly.
    values.pop("id", None)
    values.pop("key", None)
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def pending(home):
    for name in sorted(inside(home, "pending").glob("*.json")):
        doc = json.loads(read(name))
        record = doc["receipt"]
        require(KEY.fullmatch(name.stem) and name.stem == record["key"]
                and isinstance(record["manifest"], dict), "Invalid interrupted operation.")
        yield doc


def resume(args, session=None):
    for item in pending(args.home):
        record = item["receipt"]
        if record.get("session") != session:
            continue
        if item["request"] == signature(args):
            requested = getattr(args, "id", None) or getattr(args, "key", None)
            require(not requested or requested.strip().upper() == record["key"], "Interrupted work has a different ID.")
            return item
        if session is not None:
            require(False, "Unfinished delivery. Retry session close with the original options.")
        if item.get("source") == source_hash(args):
            require(False, f"Retry interrupted registration {record['key']} with its original options.")


def source_hash(args):
    path = getattr(args, "file", None)
    if path:
        resolved = os.path.normcase(str(Path(path).expanduser().resolve()))
        return hashlib.sha256(resolved.encode()).hexdigest()


def pending_path(home, key):
    require(KEY.fullmatch(key), "Invalid transaction ID.")
    return inside(home, f"pending/{key}.json")


def prepare(args, receipt, meta=None, date=None):
    name = pending_path(args.home, receipt["key"])
    require(not name.exists(), "This ID has an unfinished operation.")
    doc = {"request": signature(args), "receipt": receipt, "meta": meta,
           "source": source_hash(args), "date": date}
    atomic(name, json.dumps(doc, ensure_ascii=False))
    return doc


def bind_remote(home, pending, pointer, manifest, meta=None):
    """Persist the allocated remote ID before uploading any tree contents."""
    require(not pending["receipt"]["pointer"], "Remote transaction is already bound.")
    pending["receipt"].update(pointer=pointer, manifest=manifest)
    pending["meta"] = meta
    atomic(pending_path(home, pending["receipt"]["key"]), json.dumps(pending, ensure_ascii=False))


def publish_local(home, source, receipt):
    """Only a fully verified staged copy can occupy the final archive name."""
    pointer, expected = receipt["pointer"], receipt["manifest"]
    require(pointer.startswith("vault://"), "Invalid local transaction.")
    dest = inside(home, pointer[8:])
    disjoint(source, dest)
    require(contents(source) == expected, "Original files changed. Review the interrupted archive.")
    if dest.exists():
        require(contents(dest) == expected, "Unfinished archive differs. Preserve both copies for review.")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".brain-") as stage:
        copy = Path(stage) / "archive"
        verified_copy(source, copy)
        require(contents(copy) == expected == contents(source), "Source changed before publication.")
        require(not dest.exists() and not linked(dest), "Archive destination became occupied.")
        os.rename(copy, dest)
    require(contents(dest) == expected, "Archive changed during publication.")


def ledger(home):
    path = inside(home, "recovery/receipts.json")
    data = json.loads(read(path)) if path.exists() else {}
    require(isinstance(data, dict), "Invalid receipt index.")
    return data


def track(home, key, pointer, path, known=None):
    """Keep expectations outside receipts/ so losing it cannot silently downgrade verification."""
    known = ledger(home) if known is None else known
    evidence = {"pointer": pointer, "sha256": digest(path)}
    if key in known:
        require(known[key] == evidence, f"Receipt changed: {key}. Restore a trusted copy.")
    else:
        known[key] = evidence
        atomic(inside(home, "recovery/receipts.json"), json.dumps(known, sort_keys=True, ensure_ascii=False))


def receipt_for(home, key, pointer, known=None):
    if not KEY.fullmatch(key):
        return
    path = inside(home, "receipts/" + key + ".json")
    known = ledger(home) if known is None else known
    if key in known:
        require(path.is_file() and known[key]["pointer"] == pointer and known[key]["sha256"] == digest(path),
                f"Missing or changed receipt: {key}. Restore a verified backup.")
    if path.exists():
        receipt = json.loads(read(path))
        require(receipt["key"] == key and receipt["pointer"] == pointer and isinstance(receipt["manifest"], dict),
                "Receipt and catalog disagree.")
        return receipt


def resolve_manifest(home, catalog, pointer, vault):
    known = ledger(home)

    def matches(other):
        if pointer == other:
            return True
        if pointer.startswith("vault://") and other.startswith("vault://"):
            left, right = pointer[8:].replace("\\", "/"), other[8:].replace("\\", "/")
            if left == right:
                return True
            if left.casefold() == right.casefold():
                return inside(vault, left).samefile(inside(vault, right))
        return False

    keys = {(k, p) for k, p in catalog if matches(p)}
    keys.update((k, r["pointer"]) for k, r in known.items() if matches(r["pointer"]))
    manifests = []
    for key, original in keys:
        receipt = receipt_for(home, key, original, known)
        if receipt:
            manifests.append(receipt["manifest"])
    if manifests:
        require(all(m == manifests[0] for m in manifests), "Conflicting receipts for this pointer.")
        return manifests[0]
