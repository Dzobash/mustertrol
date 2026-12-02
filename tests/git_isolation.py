"""Isolate Git repository-routing and config environment variables in tests.

Every test module that invokes Git (directly or through a tool) imports this
module and calls isolate_process_git_env() at import time, and builds any
custom subprocess environment through fixture_env(). Because unittest can
import test modules top-level (for example `python3 -m unittest discover -s
tests`, `python3 -m unittest tests/test_history_scan.py`, or running a test
module directly), scrubbing at the module/fixture boundary protects enclosing
repositories and linked worktrees regardless of how the suite is launched.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = str(ROOT / "tools")
if TOOLS not in sys.path:
    # Append rather than prepend so tests that intentionally put
    # template/files/tools first on sys.path keep testing the canonical copy.
    sys.path.append(TOOLS)

import dev_check


def fixture_env(base=None, **overrides):
    """Return a Git-isolated environment copy, with optional overrides."""
    env = dev_check.fixture_env(base)
    env.update(overrides)
    return env


def isolate_process_git_env():
    """Scrub Git repository-routing and config overrides from os.environ."""
    cleaned = dev_check.fixture_env(os.environ)
    for key in list(os.environ):
        if key not in cleaned:
            del os.environ[key]
    os.environ.update(cleaned)
    return cleaned
