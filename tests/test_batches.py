"""Exercise the offline scheduling adviser through its public JSON interface."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/workflow-plan"
TOOL = SKILL / "scripts/batches.py"


def task(name, **overrides):
    return {"id": name, "paths": [name], "status": "todo", **overrides}


class Batches(unittest.TestCase):
    def schedule(self, *tasks, limit=2, error=None, raw=None):
        data = raw or json.dumps({"limit": limit, "tasks": tasks})
        result = subprocess.run([sys.executable, "-B", str(TOOL)], input=data, text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        report = json.loads(result.stdout)
        if error:
            self.assertEqual(report, {"error": error})
        return report

    def test_current_batch_is_not_a_promise_of_future_completion(self):
        tasks = [task("A"), task("B"), task("C", needs=["A"]), task("D")]
        first = self.schedule(*tasks)
        self.assertEqual(first["batch"], ["A", "B"])
        self.assertEqual(first["blocked"], {"C": {"needs": ["A"]}, "D": {"capacity": True}})
        tasks[0]["status"] = "done"
        tasks[1]["status"] = "running"
        second = self.schedule(*tasks)
        self.assertEqual(second["held"], ["B"])
        self.assertEqual(second["batch"], ["C"])

    def test_existing_work_and_same_round_conflicts(self):
        result = self.schedule(task("A", paths=["src/"]),
                               task("B", paths=["src/file"], status="running"),
                               task("C", paths=["src2/file"], resources=["DB"]),
                               task("D", resources=["db"]), task("E"), limit=3)
        self.assertEqual(result["batch"], ["C", "E"])
        self.assertEqual(result["blocked"], {"A": {"conflicts": ["B"]}, "D": {"conflicts": ["C"]}})

    def test_normalized_paths(self):
        result = self.schedule(task("A", paths=["src/café/"]), task("B", paths=["SRC/cafe\u0301/x"]))
        self.assertEqual(result["batch"], ["A"])

    def test_canonical_order_before_case_folding(self):
        result = self.schedule(task("A", paths=["α\u0345\u0301"]), task("B", paths=["α\u0301\u0345"]))
        self.assertEqual(result["batch"], ["A"])

    def test_failure_keeps_write_scope_until_confirmed_handoff(self):
        tasks = [task("A", status="failed"), task("B", paths=["A"]),
                 task("C", needs=["A"]), task("D"), task("E")]
        result = self.schedule(*tasks)
        self.assertEqual(result["batch"], ["D"])
        self.assertEqual(result["held"], ["A"])
        self.assertEqual(result["blocked"]["A"], {"handoff": True})
        self.assertEqual(result["blocked"]["B"], {"conflicts": ["A"]})
        tasks[0]["status"] = "paused"
        result = self.schedule(*tasks)
        self.assertEqual(result["batch"], ["B", "D"])
        self.assertEqual(result["blocked"]["C"], {"needs": ["A"]})

    def test_inconsistent_or_ambiguous_graph(self):
        self.schedule(task("A"), task("A"), error="duplicate_id")
        self.schedule(task("A", needs=["B"]), error="missing_dependency")
        self.schedule(task("A", needs=["B"]), task("B", needs=["A"]), error="cycle")
        self.schedule(task("A"), task("B", needs=["A"], status="done"), error="unfinished_dependency")
        self.schedule(task("A", status="running"), task("B", status="running", paths=["A"]),
                      error="active_conflict")

    def test_reject_invalid_limits_paths_status_and_unknown_fields(self):
        for value in (0, -1, True, 1.5):
            self.schedule(task("A"), limit=value, error="invalid_limit")
        for paths in ([], [""], ["./dir"], ["../escape"], ["/absolute"], ["*.js"], ["app//file"],
                      ["C:/app"], ["a\\b"], "a"):
            self.schedule(task("A", paths=paths), error="invalid_paths")
        self.schedule(task("A", status="unknown"), error="invalid_task")
        self.schedule(task("A", need=["B"]), error="invalid_task")
        self.schedule(raw='{"limit":1,"limit":2}', error="duplicate_key")

    def test_documented_batch(self):
        sample = (SKILL / "references/parallel.md").read_text().split("```json\n")[1].split("\n```")[0]
        result = self.schedule(raw=sample)
        self.assertEqual(result["batch"], ["T-01", "T-03"])
