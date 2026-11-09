"""Distributable files: tracked plus nonignored worktree files, never design/."""
import subprocess
from pathlib import Path


def source_files(root):
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, check=True, capture_output=True,
    )
    paths = sorted(set(result.stdout.decode().split("\0")) - {""})
    files = []
    for name in paths:
        path = Path(root) / name
        if path.is_symlink():
            raise ValueError("symlink in distributable tree: " + name)
        if path.is_file():
            files.append(path)
    return files
