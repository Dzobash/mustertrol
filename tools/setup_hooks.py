"""make setup for this checkout: install the shipped hooks, never shadow any.

`git config core.hooksPath` replaces every hook Git would otherwise run, so
setup verifies the checkout boundary and reads the effective configuration
first: an enclosing repository, a different hooks path in any config scope,
real hooks in the default directory, or a shared-config write that would
change another worktree's hooks all block the change until the user resolves
them. When `extensions.worktreeConfig` is already enabled in repository
config, setup writes with `--worktree` (and never enables the extension
itself). Nothing is written until every check passes, and success is reported
only after verifying the actual hook paths Git resolves.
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
        elif not os.access(path, os.X_OK):
            found.append(HOOKS_PATH + "/" + name
                         + " is not executable by the current user")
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


def checkout_toplevel(root, env=None):
    """Return the Git worktree top-level directory for `root`, or raise ValueError."""
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=root, env=git_env() if env is None else env, capture_output=True)
    if result.returncode != 0:
        raise ValueError("git rev-parse --show-toplevel failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    if not result.stdout.endswith(b"\n"):
        raise ValueError("git rev-parse returned unexpected output for --show-toplevel")
    raw = result.stdout[:-1]
    if not raw or b"\0" in raw:
        raise ValueError("git rev-parse returned an invalid top-level path")
    return Path(os.fsdecode(raw))


def checkout_root_mismatch(root, env=None):
    """Refusal reason when `root` is not the Git checkout top-level itself."""
    toplevel = checkout_toplevel(root, env=env)
    if os.path.samefile(toplevel, root):
        return None
    return ("the target directory is not the Git repository top-level (found "
            + str(toplevel) + "); refusing to modify an enclosing repository")


def _raw_git_path(root, rel, env, *, extra_args=()):
    """Exact raw path bytes Git reports for `rel` via `rev-parse --git-path`."""
    result = subprocess.run(
        ["git", *extra_args, "rev-parse", "--git-path", rel],
        cwd=root, env=env, capture_output=True)
    if result.returncode != 0:
        raise ValueError("git rev-parse failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    if not result.stdout.endswith(b"\n"):
        raise ValueError("git rev-parse returned unexpected output for " + rel)
    raw = result.stdout[:-1]
    if not raw or b"\0" in raw:
        return None
    return raw


def _git_path(root, rel, env, *, extra_args=()):
    """Exact path Git resolves for `rel`, without normalizing missing parents."""
    raw = _raw_git_path(root, rel, env, extra_args=extra_args)
    if raw is None:
        return None
    path = Path(os.fsdecode(raw))
    return path if path.is_absolute() else root / path


def _resolved_hook_path(root, name, env):
    """Exact hook path Git resolves for `name`, without normalizing missing parents."""
    return _git_path(root, "hooks/" + name, env)


def list_worktrees(root, env=None):
    """Parse `git worktree list --porcelain -z` into worktree records."""
    result = subprocess.run(
        ["git", "worktree", "list", "--porcelain", "-z"],
        cwd=root, env=git_env() if env is None else env, capture_output=True)
    if result.returncode != 0:
        raise ValueError("git worktree list failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    entries = []
    current = None
    for token in result.stdout.split(b"\0"):
        if not token:
            if current is not None:
                entries.append(current)
                current = None
            continue
        if token.startswith(b"worktree "):
            if current is not None:
                entries.append(current)
            current = {
                "path": Path(os.fsdecode(token[len(b"worktree "):])),
                "bare": False,
                "prunable": False,
            }
        elif current is not None:
            if token == b"bare":
                current["bare"] = True
            elif token == b"prunable" or token.startswith(b"prunable "):
                current["prunable"] = True
    if current is not None:
        entries.append(current)
    return entries


def other_worktrees(root, env=None):
    """All worktree records sharing this repository config other than `root`."""
    others = []
    for entry in list_worktrees(root, env=env):
        if not entry["bare"] and not entry["prunable"]:
            try:
                if os.path.samefile(entry["path"], root):
                    continue
            except OSError:
                pass
        others.append(entry)
    return others


def worktree_config_enabled(root, env=None):
    """True only when this repository already enables extensions.worktreeConfig."""
    resolved_env = git_env() if env is None else env
    result = subprocess.run(
        ["git", "config", "--local", "--no-includes", "--type=bool",
         "--get", "extensions.worktreeConfig"],
        cwd=root, env=resolved_env, capture_output=True)
    if result.returncode == 1:
        return False
    if result.returncode != 0:
        raise ValueError("git config failed: "
                         + result.stderr.decode("utf-8", "replace").strip())
    if result.stdout.strip() != b"true":
        return False
    probe = subprocess.run(
        ["git", "config", "--worktree", "--get", "core.hooksPath"],
        cwd=root, env=resolved_env, capture_output=True)
    return probe.returncode in (0, 1)


def _worktree_hooks_differ(wt_root, env):
    """True when shared core.hooksPath=.githooks would change `wt_root`'s hook paths."""
    targets = ("hooks", *("hooks/" + name for name in SHIPPED))
    for rel in targets:
        before = _raw_git_path(wt_root, rel, env)
        after = _raw_git_path(
            wt_root, rel, env, extra_args=("-c", "core.hooksPath=" + HOOKS_PATH))
        if before is None or after is None or before != after:
            return True
    return False


