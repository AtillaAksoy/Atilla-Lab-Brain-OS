# How Brain OS stores work

![Project lifecycle](assets/workflow.svg)

## Storage

- `config.json` contains the home, vault, backend, device ID and Drive catalog state.
- `mirror/projects/CODE__slug/` contains the editable brief, playbook and decisions.
- `mirror/content/` contains annual delivery indexes. `mirror/skills/`, `docs/` and `assets/` hold resource indexes. The generated map is local.
- `workspaces/CODE/sessions/` holds separate scratch, work and out folders plus context and a close receipt. Session IDs include a random suffix.
- `vault/projects/` stores completed deliveries. `vault/shared/` holds reusable assets. A project scope filters search, it does not isolate access.
- `receipts/` contains local integrity records for new deliveries and imported local resources. Back it up with the home.
- `runtime/` and `installed.json` exist after an agent installation.

See [record formats](../skills/brain-os/references/colir-schemas.md). A new catalog file opens after 150 entries, with numbered overflow files when necessary. ID checks cover all active and historical catalog files. The search scans selected text, keeps only the best matches and uses Unicode case folding. Search time depends on data and filesystem speed.

## Reliability

Writers to the same local home use a kernel-backed lock, released on exit. Markdown and JSON updates use temporary files with atomic replacement. Archive and restore targets use exclusive creation. A delivery keeps file sizes and SHA-256 values in meta.md. A separate session receipt is checked on explicit cleanup.

A session workspace isolates intermediate files. Use branches or worktrees when tasks edit the same source. Multiple computers must coordinate writes separately. Cloud transfers and local catalog updates span different stores. After an interruption inspect the session, catalog and archive before retrying. The CLI preserves existing files, including incomplete destinations. Keep independent backups and use a new destination for retrieval.
