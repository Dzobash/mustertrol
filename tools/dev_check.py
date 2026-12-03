"""Root-only development gate: the shared stages plus template-source checks.

The shipped `tools/check.py` is the consumer gate and holds no development
path, so a generated repository cannot select these stages by creating a file
at `template/manifest.json`. This entry point never reaches the template; the
root Makefile runs it for the template source checkout only.

When `HISTORY_REAL_SCANNER` is unset or empty, the gate defaults to the
repository-local `.tools/betterleaks/betterleaks` binary if it is a regular
executable file without symlinks under `.tools/`. An explicit non-empty
`HISTORY_REAL_SCANNER` override must be an absolute path without `..` segments,
NUL bytes, or trailing `/` or `/.` suffixes naming an existing, non-symlink
regular executable file (out-of-tree paths are allowed so user-managed installs
work; symlinks at the named path are refused) and is refused with a clear error
otherwise. `HISTORY_REAL_SCANNER` supplies the unit-test real-scanner probes
only; other gate stages still need a discoverable scanner. For
`tools/template_samples.py`, the gate exposes ONLY the validated
repository-local `betterleaks` binary via an isolated temporary directory on
`PATH` so nothing else in `.tools/betterleaks/` can shadow system commands.
Any skipped unit test prints `NOT RUN: <n> skipped tests (<reasons>)` (plus an
actionable `make scanner` hint when the local scanner is missing), never prints
the final gate `PASS:` (earlier stages still print their own passes), and exits
non-zero locally, in hooks and in CI. Running the full development gate
requires Git 2.45 or later (for `published_blobs` exemption tests), full Git
history and the pinned Betterleaks binary.
"""
import contextlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parents[1]
LOCAL_SCANNER_REL = Path(".tools/betterleaks/betterleaks")
REAL_SCANNER_SKIP_REASON = "real scanner probe is opt-in"

# Superset of Git repository-local, routing and hook-plumbing variables.
# Combined at runtime with `git rev-parse --local-env-vars` so newly added
# Git variables are cleared too.
GIT_LOCAL_FALLBACK = frozenset({
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_AUTHOR_DATE",
    "GIT_AUTHOR_EMAIL",
    "GIT_AUTHOR_NAME",
    "GIT_COMMON_DIR",
    "GIT_COMMITTER_DATE",
    "GIT_COMMITTER_EMAIL",
    "GIT_COMMITTER_NAME",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_EDITOR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_NAMESPACE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PAGER",
    "GIT_PREFIX",
    "GIT_QUARANTINE_PATH",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_SUPER_PREFIX",
    "GIT_WORK_TREE",
})


def git_local_env_vars():
    """Git's full repository-local variable set plus routing and hook overrides."""
    names = set(GIT_LOCAL_FALLBACK)
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--local-env-vars"],
            capture_output=True, text=True, encoding="utf-8",
            env={"PATH": os.environ.get("PATH", "")},
        )
    except OSError:
        return frozenset(names)
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            name = line.strip()
            if name:
                names.add(name)
    return frozenset(names)


def scrub_git_env(environ=None, *, keep_index=False, isolate_config=False):
    """Return an environment with Git repository-routing and hook vars cleared.

    When keep_index=True, GIT_INDEX_FILE is preserved so the repository's own
    staged metadata check can inspect Git's temporary candidate index (for
    example during `git commit --only`). Fixture launches always drop it and
    isolate global/system Git configuration.
    """
    source = os.environ if environ is None else environ
    drop = git_local_env_vars()
    if keep_index:
        drop = drop - {"GIT_INDEX_FILE"}
    cleaned = {}
    for key, value in source.items():
        if key in drop:
            continue
        if key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")):
            continue
        if isolate_config and key in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
            continue
        cleaned[key] = value
    if isolate_config:
        cleaned["GIT_CONFIG_GLOBAL"] = os.devnull
        cleaned["GIT_CONFIG_NOSYSTEM"] = "1"
    return cleaned


def fixture_env(environ=None):
    """Environment for launching template samples and test fixtures."""
    return scrub_git_env(environ, keep_index=False, isolate_config=True)


@contextlib.contextmanager
def _stage_environment():
    """Clear repository-routing vars for in-process stages while keeping GIT_INDEX_FILE."""
    saved = dict(os.environ)
    cleaned = scrub_git_env(saved, keep_index=True, isolate_config=False)
    os.environ.clear()
    os.environ.update(cleaned)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


