"""Reject secondary project-rule stores; no personal files are read."""
import json
import tomllib
from pathlib import Path

IMPORTS = {"@AGENTS.md", "Read and follow [AGENTS.md](AGENTS.md)."}
RULE_DIRS = (".claude/rules/", ".grok/rules/", ".cursor/rules/", ".kiro/steering/", ".agents/")
LINKED_RULE_FILES = {".agents/routing.md"}  # allowed only when AGENTS.md links it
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
    return "](" + name + ")" in agents.read_text(encoding='utf-8')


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


def check(root, files):
    check_skill_copies(root, {path.relative_to(root).as_posix() for path in files})
    for path in files:
        name = path.relative_to(root).as_posix()
        skill = name.startswith(('.agents/skills/', '.claude/skills/'))
        if skill and path.name.casefold() in {n.casefold() for n in RULE_NAMES | {'AGENTS.md'}}:
            raise ValueError('instruction drift: reserved rule name in skills')
        if not skill and (path.name in RULE_NAMES or name.startswith(RULE_DIRS)) and not linked_from_agents(root, name):
            if path.read_text(encoding='utf-8').strip() not in IMPORTS:
                raise ValueError("instruction drift: tool rule files must only import AGENTS.md (path withheld)")
        if name.startswith((".claude/", ".vibe/", ".grok/", ".gemini/", ".codex/")) or name == "opencode.json":
            if path.suffix in {".json", ".toml"}:
                config = (json.loads if path.suffix == ".json" else tomllib.loads)(path.read_text(encoding='utf-8'))
                if contains_rules(config):
                    raise ValueError("instruction drift: project rules found in tool settings (path withheld)")
        if name == ".claude/settings.json":
            settings = json.loads(path.read_text(encoding='utf-8'))
            if settings.get("autoMemoryEnabled") is not False:
                raise ValueError("instruction drift: automatic memory needs an owner ADR")
    print("PASS: tool instruction imports and project memory default")
