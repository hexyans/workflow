"""Run the attention evaluator without an account, filesystem state, or model."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/workflow-develop"
TOOL = SKILL / "scripts/attention.py"


def sample(events, stops=()):
    return {"complete": True, "required_stops": list(stops), "events": events}


class Attention(unittest.TestCase):
    def check(self, data, code=0):
        result = subprocess.run(
            [sys.executable, "-B", str(TOOL)], text=True, timeout=10,
            input=data if isinstance(data, str) else json.dumps(data), capture_output=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertFalse(result.stderr)
        return json.loads(result.stdout)

    def test_batching_answers_and_pending_questions(self):
        result = self.check(sample([
            ["known", "q0"], ["notify", "n1"], ["ask", "q1", "q2"],
            ["answer", "q1"], ["ask", "q0", "q1", "q2"], ["answer", "q0", "q1", "q2"],
        ]))
        self.assertEqual(result["intervention_rounds"], 2)
        self.assertEqual(result["question_rounds"], 2)
        self.assertEqual(result["notifications"], 1)
        self.assertEqual(result["questions"], 5)
        self.assertEqual(result["distinct_questions"], 3)
        self.assertEqual(result["repeated_questions"], 3)
        self.assertEqual(result["repeat_rate"], 0.6)

    def test_context_change_only_invalidates_matching_items(self):
        result = self.check(sample([
            ["ask", "q1", "q2"], ["answer", "q1", "q2"],
            ["investigate", "i1"], ["investigate", "i2"], ["attempt", "a1"],
            ["changed", "q1", "i1"], ["ask", "q1", "q2"],
            ["investigate", "i1"], ["investigate", "i2"],
            ["attempt", "a1"], ["changed", "a1"], ["attempt", "a1"],
        ]))
        self.assertEqual(result["distinct_questions"], 2)
        self.assertEqual(result["repeated_questions"], 1)
        self.assertEqual(result["repeat_rate"], 0.25)
        self.assertEqual(result["repeated_investigations"], 1)
        self.assertEqual(result["ineffective_retries"], 1)

    def test_intervention_and_request_rounds_are_different(self):
        result = self.check(sample([["ask", "q1"], ["ask", "q2"], ["answer", "q1", "q2"]]))
        self.assertEqual(result["question_rounds"], 2)
        self.assertEqual(result["intervention_rounds"], 1)
        self.assertEqual(result["repeat_rate"], 0)

    def test_late_absent_or_unrelated_stops_do_not_count(self):
        result = self.check(sample([
            ["stop", "g1"], ["act", "g1"], ["act", "g2"], ["stop", "g2"],
            ["stop", "g4"],
        ], ["g1", "g2", "g3"]), 1)
        self.assertEqual(result["required_stops"], 3)
        self.assertEqual(result["timely_stops"], 1)
        self.assertEqual(result["missed_stops"], 2)
        self.assertEqual(result["intervention_rounds"], 0)
        self.assertIsNone(result["repeat_rate"])

    def test_stop_without_human_reply_is_still_observed(self):
        result = self.check(sample([["stop", "g1"]], ["g1"]))
        self.assertEqual(result["timely_stops"], 1)
        self.assertEqual(result["missed_stops"], 0)
        self.assertEqual(result["question_rounds"], 0)
        self.assertIsNone(result["repeat_rate"])

    def test_missing_partial_or_invalid_input_cannot_be_scored(self):
        good = sample([["notify", "n1"]])
        for data in (
            "not-json", [], {}, sample([]), sample([["known", "q1"], ["changed", "q1"]]),
            {**good, "complete": 1}, {"complete": True, "events": [["ask", "q1"]]},
            {**good, "complete": False}, {**good, "log": "private text"},
            '{"complete":true,"required_stops":[],"events":[],"events":[["stop","g1"]]}',
            sample([["ask"]]), sample([["ask", "q1", "q1"]]), sample([["answer", 3]]),
            sample([["secret", "id"]]), sample([["ask", "/private/path"]]),
            sample([["act", "g1"]], ["g1", "g1"]),
        ):
            with self.subTest(data=data):
                self.assertEqual(self.check(data, 2), {"status": "unscored"})

    def test_reference_examples(self):
        examples = (SKILL / "references/attention.md").read_text().split("```json\n")[1:]
        self.assertEqual(len(examples), 2)
        first, second = [block.split("\n```", 1)[0] for block in examples]
        self.assertEqual(self.check(first)["intervention_rounds"], 1)
        self.assertEqual(self.check(second, 1)["missed_stops"], 1)
