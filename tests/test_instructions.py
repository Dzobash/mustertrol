import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from instructions import check


class InstructionTests(unittest.TestCase):
    def test_tool_rules_cannot_replace_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("CLAUDE.md", "GEMINI.md", ".grok/rules/project.md", ".agents/rules/project.md", ".cursor/rules/project.mdc", "MEMORY.md"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# Extra project rule", encoding='utf-8')
                with self.assertRaisesRegex(ValueError, "instruction drift"):
                    check(root, [path])
                path.write_text("@AGENTS.md\n", encoding='utf-8')
                check(root, [path])

    def test_routing_file_needs_a_link_from_agents_md(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / ".agents/routing.md"
            path.parent.mkdir()
            path.write_text("# Routing rules", encoding='utf-8')
            with self.assertRaisesRegex(ValueError, "instruction drift"):
                check(root, [path])
            agents = root / "AGENTS.md"
            agents.write_text("Mentions .agents/routing.md without a link.", encoding='utf-8')
            with self.assertRaisesRegex(ValueError, "instruction drift"):
                check(root, [path])
            agents.write_text("Read [routing](.agents/routing.md).", encoding='utf-8')
            check(root, [path])
            other = root / ".agents/other.md"
            other.write_text("# Other rules", encoding='utf-8')
            with self.assertRaisesRegex(ValueError, "instruction drift"):
                check(root, [other])

    def test_claude_memory_defaults_off(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / ".claude/settings.json"
            path.parent.mkdir()
            path.write_text('{"autoMemoryEnabled":true}', encoding='utf-8')
            with self.assertRaises(ValueError):
                check(root, [path])
            path.write_text('{"autoMemoryEnabled":false}', encoding='utf-8')
            check(root, [path])

    def test_settings_cannot_carry_project_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in (
                (".claude/settings.local.json", '{"customInstructions":"rule"}'),
                (".vibe/config.toml", 'system_prompt = "rule"'),
                ("opencode.json", '{"instructions":["extra-rules.md"]}'),
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, "instruction drift"):
                    check(root, [path])
