# Optional Google Drive transport

Use only with an explicitly selected, authenticated Google Antigravity gdrive binary and a dedicated folder. Obtain approval for any upload of private project data. Use a separate Brain OS home. The local backend works offline.

- Set `BRAIN_OS_GDRIVE` to the executable if automatic detection fails.
- Initialize with `init --backend gdrive --gdrive-root-id ID --bootstrap-gdrive`.
- Use `doctor --online` for folder metadata. Then run `sync` before editing on another machine.
- The CLI lists managed folders with automatic pagination, uses `readonly download ID --out FILE` and verifies uploads using size and a SHA-256 checksum or an independent read-back.
- Projects, related documents and catalogs sync. Device session summaries exclude absolute paths. Local work files remain local.
- Use one writer at a time across machines. Resolve conflicts manually and preserve both copies. An interrupted upload can leave partial remote files. Inspect them before retrying.
