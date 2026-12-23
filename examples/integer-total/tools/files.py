"""Distributable files: tracked plus nonignored worktree files, never design/."""
import subprocess
from pathlib import Path


RULE_DIRS = (".claude/rules/", ".grok/rules/", ".cursor/rules/", ".kiro/steering/", ".agents/")
PROTECTED = tuple(Path(name).parts for name in (*RULE_DIRS, ".claude/skills/"))
ROOTS = sorted({parts[0] for parts in PROTECTED})


def protected_path(parts):
    """Include ancestors that can hide an entire instruction tree."""
    return parts[0] in ROOTS and any(
        parts[:len(folder)] == folder or folder[:len(parts)] == parts for folder in PROTECTED
    )


def check_rule_entries(root):
    """Gitlinks and staged symlinks are not regular instruction files."""
    entries = subprocess.run(
        ["git", "ls-files", "--stage", "-z", "--", *ROOTS],
        cwd=root, check=True, capture_output=True,
    )
    for entry in entries.stdout.split(b"\0"):
        if not entry or entry.startswith((b"100644 ", b"100755 ")):
            continue
        name = entry.split(b"\t", 1)[1]
        if protected_path(Path(name.decode()).parts):
            raise ValueError("non-regular instruction index entry")


def source_files(root):
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, check=True, capture_output=True,
    )
    paths = sorted(set(result.stdout.decode().split("\0")) - {""})
    check_rule_entries(root)
    files = []
    for name in paths:
        path = Path(root) / name
        parts = Path(name).parts
        if protected_path(parts):
            # Git lists an untracked nested repository as one directory entry.
            parent = Path(root)
            for part in parts[:-1]:
                parent /= part
                if parent.is_symlink():
                    raise ValueError("symlink in distributable tree: " + name)
                if (parent / '.git').exists():
                    raise ValueError("nested repository in instruction tree")
            if not path.is_file():
                raise ValueError("non-regular instruction entry")
        if path.is_symlink():
            raise ValueError("symlink in distributable tree: " + name)
        if path.is_file():
            files.append(path)
    return files
