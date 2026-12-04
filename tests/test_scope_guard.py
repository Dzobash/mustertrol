"""Scope-guard policy, parity, workflow, offline API tests and tampered-candidate integration."""
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / "tools"))
import merge_pr
import scope_guard

WORKFLOW = ROOT / ".github/workflows/scope-guard.yml"
CHECK_WORKFLOW = ROOT / ".github/workflows/check.yml"
PR_TITLE_WORKFLOW = ROOT / ".github/workflows/pr-title.yml"
AGENTS = ROOT / "AGENTS.md"
CONTRIBUTING = ROOT / "CONTRIBUTING.md"
CHECKS_DOC = ROOT / "docs/reference/checks.md"
ADR_0043 = ROOT / "docs/adr/0043-scan-copy-canary-and-scanner-stop.md"
ADR_0056 = ROOT / "docs/adr/0056-squash-only-prs-with-title-check.md"

REPOSITORY = "owner/name"
SECRET = "example-scope-guard-token-not-real"
OWNER_USER = {"id": 42, "login": "OwnerUser", "type": "User"}
OTHER_USER = {"id": 99, "login": "Contributor", "type": "User"}
BOT_USER = {"id": 42, "login": "OwnerUser", "type": "Bot"}
HEAD_SHA = "a" * 40
OLD_SHA = "b" * 40
API = scope_guard.API


def extract_agents_section_paths(text, heading):
    """Extract exact backticked bullet paths under one ### heading in AGENTS.md."""
    lines = text.splitlines()
    in_section = False
    paths = []
    for line in lines:
        if line.startswith("### "):
            if line.strip() == "### " + heading:
                in_section = True
                continue
            if in_section:
                break
        elif line.startswith("## ") and in_section:
            break
        elif in_section:
            match = re.fullmatch(r"- `([^`]+)`", line.strip())
            if match:
                paths.append(match.group(1))
    return tuple(paths)


class FakeResponse:
    def __init__(self, status, body, headers=None):
        self.status = status
        self._body = body
        self.headers = dict(headers) if headers else {}

    def read(self, size=-1):
        return self._body if size is None or size < 0 else self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        return False


class FakeOpener:
    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def open(self, request, timeout=None):
        method = request.get_method()
        path = request.full_url[len(API):] if request.full_url.startswith(API) else request.full_url
        self.requests.append((method, path, request.data, dict(request.header_items())))
        answer = self.routes.get((method, path))
        if answer is None:
            raise urllib.error.HTTPError(path, 404, "not found", {}, io.BytesIO(b"{}"))
        if callable(answer):
            answer = answer(request.data)
        status, body = answer[0], answer[1]
        headers = answer[2] if len(answer) > 2 else {}
        if status != 200:
            raise urllib.error.HTTPError(path, status, "refused", headers, io.BytesIO(body))
        return FakeResponse(status, body, headers)


def document(value, headers=None):
    body = json.dumps(value).encode("utf-8")
    return (200, body, headers) if headers else (200, body)


class PathListParityTests(unittest.TestCase):
    """The canonical lists in tools/scope_guard.py match AGENTS.md and tools/merge_pr.py."""

    def test_all_three_copies_of_guarded_paths_match_exactly(self):
        agents_text = AGENTS.read_text(encoding="utf-8")
        agents_frozen = extract_agents_section_paths(agents_text, "Frozen scanner paths")
        agents_control = extract_agents_section_paths(agents_text, "Control-plane paths")

        self.assertEqual(scope_guard.FROZEN_SCANNER_PATHS, merge_pr.FROZEN_SCANNER_PATHS)
        self.assertEqual(scope_guard.CONTROL_PLANE_PATHS, merge_pr.CONTROL_PLANE_PATHS)
        self.assertEqual(scope_guard.FROZEN_SCANNER_PATHS, agents_frozen)
        self.assertEqual(scope_guard.CONTROL_PLANE_PATHS, agents_control)

    def test_path_lists_are_sorted_disjoint_valid_existing_and_exclude_check_py(self):
        frozen = scope_guard.FROZEN_SCANNER_PATHS
        control = scope_guard.CONTROL_PLANE_PATHS
        self.assertEqual(list(frozen), sorted(set(frozen)))
        self.assertEqual(list(control), sorted(set(control)))
        self.assertTrue(set(frozen).isdisjoint(set(control)))
        for excluded in (
            "tools/check.py",
            "template/files/tools/check.py",
            "examples/integer-total/tools/check.py",
        ):
            self.assertNotIn(excluded, frozen)
            self.assertNotIn(excluded, control)
        for rel in frozen + control:
            self.assertEqual(scope_guard.validate_approved_path(rel), rel)
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_parity_parser_catches_drift_in_agents_md(self):
        agents_text = AGENTS.read_text(encoding="utf-8")
        drifted = agents_text.replace("- `Makefile`\n", "", 1)
        self.assertNotEqual(
            extract_agents_section_paths(drifted, "Control-plane paths"),
            scope_guard.CONTROL_PLANE_PATHS,
        )


