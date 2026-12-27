"""Smoke-test the published skill directories, not the wording of the prompts."""
import base64
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from threading import Timer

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

    def test_claude_and_codex_ship_the_same_plugin(self):
        manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        entry, = market["plugins"]
        self.assertEqual(f"{manifest['name']}@{market['name']}", PLUGIN_ID)
        self.assertEqual(entry["source"], "./")
        self.assertEqual(entry["name"], PLUGIN["name"])
        for name in ("version", "license", "author", "repository"):
            self.assertEqual(manifest[name], PLUGIN[name])
        self.assertRegex(PLUGIN["version"], r"^[0-9]+[.][0-9]+[.][0-9]+$")
        for path in ("README.md", "README.en.md"):
            doc = (ROOT / path).read_text()
            self.assertIn("/plugin install workflow --marketplace hexyans/workflow", doc)
            self.assertIn(f"codex plugin add {PLUGIN_ID}", doc)
            self.assertIn(PLUGIN["version"], doc)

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
                self.assertRegex(meta["description"], r"[a-zA-Z]+ [a-zA-Z]+")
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

    def test_site_and_codex_share_icon(self):
        html = (ROOT / "site/index.html").read_text()
        self.assertIn(f'v{PLUGIN["version"]}', html)
        for field in ("logo", "composerIcon"):
            self.assertEqual(PLUGIN["interface"][field], "./site/workflow.png")
        for attr in ('rel="icon" href', 'rel="apple-touch-icon" href', 'img src'):
            self.assertIn(f'{attr}="workflow.png?rabbit"', html)
        png = (ROOT / "site/workflow.png").read_bytes()
        for path in ("site/workflow.svg", ".claude-plugin/icon.svg"):
            self.assertIn(b"data:image/png;base64," + base64.b64encode(png), (ROOT / path).read_bytes())
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_local_plugin_install(self):
        if not shutil.which("codex"):
            if os.environ.get("WORKFLOW_REQUIRE_CODEX") == "1":
                self.fail("WORKFLOW_REQUIRE_CODEX=1 requires the Codex CLI on PATH")
            self.skipTest("optional Codex CLI integration")
        # On Linux, Codex will not create helper binaries under the shared /tmp.
        with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as temp:
            home = Path(temp).resolve()
            package = home / "source"
            for directory in ("skills", ".agents/plugins", ".codex-plugin", "site"):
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
            logo = PLUGIN["interface"]["logo"]
            self.assertEqual((cache / logo).read_bytes(), (ROOT / logo).read_bytes())
            self.assertEqual({p.parent.name for p in cache.glob("skills/*/SKILL.md")}, NAMES)
            for path in SKILLS.rglob("*"):
                if path.is_file():
                    self.assertEqual((cache / path.relative_to(ROOT)).read_bytes(), path.read_bytes())

            # Ask a fresh Codex process what the model can discover outside the repo.
            messages = [
                {"id": 1, "method": "initialize", "params": {
                    "clientInfo": {"name": "workflow_tests", "version": "1.0.0"}}},
                {"method": "initialized"},
                {"id": 2, "method": "skills/list", "params": {"cwds": [str(home)]}},
            ]
            # Keep stdin open until the server has answered both requests.
            with subprocess.Popen(["codex", "app-server"], cwd=home, env=env, text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE) as server:
                timeout = Timer(30, server.kill)
                timeout.start()
                try:
                    def send(msg):
                        print(json.dumps(msg), file=server.stdin, flush=True)

                    send(messages[0])
                    for line in server.stdout:
                        reply = json.loads(line)
                        if reply.get("id") == 1:
                            self.assertNotIn("error", reply)
                            send(messages[1])
                            send(messages[2])
                        elif reply.get("id") == 2:
                            break
                    else:
                        self.fail("Codex stopped before replying to skills/list")
                finally:
                    timeout.cancel()
                    server.kill()
            self.assertNotIn("error", reply)
            data, = reply["result"]["data"]
            enabled = {s["name"].split(":")[-1]: s["description"] for s in data["skills"]
                       if s.get("pluginId") == PLUGIN_ID and s["enabled"]}
            self.assertEqual(set(enabled), NAMES)
            for name in ("workflow-develop", "workflow-diagnose", "workflow-specify"):
                meta = yaml.safe_load((SKILLS / name / "SKILL.md").read_text().split("---\n")[1])
                self.assertEqual(enabled[name], meta["description"])

    def test_development_entry_points_allow_implicit_invocation(self):
        for name in ("workflow-develop", "workflow-diagnose", "workflow-specify"):
            ui = yaml.safe_load((SKILLS / name / "agents/openai.yaml").read_text())
            self.assertIs(ui["policy"]["allow_implicit_invocation"], True)
