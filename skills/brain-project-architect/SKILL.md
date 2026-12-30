---
name: brain-project-architect
description: Set up or resume a named Brain OS project, its brief, playbook, decisions and archive. Proje oluşturma ve karar günlüğü.
---

# Brain OS project setup

For inspection or read-only requests, use `doctor --check-only` throughout. Regular `doctor` can repair local data. Report backups, repairs and unresolved errors.

Use the installed CLI prefix in this file. On Windows PowerShell use `& "<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. On a POSIX shell use `"<PYTHON>" "<BRAIN_OS_CLI>" --home "<BRAIN_OS_HOME>"`. If placeholders are unresolved, run `python scripts/brain_os.py` from the source checkout. Run `doctor` first. If the home is absent, ask which location to initialize. Never install other integrations implicitly.

1. Run `project list`. Reuse an existing code for the same project. For a new project use a unique 2-10 character code such as YT1, plus a short slug.
2. Once requested, run `project create --code YT1 --slug studio --title "Studio" --type media --summary "Produce short explainers"` with actual project values. Select software, automation, media, research or general.
3. For requested project setup, use the brief, playbook and decision log in the returned project folder. Keep unknowns explicit. Resuming a project does not require rewriting notes.
4. In a connected workspace, follow the brain-os skill's selective memory guidance. Prefer `memory recall`. Use `memory save` only for a specific save request or a verified, durable, critical decision in selective mode. Do not save ordinary preferences or copy the same fact across files.
5. For Drive, confirm authorization before writing and run `sync` after document edits. Keep secrets and machine-specific paths out of the project notes.
