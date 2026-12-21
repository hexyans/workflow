"""Exercise the two offline adapters with synthetic platform responses."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills/workflow-deliver/scripts"
PR = {
    "number": 7, "url": "https://example.org/org/project/pull/7",
    "state": "OPEN", "isDraft": False, "isCrossRepository": True,
    "baseRefOid": "a" * 40, "headRefOid": "b" * 40, "autoMergeRequest": None,
}
MR = {
    "iid": 8, "web_url": "https://example.org/org/sub/project/-/merge_requests/8",
    "state": "opened", "draft": True, "sha": "b" * 40,
    "diff_refs": {"base_sha": "c" * 40, "start_sha": "d" * 40, "head_sha": "b" * 40},
    "source_project_id": 3, "target_project_id": 3, "merge_when_pipeline_succeeds": True,
}


class ReviewSnapshot(unittest.TestCase):
    def read(self, platform, data, code=0):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "review_snapshot.py"), platform],
            input=data if isinstance(data, str) else json.dumps(data),
            text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("secret", result.stdout)
        self.assertNotIn("example.org", result.stdout)
        output = json.loads(result.stdout)
        if code:
            self.assertEqual(output, {"status": "invalid"})
        return output

    def test_github_facts_only(self):
        data = {**PR, "title": "secret", "headRefName": "secret", "reviewDecision": "APPROVED",
                "mergeStateStatus": "CLEAN", "statusCheckRollup": [{"state": "SUCCESS"}]}
        self.assertEqual(self.read("github", data), {
            "platform": "github", "project": "org/project", "number": 7, "state": "open",
            "draft": False, "cross_repository": True, "base": "a" * 40, "head": "b" * 40,
            "auto_merge": False, "queued": None,
        })
        enabled = self.read("github", {**PR, "autoMergeRequest": {"enabledBy": "secret"}})
        self.assertIs(enabled["auto_merge"], True)

    def test_repository_with_leading_dot_and_custom_https_port(self):
        result = self.read("github", {**PR, "url": "https://example.org:8443/org/.github/pull/7"})
        self.assertEqual(result["project"], "org/.github")

    def test_malformed_review_addresses(self):
        for url in ("https://example.org:notaport/org/repo/pull/7",
                    "https://example.org:70000/org/repo/pull/7",
                    "https://example.org:/org/repo/pull/7",
                    "https://example.org /org/repo/pull/7",
                    "https://example.org/org/../pull/7",
                    "https://example.org/org/./pull/7"):
            with self.subTest(url=url):
                self.read("github", {**PR, "url": url}, 2)

    def test_gitlab_diff_base_and_start_are_not_live_target(self):
        data = {**MR, "description": "secret", "author": {"name": "secret"}, "approved": True}
        self.assertEqual(self.read("gitlab", data), {
            "platform": "gitlab", "project": "org/sub/project", "number": 8, "state": "open",
            "draft": True, "cross_repository": False, "base": None, "head": "b" * 40,
            "auto_merge": True, "queued": None,
        })
        changed = self.read("gitlab", {**MR, "diff_refs": {"head_sha": "c" * 40},
                                      "source_project_id": 2, "merge_when_pipeline_succeeds": False})
        self.assertIsNone(changed["head"])
        self.assertIs(changed["cross_repository"], True)
        self.assertIs(changed["auto_merge"], False)

    def test_historical_requests_do_not_prove_a_current_booking(self):
        for platform, data in (("gitlab", {**MR, "state": "merged"}),
                               ("github", {**PR, "state": "CLOSED", "autoMergeRequest": {}})):
            result = self.read(platform, data)
            self.assertEqual(result["state"], data["state"].lower())
            self.assertIsNone(result["auto_merge"])

    def test_unknowns_stay_unknown(self):
        data = {**PR, "isDraft": 0, "isCrossRepository": "false", "baseRefOid": "abc",
                "headRefOid": "0" * 40}
        del data["autoMergeRequest"]
        result = self.read("github", data)
        for key in ("draft", "cross_repository", "auto_merge", "base", "head", "queued"):
            self.assertIsNone(result[key])
        self.assertIsNone(self.read("github", {**PR, "autoMergeRequest": False})["auto_merge"])
        result = self.read("gitlab", {**MR, "state": "secret", "source_project_id": None,
                                      "merge_when_pipeline_succeeds": 0, "sha": None})
        for key in ("state", "cross_repository", "auto_merge", "head"):
            self.assertIsNone(result[key])

    def test_wrong_object_ambiguous_identity_and_invalid_input_fail_quietly(self):
        for data in (MR, [], "secret", '{"number":7,"number":8}', {**PR, "number": 8},
                     {**PR, "url": "https://secret@example.org/org/project/pull/7"},
                     {**PR, "url": PR["url"] + "?token=secret"}):
            self.read("github", data, 2)
        self.read("gitlab", {**MR, "iid": True}, 2)
        self.read("secret", PR, 2)
