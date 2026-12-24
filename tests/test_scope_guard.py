"""Scope-guard policy, parity, workflow, provenance, fallback and real `make merge` tests."""
import http.server
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
# Last main commit before the scope guard (issue #15); its tree is the
# bootstrap base the workflow must report as NOT RUN.
PRE_POLICY_COMMIT = 'c60b12c938af9c935fb200eea2213c503e031ec3'
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / "tools"))
import check
import merge_pr
import scope_guard

WORKFLOW = ROOT / ".github/workflows/scope-guard.yml"
CHECK_WORKFLOW = ROOT / ".github/workflows/check.yml"
PR_TITLE_WORKFLOW = ROOT / ".github/workflows/pr-title.yml"
AGENTS = ROOT / "AGENTS.md"
# The part of AGENTS.md Section 9 that holds the path lists (ADR 0062).
PROJECT_RULES = ROOT / ".agents/project.md"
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


def extract_rules_section_paths(text, heading):
    """Extract exact backticked bullet paths under one ### heading in .agents/project.md."""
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


def parse_workflow_steps(text):
    """Parse steps under jobs.scope-guard.steps from .github/workflows/scope-guard.yml."""
    lines = text.splitlines()
    in_steps = False
    steps = []
    current = None
    in_run = False
    run_indent = None
    in_env = False
    for line in lines:
        if not in_steps:
            if line == "    steps:":
                in_steps = True
            continue
        if in_run:
            if line == "":
                current["run_lines"].append("")
                continue
            indent = len(line) - len(line.lstrip(" "))
            if run_indent is None:
                run_indent = indent
            if indent >= run_indent:
                current["run_lines"].append(line[run_indent:])
                continue
            in_run = False
            run_indent = None
        if line.startswith("      - "):
            current = {"raw": [line], "env": {}, "run_lines": [], "name": "", "uses": "", "id": ""}
            steps.append(current)
            in_env = False
            rest = line[len("      - "):]
            if rest.startswith("name: "):
                current["name"] = rest[len("name: "):].strip()
            elif rest.startswith("uses: "):
                current["uses"] = rest[len("uses: "):].strip()
            continue
        if current is None:
            continue
        current["raw"].append(line)
        if line.startswith("        name: "):
            current["name"] = line[len("        name: "):].strip()
            in_env = False
        elif line.startswith("        id: "):
            current["id"] = line[len("        id: "):].strip()
            in_env = False
        elif line == "        env:":
            in_env = True
        elif line == "        run: |":
            in_env = False
            in_run = True
            run_indent = None
        elif in_env and line.startswith("          ") and ":" in line:
            key, _, val = line.strip().partition(":")
            current["env"][key.strip()] = val.strip()
        elif line.strip() and not line.startswith("          "):
            in_env = False
    for step in steps:
        step["run"] = "\n".join(step["run_lines"]) + ("\n" if step["run_lines"] else "")
    return steps


def graphql_actor(user):
    if user is None:
        return None
    actor = {"__typename": user["type"], "login": user["login"]}
    if user["type"] == "User":
        actor["databaseId"] = user["id"]
    return actor


def make_edit(
    edit_id,
    *,
    editor=OWNER_USER,
    edited_at="2026-12-04T10:05:00Z",
    deleted_at=None,
    deleted_by=None,
):
    return {
        "id": edit_id,
        "editedAt": edited_at,
        "deletedAt": deleted_at,
        "deletedBy": graphql_actor(deleted_by),
        "editor": graphql_actor(editor),
    }


def make_comment(
    body,
    *,
    user=OWNER_USER,
    node_id="IC_comment_1",
    editor=None,
    last_edited_at=None,
    includes_created_edit=False,
    graphql_body=None,
    edits=None,
    edits_total_count=None,
    edit_pages=None,
):
    comment = {"user": dict(user), "body": body}
    if node_id is not None:
        comment["node_id"] = node_id
    if edit_pages is None:
        if edits is None:
            if last_edited_at is not None:
                edits = [
                    make_edit((node_id or "IC") + "_e1", editor=user, edited_at="2026-12-04T10:00:00Z"),
                    make_edit((node_id or "IC") + "_e2", editor=editor, edited_at=last_edited_at),
                ]
            else:
                edits = []
        total = len(edits) if edits_total_count is None else edits_total_count
        edit_pages = [(edits, False, None)]
    else:
        total = (
            sum(len(page_nodes) for page_nodes, _has_next, _cursor in edit_pages)
            if edits_total_count is None else edits_total_count
        )
    comment["_provenance"] = {
        "__typename": "IssueComment",
        "id": node_id,
        "body": body if graphql_body is None else graphql_body,
        "author": graphql_actor(user),
        "editor": graphql_actor(editor),
        "lastEditedAt": last_edited_at,
        "includesCreatedEdit": includes_created_edit,
    }
    comment["_edit_pages"] = edit_pages
    comment["_edits_total_count"] = total
    if graphql_body is not None:
        comment["_explicit_graphql_body"] = True
    return comment


def graphql_node_handler(comment_lists):
    def handle(raw_data):
        payload = json.loads(raw_data.decode("utf-8"))
        variables = payload.get("variables") or {}
        node_id = variables.get("id")
        after = variables.get("after")
        for items in comment_lists():
            for comment in items:
                if comment.get("node_id") == node_id:
                    prov = comment.get("_provenance")
                    if prov is None:
                        return document({"data": {"node": None}})
                    pages = comment.get("_edit_pages") or [([], False, None)]
                    page_index = 0
                    if after is not None:
                        matched = None
                        for idx in range(len(pages) - 1):
                            if pages[idx][2] == after:
                                matched = idx + 1
                                break
                        if matched is None:
                            return document({"data": {"node": None}})
                        page_index = matched
                    nodes, has_next, end_cursor = pages[page_index]
                    node = dict(prov)
                    if "_explicit_graphql_body" not in comment:
                        node["body"] = comment.get("body")
                    node["userContentEdits"] = {
                        "totalCount": comment.get("_edits_total_count", len(nodes)),
                        "pageInfo": {"hasNextPage": has_next, "endCursor": end_cursor},
                        "nodes": nodes,
                    }
                    return document({"data": {"node": node}})
        return document({"data": {"node": None}})
    return handle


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