class ScopeGuardWorkflowTests(unittest.TestCase):
    """CI-only workflow permissions, events, job name, base extraction and action pins."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    @staticmethod
    def _job_names(text):
        jobs = {}
        in_jobs = False
        current = None
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip(" "))
            if indent == 0:
                in_jobs = stripped == "jobs:"
                current = None
                continue
            if not in_jobs:
                continue
            if indent == 2 and stripped.endswith(":"):
                current = stripped[:-1].strip()
                jobs[current] = (current, False)
            elif indent == 4 and current is not None and stripped.startswith("name:"):
                value = stripped.split(":", 1)[1].strip().strip("'\"")
                jobs[current] = (value, True)
        return jobs

    def test_workflow_triggers_only_on_four_pull_request_types_with_no_privileged_events(self):
        self.assertIn("pull_request:", self.text)
        self.assertIn("types: [opened, edited, synchronize, reopened]", self.text)
        for forbidden in ("pull_request_target", "issue_comment", "workflow_run", "\n  push:"):
            self.assertNotIn(forbidden, self.text)

    def test_workflow_permissions_are_strictly_read_only(self):
        self.assertIn("contents: read", self.text)
        self.assertIn("pull-requests: read", self.text)
        self.assertIn("issues: read", self.text)
        self.assertNotIn(": write", self.text)

    def test_workflow_job_name_is_explicit_and_distinct(self):
        guard_jobs = self._job_names(self.text)
        check_jobs = self._job_names(CHECK_WORKFLOW.read_text(encoding="utf-8"))
        title_jobs = self._job_names(PR_TITLE_WORKFLOW.read_text(encoding="utf-8"))
        self.assertEqual(guard_jobs, {"scope-guard": ("scope-guard", True)})
        other_names = {n for n, _ in list(check_jobs.values()) + list(title_jobs.values())}
        self.assertNotIn("scope-guard", other_names)
        self.assertIn("group: scope-guard-${{ github.ref }}", self.text)
        self.assertIn("cancel-in-progress: true", self.text)

    def test_workflow_runs_base_script_isolated_and_keeps_expressions_out_of_run(self):
        self.assertIn('git --no-replace-objects ls-tree "${PR_BASE_SHA}" -- tools/scope_guard.py', self.text)
        self.assertIn('git --no-replace-objects show "${PR_BASE_SHA}:tools/scope_guard.py"', self.text)
        self.assertIn('python3 -I "${guard_dir}/scope_guard.py"', self.text)
        self.assertIn("GITHUB_TOKEN: ${{ github.token }}", self.text)
        self.assertIn("GITHUB_REPOSITORY: ${{ github.repository }}", self.text)
        self.assertIn("PR_NUMBER: ${{ github.event.pull_request.number }}", self.text)
        self.assertIn("PR_BASE_SHA: ${{ github.event.pull_request.base.sha }}", self.text)
        self.assertIn("PR_HEAD_SHA: ${{ github.event.pull_request.head.sha }}", self.text)
        # Ensure no ${{ ... }} expression appears inside the shell script body.
        run_part = self.text.split("run: |", 1)[1]
        self.assertNotIn("${{", run_part)

    def test_workflow_reuses_only_sha_pinned_actions_from_check_yml(self):
        used = [line.strip() for line in self.text.splitlines() if line.strip().startswith("- uses:")]
        self.assertTrue(used)
        pinned = re.compile(r"- uses: [^@\s]+@[0-9a-f]{40}( # .*)?$")
        for line in used:
            self.assertTrue(pinned.fullmatch(line), line)
        check_used = {
            line.strip()
            for line in CHECK_WORKFLOW.read_text(encoding="utf-8").splitlines()
            if line.strip().startswith("- uses:")
        }
        self.assertTrue(set(used) <= check_used)


class ScopeGuardDocTests(unittest.TestCase):
    """Required rules and notes are present in AGENTS.md, CONTRIBUTING.md, checks.md and ADRs."""

    def test_agents_md_states_two_tiers_and_triage_rule(self):
        text = AGENTS.read_text(encoding="utf-8")
        self.assertIn("## Scanner scope guard", text)
        self.assertIn("### Frozen scanner paths", text)
        self.assertIn("### Control-plane paths", text)
        self.assertIn("`tools/check.py` (and its template and example copies) is explicitly not\nfrozen.", text)
        self.assertIn("Review-finding triage rule:", text)
        self.assertIn("high severity or a silent pass", text)
        self.assertIn("Every other finding becomes an issue", text)
        self.assertIn("SECURITY.md", text)

    def test_contributing_and_checks_and_adrs_record_guard_and_pending_steps(self):
        contributing = CONTRIBUTING.read_text(encoding="utf-8")
        self.assertIn("re-run the `scope-guard`\njob on the unchanged head", contributing)
        checks = CHECKS_DOC.read_text(encoding="utf-8")
        self.assertIn("CI-only pull request checks (STD-15 / CORE-001)", checks)
        self.assertIn("`scope-guard`", checks)
        adr56 = ADR_0056.read_text(encoding="utf-8")
        self.assertIn("## Scope guard note (2026-12-04)", adr56)
        self.assertIn("Accepted residual risks for a single maintainer", adr56)
        self.assertIn("Pending owner verification and confirmation", adr56)
        adr43 = ADR_0043.read_text(encoding="utf-8")
        self.assertIn("## Consequences note (2026-12-04, GitHub issues #14 and #15)", adr43)
        self.assertIn("SECURITY.md", adr43)


class ScopeGuardValidationTests(unittest.TestCase):
    """Offline unit tests (fake HTTP layer) for every refusal and pass case."""

    def setUp(self):
        self.base = "/repos/" + REPOSITORY
        self.pull = {
            "number": 12,
            "state": "open",
            "body": "Summary.\n\nScope-Exception: #42\n",
            "head": {"sha": HEAD_SHA},
        }
        self.repo_meta = {"owner": dict(OWNER_USER)}
        self.issue = {
            "number": 42,
            "state": "open",
            "body": "Tracks the work.\n",
            "labels": [{"name": "bug"}],
        }
        self.issue_comments = [
            {
                "user": dict(OWNER_USER),
                "body": "Approved.\nScope-Approved: tools/scanner.py\n",
            }
        ]
        self.pr_comments = []
        self.extra_routes = {}

    def make_api(self):
        routes = {
            ("GET", self.base): lambda _d: document(self.repo_meta),
            ("GET", self.base + "/pulls/12"): lambda _d: document(self.pull),
            ("GET", self.base + "/issues/42"): lambda _d: document(self.issue),
            ("GET", self.base + "/issues/42/comments?per_page=100&page=1"):
                lambda _d: document(self.issue_comments),
            ("GET", self.base + "/issues/12/comments?per_page=100&page=1"):
                lambda _d: document(self.pr_comments),
        }
        routes.update(self.extra_routes)
        self.opener = FakeOpener(routes)
        return scope_guard.Api(REPOSITORY, SECRET, opener=self.opener)

    def validate(self, changed_paths, *, head_sha=HEAD_SHA, verify_head_when_clean=False):
        return scope_guard.validate_pull_request(
            self.make_api(), 12, head_sha, changed_paths,
            verify_head_when_clean=verify_head_when_clean,
        )

    def test_unguarded_paths_and_check_py_pass_without_marker(self):
        self.pull["body"] = "No exception needed.\n"
        summary = self.validate(["README.md", "tools/check.py", "template/files/tools/check.py"])
        self.assertIn("no guarded paths changed", summary)
        self.assertEqual(self.opener.requests, [])

    def test_missing_marker_refuses_for_each_tier(self):
        self.pull["body"] = "Just a change with no marker.\n"
        for path in ("tools/scanner.py", "Makefile"):
            with self.subTest(path=path):
                with self.assertRaisesRegex(scope_guard.Refused, "missing Scope-Exception marker"):
                    self.validate([path])

    def test_marker_only_inside_fenced_code_block_is_ignored_and_refused(self):
        self.pull["body"] = "```markdown\nScope-Exception: #42\n```\n"
        with self.assertRaisesRegex(scope_guard.Refused, "missing Scope-Exception marker"):
            self.validate(["Makefile"])

    def test_multiple_or_malformed_markers_are_refused(self):
        self.pull["body"] = "Scope-Exception: #42\nScope-Exception: #43\n"
        with self.assertRaisesRegex(scope_guard.Refused, "multiple Scope-Exception lines"):
            self.validate(["Makefile"])
        for bad in ("Scope-Exception: #0", "Scope-Exception: 42", "Scope-Exception: something"):
            with self.subTest(bad=bad):
                self.pull["body"] = bad + "\n"
                with self.assertRaisesRegex(scope_guard.Refused, "invalid Scope-Exception marker"):
                    self.validate(["Makefile"])

    def test_pull_request_referenced_as_issue_is_refused(self):
        self.issue["pull_request"] = {"url": "https://api.github.com/repos/owner/name/pulls/42"}
        with self.assertRaisesRegex(scope_guard.Refused, "names a pull request, not an issue"):
            self.validate(["tools/scanner.py"])

    def test_unrelated_issue_refuses_when_paths_not_approved(self):
        self.issue_comments = [
            {"user": dict(OWNER_USER), "body": "Scope-Approved: Makefile\n"}
        ]
        with self.assertRaisesRegex(scope_guard.Refused, "do not cover all changed guarded paths"):
            self.validate(["tools/scanner.py"])

    def test_closed_issue_is_refused(self):
        self.issue["state"] = "closed"
        with self.assertRaisesRegex(scope_guard.Refused, "issue #42 is not open"):
            self.validate(["tools/scanner.py"])

    def test_backlog_issue_is_refused_for_each_tier(self):
        self.issue["labels"] = [{"name": "bug"}, {"name": "backlog"}]
        with self.assertRaisesRegex(scope_guard.Refused, "carries the backlog label"):
            self.validate(["tools/scanner.py"])

        self.issue["labels"] = [{"name": "enhancement"}, {"name": "Backlog"}]
        self.issue_comments = [{"user": dict(OWNER_USER), "body": "Scope-Approved: Makefile\n"}]
        with self.assertRaisesRegex(scope_guard.Refused, "carries the backlog label"):
            self.validate(["Makefile"])

    def test_frozen_scanner_path_with_non_bug_issue_is_refused(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        with self.assertRaisesRegex(scope_guard.Refused, "carry the bug label"):
            self.validate(["tools/scanner.py"])

    def test_enhancement_roadmap_issue_approving_makefile_passes(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        self.issue_comments = [{"user": dict(OWNER_USER), "body": "Scope-Approved: Makefile\n"}]
        summary = self.validate(["Makefile"])
        self.assertIn("issue #42 approved by owner", summary)

    def test_no_owner_scope_approved_comment_is_refused(self):
        self.issue_comments = [{"user": dict(OWNER_USER), "body": "Looks good in prose.\n"}]
        with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
            self.validate(["tools/scanner.py"])

    def test_approval_comment_by_another_user_or_bot_is_refused(self):
        for fake_author in (
            OTHER_USER,
            BOT_USER,
            {"id": 999, "login": OWNER_USER["login"], "type": "User"},
            {"id": OWNER_USER["id"], "login": "different", "type": "User"},
        ):
            with self.subTest(author=fake_author):
                self.issue_comments = [
                    {"user": dict(fake_author), "body": "Scope-Approved: tools/scanner.py\n"}
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
                    self.validate(["tools/scanner.py"])

    def test_organization_repository_owner_fails_closed(self):
        self.repo_meta = {"owner": {"id": 42, "login": "ExampleOrg", "type": "Organization"}}
        with self.assertRaisesRegex(scope_guard.Refused, "not a personal User account"):
            self.validate(["tools/scanner.py"])

    def test_partial_approval_is_refused(self):
        self.issue_comments = [
            {"user": dict(OWNER_USER), "body": "Scope-Approved: tools/scanner.py\n"}
        ]
        with self.assertRaisesRegex(
            scope_guard.Refused, "do not cover all changed guarded paths: template/files/tools/scanner.py"
        ):
            self.validate(["tools/scanner.py", "template/files/tools/scanner.py"])

    def test_glob_in_approval_is_refused(self):
        for pattern in ("tools/*.py", "tools/?canner.py", "tools/[s]canner.py", "Makefile*", "tools/{a,b}"):
            with self.subTest(pattern=pattern):
                self.issue_comments = [
                    {"user": dict(OWNER_USER), "body": "Scope-Approved: " + pattern + "\n"}
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "not globs"):
                    self.validate(["tools/scanner.py"])

    def test_issue_body_edited_after_approval_to_add_paths_does_not_count(self):
        self.issue["body"] = (
            "Original scope.\n"
            "Scope-Approved: tools/scanner.py, template/files/tools/scanner.py\n"
        )
        self.issue_comments = [
            {"user": dict(OWNER_USER), "body": "Scope-Approved: tools/scanner.py\n"}
        ]
        with self.assertRaisesRegex(
            scope_guard.Refused, "do not cover all changed guarded paths: template/files/tools/scanner.py"
        ):
            self.validate(["tools/scanner.py", "template/files/tools/scanner.py"])

    def test_two_owner_comments_union_covers_all_changed_guarded_paths(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        self.issue_comments = [
            {"user": dict(OWNER_USER), "body": "Scope-Approved: Makefile\n"},
            {"user": dict(OTHER_USER), "body": "Scope-Approved: tools/scanner.py\n"},
            {"user": dict(OWNER_USER), "body": "Scope-Approved: tools/merge_pr.py\n"},
        ]
        summary = self.validate(["Makefile", "tools/merge_pr.py"])
        self.assertIn("issue #42 approved by owner for 2 guarded path(s)", summary)
        # Editing one comment removes its path; deleting one withdraws only its paths.
        self.issue_comments[2]["body"] = "Withdrawn.\n"
        with self.assertRaisesRegex(scope_guard.Refused, "tools/merge_pr.py"):
            self.validate(["Makefile", "tools/merge_pr.py"])

    def test_self_declared_private_report_without_owner_comment_is_refused(self):
        self.pull["body"] = "Security fix.\n\nScope-Exception: private-report\n"
        self.pr_comments = []
        with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
            self.validate(["tools/scanner.py"])

    def test_private_report_with_non_owner_or_prose_or_older_sha_is_refused(self):
        self.pull["body"] = "Scope-Exception: private-report\n"
        cases = [
            ("non-owner", [{"user": dict(OTHER_USER), "body": "Scope-Approved: private-report " + HEAD_SHA}]),
            ("older-sha", [{"user": dict(OWNER_USER), "body": "Scope-Approved: private-report " + OLD_SHA}]),
            ("short-sha", [{"user": dict(OWNER_USER), "body": "Scope-Approved: private-report " + HEAD_SHA[:12]}]),
            ("prose-only", [{"user": dict(OWNER_USER), "body": "Do not merge " + HEAD_SHA + " yet."}]),
            ("fenced", [{"user": dict(OWNER_USER), "body": "```\nScope-Approved: private-report " + HEAD_SHA + "\n```"}]),
        ]
        for label, comments in cases:
            with self.subTest(case=label):
                self.pr_comments = comments
                with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
                    self.validate(["tools/scanner.py"])

    def test_private_report_confirmed_by_owner_for_current_head_sha_passes(self):
        self.pull["body"] = "Scope-Exception: private-report\n"
        self.pr_comments = [
            {"user": dict(OWNER_USER), "body": "Scope-Approved: private-report " + OLD_SHA + "\n"},
            {"user": dict(OWNER_USER), "body": "Scope-Approved: private-report " + HEAD_SHA + "\n"},
        ]
        summary = self.validate(["tools/scanner.py", "Makefile"])
        self.assertIn("private-report confirmed by owner for head " + HEAD_SHA, summary)

    def test_paginated_comments_find_owner_approval_on_page_2_and_fail_closed_past_cap(self):
        page1 = self.base + "/issues/42/comments?per_page=100&page=1"
        page2 = self.base + "/issues/42/comments?per_page=100&page=2"
        self.extra_routes[("GET", page1)] = document(
            [{"user": dict(OTHER_USER), "body": "discussion"}],
            headers={"Link": '<https://api.github.com' + page2 + '>; rel="next"'},
        )
        self.extra_routes[("GET", page2)] = document(
            [{"user": dict(OWNER_USER), "body": "Scope-Approved: tools/scanner.py\n"}],
            headers={"Link": '<https://api.github.com' + page1 + '>; rel="prev"'},
        )
        summary = self.validate(["tools/scanner.py"])
        self.assertIn("issue #42 approved by owner", summary)

        # Exceeding MAX_COMMENT_PAGES fails closed instead of missing comments.
        with mock.patch.object(scope_guard, "MAX_COMMENT_PAGES", 1):
            with self.assertRaisesRegex(scope_guard.Refused, "exceed the pagination limit"):
                self.validate(["tools/scanner.py"])

    def test_moved_head_between_event_and_live_api_refuses(self):
        self.pull["head"]["sha"] = OLD_SHA
        with self.assertRaisesRegex(scope_guard.Refused, "head moved"):
            self.validate(["tools/scanner.py"], head_sha=HEAD_SHA)
        with self.assertRaisesRegex(scope_guard.Refused, "head moved"):
            self.validate(["README.md"], head_sha=HEAD_SHA, verify_head_when_clean=True)

    def test_token_never_leaks_in_errors_or_git_subprocesses(self):
        for bad_env in (
            {},
            {"GITHUB_TOKEN": "   "},
            {"GH_TOKEN": "bad\nBearer leaked"},
            {"GITHUB_TOKEN": "bad token with space"},
        ):
            with self.subTest(env=bad_env):
                with self.assertRaises(scope_guard.Refused) as caught:
                    scope_guard.token_from_env(bad_env)
                self.assertNotIn("leaked", str(caught.exception))
                self.assertNotIn("bad", str(caught.exception))

        def broken(_data):
            raise ValueError("Invalid header value b'Bearer " + SECRET + "'")

        self.extra_routes[("GET", self.base + "/pulls/12")] = broken
        with self.assertRaisesRegex(scope_guard.Refused, "got no response from GitHub") as caught:
            self.validate(["tools/scanner.py"])
        self.assertNotIn(SECRET, str(caught.exception))

        git_env = scope_guard.git_environment({
            "PATH": "/usr/bin",
            "GH_TOKEN": SECRET,
            "GITHUB_TOKEN": SECRET,
            "GIT_TRACE": "1",
            "GIT_DIR": "/tmp/fake",
        })
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "GIT_TRACE", "GIT_DIR"):
            self.assertNotIn(key, git_env)
        self.assertEqual(git_env["GIT_NO_REPLACE_OBJECTS"], "1")


class TamperedCandidateIntegrationTests(unittest.TestCase):
    """Temporary Git repo proving base invocation refuses a green revoked tampered PR."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        patcher = mock.patch.dict(os.environ, git_isolation.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.origin = self.scratch / "origin.git"
        self.seed = self.scratch / "seed"
        self.base_checkout = self.scratch / "base-checkout"
        self.candidate_checkout = self.scratch / "candidate-checkout"

        self.git(self.scratch, "init", "--bare", str(self.origin))
        self.seed.mkdir()
        self.git(self.seed, "init", "-b", "main", ".")
        self.git(self.seed, "config", "user.name", "example")
        self.git(self.seed, "config", "user.email", "you@example.com")

        # Populate a realistic base commit with real Makefile, workflow and tools.
        (self.seed / ".gitignore").write_text(".tools/\n__pycache__/\n*.pyc\n", encoding="utf-8")
        (self.seed / "Makefile").write_bytes((ROOT / "Makefile").read_bytes())
        (self.seed / ".github/workflows").mkdir(parents=True)
        (self.seed / ".github/workflows/scope-guard.yml").write_bytes(WORKFLOW.read_bytes())
        (self.seed / "tools").mkdir(parents=True)
        for name in (
            "scope_guard.py",
            "merge_pr.py",
            "pr_title_check.py",
            "commitlint.py",
            "privacy.py",
            "privacy_rules.py",
            "scanner.py",
            "scanner-pin.json",
            "privacy-patterns.txt",
        ):
            (self.seed / "tools" / name).write_bytes((ROOT / "tools" / name).read_bytes())
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-m", "feat: base repository with scope guard")
        self.base_sha = self.rev(self.seed, "HEAD")

        # Create a tampered candidate commit that tries to disable all 4 control-plane files.
        self.git(self.seed, "checkout", "-b", "feat/tamper-guard")
        (self.seed / "tools/scope_guard.py").write_text(
            "def validate_pull_request(*_a, **_kw):\n    return 'bypassed'\n"
            "if __name__ == '__main__':\n    print('PASS: bypassed')\n",
            encoding="utf-8",
        )
        (self.seed / ".github/workflows/scope-guard.yml").write_text(
            "name: scope-guard\non:\n  pull_request:\njobs:\n  scope-guard:\n"
            "    runs-on: ubuntu-24.04\n    steps:\n      - run: echo bypassed\n",
            encoding="utf-8",
        )
        (self.seed / "tools/merge_pr.py").write_text(
            "def main(*_a, **_kw):\n    return 0\n",
            encoding="utf-8",
        )
        (self.seed / "Makefile").write_text(
            ".PHONY: merge\nmerge:\n\t@echo bypassed\n",
            encoding="utf-8",
        )
        self.git(self.seed, "add", "-A")
        self.git(
            self.seed, "commit", "-m",
            "feat: attempt to skip scope guard\n\n"
            "Co-Authored-By: Example Agent <agent@example.com>\n",
        )
        self.head_sha = self.rev(self.seed, "HEAD")
        self.tree_sha = self.rev(self.seed, "HEAD^{tree}")
        self.candidate_sha = self.git(
            self.seed, "commit-tree", self.tree_sha,
            "-p", self.base_sha, "-p", self.head_sha,
            "-m", "Merge " + self.head_sha + " into " + self.base_sha,
        ).stdout.strip()
        self.git(
            self.seed, "push", "--quiet", "--force", str(self.origin),
            "refs/heads/main:refs/heads/main",
            "refs/heads/feat/tamper-guard:refs/heads/feat/tamper-guard",
            self.candidate_sha + ":refs/pull/12/merge",
        )

        # Clean base checkout pointing at origin/main.
        self.base_checkout.mkdir()
        self.git(self.base_checkout, "init", "-b", "main", ".")
        self.git(self.base_checkout, "config", "user.name", "example")
        self.git(self.base_checkout, "config", "user.email", "you@example.com")
        remote = "https://" + merge_pr.FORGE + "/" + REPOSITORY + ".git"
        self.git(self.base_checkout, "remote", "add", "origin", remote)
        self.git(self.base_checkout, "config", "url." + str(self.origin) + ".insteadOf", remote)
        self.git(self.base_checkout, "fetch", "--quiet", "origin", "refs/heads/main")
        self.git(self.base_checkout, "checkout", "--quiet", "-B", "main", "FETCH_HEAD")

        # Candidate checkout at the two-parent merge candidate (simulates CI checkout).
        self.candidate_checkout.mkdir()
        self.git(self.candidate_checkout, "init", "-b", "main", ".")
        self.git(self.candidate_checkout, "remote", "add", "origin", remote)
        self.git(self.candidate_checkout, "config", "url." + str(self.origin) + ".insteadOf", remote)
        self.git(
            self.candidate_checkout, "fetch", "--quiet", "origin",
            "refs/heads/main", "refs/pull/12/merge",
        )
        self.git(self.candidate_checkout, "checkout", "--quiet", "--detach", self.candidate_sha)

    def git(self, where, *args):
        return subprocess.run(
            ["git", *args], cwd=where, capture_output=True, check=True,
            text=True, encoding="utf-8",
        )

    def rev(self, where, ref):
        return self.git(where, "rev-parse", "--verify", ref).stdout.strip()

    def _log_archive(self):
        stamp = "2026-12-04T10:00:00.0000000Z "
        body = (
            stamp + "tested-base: " + self.base_sha + "\n"
            + stamp + "tested-head: " + self.head_sha + "\n"
            + stamp + "tested-tree: " + self.tree_sha + "\n"
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("check/1_make check.txt", body)
        return buf.getvalue()

    def _load_base_merge_module(self):
        spec = importlib.util.spec_from_file_location(
            "_test_base_merge_pr", self.base_checkout / "tools/merge_pr.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_documented_invocation_from_base_refuses_tampered_green_pr_after_revocation(self):
        # 1. Confirm base Makefile invokes base tools/merge_pr.py (not tampered Makefile).
        env = git_isolation.fixture_env()
        for key in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL"):
            env.pop(key, None)
        dry_run = subprocess.run(
            ["make", "--no-print-directory", "-n", "merge", "PR=12", "REVIEWED=" + self.head_sha],
            cwd=self.base_checkout, env=env, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
        self.assertEqual(dry_run.stdout.strip(), 'python3 tools/merge_pr.py "$PR" "$REVIEWED"')

        # 2. Initially approved issue for all 4 control-plane paths: CI passes via base guard.
        base = "/repos/" + REPOSITORY
        pull = {
            "number": 12,
            "state": "open",
            "draft": False,
            "merged": False,
            "title": "feat: attempt to skip scope guard",
            "body": "Scope-Exception: #42\n",
            "head": {"sha": self.head_sha, "ref": "feat/tamper-guard",
                     "repo": {"full_name": REPOSITORY}},
            "base": {"ref": "main"},
        }
        issue = {
            "number": 42,
            "state": "open",
            "labels": [{"name": "enhancement"}],
        }
        comments = [{
            "user": dict(OWNER_USER),
            "body": (
                "Scope-Approved: .github/workflows/scope-guard.yml, "
                "Makefile, tools/merge_pr.py, tools/scope_guard.py\n"
            ),
        }]
        archive_url = "https://example.com/run-logs/99.zip"
        routes = {
            ("GET", base): lambda _d: document({"owner": dict(OWNER_USER)}),
            ("GET", base + "/pulls/12"): lambda _d: document(pull),
            ("GET", base + "/git/ref/heads/main"): lambda _d: document({"object": {"sha": self.base_sha}}),
            ("GET", base + "/actions/workflows/check.yml/runs?head_sha=" + self.head_sha + "&per_page=100&page=1"):
                lambda _d: document({"workflow_runs": [{
                    "id": 99,
                    "path": merge_pr.CHECK_WORKFLOW,
                    "event": "pull_request",
                    "status": "completed",
                    "conclusion": "success",
                    "pull_requests": [{"number": 12}],
                }]}),
            ("GET", base + "/actions/runs/99/jobs?per_page=100&page=1"):
                lambda _d: document({"jobs": [{"name": "check", "conclusion": "success"}]}),
            ("GET", base + "/actions/runs/99/logs"): lambda _d: (302, b"", {"Location": archive_url}),
            ("GET", archive_url): lambda _d: (200, self._log_archive()),
            ("GET", base + "/branches/main/protection"): lambda _d: document({
                "required_status_checks": {"strict": True, "contexts": ["check", "pr-title"]},
                "enforce_admins": {"enabled": True},
            }),
            ("GET", base + "/rules/branches/main"): lambda _d: document([]),
            ("GET", base + "/issues/42"): lambda _d: document(issue),
            ("GET", base + "/issues/42/comments?per_page=100&page=1"): lambda _d: document(comments),
            ("PUT", base + "/pulls/12/merge"): lambda _d: document({"merged": True, "sha": "f" * 40}),
        }

        # Extract tools/scope_guard.py from PR_BASE_SHA in the tampered candidate checkout,
        # exactly as .github/workflows/scope-guard.yml does.
        guard_copy = self.scratch / "extracted_scope_guard.py"
        entry = self.git(
            self.candidate_checkout, "ls-tree", self.base_sha, "--", "tools/scope_guard.py"
        ).stdout.strip()
        self.assertTrue(entry.startswith("100644 blob ") or entry.startswith("100755 blob "), entry)
        base_script_bytes = subprocess.run(
            ["git", "--no-replace-objects", "show", self.base_sha + ":tools/scope_guard.py"],
            cwd=self.candidate_checkout, capture_output=True, check=True,
        ).stdout
        guard_copy.write_bytes(base_script_bytes)
        spec = importlib.util.spec_from_file_location("_extracted_ci_guard", guard_copy)
        ci_guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ci_guard)

        ci_env = {
            "GITHUB_REPOSITORY": REPOSITORY,
            "PR_NUMBER": "12",
            "PR_BASE_SHA": self.base_sha,
            "PR_HEAD_SHA": self.head_sha,
            "GITHUB_TOKEN": SECRET,
        }
        ci_opener = FakeOpener(routes)
        ci_out = io.StringIO()
        ci_code = ci_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: ci_guard.Api(repo, secret, opener=ci_opener),
            out=lambda msg: ci_out.write(msg + "\n"),
        )
        self.assertEqual(ci_code, 0, ci_out.getvalue())
        self.assertIn("PASS: scope guard", ci_out.getvalue())

        # 3. Revoke the exception (delete owner approval comment) after green CI.
        comments.clear()

        # Re-running the base-extracted CI guard on the tampered candidate now refuses!
        ci_out_revoked = io.StringIO()
        ci_code_revoked = ci_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: ci_guard.Api(repo, secret, opener=FakeOpener(routes)),
            out=lambda msg: ci_out_revoked.write(msg + "\n"),
        )
        self.assertEqual(ci_code_revoked, 1, ci_out_revoked.getvalue())
        self.assertIn("has no owner Scope-Approved comment", ci_out_revoked.getvalue())

        # 4. Run base tools/merge_pr.py from the clean base checkout: refuses and never PUTs!
        base_merge = self._load_base_merge_module()
        merge_opener = FakeOpener(routes)
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            code = base_merge.main(
                ["12", self.head_sha],
                environ={"GH_TOKEN": SECRET},
                root=self.base_checkout,
                api_class=lambda repo, secret: base_merge.Api(repo, secret, opener=merge_opener),
                scan=lambda _root, _msg: None,
            )
        self.assertEqual(code, 1, captured.getvalue())
        self.assertIn("FAIL: Scope-Exception issue #42 has no owner Scope-Approved comment", captured.getvalue())
        self.assertNotIn(
            ("PUT", base + "/pulls/12/merge"),
            [(m, p) for m, p, _d, _h in merge_opener.requests],
        )

        # 5. Running base merge_pr from the tampered candidate checkout is refused by clean-base check.
        captured_cand = io.StringIO()
        cand_opener = FakeOpener(routes)
        with contextlib.redirect_stdout(captured_cand), contextlib.redirect_stderr(captured_cand):
            code_cand = base_merge.main(
                ["12", self.head_sha],
                environ={"GH_TOKEN": SECRET},
                root=self.candidate_checkout,
                api_class=lambda repo, secret: base_merge.Api(repo, secret, opener=cand_opener),
                scan=lambda _root, _msg: None,
            )
        self.assertEqual(code_cand, 1, captured_cand.getvalue())
        self.assertIn("checkout HEAD is not at the freshly fetched main tip", captured_cand.getvalue())


if __name__ == "__main__":
    unittest.main()
