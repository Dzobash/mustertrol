"""Distributable files: tracked plus nonignored worktree files, never design/."""
import subprocess
from pathlib import Path


def check_skill_entries(root):
    """Gitlinks and staged symlinks are not regular skill copies."""
    entries = subprocess.run(
        ["git", "ls-files", "--stage", "-z", "--", ".agents/skills", ".claude/skills"],
        cwd=root, check=True, capture_output=True,
    )
    for entry in entries.stdout.split(b"\0"):
        if entry and not entry.startswith((b"100644 ", b"100755 ")):
            raise ValueError("non-regular skill index entry")


def source_files(root):
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, check=True, capture_output=True,
    )
    paths = sorted(set(result.stdout.decode().split("\0")) - {""})
    check_skill_entries(root)
    files = []
    for name in paths:
        path = Path(root) / name
        parts = Path(name).parts
        if parts[:2] in {(".agents", "skills"), (".claude", "skills")}:
            # Git lists an untracked nested repository as one directory entry.
            parent = Path(root)
            for part in parts[:-1]:
                parent /= part
                if parent.is_symlink():
                    raise ValueError("symlink in distributable tree: " + name)
            if not path.is_file():
                raise ValueError("non-regular skill entry")
        if path.is_symlink():
            raise ValueError("symlink in distributable tree: " + name)
        if path.is_file():
            files.append(path)
    return files
