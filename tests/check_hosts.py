"""Optional release check with explicit, trusted local CLI paths and a fresh HOME."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())["version"]
PLUGIN = "workflow@hexyans-workflow"


def verify(directory, parent):
    if parent not in directory.resolve(strict=True).parents:
        raise ValueError("Expected an installation under the disposable directory")

    def files(folder):
        return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    if files(directory) != files(ROOT / "skills"):
        raise ValueError("Installed skills differ from the source package")


def check(claude, skills, temp):
    package = temp / "package"
    project = temp / "project"
    home = temp / "home"
    project.mkdir()
    home.mkdir()
    for directory in ("skills", ".claude-plugin"):
        shutil.copytree(ROOT / directory, package / directory)
    env = {"HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
           "PATH": os.environ["PATH"], "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
           "DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}

    def run(*args):
        return subprocess.check_output(args, cwd=project, env=env, text=True, timeout=90)

    for name in ("plugin", "marketplace"):
        run(claude, "plugin", "validate", package / ".claude-plugin" / f"{name}.json")
    installed = json.loads(run(claude, "plugin", "install", "workflow",
                               "--marketplace", package, "--json"))
    if installed.get("pluginId") != PLUGIN or installed.get("outcome") != "ok":
        raise ValueError("Unexpected installation result")
    entry, = [item for item in json.loads(run(claude, "plugin", "list", "--json"))
              if item["id"] == PLUGIN]
    if entry["version"] != VERSION or not entry["enabled"]:
        raise ValueError("Expected the current plugin to be enabled")
    verify(Path(entry["installPath"]) / "skills", home)
    print(f"Claude Code plugin {VERSION} passed")
    run(skills, "add", package / "skills", "-a", "cursor", "github-copilot",
        "-s", "*", "--copy", "-y")
    verify(project / ".agents/skills", project)
    print("Cursor and GitHub Copilot shared skills directory passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude", required=True, type=Path)
    parser.add_argument("--skills", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        check(args.claude.absolute(), args.skills.absolute(), Path(temp).resolve())
