"""make setup for this checkout: install the shipped hooks, never shadow any.

`git config core.hooksPath` replaces every hook Git would otherwise run, so
setup reads the effective configuration first: a different hooks path, in any
config scope, or real hooks in the default directory block the change until
the user resolves them. Nothing is written until every check passes, and
success is reported only after verifying the actual hook paths Git resolves.
"""
import os
import stat
import subprocess
import sys
from pathlib import Path

import dev_check

ROOT = Path(__file__).resolve().parents[1]
HOOKS_PATH = ".githooks"
SHIPPED = ("commit-msg", "pre-commit", "pre-push")


def git_env():
    """Environment matching normal Git hook resolution for the target checkout.

    Clears repository-routing variables (GIT_DIR, GIT_COMMON_DIR, ...) and
    config overrides that either apply only to `git config` (GIT_CONFIG) or
    inject transient command-scoped values (GIT_CONFIG_PARAMETERS,
    GIT_CONFIG_COUNT / KEY_* / VALUE_*), while keeping user/system config
    selectors consistent across config queries, writes and hook resolution.
    """
    return dev_check.scrub_git_env(keep_index=False, isolate_config=False)


def git(root, *args, allowed=(0,), env=None):
    """One Git query; a command may only fail with a listed exit code."""
    result = subprocess.run(["git", *args], cwd=root,
                            env=git_env() if env is None else env,
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode not in allowed:
        raise ValueError("git " + args[0] + " failed: " + result.stderr.strip())
    return result


def shipped(root=ROOT):
    """Refusal reasons when the shipped hooks are not safely installable."""
    directory = root / HOOKS_PATH
    if directory.is_symlink() or not directory.is_dir():
        return ["the shipped hooks directory is missing: " + HOOKS_PATH]
    found = []
    for name in SHIPPED:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            found.append(HOOKS_PATH + "/" + name + " is missing")
        elif not path.stat().st_mode & 0o111:
            found.append(HOOKS_PATH + "/" + name + " is not executable")
        elif not path.read_bytes():
            found.append(HOOKS_PATH + "/" + name + " is empty")
    return found


def configured_hooks_path(root, env=None):
    """Return the exact effective core.hooksPath value, or None when unset."""
    result = subprocess.run(
        ["git", "config", "-z", "--get", "core.hooksPath"],
        cwd=root, env=git_env() if env is None else env, capture_output=True)
    if result.returncode == 1:
        return None
    if result.returncode != 0:
        raise ValueError("git config failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    if not result.stdout.endswith(b"\0"):
        raise ValueError("git config returned unexpected output for core.hooksPath")
    try:
        return result.stdout[:-1].decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("core.hooksPath is not valid UTF-8") from error


def _resolved_hook_path(root, name, env):
    """Exact hook path Git resolves for `name`, without normalizing missing parents."""
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks/" + name],
        cwd=root, env=env, capture_output=True)
    if result.returncode != 0:
        raise ValueError("git rev-parse failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    if not result.stdout.endswith(b"\n"):
        raise ValueError("git rev-parse returned unexpected output for hooks/" + name)
    raw = result.stdout[:-1]
    if not raw or b"\0" in raw:
        return None
    path = Path(os.fsdecode(raw))
    return path if path.is_absolute() else root / path


def effective_hooks_match(root, env=None):
    """True only when Git resolves every shipped hook to the shipped executable."""
    resolved_env = git_env() if env is None else env
    for name in SHIPPED:
        actual = _resolved_hook_path(root, name, resolved_env)
        if actual is None:
            return False
        expected = root / HOOKS_PATH / name
        try:
            actual_stat = os.stat(actual)
            expected_stat = os.stat(expected)
        except (OSError, ValueError):
            return False
        if not os.path.samestat(actual_stat, expected_stat):
            return False
        if not stat.S_ISREG(actual_stat.st_mode):
            return False
        if not (actual_stat.st_mode & 0o111) or not os.access(actual, os.X_OK):
            return False
    return True


def default_directory(root, env=None):
    """The hooks directory Git uses while core.hooksPath is unset."""
    value = git(root, "rev-parse", "--git-path", "hooks", env=env).stdout.removesuffix("\n")
    path = Path(value)
    return path if path.is_absolute() else root / path


def shadowed_hooks(root, env=None):
    """Real hooks in the default directory that core.hooksPath would hide."""
    directory = default_directory(root, env=env)
    if not directory.is_dir():
        return []
    return sorted(name for name in os.listdir(directory)
                  if not name.endswith(".sample"))


def plan(root=ROOT):
    """'install' or 'installed', or a non-empty refusal list."""
    found = shipped(root)
    if found:
        return found
    env = git_env()
    value = configured_hooks_path(root, env=env)
    if value is not None:
        if effective_hooks_match(root, env=env):
            return "installed"
        if value == "":
            return ["core.hooksPath is set to an empty value; refusing to replace it"]
        shown = (repr(value) if value.strip() != value or any(ord(c) < 32 for c in value)
                 else value)
        return ["core.hooksPath is set to " + shown + "; refusing to replace it"]
    hidden = shadowed_hooks(root, env=env)
    if hidden:
        return ["the default hooks directory already holds " + ", ".join(hidden)
                + "; refusing to shadow it"]
    return "install"


def install(root=ROOT):
    """Point the local Git configuration at the shipped hooks."""
    env = git_env()
    subprocess.run(["git", "config", "--local", "core.hooksPath", HOOKS_PATH],
                   cwd=root, env=env, check=True, capture_output=True)
    if plan(root) != "installed" or not effective_hooks_match(root, env=env):
        raise ValueError("the hooks configuration did not take effect")


def main(root=ROOT):
    try:
        decision = plan(root)
    except (ValueError, OSError) as error:
        print("FAIL: make setup could not read the hooks configuration: " + str(error))
        return 1
    if decision == "install":
        try:
            install(root)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            print("FAIL: make setup could not install the hooks: " + str(error))
            return 1
        print("PASS: hooks installed through core.hooksPath=" + HOOKS_PATH
              + " (" + ", ".join(SHIPPED) + ")")
        return 0
    if decision == "installed":
        print("PASS: the shipped hooks are already installed (core.hooksPath="
              + HOOKS_PATH + ")")
        return 0
    print("FAIL: make setup refused; resolve the existing hooks configuration first:")
    for item in decision:
        print("- " + item)
    return 1


if __name__ == "__main__":
    sys.exit(main())
