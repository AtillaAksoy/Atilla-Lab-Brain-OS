# Record formats

Each entry is a Markdown bullet with a backtick-wrapped key and pipe-separated fields. No field may contain newlines, backticks or pipes. Use the CLI to allocate IDs. Keep names and tags searchable in their original language.

| Type | Example | Fields after the key |
|---|---|---|
| skill | SKL-001 | scope, tags, description, pointer |
| doc | DOC-001 | scope, subtype, tags, description, pointer |
| video | VID-001 | scope, ratio, duration, subtype, tags, description, pointer |
| motion | MOT-001 | scope, subtype, ratio, properties, tags, description, pointer |
| image | IMG-001 | scope, ratio, subtype, tags, description, pointer |
| audio | AUD-001 | scope, duration, subtype, tags, description, pointer |
| code | MOD-001 | scope, language, entry point, tags, description, pointer |
| deliverable | YT1-001 | date, type, status, tags, title, pointer |
| decision | YYYY-MM-DD | tags, rule |
| session | SES-… | project, timestamp, status, task, local path |

A partial match is a search result, never an authorization to open unrelated assets.
Project searches include GLOBAL resources. A query filter is a convenience, not access control.
