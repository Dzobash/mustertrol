"""Merge one reviewed head onto one tested tree, or refuse in one line.

Owner decision: `docs/adr/0059-head-bound-merge-command.md` (GitHub issue #12).
GitHub's merge endpoint binds to a branch name, not to the commit a reviewer
read or the tree a run judged, and "Re-run" reuses the old commit, so a green
`check` says nothing about the candidate that would merge now. This tool
refuses unless a successful `check` run recorded the current base tip, the
reviewed head and the tree the merge produces, and only then merges that exact
head with `sha`.

It does what GitHub does not: it binds the merge to the reviewed commit, to
the recorded tree and to the live title, and it verifies the commit GitHub
returns. Everything else (the squash, the protected branch, the required
checks) stays GitHub's job.

Trust boundary: the workflow run and its log are produced by code in the pull
request, so a matching record proves only that the reviewed workflow printed
those values. The trust anchor is the independent review of the exact REVIEWED
commit, including its workflow and gate code; a forged record in reviewed code
is a review failure, not something this tool can detect. When the pull request
changes workflow or gate files, this tool prints a NOTICE listing them so the
merger confirms the reviewer checked them.

`GH_TOKEN` is supplied by the owner for one run. It is never printed, never
written to a file, never passed as an argument and never placed in a URL.
Only stdlib HTTP is used, and tests replace every call with a fake layer.
"""
import contextlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
import sysconfig
import tempfile
import types
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path
from urllib.parse import quote, urlsplit

import privacy
import scanner
from pr_title_check import branch_subjects, problems as title_problems

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
BASE_BRANCH = "main"
CHECK_WORKFLOW = ".github/workflows/check.yml"
CHECK_WORKFLOW_FILE = CHECK_WORKFLOW.rsplit("/", 1)[-1]
CHECK_JOB = "check"
PER_PAGE = 100
MAX_RUN_PAGES = 10
MAX_JOB_PAGES = 10
ALLOWED_LOG_COMPRESSIONS = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
LINK_NEXT = re.compile(r';\s*rel\s*=\s*(?:"next"|next(?:\s|;|$))', re.IGNORECASE)
GATE_PREFIXES = (".github/", "template/files/tools/")
GATE_FILES = frozenset({"Makefile", "tools/check.py", "tools/dev_check.py",
                        "tools/merge_pr.py", "tools/scope_guard.py"})
SCOPE_GUARD_REL = "tools/scope_guard.py"
# Fallback copy of the guarded path lists (canonical home: tools/scope_guard.py;
# mirrored in AGENTS.md and checked by tests/test_scope_guard.py). Used only
# when the target tip has no tools/scope_guard.py.
# Scope-guard hosted trial marker (ADR 0056); throwaway, never merged.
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
PR_NUMBER = re.compile(r"[1-9][0-9]*")
# The web host of the forge this tool talks to, derived from the endpoint so
# the two can never drift apart. Git refuses a URL carrying credentials.
FORGE = urlsplit(API).hostname.removeprefix("api.")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Tokens are opaque visible ASCII (`!` through `~`). Blocking whitespace,
# CR/LF, NUL, other control bytes and non-ASCII prevents header injection and
# stops the transport from raising an error that quotes the rejected header.
TOKEN = re.compile(r"[!-~]+")
# GitHub honours five bracketed skip families (`[skip ci]`, `[ci skip]`,
# `[no ci]`, `[skip actions]`, `[actions skip]`) plus the unbracketed
# `skip-checks:true` / `skip-checks: true` trailer form. The tool also refuses
# bracketed `[skip checks]` and any `skip[\W_]*checks` key followed by `:` on a
# line (case-insensitive), while keeping prose such as "skip circular imports"
# out of scope.
SKIP_FAMILY = (("skip", "ci"), ("ci", "skip"), ("no", "ci"),
               ("skip", "actions"), ("actions", "skip"), ("skip", "checks"))
SKIP = re.compile("|".join([
    *(r"\[\W*" + r"[\W_]*".join(family) + r"\W*\]" for family in SKIP_FAMILY),
    r"(?<![A-Za-z0-9])skip(?:(?![\r\n])[\W_])*checks[ \t]*:",
]), re.IGNORECASE)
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
# A downloaded run log stamps every line with the UTC time it was written, so
# the record carries an optional stamp; without one it still reads, which is
# what a local run writes.
RECORD = re.compile(r"^(?:\d{4}-\d\d-\d\dT[0-9:.]+Z )?"
                    r"tested-(base|head|tree): ([0-9a-f]{40}|[0-9a-f]{64})$", re.MULTILINE)
MAX_RESPONSE = 32 * 1024 * 1024
MAX_LOG = 128 * 1024 * 1024
MAX_LOG_ENTRIES = 512
MESSAGE_NAME = "commit-message"


class Refused(ValueError):
    """A refusal with one cause and no secret material."""


def inputs(number, reviewed):
    """The two arguments as data: a pull request number and the reviewed commit."""
    number = number.strip() if isinstance(number, str) else ""
    reviewed = reviewed.strip() if isinstance(reviewed, str) else ""
    if not PR_NUMBER.fullmatch(number):
        raise Refused("usage: make merge PR=<number> REVIEWED=<commit>")
    if not COMMIT_ID.fullmatch(reviewed):
        raise Refused("REVIEWED must be the full commit id that was reviewed")
    return int(number), reviewed


def token(environ):
    """The one-run token; a missing, blank or unsendable value refuses first.

    No whitespace is trimmed: leading or trailing spaces, tabs, newlines or
    Unicode whitespace refuse before any request. The refusal never repeats
    the value: a token with a newline makes the transport quote it back in
    its own error, which would print the secret.
    """
    value = environ.get("GH_TOKEN")
    if not isinstance(value, str) or not value or not value.strip():
        raise Refused("GH_TOKEN is missing; the owner supplies it for one run")
    if not TOKEN.fullmatch(value):
        raise Refused("GH_TOKEN is not a token this tool can send; it must"
                      " contain visible ASCII characters only")
    return value


