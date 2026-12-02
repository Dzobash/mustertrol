"""make setup for this checkout: install the shipped hooks, never shadow any.

`git config core.hooksPath` replaces every hook Git would otherwise run, so
setup reads the effective configuration first: a different hooks path, in any
config scope, or real hooks in the default directory block the change until
the user resolves them. Nothing is written until every check passes.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS_PATH = ".githooks"
SHIPPED = ("commit-msg", "pre-commit", "pre-push")


def git(root, *args, allowed=(0,)):
    """One Git query; a command may only fail with a listed exit code."""
    result = subprocess.run(["git", *args], cwd=root, capture_output=True,
                            text=True, encoding="utf-8")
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


def configured_hooks_path(root):
    """Return the exact effective core.hooksPath value, or None when unset."""
    result = subprocess.run(
        ["git", "config", "-z", "--get", "core.hooksPath"],
        cwd=root, capture_output=True)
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


def resolves_to_hooks(root, value):
    """True when the exact configured path already names the shipped hooks."""
    if not value:
        return False
    path = Path(value)
    resolved = path if path.is_absolute() else root / path
    return resolved.resolve() == (root / HOOKS_PATH).resolve()


def default_directory(root):
    """The hooks directory Git uses while core.hooksPath is unset."""
    value = git(root, "rev-parse", "--git-path", "hooks").stdout.removesuffix("\n")
    path = Path(value)
    return path if path.is_absolute() else root / path


def shadowed_hooks(root):
    """Real hooks in the default directory that core.hooksPath would hide."""
    directory = default_directory(root)
    if not directory.is_dir():
        return []
    return sorted(name for name in os.listdir(directory)
                  if not name.endswith(".sample"))


def plan(root=ROOT):
    """'install' or 'installed', or a non-empty refusal list."""
    found = shipped(root)
    if found:
        return found
    value = configured_hooks_path(root)
    if value is not None:
        if resolves_to_hooks(root, value):
            return "installed"
        if value == "":
            return ["core.hooksPath is set to an empty value; refusing to replace it"]
        shown = (repr(value) if value.strip() != value or any(ord(c) < 32 for c in value)
                 else value)
        return ["core.hooksPath is set to " + shown + "; refusing to replace it"]
    hidden = shadowed_hooks(root)
    if hidden:
        return ["the default hooks directory already holds " + ", ".join(hidden)
                + "; refusing to shadow it"]
    return "install"


def install(root=ROOT):
    """Point the local Git configuration at the shipped hooks."""
    subprocess.run(["git", "config", "--local", "core.hooksPath", HOOKS_PATH],
                   cwd=root, check=True, capture_output=True)
    if plan(root) != "installed":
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