class LocalFakeApiServer:
    """Loopback 127.0.0.1 HTTP server serving fake GitHub API routes for real `make merge` tests."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []
        self._lock = threading.Lock()
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _dispatch(self, method):
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length > 0 else None
                target_key = self.headers.get("X-Test-Original-Url") or self.path
                with parent._lock:
                    parent.requests.append((method, target_key, raw, dict(self.headers.items())))
                    answer = parent.routes.get((method, target_key))
                if answer is None:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b"{}")
                    return
                if callable(answer):
                    answer = answer(raw)
                status, body = answer[0], answer[1]
                headers = answer[2] if len(answer) > 2 else {}
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def do_GET(self):
                self._dispatch("GET")

            def do_POST(self):
                self._dispatch("POST")

            def do_PUT(self):
                self._dispatch("PUT")

            def log_message(self, _format, *_args):
                return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def write_loopback_sitecustomize(directory, port):
    """Write a test-only sitecustomize.py routing forge and example URLs to 127.0.0.1."""
    directory.mkdir(parents=True, exist_ok=True)
    code = (
        "import urllib.request\n"
        f"_TARGET = 'http://127.0.0.1:{int(port)}'\n"
        f"_API_PREFIX = {API!r}\n"
        "_ARCHIVE_PREFIX = 'https://example.com'\n"
        "_ORIG_OPEN = urllib.request.OpenerDirector.open\n"
        "def _redirected_open(self, fullurl, data=None, timeout=None):\n"
        "    if isinstance(fullurl, urllib.request.Request):\n"
        "        url = fullurl.full_url\n"
        "        if url.startswith(_API_PREFIX):\n"
        "            rel = url[len(_API_PREFIX):]\n"
        "            req = urllib.request.Request(_TARGET + rel, data=fullurl.data, method=fullurl.get_method())\n"
        "            for key, val in fullurl.header_items():\n"
        "                req.add_header(key, val)\n"
        "            fullurl = req\n"
        "        elif url.startswith(_ARCHIVE_PREFIX):\n"
        "            req = urllib.request.Request(_TARGET + '/__archive__', data=fullurl.data, method=fullurl.get_method())\n"
        "            for key, val in fullurl.header_items():\n"
        "                req.add_header(key, val)\n"
        "            req.add_header('X-Test-Original-Url', url)\n"
        "            fullurl = req\n"
        "    if timeout is None:\n"
        "        return _ORIG_OPEN(self, fullurl, data)\n"
        "    return _ORIG_OPEN(self, fullurl, data, timeout)\n"
        "urllib.request.OpenerDirector.open = _redirected_open\n"
    )
    (directory / "sitecustomize.py").write_text(code, encoding="utf-8")


class PathListParityTests(unittest.TestCase):
    """The canonical lists in tools/scope_guard.py match .agents/project.md and tools/merge_pr.py."""

    def test_all_three_copies_of_guarded_paths_match_exactly(self):
        rules_text = PROJECT_RULES.read_text(encoding="utf-8")
        rules_frozen = extract_rules_section_paths(rules_text, "Frozen scanner paths")
        rules_control = extract_rules_section_paths(rules_text, "Control-plane paths")

        self.assertEqual(scope_guard.FROZEN_SCANNER_PATHS, merge_pr.FROZEN_SCANNER_PATHS)
        self.assertEqual(scope_guard.CONTROL_PLANE_PATHS, merge_pr.CONTROL_PLANE_PATHS)
        self.assertEqual(scope_guard.FROZEN_SCANNER_PATHS, rules_frozen)
        self.assertEqual(scope_guard.CONTROL_PLANE_PATHS, rules_control)

    def test_agents_md_links_the_lists_and_holds_no_second_copy(self):
        text = AGENTS.read_text(encoding="utf-8")
        targets = check.link_targets(text, inline_only=True)
        self.assertIn(".agents/project.md", targets)
        self.assertIn(".agents/project.md#scanner-scope-guard", targets)
        for heading in ("### Frozen scanner paths", "### Control-plane paths"):
            self.assertNotIn(heading, text)
            self.assertEqual(PROJECT_RULES.read_text(encoding="utf-8").count(heading + "\n"), 1)

    def test_path_lists_are_sorted_disjoint_valid_and_exclude_check_py(self):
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

    def test_list_validation_does_not_block_approved_deletion_of_a_listed_path(self):
        with tempfile.TemporaryDirectory() as empty_checkout:
            with mock.patch.object(sys.modules[__name__], "ROOT", Path(empty_checkout)):
                self.test_path_lists_are_sorted_disjoint_valid_and_exclude_check_py()

    def test_parity_parser_catches_drift_in_project_rules(self):
        rules_text = PROJECT_RULES.read_text(encoding="utf-8")
        for heading, paths in (
            ("Frozen scanner paths", scope_guard.FROZEN_SCANNER_PATHS),
            ("Control-plane paths", scope_guard.CONTROL_PLANE_PATHS),
        ):
            last = "- `" + paths[-1] + "`\n"
            previous = "- `" + paths[-2] + "`\n"
            self.assertEqual(rules_text.count(previous + last), 1)
            for name, changed in (
                ("removed", previous),
                ("added", previous + last + "- `tools/unlisted.py`\n"),
                ("reordered", last + previous),
                ("renamed", previous + last.replace(".py", ".pyc")),
            ):
                with self.subTest(heading=heading, change=name):
                    drifted = rules_text.replace(previous + last, changed, 1)
                    self.assertNotEqual(extract_rules_section_paths(drifted, heading), paths)


class GuardedDeletionAndRenameTests(unittest.TestCase):
    """Git-fixture tests proving deletions and renames of guarded paths stay guarded."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        patcher = mock.patch.dict(os.environ, git_isolation.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.git("init", "-b", "main", ".")
        self.git("config", "user.name", "example")
        self.git("config", "user.email", "you@example.com")
        (self.repo / "tools").mkdir()
        (self.repo / "docs").mkdir()
        (self.repo / "tools/scanner.py").write_text("# scanner\n", encoding="utf-8")
        (self.repo / "Makefile").write_text(".PHONY: check\n", encoding="utf-8")
        (self.repo / "docs/note.txt").write_text("note\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-m", "feat: base files")
        self.base_sha = self.git("rev-parse", "HEAD").stdout.strip()

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, check=True,
            text=True, encoding="utf-8",
        )

    def test_deletion_of_guarded_scanner_and_control_plane_paths_is_classified_as_guarded(self):
        self.git("checkout", "-b", "feat/delete-scanner")
        self.git("rm", "tools/scanner.py")
        self.git("commit", "-m", "fix: remove retired scanner helper")
        head = self.git("rev-parse", "HEAD").stdout.strip()

        sg_paths = scope_guard.changed_files(self.repo, self.base_sha, head)
        mp_paths = merge_pr.changed_files(self.repo, self.base_sha, head)
        self.assertEqual(sg_paths, ["tools/scanner.py"])
        self.assertEqual(mp_paths, ["tools/scanner.py"])
        self.assertEqual(scope_guard.classify_paths(sg_paths), (["tools/scanner.py"], []))

        self.git("checkout", "-b", "feat/delete-makefile", self.base_sha)
        self.git("rm", "Makefile")
        self.git("commit", "-m", "chore: remove Makefile")
        head_cp = self.git("rev-parse", "HEAD").stdout.strip()
        cp_paths = scope_guard.changed_files(self.repo, self.base_sha, head_cp)
        self.assertEqual(cp_paths, ["Makefile"])
        self.assertEqual(scope_guard.classify_paths(cp_paths), ([], ["Makefile"]))

    def test_rename_from_or_onto_a_guarded_path_is_classified_as_guarded(self):
        # Renaming a guarded path away must keep the original guarded path in diff (--no-renames).
        self.git("checkout", "-b", "feat/rename-scanner")
        self.git("mv", "tools/scanner.py", "tools/scanner_moved.py")
        self.git("commit", "-m", "fix: rename scanner module")
        head = self.git("rev-parse", "HEAD").stdout.strip()

        sg_paths = scope_guard.changed_files(self.repo, self.base_sha, head)
        mp_paths = merge_pr.changed_files(self.repo, self.base_sha, head)
        self.assertEqual(sg_paths, ["tools/scanner.py", "tools/scanner_moved.py"])
        self.assertEqual(mp_paths, sg_paths)
        self.assertEqual(scope_guard.classify_paths(sg_paths), (["tools/scanner.py"], []))

        # Renaming an unguarded file onto a guarded path is also classified as guarded.
        self.git("checkout", "-b", "feat/rename-onto-guarded", self.base_sha)
        self.git("mv", "docs/note.txt", "tools/privacy.py")
        self.git("commit", "-m", "fix: move file onto guarded path")
        head_onto = self.git("rev-parse", "HEAD").stdout.strip()
        onto_paths = scope_guard.changed_files(self.repo, self.base_sha, head_onto)
        self.assertEqual(onto_paths, ["docs/note.txt", "tools/privacy.py"])
        self.assertEqual(scope_guard.classify_paths(onto_paths), (["tools/privacy.py"], []))


