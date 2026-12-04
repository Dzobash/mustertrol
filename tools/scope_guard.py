"""Enforce the two-tier scanner and control-plane scope guard.

GitHub issue #15 (dated note on docs/adr/0056-squash-only-prs-with-title-check.md).
Prose alone failed to stop scanner edits after ADR 0043, so guarded paths are
enforced in two places:

- CI early feedback (.github/workflows/scope-guard.yml) runs this script taken
  from the base branch on pull_request events (read-only permissions).
- `make merge` (tools/merge_pr.py), run from a clean checkout whose HEAD equals
  the freshly fetched target tip, makes the binding decision and re-validates
  live immediately before merging.

This module uses Python stdlib only so CI can extract it from the base commit
and execute it under `python3 -I` without importing anything from the candidate
checkout. All approvals, labels, issue state, pull request state and comments
are read live through the GitHub API, never from an event payload.
"""
import http.client
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request

API = "https://api.github.com"
PER_PAGE = 100
MAX_COMMENT_PAGES = 20
MAX_RESPONSE = 32 * 1024 * 1024

# Exact repository-relative path lists (canonical home; mirrored in AGENTS.md
# and tools/merge_pr.py, enforced by tests/test_scope_guard.py).
# tools/check.py (and its template/example copies) is explicitly not frozen.
FROZEN_SCANNER_PATHS = (
    "examples/integer-total/tools/history_messages.py",
    "examples/integer-total/tools/history_scan.py",
    "examples/integer-total/tools/metadata_documents.py",
    "examples/integer-total/tools/metadata_images.py",
    "examples/integer-total/tools/privacy-patterns.txt",
    "examples/integer-total/tools/privacy.py",
    "examples/integer-total/tools/privacy_init.py",
    "examples/integer-total/tools/privacy_rules.py",
    "examples/integer-total/tools/scanner-pin.json",
    "examples/integer-total/tools/scanner.py",
    "examples/integer-total/tools/strip_metadata.py",
    "template/files/tools/history_messages.py",
    "template/files/tools/history_scan.py",
    "template/files/tools/metadata_documents.py",
    "template/files/tools/metadata_images.py",
    "template/files/tools/privacy-patterns.txt",
    "template/files/tools/privacy.py",
    "template/files/tools/privacy_init.py",
    "template/files/tools/privacy_rules.py",
    "template/files/tools/scanner-pin.json",
    "template/files/tools/scanner.py",
    "template/files/tools/strip_metadata.py",
    "tools/history_messages.py",
    "tools/history_scan.py",
    "tools/metadata_documents.py",
    "tools/metadata_images.py",
    "tools/privacy-patterns.txt",
    "tools/privacy.py",
    "tools/privacy_init.py",
    "tools/privacy_rules.py",
    "tools/scanner-pin.json",
    "tools/scanner.py",
    "tools/strip_metadata.py",
)

CONTROL_PLANE_PATHS = (
    ".github/workflows/scope-guard.yml",
    "Makefile",
    "tools/merge_pr.py",
    "tools/scope_guard.py",
)

FROZEN_SCANNER_SET = frozenset(FROZEN_SCANNER_PATHS)
CONTROL_PLANE_SET = frozenset(CONTROL_PLANE_PATHS)

COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
POSITIVE_INT = re.compile(r"[1-9][0-9]*")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
TOKEN = re.compile(r"[!-~]+")
LINK_NEXT = re.compile(r';\s*rel\s*=\s*(?:"next"|next(?:\s|;|$))', re.IGNORECASE)
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SCOPE_EXCEPTION_LINE = re.compile(r"^Scope-Exception:[ \t]*(.*)$")
SCOPE_APPROVED_LINE = re.compile(r"^Scope-Approved:[ \t]*(.*)$")
PRIVATE_REPORT_APPROVED_LINE = re.compile(
    r"^Scope-Approved:[ \t]+private-report[ \t]+([0-9a-f]{40}|[0-9a-f]{64})[ \t]*$"
)
GLOB_CHARS = frozenset("*?[]{}")
# GitHub retains at most 100 edits per comment and automatically prunes oldest
# intermediate edits past that limit, so >= 100 edits cannot prove full history.
MAX_VERIFIABLE_EDITS = 99
MAX_EDIT_PAGES = 10
COMMENT_PROVENANCE_QUERY = (
    "query($id: ID!, $after: String) {"
    " node(id: $id) {"
    " __typename"
    " ... on IssueComment {"
    " id"
    " body"
    " author { __typename login ... on User { databaseId } }"
    " editor { __typename login ... on User { databaseId } }"
    " lastEditedAt"
    " includesCreatedEdit"
    " userContentEdits(first: 100, after: $after) {"
    " totalCount"
    " pageInfo { hasNextPage endCursor }"
    " nodes {"
    " id"
    " editedAt"
    " deletedAt"
    " deletedBy { __typename login ... on User { databaseId } }"
    " editor { __typename login ... on User { databaseId } }"
    " }"
    " }"
    " }"
    " }"
    "}"
)

STRIPPED_ENV = frozenset({"GH_TOKEN", "GITHUB_TOKEN"})
STRIPPED_GIT_ENV = frozenset({
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_NAMESPACE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_QUARANTINE_PATH",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
})
STRIPPED_GIT_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


class Refused(ValueError):
    """A scope-guard refusal with one cause and no secret material."""


def shown(text):
    """Render one path or label safely without control characters."""
    out = []
    for char in str(text):
        category = unicodedata.category(char)
        if category in ("Cc", "Cf", "Zl", "Zp") or ord(char) < 32 or ord(char) == 127:
            out.append(f"\\u{ord(char):04x}")
        else:
            out.append(char)
    return "".join(out)


def classify_paths(changed_paths):
    """Split changed repository-relative paths into (frozen, control_plane)."""
    frozen = sorted({path for path in changed_paths if path in FROZEN_SCANNER_SET})
    control_plane = sorted({path for path in changed_paths if path in CONTROL_PLANE_SET})
    return frozen, control_plane


def _iter_unquoted_lines(text):
    """Yield LF-split lines outside Markdown fenced code blocks."""
    fence_char = None
    fence_len = 0
    for raw in text.split("\n"):
        line = raw[:-1] if raw.endswith("\r") else raw
        if fence_char is None:
            opened = FENCE_OPEN.match(line)
            if opened:
                marker = opened.group(1)
                # CommonMark: info string for backtick fences cannot contain backticks.
                if marker[0] == "~" or "`" not in line[opened.end():]:
                    fence_char = marker[0]
                    fence_len = len(marker)
                    continue
            yield line
        else:
            stripped = line.lstrip(" ")
            indent = len(line) - len(stripped)
            if indent <= 3 and stripped.startswith(fence_char * fence_len):
                rest = stripped.lstrip(fence_char)
                if not rest.strip(" \t"):
                    fence_char = None
                    fence_len = 0


def parse_scope_exception(body):
    """Extract the single Scope-Exception marker from a pull request body.

    Returns ("issue", int) or ("private-report", None), or raises Refused.
    """
    if body is None:
        body = ""
    if not isinstance(body, str):
        raise Refused("the pull request body is malformed in the GitHub response")
    matches = []
    for line in _iter_unquoted_lines(body):
        found = SCOPE_EXCEPTION_LINE.match(line)
        if found:
            matches.append(found.group(1).strip(" \t"))
    if not matches:
        raise Refused("missing Scope-Exception marker in pull request body")
    if len(matches) > 1:
        raise Refused("pull request body contains multiple Scope-Exception lines")
    value = matches[0]
    if value == "private-report":
        return "private-report", None
    if value.startswith("#") and POSITIVE_INT.fullmatch(value[1:]):
        return "issue", int(value[1:])
    raise Refused(
        "invalid Scope-Exception marker; use 'Scope-Exception: #<n>'"
        " or 'Scope-Exception: private-report'"
    )


