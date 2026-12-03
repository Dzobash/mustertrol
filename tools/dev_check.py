"""Root-only development gate: the shared stages plus template-source checks.

The shipped `tools/check.py` is the consumer gate and holds no development
path, so a generated repository cannot select these stages by creating a file
at `template/manifest.json`. This entry point never reaches the template; the
root Makefile runs it for the template source checkout only.
"""
import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parents[1]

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


def is_template_source(root):
    """Only the template source keeps the fixed tree; a copy never receives it."""
    return (root / "template/manifest.json").is_file()


def run_tests(args=None, *, root=ROOT, environ=None):
    """Run the unittest suite in a Git-isolated fixture environment."""
    targets = list(args) if args else ["discover", "-s", "tests", "-v"]
    subprocess.run(
        [sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
         "-m", "unittest", *targets],
        cwd=root, env=fixture_env(environ), check=True,
    )


def main():
    if not is_template_source(ROOT):
        raise ValueError("the development gate is only for the template source checkout")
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
    subprocess.run([sys.executable, "tools/template_samples.py"],
                   cwd=ROOT, env=isolated, check=True)
    run_tests(root=ROOT, environ=isolated)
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
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
