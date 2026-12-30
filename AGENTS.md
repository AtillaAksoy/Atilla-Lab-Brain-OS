# Atilla Lab Brain OS

This checkout ships a Python CLI and three opt-in agent skills. Inspecting, cloning or reading the repository requires no setup.

When asked to connect Brain OS, follow [INSTALL_FOR_AGENT.md](INSTALL_FOR_AGENT.md). Use the chosen workspace and home. Do not modify personal assistant settings unless the user chose that scope.

For an existing project, follow [the working agreement](rules/AGENTS.md). Use `python scripts/brain_os.py` from the repository root. Honor the user's instructions and keep credentials, conversations and private archives out of source control.

For development, run `python -B -m unittest discover -s tests -v`. Tests use isolated profiles and a simulated Drive transport.
