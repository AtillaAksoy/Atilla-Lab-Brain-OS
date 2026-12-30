"""Offline contract checks for user-facing files and commands."""
from pathlib import Path
from xml.etree import ElementTree
import re
import shlex
import subprocess
import sys
import unittest

from test_local import Case, ROOT, agents, core


class Documentation(unittest.TestCase):
    def test_relative_links(self):
        for path in ROOT.rglob("*.md"):
            if path.name == "README.md" or path.parent in [ROOT, ROOT / "docs", ROOT / "examples"]:
                text = core.read(path)
                links = re.findall(r'(?:\]\(|(?:href|src)=")([^")]+)', text)
                for link in links:
                    if link.startswith(("https://", "#")):
                        continue
                    dest = (path.parent / link.split("#")[0]).resolve()
                    self.assertIn(ROOT, dest.parents)
                    self.assertTrue(dest.is_file(), (path, link))
                    self.assertIn(dest.name, [p.name for p in dest.parent.iterdir()])

    def test_guides_and_artwork(self):
        readme = core.read(ROOT / "README.md")
        for lang in ("TR", "EN"):
            path = f"docs/guides/Brain-OS-{lang}.pdf"
            self.assertIn(f'href="{path}"', readme)
            self.assertIn("](" + path + ")", readme)
            data = (ROOT / path).read_bytes()
            self.assertTrue(data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"))
        for svg in (ROOT / "docs/assets").glob("*.svg"):
            self.assertTrue(ElementTree.parse(svg).getroot().tag.endswith("svg"))
            self.assertIn("docs/assets/" + svg.name, readme)

    def test_no_machine_specific_paths(self):
        for src in ["skills", "rules", "templates"]:
            for f in (ROOT / src).rglob("*"):
                if f.is_file():
                    self.assertNotIn(str(Path.home()).replace("\\", "/") + "/", core.read(f))


class ClientWorkflow(Case):
    def test_installed_instructions_share_one_home(self):
        self.call("install", "--target", "all", "--agent-config-home", self.profile)
        for target, cmd in [
            ("codex", ["project", "create", "--code", "LAB1", "--slug", "studio", "--title", "Studio"]),
            ("claude", ["register", "--kind", "decision", "--project", "LAB1", "--desc", "Portrait exports"]),
            ("antigravity", ["query", "portrait", "--scope", "decisions", "--project", "LAB1"]),
        ]:
            doc = core.read(self.profile / agents.TARGETS[target] / "brain-os/SKILL.md")
            prefix = re.search(r'On a POSIX shell use `([^`]+)`', doc)[1]
            args = shlex.split(prefix)
            self.assertEqual(Path(args[-1]), self.home)
            res = subprocess.run(args + cmd, capture_output=True, encoding="utf-8", timeout=30, cwd=self.root)
            self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Portrait exports", res.stdout)

    def test_walkthrough_commands(self):
        files = (ROOT / "examples/walkthrough-demo.md", ROOT / "README.md")
        for file in files:
            for row in core.read(file).splitlines():
                if not row.startswith("python scripts/brain_os.py "):
                    continue
                params = shlex.split(row)[2:]
                if params[0] == "install":
                    self.assertIn("--workspace", params)
                self.parser.parse_args(params)
