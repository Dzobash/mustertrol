"""Distributable files: tracked plus nonignored worktree files, never design/."""
import subprocess
from pathlib import Path


RULE_DIRS = (".claude/rules/", ".grok/rules/", ".cursor/rules/", ".kiro/steering/", ".agents/")
# Rules, skills and settings of the known tools. Their entries must be regular files.
TOOL_ROOTS = (".agents", ".claude", ".codex", ".cursor", ".gemini", ".grok", ".kiro", ".opencode", ".vibe",
              "opencode.json", "opencode.jsonc")
LOCAL_WORKTREES = (".claude", "worktrees")


def protected_path(parts):
    """Local worktrees are separate checkouts, not instructions of this project."""
    return parts[0] in TOOL_ROOTS and (parts[:2] != LOCAL_WORKTREES or len(parts) == 2)


def check_rule_entries(root):
    """Staged modes count even when the working file is regular, also below a worktree folder."""
    entries = subprocess.run(
        ["git", "ls-files", "--stage", "-z", "--", *TOOL_ROOTS],
        cwd=root, check=True, capture_output=True,
    )
    if any(entry and not entry.startswith((b"100644 ", b"100755 ")) for entry in entries.stdout.split(b"\0")):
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