def shared_config_conflicts(root, env=None):
    """Refusal reasons when a shared --local write would affect other worktrees."""
    resolved_env = git_env() if env is None else env
    conflicts = []
    for entry in other_worktrees(root, env=resolved_env):
        path = entry["path"]
        if entry["bare"]:
            conflicts.append(
                "writing core.hooksPath to the shared repository config would"
                " affect bare repository " + str(path)
                + "; enable extensions.worktreeConfig or resolve worktree hooks first")
            continue
        if entry["prunable"] or not path.is_dir():
            conflicts.append(
                "writing core.hooksPath to the shared repository config cannot"
                " verify unavailable worktree " + str(path)
                + "; enable extensions.worktreeConfig or prune/resolve worktrees first")
            continue
        try:
            differs = _worktree_hooks_differ(path, resolved_env)
        except (ValueError, OSError) as error:
            conflicts.append(
                "writing core.hooksPath to the shared repository config could"
                " not verify sibling worktree " + str(path)
                + " (" + str(error)
                + "); enable extensions.worktreeConfig or resolve worktree hooks first")
            continue
        if differs:
            conflicts.append(
                "writing core.hooksPath to the shared repository config would"
                " change hooks in sibling worktree " + str(path)
                + "; enable extensions.worktreeConfig or resolve worktree hooks first")
    return conflicts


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
    mismatch = checkout_root_mismatch(root, env=env)
    if mismatch is not None:
        return [mismatch]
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
    if not worktree_config_enabled(root, env=env):
        conflicts = shared_config_conflicts(root, env=env)
        if conflicts:
            return conflicts
    return "install"


def install(root=ROOT):
    """Point this checkout's Git configuration at the shipped hooks."""
    env = git_env()
    decision = plan(root)
    if decision == "installed":
        return None
    if decision != "install":
        raise ValueError("; ".join(decision))
    scope = "--worktree" if worktree_config_enabled(root, env=env) else "--local"
    subprocess.run(["git", "config", scope, "core.hooksPath", HOOKS_PATH],
                   cwd=root, env=env, check=True, capture_output=True)
    if plan(root) != "installed" or not effective_hooks_match(root, env=env):
        raise ValueError("the hooks configuration did not take effect")
    return scope


def main(root=ROOT):
    try:
        decision = plan(root)
    except (ValueError, OSError) as error:
        print("FAIL: make setup could not read the hooks configuration: " + str(error))
        return 1
    if decision == "install":
        try:
            scope = install(root)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            print("FAIL: make setup could not install the hooks: " + str(error))
            return 1
        where = " (worktree config)" if scope == "--worktree" else ""
        print("PASS: hooks installed through core.hooksPath=" + HOOKS_PATH
              + where + " (" + ", ".join(SHIPPED) + ")")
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