def validate_approved_path(raw_path):
    """Validate one exact repository-relative path in Scope-Approved (no globs)."""
    if not raw_path:
        raise Refused("Scope-Approved contains an empty path entry")
    if any(ch in GLOB_CHARS for ch in raw_path):
        raise Refused(
            "Scope-Approved must list exact repository-relative paths, not globs"
        )
    if (raw_path.startswith("/") or raw_path.endswith("/")
            or "\\" in raw_path or "//" in raw_path):
        raise Refused(
            "Scope-Approved must list exact repository-relative paths"
        )
    if any(ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp")
           for ch in raw_path):
        raise Refused(
            "Scope-Approved contains whitespace or control characters in a path"
        )
    parts = raw_path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise Refused(
            "Scope-Approved must list exact repository-relative paths without '.' or '..'"
        )
    return raw_path


def parse_approved_paths(comment_body):
    """Parse all Scope-Approved lines in one owner comment on an issue.

    Returns (saw_marker, set_of_exact_paths). Raises Refused if any
    Scope-Approved line is empty or contains a glob or invalid path.
    """
    if comment_body is None:
        return False, set()
    if not isinstance(comment_body, str):
        raise Refused("a comment body is malformed in the GitHub response")
    saw_marker = False
    approved = set()
    for line in _iter_unquoted_lines(comment_body):
        found = SCOPE_APPROVED_LINE.match(line)
        if not found:
            continue
        saw_marker = True
        rest = found.group(1).strip(" \t")
        if not rest:
            raise Refused("empty Scope-Approved line in owner comment")
        for item in rest.split(","):
            approved.add(validate_approved_path(item.strip(" \t")))
    return saw_marker, approved


def parse_private_report_approvals(comment_body):
    """Return full head SHAs confirmed by Scope-Approved: private-report <sha>."""
    if comment_body is None:
        return set()
    if not isinstance(comment_body, str):
        raise Refused("a comment body is malformed in the GitHub response")
    shas = set()
    for line in _iter_unquoted_lines(comment_body):
        found = PRIVATE_REPORT_APPROVED_LINE.match(line)
        if found:
            shas.add(found.group(1))
    return shas


def is_repository_owner(user, repo_owner):
    """True only when comment author matches the personal repository owner."""
    if not isinstance(user, dict):
        return False
    if user.get("type") != "User":
        return False
    user_id = user.get("id")
    if type(user_id) is not int or user_id != repo_owner["id"]:
        return False
    login = user.get("login")
    if not isinstance(login, str) or login.casefold() != repo_owner["login"].casefold():
        return False
    return True


def is_graphql_owner(actor, repo_owner):
    """True only when a GraphQL Actor matches the personal repository owner."""
    if not isinstance(actor, dict):
        return False
    if actor.get("__typename") != "User":
        return False
    actor_id = actor.get("databaseId")
    if type(actor_id) is not int or actor_id != repo_owner["id"]:
        return False
    login = actor.get("login")
    if not isinstance(login, str) or login.casefold() != repo_owner["login"].casefold():
        return False
    return True


def _fetch_comment_provenance_page(api, node_id, after=None):
    """Fetch one GraphQL IssueComment provenance page, or return None fail-closed."""
    call = getattr(api, "call", None)
    if not callable(call):
        return None
    try:
        status, raw = call(
            "POST",
            "/graphql",
            {"query": COMMENT_PROVENANCE_QUERY, "variables": {"id": node_id, "after": after}},
        )
    except ValueError:
        return None
    if status != 200:
        return None
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError, TypeError):
        return None
    if not isinstance(payload, dict) or payload.get("errors"):
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    node = data.get("node")
    if not isinstance(node, dict):
        return None
    if node.get("__typename") != "IssueComment" or node.get("id") != node_id:
        return None
    return node


