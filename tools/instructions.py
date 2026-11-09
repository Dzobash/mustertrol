"""Reject secondary project-rule stores; no personal files are read."""
import json
from pathlib import Path

IMPORTS = {"@AGENTS.md", "Read and follow [AGENTS.md](AGENTS.md)."}
RULE_DIRS = (".claude/rules/", ".grok/rules/", ".cursor/rules/", ".kiro/steering/", ".agents/")
RULE_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", "AGENTS.override.md", ".cursorrules", ".clinerules", "SYSTEM.md", "MEMORY.md"}


def check(root, files):
    for path in files:
        name = path.relative_to(root).as_posix()
        if path.name in RULE_NAMES or name.startswith(RULE_DIRS):
            if path.read_text().strip() not in IMPORTS:
                raise ValueError("instruction drift: tool rule files must only import AGENTS.md (path withheld)")
        if name == ".claude/settings.json":
            settings = json.loads(path.read_text())
            if settings.get("autoMemoryEnabled") is not False:
                raise ValueError("instruction drift: automatic memory needs an owner ADR")
    print("PASS: tool instruction imports and project memory default")
