import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from instructions import check, warn_ignored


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

    def warnings(self, root):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            warn_ignored(root)
        return output.getvalue().splitlines()

    def test_ignored_rules_and_skills_only_warn_with_their_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            (root / '.gitignore').write_text('.claude/\n.cursor/\n*.local.md\n*.pyc\n.agents/skills/own/\n',
                                             encoding='utf-8')
            quiet = ('.claude/settings.local.json', '.claude/worktrees/task/.claude/rules/a.md',
                     '.claude/worktrees/task/CLAUDE.md', '.cursor/mcp.json',
                     '.claude/skills/demo/__pycache__/tool.pyc', 'CLAUDE.local.md', '.agents/rules/seen.md')
            for name in quiet:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text('private text', encoding='utf-8')
            self.assertEqual(self.warnings(root), [])
            loud = ('.agents/skills/own/SKILL.md', '.claude/CLAUDE.md', '.claude/rules/mine.md',
                    '.claude/skills/line\nbreak/SKILL.md', '.cursor/rules/mine.mdc')
            for name in loud:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text('private text', encoding='utf-8')
            nested = root / '.claude/skills/nested'
            subprocess.run(['git', 'init', '-q', str(nested)], check=True)
            (nested / 'SKILL.md').write_text('private text', encoding='utf-8')
            expected = ['WARNING: ignored by Git, so not checked: ' + ascii(name)
                        for name in sorted((*loud, '.claude/skills/nested/'))]
            with patch.object(Path, 'read_text', side_effect=AssertionError('content was read')):
                self.assertEqual(self.warnings(root), expected)
            # Tracked files are scanned like any other file, so they need no warning.
            subprocess.run(['git', 'add', '-f', '.claude/CLAUDE.md'], cwd=root, check=True)
            self.assertNotIn('.claude/CLAUDE.md', '\n'.join(self.warnings(root)))

    def test_ignored_link_as_tool_folder_warns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'project'
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / '.gitignore').write_text('.claude\n.codex\n', encoding='utf-8')
            (root / '.codex').mkdir()
            (root / '.codex/config.toml').write_text('', encoding='utf-8')
            (root / '.claude').symlink_to(directory)
            self.assertEqual(self.warnings(root), ["WARNING: ignored by Git, so not checked: '.claude'"])

    def test_ignored_entry_warnings_are_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            (root / '.gitignore').write_text('.agents/\n', encoding='utf-8')
            (root / '.agents/rules').mkdir(parents=True)
            for number in range(23):
                (root / f'.agents/rules/{number:02}.md').write_text('', encoding='utf-8')
            lines = self.warnings(root)
            self.assertEqual(len(lines), 21)
            self.assertEqual(lines[-1], 'WARNING: 3 more ignored rule or skill entries')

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

    def test_shared_rule_files_need_an_inline_link_from_agents_md(self):
        # ADR 0062: the shared rules link these files; each needs its own link.
        names = ('.agents/routing.md', '.agents/publishing.md', '.agents/dependencies.md', '.agents/project.md')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            agents = root / 'AGENTS.md'
            (root / '.agents').mkdir()
            for name in names:
                path = root / name
                path.write_text('# Shared rules', encoding='utf-8')
                link = '[rules](' + name + ')'
                for text in ('', 'Mentions ' + name + ' without a link.', '<!-- ' + link + ' -->',
                             '    ' + link, '`' + link + '`', '```text\n' + link + '\n```', '[unused]: ' + name, '[rules](' + name + '#part)',
                             '[rules](./' + name + ')'):
                    agents.write_text(text, encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'instruction drift'):
                        check(root, [path])
                # A link to another listed file does not cover this one.
                others = [other for other in names if other != name]
                agents.write_text(' '.join('[x](' + other + ')' for other in others), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'instruction drift'):
                    check(root, [path])
                agents.write_text('Read ' + link + '.', encoding='utf-8')
                check(root, [path])
                agents.write_text(link, encoding='utf-8')
                agents.rename(root / 'other.md')
                agents.symlink_to('other.md')
                with self.assertRaisesRegex(ValueError, 'instruction drift'):
                    check(root, [path])
                agents.unlink()
                (root / 'other.md').unlink()

    def test_unlisted_agents_files_stay_refused_even_when_linked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ('.agents/other.md', '.agents/Project.md', '.agents/project.txt', '.agents/rules/project.md',
                     '.agents/hooks/other.md', '.agents/hooks/quota-start.sh.bak', '.agents/hooks/sub/README.md',
                     '.agents/hooks/sub/quota-start.sh', '.agents/hooks.toml', '.agents/hooks/hooks.json',
                     '.agents/Hooks.json', '.agents/hooks/readme.md')
            (root / 'AGENTS.md').write_text(' '.join('[x](' + name + ')' for name in names), encoding='utf-8')
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('# Extra project rule', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'instruction drift'):
                    check(root, [path])

    def test_quota_check_files_are_allowed_by_exact_name(self):
        # ADR 0062: the shared quota check ships these files; they are not rules.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                '.agents/hooks.json': '{"quota-start": {"PreToolUse": [{"matcher": "x", "hooks": []}]}}',
                '.agents/hooks/README.md': '# Quota check',
                '.agents/hooks/quota-start.sh': '#!/bin/sh\nexit 0\n',
            }
            for name, text in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8')
                check(root, [path])
            # The hook settings still cannot carry project rules.
            hooks = root / '.agents/hooks.json'
            for text in ('{"instructions": "rule"}', '{"quota-start": {"systemPrompt": "rule"}}'):
                hooks.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'instruction drift'):
                    check(root, [hooks])

    def test_cursor_settings_cannot_carry_project_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / '.cursor/hooks.json'
            path.parent.mkdir()
            path.write_text('{"version": 1, "hooks": {"preToolUse": [{"command": "true"}]}}', encoding='utf-8')
            check(root, [path])
            for text in ('{"rules": ["rule"]}', '{"hooks": {"custom_instructions": "rule"}}'):
                path.write_text(text, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'instruction drift'):
                    check(root, [path])

    def test_root_agents_md_fits_every_agent_tool(self):
        # ADR 0062: Gemini reads only the first 24,000 bytes and gives no warning.
        agents = Path(__file__).resolve().parents[1] / 'AGENTS.md'
        self.assertLessEqual(len(agents.read_bytes()), 24_000)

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