def _verified_owner_comment_body(api, comment, repo_owner):
    """Establish live GraphQL edit provenance for one owner comment, or return None.

    Unedited comments (lastEditedAt is None, editor is None, includesCreatedEdit
    is False, userContentEdits empty with totalCount == 0) rely on verified
    owner authorship. Edited comments must include the creation edit
    (includesCreatedEdit is True), have fewer than 100 edits (below GitHub's
    100-edit pruning threshold), paginate completely to match totalCount, have
    no deleted/redacted revisions, and have the repository owner as editor on
    every UserContentEdit entry as well as the top-level editor. Any missing,
    truncated, pruned, redacted, non-owner or ambiguous provenance fails closed
    so the comment does not count.
    """
    node_id = comment.get("node_id")
    if not isinstance(node_id, str) or not node_id.strip():
        return None

    after = None
    seen_cursors = set()
    seen_edit_ids = set()
    snapshot = None

    for _page in range(MAX_EDIT_PAGES):
        node = _fetch_comment_provenance_page(api, node_id, after=after)
        if node is None:
            return None
        body = node.get("body")
        if not isinstance(body, str):
            return None
        if not is_graphql_owner(node.get("author"), repo_owner):
            return None
        for required_key in ("lastEditedAt", "editor", "includesCreatedEdit", "userContentEdits"):
            if required_key not in node:
                return None
        last_edited_at = node["lastEditedAt"]
        editor = node["editor"]
        includes_created = node["includesCreatedEdit"]
        if type(includes_created) is not bool:
            return None
        edits_conn = node["userContentEdits"]
        if not isinstance(edits_conn, dict):
            return None
        total_count = edits_conn.get("totalCount")
        if type(total_count) is not int or total_count < 0:
            return None
        page_info = edits_conn.get("pageInfo")
        if not isinstance(page_info, dict):
            return None
        has_next_page = page_info.get("hasNextPage")
        end_cursor = page_info.get("endCursor")
        if type(has_next_page) is not bool:
            return None
        if end_cursor is not None and not isinstance(end_cursor, str):
            return None
        nodes = edits_conn.get("nodes")
        if not isinstance(nodes, list):
            return None

        current_snapshot = (body, last_edited_at, editor, includes_created, total_count)
        if snapshot is None:
            snapshot = current_snapshot
        elif current_snapshot != snapshot:
            return None

        if last_edited_at is None:
            if (editor is not None or includes_created is not False
                    or total_count != 0 or nodes or has_next_page):
                return None
            return body

        if not isinstance(last_edited_at, str) or not last_edited_at.strip():
            return None
        if not is_graphql_owner(editor, repo_owner):
            return None
        if includes_created is not True:
            return None
        if total_count < 1 or total_count > MAX_VERIFIABLE_EDITS:
            return None

        for edit in nodes:
            if not isinstance(edit, dict):
                return None
            edit_id = edit.get("id")
            if not isinstance(edit_id, str) or not edit_id or edit_id in seen_edit_ids:
                return None
            edited_at = edit.get("editedAt")
            if not isinstance(edited_at, str) or not edited_at.strip():
                return None
            if "deletedAt" not in edit or edit["deletedAt"] is not None:
                return None
            if "deletedBy" not in edit or edit["deletedBy"] is not None:
                return None
            if not is_graphql_owner(edit.get("editor"), repo_owner):
                return None
            seen_edit_ids.add(edit_id)

        if len(seen_edit_ids) > total_count:
            return None
        if not has_next_page:
            if len(seen_edit_ids) != total_count:
                return None
            return body
        if not isinstance(end_cursor, str) or not end_cursor or end_cursor in seen_cursors:
            return None
        seen_cursors.add(end_cursor)
        after = end_cursor

    return None


def _decode_json(body, path):
    try:
        return json.loads(body)
    except (ValueError, UnicodeError):
        raise Refused(path + " did not return JSON") from None


def _nested(data, keys, what, kind=dict):
    value = data
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, kind) or (kind is str and not value):
        raise Refused(what + " is missing from the GitHub response")
    return value


def _header_value(headers, name):
    if headers is None:
        return None
    value = headers.get(name)
    if value is not None:
        return value
    lower = name.lower()
    if hasattr(headers, "items"):
        for key, item in headers.items():
            if isinstance(key, str) and key.lower() == lower:
                return item
    return None


def _has_next_page(link_header):
    if not isinstance(link_header, str) or not link_header:
        return False
    return any(LINK_NEXT.search(part) for part in link_header.split(","))