_UNITTEST_RUNNER = """
import json
import sys
import unittest

start_dir, pattern, summary_path = sys.argv[1:4]
suite = unittest.TestLoader().discover(start_dir=start_dir, pattern=pattern)
result = unittest.TextTestRunner(verbosity=2).run(suite)
payload = {
    "tests_run": result.testsRun,
    "was_successful": result.wasSuccessful(),
    "skipped": [[str(test), str(reason)] for test, reason in result.skipped],
}
with open(summary_path, "w", encoding="utf-8") as handle:
    json.dump(payload, handle)
sys.exit(0 if result.wasSuccessful() else 1)
"""


class NotRunError(ValueError):
    """Gate refused to pass because required checks or tests did not execute."""


def is_template_source(root):
    """Only the template source keeps the fixed tree; a copy never receives it."""
    return (root / "template/manifest.json").is_file()


def run_tests(args=None, *, root=ROOT, environ=None):
    """Run the unittest suite in a Git-isolated fixture environment."""
    targets = list(args) if args else ["discover", "-s", "tests", "-v"]
    run_env = fixture_env(environ)
    configured = run_env.get("HISTORY_REAL_SCANNER")
    if configured:
        validate_real_scanner_override(configured)
    subprocess.run(
        [sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
         "-m", "unittest", *targets],
        cwd=root, env=run_env, check=True,
    )