def remote_parts(url, forge=FORGE):
    """(owner, name) from one origin URL, refusing a host, scheme or shape it does not expect."""
    if "://" in url:
        parts = urlsplit(url)
        account = parts.username or "git"
        if parts.scheme not in ("https", "ssh") or parts.password or account != "git":
            raise Refused("origin must be a " + forge + " URL without credentials")
        host, path = parts.hostname or "", parts.path
    elif "@" in url and ":" in url:
        account, _, rest = url.partition(":")
        host = account.partition("@")[2]
        path = rest
        if account.partition("@")[0] != "git":
            raise Refused("origin must be a " + forge + " URL without credentials")
    else:
        raise Refused("origin is not a " + forge + " repository URL")
    if host != forge:
        raise Refused("origin is not a " + forge + " repository URL")
    path = path.strip("/").removesuffix(".git")
    owner, _, name = path.partition("/")
    if not NAME.fullmatch(owner) or not NAME.fullmatch(name):
        raise Refused("origin is not a " + forge + " repository URL")
    return owner, name


def repository(root=ROOT):
    """`owner/name` from the checkout's origin remote, refusing anything else.

    The configured URL is read without Git's `insteadOf` rewriting, so an
    alias cannot make another host look like the forge this tool talks to.
    """
    return "/".join(remote_parts(text(git(root, "config", "--get",
                                          "remote.origin.url")).strip()))


def clean_environment(base=None):
    """Copy an environment without forge tokens or Git trace variables."""
    source = os.environ if base is None else base
    return {k: v for k, v in source.items()
            if k not in STRIPPED_ENV and not k.startswith("GIT_TRACE")}


def _is_stripped_git_env(name):
    return name in STRIPPED_GIT_ENV or name.startswith(STRIPPED_GIT_PREFIXES)


@contextlib.contextmanager
def without_secret_env():
    """Temporarily scrub tokens, trace vars and Git redirections from os.environ.

    Helpers such as `privacy.load_rules`, `scanner.executable` and
    `pr_title_check.branch_subjects` read `os.environ` directly when spawning
    subprocesses, so scrubbing the process environment keeps secrets out of
    every child process and disables Git replacement refs, the default
    `info/grafts` file and object redirections across every Git call.
    """
    saved = {}
    for key in list(os.environ):
        if (key in STRIPPED_ENV or _is_stripped_git_env(key)
                or key.startswith("GIT_TRACE")):
            saved[key] = os.environ.pop(key)
    forced = {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull}
    os.environ.update(forced)
    try:
        yield
    finally:
        for key in forced:
            os.environ.pop(key, None)
        os.environ.update(saved)


def environment():
    """Git's own environment: no tokens, trace vars, redirects, replace refs or prompts."""
    env = {k: v for k, v in clean_environment().items()
           if not _is_stripped_git_env(k)}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    # Stripping GIT_GRAFT_FILE alone lets Git fall back to `info/grafts`;
    # an empty graft source disables grafts for every read.
    env["GIT_GRAFT_FILE"] = os.devnull
    return env


def git(root, *args, stdin=None):
    """One Git read or fetch; its output is data, its diagnostics are withheld."""
    try:
        result = subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                                input=stdin, env=environment(), capture_output=True)
    except OSError:
        raise Refused("git " + args[0] + " could not execute in this checkout;"
                      " nothing was merged") from None
    if result.returncode:
        raise Refused("git " + args[0] + " failed in this checkout; nothing was merged")
    return result.stdout


