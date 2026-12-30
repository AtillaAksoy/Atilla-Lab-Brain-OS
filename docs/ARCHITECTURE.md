# How Brain OS stores work

![Project lifecycle](assets/workflow.svg)

## Storage

- `config.json` contains the home, vault, backend, device ID and Drive catalog state.
- `mirror/projects/CODE__slug/` contains the editable brief, playbook and decisions.
- `mirror/content/` contains annual delivery indexes. `mirror/skills/`, `docs/` and `assets/` hold resource indexes. The generated map is local.
- `workspaces/CODE/sessions/` holds separate scratch, work and out folders plus context and a close receipt. Session IDs include a random suffix.
- `vault/projects/` stores completed deliveries. `vault/shared/` holds reusable assets. A project scope filters search, it does not isolate access.
- `receipts/` contains local integrity records for new deliveries and imported local resources. Back it up with the home.
- `recovery/mirror.json` holds one checksummed snapshot of local Markdown metadata, including project notes and the session index. Treat it as private. `recovery/backups/` preserves originals when doctor replaces a generated map, truncated index or damaged delivery file.
- `runtime/` and `installed.json` exist after an agent installation.

See [record formats](../skills/brain-os/references/colir-schemas.md). A new catalog file opens after 150 entries, with numbered overflow files when necessary. ID checks cover all active and historical catalog files. The search scans selected text, keeps only the best matches and uses Unicode case folding. Search time depends on data and filesystem speed.

## Reliability

Writers to the same local home use a kernel-backed lock, released on exit. A remote fetch or read-only delivery verification downloads into private temporary storage outside the session, then checks the catalog and receipt again under the lock. Cleanup with deletion stays locked throughout. Markdown and JSON updates use temporary files with atomic replacement. Archive and restore targets use exclusive creation. A delivery keeps file sizes and SHA-256 values in meta.md. A separate session receipt is checked on explicit cleanup.

A session workspace isolates intermediate files. Use branches or worktrees when tasks edit the same source. Multiple computers must coordinate writes separately. Cloud transfers and local catalog updates span different stores. After an interruption inspect the session, catalog and archive before retrying. The CLI preserves existing files, including incomplete destinations. Keep independent backups and use a new destination for retrieval.

## Recovery in 2.3

`doctor` takes the local writer lock. `doctor --check-only` runs without writing or acquiring the writer lock. It reports the first unresolved problem. Either form can include `--deep` to verify file contents and `--online` to inspect Drive folder metadata. Run a check after restoring a backup.

Local initialization, successful catalog writes and a successful repair run refresh the snapshot. On an older installation, start with a healthy home and run the updated doctor once. The snapshot can recover missing Markdown files as of that point. Save an independent backup before editing by hand. Later edits are included on the next successful checkpoint. An intentional removal of a tracked file also looks like a missing file. Previously saved text may remain in local recovery data.

The snapshot checksum detects accidental damage. It cannot prove the identity of a writer who controls the home. Use trusted storage. Brain OS restricts recovery paths to its own catalog formats, checks for links, and refuses to create an empty catalog over a missing tracked one. It can restore a truncated machine index when the surviving bytes form a strict prefix of the saved copy. It preserves divergent edits for manual review. Missing session context can be regenerated from the active row and the project. Recreating an empty working directory does not recover its contents.

For a missing local delivery, or a changed delivery checked with `--deep`, doctor verifies the catalog ID, expected path, closed session, matching receipts and complete `out/` file tree. The original copy must still match every recorded digest. Extra files, changed drafts, ambiguous IDs, missing evidence, custom vaults and remote storage require manual review. Doctor never updates a receipt to match damaged data. Run `doctor --deep --check-only` after recovery to verify the result independently.

## Interrupted work and historical evidence

For local archives the CLI stages files alongside the destination. It verifies the complete tree before publishing the final name. A private `pending/` record ties an unfinished operation to its original command and expected contents. The journal can include delivery metadata. Keep this directory with the rest of the private home. An unfinished operation reserves its ID. A retry with matching input reuses verified work and avoids a second catalog line. If the content differs, retain both copies and investigate. A partial remote upload may still need manual reconciliation.

The separate `recovery/receipts.json` index records original receipt digests and pointers. Use a healthy backup and `doctor --deep` after upgrading to register older local receipts. Missing or altered tracked evidence blocks retrieval. A legacy or external pointer without a receipt is reported as `[UNVERIFIED]`. Replacing an archive or changing its pointer by hand does not update its receipt. Restore missing evidence from an independent backup.

When a closed session still exists, deep checks compare the session receipt and central copy. A missing session receipt may be restored if the original output and the local archive both match. Edited receipts are preserved for review. Unexpected files, including desktop metadata, prevent strict verification. Never remove an unknown file merely to silence a warning.

Read-only checks report empty or cut-off notes without creating backups. A repairing run preserves the original bytes first. For a blank note it restores the validated snapshot. For a nonempty note that is an exact prefix of the previous text it keeps the user's edit, saves the full prior text as a `.previous.md` file under `recovery/backups/` and reports its path. Compare the two versions before continuing. Other ordinary edits remain supported. A strict prefix of a generated catalog can be restored by doctor. A partial row cannot become the new baseline just because the key still exists.