def _list_comments(api, issue_or_pr_number):
    """Fetch every comment on an issue or pull request, failing closed on cap."""
    base_path = api.path("/issues/" + str(issue_or_pr_number) + "/comments")
    comments = []
    for page in range(1, MAX_COMMENT_PAGES + 1):
        path = base_path + "?per_page=" + str(PER_PAGE) + "&page=" + str(page)
        data, headers = api.json_page(path)
        if not isinstance(data, list):
            raise Refused(path + " did not return a comment list")
        for item in data:
            if not isinstance(item, dict):
                raise Refused(path + " returned a malformed comment entry")
            comments.append(item)
        link = _header_value(headers, "Link")
        if link is not None:
            more = _has_next_page(link)
        else:
            more = len(data) >= PER_PAGE
        if not more:
            return comments
        if page == MAX_COMMENT_PAGES:
            raise Refused(
                "comments on #" + str(issue_or_pr_number)
                + " exceed the pagination limit (" + str(MAX_COMMENT_PAGES)
                + " pages); refusing fail-closed"
            )
    return comments


def repository_owner(api):
    """Read the live repository owner identity and require a personal User."""
    data = api.json(api.path(""))
    if not isinstance(data, dict):
        raise Refused("repository metadata did not return an object")
    owner = data.get("owner")
    if not isinstance(owner, dict):
        raise Refused("repository owner is missing from the GitHub response")
    if owner.get("type") != "User":
        raise Refused(
            "repository owner is not a personal User account;"
            " organization repositories require a maintainer list"
        )
    owner_id = owner.get("id")
    login = owner.get("login")
    if type(owner_id) is not int or owner_id < 1 or not isinstance(login, str) or not login:
        raise Refused("repository owner identity is incomplete in the GitHub response")
    return {"id": owner_id, "login": login, "type": "User"}


def _issue_labels(issue, issue_number):
    labels = issue.get("labels")
    if not isinstance(labels, list):
        raise Refused("labels on issue #" + str(issue_number) + " are missing from the GitHub response")
    names = set()
    for entry in labels:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or not entry["name"]:
            raise Refused("issue #" + str(issue_number) + " carries a malformed label entry")
        names.add(entry["name"].casefold())
    return names