def text(data):
    """Strict UTF-8; a byte stream that is not valid UTF-8 refuses."""
    try:
        return data.decode("utf-8")
    except UnicodeError:
        raise Refused("Git output is not valid UTF-8; nothing was merged") from None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Surface a redirect instead of following it with the credential attached.

    The token must never reach the storage host a redirect points at, so the
    one hop is taken deliberately and the archive is fetched without it.
    """

    def redirect_request(self, request, file, code, message, headers, url):
        return None


class Api:
    """The GitHub reads and the one write this tool needs, over stdlib HTTP."""

    def __init__(self, repository, secret, *, base=API, opener=None, timeout=30):
        self.repository = repository
        self._secret = secret
        self._base = base
        self._opener = opener or urllib.request.build_opener(NoRedirect)
        self._timeout = timeout

    def _request(self, method, path, payload=None):
        """Return (status, body, headers); a transport failure refuses without its cause."""
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(self._base + path, data=data, method=method)
        for name, value in self.headers().items():
            request.add_header(name, value)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                # One byte past the limit is enough to tell it was exceeded.
                status = response.status
                body = response.read(MAX_RESPONSE + 1)
                headers = getattr(response, "headers", None)
        except urllib.error.HTTPError as error:
            status, headers = error.code, error.headers
            try:
                body = error.read(MAX_RESPONSE + 1)
            except (urllib.error.URLError, http.client.HTTPException, OSError,
                    ValueError, UnicodeError):
                raise Refused(method + " " + path + " returned " + str(status)
                              + " (response body could not be read)") from None
            finally:
                error.close()
        except (urllib.error.URLError, http.client.HTTPException, OSError,
                ValueError, UnicodeError):
            # A header the transport refuses raises ValueError quoting it.
            raise Refused(method + " " + path + " got no response from GitHub") from None
        if len(body) > MAX_RESPONSE:
            raise Refused(method + " " + path + " returned an oversized response")
        return status, body, headers

    def call(self, method, path, payload=None):
        """Return (status, body); a transport failure refuses without its cause."""
        status, body, _headers = self._request(method, path, payload=payload)
        return status, body

    def json_page(self, path):
        status, body, headers = self._request("GET", path)
        if status != 200:
            raise Refused("GET " + path + " returned " + str(status))
        return decode(body, path), headers

    def json(self, path):
        data, _headers = self.json_page(path)
        return data

    def path(self, suffix):
        return "/repos/" + self.repository + suffix

    def headers(self):
        """The headers every forge request carries; never printed or logged."""
        return {"Accept": "application/vnd.github+json",
                "Authorization": "Bearer " + self._secret,
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "mustertrol-merge"}

    def anchors(self, path):
        """The archive a redirect points at, without the credential on the hop."""
        request = urllib.request.Request(self._base + path, method="GET")
        for name, value in self.headers().items():
            request.add_header(name, value)
        target, status, answered = None, None, None
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                answered = response.status
        except urllib.error.HTTPError as error:
            target, status = error.headers.get("Location") if error.headers else None, error.code
            error.close()
        except (urllib.error.URLError, http.client.HTTPException, OSError,
                ValueError, UnicodeError):
            raise Refused("GET " + path + " got no response from GitHub") from None
        if answered is not None:
            raise Refused("GET " + path + " answered " + str(answered)
                          + " instead of redirecting to an archive")
        if status not in (301, 302, 303, 307, 308):
            raise Refused("GET " + path + " returned " + str(status))
        if not isinstance(target, str) or not target.startswith("https://"):
            raise Refused("GET " + path + " did not point at an https archive")
        return target

    def archive(self, url):
        """Fetch one signed archive: no token, no forge headers, size-capped."""
        try:
            request = urllib.request.Request(url, method="GET")
            request.add_header("User-Agent", "mustertrol-merge")
            with self._opener.open(request, timeout=self._timeout) as response:
                body = response.read(MAX_LOG + 1)
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            raise Refused("the run log archive returned " + str(code)) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError,
                ValueError, UnicodeError):
            raise Refused("the run log archive got no response") from None
        if len(body) > MAX_LOG:
            raise Refused("the run log archive is oversized")
        return body

    def logs(self, run):
        """One run's log archive, through GitHub's redirect."""
        return self.archive(self.anchors(self.path("/actions/runs/" + str(run) + "/logs")))


def decode(body, path):
    """One JSON document; a non-JSON body refuses without echoing it."""
    try:
        return json.loads(body)
    except (ValueError, UnicodeError):
        raise Refused(path + " did not return JSON") from None


def field(data, key, what):
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value:
        raise Refused(what + " is missing from the GitHub response")
    return value


def nested(data, keys, what, kind=dict):
    value = data
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, kind) or (kind is str and not value):
        raise Refused(what + " is missing from the GitHub response")
    return value


def pull_request(api, number):
    """The open, non-draft pull request, or a refusal naming why."""
    data = api.json(api.path("/pulls/" + str(number)))
    if not isinstance(data, dict):
        raise Refused("GET pull " + str(number) + " did not return an object")
    if data.get("state") != "open":
        raise Refused("the pull request is not open")
    if data.get("merged") is True:
        raise Refused("the pull request is already merged")
    if data.get("draft") is not False:
        raise Refused("a draft pull request cannot be merged")
    if data.get("mergeable") is False:
        raise Refused("the pull request conflicts with its base")
    return data


def checked_pull(api, number, reviewed):
    """Validate the live PR state, head SHA, head repository, base ref and title."""
    pull = pull_request(api, number)
    head = nested(pull, ("head", "sha"), "the pull request head", str)
    if head != reviewed:
        raise Refused("the pull request head is not the reviewed commit")
    # GitHub can leave `pull_requests` empty on workflow runs for fork PRs, so
    # run evidence cannot be matched reliably (fork refusal accepted in
    # ADR 0059).
    owner = nested(pull, ("head", "repo", "full_name"),
                   "the pull request head repository", str)
    if owner.casefold() != api.repository.casefold():
        raise Refused("the pull request head is in another repository; this tool"
                      " merges a branch of this repository")
    base = nested(pull, ("base", "ref"), "the pull request base branch", str)
    if base != BASE_BRANCH:
        raise Refused("the pull request base branch is not " + BASE_BRANCH)
    title = field(pull, "title", "the live title")
    return head, base, title


def branch_commits(root, base, head):
    """Every reviewed branch commit message, oldest first, from local Git."""
    raw = git(root, "-c", "i18n.logOutputEncoding=utf-8",
              "log", "--reverse", "-z", "--format=%B", base + ".." + head, "--")
    if not raw:
        raise Refused("the pull request has no commits to merge")
    if not raw.endswith(b"\0"):
        raise Refused("unexpected git log output; nothing was merged")
    return text(raw[:-1]).split("\0")


def title_check(root, title, base, head):
    """Reuse CI's exact subject extraction and title rule on the local commits."""
    with without_secret_env():
        try:
            subjects = branch_subjects(root, base, head)
        except ValueError as error:
            raise Refused(str(error)) from None
    found = title_problems(title, subjects)
    if found:
        raise Refused("the live title fails the title check: " + "; ".join(found))


def is_gate_file(path):
    """True for workflow and gate paths whose edits require explicit review focus."""
    return path in GATE_FILES or path.startswith(GATE_PREFIXES)


def changed_files(root, base, candidate):
    """Sorted repository-relative paths changed between base and candidate."""
    raw = git(root, "diff", "--no-renames", "--name-only", "-z", base, candidate, "--")
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise Refused("unexpected git diff output; nothing was merged")
    return sorted(set(text(raw[:-1]).split("\0")))


def changed_gate_files(root, base, candidate):
    """Sorted workflow/gate paths changed between base and GitHub's merge candidate."""
    return [path for path in changed_files(root, base, candidate) if is_gate_file(path)]


def verify_clean_base(root, base, tip):
    """Refuse unless checkout is clean and HEAD equals the freshly fetched base tip."""
    status = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if status:
        raise Refused("the checkout is not clean; run make merge from a clean checkout of "
                      + base)
    git(root, "fetch", "--quiet", "--no-tags", "origin", "refs/heads/" + base)
    fetched = text(git(root, "rev-parse", "--verify", "FETCH_HEAD^{commit}")).strip()
    if fetched != tip:
        raise Refused("the freshly fetched " + base + " tip does not match GitHub's base tip")
    try:
        local_head = text(git(root, "rev-parse", "--verify", "HEAD^{commit}")).strip()
    except Refused:
        raise Refused("checkout HEAD is not at the freshly fetched " + base
                      + " tip; switch to a clean up-to-date checkout of " + base) from None
    if local_head != fetched:
        raise Refused("checkout HEAD is not at the freshly fetched " + base
                      + " tip; switch to a clean up-to-date checkout of " + base)


