<div align="center">

<img src="docs/assets/brain-os.svg" alt="Atilla Lab Brain OS · Project memory for Codex, Claude Code and Antigravity" width="100%">

# Atilla Lab Brain OS

**Give your next coding session the decisions, files and context it needs.**

[Quick start](#quick-start) · [Connect an agent](#connect-an-agent) · [Workflow](#daily-workflow) · [Commands](#commands) · [Türkçe](#turkce)

<a href="docs/guides/Brain-OS-TR.pdf"><img width="45%" src="docs/assets/guide-tr.svg" alt="Türkçe Kılavuz · PDF"></a>
<a href="docs/guides/Brain-OS-EN.pdf"><img width="45%" src="docs/assets/guide-en.svg" alt="English Guide · PDF"></a>

[**Türkçe Kılavuz**](docs/guides/Brain-OS-TR.pdf) · [**English Guide**](docs/guides/Brain-OS-EN.pdf)

Python 3.9+  ·  Standard library core  ·  Windows / macOS / Linux  ·  [MIT](LICENSE)

</div>

Brain OS keeps a searchable project notebook, a workspace for each task and an archive of finished files. Start a project in Codex, save the decisions you want to keep, then retrieve the same brief and files from Claude Code, Antigravity or another terminal-capable agent.

**You choose what gets saved.** Brain OS runs on demand. It does not record conversations, send prompts to a model or require a running server. Local search works offline. Your assistant still uses context when it reads results.

<img src="docs/assets/workflow.svg" alt="Search the mirror, work in a separate workspace, archive in the vault, then reuse the result" width="100%">

## Quick start

Open a terminal in the extracted repository. Use `python3` on systems where it is the Python 3 command. You can run everything below without connecting an assistant or installing Python packages.

```shell
python scripts/brain_os.py init
python scripts/brain_os.py doctor
python scripts/brain_os.py project create --code LAB1 --slug studio --title "Studio" --type media
python scripts/brain_os.py register --kind decision --project LAB1 --tags video,format --desc "Export short clips in portrait format"
python scripts/brain_os.py query "portrait" --project LAB1 --scope decisions
```

The final command returns the matching decision, its Markdown file and line number. Next time, ask any connected agent to **read the LAB1 brief, check decisions about portrait exports and start a session for the next clip**.

<details>
<summary><b>Try it in a separate home</b></summary>

Choose an empty folder outside source control. Use the same setting across tools to share memory. The CLI reads `--home` before `BRAIN_OS_HOME`, then defaults to `~/.brain-os`.

```powershell
$env:BRAIN_OS_HOME = "$HOME/brain-demo"
python scripts/brain_os.py init
```

```bash
export BRAIN_OS_HOME="$HOME/brain-demo"
python3 scripts/brain_os.py init
```

For a one-off command put the option before the action, as in `python scripts/brain_os.py --home ./demo init`. Keep private homes and vaults out of Git.

</details>

## Connect an agent

Choose one workspace you own. Replace the example path with that project's root. These commands write skills into the selected **workspace** and store the runtime under your Brain OS home. Review generated files before sharing them because installed instructions contain local paths.

| Client | Workspace command | Invocation |
|---|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `python scripts/brain_os.py install --target codex --workspace "../my-project"` | `$brain-os` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python scripts/brain_os.py install --target claude --workspace "../my-project"` | `/brain-os` |
| [Google Antigravity](https://antigravity.google/docs/skills/) | `python scripts/brain_os.py install --target antigravity --workspace "../my-project"` | `/brain-os` |
| Other Agent Skills clients | `python scripts/brain_os.py install --target generic --workspace "../my-project"` | Ask for `brain-os` by name |

Codex and Antigravity share `.agents/skills/` at workspace scope. Claude Code reads `.claude/skills/`. The optional `all` target also writes `.cursor/skills/`. Reload the project and check the skill picker after installation. The host controls permissions, trust and discovery.

<details>
<summary><b>One command for all workspace targets</b></summary>

**Windows PowerShell**

```powershell
.\install.ps1 -Target all -Workspace "..\my-project"
```

**macOS or Linux**

```bash
bash install.sh all --workspace "../my-project"
```

Both wrappers run `doctor`. Repeating the same install leaves matching files in place. Custom files are preserved. A conflict stops the install before copying skills. See the [connection guide](INSTALL_FOR_AGENT.md) for explicit personal scope, portable clients and upgrades.

</details>

<details>
<summary><b>Use Brain OS from any command-capable assistant</b></summary>

Give the assistant the repository location and a Brain OS home. It can use the Python CLI directly, without an agent-specific install. One way to ask is shown below.

> Use Brain OS from this checkout for LAB1. Run doctor, read the project brief and recent decisions, query the local catalog before creating assets, work in a new session and return the verified archive ID. Keep scratch until I ask for cleanup.

Three skills are included. `brain-os` searches and records resources. `brain-project-architect` creates project context. `brain-session-isolation` manages workspaces, deliverables and recovery.

</details>

## Daily workflow

### 1. Read the brief and find existing work

```shell
python scripts/brain_os.py project list
python scripts/brain_os.py query "portrait" --project LAB1 --limit 5 --json
python scripts/brain_os.py session start --project LAB1 --task first-clip --chat-id editor
```

Save the exact `SES-…` ID and open the printed **Session Dir**. Its `SESSION_CONTEXT.md` links to the brief, playbook and decision log. Use `scratch/` for expendable files, `work/` for drafts and `out/` for deliverables. Keep tracked source changes in your own repository.

### 2. Archive the result

Put a finished file in `out/`. Reserve `meta.md` for the generated inventory. Replace `SESSION_ID` with the ID from the previous step.

```shell
python scripts/brain_os.py session close --session SESSION_ID --title "First clip" --tags portrait,video
python scripts/brain_os.py query "first clip" --scope content --project LAB1
```

One close creates one archive and one catalog entry. Brain OS records a SHA-256 digest for each deliverable. For a deliberate note without files, use `--milestone`.

### 3. Check and reuse

Use the actual archive ID printed at close. The example assumes the first LAB1 delivery. Choose a new restore directory.

```shell
python scripts/brain_os.py fetch LAB1-001 --dest "./restored-first-clip"
python scripts/brain_os.py session clean --session SESSION_ID
python scripts/brain_os.py doctor --deep
```

`session clean` verifies the receipt by default. It deletes nothing unless you explicitly add `--purge-scratch`, `--purge-out` or `--purge-work`. Scratch can contain unarchived material. Review it first. Changed outputs and drafts without an identical archived copy are retained.

[Follow a complete walkthrough](examples/walkthrough-demo.md) · [Explore the storage layout](docs/ARCHITECTURE.md)

## Commands

Run `python scripts/brain_os.py` followed by a command. Add `--help` at any level.

| Command | Purpose |
|---|---|
| `init` · `install` | Initialize storage or connect selected skill clients |
| `project create` · `project list` | Define project context and find project codes |
| `session start` · `session list` | Open a workspace and list sessions |
| `session close` · `session clean` | Archive output, verify receipts and optionally free space |
| `register` | Save a decision, skill, document, code module or media file |
| `query` · `fetch` | Search by terms and retrieve one exact ID or pointer |
| `sync` | Check local archives or reconcile Drive catalogs |
| `status` · `doctor` | Show record counts and validate files, references and installed skills |

<details>
<summary><b>Reusable files and search scopes</b></summary>

```shell
python scripts/brain_os.py register --kind doc --project LAB1 --file README.md --desc "Studio onboarding" --tags guide,studio
python scripts/brain_os.py query "onboarding" --scope docs --project LAB1
```

Resource kinds include `skill`, `doc`, `image`, `motion`, `video`, `audio` and `code`. Omit the project for a GLOBAL resource. Decisions require a project. Use `--scope all`, `content`, `assets`, `docs`, `skills`, `projects` or `decisions`. Results are ranked keyword matches. Only indexed information and project notes are searched.

</details>

## Storage and verification

Local mode stores Markdown in `mirror/`, working files in `workspaces/` and archives in `vault/`. Back up the home and any custom vault together. You can point a new home at a synced folder with `init --vault PATH`. Optional [Google Drive transport](docs/GOOGLE_DRIVE_SETUP.md) requires the compatible Google Antigravity CLI and a dedicated account folder.

Local writes use an operating-system lock. Use one writer across machines. Separate session directories do not coordinate edits to a shared Git checkout.

```shell
python -B -m unittest discover -s tests -v
```

Tests use temporary directories and simulated Drive responses. They require no account, network connection or installed assistant. The [test workflow](.github/workflows/test.yml) covers Windows, Linux and macOS.

<a id="turkce"></a>
## Türkçe başlangıç

Brain OS proje kararlarını, çalışma dosyalarını ve tamamlanmış işleri düzenler. Yeni sohbette proje kodunu söyleyerek daha önce kaydettiğin bilgilere erişebilirsin. Yerel kullanım için Python 3.9 veya üzeri yeterlidir.

1. Kaynak klasöründe `python scripts/brain_os.py init` çalıştır.
2. `python scripts/brain_os.py doctor` ile dizinleri kontrol et.
3. [Hızlı başlangıç](#quick-start) örneğindeki LAB1 projesini oluştur.
4. [Ajan bağlantısı](#connect-an-agent) tablosundan kullandığın uygulamayı seç. Yalnızca proje klasörüne bağlamak için `--workspace` seçeneğini kullan.
5. Asistandan LAB1 proje notlarını okumasını, yeni oturum açmasını ve doğrulanmış çıktıyı arşivlemesini iste.

[**Türkçe Kılavuz PDF**](docs/guides/Brain-OS-TR.pdf) · [English Guide PDF](docs/guides/Brain-OS-EN.pdf) · [MIT](LICENSE)