def validate_pull_request(api, number, head_sha, changed_paths, *, verify_head_when_clean=False):
    """Validate guarded-path changes for pull request `number` live via `api`.

    Returns a short summary string on pass, or raises Refused.
    """
    frozen, control_plane = classify_paths(changed_paths)
    guarded = frozen + control_plane
    if not guarded:
        if verify_head_when_clean:
            pull = api.json(api.path("/pulls/" + str(number)))
            if not isinstance(pull, dict):
                raise Refused("GET pull " + str(number) + " did not return an object")
            live_head = _nested(pull, ("head", "sha"), "the pull request head", str)
            if head_sha is not None and live_head != head_sha:
                raise Refused("the pull request head moved; re-run on the current head")
        return "no guarded paths changed"

    pull = api.json(api.path("/pulls/" + str(number)))
    if not isinstance(pull, dict):
        raise Refused("GET pull " + str(number) + " did not return an object")
    live_head = _nested(pull, ("head", "sha"), "the pull request head", str)
    if not COMMIT_ID.fullmatch(live_head):
        raise Refused("the pull request head commit id is invalid in the GitHub response")
    if head_sha is not None and live_head != head_sha:
        raise Refused("the pull request head moved; re-run on the current head")

    kind, issue_number = parse_scope_exception(pull.get("body"))
    owner = repository_owner(api)

    if kind == "private-report":
        comments = _list_comments(api, number)
        confirmed = set()
        unverified = 0
        for comment in comments:
            if not is_repository_owner(comment.get("user"), owner):
                continue
            verified_body = _verified_owner_comment_body(api, comment, owner)
            if verified_body is None:
                unverified += 1
                continue
            confirmed.update(parse_private_report_approvals(verified_body))
        if live_head not in confirmed:
            detail = (
                " (ignored " + str(unverified)
                + " candidate owner comment(s) without verified owner edit provenance)"
                if unverified else ""
            )
            raise Refused(
                "Scope-Exception: private-report requires an owner comment on pull request #"
                + str(number) + " with 'Scope-Approved: private-report " + live_head + "'"
                + detail
            )
        return "private-report confirmed by owner for head " + live_head

    issue = api.json(api.path("/issues/" + str(issue_number)))
    if not isinstance(issue, dict):
        raise Refused("GET issue " + str(issue_number) + " did not return an object")
    if "pull_request" in issue:
        raise Refused("Scope-Exception: #" + str(issue_number) + " names a pull request, not an issue")
    if issue.get("state") != "open":
        raise Refused("Scope-Exception issue #" + str(issue_number) + " is not open")

    labels = _issue_labels(issue, issue_number)
    if "backlog" in labels:
        raise Refused("Scope-Exception issue #" + str(issue_number) + " carries the backlog label")
    if frozen and "bug" not in labels:
        raise Refused(
            "frozen scanner paths require Scope-Exception issue #" + str(issue_number)
            + " to carry the bug label: " + ", ".join(shown(p) for p in frozen)
        )

    comments = _list_comments(api, issue_number)
    saw_approval = False
    approved = set()
    unverified = 0
    for comment in comments:
        if not is_repository_owner(comment.get("user"), owner):
            continue
        verified_body = _verified_owner_comment_body(api, comment, owner)
        if verified_body is None:
            unverified += 1
            continue
        comment_saw, comment_paths = parse_approved_paths(verified_body)
        if comment_saw:
            saw_approval = True
            approved.update(comment_paths)

    detail = (
        " (ignored " + str(unverified)
        + " candidate owner comment(s) without verified owner edit provenance)"
        if unverified else ""
    )
    if not saw_approval:
        raise Refused(
            "Scope-Exception issue #" + str(issue_number)
            + " has no owner Scope-Approved comment" + detail
        )
    missing = [path for path in guarded if path not in approved]
    if missing:
        raise Refused(
            "owner Scope-Approved comments on issue #" + str(issue_number)
            + " do not cover all changed guarded paths: "
            + ", ".join(shown(p) for p in missing) + detail
        )
    return (
        "issue #" + str(issue_number) + " approved by owner for "
        + str(len(guarded)) + " guarded path(s)"
    )


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects with the authorization header attached."""

    def redirect_request(self, request, file, code, message, headers, url):
        return None


class Api:
    """Read-only GitHub API client over stdlib HTTP; never leaks the token."""

    def __init__(self, repository, secret, *, base=API, opener=None, timeout=30):
        self.repository = repository
        self._secret = secret
        self._base = base
        self._opener = opener or urllib.request.build_opener(NoRedirect)
        self._timeout = timeout

    def headers(self):
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + self._secret,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "mustertrol-scope-guard",
        }

    def path(self, suffix):
        return "/repos/" + self.repository + suffix

    def _request(self, method, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(self._base + path, data=data, method=method)
        for name, value in self.headers().items():
            request.add_header(name, value)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                status = response.status
                body = response.read(MAX_RESPONSE + 1)
                headers = getattr(response, "headers", None)
        except urllib.error.HTTPError as error:
            status, headers = error.code, error.headers
            try:
                body = error.read(MAX_RESPONSE + 1)
            except (urllib.error.URLError, http.client.HTTPException, OSError,
                    ValueError, UnicodeError):
                raise Refused(
                    method + " " + path + " returned " + str(status)
                    + " (response body could not be read)"
                ) from None
            finally:
                error.close()
        except (urllib.error.URLError, http.client.HTTPException, OSError,
                ValueError, UnicodeError):
            raise Refused(method + " " + path + " got no response from GitHub") from None
        if len(body) > MAX_RESPONSE:
            raise Refused(method + " " + path + " returned an oversized response")
        return status, body, headers

    def call(self, method, path, payload=None):
        status, body, _headers = self._request(method, path, payload=payload)
        return status, body

    def json_page(self, path):
        status, body, headers = self._request("GET", path)
        if status != 200:
            raise Refused("GET " + path + " returned " + str(status))
        return _decode_json(body, path), headers

    def json(self, path):
        data, _headers = self.json_page(path)
        return data


def _is_stripped_git_env(name):
    return name in STRIPPED_GIT_ENV or name.startswith(STRIPPED_GIT_PREFIXES)


def git_environment(base=None):
    """Git environment stripped of tokens, trace vars, redirects and replace refs."""
    source = os.environ if base is None else base
    env = {
        k: v for k, v in source.items()
        if k not in STRIPPED_ENV and not k.startswith("GIT_TRACE")
        and not _is_stripped_git_env(k)
    }
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_GRAFT_FILE"] = os.devnull
    return env


def git(root, *args):
    """Run one read-only Git command with stripped environment and withheld stderr."""
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", *args],
            cwd=root, env=git_environment(), capture_output=True,
        )
    except OSError:
        raise Refused("git " + args[0] + " could not execute") from None
    if result.returncode:
        raise Refused("git " + args[0] + " failed")
    return result.stdout


def _decode_utf8(data):
    try:
        return data.decode("utf-8")
    except UnicodeError:
        raise Refused("Git output is not valid UTF-8") from None


def changed_files(root, base_sha, target_ref="HEAD"):
    """Exact repository-relative paths changed between base_sha and target_ref."""
    raw = git(root, "diff", "--no-renames", "--name-only", "-z", base_sha, target_ref, "--")
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise Refused("unexpected git diff output")
    return sorted(set(_decode_utf8(raw[:-1]).split("\0")))


def verify_candidate_parents(root, base_sha, head_sha):
    """Confirm HEAD is GitHub's merge candidate of exactly [base_sha, head_sha]."""
    parents = _decode_utf8(git(root, "log", "--format=%P", "-1", "HEAD", "--")).split()
    if parents != [base_sha, head_sha]:
        raise Refused("HEAD is not the merge candidate of PR_BASE_SHA and PR_HEAD_SHA")


