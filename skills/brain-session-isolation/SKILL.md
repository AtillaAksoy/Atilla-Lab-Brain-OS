---
name: brain-session-isolation
description: Start, resume, verify and close an isolated Brain OS work session. Use for project deliverables, parallel workspaces and recovery. Oturum açma ve teslim arşivleme.
---

# Brain OS sessions

Simple memory lookups need no session. In connected workspaces, follow the brain-os skill's `memory recall` and selective `memory save` guidance. Session work alone is not a reason to log a decision or upload files.

For inspection or read-only requests, use `doctor --check-only` throughout. Regular `doctor` can repair local data. Report backups, repairs and unresolved errors.

Use the installed CLI prefix in this file. On Windows PowerShell use `& "<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. On a POSIX shell use `"<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. If placeholders are unresolved, run `python scripts/brain_os.py` from the source checkout. Run `doctor` first. If the home is absent, ask which location to initialize. Never install other integrations implicitly.

1. Use `session list --active-only` to locate a known task or `session start --project YT1 --task intro --chat-id tab-a` with the chosen project. Save the exact SES ID and Session Dir.
2. Open SESSION_CONTEXT.md. Use scratch/ for temporary items, work/ for references and out/ for verified deliverables. Coordinate shared Git edits separately.
3. Run appropriate tests and inspect out/. Reserve meta.md for Brain OS. Use `session close --session EXACT_ID --title "Title" --tags topic` once, after approval to archive. Use `--bom ID1,ID2` to credit resources.
4. Confirm with `query "Title" --scope content --project YT1`, then `fetch ID --dest NEW_DIRECTORY` and check the files. Never purge scratch without explicit approval. A failed sync may follow a successful local commit. Inspect session list and retry sync before re-registering.

For an interrupted local close, keep output intact, check session state and retry the same command only when its inputs still match. Preserve conflicting files and report the mismatch. Do not delete a reserved meta.md to force a retry.
