"""Summarize a single gh PR or GitLab MR from stdin. No network or write access."""
import json
import re
import sys
from urllib.parse import urlsplit

from check_delivery import unique_fields, valid_version


def positive_id(value):
    return type(value) is int and value > 0


def project(url, number, github):
    if (not isinstance(url, str) or not positive_id(number) or not url.isprintable()
            or any(c.isspace() for c in url) or "\\" in url):
        raise ValueError("missing identity")
    parts = urlsplit(url)
    suffix = f"/pull/{number}" if github else f"/-/merge_requests/{number}"
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.netloc.endswith(":") or parts.port == 0
            or parts.query or parts.fragment or not parts.path.endswith(suffix)):
        raise ValueError("invalid review URL")
    path = parts.path[1:-len(suffix)]
    segments = path.split("/")
    if len(segments) < 2 or (github and len(segments) != 2):
        raise ValueError("invalid project")
    for index, segment in enumerate(segments):
        # GitHub repositories can start with a dot, e.g. an organization's .github.
        pattern = r"[a-zA-Z0-9_.-]+" if github and index == 1 else r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*"
        if segment in (".", "..") or not re.fullmatch(pattern, segment):
            raise ValueError("invalid project")
    return path


def snapshot(platform, data):
    github = platform == "github"
    if github:
        number, url = data.get("number"), data.get("url")
        state = {"OPEN": "open", "MERGED": "merged", "CLOSED": "closed"}.get(data.get("state"))
        draft, cross = data.get("isDraft"), data.get("isCrossRepository")
        base, head = data.get("baseRefOid"), data.get("headRefOid")
        request = data.get("autoMergeRequest")
        auto = None
        if "autoMergeRequest" in data and (request is None or isinstance(request, dict)):
            auto = request is not None
    else:
        number, url = data.get("iid"), data.get("web_url")
        state = {"opened": "open", "merged": "merged", "closed": "closed"}.get(data.get("state"))
        draft = data.get("draft")
        source, target = data.get("source_project_id"), data.get("target_project_id")
        cross = source != target if positive_id(source) and positive_id(target) else None
        # GitLab diff_refs describes a diff version, never the live target branch.
        base, head = None, data.get("sha")
        refs = data.get("diff_refs")
        if refs is not None and (not isinstance(refs, dict) or refs.get("head_sha") != head):
            head = None
        auto = data.get("merge_when_pipeline_succeeds")
    return {
        "platform": platform, "project": project(url, number, github), "number": number,
        "state": state, "draft": draft if isinstance(draft, bool) else None,
        "cross_repository": cross if isinstance(cross, bool) else None,
        "base": base if valid_version(base) else None,
        "head": head if valid_version(head) else None,
        "auto_merge": auto if state == "open" and isinstance(auto, bool) else None,
        "queued": None,
    }


def main():
    try:
        if len(sys.argv) != 2 or sys.argv[1] not in ("github", "gitlab"):
            raise ValueError("expected platform")
        data = json.load(sys.stdin, object_pairs_hook=unique_fields)
        if not isinstance(data, dict):
            raise ValueError("expected object")
        result = snapshot(sys.argv[1], data)
    except (TypeError, ValueError, RecursionError):
        print(json.dumps({"status": "invalid"}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