def _isolated_stdlib_paths(root_path):
    """Exact trusted stdlib sys.path entries (no descendants, site-packages, checkout or cwd)."""
    forbidden = set()
    for base in (root_path, ROOT):
        try:
            forbidden.add(Path(base).resolve())
        except OSError:
            pass
    try:
        forbidden.add(Path.cwd().resolve())
    except OSError:
        pass

    def _is_forbidden(candidate):
        try:
            resolved = Path(candidate).resolve()
        except OSError:
            return True
        return any(resolved == bad or bad in resolved.parents for bad in forbidden)

    exact_dirs = []
    stdlib_parents = set()
    for key in ("stdlib", "platstdlib"):
        raw = sysconfig.get_path(key)
        if raw:
            base_dir = Path(raw)
            exact_dirs.append(base_dir)
            exact_dirs.append(base_dir / "lib-dynload")
            try:
                stdlib_parents.add(base_dir.resolve().parent)
            except OSError:
                pass

    resolved_exact = set()
    for item in exact_dirs:
        try:
            resolved_exact.add(item.resolve())
        except OSError:
            pass

    stdlib_zip_name = (
        "python" + str(sys.version_info.major) + str(sys.version_info.minor) + ".zip"
    )
    isolated = []
    seen = set()

    def _add(entry):
        if not isinstance(entry, str) or not entry or not os.path.isabs(entry):
            return
        if _is_forbidden(entry):
            return
        if entry not in seen:
            seen.add(entry)
            isolated.append(entry)

    for entry in sys.path:
        if not isinstance(entry, str) or not entry or not os.path.isabs(entry):
            continue
        try:
            resolved = Path(entry).resolve()
        except OSError:
            continue
        if resolved in resolved_exact:
            _add(entry)
        elif resolved.name == stdlib_zip_name and resolved.parent in stdlib_parents and resolved.is_file():
            _add(entry)

    for item in exact_dirs:
        if item.is_dir():
            _add(str(item))

    return isolated


def load_base_scope_guard(root, tip):
    """Compile and execute verified base tools/scope_guard.py bytes, or None if absent on tip."""
    raw = git(root, "ls-tree", "-z", tip, "--", SCOPE_GUARD_REL)
    if not raw:
        return None
    if not raw.endswith(b"\0"):
        raise Refused("unexpected git ls-tree output for " + SCOPE_GUARD_REL
                      + "; nothing was merged")
    entries = text(raw[:-1]).split("\0")
    if len(entries) != 1:
        raise Refused("unexpected git ls-tree entries for " + SCOPE_GUARD_REL
                      + "; nothing was merged")
    meta, sep, path = entries[0].partition("\t")
    parts = meta.split()
    if not sep or path != SCOPE_GUARD_REL or len(parts) != 3 or parts[1] != "blob" or parts[0] not in ("100644", "100755"):
        raise Refused("base commit entry for " + SCOPE_GUARD_REL
                      + " is not a regular file; nothing was merged")
    root_path = Path(root)
    tools_dir = root_path / "tools"
    guard_path = root_path / SCOPE_GUARD_REL
    if tools_dir.is_symlink() or guard_path.is_symlink() or not guard_path.is_file():
        raise Refused("checkout " + SCOPE_GUARD_REL + " is not a regular file; nothing was merged")
    expected = git(root, "show", tip + ":" + SCOPE_GUARD_REL)
    try:
        actual = guard_path.read_bytes()
    except OSError:
        raise Refused("could not read " + SCOPE_GUARD_REL + "; nothing was merged") from None
    if actual != expected:
        raise Refused("checkout " + SCOPE_GUARD_REL
                      + " differs from the base commit; nothing was merged")
    module_name = "_mustertrol_base_scope_guard"
    source_label = "<base:" + SCOPE_GUARD_REL + ">"
    module = types.ModuleType(module_name)
    module.__file__ = source_label
    module.__package__ = ""
    module.__spec__ = None
    previous_bytecode = sys.dont_write_bytecode
    previous_path = list(sys.path)
    sys.dont_write_bytecode = True
    sys.path[:] = _isolated_stdlib_paths(root_path)
    try:
        code = compile(expected, source_label, "exec", dont_inherit=True)
        exec(code, module.__dict__)
    except Exception:
        raise Refused("base " + SCOPE_GUARD_REL + " failed to load; nothing was merged") from None
    finally:
        sys.path[:] = previous_path
        sys.dont_write_bytecode = previous_bytecode
    if not callable(getattr(module, "validate_pull_request", None)):
        raise Refused("base " + SCOPE_GUARD_REL
                      + " does not define validate_pull_request; nothing was merged")
    return module


def enforce_scope_guard(guard, api, number, head, paths):
    """Enforce the base scope guard, or fallback refusal if tip has no guard script."""
    if guard is None:
        guarded = sorted({p for p in paths if p in FROZEN_SCANNER_SET or p in CONTROL_PLANE_SET})
        if guarded:
            raise Refused(
                "the target tip has no " + SCOPE_GUARD_REL
                + "; refusing pull request that changes guarded paths: "
                + ", ".join(privacy.shown(p) for p in guarded)
            )
        return "no guarded paths changed (target tip has no " + SCOPE_GUARD_REL + ")"
    summary = guard.validate_pull_request(api, number, head, paths)
    if not isinstance(summary, str) or not summary:
        raise Refused("base " + SCOPE_GUARD_REL + " returned an invalid result")
    return summary


def skip_tokens(message):
    """Every bracketed skip family or unbracketed skip-checks trailer key."""
    found = []
    for match in SKIP.finditer(message):
        spelling = re.sub(r"[\W_]", "", match.group(0)).lower()
        if spelling not in found:
            found.append(spelling)
    return found


def base_tip(api, branch):
    """The commit the target branch points at right now."""
    data = api.json(api.path("/git/ref/heads/" + quote(branch, safe="/")))
    return nested(data, ("object", "sha"), "the base branch tip", str)