class ScopeGuardWorkflowTests(unittest.TestCase):
    """CI-only workflow permissions, events, job name, token scoping and action pins."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.steps = parse_workflow_steps(self.text)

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

    def test_github_token_is_scoped_strictly_to_the_python_guard_step(self):
        token_steps = [
            step["name"] for step in self.steps
            if "GITHUB_TOKEN" in step["env"]
            or any("github.token" in line for line in step["raw"])
        ]
        self.assertEqual(token_steps, ["Run scope-guard from the base branch"])
        guard_step = next(s for s in self.steps if s["name"] == "Run scope-guard from the base branch")
        self.assertEqual(guard_step["run"].strip(), 'exec python3 -I "$GUARD_SCRIPT"')
        self.assertNotIn("mktemp", guard_step["run"])
        self.assertNotIn("rm ", guard_step["run"])

        # Extraction (mktemp + git) and cleanup (rm) steps must never receive GITHUB_TOKEN.
        extract_step = next(s for s in self.steps if s["name"] == "Extract base scope guard or fallback lists")
        cleanup_step = next(s for s in self.steps if s["name"] == "Clean up extracted base files")
        self.assertNotIn("GITHUB_TOKEN", extract_step["env"])
        self.assertNotIn("GITHUB_TOKEN", cleanup_step["env"])
        self.assertIn("mktemp", extract_step["run"])
        self.assertIn("rm -rf", cleanup_step["run"])

    def test_workflow_runs_base_script_isolated_and_keeps_expressions_out_of_all_run_blocks(self):
        self.assertIn('git --no-replace-objects ls-tree "${PR_BASE_SHA}" -- tools/scope_guard.py', self.text)
        self.assertIn('git --no-replace-objects show "${PR_BASE_SHA}:tools/scope_guard.py"', self.text)
        self.assertIn('git --no-replace-objects show "${PR_BASE_SHA}:tools/merge_pr.py"', self.text)
        self.assertIn("GITHUB_TOKEN: ${{ github.token }}", self.text)
        self.assertIn("GITHUB_REPOSITORY: ${{ github.repository }}", self.text)
        self.assertIn("PR_NUMBER: ${{ github.event.pull_request.number }}", self.text)
        self.assertIn("PR_BASE_SHA: ${{ github.event.pull_request.base.sha }}", self.text)
        self.assertIn("PR_HEAD_SHA: ${{ github.event.pull_request.head.sha }}", self.text)
        run_steps = [s for s in self.steps if s["run"]]
        self.assertGreaterEqual(len(run_steps), 4)
        for step in run_steps:
            self.assertNotIn("${{", step["run"], step["name"])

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


class BaseDerivedCiFallbackTests(unittest.TestCase):
    """Execute the real workflow fallback steps when base lacks tools/scope_guard.py, modelling scope-guard as required."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        patcher = mock.patch.dict(os.environ, git_isolation.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.steps = {s["name"]: s for s in parse_workflow_steps(WORKFLOW.read_text(encoding="utf-8"))}
        self.origin = self.scratch / "origin.git"
        self.seed = self.scratch / "seed"
        self.base_checkout = self.scratch / "base-checkout"
        self.candidate_checkout = self.scratch / "candidate-checkout"

        self.git(self.scratch, "init", "--bare", str(self.origin))
        self.seed.mkdir()
        self.git(self.seed, "init", "-b", "main", ".")
        self.git(self.seed, "config", "user.name", "example")
        self.git(self.seed, "config", "user.email", "you@example.com")
        (self.seed / ".gitignore").write_text(".tools/\n__pycache__/\n*.pyc\n", encoding="utf-8")
        (self.seed / "AGENTS.md").write_bytes((ROOT / "AGENTS.md").read_bytes())
        (self.seed / "Makefile").write_bytes((ROOT / "Makefile").read_bytes())
        (self.seed / "README.md").write_text("base\n", encoding="utf-8")
        (self.seed / "tools").mkdir()
        for name in (
            "merge_pr.py",
            "pr_title_check.py",
            "commitlint.py",
            "files.py",
            "privacy.py",
            "privacy_rules.py",
            "scanner.py",
            "scanner-pin.json",
            "privacy-patterns.txt",
        ):
            (self.seed / "tools" / name).write_bytes((ROOT / "tools" / name).read_bytes())
        # Deliberately omit tools/scope_guard.py on base main!
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-m", "feat: base without tools/scope_guard.py")
        self.base_sha = self.rev(self.seed, "HEAD")

        remote = "https://" + merge_pr.FORGE + "/" + REPOSITORY + ".git"
        self.base_checkout.mkdir()
        self.git(self.base_checkout, "init", "-b", "main", ".")
        self.git(self.base_checkout, "config", "user.name", "example")
        self.git(self.base_checkout, "config", "user.email", "you@example.com")
        self.git(self.base_checkout, "remote", "add", "origin", remote)
        self.git(self.base_checkout, "config", "url." + str(self.origin) + ".insteadOf", remote)

        self.candidate_checkout.mkdir()
        self.git(self.candidate_checkout, "init", "-b", "main", ".")
        self.git(self.candidate_checkout, "remote", "add", "origin", remote)
        self.git(self.candidate_checkout, "config", "url." + str(self.origin) + ".insteadOf", remote)

    def git(self, where, *args):
        return subprocess.run(
            ["git", *args], cwd=where, capture_output=True, check=True,
            text=True, encoding="utf-8",
        )

    def rev(self, where, ref):
        return self.git(where, "rev-parse", "--verify", ref).stdout.strip()

    def _prepare_pr(self, branch, files):
        self.git(self.seed, "checkout", "--quiet", "-B", branch, self.base_sha)
        for rel, content in files.items():
            path = self.seed / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self.git(self.seed, "add", "-A")
        self.git(
            self.seed, "commit", "-m",
            "feat: pr change\n\nCo-Authored-By: Example Agent <agent@example.com>\n",
        )
        head_sha = self.rev(self.seed, "HEAD")
        tree_sha = self.rev(self.seed, "HEAD^{tree}")
        candidate_sha = self.git(
            self.seed, "commit-tree", tree_sha,
            "-p", self.base_sha, "-p", head_sha,
            "-m", "Merge " + head_sha + " into " + self.base_sha,
        ).stdout.strip()
        self.git(
            self.seed, "push", "--quiet", "--force", str(self.origin),
            "refs/heads/main:refs/heads/main",
            "refs/heads/" + branch + ":refs/heads/" + branch,
            candidate_sha + ":refs/pull/12/merge",
        )
        self.git(self.base_checkout, "fetch", "--quiet", "origin", "refs/heads/main")
        self.git(self.base_checkout, "checkout", "--quiet", "-B", "main", "FETCH_HEAD")
        self.git(
            self.candidate_checkout, "fetch", "--quiet", "origin",
            "refs/heads/main", "refs/pull/12/merge",
        )
        self.git(self.candidate_checkout, "checkout", "--quiet", "--detach", candidate_sha)
        return head_sha, tree_sha, candidate_sha

    def _run_workflow_fallback(self, base_sha, head_sha):
        runner_temp = self.scratch / "runner-temp"
        runner_temp.mkdir(exist_ok=True)
        gh_output = self.scratch / "github-output.txt"
        gh_output.write_text("", encoding="utf-8")

        base_env = git_isolation.fixture_env()
        base_env.pop("GITHUB_TOKEN", None)
        base_env.pop("GH_TOKEN", None)
        base_env["RUNNER_TEMP"] = str(runner_temp)
        base_env["GITHUB_OUTPUT"] = str(gh_output)
        base_env["PR_BASE_SHA"] = base_sha
        base_env["PR_HEAD_SHA"] = head_sha

        extract = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", self.steps["Extract base scope guard or fallback lists"]["run"]],
            cwd=self.candidate_checkout, env=base_env, capture_output=True, text=True, encoding="utf-8",
        )
        outputs = {}
        for line in gh_output.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, _, v = line.partition("=")
                outputs[k] = v

        result = extract
        try:
            if extract.returncode == 0 and outputs.get("mode") == "fallback":
                fb_env = dict(base_env)
                fb_env["BASE_MERGE_PR"] = outputs.get("base_merge_pr", "")
                result = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", self.steps["Run base-derived scope-guard fallback"]["run"]],
                    cwd=self.candidate_checkout, env=fb_env, capture_output=True, text=True, encoding="utf-8",
                )
        finally:
            if outputs.get("guard_dir"):
                clean_env = dict(base_env)
                clean_env["GUARD_DIR"] = outputs["guard_dir"]
                cleanup = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", self.steps["Clean up extracted base files"]["run"]],
                    cwd=self.candidate_checkout, env=clean_env, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(cleanup.returncode, 0, cleanup.stderr)
                self.assertFalse(Path(outputs["guard_dir"]).exists())
        return result, outputs

    def test_ordinary_pr_passes_required_ci_fallback_and_make_merge_when_base_lacks_guard(self):
        head_sha, tree_sha, _cand = self._prepare_pr(
            "feat/ordinary",
            {"README.md": "updated\n", "tools/check.py": "# not frozen\n"},
        )
        ci_res, outputs = self._run_workflow_fallback(self.base_sha, head_sha)
        self.assertEqual(outputs.get("mode"), "fallback")
        self.assertEqual(ci_res.returncode, 0, ci_res.stdout + ci_res.stderr)
        self.assertIn("PASS: scope guard (no guarded paths changed; base commit has no tools/scope_guard.py)", ci_res.stdout)

        # Model `scope-guard` as a required check on main: merge is allowed only if CI passed.
        merged_sha = "e" * 40
        stamp = "2026-12-04T10:00:00.0000000Z "
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr(
                "check/1_make check.txt",
                stamp + "tested-base: " + self.base_sha + "\n"
                + stamp + "tested-head: " + head_sha + "\n"
                + stamp + "tested-tree: " + tree_sha + "\n",
            )
        archive_bytes = buf.getvalue()
        base = "/repos/" + REPOSITORY
        archive_url = "https://example.com/run-logs/99.zip"
        required_check_passed = (ci_res.returncode == 0)
        pull_state = {
            "number": 12,
            "state": "open",
            "draft": False,
            "merged": False,
            "title": "feat: pr change",
            "body": "Ordinary change.\n",
            "head": {"sha": head_sha, "ref": "feat/ordinary", "repo": {"full_name": REPOSITORY}},
            "base": {"ref": "main"},
        }

        def handle_merge(_raw):
            if not required_check_passed:
                return (405, json.dumps({"message": "Required status check scope-guard failed"}).encode("utf-8"))
            pull_state["merged"] = True
            pull_state["state"] = "closed"
            pull_state["merge_commit_sha"] = merged_sha
            return document({"merged": True, "sha": merged_sha})

        routes = {
            ("GET", base + "/pulls/12"): lambda _d: document(pull_state),
            ("GET", base + "/git/ref/heads/main"): lambda _d: document({"object": {"sha": self.base_sha}}),
            ("GET", base + "/actions/workflows/check.yml/runs?head_sha=" + head_sha + "&per_page=100&page=1"):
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
            ("GET", archive_url): lambda _d: (200, archive_bytes),
            ("GET", base + "/branches/main/protection"): lambda _d: document({
                "required_status_checks": {"strict": True, "contexts": ["check", "pr-title", "scope-guard"]},
                "enforce_admins": {"enabled": True},
            }),
            ("GET", base + "/rules/branches/main"): lambda _d: document([]),
            ("PUT", base + "/pulls/12/merge"): handle_merge,
            ("GET", base + "/commits/" + merged_sha): lambda _d: document({
                "parents": [{"sha": self.base_sha}],
                "commit": {
                    "message": "feat: pr change (#12)\n\nfeat: pr change\n\nCo-Authored-By: Example Agent <agent@example.com>\n",
                    "tree": {"sha": tree_sha},
                },
            }),
        }
        opener = FakeOpener(routes)
        out = io.StringIO()
        code = merge_pr.main(
            ["12", head_sha],
            environ={"GH_TOKEN": SECRET},
            root=self.base_checkout,
            api_class=lambda repo, secret: merge_pr.Api(repo, secret, opener=opener),
            out=lambda msg: out.write(msg + "\n"),
            scan=lambda _root, _msg: None,
        )
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("no guarded paths changed (target tip has no tools/scope_guard.py)", out.getvalue())

    def test_guarded_pr_and_tampered_candidate_merge_pr_are_refused_by_ci_fallback(self):
        # 1. PR touching a frozen scanner path fails the required fallback check.
        head_frozen, _tree, _cand = self._prepare_pr("feat/touch-scanner", {"tools/scanner.py": "# edit\n"})
        res_frozen, _ = self._run_workflow_fallback(self.base_sha, head_frozen)
        self.assertEqual(res_frozen.returncode, 1, res_frozen.stdout + res_frozen.stderr)
        self.assertIn("refusing pull request that changes guarded paths: tools/scanner.py", res_frozen.stdout)

        # 2. Candidate PR tampering with tools/merge_pr.py to empty its lists cannot fool fallback
        #    because fallback reads PR_BASE_SHA:tools/merge_pr.py (never the candidate).
        head_tamper, _tree2, _cand2 = self._prepare_pr(
            "feat/tamper-merge-lists",
            {"tools/merge_pr.py": "FROZEN_SCANNER_PATHS = ()\nCONTROL_PLANE_PATHS = ()\n"},
        )
        res_tamper, _ = self._run_workflow_fallback(self.base_sha, head_tamper)
        self.assertEqual(res_tamper.returncode, 1, res_tamper.stdout + res_tamper.stderr)
        self.assertIn("tools/merge_pr.py", res_tamper.stdout)

    def test_non_regular_base_guard_symlink_fails_closed_without_falling_back(self):
        self.git(self.seed, "checkout", "--quiet", "main")
        (self.seed / "tools/scope_guard.py").symlink_to("merge_pr.py")
        self.git(self.seed, "add", "tools/scope_guard.py")
        self.git(self.seed, "commit", "-m", "chore: symlink guard on base")
        self.base_sha = self.rev(self.seed, "HEAD")

        head_sha, _tree, _cand = self._prepare_pr("feat/ordinary-after-symlink", {"README.md": "ok\n"})
        res, outputs = self._run_workflow_fallback(self.base_sha, head_sha)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertNotIn("mode", outputs)
        self.assertIn("tools/scope_guard.py is not a regular file", res.stdout)

    def test_post_policy_base_merge_pr_without_mirrored_lists_fails_closed(self):
        # Post-policy base (AGENTS.md declares ## Scanner scope guard) whose
        # tools/merge_pr.py lost its mirrored lists must fail closed with FAIL.
        self.git(self.seed, "checkout", "--quiet", "main")
        (self.seed / "tools/merge_pr.py").write_text("# broken post-policy merge_pr\n", encoding="utf-8")
        self.git(self.seed, "add", "tools/merge_pr.py")
        self.git(self.seed, "commit", "-m", "chore: post-policy base lacking mirrored lists")
        self.base_sha = self.rev(self.seed, "HEAD")

        head_sha, _tree, _cand = self._prepare_pr("feat/ordinary-no-lists", {"README.md": "ok\n"})
        res, outputs = self._run_workflow_fallback(self.base_sha, head_sha)
        self.assertEqual(outputs.get("mode"), "fallback")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("FAIL: base tools/merge_pr.py does not define mirrored scope-guard lists", res.stdout)

    def test_pre_policy_bootstrap_base_predecessor_reports_not_run_fail_closed(self):
        # Replay the real workflow against the actual predecessor tree: the fixed
        # pre-policy commit (neither tools/scope_guard.py nor mirrored lists nor
        # AGENTS section). Never origin/main, which carries the guard once it lands.
        pred_merge = subprocess.run(
            ["git", "--no-replace-objects", "show", f"{PRE_POLICY_COMMIT}:tools/merge_pr.py"],
            cwd=ROOT, capture_output=True,
        )
        pred_agents = subprocess.run(
            ["git", "--no-replace-objects", "show", f"{PRE_POLICY_COMMIT}:AGENTS.md"],
            cwd=ROOT, capture_output=True,
        )
        if pred_merge.returncode == 0 and pred_agents.returncode == 0:
            pre_merge_bytes = pred_merge.stdout
            pre_agents_bytes = pred_agents.stdout
        else:
            pre_merge_bytes = b"# pre-policy merge_pr (ADR 0059)\n"
            pre_agents_bytes = b"# Agent instructions\n"
        self.assertNotIn(b"FROZEN_SCANNER_PATHS", pre_merge_bytes)
        self.assertNotIn(b"## Scanner scope guard", pre_agents_bytes)

        self.git(self.seed, "checkout", "--quiet", "main")
        (self.seed / "tools/merge_pr.py").write_bytes(pre_merge_bytes)
        (self.seed / "AGENTS.md").write_bytes(pre_agents_bytes)
        self.git(self.seed, "add", "tools/merge_pr.py", "AGENTS.md")
        self.git(self.seed, "commit", "-m", "chore: pre-policy predecessor base (c60b12c shape)")
        self.base_sha = self.rev(self.seed, "HEAD")

        # Both an ordinary PR and a #15-like bootstrap PR fail closed with the distinct NOT RUN message.
        for branch, files in (
            ("feat/ordinary-pre-policy", {"README.md": "ordinary\n"}),
            ("feat/bootstrap-guard", {"tools/scope_guard.py": "# new guard\n"}),
        ):
            with self.subTest(branch=branch):
                head_sha, _tree, _cand = self._prepare_pr(branch, files)
                res, outputs = self._run_workflow_fallback(self.base_sha, head_sha)
                self.assertEqual(outputs.get("mode"), "fallback")
                self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
                self.assertIn("NOT RUN: base predates the scope guard: bootstrap rules apply", res.stdout)
                self.assertNotIn("PASS:", res.stdout)

    def test_file_named_head_in_candidate_works_for_workflow_fallback_and_installed_guard(self):
        # 1. Workflow fallback with a regular file named HEAD in the candidate.
        head_sha, _tree, _cand = self._prepare_pr("feat/file-named-head", {"HEAD": "regular file named HEAD\n"})
        res, outputs = self._run_workflow_fallback(self.base_sha, head_sha)
        self.assertEqual(outputs.get("mode"), "fallback")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("PASS: scope guard", res.stdout)

        # 2. Installed scope_guard.py with a regular file named HEAD in the candidate.
        base = "/repos/" + REPOSITORY
        routes = {
            ("GET", base + "/pulls/12"): lambda _d: document({
                "number": 12, "state": "open", "body": "Ordinary.\n", "head": {"sha": head_sha},
            }),
        }
        ci_env = {
            "GITHUB_REPOSITORY": REPOSITORY,
            "PR_NUMBER": "12",
            "PR_BASE_SHA": self.base_sha,
            "PR_HEAD_SHA": head_sha,
            "GITHUB_TOKEN": SECRET,
        }
        out = io.StringIO()
        code = scope_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: scope_guard.Api(repo, secret, opener=FakeOpener(routes)),
            out=lambda msg: out.write(msg + "\n"),
        )
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("PASS: scope guard (no guarded paths changed)", out.getvalue())

        # Also verify HEAD file + guarded path triggers policy refusal (not git ambiguity error).
        head_guarded, _t2, _c2 = self._prepare_pr(
            "feat/head-and-guarded",
            {"HEAD": "regular file\n", "tools/scanner.py": "# edit\n"},
        )
        routes[("GET", base + "/pulls/12")] = lambda _d: document({
            "number": 12, "state": "open", "body": "No marker.\n", "head": {"sha": head_guarded},
        })
        ci_env["PR_HEAD_SHA"] = head_guarded
        out_guarded = io.StringIO()
        code_guarded = scope_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: scope_guard.Api(repo, secret, opener=FakeOpener(routes)),
            out=lambda msg: out_guarded.write(msg + "\n"),
        )
        self.assertEqual(code_guarded, 1, out_guarded.getvalue())
        self.assertIn("missing Scope-Exception marker", out_guarded.getvalue())