def token_from_env(environ):
    """Read GH_TOKEN or GITHUB_TOKEN; refuse missing or unsendable values without echoing."""
    raw = environ.get("GH_TOKEN")
    name = "GH_TOKEN"
    if raw is None or raw == "":
        raw = environ.get("GITHUB_TOKEN")
        name = "GITHUB_TOKEN"
    if not isinstance(raw, str) or not raw or not raw.strip():
        raise Refused("GITHUB_TOKEN (or GH_TOKEN) is missing")
    if not TOKEN.fullmatch(raw):
        raise Refused(name + " must contain visible ASCII characters only")
    return raw


def checked_environment(environ):
    """Validate CI environment inputs as plain data before any Git or API call."""
    repo = environ.get("GITHUB_REPOSITORY", "")
    owner, sep, repo_name = repo.partition("/")
    if not sep or "/" in repo_name or not NAME.fullmatch(owner) or not NAME.fullmatch(repo_name):
        raise Refused("GITHUB_REPOSITORY must be a valid owner/name")
    pr_raw = environ.get("PR_NUMBER", "")
    if not isinstance(pr_raw, str) or not POSITIVE_INT.fullmatch(pr_raw):
        raise Refused("PR_NUMBER must be a positive pull request number")
    base_sha = environ.get("PR_BASE_SHA", "")
    if not isinstance(base_sha, str) or not COMMIT_ID.fullmatch(base_sha):
        raise Refused("PR_BASE_SHA is not a valid commit id")
    head_sha = environ.get("PR_HEAD_SHA", "")
    if not isinstance(head_sha, str) or not COMMIT_ID.fullmatch(head_sha):
        raise Refused("PR_HEAD_SHA is not a valid commit id")
    secret = token_from_env(environ)
    return repo, int(pr_raw), base_sha, head_sha, secret


def main(environ=None, *, root=None, api_class=Api, out=print):
    env = os.environ if environ is None else environ
    checkout = os.getcwd() if root is None else root
    try:
        repo, number, base_sha, head_sha, secret = checked_environment(env)
        verify_candidate_parents(checkout, base_sha, head_sha)
        paths = changed_files(checkout, base_sha, "HEAD")
        api = api_class(repo, secret)
        summary = validate_pull_request(
            api, number, head_sha, paths, verify_head_when_clean=True
        )
    except ValueError as error:
        out("FAIL: " + str(error))
        return 1
    out("PASS: scope guard (" + summary + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
