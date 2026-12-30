<div align="center">

<img src="docs/assets/brain-os.svg" alt="Atilla Lab Brain OS · Project memory for Codex, Claude Code and Antigravity" width="100%">

# Atilla Lab Brain OS

**Give your next coding session the decisions, files and context it needs.**

[Quick start](#quick-start) · [Connect an agent](#connect-an-agent) · [Selective memory](#selective-memory) · [Workflow](#daily-workflow) · [Commands](#commands) · [**Türkçe README**](#turkce)

<a href="docs/guides/Brain-OS-TR.pdf"><img width="45%" src="docs/assets/guide-tr.svg" alt="Türkçe Kılavuz · PDF"></a>
<a href="docs/guides/Brain-OS-EN.pdf"><img width="45%" src="docs/assets/guide-en.svg" alt="English Guide · PDF"></a>

[**Türkçe Kılavuz**](docs/guides/Brain-OS-TR.pdf) · [**English Guide**](docs/guides/Brain-OS-EN.pdf)

v2.3.0  ·  Python 3.9+  ·  Standard library core  ·  Windows / macOS / Linux  ·  [MIT](LICENSE)

</div>

**Atilla Lab Brain OS** is an open-source Python CLI that gives AI coding agents persistent project memory. OpenAI Codex, Claude Code and Google Antigravity can share the same local Markdown notes, decisions and archived files through Agent Skills. Any assistant that can run terminal commands can use the CLI directly.

## How do I pick up a project in another AI assistant?

Point both assistants at the same Brain OS home and give them the same project code. For example, save a decision in Codex, check its source in Claude Code and retrieve the finished file in Antigravity. Each task gets its own workspace.

| What you want to know | What to save | How to find it in the next session |
|---|---|---|
| Why did we choose this file format? | A decision and its rationale | Search with `query --scope decisions` and open the matching Markdown line. |
| Which project rules should I follow? | A brief, playbook and project notes | Open `SESSION_CONTEXT.md` in the new workspace and follow its links. |
| Can I reuse the exact file we delivered? | The finished file in `out/` | Archive it with `session close` and use the returned ID with `fetch`. |

**You choose what gets saved.** Brain OS runs on demand. It does not record conversations, send prompts to a model or require a running server. Local search works offline. Your assistant still uses context when it reads results.

**Can I continue without repeating myself?** [Selective memory](#selective-memory) gives Codex, Claude Code and Antigravity a project-specific suggestion to look up relevant history. Most tasks should leave no new note.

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

The final command returns “Export short clips in portrait format” with the Markdown file and line number. Next time, ask any connected agent to **read the LAB1 brief, check decisions about portrait exports and start a session for the next clip**.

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

Codex and Antigravity share `.agents/skills/` at workspace scope. Claude Code reads `.claude/skills/`. The optional `all` target also writes `.cursor/skills/`. Keep `--workspace` in the command for a project-only install. Omitting it selects the personal profile. Reload the project and check the skill picker after installation. The host controls permissions, trust and discovery.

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

## Selective memory

After creating a project and installing the current skills in a workspace, connect the two once. Replace `LAB1` and the folder below with your project code and workspace root. Run these commands from the Brain OS checkout with the same home you used for installation. Reopen the workspace afterwards.

```shell
python scripts/brain_os.py memory connect --project LAB1 --workspace "../my-project"
python scripts/brain_os.py memory recall --workspace "../my-project"
```

The agent can check a short project summary and search relevant notes without waiting for a reminder. The default `selective` mode favors silence. Saving a choice because the user agreed with it is usually unnecessary. An exception is a confirmed, lasting decision whose loss could cause data loss, a security incident, a production outage or irreversible incompatibility. The agent provides the reason, evidence and concrete impact. A missing justification or duplicate is skipped.

| Example | Outcome |
|---|---|
| “Try a blue button.” | No note. |
| “Remember that we use portrait exports for mobile.” | The decision and reason go to `02_DECISIONS_LOG.md`. |
| “The old reader must stay enabled. Removing it would make paid orders unrecoverable.” | A verified decision may qualify even without a save request. |
| “Save the project scope” or “Remember the deployment procedure.” | A short explanation goes to `00_PROJECT_BIBLE.md` or `01_SOP_PLAYBOOK.md` respectively. |

All three files live in `mirror/projects/CODE__slug/`. Existing search and recovery work on the same Markdown. The agent can cite the file and line. It does not need to archive a conversation, start a session or copy a file.

For **explicit requests only**, repeat the connection command with `--mode requested`. Use `--mode selective` to restore the rare exception. Run `python scripts/brain_os.py memory disconnect --workspace "../my-project"` to remove the managed guidance and keep all notes.

These are project suggestions. Client permissions and the agent's judgment determine when a lookup runs and whether evidence is convincing. This feature never uploads notes to Drive. It works read-only in cloud-backed homes. See [setup, safeguards and examples](docs/SELECTIVE_MEMORY.md).

### What changed in 2.3.0?

- Reuse the same topic when a choice changes. Explicitly returning to an earlier decision updates the short summary. A keyword search can still find earlier decisions.
- Start with `doctor --deep --check-only` for a read-only inspection. If a project note has unexpectedly become empty, preserve the recovery copy and compare both versions. Repair can restore empty notes. For an exact cut-off prefix it preserves the edit and backs up the full previous note.
- Retry an interrupted local registration or close with the same arguments and unchanged source files. Check the session and catalog first if a transfer failed after closing. Keep both copies if a comparison fails.
- A known archive ID and its exact pointer use the same integrity evidence. `[UNVERIFIED]` means that an older or external record has no historical receipt. A missing tracked receipt stops retrieval.
- After upgrading, repeat the workspace installation for each client you use. Run `doctor --workspace "../my-project" --check-only` to inspect that workspace or `doctor --all-workspaces --check-only` to include moved installations. See [recovery details](docs/ARCHITECTURE.md).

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
| `memory connect` · `memory disconnect` | Link one workspace to a registered project or remove its suggestions |
| `memory recall` · `memory save` | Look up scoped history or save a justified, deduplicated note |
| `query` · `fetch` | Search by terms and retrieve one exact ID or pointer |
| `sync` | Check local archives or reconcile Drive catalogs |
| `status` · `doctor` | Show record counts or check and automatically repair recoverable local problems |

### Automatic repair with doctor

Run `python scripts/brain_os.py doctor` after an upgrade or when something is missing. A healthy run on an existing local home creates the first recovery copy. The CLI keeps one checksummed snapshot of local Markdown metadata under `recovery/`. Keep this folder private and back up the full home and vault separately.

| Command | Behavior |
|---|---|
| `doctor --check-only` | Inspect without writing. Combine with `--deep` for a read-only integrity check. |
| `doctor` or `doctor --repair` | Restore missing notes and indexes from the snapshot, rebuild the map, recreate session folders and restore missing runtime files when the original hashes match. |
| `doctor --deep` | Also check file contents. Repair a damaged delivery in the default local vault only if both receipts agree and the original session output matches. Back up changed files under `recovery/backups/` before replacement. |
| `doctor --workspace "../my-project"` | Restore missing skill files from a prior installation in the chosen workspace when their recorded hashes match. Existing custom edits are preserved. |

Look for `[REPAIRED]` and `[BACKUP]` in the output. An unresolved problem returns `[ERROR]` and a nonzero exit code. A recreated folder contains no lost drafts. Without a verified source, restore your own backup. Doctor never repairs remote Drive files or changes personal assistant settings. Use `--online` to check Drive folder access.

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

---

<a name="turkce"></a>

## Atilla Lab Brain OS · Türkçe

**Bir sonraki kodlama oturumuna önceki kararların, dosyaların ve proje notlarınla başla.**

[Hızlı başlangıç](#hızlı-başlangıç) · [Ajan bağlantısı](#ajan-bağlantısı) · [Seçici hafıza](#seçici-hafıza) · [Günlük iş akışı](#günlük-iş-akışı) · [Komutlar](#komutlar) · [English](#atilla-lab-brain-os)

[**Türkçe Kılavuz PDF**](docs/guides/Brain-OS-TR.pdf) · [**İngilizce Kılavuz PDF**](docs/guides/Brain-OS-EN.pdf)

v2.3.0 · Python 3.9 ve üzeri · Temel işlevler için standart kütüphane yeterli · Windows / macOS / Linux · [MIT lisansı](LICENSE)

**Atilla Lab Brain OS**, kod yazan yapay zekâ ajanlarına kalıcı proje hafızası sağlayan açık kaynaklı bir Python komut satırı aracıdır. OpenAI Codex, Claude Code ve Google Antigravity, Agent Skills aracılığıyla bilgisayarındaki aynı Markdown notlarına, kararlara ve arşivlenmiş dosyalara erişebilir. Terminal komutu çalıştırabilen diğer asistanlar da aracı doğrudan kullanabilir.

### Bir projeye başka bir yapay zekâ asistanında nasıl devam ederim?

İki asistanı da aynı Brain OS veri klasörüne bağla ve ikisine de aynı proje kodunu ver. Örneğin Codex’te bir karar kaydedebilir, Claude Code’da kararın yazıldığı satırı kontrol edebilir ve Antigravity’de tamamlanmış dosyayı geri alabilirsin. Her görev için ayrı bir çalışma alanı açılır.

| Merak ettiğin konu | Kaydedeceğin bilgi | Sonraki oturumda nasıl bulursun? |
|---|---|---|
| Bu dosya biçimini neden seçtik? | Kararı ve gerekçesini kaydet. | `query --scope decisions` ile ara ve eşleşen Markdown satırını aç. |
| Hangi proje kurallarına uymalıyım? | Proje özetini, çalışma yönergesini ve notları hazırla. | Yeni çalışma alanındaki `SESSION_CONTEXT.md` dosyasını aç ve bağlantıları izle. |
| Teslim ettiğimiz dosyanın aynısını kullanabilir miyim? | Tamamlanmış dosyayı `out/` klasörüne koy. | `session close` ile arşivle ve dönen kimliği `fetch` ile kullan. |

**Neyin kaydedileceğini sen seçersin.** Brain OS komut verdiğinde çalışır. Sohbetlerini kaydetmez, yapay zekâ modellerine mesaj göndermez ve sürekli çalışan bir sunucu gerektirmez. Yerel arama çevrimdışı çalışır. Asistanın okuduğu sonuçlar yine de sohbetin bağlam penceresinde yer kaplar.

**Her defasında hatırlatmam gerekir mi?** [Seçici hafıza](#seçici-hafıza), Codex, Claude Code ve Antigravity’ye ilgili geçmişi kendiliğinden araştırmalarını önerir. Çoğu görevde yeni bir kayıt oluşmasına gerek yoktur.

### Hızlı başlangıç

Depoyu ZIP olarak indirdiysen önce arşivi çıkar. `scripts/` klasörünün bulunduğu ana dizinde bir terminal aç. Sisteminde Python 3’ü `python3` ile çalıştırıyorsan aşağıdaki `python` komutlarını `python3` olarak yaz. Bu örneği bir asistana bağlanmadan ve ek Python paketi kurmadan deneyebilirsin.

```shell
python scripts/brain_os.py init
python scripts/brain_os.py doctor
python scripts/brain_os.py project create --code LAB1 --slug studio --title "Stüdyo" --type media
python scripts/brain_os.py register --kind decision --project LAB1 --tags video,format --desc "Kısa klipleri dikey biçimde dışa aktar"
python scripts/brain_os.py query "dikey" --project LAB1 --scope decisions
```

Son komut, “Kısa klipleri dikey biçimde dışa aktar” kararını Markdown dosyasının adı ve satır numarasıyla birlikte gösterir. Bir sonraki oturumda bağlı ajanlardan birine **“LAB1 proje özetini oku, dikey dışa aktarma kararlarını kontrol et ve sıradaki klip için bir oturum aç”** diyebilirsin.

<details>
<summary><b>Ayrı bir veri klasöründe dene</b></summary>

Sürüm kontrolü dışında boş bir klasör seç. Ortak proje hafızası için her araçta aynı klasörü kullan. Komut satırı aracı önce `--home` seçeneğine, ardından `BRAIN_OS_HOME` ortam değişkenine bakar. İkisi de ayarlanmamışsa `~/.brain-os` klasörünü kullanır.

```powershell
$env:BRAIN_OS_HOME = "$HOME/brain-demo"
python scripts/brain_os.py init
```

```bash
export BRAIN_OS_HOME="$HOME/brain-demo"
python3 scripts/brain_os.py init
```

Klasörü tek bir komut için seçmek istersen `--home` seçeneğini işlem adından önce yaz. Örneğin `python scripts/brain_os.py --home ./demo init` komutunu çalıştırabilirsin. Özel veri klasörlerini ve arşivlerini Git’e ekleme.

</details>

### Ajan bağlantısı

Yönetme yetkin olan bir proje seç. Örnekteki yolu o projenin kök klasörüyle değiştir. Bu komutlar ajan becerilerini seçtiğin **çalışma alanına**, çalıştırılacak program dosyalarını ise Brain OS veri klasörüne yazar. Kurulum sırasında oluşturulan yönergeler bilgisayarındaki dosya yollarını içerir. Dosyaları paylaşmadan önce gözden geçir.

| İstemci | Çalışma alanına kurulum komutu | Nasıl çağrılır? |
|---|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `python scripts/brain_os.py install --target codex --workspace "../my-project"` | `$brain-os` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python scripts/brain_os.py install --target claude --workspace "../my-project"` | `/brain-os` |
| [Google Antigravity](https://antigravity.google/docs/skills/) | `python scripts/brain_os.py install --target antigravity --workspace "../my-project"` | `/brain-os` |
| Agent Skills destekleyen diğer istemciler | `python scripts/brain_os.py install --target generic --workspace "../my-project"` | Asistandan `brain-os` becerisini kullanmasını iste. |

Codex ve Antigravity proje içinde `.agents/skills/` klasörünü paylaşır. Claude Code `.claude/skills/` klasörünü okur. İsteğe bağlı `all` hedefi ayrıca `.cursor/skills/` klasörüne de yazar. **Yalnızca bu projeye kurulum için `--workspace` seçeneğini komutta tut.** Bu seçeneği kaldırırsan kurulum kişisel profile yapılır. Kurulumdan sonra projeyi yeniden açıp beceri listesini kontrol et. İzinleri, güven ayarlarını ve hangi becerilerin görüneceğini kullandığın uygulama belirler.

<details>
<summary><b>Tüm istemcileri tek komutla aynı çalışma alanına bağla</b></summary>

**Windows PowerShell**

```powershell
.\install.ps1 -Target all -Workspace "..\my-project"
```

**macOS veya Linux**

```bash
bash install.sh all --workspace "../my-project"
```

Her iki kurulum betiği de `doctor` denetimini çalıştırır. Aynı kurulumu tekrarladığında eşleşen dosyalar yerinde kalır. Özelleştirdiğin dosyalar korunur. Çakışma varsa kurulum becerileri kopyalamadan durur. Kişisel profile kurulum, taşınabilir istemciler ve güncellemeler için [bağlantı kılavuzuna](INSTALL_FOR_AGENT.md) bakabilirsin.

</details>

<details>
<summary><b>Brain OS’u terminal komutu çalıştırabilen herhangi bir asistanla kullan</b></summary>

Asistana deponun konumunu ve Brain OS veri klasörünün yolunu ver. Böylece asistan, kendisine özel bir kurulum gerektirmeden Python komutlarını doğrudan çalıştırabilir. Aşağıdaki isteği kendi projene uyarlayabilirsin.

> LAB1 projesi için bu klasördeki Brain OS’u kullan. Önce `doctor` komutunu çalıştır. Proje özetini ve son kararları oku. Yeni dosya üretmeden önce yerel katalogda arama yap. Yeni bir oturum aç, çalışmanı orada tamamla ve doğruladığın arşivin kimliğini bana ver. Ben temizlik isteyene kadar `scratch/` klasörünü koru.

Projede üç beceri bulunur. `brain-os` kaynakları arar ve kaydeder. `brain-project-architect` proje bağlamını oluşturur. `brain-session-isolation` çalışma alanlarını, teslim dosyalarını ve geri yükleme işlemlerini yönetir.

</details>

### Seçici hafıza

Projeyi oluşturup güncel becerileri çalışma alanına kurduktan sonra ikisini bir kez eşleştir. Aşağıdaki `LAB1` ve klasör yolunu kendi proje kodun ve projenin kök klasörüyle değiştir. Bu komutları Brain OS kaynak klasöründen, kurulumda kullandığın veri klasörüyle çalıştır. Sonrasında çalışma alanını yeniden aç.

```shell
python scripts/brain_os.py memory connect --project LAB1 --workspace "../my-project"
python scripts/brain_os.py memory recall --workspace "../my-project"
```

Ajan, sen hatırlatmadan kısa bir proje özetine bakabilir ve ilgili notları arayabilir. Varsayılan `selective` modunda çoğu bilgi kaydedilmez. Bir fikre katılman tek başına kayıt gerekçesi sayılmaz. Unutulduğunda veri kaybına, güvenlik ihlaline, üretim kesintisine veya geri döndürülemez uyumsuzluğa yol açabilecek kesin ve kalıcı kararlar istisnadır. Ajan gerekçeyi, dayanağı ve somut sonucu belirtir. Dayanağı eksik veya yinelenen kayıtlar atlanır.

| Örnek | Sonuç |
|---|---|
| “Düğmeyi bir de mavi deneyelim.” | Kayıt oluşturulmaz. |
| “Mobil için dikey çıktı aldığımızı kaydet.” | Karar ve gerekçesi `02_DECISIONS_LOG.md` dosyasına yazılır. |
| “Eski okuyucu açık kalmalı. Kaldırırsak ödenmiş siparişlere bir daha erişemeyiz.” | Karar doğrulanmışsa ayrıca kayıt istemesen de saklanabilir. |
| “Projenin kapsamını kaydet” veya “Yayınlama yöntemini hatırla.” | Açıklama, konusuna göre `00_PROJECT_BIBLE.md` ya da `01_SOP_PLAYBOOK.md` dosyasına gider. |

Üç dosya da `mirror/projects/CODE__slug/` altındadır. Mevcut arama ve kurtarma sistemi aynı Markdown dosyalarını kullanır. Ajan kaydın dosyasını ve satırını gösterebilir. Bunun için sohbeti arşivlemesi, oturum açması veya bir dosya kopyalaması gerekmez.

**Yalnızca açıkça istediğinde kayıt** için bağlantı komutunu `--mode requested` ekleyerek tekrarla. Kritik karar istisnasını geri açmak için `--mode selective` kullan. `python scripts/brain_os.py memory disconnect --workspace "../my-project"` komutu eklenen yönlendirmeleri kaldırır ve notlarını korur.

Bu yönlendirmeler proje düzeyinde önerilerdir. Aramanın ne zaman yapılacağı ve kanıtın yeterliliği kullandığın uygulamanın izinlerine ve ajanın değerlendirmesine bağlıdır. Bu özellik Drive’a not yüklemez. Bulut bağlantılı veri klasörlerinde yalnızca okuma yapar. [Kurulum, korumalar ve örnekleri incele](docs/SELECTIVE_MEMORY.md).

#### 2.3.0 sürümünde neler değişti?

- Bir karar değiştiğinde aynı konu adını kullan. Açıkça eski seçime dönmek istediğinde kısa özet yeni tercihi gösterir. Anahtar sözcükle arama önceki kararları da bulabilir.
- İlk denetimi `doctor --deep --check-only` ile dosyalara yazmadan yap. Bir proje notu beklenmedik biçimde boşaldıysa kurtarma kopyasını koru ve iki sürümü karşılaştır. Onarım boş notu geri getirebilir. Metnin yalnız sonu kesilmişse düzenlemeni korur ve önceki tam metni yedekler.
- Yarım kalan yerel kaydı veya oturum kapanışını aynı seçeneklerle, kaynak dosyaları değiştirmeden tekrarla. Aktarım kapanıştan sonra durduysa önce oturumu ve kataloğu kontrol et. Bir uyuşmazlıkta iki kopyayı da koru.
- Bilinen kimlik ve tam arşiv adresi aynı doğrulamadan geçer. `[UNVERIFIED]` eski veya dışarıdan bağlanan kaydın ilk içeriğinin doğrulanamadığını gösterir. Takip edilen bir doğrulama kaydı kaybolursa dosya alma işlemi durur.
- Yükseltmeden sonra kullandığın her ajan için çalışma alanı kurulumunu tekrarla. Seçtiğin proje için `doctor --workspace "../my-project" --check-only`, taşınan kurulumlar dahil tümü için `doctor --all-workspaces --check-only` kullan. [Kurtarma ayrıntılarına göz at](docs/ARCHITECTURE.md).

### Günlük iş akışı

#### 1. Proje özetini oku ve önceki çalışmaları bul

```shell
python scripts/brain_os.py project list
python scripts/brain_os.py query "dikey" --project LAB1 --limit 5 --json
python scripts/brain_os.py session start --project LAB1 --task ilk-klip --chat-id editor
```

Ekranda görünen `SES-…` oturum kimliğini eksiksiz kaydet ve **Session Dir** satırında yazan klasörü aç. İçindeki `SESSION_CONTEXT.md` dosyasında proje özetine, çalışma yönergesine ve karar günlüğüne bağlantılar bulunur. Geçici dosyaları `scratch/`, taslakları `work/`, teslim edilecek dosyaları `out/` klasörüne koy. Git’in izlediği kaynak dosyalardaki değişiklikleri kendi deponda tut.

#### 2. Sonucu arşivle

Tamamlanmış dosyayı `out/` klasörüne koy. Brain OS dosya listesini `meta.md` adıyla oluşturacağı için bu adı boş bırak. Aşağıdaki `SESSION_ID` yerine önceki adımda kaydettiğin oturum kimliğini yaz.

```shell
python scripts/brain_os.py session close --session SESSION_ID --title "İlk klip" --tags dikey,video
python scripts/brain_os.py query "ilk klip" --scope content --project LAB1
```

Bir oturumu kapattığında bir arşiv ve bir katalog kaydı oluşur. Brain OS, teslim edilen her dosyanın bütünlüğünü kontrol etmek için SHA-256 özetini kaydeder. Dosya eklemeden yalnızca bir aşamanın tamamlandığını kaydetmek istersen `out/` klasörünü boş bırakıp `--milestone` seçeneğini kullan.

#### 3. Arşivi doğrula ve dosyaları yeniden kullan

Oturumu kapatırken ekranda görünen arşiv kimliğini kullan. Örnekte LAB1 projesinin ilk teslimi için `LAB1-001` kullanılıyor. Dosyaları geri yüklemek için yeni bir hedef klasör seç.

```shell
python scripts/brain_os.py fetch LAB1-001 --dest "./geri-yuklenen-ilk-klip"
python scripts/brain_os.py session clean --session SESSION_ID
python scripts/brain_os.py doctor --deep
```

`session clean` varsayılan olarak arşivi oturum kaydıyla karşılaştırır. `--purge-scratch`, `--purge-out` veya `--purge-work` seçeneklerinden birini açıkça eklemediğin sürece hiçbir dosyayı silmez. `scratch/` içinde henüz arşivlemediğin dosyalar olabilir. Temizlikten önce klasörü incele. Arşivde birebir kopyası bulunmayan taslaklar ve sonradan değişen çıktılar korunur.

[Örneği baştan sona uygula](examples/walkthrough-demo.md) · [Klasör yapısını incele](docs/ARCHITECTURE.md)

### Komutlar

Önce `python scripts/brain_os.py`, ardından kullanmak istediğin komutu yaz. Her düzeyde `--help` ekleyerek yardım alabilirsin.

| Komut | Ne işe yarar? |
|---|---|
| `init` · `install` | Veri klasörlerini hazırlar veya seçtiğin istemcilere ajan becerilerini kurar. |
| `project create` · `project list` | Proje bilgilerini oluşturur ve kayıtlı proje kodlarını listeler. |
| `session start` · `session list` | Yeni bir çalışma alanı açar ve oturumları listeler. |
| `session close` · `session clean` | Çıktıları arşivler, kayıtları doğrular ve istersen disk alanı boşaltır. |
| `register` | Karar, beceri, belge, kod modülü veya medya dosyası kaydeder. |
| `memory connect` · `memory disconnect` | Bir çalışma alanını kayıtlı bir projeyle eşleştirir veya yönlendirmeleri kaldırır. |
| `memory recall` · `memory save` | Proje geçmişini arar veya gerekçeli bir notu tekrar kontrolünden sonra kaydeder. |
| `query` · `fetch` | Anahtar sözcüklerle arama yapar ve tam kimliğini veya konumunu verdiğin kaynağı getirir. |
| `sync` | Yerel arşivleri kontrol eder veya Google Drive kataloglarını eşitler. |
| `status` · `doctor` | Kayıt sayılarını gösterir veya sistemi denetleyip güvenle giderilebilen yerel sorunları otomatik onarır. |

#### Doctor ile otomatik onarım

Sürümü güncelledikten sonra veya bir şey eksikse `python scripts/brain_os.py doctor` çalıştır. Mevcut yerel kurulumunda ilk başarılı denetim bir kurtarma kopyası oluşturur. Brain OS, yerel Markdown kayıtlarının son kopyasını bütünlük bilgisiyle birlikte `recovery/` klasöründe tutar. Bu klasörü gizli tut. Veri klasörünün ve arşivinin ayrıca yedeğini al.

| Komut | Ne yapar? |
|---|---|
| `doctor --check-only` | Dosyalara yazmadan denetim yapar. İçerikleri de denetlemek için `--deep` ekle. |
| `doctor` veya `doctor --repair` | Eksik not ve dizin dosyalarını kurtarma kopyasından geri getirir. Ana haritayı yeniler, oturum klasörlerini oluşturur ve doğrulayabildiği eksik program dosyalarını geri yükler. |
| `doctor --deep` | Dosyaların içeriğini de kontrol eder. Varsayılan yerel arşivdeki teslimi yalnızca iki doğrulama kaydı birbiriyle ve oturumun orijinal çıktısıyla eşleşirse onarır. Değişmiş dosyaları yenilemeden önce `recovery/backups/` altında yedekler. |
| `doctor --workspace "../my-project"` | Seçtiğin projede daha önce kurulmuş, eksik beceri dosyalarını kayıtlı özetleri eşleşirse geri yükler. Kişisel düzenlemelerini korur. |

Çıktıda `[REPAIRED]` onarılan öğeleri, `[BACKUP]` yedek konumunu gösterir. Çözülemeyen bir sorun varsa komut `[ERROR]` mesajıyla ve sıfırdan farklı bir çıkış koduyla sonlanır. Klasörün yeniden oluşturulması silinmiş taslakları geri getirmez. Doğrulanmış kaynak yoksa kendi yedeğini kullan. Doctor, Drive’daki dosyaları veya kişisel asistan ayarlarını değiştirmez. Drive klasörlerine erişimi kontrol etmek için `--online` ekle.

<details>
<summary><b>Yeniden kullanılabilir dosyalar ve arama kapsamları</b></summary>

```shell
python scripts/brain_os.py register --kind doc --project LAB1 --file README.md --desc "Stüdyoya giriş" --tags rehber,studyo
python scripts/brain_os.py query "giriş" --scope docs --project LAB1
```

Kaynak türleri `skill` (beceri), `doc` (belge), `image` (görsel), `motion` (hareketli grafik), `video`, `audio` (ses) ve `code` (kod) olabilir. Bir kaynağı tüm projelere açık `GLOBAL` kapsamına kaydetmek için `--project` seçeneğini çıkar. Karar kaydederken proje belirtmek zorunludur.

Arama alanını `--scope` ile seçebilirsin. `all` tüm kayıtları, `content` teslimleri, `assets` medya ve kod kaynaklarını, `docs` belgeleri, `skills` becerileri, `projects` proje bilgilerini ve `decisions` kararları kapsar. Brain OS yalnızca dizine eklenen bilgileri ve proje notlarını tarar. Sonuçları anahtar sözcük eşleşmesine göre sıralar.

</details>

### Depolama ve doğrulama

Yerel kullanımda Markdown kayıtları `mirror/`, çalışma dosyaları `workspaces/`, arşivler `vault/` klasöründe tutulur. Ana veri klasörüyle birlikte varsa özel arşiv klasörünü de yedekle. Yeni bir veri klasörü oluştururken `init --vault PATH` komutuyla arşiv konumu olarak eşitlenen bir klasör seçebilirsin. İsteğe bağlı [Google Drive aktarımı](docs/GOOGLE_DRIVE_SETUP.md) için uyumlu bir Google Antigravity komut satırı aracı ve Drive hesabında bu işe ayrılmış bir klasör gerekir.

Brain OS yerel dosyalara yazarken işletim sisteminin kilitleme mekanizmasını kullanır. Aynı veriyi birden fazla bilgisayardan kullanıyorsan aynı anda yalnızca bir bilgisayarın yazmasına izin ver. Ayrı oturum klasörleri, ortak bir Git çalışma kopyasında yapılan düzenlemeleri kendiliğinden koordine etmez.

```shell
python -B -m unittest discover -s tests -v
```

Testler geçici klasörler kullanır ve Google Drive yanıtlarını taklit eder. Hesap, ağ bağlantısı veya kurulu bir asistan gerektirmez. [GitHub Actions testleri](.github/workflows/test.yml) Windows, Linux ve macOS ortamlarını kapsar.
