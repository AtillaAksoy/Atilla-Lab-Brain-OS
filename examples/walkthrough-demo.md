# One project across two sessions

Start from the repository root with a new home. Use the same home on every line. The demo uses the project README as a safe sample file.

```shell
python scripts/brain_os.py init
python scripts/brain_os.py project create --code DEMO1 --slug notes --title "Reusable studio notes"
python scripts/brain_os.py register --kind decision --project DEMO1 --desc "Use portrait exports" --tags video
python scripts/brain_os.py register --kind doc --project DEMO1 --file README.md --desc "Studio notes"
python scripts/brain_os.py query "studio notes" --scope docs --project DEMO1
python scripts/brain_os.py session start --project DEMO1 --task notes --chat-id first
python scripts/brain_os.py session start --project DEMO1 --task review --chat-id second
python scripts/brain_os.py session list --active-only
```

Copy the first ID and both printed directory paths. Replace FIRST_DIR, SECOND_DIR and FIRST_ID below. The sample assumes DOC-001 and DEMO1-001 in a fresh catalog.

```shell
python scripts/brain_os.py fetch DOC-001 --dest "FIRST_DIR/out"
python scripts/brain_os.py session close --session FIRST_ID --title "Reviewed notes" --bom DOC-001
python scripts/brain_os.py session clean --session FIRST_ID
python scripts/brain_os.py fetch DEMO1-001 --dest "SECOND_DIR/work"
python scripts/brain_os.py query "portrait" --scope decisions --project DEMO1
python scripts/brain_os.py doctor --deep
```

Open the restored folder and its meta.md inventory. The second session stays active until you archive its own output or close it as a note with `--milestone`. No cleanup is necessary to follow this walkthrough.