def _is_regular_executable(path):
    """Return True if path is a non-symlink regular executable file."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and os.access(path, os.X_OK)


def local_scanner(root=ROOT):
    """Return the executable repository-local Betterleaks path, or None."""
    base = Path(root).resolve()
    local = base / LOCAL_SCANNER_REL
    if (not any(p.is_symlink() for p in (local, local.parent, local.parent.parent))
            and _is_regular_executable(local)):
        return local
    return None


def validate_real_scanner_override(value):
    """Validate an explicit HISTORY_REAL_SCANNER override path.

    Contract: an explicit non-empty HISTORY_REAL_SCANNER must be an absolute
    path without '..' segments, NUL bytes, or trailing '/' or '/.' suffixes,
    naming an existing, non-symlink regular executable file. Validation checks
    the original string directly (without Path normalization) and returns that
    exact string. Out-of-tree paths are allowed so user-managed installs work;
    symlinks at the named path itself are refused (pass the target regular
    executable file instead). Ancestor directories outside the repository are
    not restricted so standard OS directory links still work.
    """
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError("HISTORY_REAL_SCANNER must be a valid absolute path")
    if not os.path.isabs(value) or ".." in value.split("/"):
        raise ValueError(
            "HISTORY_REAL_SCANNER must be an absolute path without '..' segments"
        )
    if value.endswith(("/", "/.")):
        raise ValueError(
            "HISTORY_REAL_SCANNER must name a regular executable file without a trailing '/' or '/.'"
        )
    try:
        st = os.lstat(value)
    except OSError:
        raise ValueError(
            "HISTORY_REAL_SCANNER must name an existing regular executable file"
        ) from None
    if stat.S_ISLNK(st.st_mode):
        raise ValueError(
            "HISTORY_REAL_SCANNER must not be a symlink; pass the target regular executable file"
        )
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("HISTORY_REAL_SCANNER must be a regular executable file")
    if not os.access(value, os.X_OK):
        raise ValueError("HISTORY_REAL_SCANNER must be executable")
    return value


def resolve_real_scanner(root, env):
    """Return validated HISTORY_REAL_SCANNER if set, else the local scanner."""
    configured = env.get("HISTORY_REAL_SCANNER")
    if configured:
        return validate_real_scanner_override(configured)
    local = local_scanner(root)
    return str(local) if local is not None else None


@contextlib.contextmanager
def sample_environment(root=ROOT, env=None):
    """Expose only the validated repository-local scanner on PATH for samples."""
    run_env = dict(os.environ if env is None else env)
    local = local_scanner(root)
    if local is None:
        yield run_env
        return
    with tempfile.TemporaryDirectory(prefix="dev-check-scanner-") as bin_dir:
        (Path(bin_dir) / "betterleaks").symlink_to(local)
        existing = run_env.get("PATH", "")
        run_env["PATH"] = bin_dir + (os.pathsep + existing if existing else "")
        yield run_env


def format_skips(skipped):
    """Format skipped unittest entries as an honest NOT RUN summary line."""
    if not skipped:
        return None
    reasons = sorted({" ".join(str(reason).split()) or "no reason given"
                      for _, reason in skipped})
    return f"NOT RUN: {len(skipped)} skipped tests ({'; '.join(reasons)})"


def format_skip_report(skipped, *, scanner_missing=False):
    """Format skip summary plus actionable guidance when the local scanner is missing."""
    skip_line = format_skips(skipped)
    if skip_line is None:
        return None
    reasons = {" ".join(str(reason).split()) for _, reason in skipped}
    if scanner_missing and REAL_SCANNER_SKIP_REASON in reasons:
        return (
            f"{skip_line}\n"
            "NOT RUN: repository-local scanner .tools/betterleaks/betterleaks is missing "
            "or not executable; run `make scanner` (or set HISTORY_REAL_SCANNER) to run "
            "real-scanner probes"
        )
    return skip_line


def run_unit_suite(root=ROOT, start_dir="tests", pattern="test*.py", environ=None):
    """Run the suite in a Git-isolated fixture env and refuse skipped tests."""
    run_env = fixture_env(environ)
    real_scanner = resolve_real_scanner(root, run_env)
    if real_scanner is not None:
        run_env["HISTORY_REAL_SCANNER"] = real_scanner
    scanner_missing = real_scanner is None
    with tempfile.TemporaryDirectory(prefix="dev-check-tests-") as scratch:
        summary_path = Path(scratch) / "summary.json"
        cmd = [
            sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
            "-c", _UNITTEST_RUNNER, str(start_dir), str(pattern), str(summary_path),
        ]
        proc = subprocess.run(cmd, cwd=root, env=run_env)
        if not summary_path.is_file():
            if proc.returncode:
                raise subprocess.CalledProcessError(proc.returncode, cmd)
            raise NotRunError("NOT RUN: unit test runner produced no summary")
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise NotRunError("NOT RUN: unit test runner produced an invalid summary") from None
        skipped = summary.get("skipped") if isinstance(summary, dict) else None
        tests_run = summary.get("tests_run") if isinstance(summary, dict) else None
        if (not isinstance(skipped, list)
                or not all(isinstance(item, list) and len(item) == 2 for item in skipped)
                or isinstance(tests_run, bool) or not isinstance(tests_run, int)):
            raise NotRunError("NOT RUN: unit test runner produced an invalid summary")
        skip_report = format_skip_report(skipped, scanner_missing=scanner_missing)
        if proc.returncode:
            if skip_report:
                print(skip_report)
            raise subprocess.CalledProcessError(proc.returncode, cmd)
        if skip_report:
            raise NotRunError(skip_report)
        if tests_run <= 0:
            raise NotRunError("NOT RUN: 0 unit tests executed")
        return summary


def main():
    if not is_template_source(ROOT):
        raise ValueError("the development gate is only for the template source checkout")
    configured = os.environ.get("HISTORY_REAL_SCANNER")
    if configured:
        validate_real_scanner_override(configured)
    files = check.source_files(ROOT)
    config = json.loads((ROOT / "project.json").read_text(encoding='utf-8'))
    # The template source records maintenance configuration, not confirmed
    # kickoff answers, so it runs the shared stages without policy validation.
    # Repository-routing variables are cleared before in-process stages while
    # preserving GIT_INDEX_FILE for the candidate-index metadata check.
    with _stage_environment():
        check.stages(files, config)
    isolated = fixture_env()
    subprocess.run([sys.executable, "tools/catalogue.py", "--check", "--playbook"],
                   cwd=ROOT, env=isolated, check=True)
    # Template-source content checks, both root-only: assembled samples and the
    # regression suite. Fixtures never inherit repository-routing variables or
    # GIT_INDEX_FILE.
    with sample_environment(ROOT, isolated) as sample_env:
        subprocess.run([sys.executable, "tools/template_samples.py"],
                       cwd=ROOT, env=sample_env, check=True)
    run_unit_suite(root=ROOT, environ=isolated)
    print("PASS: development gate at maturity 1; levels 2/3 inactive")


if __name__ == "__main__":
    try:
        args = sys.argv[1:]
        if args and args[0] == "--test":
            run_tests(args[1:])
        elif args:
            raise ValueError("usage: dev_check.py [--test [unittest-args...]]")
        else:
            main()
    except NotRunError as error:
        print(error)
        sys.exit(1)
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
