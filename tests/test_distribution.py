"""Smoke-test the published skill directories, not the wording of the prompts."""
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
NAMES = {"workflow-" + suffix for suffix in (
    "develop", "specify", "design", "plan", "implement",
    "diagnose", "verify", "deliver", "setup", "handoff",
)}
PLUGIN = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
MARKET = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
# This is the public install contract, independent of both manifests.
PLUGIN_ID = "workflow@hexyans-workflow"


def local_links(path):
    for href in re.findall(r'\[[^\]]+\]\(([^)]+)\)', path.read_text()):
        if not href.startswith(("https://", "http://", "#")):
            yield (path.parent / href.split("#", 1)[0]).resolve()


class Distribution(unittest.TestCase):
    def test_marketplace(self):
        entry, = MARKET["plugins"]
        self.assertEqual(f"{PLUGIN['name']}@{MARKET['name']}", PLUGIN_ID)
        self.assertIn(f"codex plugin add {PLUGIN_ID}", (ROOT / "README.md").read_text().splitlines())
        self.assertEqual(entry["name"], PLUGIN["name"])
        self.assertEqual(entry["source"], {"source": "local", "path": "./"})
        self.assertEqual((ROOT / PLUGIN["skills"]).resolve(), SKILLS)
        self.assertEqual(PLUGIN["license"], "MIT")
        self.assertEqual({p.name for p in SKILLS.iterdir() if p.is_dir()}, NAMES)

    def test_skill_directories(self):
        for name in sorted(NAMES):
            with self.subTest(name=name):
                folder = SKILLS / name
                start, data, body = (folder / "SKILL.md").read_text().split("---\n", 2)
                self.assertEqual(start, "")
                meta = yaml.safe_load(data)
                self.assertEqual(meta["name"], name)
                self.assertRegex(name, r'^[a-z0-9]+(-[a-z0-9]+)*$')
                self.assertLessEqual(len(name), 64)
                self.assertTrue(0 < len(meta["description"].strip()) <= 1024)
                self.assertTrue(body.strip())
                ui = yaml.safe_load((folder / "agents/openai.yaml").read_text())["interface"]
                self.assertTrue(ui["display_name"].strip())
                self.assertTrue(25 <= len(ui["short_description"]) <= 64)
                linked = set()
                for path in folder.rglob("*.md"):
                    for dest in local_links(path):
                        self.assertIn(folder, dest.parents, f"Cross-skill link in {path}")
                        self.assertTrue(dest.is_file(), dest)
                        linked.add(dest)
                for resource, pattern in (("assets", "*.md"), ("references", "*.md"), ("scripts", "*.py")):
                    for path in (folder / resource).rglob(pattern):
                        self.assertIn(path, linked, f"Unlinked resource {path}")

    def test_document_links(self):
        for path in ROOT.rglob("*.md"):
            if path.relative_to(ROOT).parts[0] in {".git", ".venv", "skills"}:
                continue
            for dest in local_links(path):
                self.assertIn(ROOT, dest.parents)
                self.assertTrue(dest.exists(), f"{path} -> {dest}")

    def test_local_plugin_install(self):
        if not shutil.which("codex"):
            if os.environ.get("WORKFLOW_REQUIRE_CODEX") == "1":
                self.fail("WORKFLOW_REQUIRE_CODEX=1 requires the Codex CLI on PATH")
            self.skipTest("optional Codex CLI integration")
        # On Linux, Codex will not create helper binaries under the shared /tmp.
        with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as temp:
            home = Path(temp).resolve()
            package = home / "source"
            for directory in ("skills", ".agents/plugins", ".codex-plugin"):
                shutil.copytree(ROOT / directory, package / directory)
            codex_home = home / ".codex"
            codex_home.mkdir()
            env = {"HOME": str(home), "CODEX_HOME": str(codex_home), "PATH": os.environ["PATH"]}

            def run(*args):
                output = subprocess.check_output(
                    ["codex", "plugin", *args, "--json"], env=env, cwd=home,
                    text=True, timeout=45,
                )
                return json.loads(output)

            market = run("marketplace", "add", str(package))
            self.assertEqual(market["marketplaceName"], PLUGIN_ID.split("@")[1])
            installed = run("add", PLUGIN_ID)
            self.assertEqual(installed["pluginId"], PLUGIN_ID)
            cache = Path(installed["installedPath"]).resolve()
            self.assertIn(codex_home, cache.parents)
            self.assertEqual(installed["version"], PLUGIN["version"])
            self.assertEqual({p.parent.name for p in cache.glob("skills/*/SKILL.md")}, NAMES)
            for path in SKILLS.rglob("*"):
                if path.is_file():
                    self.assertEqual((cache / path.relative_to(ROOT)).read_bytes(), path.read_bytes())
