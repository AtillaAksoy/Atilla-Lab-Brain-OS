# Optional Google Drive storage

## Use a synced folder

For a new home, choose an existing provider-managed directory. This example uses a Windows drive letter.

```powershell
python scripts/brain_os.py --home "./studio-home" init --vault "G:/My Drive/StudioVault"
```

Only the vault is stored at this location. The desktop sync client handles transfers. Store the private home separately and back it up. Do not commit it.

## Use Google Antigravity gdrive

Connect the Google Drive tool yourself and select a dedicated empty folder. This integration expects the Antigravity command family with `readonly ls`, `readonly info`, `readonly download --out`, `mutate mkdir`, `mutate upload` and `mutate update`. A different CLI with the same executable name may be incompatible. You can set `BRAIN_OS_GDRIVE` to its executable path.

```shell
python scripts/brain_os.py --home "./cloud-home" init --backend gdrive --gdrive-root-id FOLDER_ID --bootstrap-gdrive
python scripts/brain_os.py --home "./cloud-home" doctor --online
python scripts/brain_os.py --home "./cloud-home" sync
```

Use the same `--home` for all later commands, including install. The bootstrap reuses existing folders named `00_INDEXES`, `00_SHARED_ASSETS` and `01_PROJECTS`. Projects get dedicated delivery folders. Nested files retain their relative paths.

Only choose this mode for content you authorize uploading. Catalogs, decisions, resource files, archived outputs and device-specific session summaries can leave your computer. Work and scratch stay local. Device session feeds omit workspace paths. Catalog filenames encode subdirectories with a tilde. The local master map is rebuilt from the catalogs.

## Work on another device

1. Initialize a new home for the same dedicated root. Run sync before editing.
2. Use one writer at a time. After changing a brief or playbook, sync before changing devices.
3. When two catalogs differ from the last shared version, copy both to a safe place and reconcile them. Repeat sync after they match. Deletions are not propagated.
4. Check a restored delivery in a fresh directory. `session clean --session EXACT_ID` re-downloads and checks a complete Drive delivery before optional cleanup. This may use bandwidth and temporary disk space.

Use `doctor --deep` for local delivery hashes. `doctor --online` checks access to the configured folder metadata. Backups remain the user's responsibility.

## Previously synced catalogs

If a local catalog disappears, preserve the available copies and review `sync` before registering anything. The installer leaves the missing catalog absent so the remote copy can be restored. A normal catalog write stops if a previously synced file is missing. If both sides are missing, restore a backup. A second metadata check narrows the window for conflicting uploads. Keep one writer at a time because remote updates are not a cross-device transaction.

A file imported from this device has a local receipt. Other devices that only received its catalog may lack that evidence and report `[UNVERIFIED]`. An explicit external pointer is a reference to a remote object and may change independently.

A newly created template has a separate starting digest until it is actually synchronized. A catalog write checks the remote listing before allocating IDs. If another device already populated the same root, run `sync` before adding anything. Retry interrupted registrations or deliveries with unchanged source files and the original options. The pending record keeps the ID and original delivery date. Existing remote files must match before a retry can reuse them. Unexpected remote content stops the operation. A missing or conflicting remote folder can require manual reconciliation.
