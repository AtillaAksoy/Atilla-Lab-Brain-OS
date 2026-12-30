---
name: brain-project-architect
description: Set up or resume a named Brain OS project, its brief, playbook, decisions and archive. Proje oluşturma ve karar günlüğü.
---

# Brain OS project setup

For inspection or read-only requests, use `doctor --check-only` throughout. Regular `doctor` can repair local data. Report backups, repairs and unresolved errors.

Use the installed CLI prefix in this file. On Windows PowerShell use `& "<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. On a POSIX shell use `"<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. If placeholders are unresolved, run `python scripts/brain_os.py` from the source checkout. Run `doctor` first. If the home is absent, ask which location to initialize. Never install other integrations implicitly.

1. Run `project list`. Reuse an existing code for the same project. For a new project use a unique 2-10 character code such as YT1, plus a short slug.
2. Once requested, run `project create --code YT1 --slug studio --title "Studio" --type media --summary "Produce short explainers"` with actual project values. Select software, automation, media, research or general.
3. Open the returned project folder. Fill in `00_PROJECT_BIBLE.md` and `01_SOP_PLAYBOOK.md` using known facts. Keep unknowns explicit. Read `02_DECISIONS_LOG.md`.
4. Record stable decisions with `register --kind decision --project YT1 --tags layout --desc "Portrait exports"`. Confirm with `query "portrait" --scope decisions --project YT1`.
5. For Drive, confirm authorization before writing and run `sync` after document edits. Keep secrets and machine-specific paths out of the project notes.