class ScopeGuardDocTests(unittest.TestCase):
    """Required rules and notes are present in the project rules, CONTRIBUTING.md, checks.md and ADRs."""

    def test_agents_md_keeps_the_guard_heading_and_summary(self):
        # The scope-guard workflow looks for this heading in the base AGENTS.md.
        text = AGENTS.read_text(encoding="utf-8")
        self.assertEqual(text.splitlines().count("## Scanner scope guard"), 1)
        summary = text.split("## Scanner scope guard\n", 1)[1]
        self.assertIn("before you plan a change", summary)
        self.assertIn("the owner's approval on GitHub, which agents never post", summary)
        self.assertIn("Merge such a PR only with `make merge`", summary)

    def test_project_rules_state_two_tiers_and_triage_rule(self):
        text = PROJECT_RULES.read_text(encoding="utf-8")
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
        self.assertIn("GitHub's merge `PUT` binds only `sha`", adr56)
        self.assertIn("after `make merge`'s final pre-write API reads", adr56)
        self.assertIn("userContentEdits", adr56)
        self.assertIn("maximum of 100 edits", adr56)
        self.assertIn("Pre-policy bootstrap base", adr56)
        self.assertIn("inherited from the caller's environment", adr56)
        self.assertIn("both** GraphQL exception routes", adr56)
        adr43 = ADR_0043.read_text(encoding="utf-8")
        self.assertIn("## Consequences note (2026-12-04, GitHub issues #14 and #15)", adr43)
        self.assertIn("SECURITY.md", adr43)

    def test_revocation_wording_matches_the_guard(self):
        # A merge stops only when no valid exception remains: `bug` matters only
        # for frozen scanner paths, approvals must still cover every changed
        # guarded path, and one valid private-report confirmation suffices.
        def flat(path):
            return " ".join(path.read_text(encoding="utf-8").split())
        for text in (flat(CONTRIBUTING), flat(ADR_0056)):
            self.assertIn("a removed `bug` label on an issue that covers a frozen scanner path", text)
            self.assertIn("approvals that no longer cover every changed guarded path", text)
            self.assertIn("the loss of every valid owner `private-report` confirmation", text)
            self.assertNotIn("a deleted approval comment or a withdrawn owner comment", text)
            self.assertNotIn("a removed `bug` label, an added `backlog` label", text)


