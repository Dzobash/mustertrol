import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from instructions import check


class InstructionTests(unittest.TestCase):
    def test_skill_folders_require_linked_index_and_matching_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            agents = root / 'AGENTS.md'
            link = '[skills](.agents/skills/README.md)'
            agents.write_text(link, encoding='utf-8')
            check(root, [agents])
            source = root / '.agents/skills'
            mirror = root / '.claude/skills'
            for folder in (source, mirror):
                (folder / 'demo').mkdir(parents=True)
                (folder / 'demo/SKILL.md').write_text('# Demo', encoding='utf-8')
            index = source / 'README.md'
            index.write_text('# Skills', encoding='utf-8')
            (source / 'LICENSE.md').write_text('# Licence', encoding='utf-8')

            def verify():
                check(root, [p for p in root.rglob('*') if p.is_file()])

            verify()
            with self.assertRaisesRegex(ValueError, 'skill index'):
                check(root, [agents, mirror / 'demo/SKILL.md'])
            for text in ('', '.agents/skills/README.md', '<!-- ' + link + ' -->',
                         '  \t' + link, '>     ' + link, '-     ' + link,
                         '    ' + link, '[unused]: .agents/skills/README.md'):
                agents.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'skill index'):
                    verify()
            agents.write_text(link, encoding='utf-8')
            agents.rename(root / 'other.md')
            agents.symlink_to('other.md')
            with self.assertRaisesRegex(ValueError, 'skill index'):
                verify()
            agents.unlink()
            (root / 'other.md').rename(agents)
            index.unlink()
            with self.assertRaisesRegex(ValueError, 'skill index'):
                verify()
            index.write_text('# Skills', encoding='utf-8')
            for path in (source / 'demo/extra', mirror / 'demo/extra', mirror / 'README.md'):
                path.write_text('extra', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'file lists'):
                    verify()
                path.unlink()
            copy = mirror / 'demo/SKILL.md'
            copy.write_text('# Changed', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'different Claude'):
                verify()
            copy.write_text('# Demo', encoding='utf-8')
            copy.chmod(0o755)
            with self.assertRaisesRegex(ValueError, 'different Claude'):
                verify()
            copy.chmod(0o644)
            for folder in (source, mirror):
                (folder / 'demo/claude.md').write_text('# Rules', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'reserved'):
                verify()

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