def candidate_commit(root, number, base, head):
    """The commit and tree GitHub builds for this pull request, from its merge ref.

    `refs/pull/<n>/merge` is GitHub's own candidate, so no local merge
    algorithm is trusted: the tree is compared with the one a run recorded.
    Refusing a stale or missing candidate refuses a conflicted pull request.
    """
    git(root, "fetch", "--quiet", "--no-tags", "origin",
        "refs/pull/" + str(number) + "/merge")
    candidate = text(git(root, "rev-parse", "--verify", "FETCH_HEAD^{commit}")).strip()
    parents = text(git(root, "log", "--format=%P", "-1", candidate, "--")).split()
    if parents != [base, head]:
        raise Refused("GitHub's merge candidate is not built from the current base and head")
    tree = text(git(root, "rev-parse", "--verify", candidate + "^{tree}")).strip()
    return candidate, tree


def records(payload):
    """Every tested record one run's log holds, as (base, head, tree) triples.

    A gate run also prints the records of the sample repositories it assembles,
    so the caller matches by value instead of trusting the only-looking one.
    """
    found, current = [], {}
    for key, value in RECORD.findall(payload):
        if key == "base":
            current = {"base": value}
        elif "base" in current and key not in current:
            current[key] = value
            if "head" in current and "tree" in current:
                found.append((current["base"], current["head"], current["tree"]))
                current = {"base": current["base"]}
    return found


def log_members(body):
    """Each log archive member decoded as UTF-8, with cumulative size capped."""
    chunks = []
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            infos = [info for info in archive.infolist() if not info.is_dir()]
            if len(infos) > MAX_LOG_ENTRIES:
                raise Refused("the run log holds too many entries")
            for info in infos:
                if info.compress_type not in ALLOWED_LOG_COMPRESSIONS:
                    raise Refused("the run log uses an unsupported compression method")
                if info.file_size > MAX_LOG - total:
                    raise Refused("the run log decompressed size is oversized")
                with archive.open(info) as stream:
                    # Read at most one byte past the remaining budget so a lying
                    # header or zip bomb cannot expand into memory.
                    chunk = stream.read(MAX_LOG - total + 1)
                total += len(chunk)
                if total > MAX_LOG:
                    raise Refused("the run log decompressed size is oversized")
                chunks.append(chunk)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError,
            NotImplementedError, KeyError):
        raise Refused("the run log is not a readable archive") from None
    decoded = []
    for chunk in chunks:
        try:
            decoded.append(chunk.decode("utf-8"))
        except UnicodeError:
            raise Refused("the run log is not valid UTF-8") from None
    return decoded


def log_records(body):
    """Every tested record from one run's log archive, parsed per member."""
    found = []
    for member in log_members(body):
        found.extend(records(member))
    return found


def header_value(headers, name):
    """Case-insensitive lookup of one HTTP response header."""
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


def has_next_page(link_header):
    """True when an HTTP Link header advertises a `rel="next"` page."""
    if not isinstance(link_header, str) or not link_header:
        return False
    return any(LINK_NEXT.search(part) for part in link_header.split(","))


def iter_pages(api, base_path, key, what, max_pages):
    """Yield `(items, truncated)` pages from a paginated GitHub list endpoint."""
    separator = "&" if "?" in base_path else "?"
    for page in range(1, max_pages + 1):
        path = base_path + separator + "per_page=" + str(PER_PAGE) + "&page=" + str(page)
        data, headers = api.json_page(path)
        items = nested(data, (key,), what, list)
        link = header_value(headers, "Link")
        if link is not None:
            more = has_next_page(link)
        else:
            more = len(items) >= PER_PAGE
        yield items, (more and page == max_pages)
        if not more:
            break


def is_check_workflow(path):
    """True for `check.yml` with or without GitHub's `@ref` suffix."""
    if not isinstance(path, str):
        return False
    workflow, separator, ref = path.partition("@")
    return workflow == CHECK_WORKFLOW and (not separator or bool(ref))


def run_has_successful_check_job(api, identifier):
    """True when one of the run's jobs is a successful `check` job."""
    jobs_path = api.path("/actions/runs/" + str(identifier) + "/jobs")
    for jobs, _truncated in iter_pages(api, jobs_path, "jobs",
                                       "the run's jobs", MAX_JOB_PAGES):
        if any(isinstance(job, dict) and job.get("name") == CHECK_JOB
               and job.get("conclusion") == "success" for job in jobs):
            return True
    return False


def tested_run(api, number, head, base, tree):
    """The successful check run that recorded this base, head and tree."""
    runs_path = api.path("/actions/workflows/" + CHECK_WORKFLOW_FILE
                         + "/runs?head_sha=" + head)
    seen_candidates = False
    saw_mismatch = False
    truncated = False
    reason = "no successful check run judged the reviewed head; push and wait"
    failures = []
    for runs, page_truncated in iter_pages(api, runs_path, "workflow_runs",
                                           "the workflow runs", MAX_RUN_PAGES):
        truncated = truncated or page_truncated
        candidates = [run for run in runs
                      if isinstance(run, dict)
                      and is_check_workflow(run.get("path"))
                      and run.get("event") == "pull_request"
                      and run.get("status") == "completed"
                      and run.get("conclusion") == "success"
                      and number in [entry.get("number")
                                     for entry in run.get("pull_requests") or []
                                     if isinstance(entry, dict)]]
        if candidates:
            seen_candidates = True
        for run in candidates:
            identifier = run.get("id")
            if type(identifier) is not int or identifier < 1:
                raise Refused("a workflow run id is missing from the GitHub response")
            try:
                if not run_has_successful_check_job(api, identifier):
                    continue
                matching = [item for item in log_records(api.logs(identifier))
                            if item[1] == head]
            except Refused as error:
                failures.append("run " + str(identifier) + ": " + str(error))
                continue
            if not matching:
                saw_mismatch = True
                reason = ("the checked run recorded no tested tree for the reviewed head;"
                          " a fresh run is needed (Re-run reuses the old commit)")
                continue
            if len(set(matching)) != 1:
                saw_mismatch = True
                reason = "the checked run recorded conflicting tested values"
                continue
            if matching[0] != (base, head, tree):
                saw_mismatch = True
                reason = ("the checked run tested another base or tree;"
                          " a fresh run is needed")
                continue
            return identifier
    suffix = " (stopped after " + str(MAX_RUN_PAGES) + " pages)" if truncated else ""
    if not seen_candidates:
        raise Refused("no successful check run exists for the reviewed head; push and wait"
                      + suffix)
    if failures:
        summary = "; ".join(failures[:5])
        if len(failures) > 5:
            summary += "; +" + str(len(failures) - 5) + " more"
        if saw_mismatch:
            raise Refused(reason + " (failed runs: " + summary + ")" + suffix)
        raise Refused("could not verify any check run (" + summary + ")" + suffix)
    raise Refused(reason + suffix)