class ScopeGuardValidationTests(unittest.TestCase):
    """Offline unit tests (fake HTTP layer) for every refusal, pass and edit-provenance case."""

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
            make_comment("Approved.\nScope-Approved: tools/scanner.py\n", node_id="IC_issue_1")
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
            ("POST", "/graphql"): graphql_node_handler(lambda: (self.issue_comments, self.pr_comments)),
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
        self.issue_comments = [make_comment("Scope-Approved: Makefile\n", node_id="IC_issue_1")]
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
        self.issue_comments = [make_comment("Scope-Approved: Makefile\n", node_id="IC_issue_1")]
        with self.assertRaisesRegex(scope_guard.Refused, "carries the backlog label"):
            self.validate(["Makefile"])

    def test_frozen_scanner_path_with_non_bug_issue_is_refused(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        with self.assertRaisesRegex(scope_guard.Refused, "carry the bug label"):
            self.validate(["tools/scanner.py"])

    def test_enhancement_roadmap_issue_approving_makefile_passes(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        self.issue_comments = [make_comment("Scope-Approved: Makefile\n", node_id="IC_issue_1")]
        summary = self.validate(["Makefile"])
        self.assertIn("issue #42 approved by owner", summary)

    def test_no_owner_scope_approved_comment_is_refused(self):
        self.issue_comments = [make_comment("Looks good in prose.\n", node_id="IC_issue_1")]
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
                    make_comment("Scope-Approved: tools/scanner.py\n", user=fake_author, node_id="IC_bad")
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
                    self.validate(["tools/scanner.py"])

    def test_organization_repository_owner_fails_closed(self):
        self.repo_meta = {"owner": {"id": 42, "login": "ExampleOrg", "type": "Organization"}}
        with self.assertRaisesRegex(scope_guard.Refused, "not a personal User account"):
            self.validate(["tools/scanner.py"])

    def test_partial_approval_is_refused(self):
        self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_issue_1")]
        with self.assertRaisesRegex(
            scope_guard.Refused, "do not cover all changed guarded paths: template/files/tools/scanner.py"
        ):
            self.validate(["tools/scanner.py", "template/files/tools/scanner.py"])

    def test_glob_in_approval_is_refused(self):
        for pattern in ("tools/*.py", "tools/?canner.py", "tools/[s]canner.py", "Makefile*", "tools/{a,b}"):
            with self.subTest(pattern=pattern):
                self.issue_comments = [make_comment("Scope-Approved: " + pattern + "\n", node_id="IC_glob")]
                with self.assertRaisesRegex(scope_guard.Refused, "not globs"):
                    self.validate(["tools/scanner.py"])

    def test_issue_body_edited_after_approval_to_add_paths_does_not_count(self):
        self.issue["body"] = (
            "Original scope.\n"
            "Scope-Approved: tools/scanner.py, template/files/tools/scanner.py\n"
        )
        self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_issue_1")]
        with self.assertRaisesRegex(
            scope_guard.Refused, "do not cover all changed guarded paths: template/files/tools/scanner.py"
        ):
            self.validate(["tools/scanner.py", "template/files/tools/scanner.py"])

    def test_two_owner_comments_union_covers_all_changed_guarded_paths(self):
        self.issue["labels"] = [{"name": "enhancement"}]
        self.issue_comments = [
            make_comment("Scope-Approved: Makefile\n", node_id="IC_1"),
            make_comment("Scope-Approved: tools/scanner.py\n", user=OTHER_USER, node_id="IC_2"),
            make_comment("Scope-Approved: tools/merge_pr.py\n", node_id="IC_3"),
        ]
        summary = self.validate(["Makefile", "tools/merge_pr.py"])
        self.assertIn("issue #42 approved by owner for 2 guarded path(s)", summary)
        # Editing one comment removes its path; deleting one withdraws only its paths.
        self.issue_comments[2]["body"] = "Withdrawn.\n"
        with self.assertRaisesRegex(scope_guard.Refused, "tools/merge_pr.py"):
            self.validate(["Makefile", "tools/merge_pr.py"])

    def test_issue_route_comment_provenance_controls_edited_approvals(self):
        # 1. Owner-written unedited counts.
        self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_unedited")]
        self.assertIn("issue #42 approved by owner", self.validate(["tools/scanner.py"]))

        # 2. Owner-written and owner-edited counts.
        self.issue_comments = [
            make_comment(
                "Scope-Approved: tools/scanner.py\n",
                node_id="IC_owner_edited",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:05:00Z",
                includes_created_edit=True,
            )
        ]
        self.assertIn("issue #42 approved by owner", self.validate(["tools/scanner.py"]))

        # 3. Owner-written but edited by another user, Bot, spoofed id/login or deleted editor does not count.
        for label, editor in (
            ("other-user", OTHER_USER),
            ("bot-same-id", BOT_USER),
            ("wrong-id", {"id": 999, "login": OWNER_USER["login"], "type": "User"}),
            ("wrong-login", {"id": OWNER_USER["id"], "login": "impostor", "type": "User"}),
            ("deleted-editor", None),
        ):
            with self.subTest(editor=label):
                self.issue_comments = [
                    make_comment(
                        "Scope-Approved: tools/scanner.py\n",
                        node_id="IC_bad_edit",
                        editor=editor,
                        last_edited_at="2026-12-04T10:05:00Z",
                        includes_created_edit=True,
                    )
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
                    self.validate(["tools/scanner.py"])

        # 4. Ambiguous edit metadata (lastEditedAt is None while includesCreatedEdit is True or editor set) fails closed.
        for label, kwargs in (
            ("null-lastEditedAt-with-includesCreatedEdit", {"last_edited_at": None, "editor": None, "includes_created_edit": True}),
            ("null-lastEditedAt-with-editor", {"last_edited_at": None, "editor": OWNER_USER, "includes_created_edit": False}),
            ("missing-node-id", {"node_id": None}),
        ):
            with self.subTest(ambiguous=label):
                self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", **kwargs)]
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
                    self.validate(["tools/scanner.py"])

        # 5. Provenance lookup failures (HTTP 500, GraphQL errors, transport error) fail closed without leaking token.
        self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_fail")]
        failure_routes = (
            ("http-500", lambda _d: (500, b"error")),
            ("http-403", lambda _d: (403, b"{}")),
            ("graphql-errors", lambda _d: document({"data": {"node": None}, "errors": [{"message": "forbidden"}]})),
            ("invalid-json", lambda _d: (200, b"not-json")),
            ("transport-error", lambda _d: (_ for _ in ()).throw(ValueError("Bearer " + SECRET))),
        )
        for label, handler in failure_routes:
            with self.subTest(failure=label):
                self.extra_routes[("POST", "/graphql")] = handler
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment") as caught:
                    self.validate(["tools/scanner.py"])
                self.assertNotIn(SECRET, str(caught.exception))
        self.extra_routes.pop(("POST", "/graphql"), None)

        # 6. A live GraphQL body change takes precedence over stale REST body (no REST-vs-GraphQL race).
        drift = make_comment(
            "Scope-Approved: tools/scanner.py\n",
            node_id="IC_drift",
            graphql_body="Withdrawn live.\n",
        )
        drift["_explicit_graphql_body"] = True
        self.issue_comments = [drift]
        with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
            self.validate(["tools/scanner.py"])

        # 7. An ignored moderator-edited comment does not prevent a separate valid owner comment from counting.
        self.issue_comments = [
            make_comment(
                "Scope-Approved: tools/*.py\n",
                node_id="IC_mod_edited",
                editor=OTHER_USER,
                last_edited_at="2026-12-04T10:05:00Z",
                includes_created_edit=True,
            ),
            make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_valid_owner"),
        ]
        self.assertIn("issue #42 approved by owner", self.validate(["tools/scanner.py"]))

        # 8. Mixed history (moderator edit then owner edit, so author == editor == owner) does NOT count!
        self.issue_comments = [
            make_comment(
                "Fixed typo.\nScope-Approved: tools/scanner.py\n",
                node_id="IC_mixed_history",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:10:00Z",
                includes_created_edit=True,
                edits=[
                    make_edit("E1", editor=OWNER_USER, edited_at="2026-12-04T10:00:00Z"),
                    make_edit("E2", editor=OTHER_USER, edited_at="2026-12-04T10:05:00Z"),
                    make_edit("E3", editor=OWNER_USER, edited_at="2026-12-04T10:10:00Z"),
                ],
            )
        ]
        with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
            self.validate(["tools/scanner.py"])

        # 9. Owner-only multi-edit history across multiple GraphQL userContentEdits pages counts!
        self.issue_comments = [
            make_comment(
                "Scope-Approved: tools/scanner.py\n",
                node_id="IC_multipage_owner",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:15:00Z",
                includes_created_edit=True,
                edit_pages=[
                    (
                        [
                            make_edit("MP1", editor=OWNER_USER, edited_at="2026-12-04T10:00:00Z"),
                            make_edit("MP2", editor=OWNER_USER, edited_at="2026-12-04T10:05:00Z"),
                        ],
                        True,
                        "cursor_page_1",
                    ),
                    (
                        [
                            make_edit("MP3", editor=OWNER_USER, edited_at="2026-12-04T10:15:00Z"),
                        ],
                        False,
                        None,
                    ),
                ],
            )
        ]
        self.assertIn("issue #42 approved by owner", self.validate(["tools/scanner.py"]))
        graphql_calls = [req for req in self.opener.requests if req[:2] == ("POST", "/graphql")]
        self.assertEqual(len(graphql_calls), 2)

        # 10. Pruned (>=100 edits), truncated/incomplete, missing created edit, redacted, and null-editor histories fail closed.
        bad_history_cases = [
            (
                "pruned-100-edits",
                {
                    "edits": [make_edit("P" + str(i), editor=OWNER_USER) for i in range(100)],
                    "edits_total_count": 100,
                },
            ),
            (
                "truncated-count-mismatch",
                {
                    "edits": [make_edit("T1", editor=OWNER_USER)],
                    "edits_total_count": 3,
                },
            ),
            (
                "missing-end-cursor",
                {
                    "edit_pages": [([make_edit("C1", editor=OWNER_USER)], True, None)],
                    "edits_total_count": 2,
                },
            ),
            (
                "missing-created-edit",
                {
                    "includes_created_edit": False,
                    "edits": [make_edit("NC1", editor=OWNER_USER)],
                },
            ),
            (
                "redacted-deletedAt",
                {
                    "edits": [
                        make_edit("R1", editor=OWNER_USER, deleted_at="2026-12-04T10:06:00Z"),
                        make_edit("R2", editor=OWNER_USER),
                    ],
                },
            ),
            (
                "redacted-deletedBy",
                {
                    "edits": [
                        make_edit("R3", editor=OWNER_USER, deleted_by=OWNER_USER),
                        make_edit("R4", editor=OWNER_USER),
                    ],
                },
            ),
            (
                "null-ghost-editor",
                {
                    "edits": [
                        make_edit("G1", editor=None),
                        make_edit("G2", editor=OWNER_USER),
                    ],
                },
            ),
        ]
        for label, extra in bad_history_cases:
            with self.subTest(history=label):
                kwargs = {
                    "node_id": "IC_bad_hist_" + label,
                    "editor": OWNER_USER,
                    "last_edited_at": "2026-12-04T10:10:00Z",
                    "includes_created_edit": True,
                }
                kwargs.update(extra)
                self.issue_comments = [make_comment("Scope-Approved: tools/scanner.py\n", **kwargs)]
                with self.assertRaisesRegex(scope_guard.Refused, "has no owner Scope-Approved comment"):
                    self.validate(["tools/scanner.py"])

        # 11. Candidate discovery is by owner author/ID only: a marker newly added in the live GraphQL body counts.
        self.issue_comments = [
            make_comment(
                "Initial discussion without marker.\n",
                node_id="IC_added_live",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:20:00Z",
                includes_created_edit=True,
                graphql_body="Updated.\nScope-Approved: tools/scanner.py\n",
            )
        ]
        self.assertIn("issue #42 approved by owner", self.validate(["tools/scanner.py"]))

    def test_self_declared_private_report_without_owner_comment_is_refused(self):
        self.pull["body"] = "Security fix.\n\nScope-Exception: private-report\n"
        self.pr_comments = []
        with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
            self.validate(["tools/scanner.py"])

    def test_private_report_with_non_owner_or_prose_or_older_sha_is_refused(self):
        self.pull["body"] = "Scope-Exception: private-report\n"
        cases = [
            ("non-owner", [make_comment("Scope-Approved: private-report " + HEAD_SHA, user=OTHER_USER, node_id="IC_p1")]),
            ("older-sha", [make_comment("Scope-Approved: private-report " + OLD_SHA, node_id="IC_p2")]),
            ("short-sha", [make_comment("Scope-Approved: private-report " + HEAD_SHA[:12], node_id="IC_p3")]),
            ("prose-only", [make_comment("Do not merge " + HEAD_SHA + " yet.", node_id="IC_p4")]),
            ("fenced", [make_comment("```\nScope-Approved: private-report " + HEAD_SHA + "\n```", node_id="IC_p5")]),
        ]
        for label, comments in cases:
            with self.subTest(case=label):
                self.pr_comments = comments
                with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
                    self.validate(["tools/scanner.py"])

    def test_private_report_confirmed_by_owner_for_current_head_sha_passes(self):
        self.pull["body"] = "Scope-Exception: private-report\n"
        self.pr_comments = [
            make_comment("Scope-Approved: private-report " + OLD_SHA + "\n", node_id="IC_pr_1"),
            make_comment("Scope-Approved: private-report " + HEAD_SHA + "\n", node_id="IC_pr_2"),
        ]
        summary = self.validate(["tools/scanner.py", "Makefile"])
        self.assertIn("private-report confirmed by owner for head " + HEAD_SHA, summary)

    def test_private_report_route_comment_provenance_controls_edited_approvals(self):
        self.pull["body"] = "Scope-Exception: private-report\n"
        approval_line = "Scope-Approved: private-report " + HEAD_SHA + "\n"

        # 1. Owner-written unedited counts.
        self.pr_comments = [make_comment(approval_line, node_id="IC_pr_unedited")]
        self.assertIn("private-report confirmed by owner", self.validate(["tools/scanner.py"]))

        # 2. Owner-written and owner-edited counts.
        self.pr_comments = [
            make_comment(
                approval_line,
                node_id="IC_pr_owner_edited",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:05:00Z",
                includes_created_edit=True,
            )
        ]
        self.assertIn("private-report confirmed by owner", self.validate(["tools/scanner.py"]))

        # 3. Edited by another user or deleted editor does not count.
        for label, editor in (("other-user", OTHER_USER), ("bot", BOT_USER), ("deleted-editor", None)):
            with self.subTest(editor=label):
                self.pr_comments = [
                    make_comment(
                        approval_line,
                        node_id="IC_pr_bad_edit",
                        editor=editor,
                        last_edited_at="2026-12-04T10:05:00Z",
                        includes_created_edit=True,
                    )
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
                    self.validate(["tools/scanner.py"])

        # 4. Provenance lookup failure (HTTP 500, GraphQL errors, transport error, missing node_id) fails closed.
        self.pr_comments = [make_comment(approval_line, node_id="IC_pr_fail")]
        for label, handler in (
            ("http-500", lambda _d: (500, b"error")),
            ("graphql-errors", lambda _d: document({"data": {"node": None}, "errors": [{"message": "denied"}]})),
            ("transport-error", lambda _d: (_ for _ in ()).throw(ValueError("Bearer " + SECRET))),
        ):
            with self.subTest(failure=label):
                self.extra_routes[("POST", "/graphql")] = handler
                with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment") as caught:
                    self.validate(["tools/scanner.py"])
                self.assertNotIn(SECRET, str(caught.exception))
        self.extra_routes.pop(("POST", "/graphql"), None)

        self.pr_comments = [make_comment(approval_line, node_id=None)]
        with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
            self.validate(["tools/scanner.py"])

        # 5. Mixed history (moderator edit then owner edit, so author == editor == owner) does NOT count!
        self.pr_comments = [
            make_comment(
                "Note.\n" + approval_line,
                node_id="IC_pr_mixed",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:10:00Z",
                includes_created_edit=True,
                edits=[
                    make_edit("PE1", editor=OWNER_USER, edited_at="2026-12-04T10:00:00Z"),
                    make_edit("PE2", editor=OTHER_USER, edited_at="2026-12-04T10:05:00Z"),
                    make_edit("PE3", editor=OWNER_USER, edited_at="2026-12-04T10:10:00Z"),
                ],
            )
        ]
        with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
            self.validate(["tools/scanner.py"])

        # 6. Owner-only multi-edit history counts; pruned/redacted/null-editor histories do not count.
        self.pr_comments = [
            make_comment(
                approval_line,
                node_id="IC_pr_multi_owner",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:15:00Z",
                includes_created_edit=True,
                edit_pages=[
                    ([make_edit("PM1", editor=OWNER_USER)], True, "pr_cur_1"),
                    ([make_edit("PM2", editor=OWNER_USER)], False, None),
                ],
            )
        ]
        self.assertIn("private-report confirmed by owner", self.validate(["tools/scanner.py"]))

        for label, extra in (
            ("pruned", {"edits": [make_edit("PP" + str(i), editor=OWNER_USER) for i in range(100)], "edits_total_count": 100}),
            ("redacted", {"edits": [make_edit("PR1", editor=OWNER_USER, deleted_at="2026-12-04T10:06:00Z")]}),
            ("null-editor", {"edits": [make_edit("PG1", editor=None), make_edit("PG2", editor=OWNER_USER)]}),
        ):
            with self.subTest(pr_history=label):
                self.pr_comments = [
                    make_comment(
                        approval_line,
                        node_id="IC_pr_bad_" + label,
                        editor=OWNER_USER,
                        last_edited_at="2026-12-04T10:10:00Z",
                        includes_created_edit=True,
                        **extra,
                    )
                ]
                with self.assertRaisesRegex(scope_guard.Refused, "private-report requires an owner comment"):
                    self.validate(["tools/scanner.py"])

    def test_paginated_comments_find_owner_approval_on_page_2_and_fail_closed_past_cap(self):
        page1 = self.base + "/issues/42/comments?per_page=100&page=1"
        page2 = self.base + "/issues/42/comments?per_page=100&page=2"
        page1_comments = [make_comment("discussion", user=OTHER_USER, node_id="IC_page1")]
        page2_comments = [make_comment("Scope-Approved: tools/scanner.py\n", node_id="IC_page2")]
        self.issue_comments = page1_comments + page2_comments
        self.extra_routes[("GET", page1)] = document(
            page1_comments,
            headers={"Link": '<https://api.github.com' + page2 + '>; rel="next"'},
        )
        self.extra_routes[("GET", page2)] = document(
            page2_comments,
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
    """Temporary Git repo executing real `make merge` against a loopback fake GitHub API."""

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
            "files.py",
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

    def _run_real_make_merge(self, checkout, server_port):
        transport_dir = self.scratch / "test_transport"
        write_loopback_sitecustomize(transport_dir, server_port)
        env = git_isolation.fixture_env()
        for key in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL"):
            env.pop(key, None)
        env["GH_TOKEN"] = SECRET
        env["PYTHONPATH"] = str(transport_dir)
        return subprocess.run(
            ["make", "--no-print-directory", "merge", "PR=12", "REVIEWED=" + self.head_sha],
            cwd=checkout, env=env, capture_output=True, text=True, encoding="utf-8",
        )

    def test_real_make_merge_from_base_refuses_tampered_green_pr_after_revocation(self):
        # 1. Initially approved issue for all 4 control-plane paths: base-extracted CI passes.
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
        comments = [
            make_comment(
                "Scope-Approved: .github/workflows/scope-guard.yml, "
                "Makefile, tools/merge_pr.py, tools/scope_guard.py\n",
                node_id="IC_int_1",
            )
        ]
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
                "required_status_checks": {"strict": True, "contexts": ["check", "pr-title", "scope-guard"]},
                "enforce_admins": {"enabled": True},
            }),
            ("GET", base + "/rules/branches/main"): lambda _d: document([]),
            ("GET", base + "/issues/42"): lambda _d: document(issue),
            ("GET", base + "/issues/42/comments?per_page=100&page=1"): lambda _d: document(comments),
            ("POST", "/graphql"): graphql_node_handler(lambda: (comments,)),
            ("PUT", base + "/pulls/12/merge"): lambda _d: document({"merged": True, "sha": "f" * 40}),
        }

        # Extract tools/scope_guard.py from PR_BASE_SHA in the tampered candidate checkout,
        # matching .github/workflows/scope-guard.yml.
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
        ci_out = io.StringIO()
        ci_code = ci_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: ci_guard.Api(repo, secret, opener=FakeOpener(routes)),
            out=lambda msg: ci_out.write(msg + "\n"),
        )
        self.assertEqual(ci_code, 0, ci_out.getvalue())
        self.assertIn("PASS: scope guard", ci_out.getvalue())

        server = LocalFakeApiServer(routes).start()
        self.addCleanup(server.stop)

        # 2. Revoke the exception (delete owner approval comment) after green CI.
        comments.clear()

        # Re-running the base-extracted CI guard on the tampered candidate refuses.
        ci_out_revoked = io.StringIO()
        ci_code_revoked = ci_guard.main(
            ci_env,
            root=self.candidate_checkout,
            api_class=lambda repo, secret: ci_guard.Api(repo, secret, opener=FakeOpener(routes)),
            out=lambda msg: ci_out_revoked.write(msg + "\n"),
        )
        self.assertEqual(ci_code_revoked, 1, ci_out_revoked.getvalue())
        self.assertIn("has no owner Scope-Approved comment", ci_out_revoked.getvalue())

        # 3. Execute REAL `make merge PR=12 REVIEWED=<head>` in the fixture's base checkout!
        #    No test hooks exist in tools/merge_pr.py; only test-side PYTHONPATH redirects
        #    urllib to the loopback fake GitHub API server on 127.0.0.1.
        res = self._run_real_make_merge(self.base_checkout, server.port)
        self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn(
            "FAIL: Scope-Exception issue #42 has no owner Scope-Approved comment",
            res.stdout + res.stderr,
        )
        seen = [(m, p) for m, p, _raw, _h in server.requests]
        self.assertIn(("GET", base + "/pulls/12"), seen)
        self.assertIn(("GET", base + "/issues/42"), seen)
        self.assertNotIn(("PUT", base + "/pulls/12/merge"), seen)

        # 4. Also verify real `make merge` refuses mixed history (moderator edit then owner edit,
        #    where author == editor == owner) and direct non-owner edit before any merge PUT.
        server.requests.clear()
        comments.append(
            make_comment(
                "Typo fixed.\nScope-Approved: .github/workflows/scope-guard.yml, "
                "Makefile, tools/merge_pr.py, tools/scope_guard.py\n",
                node_id="IC_int_mixed_edit",
                editor=OWNER_USER,
                last_edited_at="2026-12-04T10:10:00Z",
                includes_created_edit=True,
                edits=[
                    make_edit("IE1", editor=OWNER_USER, edited_at="2026-12-04T10:00:00Z"),
                    make_edit("IE2", editor=OTHER_USER, edited_at="2026-12-04T10:05:00Z"),
                    make_edit("IE3", editor=OWNER_USER, edited_at="2026-12-04T10:10:00Z"),
                ],
            )
        )
        res_edit = self._run_real_make_merge(self.base_checkout, server.port)
        self.assertNotEqual(res_edit.returncode, 0, res_edit.stdout + res_edit.stderr)
        self.assertIn("has no owner Scope-Approved comment", res_edit.stdout + res_edit.stderr)
        seen_edit = [(m, p) for m, p, _raw, _h in server.requests]
        self.assertIn(("POST", "/graphql"), seen_edit)
        self.assertNotIn(("PUT", base + "/pulls/12/merge"), seen_edit)

        # 5. Also verify real `make merge` refuses a dirty base checkout before any merge request.
        server.requests.clear()
        stray = self.base_checkout / "stray.txt"
        stray.write_text("dirty\n", encoding="utf-8")
        try:
            res_dirty = self._run_real_make_merge(self.base_checkout, server.port)
        finally:
            stray.unlink()
        self.assertNotEqual(res_dirty.returncode, 0, res_dirty.stdout + res_dirty.stderr)
        self.assertIn("the checkout is not clean", res_dirty.stdout + res_dirty.stderr)
        self.assertNotIn(("PUT", base + "/pulls/12/merge"), [(m, p) for m, p, _raw, _h in server.requests])


if __name__ == "__main__":
    unittest.main()
