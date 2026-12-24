"""Reject secondary project-rule stores; no personal files are read."""
import json
import os
import subprocess
import tomllib
from pathlib import Path

from files import RULE_DIRS, TOOL_ROOTS

IMPORTS = {"@AGENTS.md", "Read and follow [AGENTS.md](AGENTS.md)."}
# Rule files that AGENTS.md may add to itself. Each is allowed only while an
# inline link in AGENTS.md names it (ADR 0062). Exact names, never folders.
LINKED_RULE_FILES = {".agents/routing.md", ".agents/publishing.md", ".agents/dependencies.md", ".agents/project.md"}
# The shared quota check: start hooks, not rules (ADR 0062). Exact names, never folders.
QUOTA_CHECK_FILES = {".agents/hooks.json", ".agents/hooks/README.md", ".agents/hooks/quota-start.sh"}
RULE_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", "AGENTS.override.md", ".cursorrules", ".clinerules", "SYSTEM.md", "MEMORY.md"}


def contains_rules(value):
    if isinstance(value, dict):
        for key, item in value.items():
            key = key.casefold().replace("_", "").replace("-", "")
            if key in {"instructions", "custominstructions", "systemprompt", "systempromptid", "rules", "customrules", "prompts"} and item:
                return True
            if contains_rules(item):
                return True
    elif isinstance(value, list):
        return any(contains_rules(item) for item in value)
    return False


def linked_from_agents(root, name):
    agents = Path(root) / "AGENTS.md"
    if name not in LINKED_RULE_FILES or agents.is_symlink() or not agents.is_file():
        return False
    # Reuse the gate's Markdown parser so commented examples do not grant access.
    from check import link_targets
    return name in link_targets(agents.read_text(encoding='utf-8'), inline_only=True)


def check_skill_copies(root, inventory):
    """Compare only scanned files. Projects without skills need no copies."""
    source = '.agents/skills/'
    mirror = '.claude/skills/'
    originals = {name.removeprefix(source) for name in inventory if name.startswith(source)}
    copies = {name.removeprefix(mirror) for name in inventory if name.startswith(mirror)}
    if not originals and not copies:
        return

    # Reuse the gate's Markdown parser so commented examples do not grant access.
    from check import link_targets
    agents = root / 'AGENTS.md'
    index = source + 'README.md'
    if (index not in inventory or agents.is_symlink() or not agents.is_file()
            or index not in link_targets(agents.read_text(encoding='utf-8'), inline_only=True)):
        raise ValueError('instruction drift: AGENTS.md must link the skill index')

    # Top-level documentation and licence notices stay in the source tree.
    folders = {name for name in originals if '/' in name}
    if folders != copies:
        raise ValueError('instruction drift: skill file lists differ')
    for name in sorted(folders):
        original, copy = root / source / name, root / mirror / name
        if (original.read_bytes() != copy.read_bytes()
                or (original.stat().st_mode ^ copy.stat().st_mode) & 0o111):
            raise ValueError('instruction drift: different Claude skill copy')


def warn_ignored(root):
    """Name ignored rules and skills that a tool may load. Never read them, never fail."""
    places = [folder.rstrip("/") for folder in (*RULE_DIRS, ".claude/skills/")]
    places += [folder + "/" + name for folder in TOOL_ROOTS if "." not in folder[1:] for name in sorted(RULE_NAMES)]
    # Git does not look below a link, so name the link itself.
    places += [folder for folder in TOOL_ROOTS if (Path(root) / folder).is_symlink()]
    # Git names an ignored nested repository as one entry and does not enter it.
    result = subprocess.run(
        ["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--", *places],
        cwd=root, check=True, capture_output=True,
    )
    names = sorted(name for name in os.fsdecode(result.stdout).split("\0") if name and not name.endswith(".pyc"))
    for name in names[:20]:
        print("WARNING: ignored by Git, so not checked: " + ascii(name))
    if len(names) > 20:
        print(f"WARNING: {len(names) - 20} more ignored rule or skill entries")


def check(root, files):
    check_skill_copies(root, {path.relative_to(root).as_posix() for path in files})
    for path in files:
        name = path.relative_to(root).as_posix()
        skill = name.startswith(('.agents/skills/', '.claude/skills/'))
        if skill and path.name.casefold() in {n.casefold() for n in RULE_NAMES | {'AGENTS.md'}}:
            raise ValueError('instruction drift: reserved rule name in skills')
        allowed = name in QUOTA_CHECK_FILES or linked_from_agents(root, name)
        if not skill and (path.name in RULE_NAMES or name.startswith(RULE_DIRS)) and not allowed:
            if path.read_text(encoding='utf-8').strip() not in IMPORTS:
                raise ValueError("instruction drift: tool rule files must only import AGENTS.md (path withheld)")
        if name.startswith((".claude/", ".vibe/", ".grok/", ".gemini/", ".codex/", ".cursor/")) or name in {"opencode.json", ".agents/hooks.json"}:
            if path.suffix in {".json", ".toml"}:
                config = (json.loads if path.suffix == ".json" else tomllib.loads)(path.read_text(encoding='utf-8'))
                if contains_rules(config):
                    raise ValueError("instruction drift: project rules found in tool settings (path withheld)")
        if name == ".claude/settings.json":
            settings = json.loads(path.read_text(encoding='utf-8'))
            if settings.get("autoMemoryEnabled") is not False:
                raise ValueError("instruction drift: automatic memory needs an owner ADR")
    print("PASS: tool instruction imports and project memory default")