def has_classic_required_checks(required):
    """True when classic branch protection requires at least one status check."""
    contexts = required.get("contexts")
    if isinstance(contexts, list) and any(isinstance(c, str) and c.strip() for c in contexts):
        return True
    checks = required.get("checks")
    if isinstance(checks, list) and any(
            isinstance(c, dict) and isinstance(c.get("context"), str) and c["context"].strip()
            for c in checks):
        return True
    return False


def has_ruleset_required_checks(parameters):
    """True when a ruleset required_status_checks rule requires at least one check."""
    checks = parameters.get("required_status_checks")
    return isinstance(checks, list) and any(
        isinstance(c, dict) and isinstance(c.get("context"), str) and c["context"].strip()
        for c in checks)


def strict_protection(api, branch):
    """Strict protection without admin/actor bypass, from classic rules or a ruleset."""
    reason = "the base branch has no strict protection; a tested base can go stale"
    path = api.path("/branches/" + quote(branch, safe="/") + "/protection")
    status, body = api.call("GET", path)
    if status == 200:
        data = decode(body, path)
        required = data.get("required_status_checks") if isinstance(data, dict) else None
        admins = data.get("enforce_admins") if isinstance(data, dict) else None
        if isinstance(required, dict) and required.get("strict") is True:
            if not has_classic_required_checks(required):
                reason = "classic branch protection requires no status checks"
            elif isinstance(admins, dict) and admins.get("enabled") is True:
                return "classic branch protection requires an up-to-date branch and enforces admins"
            else:
                reason = "classic branch protection does not enforce admins"
    elif status not in (403, 404):
        raise Refused("GET " + path + " returned " + str(status))
    path = api.path("/rules/branches/" + quote(branch, safe="/"))
    data = api.json(path)
    if not isinstance(data, list):
        raise Refused(path + " did not return a rule list")
    checked_rulesets = set()
    for rule in data:
        if not isinstance(rule, dict) or rule.get("type") != "required_status_checks":
            continue
        parameters = rule.get("parameters")
        if not (isinstance(parameters, dict)
                and parameters.get("strict_required_status_checks_policy") is True):
            continue
        if not has_ruleset_required_checks(parameters):
            reason = "strict ruleset rule requires no status checks"
            continue
        ruleset_id = rule.get("ruleset_id")
        if type(ruleset_id) is not int or ruleset_id < 1:
            reason = "a strict ruleset rule is missing its ruleset id; cannot verify bypass actors"
            continue
        if ruleset_id in checked_rulesets:
            continue
        checked_rulesets.add(ruleset_id)
        ruleset_path = api.path("/rulesets/" + str(ruleset_id))
        rstatus, rbody = api.call("GET", ruleset_path)
        if rstatus != 200:
            reason = ("could not read ruleset " + str(ruleset_id)
                      + " to verify bypass actors (status " + str(rstatus) + ")")
            continue
        ruleset = decode(rbody, ruleset_path)
        if not isinstance(ruleset, dict):
            reason = "ruleset " + str(ruleset_id) + " did not return an object"
            continue
        if ruleset.get("enforcement") != "active":
            reason = "ruleset " + str(ruleset_id) + " is not active"
            continue
        bypass = ruleset.get("bypass_actors")
        if not isinstance(bypass, list):
            reason = ("ruleset " + str(ruleset_id)
                      + " did not report bypass_actors; cannot confirm no bypass")
            continue
        if bypass:
            reason = "active ruleset " + str(ruleset_id) + " allows bypass actors"
            continue
        current_bypass = ruleset.get("current_user_can_bypass")
        if current_bypass is not None and current_bypass != "never":
            reason = "active ruleset " + str(ruleset_id) + " allows the current user to bypass"
            continue
        return "a ruleset requires an up-to-date branch with no bypass actors"
    raise Refused(reason)


def trailers(root, message):
    """Git's own trailer parse; the message is data on stdin, never an argument."""
    parsed = text(git(root, "interpret-trailers", "--parse", "--no-divider",
                      stdin=message.encode("utf-8")))
    return [line.rstrip("\r") for line in parsed.split("\n") if line.strip(" \t\r")]


def coauthor_key(line):
    """Case- and space-insensitive deduplication key for one Co-Authored-By line."""
    key, separator, value = line.partition(":")
    if not separator or key.strip().lower() != "co-authored-by":
        return None
    return " ".join(value.split()).casefold()


def coauthors(root, message):
    """The distinct Co-Authored-By lines, first spelling wins."""
    wanted, seen = [], set()
    for line in trailers(root, message):
        key = coauthor_key(line)
        if key is None or key in seen:
            continue
        seen.add(key)
        wanted.append(line)
    return wanted


def trailer_entries(lines):
    """Group raw LF-split lines into `(start, end)` slices keeping continuations together."""
    entries = []
    index = 0
    while index < len(lines):
        start = index
        index += 1
        line = lines[start]
        if (line.strip(" \t\r") and line[:1] not in (" ", "\t", "#")
                and ":" in line):
            while (index < len(lines) and lines[index][:1] in (" ", "\t")
                   and lines[index].strip(" \t\r")):
                index += 1
        entries.append((start, index))
    return entries


def entry_matches_trailer(root, raw_lines, expected):
    """True when Git parses `raw_lines` as the exact unfolded trailer `expected`."""
    first = raw_lines[0]
    if not first.strip(" \t\r") or first[:1] in (" ", "\t", "#") or ":" not in first:
        return False
    expected_key = expected.partition(":")[0]
    if first.partition(":")[0].strip(" \t\r").casefold() != expected_key.casefold():
        return False
    return trailers(root, "\n\n" + "\n".join(raw_lines) + "\n") == [expected]


