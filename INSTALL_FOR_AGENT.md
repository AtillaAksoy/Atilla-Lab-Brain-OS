# Connect an agent

Brain OS offers an on-demand Python CLI and three Agent Skills. A standard local install requires Python 3.9+ and write access to a chosen home. No account, hooks or background service are required.

## Scope

1. Confirm the intended project folder and storage scope from the user's request. An inspection needs no install. For CLI-only use, run `python scripts/brain_os.py init`.
2. For an explicitly requested workspace connection, replace the path in the command below. Run it from the Brain OS checkout.
3. Check `doctor`, reload the client and check the available skills. Ask the client to run `project list`. The directory check alone cannot guarantee that the host enabled skills.

```shell
python scripts/brain_os.py install --target codex --workspace "../my-project"
python scripts/brain_os.py doctor
```

| Target | Workspace location | Personal location when explicitly chosen |
|---|---|---|
| codex | .agents/skills | ~/.agents/skills |
| claude | .claude/skills | ~/.claude/skills |
| antigravity | .agents/skills | ~/.gemini/config/skills |
| generic | .agents/skills | ~/.agents/skills |
| cursor | .cursor/skills | ~/.cursor/skills |

Omitting `--workspace` selects personal scope. Use `--agent-config-home PATH` for a test profile. `all` includes cursor. Each installed skill points to the Python executable and a standalone runtime inside the selected home. These machine-specific paths should stay local. Do not commit generated skill copies containing personal paths.

The host selects when to read a skill. Invoke it by name if needed. For generic clients, use [the CLI workflow](examples/walkthrough-demo.md) and read [the rules](rules/AGENTS.md). No profile changes are needed for direct CLI use.

## Existing installations

Back up the home, external vault and custom skills. Repeat the same command with the same home. The installer tracks its managed files in `installed.json` and refuses to overwrite conflicting custom content. Reuse of older catalogs preserves their rows. Legacy assets without project data are searchable without `--project`. Re-register selected resources with explicit scope as needed.

Use `doctor --deep` and inspect any legacy duplicate IDs by querying the catalog. Fetch by exact pointer until the copies have unique IDs. Preserve existing references when reconciling old catalogs. Changing a backend or vault requires a new, separate home. It never migrates the previous home implicitly.

## Reference

[Codex skills](https://learn.chatgpt.com/docs/build-skills) · [Claude Code skills](https://code.claude.com/docs/en/skills) · [Antigravity discovery](https://antigravity.google/docs/customization-discovery/)
