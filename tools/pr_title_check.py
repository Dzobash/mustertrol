"""CI-only pull request gate: the title must be one branch commit's subject.

GitHub reports the event fields only to CI, so this check has no local mode
and is not part of the make check gate (CORE-001); the workflow in
.github/workflows/pr-title.yml passes the title, the head and the base through
the environment, so the title never reaches a shell.
"""
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from commitlint import RULE

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_ENV = ("PR_TITLE", "PR_HEAD_SHA", "PR_BASE_SHA")
COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def has_forbidden_control(text):
    """True for any C0/C1 control, DEL or Unicode line/paragraph separator."""
    return any(unicodedata.category(char) in ("Cc", "Zl", "Zp") for char in text)


def branch_subjects(root, base, head):
    """Subjects of the commits on the branch, newest first; fail closed."""
    result = subprocess.run(
        ["git", "-c", "i18n.logOutputEncoding=utf-8", "log", "-z", "--format=%s",
         base + ".." + head],
        cwd=root, capture_output=True)
    if result.returncode:
        raise ValueError("cannot read the branch commits: the base or head is unknown")
    raw = result.stdout
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise ValueError("unexpected git log output: missing NUL terminator")
    try:
        return raw[:-1].decode("utf-8").split("\0")
    except UnicodeDecodeError as error:
        raise ValueError("a branch commit subject is not valid UTF-8") from error


def problems(title, subjects):
    """Every reason the title fails, so one run reports all findings."""
    found = []
    if has_forbidden_control(title):
        found.append("the title contains control or line-separator characters")
    if not RULE.fullmatch(title):
        found.append("the title is not a Conventional Commit subject (type: purpose)")
    if title not in subjects:
        found.append("the title equals no subject of a commit on the branch")
    return found


def checked_environment(environ):
    """The event fields the check needs; every value is validated data."""
    missing = [name for name in REQUIRED_ENV if not environ.get(name)]
    if missing:
        raise ValueError("missing environment: " + ", ".join(missing))
    for name in ("PR_HEAD_SHA", "PR_BASE_SHA"):
        if not COMMIT_ID.fullmatch(environ[name]):
            raise ValueError(name + " is not a commit id")
    return environ["PR_TITLE"], environ["PR_BASE_SHA"], environ["PR_HEAD_SHA"]


def main(environ=None, root=ROOT):
    try:
        title, base, head = checked_environment(os.environ if environ is None
                                                else environ)
        found = problems(title, branch_subjects(root, base, head))
    except (ValueError, OSError) as error:
        print("FAIL: the title check could not run: " + str(error))
        return 1
    if found:
        print("FAIL: the pull request title does not merge as one Conventional subject")
        for item in found:
            print("- " + item)
        return 1
    print("PASS: the title is a Conventional subject of one commit on the branch")
    return 0


if __name__ == "__main__":
    sys.exit(main())