def strip_coauthors(root, message):
    """Remove only parsed Co-Authored-By trailers from their trailer block.

    Splits strictly on LF (`\\n`) and matches each candidate raw line span
    through `git interpret-trailers --parse`, so body prose (including Unicode
    line separators such as U+2028/U+0085), `#` lines inside the trailer block
    and unrelated trailers (including empty trailers) survive byte for byte.
    """
    parsed = trailers(root, message)
    if not any(coauthor_key(line) is not None for line in parsed):
        return message.strip("\r\n")
    lines = message.split("\n")
    entries = trailer_entries(lines)
    remove = set()
    cursor = len(entries) - 1
    matched_any = False
    for trailer in reversed(parsed):
        while cursor >= 0:
            start, end = entries[cursor]
            if matched_any and not lines[start].strip(" \t\r"):
                cursor = -1
                break
            if entry_matches_trailer(root, lines[start:end], trailer):
                break
            cursor -= 1
        if cursor < 0:
            raise Refused("could not locate parsed trailers in commit message;"
                          " nothing was merged")
        matched_any = True
        if coauthor_key(trailer) is not None:
            remove.update(range(*entries[cursor]))
        cursor -= 1
    kept = [line for index, line in enumerate(lines) if index not in remove]
    return "\n".join(kept).strip("\r\n")


def stored_message(subject, body):
    """The exact commit message GitHub stores from `commit_title` and `commit_message`."""
    return subject + ("\n\n" + body if body else "\n")


def compose(root, title, number, messages):
    """The squash subject, body and exact stored message GitHub will write.

    The subject is the title plus ` (#n)`; the body keeps every reviewed
    commit message (with parsed Co-Authored-By trailers removed from their
    original trailer blocks) and ends with one paragraph of distinct
    Co-Authored-By lines. Builds the full stored message once and verifies
    that its trailers round-trip through Git's trailer parser before any write.
    """
    subject = title + " (#" + str(number) + ")"
    bodies, credited, seen = [], [], set()
    for message in messages:
        for line in coauthors(root, message):
            key = coauthor_key(line)
            if key not in seen:
                seen.add(key)
                credited.append(line)
        kept = strip_coauthors(root, message)
        if kept:
            bodies.append(kept)
    if credited:
        bodies.append("\n".join(credited))
    body = "\n\n".join(bodies) + "\n" if bodies else ""
    composed = stored_message(subject, body)
    if coauthors(root, composed) != credited:
        raise Refused("the composed commit message trailers do not round-trip;"
                      " nothing was merged")
    return subject, body, composed, credited


def scan_message(root, message):
    """Tier 1 and tier 2 over the composed message; a missing scanner refuses.

    The gate's own scanner primitives on one padded text file, so a finding
    keeps its line number. A scanner that cannot run, and a personal rules file
    that is missing, unreadable or not owner-only, refuse the merge. A blank
    rules file refuses nothing: it warns and tier 2 passes on no rules, exactly
    as the rest of the gate behaves.
    """
    body = message.encode("utf-8")
    with without_secret_env():
        try:
            personal = privacy.load_rules(privacy.pattern_path(root), root)
        except OSError:
            raise Refused("the message scan could not read the personal rules;"
                          " nothing was merged") from None
        with tempfile.TemporaryDirectory(prefix="merge-message-") as directory:
            target = Path(directory) / "message"
            target.mkdir(mode=0o700)
            descriptor = os.open(target / MESSAGE_NAME,
                                 os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(scanner.padding_line(body) + body)
            for tier, rules in ((1, None), (2, personal)):
                with tempfile.TemporaryDirectory(prefix="merge-config-") as scratch:
                    config = None
                    if rules is not None:
                        # A personal scan must not load an ignore file from either side.
                        scanner.check_personal_ignores(target)
                        scanner.check_personal_ignores(Path(scratch))
                        config = Path(scratch) / "personal.toml"
                        descriptor = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                            stream.write(rules)
                    tool = scanner.executable(root, tier=tier)
                    try:
                        # ADR 0043: run with cwd=target and relative target `.`
                        # so a TMPDIR under a path-filtered directory (such as
                        # node_modules) cannot make Betterleaks skip the file.
                        result = subprocess.run(
                            scanner.command(tool, ".", personal_config=config), cwd=target,
                            env=clean_environment(scanner.environment()), capture_output=True)
                    except OSError:
                        raise Refused("tier " + str(tier)
                                      + " NOT RUN: the scanner could not execute") from None
                scanner.findings(result, target, tier, padded={MESSAGE_NAME})
    print("PASS: tier 1 and tier 2 Betterleaks on the composed message")


def merge_pull_request(api, number, head, subject, body):
    """Merge with `sha`, so GitHub refuses a head that moved under us."""
    path = api.path("/pulls/" + str(number) + "/merge")
    try:
        status, payload = api.call("PUT", path, {"merge_method": "squash", "sha": head,
                                                 "commit_title": subject,
                                                 "commit_message": body})
    except Refused as error:
        raise Refused(str(error) + "; the merge may have landed — check main") from None
    if status >= 500:
        raise Refused("GitHub returned status " + str(status)
                      + " on merge; the merge may have landed — check main")
    if status != 200:
        raise Refused("GitHub refused the merge with status " + str(status))
    try:
        data = decode(payload, path)
    except Refused as error:
        raise Refused(str(error) + "; the merge may have landed — check main") from None
    if not isinstance(data, dict) or data.get("merged") is not True:
        sha = data.get("sha") if isinstance(data, dict) else None
        if isinstance(sha, str) and COMMIT_ID.fullmatch(sha):
            raise Refused("GitHub did not report the merge as done (response named "
                          + sha + "); the merge may have landed — check main")
        raise Refused("GitHub did not report the merge as done;"
                      " the merge may have landed — check main")
    merged = data.get("sha")
    if not isinstance(merged, str) or not COMMIT_ID.fullmatch(merged):
        raise Refused("the merge response did not name a commit id;"
                      " the merge may have landed — check main")
    return merged


def verify(api, root, number, base, base_sha, merged, subject, tree, credited):
    """The commit GitHub returned must land on `base` with the promised content.

    Re-reads the pull request to confirm `merged` is true, `base.ref` is still
    `base` and `merge_commit_sha` equals `merged` (detecting a retarget race
    onto another branch), then verifies the merged commit's single parent
    equals `base_sha` (`tested-base`), plus its subject, tree and parsed
    `Co-Authored-By` trailers. Every failure after GitHub returned success
    names that commit id and says post-merge verification failed after the
    write, never claiming nothing was merged.
    """
    try:
        pull = api.json(api.path("/pulls/" + str(number)))
        if not isinstance(pull, dict):
            raise Refused("GET pull " + str(number) + " did not return an object")
        if pull.get("merged") is not True:
            raise Refused("pull request #" + str(number)
                          + " is not reported as merged for commit " + merged)
        actual_base = nested(pull, ("base", "ref"),
                             "the merged pull request base branch", str)
        if actual_base != base:
            raise Refused("the merged commit " + merged
                          + " landed on base branch " + privacy.shown(actual_base)
                          + ", not " + base)
        if pull.get("merge_commit_sha") != merged:
            raise Refused("pull request #" + str(number)
                          + " merge_commit_sha does not match merged commit " + merged)
        data = api.json(api.path("/commits/" + merged))
        parents = nested(data, ("parents",), "the merged commit parents", list)
        parent_shas = []
        for entry in parents:
            if not isinstance(entry, dict):
                raise Refused("the merged commit " + merged
                              + " has a malformed parent entry in the GitHub response")
            parent_shas.append(field(entry, "sha", "the merged commit parent"))
        if parent_shas != [base_sha]:
            raise Refused("the merged commit " + merged
                          + " does not have the tested base " + base_sha
                          + " as its sole parent")
        message = nested(data, ("commit", "message"), "the merged commit message", str)
        first_line = message.split("\n", 1)[0].rstrip("\r")
        if not message or first_line != subject:
            raise Refused("the merged commit " + merged
                          + " has a subject that differs from the pull request title")
        if nested(data, ("commit", "tree", "sha"), "the merged commit tree", str) != tree:
            raise Refused("the merged commit " + merged
                          + " has a tree that differs from the tested tree")
        if coauthors(root, message) != credited:
            raise Refused("the merged commit " + merged
                          + " has Co-Authored-By lines that differ from the branch")
    except (ValueError, OSError) as error:
        cleaned = (str(error).replace("; nothing was merged", "")
                   if isinstance(error, ValueError)
                   else "local verification helper could not execute")
        if merged in cleaned:
            raise Refused(cleaned + " (post-merge verification failed after the write)") from None
        raise Refused("post-merge verification failed after the write for merged commit "
                      + merged + ": " + cleaned) from None
    return merged


def merge(number, reviewed, *, api, root=ROOT, out=print, scan=scan_message):
    """Refuse unless every binding still holds, then merge that exact head."""
    with without_secret_env():
        return _merge(number, reviewed, api=api, root=root, out=out, scan=scan)


def _merge(number, reviewed, *, api, root, out, scan):
    head, base, title = checked_pull(api, number, reviewed)
    tip = base_tip(api, base)
    out("PASS: the base branch is at " + tip)
    verify_clean_base(root, base, tip)
    out("PASS: checkout is clean and HEAD equals the freshly fetched " + base + " tip")
    candidate, tree = candidate_commit(root, number, tip, head)
    out("PASS: GitHub's merge candidate has the tree " + tree)
    paths = changed_files(root, tip, candidate)
    gate_paths = [path for path in paths if is_gate_file(path)]
    if gate_paths:
        out("NOTICE: this pull request changes workflow or gate files;"
            " confirm the reviewer checked them: "
            + ", ".join(privacy.shown(path) for path in gate_paths))
    guard = load_base_scope_guard(root, tip)
    out("PASS: scope guard (" + enforce_scope_guard(guard, api, number, head, paths) + ")")
    messages = branch_commits(root, tip, head)
    title_check(root, title, tip, head)
    out("PASS: the live title is a Conventional subject of a branch commit")
    tested_run(api, number, head, tip, tree)
    out("PASS: a successful check run recorded this base, head and tree")
    out("PASS: " + strict_protection(api, base))
    subject, body, composed, credited = compose(root, title, number, messages)
    found = skip_tokens(composed)
    if found:
        raise Refused("the message holds a skip token (" + ", ".join(found) + ")")
    scan(root, composed)
    out("PASS: the message holds no skip token and the scan found nothing")
    # GitHub's merge endpoint binds only `sha`, so re-read mutable PR state,
    # base tip, title, branch protection and scope-guard approval live
    # immediately before the PUT.
    _live_head, live_base, live_title = checked_pull(api, number, reviewed)
    if live_base != base:
        raise Refused("the pull request base branch changed before the merge")
    if live_title != title:
        raise Refused("the pull request title changed before the merge")
    title_check(root, live_title, tip, head)
    if base_tip(api, base) != tip:
        raise Refused("the base branch moved before the merge; push and wait")
    strict_protection(api, base)
    enforce_scope_guard(guard, api, number, head, paths)
    merged = merge_pull_request(api, number, head, subject, body)
    verify(api, root, number, base, tip, merged, subject, tree, credited)
    out("PASS: merged " + merged + "; parent, subject, tree and trailers match")
    return merged


def main(argv, *, environ=None, root=ROOT, out=print, api_class=Api, scan=scan_message):
    environ = os.environ if environ is None else environ
    try:
        if len(argv) != 2:
            raise Refused("usage: make merge PR=<number> REVIEWED=<commit>")
        number, reviewed = inputs(*argv)
        secret = token(environ)
        with without_secret_env():
            api = api_class(repository(root), secret)
            merge(number, reviewed, api=api, root=root, out=out, scan=scan)
    except ValueError as error:
        # Refused, and every scanner, privacy and Git helper that refuses.
        print("FAIL: " + str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
