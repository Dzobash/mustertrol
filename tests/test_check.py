"""Exercise the fixed check users receive, with synthetic files only."""
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from codecs import BOM_UTF8
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / 'template/files'
EXAMPLE = ROOT / 'examples/integer-total'
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('consumer_check', FIXED / 'tools/check.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)


class CheckTests(unittest.TestCase):
    def test_rule_inventory_rejects_repositories_but_allows_worktrees(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / 'project'
            root.mkdir()

            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, input=b'')

            git('init', '-q')
            # A checkout with a .git file, outside all protected rule paths.
            git('init', '-q', '--separate-git-dir', str(root.parent / 'metadata'),
                '.claude/worktrees/task')
            self.assertEqual(consumer.source_files(root), [])
            oid = git('hash-object', '--stdin').decode().strip()
            for name in ('.agents/rules', '.claude/rules', '.grok/rules',
                         '.cursor/rules', '.kiro/steering'):
                folder = root / name
                for repo in (folder / 'nested', folder, folder.parent):
                    if repo == root / '.claude':
                        # The permitted checkout must stay intact.
                        continue
                    relative = repo.relative_to(root).as_posix()
                    git('init', '-q', relative)
                    with self.subTest(untracked=relative), self.assertRaises(ValueError):
                        consumer.source_files(root)
                    shutil.rmtree(repo)
                    git('update-index', '--add', '--cacheinfo', '160000', oid, relative)
                    with self.subTest(gitlink=relative), self.assertRaises(ValueError):
                        consumer.source_files(root)
                    git('update-index', '--force-remove', relative)
            self.assertEqual(consumer.source_files(root), [])

    def test_settings_inventory_rejects_repositories_and_links(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / 'project'
            root.mkdir()

            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, input=b'')

            git('init', '-q')
            git('init', '-q', '--separate-git-dir', str(root.parent / 'metadata'),
                '.claude/worktrees/task')
            self.assertEqual(consumer.source_files(root), [])
            oid = git('hash-object', '-w', '--stdin').decode().strip()
            for name in ('.claude/hooks', '.codex', '.codex/rules', '.cursor', '.cursor/hooks', '.gemini',
                         '.gemini/commands', '.grok', '.grok/hooks', '.kiro', '.kiro/settings',
                         '.opencode', '.opencode/agent', '.vibe', '.vibe/skills'):
                git('init', '-q', name)
                with self.subTest(untracked=name), self.assertRaisesRegex(ValueError, 'non-regular instruction entry'):
                    consumer.source_files(root)
                shutil.rmtree(root / name)
                git('update-index', '--add', '--cacheinfo', '160000', oid, name)
                with self.subTest(gitlink=name), self.assertRaisesRegex(ValueError, 'non-regular instruction index'):
                    consumer.source_files(root)
                git('update-index', '--force-remove', name)
            shutil.move(root / '.claude/worktrees', root.parent / 'kept')
            git('init', '-q', '.claude/worktrees')
            with self.subTest('repository instead of the worktree folder'), \
                    self.assertRaisesRegex(ValueError, 'non-regular instruction entry'):
                consumer.source_files(root)
            shutil.rmtree(root / '.claude/worktrees')
            shutil.move(root.parent / 'kept', root / '.claude/worktrees')
            self.assertEqual(consumer.source_files(root), [])
            # A staged repository is project content, unlike a local worktree.
            git('update-index', '--add', '--cacheinfo', '160000', oid, '.claude/worktrees/task')
            with self.subTest('staged worktree'), self.assertRaisesRegex(ValueError, 'non-regular instruction index'):
                consumer.source_files(root)
            git('update-index', '--force-remove', '.claude/worktrees/task')
            for name in ('.claude/settings.json', '.codex/config.toml', '.cursor/mcp.json', '.gemini/settings.json',
                         '.grok/settings.json', '.kiro/settings/mcp.json', '.opencode/agent/demo.md',
                         '.vibe/config.toml', 'opencode.json', 'opencode.jsonc'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{}\n', encoding='utf-8')
                # Regular working file, but the staged entry is a symlink.
                git('update-index', '--add', '--cacheinfo', '120000', oid, name)
                with self.subTest(staged_link=name), self.assertRaisesRegex(ValueError, 'non-regular instruction index'):
                    consumer.source_files(root)
                git('update-index', '--force-remove', name)
                self.assertIn(path, consumer.source_files(root))

    def test_skill_inventory_rejects_nested_repositories_and_links(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)

            def git(*args):
                subprocess.run(['git', *args], cwd=root, check=True, capture_output=True)

            git('init', '-q')
            for tree in ('.agents', '.claude'):
                folder = root / tree / 'skills/demo'
                folder.mkdir(parents=True)
                skill = folder / 'SKILL.md'
                skill.write_text('# Demo\n', encoding='utf-8')
                self.assertIn(skill, consumer.source_files(root))
                extra = folder / 'extra'
                extra.symlink_to('SKILL.md')
                with self.assertRaisesRegex(ValueError, 'symlink'):
                    consumer.source_files(root)
                extra.unlink()
                oid = subprocess.check_output(['git', 'hash-object', '--stdin'], cwd=root,
                                              input=b'fixture').decode().strip()
                for repo in (extra, folder, folder.parent, root / tree):
                    name = repo.relative_to(root).as_posix()
                    git('init', '-q', str(repo))
                    with self.subTest(untracked=name), self.assertRaisesRegex(ValueError, 'non-regular instruction'):
                        consumer.source_files(root)
                    shutil.rmtree(repo)
                    # The gitlink must also fail when its worktree is absent.
                    git('update-index', '--add', '--cacheinfo', '160000', oid, name)
                    with self.subTest(gitlink=name), self.assertRaisesRegex(ValueError, 'non-regular instruction index'):
                        consumer.source_files(root)
                    git('update-index', '--force-remove', name)

    def test_only_skill_title_can_follow_front_matter(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            skill = root / '.agents/skills/demo/SKILL.md'
            skill.parent.mkdir(parents=True)
            header = '---\nname: demo\n---\n\n'
            body = header + '# Demo\n'
            skill.write_text(body, encoding='utf-8')
            consumer.structure([skill])
            copy = root / '.claude/skills/demo/SKILL.md'
            copy.parent.mkdir(parents=True)
            copy.write_text(body, encoding='utf-8')
            consumer.structure([copy])
            for path, text in ((root / 'SKILL.md', body), (copy.parent.parent / 'SKILL.md', body), (skill.with_name('guide.md'), body),
                               (skill, header + 'No title\n'), (skill, '---\nname: demo\n# Demo\n'),
                               (skill, body + '[missing](absent.md)\n')):
                with self.subTest(path=path, text=text):
                    path.write_text(text, encoding='utf-8')
                    with self.assertRaises(ValueError):
                        consumer.structure([path])

    def test_structure_blocks_faults_in_copied_tool(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            target = root / 'README.md'
            for body in ('# Title\n\n[missing](absent.md)\n', '# Title\ntrailing \n', '# Title\n<<<<<<< ours\n', '# Title'):
                target.write_text(body, encoding='utf-8')
                with self.assertRaises(ValueError):
                    consumer.structure([target])
            target.write_text('# Title\n', encoding='utf-8')
            consumer.structure([target])

    def structure_error(self, body):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'other.md').write_text('# Other\n\n## Part one\n', encoding='utf-8')
            target = Path(scratch) / 'README.md'
            target.write_text(body, encoding='utf-8')
            try:
                consumer.structure([target])
            except ValueError as error:
                return str(error)
            return None

    def test_local_anchor_must_match_a_github_heading_slug(self):
        body = ('# Title\n\n## Caf\u00e9 & `code`: 1.2 (draft)!\n\n## Repeat\n\n## Repeat\n\n'
                'Setext\n------\n\n```\n## Hidden\n```\n\n<a id="named"></a>\n\n')
        good = ['#title', '#caf\u00e9--code-12-draft', '#caf%C3%A9--code-12-draft', '#repeat',
                '#repeat-1', '#setext', '#named', '#top', 'other.md#part-one']
        links = ''.join(f'[x]({link})\n' for link in good)
        self.assertIsNone(self.structure_error(body + links))
        for bad in ('#missing', '#Title', '#repeat-2', '#hidden', 'other.md#part-two'):
            with self.subTest(link=bad):
                self.assertEqual(self.structure_error(body + f'[x]({bad})\n'),
                                 f'README.md: broken local anchor: {bad}')

    def test_table_row_outside_a_table_fails(self):
        table = '| A | B |\n| --- | :-: |\n| 1 | 2 |\n'
        self.assertIsNone(self.structure_error('# T\n\n' + table + '\ntext\n\n```\n| fenced |\n```\n'))
        broken = {
            'no delimiter row': '# T\n\n| A | B |\n| 1 | 2 |\n',
            'blank line splits the table': '# T\n\n' + table + '\n| 3 | 4 |\n',
            'lone row': '# T\n\n| 1 | 2 |\n',
        }
        for name, body in broken.items():
            with self.subTest(case=name):
                self.assertRegex(self.structure_error(body), r'README\.md:\d+: table row outside a table')
        self.assertEqual(self.structure_error(broken['blank line splits the table']),
                         'README.md:7: table row outside a table')

    def test_links_in_code_do_not_count_and_reference_definitions_do(self):
        head = '# Title\n\n'
        fine = {
            'fenced example': head + '```\n[x](#missing)\n[ref]: #missing\n```\n',
            'tilde fence': head + '~~~md\n[x](#missing)\n~~~\n',
            'inline code': head + 'See `[x](#missing)` and ``[y](#gone)``.\n',
            'html comment': head + '<!-- [x](#missing) -->\n',
            'definition to a heading': head + '[x][ref]\n\n[ref]: #title\n',
            'angle-bracket definition': head + '[x][ref]\n\n[ref]: <#title> "Title"\n',
            'footnote label': head + 'Text[^1]\n\n[^1]: not a link\n',
        }
        for name, body in fine.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(body))
        broken = {
            'unfenced inline link': (head + '[x](#missing)\n', '#missing'),
            'reference style link': (head + '[x][ref]\n\n[ref]: #missing\n', '#missing'),
            'definition to a missing file anchor': (head + '[ref]: other.md#part-two\n', 'other.md#part-two'),
            'link after a code span': (head + '`code` [x](#missing)\n', '#missing'),
            'link after a fence': (head + '```\n[x](#title)\n```\n[x](#missing)\n', '#missing'),
            'anchor hidden in a comment': (head + '<!-- <a id="hidden"></a> -->\n[x](#hidden)\n', '#hidden'),
            'anchor in a code span': (head + '`<a id="hidden"></a>` [x](#hidden)\n', '#hidden'),
        }
        for name, (body, target) in broken.items():
            with self.subTest(case=name):
                self.assertEqual(self.structure_error(body), f'README.md: broken local anchor: {target}')
        self.assertRegex(self.structure_error('# T\n\n[ref]: absent.md\n'), 'broken or external local link')

    def test_comments_and_fences_are_read_in_document_order(self):
        head = '# Title\n\n'
        broken = {
            'fence line inside a comment': head + '<!--\n```\n-->\n[x](#missing)\n',
            'tilde line inside a comment': head + '<!--\n~~~\n-->\n[x](#missing)\n',
            'comment opener inside a fence': head + '```\n<!--\n```\n[x](#missing)\n',
            'comment ends on a text line': head + '<!-- a\n b --> text\n[x](#missing)\n',
        }
        for name, body in broken.items():
            with self.subTest(case=name):
                self.assertEqual(self.structure_error(body), 'README.md: broken local anchor: #missing')
        fine = {
            'fence inside a comment stays hidden': head + '<!--\n```\n[x](#missing)\n```\n-->\n',
            'comment inside a fence stays hidden': head + '```\n<!--\n[x](#missing)\n```\n',
            'two comments on one line': head + '<!-- a --> ok <!-- [x](#missing) -->\n',
        }
        for name, body in fine.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(body))

    def test_a_code_span_hides_a_comment_opener_and_cannot_hide_a_link(self):
        head = '# Title\n\n'
        broken = {
            'opener in a span': head + '`<!--` [x](#missing)\n',
            'opener in a double-backtick span': head + '``a <!-- b`` [x](#missing)\n',
            'escaped opener': head + '\\<!-- [x](#missing)\n',
            'opener in a span, then a real comment': head + '`<!--` <!-- c --> [x](#missing)\n',
            'span after a comment ends': head + '<!-- a --> `<!--` [x](#missing)\n',
        }
        for name, body in broken.items():
            with self.subTest(case=name):
                self.assertEqual(self.structure_error(body), 'README.md: broken local anchor: #missing')
        fine = {
            'a real comment still hides a link': head + 'text `code` <!-- [x](#missing) -->\n',
            'an unclosed backtick is not a span': head + '` <!-- [x](#missing) -->\n',
        }
        for name, body in fine.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(body))

    def test_backslash_escapes_in_link_destinations_are_decoded(self):
        head = '# Title\n\n<a id="hello)"></a>\n\n'
        for name, body in {
            'inline escaped parenthesis': '[x](#hello\\))\n',
            'definition escaped parenthesis': '[ref]: #hello\\)\n',
            'angle destination': '[x](<#hello\\)>)\n',
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + body))
        self.assertEqual(self.structure_error(head + '[x](#hello\\)x)\n'),
                         'README.md: broken local anchor: #hello)x')

    def test_a_code_span_between_a_label_and_a_destination_is_not_a_link(self):
        head = '# Title\n\n'
        for name, body in {
            'span between label and destination': '[x]`code`(#missing)\n',
            'double-backtick span between': '[x]``a`b``(#missing)\n',
            'span with spaces between': '[x] `code` (#missing)\n',
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + body))
        self.assertEqual(self.structure_error(head + '`code`[x](#missing)\n'),
                         'README.md: broken local anchor: #missing')

    def test_a_definition_with_an_angle_destination_honours_escaped_brackets(self):
        head = '# Title\n\n<a id="hello>"></a>\n\n'
        self.assertIsNone(self.structure_error(head + '[ref]: <#hello\\>>\n'))
        self.assertIsNone(self.structure_error(head + '[ref]: <#hello\\>> "title"\n'))
        self.assertEqual(self.structure_error(head + '[ref]: <#hello\\>x>\n'),
                         'README.md: broken local anchor: #hello>x')
        self.assertEqual(self.structure_error(head + '[ref]: <#missing>\n'),
                         'README.md: broken local anchor: #missing')

    def test_excluded_text_between_a_label_and_a_destination_forms_no_link(self):
        """Invariant A: every exclusion between "[x]" and "(#missing)" leaves the text apart."""
        head = '# Title\n\n'
        exclusions = {
            'comment': '<!-- c -->',
            'empty comment': '<!---->',
            'two comments': '<!-- a --><!-- b -->',
            'comment with a code span': '<!-- `a` -->',
            'comment with a link': '<!-- [y](#z) -->',
            'comment across lines': '<!--\nc\n-->',
            'code span': '`c`',
            'double-backtick code span': '`` a`b ``',
            'code span with a comment opener': '`<!--`',
            'backtick fence': '\n```\nc\n```\n',
            'tilde fence': '\n~~~\nc\n~~~\n',
            'escaped comment opener': '\\<!-- c -->',
            'escaped asterisk': '\\*',
        }
        for name, excluded in exclusions.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + '[x]' + excluded + '(#missing)\n'))
        for name, body in {
            'comment after the link': '[x](#missing)<!-- c -->\n',
            'comment before the link': '<!-- c -->[x](#missing)\n',
            'code span before the link': '`c`[x](#missing)\n',
            'comment in the label': '[a<!-- c -->b](#missing)\n',
            'code span in the label': '[`c`](#missing)\n',
        }.items():
            with self.subTest(case=name):
                self.assertEqual(self.structure_error(head + body), 'README.md: broken local anchor: #missing')

    def test_excluded_text_around_a_definition_or_destination_forms_no_link(self):
        head = '# Title\n\n'
        for name, body in {
            'code span before a definition': '`a`[ref]: #missing\n',
            'comment before a definition': '<!-- c -->[ref]: #missing\n',
            'empty comment before a definition': '<!---->[ref]: #missing\n',
            'comment ending on the definition line': '<!--\n-->[ref]: #missing\n',
            'label, comment, definition': '[x]<!-- c -->[ref]: #missing\n',
            'comment before the destination': '[ref]: <!-- c -->#missing\n',
            'comment right after the colon': '[ref]:<!-- c -->#missing\n',
            'comment inside a bare destination': '[ref]: #a<!-- c -->b\n',
            'code span inside a bare destination': '[ref]: #a`c`b\n',
            'comment inside an inline destination': '[x](#a<!-- c -->b)\n',
            'comment ends an inline destination': '[x](#missing<!-- c -->)\n',
            'code span inside an inline destination': '[x](#a`c`b)\n',
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + body))
        self.assertEqual(self.structure_error(head + '[x] <!-- c -->\n[ref]: #missing\n'),
                         'README.md: broken local anchor: #missing')

    def test_masking_replaces_excluded_text_and_never_deletes_it(self):
        samples = [
            '# T\n\n[x]<!-- c -->(#a)\n',
            '[x]`c`(#a) and ``a`b`` and ` unclosed\n',
            '```\n[x](#a)\n```\n~~~md\n<!--\n~~~\n',
            '<!--\nmulti\nline\n--> after <!-- again --> text\n\n',
            'escaped \\<!-- not a comment --> and \\` not a span\n',
            'unclosed <!-- comment to the end\nstill hidden',
            '```\nunclosed fence\n[x](#a)',
            'caf\u00e9 `\u00e9` <!-- \u00e9 --> tab\t\n\n\n',
            '',
        ]
        for content in samples:
            with self.subTest(content=content):
                masked = consumer.masked_text(content)
                self.assertEqual(len(masked), len(content))
                self.assertEqual([i for i, char in enumerate(masked) if char == '\n'],
                                 [i for i, char in enumerate(content) if char == '\n'])
                self.assertTrue(all(new == old or new == ' ' for new, old in zip(masked, content)))
                blanked = consumer.blank_lines(content)
                self.assertEqual([len(line) for line in blanked], [len(line) for line in content.split('\n')])
                self.assertEqual([len(line) for line in consumer.prose_lines(content)],
                                 [len(line) for line in content.split('\n')])
        self.assertEqual(consumer.masked_text('[x]<!-- c -->(#a)'), '[x]' + ' ' * 10 + '(#a)')
        self.assertEqual(consumer.masked_text('[x]`c`(#a)'), '[x]   (#a)')

    def test_an_html_comment_does_not_make_block_structure(self):
        head = '# Title\n\n'
        self.assertEqual(self.structure_error(head + '#<!-- c -->Heading\n\n[x](#heading)\n'),
                         'README.md: broken local anchor: #heading')
        self.assertEqual(self.structure_error(head + '<!-- c --> ## Heading\n\n[x](#heading)\n'),
                         'README.md: broken local anchor: #heading')
        self.assertIsNone(self.structure_error(head + '<!-- c -->| a |\n'))
        self.assertIsNone(self.structure_error(head + '# A<!-- c -->B\n\n[x](#ab)\n'))
        self.assertIsNone(self.structure_error(head + '## Text <!-- c --> more\n\n[x](#text--more)\n'))

    def test_every_destination_form_consumes_escapes_before_its_terminator(self):
        """Invariant B: each form x each escaped character, a valid and a missing target."""
        forms = {
            'inline bare': lambda target: f'[x]({target})\n',
            'inline bare with a title': lambda target: f'[x]({target} "t")\n',
            'inline angle': lambda target: f'[x](<{target}>)\n',
            'inline angle with a title': lambda target: f'[x](<{target}> "t")\n',
            'reference bare': lambda target: f'[ref]: {target}\n',
            'reference bare with a title': lambda target: f'[ref]: {target} "t"\n',
            'reference angle': lambda target: f'[ref]: <{target}>\n',
            'reference angle with a title': lambda target: f'[ref]: <{target}> "t"\n',
        }
        for form, write in forms.items():
            for char in (')', '>', ']', '\\'):
                head = f'# Title\n\n<a id="hello{char}x"></a>\n\n'
                with self.subTest(form=form, escaped=char, target='valid'):
                    self.assertIsNone(self.structure_error(head + write(f'#hello\\{char}x')))
                with self.subTest(form=form, escaped=char, target='missing'):
                    self.assertEqual(self.structure_error(head + write(f'#hello\\{char}y')),
                                     f'README.md: broken local anchor: #hello{char}y')

    def test_an_angle_destination_may_hold_spaces_and_an_unescaped_parenthesis(self):
        head = '# Title\n\n<a id="a b)"></a>\n\n'
        self.assertIsNone(self.structure_error(head + '[x](<#a b)>)\n'))
        self.assertEqual(self.structure_error(head + '[x](<#a c)>)\n'),
                         'README.md: broken local anchor: #a c)')

    def test_a_thematic_break_ends_the_table(self):
        table = '# T\n\n| A |\n| - |\n| 1 |\n'
        for rule in ('---', '***', '___', '- - -', ' ***'):
            with self.subTest(rule=rule):
                self.assertEqual(self.structure_error(table + rule + '\n| orphan |\n'),
                                 'README.md:7: table row outside a table')
        self.assertIsNone(self.structure_error(table + '| 2 |\n'))

    def test_headings_inside_blockquotes_and_list_items_are_offered(self):
        head = '# Title\n\n'
        for name, body in {
            'blockquote': '> ## Quoted heading\n',
            'nested blockquote': '> > ## Quoted heading\n',
            'compact blockquote marker': '>## Quoted heading\n',
            'bullet item': '- ## Quoted heading\n',
            'numbered item': '1. ## Quoted heading\n',
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + body + '\n[x](#quoted-heading)\n'))
        self.assertEqual(self.structure_error(head + '> ## Quoted heading\n\n[x](#other)\n'),
                         'README.md: broken local anchor: #other')
        self.assertEqual(self.structure_error(head + '> text ## not a heading\n\n[x](#not-a-heading)\n'),
                         'README.md: broken local anchor: #not-a-heading')

    def test_escaped_link_syntax_is_not_a_link(self):
        head = '# Title\n\n'
        for name, body in {
            'escaped opening bracket': '\\[x](#missing)\n',
            'escaped closing bracket': '[x\\](#missing)\n',
            'escaped opening parenthesis': '[x]\\(#missing)\n',
            'escaped definition bracket': '\\[ref]: #missing\n',
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(self.structure_error(head + body))
        for name, body in {
            'escaped backslash before a link': '\\\\[x](#missing)\n',
            'escaped bracket inside the link text': '[a\\]b](#missing)\n',
            'escaped parenthesis in the target': '[x](#missing\\))\n',
        }.items():
            with self.subTest(case=name):
                self.assertRegex(self.structure_error(head + body), r'broken local anchor: #missing')

    def test_heading_slugs_follow_github_section_link_rules(self):
        slugs = {
            'A &amp; B': 'a--b',
            'A & B': 'a--b',
            'R&D &copy; 2026': 'rd--2026',
            '&lt;b&gt; tag': 'b-tag',
            'Caf&eacute; &#233; &#x41;': 'café-é-a',
            '&foo; bar &amp no semicolon': 'foo-bar-amp-no-semicolon',
            '&#128512; Smile': '-smile',
            'Über Straße': 'über-straße',
            '日本語 の 見出し': '日本語-の-見出し',
            '\U0001f680 Launch': '-launch',
            'Launch \U0001f680': 'launch-',
            '`_x_` and _y_': '_x_-and-y',
            '`a*b` **bold** *it*': 'ab-bold-it',
            '`&amp;` code': 'amp-code',
            '`` a`b `` span': 'ab-span',
            '[Link text](https://example.com/a_b) here': 'link-text-here',
            '[Ref text][ref] here': 'ref-text-here',
            '![alt text](a.png) Pic': '-pic',
            'Escaped \\_x\\_ and \\*star\\*': 'escaped-_x_-and-star',
            'snake_case and __init__': 'snake_case-and-init',
            'a < b > c': 'a--b--c',
            'See <https://example.com> and <b>bold</b>': 'see-httpsexamplecom-and-bold',
            'Dots, commas: (parens) "quotes" 1.2/3': 'dots-commas-parens-quotes-123',
            'Under_score-hyphen': 'under_score-hyphen',
            '~~gone~~ text': 'gone-text',
        }
        for text, slug in slugs.items():
            with self.subTest(heading=text):
                self.assertEqual(consumer.github_slug(text), slug)
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            target = Path(scratch) / 'README.md'
            target.write_text('# Title\n\n## A &amp; B\n\n[x](#a--b)\n', encoding='utf-8')
            consumer.structure([target])
            target.write_text('# Title\n\n## A &amp; B\n\n[x](#a-amp-b)\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                consumer.structure([target])

    def test_table_header_and_delimiter_must_have_the_same_columns(self):
        for name, body in {
            'wide header, narrow delimiter': '# T\n\n| A | B |\n| --- |\n| 1 | 2 |\n',
            'narrow header, wide delimiter': '# T\n\n| A |\n| --- | --- |\n| 1 |\n',
        }.items():
            with self.subTest(case=name):
                self.assertRegex(self.structure_error(body), r'README\.md:3: table row outside a table')
        self.assertIsNone(self.structure_error('# T\n\n| A | B |\n| --- | --- |\n| 1 |\n'))
        self.assertIsNone(self.structure_error('# T\n\nA | B\n--- | ---\n1 | 2\n'))
        self.assertIsNone(self.structure_error('# T\n\n| A \\| B | C |\n| --- | --- |\n'))

    def test_a_fenced_block_ends_the_table(self):
        body = '# T\n\n| A |\n| - |\n| 1 |\n```\ncode\n```\n| 2 |\n'
        self.assertEqual(self.structure_error(body), 'README.md:9: table row outside a table')
        body = '# T\n\n| A |\n| - |\n| 1 |\n~~~\ncode\n~~~\n\n| 2 |\n'
        self.assertEqual(self.structure_error(body), 'README.md:10: table row outside a table')
        self.assertEqual(self.structure_error('# T\n\n| A |\n| - |\n| 1 |\n<!-- c -->\n\n| 2 |\n'),
                         'README.md:8: table row outside a table')

    def test_structure_reports_only_external_links_as_not_run(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            target = Path(scratch) / 'README.md'
            target.write_text('# T\n', encoding='utf-8')
            with patch('builtins.print') as printed:
                consumer.structure([target])
        lines = [call.args[0] for call in printed.call_args_list]
        self.assertEqual([line for line in lines if line.startswith('NOT RUN')],
                         ['NOT RUN: external link availability (offline gate)'])

    def test_gate_stops_before_secret_scanner_when_patterns_missing(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / 'repo'
            root.mkdir()
            missing = root.parent / 'missing-patterns.txt'
            (root / 'project.json').write_bytes((EXAMPLE / 'project.json').read_bytes())
            (root / '.gitignore').write_bytes((EXAMPLE / '.gitignore').read_bytes())
            with patch.object(consumer, 'ROOT', root), \
                    patch.dict(os.environ, PROJECT_PRIVACY_FILE=str(missing),
                               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1'), \
                    patch('privacy.scan_files') as scanner, \
                    patch.object(consumer, 'history') as history:
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                with self.assertRaisesRegex(ValueError, 'tier 2 NOT RUN: external pattern file missing'):
                    consumer.main()
                scanner.assert_not_called()
                history.assert_not_called()

    def test_catalogue_and_structure_under_ascii_locale(self):
        env = dict(os.environ, LC_ALL='C', PYTHONUTF8='0', PYTHONCOERCECLOCALE='0')
        python = [sys.executable, '-X', 'warn_default_encoding', '-W', 'error::EncodingWarning']
        probe = """
import locale
import sys
from pathlib import Path

assert sys.flags.utf8_mode == 0
assert locale.getencoding() in {'ANSI_X3.4-1968', 'US-ASCII', 'ASCII'}
sys.path.insert(0, sys.argv[1])
import check
path = Path(sys.argv[2])
check.ROOT = path.parent
try:
    check.structure([path])
except ValueError as error:
    assert str(error) == 'README.md: trailing whitespace', str(error)
else:
    raise AssertionError('structure skipped a UTF-8 file')
"""
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'README.md'
            path.write_text('# Caf\u00e9 \n', encoding='utf-8')
            # The template source renders PLAYBOOK.md; the copies are consumers.
            for root, catalogue_args in ((ROOT, ['--playbook']), (FIXED, []), (EXAMPLE, [])):
                for args in (['tools/catalogue.py', '--check', *catalogue_args],
                             ['-c', probe, str(root / 'tools'), str(path)]):
                    with self.subTest(root=root.name, command=args[0]):
                        result = subprocess.run(python + args, cwd=root, env=env,
                                                capture_output=True, encoding='utf-8')
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_default_pattern_path_uses_a_valid_project_name_or_checkout_name(self):
        for root in (ROOT, FIXED, EXAMPLE):
            spec = importlib.util.spec_from_file_location('checked_privacy', root / 'tools/privacy.py')
            privacy = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(privacy)
            with tempfile.TemporaryDirectory() as scratch, \
                    patch.dict(os.environ, HOME='/home/you', PROJECT_PRIVACY_FILE='',
                               MUSTERTROL_PRIVACY_FILE='/old/location'):
                for name in ('example-checkout', 'renamed-worktree'):
                    checkout = Path(scratch) / name
                    checkout.mkdir()
                    project = checkout / 'project.json'
                    with self.subTest(copy=root, checkout=name):
                        fallback = Path('/home/you/.config') / name / 'personal-patterns.txt'
                        self.assertEqual(privacy.pattern_path(checkout), fallback)
                        project.write_text('{}', encoding='utf-8')
                        self.assertEqual(privacy.pattern_path(checkout), fallback)
                        project.write_text('{"name": "Example_1.2-project"}', encoding='utf-8')
                        self.assertEqual(privacy.pattern_path(checkout),
                                         Path('/home/you/.config/Example_1.2-project/personal-patterns.txt'))
                        with patch.dict(os.environ, PROJECT_PRIVACY_FILE='~/separate/rules.txt'):
                            self.assertEqual(privacy.pattern_path(checkout), Path('/home/you/separate/rules.txt'))

    def test_default_pattern_path_refuses_invalid_project_and_checkout_names(self):
        for root in (ROOT, FIXED, EXAMPLE):
            spec = importlib.util.spec_from_file_location('checked_privacy', root / 'tools/privacy.py')
            privacy = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(privacy)
            with tempfile.TemporaryDirectory() as scratch, patch.dict(os.environ, PROJECT_PRIVACY_FILE=''):
                checkout = Path(scratch) / '.unsafe-checkout'
                checkout.mkdir()
                project = checkout / 'project.json'
                with self.subTest(copy=root), self.assertRaisesRegex(ValueError, 'checkout directory name'):
                    privacy.pattern_path(checkout)
                for name in ('../x', 'one/two', 'one\\two', 42, None, '', '.hidden'):
                    with self.subTest(copy=root, name=name):
                        project.write_text(json.dumps({'name': name}), encoding='utf-8')
                        with self.assertRaisesRegex(ValueError, 'project.json name'):
                            privacy.pattern_path(checkout)
                for body in ('[', '[]'):
                    with self.subTest(copy=root, body=body):
                        project.write_text(body, encoding='utf-8')
                        with self.assertRaisesRegex(ValueError, 'project.json.*object'):
                            privacy.pattern_path(checkout)

    def test_metadata_sources_spell_bom_as_an_escape(self):
        paths = [root / 'tools/metadata_images.py' for root in (ROOT, FIXED, EXAMPLE)]
        paths.append(ROOT / 'tests/test_metadata_images.py')
        for path in paths:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertEqual(path.read_bytes().count(BOM_UTF8), 0)

    def test_requirements_rows_form_one_table(self):
        lines = (ROOT / 'docs/reference/requirements.md').read_text(encoding='utf-8').splitlines()
        rows = [number for number, line in enumerate(lines) if line.startswith('|')]
        self.assertEqual(rows, list(range(rows[0], rows[-1] + 1)))

    def test_metadata_check_runs_before_privacy_scan(self):
        # A PNG's software note trips both checks; the metadata fix line names
        # the cause, so it must come first.
        calls = []
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "public"}', encoding='utf-8')
            with patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'validate'), \
                    patch.object(consumer, 'required_ignores'), patch.object(consumer, 'structure'), \
                    patch.object(consumer, 'instruction_check'), patch.object(consumer, 'warn_ignored') as warned, \
                    patch.object(consumer, 'pattern_path'), \
                    patch.object(consumer, 'metadata_check', side_effect=lambda *a, **k: calls.append('metadata')), \
                    patch.object(consumer, 'scan', side_effect=ValueError('stop')):
                with self.assertRaisesRegex(ValueError, 'stop'):
                    consumer.main()
        self.assertEqual(calls, ['metadata'])
        warned.assert_called_once_with(Path(scratch))


class RequiredIgnoreTests(unittest.TestCase):
    def setUp(self):
        isolated = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull,
                              GIT_CONFIG_SYSTEM=os.devnull)
        isolated.start()
        self.addCleanup(isolated.stop)

    def check(self, body, nested=None):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=scratch, check=True,
                           capture_output=True)
            if body is not None:
                (Path(scratch) / '.gitignore').write_text(body, encoding='utf-8')
            for name, content in (nested or {}).items():
                path = Path(scratch) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
            consumer.required_ignores()

    def test_each_missing_rule_is_named(self):
        for required in consumer.REQUIRED_IGNORES:
            body = '\n'.join(line for line in consumer.REQUIRED_IGNORES if line != required) + '\n'
            with self.subTest(required=required), self.assertRaises(ValueError) as caught:
                self.check(body)
            self.assertIn('missing required line: ' + required, str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            self.check(None)
        for required in consumer.REQUIRED_IGNORES:
            self.assertIn('missing required line: ' + required, str(caught.exception))

    def test_tailored_rules_and_unrelated_exceptions_pass(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for extra in ('', '.venv/\nnode_modules/\ntarget/\ndist/\n', '!README.md\n!docs/*.md\n![[:digit:]].md\n',
                      '#!.tools/\n\\!.tools/\n'):
            self.check(starter + extra)

    def test_negations_cannot_reopen_protected_names(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for pattern, required in (('!.tools/', '.tools/'), ('!nested/.cache/', '.cache/'),
                                  ('!.env', '.env'), ('![^x]env', '.env'),
                                  ('![[:punct:]]env', '.env'), ('![a[:punct:]]env', '.env'), ('!__pycache__/', '__pycache__/'),
                                  ('!*.pyc', '*.pyc'), ('!specific.pyc', '*.pyc'),
                                  ('!*.py[c]', '*.pyc'), ('!?.pyc/', '*.pyc'),
                                  ('!.t?p/', '.tmp/'), ('!.tmp/', '.tmp/'), ('!*', '.env'),
                                  ('!**/*', '.env')):
            with self.subTest(pattern=pattern):
                with self.assertRaises(ValueError) as caught:
                    self.check(starter + pattern + '\n')
                self.assertIn('negation can re-include required line: ' + required, str(caught.exception))

    def test_earlier_negation_is_overridden_by_required_rule(self):
        self.check('!*\n' + '\n'.join(consumer.REQUIRED_IGNORES) + '\n')

    def test_gate_refuses_missing_ignores_before_scanning(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "private"}', encoding='utf-8')
            with patch.object(consumer, 'validate'), patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'scan') as scan:
                with self.assertRaisesRegex(ValueError, 'missing required line'):
                    consumer.main()
                scan.assert_not_called()

    def test_tool_copies_share_ignore_logic(self):
        root = FIXED.parents[1]
        fixed = (FIXED / 'tools/check.py').read_text(encoding='utf-8')
        start = fixed.index('# These six starter rules')
        end = fixed.index('def structure(files):')
        for name in ('tools/check.py', 'examples/integer-total/tools/check.py'):
            text = (root / name).read_text(encoding='utf-8')
            self.assertIn(fixed[start:end], text)

    def test_nested_negations_name_the_file_and_line(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for name in ('sub/.gitignore', 'sub/deeper/.gitignore'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name + ':2:.*negation'):
                self.check(starter, {name: '# local exception\n!.env\n'})

    def test_git_line_endings_bom_and_trailing_spaces(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for body in ('\ufeff' + starter, starter.replace('\n', '\r\n'),
                     starter.replace('\n', '   \n')):
            with self.subTest(body=repr(body)):
                self.check(body)
        with self.assertRaisesRegex(ValueError, 'missing required line: .env'):
            self.check(starter.replace('.env\n', '#\x0c.env\n'))
        with self.assertRaisesRegex(ValueError, 'missing required line: .env'):
            self.check(starter.replace('.env\n', '.env\\ \n'))

    def test_double_star_required_lines_and_safe_env_example(self):
        self.check('\n'.join('**/' + rule for rule in consumer.REQUIRED_IGNORES) +
                   '\n.env.*\n!.env.example\n')

    def test_invalid_negation_is_a_named_failure(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        with self.assertRaisesRegex(ValueError, r'.gitignore:7: invalid pattern'):
            self.check(starter + '![[:digit:]z-a]env\n')

    def test_parser_matches_real_git_review_inputs(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = [
            (starter, {'sub/.gitignore': '!.env\n'}, 'sub/.env', False),
            (starter + '![' + '\\' + '].]env\n', {}, '.env', False),
            (starter.replace('.env\n', '#\x0c.env\n'), {}, '.env', False),
            ('\ufeff' + starter, {}, '.env', True),
            (starter.replace('\n', '   \n'), {}, '.env', True),
            (starter.replace('.env\n', '**/.env\n'), {}, 'sub/.env', True),
            (starter.replace('.env\n', '.env\\ \n'), {}, '.env', False),
            (starter + '.env.*\n!.env.example\n', {}, '.env.example', False),
            (starter + '![/.]env\n', {}, '.env', False),
            (starter + '![.-/]env\n', {}, '.env', False),
            (starter + '!sub/[.-/]env\n', {}, 'sub/.env', False),
            (starter + '![[:.]env\n', {}, '.env', False),
            (starter + '![.[:foo]env\n', {}, '.env', False),
            (starter + '![[:foo]bar:]baz\n', {}, '.env', True),
            (starter + '![[:.]env:]\n', {}, '.env', True),
            (starter + '![--.]env\n', {}, '.env', False),
            (starter + r'!sub\/.env' + '\n', {}, 'sub/.env', False),
            (starter + r'!sub\/[.-/]env' + '\n', {}, 'sub/.env', False),
            (starter + r'![\/.]env' + '\n', {}, '.env', False),
        ]
        for body, nested, target, ignored in cases:
            with self.subTest(target=target, body=repr(body)), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root, check=True,
                               capture_output=True)
                (root / '.gitignore').write_text(body, encoding='utf-8')
                for name, text in nested.items():
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding='utf-8')
                path = root / target
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                result = subprocess.run(['git', 'check-ignore', '-q', '--', target], cwd=root,
                                        capture_output=True, env=git_isolation.fixture_env())
                self.assertIn(result.returncode, (0, 1), result.stderr)
                self.assertEqual(result.returncode == 0, ignored)
                if ignored or target.endswith('.example'):
                    self.check(body, nested)
                else:
                    with self.assertRaises(ValueError):
                        self.check(body, nested)

    def test_git_reads_ignored_ignore_files_in_visible_directories(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = (
            ('untracked', '', '!.env\n', False),
            ('tracked', '', '!.env\n', True),
            ('star', '', '*\n!.env\n', False),
            ('root-ignored', 'sub/.gitignore\n', '!.env\n', False),
            ('self-ignored', '', '.gitignore\n!.env\n', False),
        )
        for label, extra, nested, tracked in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter + extra, encoding='utf-8')
                (root / 'sub').mkdir()
                ignore = root / 'sub/.gitignore'
                ignore.write_text(nested, encoding='utf-8')
                (root / 'sub/.env').touch()
                if tracked:
                    subprocess.run(['git', 'add', '--', 'sub/.gitignore'], cwd=root,
                                   check=True, capture_output=True)
                result = subprocess.run(['git', 'check-ignore', '-q', '--', 'sub/.env'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 1, result.stderr)
                files = consumer.source_files(root)
                if label in ('star', 'root-ignored', 'self-ignored'):
                    self.assertNotIn(ignore, files)
                line = nested.count('\n')
                with self.assertRaisesRegex(ValueError, f'sub/.gitignore:{line}:.*negation'):
                    consumer.required_ignores()

    def test_git_ignored_directories_are_not_descended(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                           check=True, capture_output=True)
            names = ('.venv', 'node_modules', 'tracked', 'ignored')
            for name in names:
                (root / name / 'deeper').mkdir(parents=True)
                (root / name / '.gitignore').write_text('!.env\n', encoding='utf-8')
                (root / name / 'deeper/.gitignore').write_bytes(b'!.env\0x\n')
                (root / name / '.env').touch()
            subprocess.run(['git', 'add', '--', 'tracked/.gitignore'], cwd=root,
                           check=True, capture_output=True)
            (root / '.gitignore').write_text(starter +
                                           ''.join(name + '/\n' for name in names), encoding='utf-8')
            for name in names:
                result = subprocess.run(['git', 'check-ignore', '-q', '--', name + '/.env'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            iterdir = Path.iterdir

            def visible_only(path):
                self.assertNotIn(path.name, names, 'descended into an ignored directory')
                return iterdir(path)

            with patch.object(Path, 'iterdir', visible_only):
                consumer.required_ignores()

    def test_colon_directory_probes_are_literal(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = ((':x', '/x\n', False), (':x', '/:x\n', True),
                 (':!y', '/y\n', False), (':!y', '/:!y\n', True))
        for name, extra, ignored in cases:
            with self.subTest(name=name, extra=extra), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter + extra, encoding='utf-8')
                (root / name).mkdir()
                (root / name / '.gitignore').write_text('!.env\n', encoding='utf-8')
                result = subprocess.run(['git', 'check-ignore', '-q', '--', './' + name],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0 if ignored else 1, result.stderr)
                if ignored:
                    consumer.required_ignores()
                else:
                    with self.assertRaisesRegex(ValueError, name + r'/.gitignore:1:.*negation'):
                        consumer.required_ignores()

    def test_local_excludes_do_not_hide_repository_ignores(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for source in ('info/exclude', 'core.excludesFile'):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as scratch:
                base = Path(scratch)
                root = base / 'repo'
                root.mkdir()
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter, encoding='utf-8')
                (root / 'sub').mkdir()
                (root / 'sub/.gitignore').write_text('!.env\n', encoding='utf-8')
                if source == 'info/exclude':
                    (root / '.git/info').mkdir(exist_ok=True)
                    (root / '.git/info/exclude').write_text('sub/\n', encoding='utf-8')
                else:
                    excludes = base / 'excludes'
                    excludes.write_text('sub/\n', encoding='utf-8')
                    subprocess.run(['git', 'config', '--local', 'core.excludesFile', str(excludes)],
                                   cwd=root, check=True, capture_output=True)
                result = subprocess.run(['git', 'check-ignore', '-q', '--', './sub'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                with patch.object(consumer, 'ROOT', root), \
                        self.assertRaisesRegex(ValueError, r'sub/.gitignore:1:.*negation'):
                    consumer.required_ignores()

    def test_nested_git_repositories_are_not_descended(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for separate in (False, True):
            with self.subTest(separate_git_dir=separate), tempfile.TemporaryDirectory() as scratch:
                base = Path(scratch)
                root = base / 'repo'
                root.mkdir()
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter, encoding='utf-8')
                vendor = root / 'vendor'
                vendor.mkdir()
                args = ['git', 'init', '-b', 'vendor-task']
                if separate:
                    args.append('--separate-git-dir=' + str(base / 'vendor-git'))
                subprocess.run(args, cwd=vendor, check=True, capture_output=True)
                (vendor / '.gitignore').write_text('!.env\n', encoding='utf-8')
                iterdir = Path.iterdir

                def outer_only(path):
                    self.assertNotEqual(path, vendor, 'descended into a nested Git repository')
                    return iterdir(path)

                with patch.object(consumer, 'ROOT', root), patch.object(Path, 'iterdir', outer_only):
                    consumer.required_ignores()

    def test_invalid_git_markers_do_not_hide_repository_ignores(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for directory in (False, True):
            with self.subTest(directory=directory), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter, encoding='utf-8')
                (root / 'sub').mkdir()
                marker = root / 'sub/.git'
                if directory:
                    marker.mkdir()
                else:
                    marker.write_text('not a Git directory\n', encoding='utf-8')
                (root / 'sub/.gitignore').write_text('!.env\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, r'sub/.gitignore:1:.*negation'):
                    consumer.required_ignores()

    def test_check_ignore_errors_fail_closed(self):
        run = subprocess.run

        def fail_probe(args, **kwargs):
            if 'check-ignore' in args:
                return subprocess.CompletedProcess(args, 128, b'', b'synthetic Git failure')
            return run(args, **kwargs)

        with patch.object(consumer.subprocess, 'run', side_effect=fail_probe), \
                self.assertRaisesRegex(ValueError, 'cannot determine ignored directories with Git'):
            self.check('\n'.join(consumer.REQUIRED_IGNORES) + '\n', {'sub/.gitignore': ''})

    def test_double_hyphen_brackets_do_not_warn(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for pattern, error in (('![--.]env', 'negation can re-include required line: .env'),
                               ('![a--z]env', 'invalid pattern in ignore negation')):
            with self.subTest(pattern=pattern), warnings.catch_warnings():
                warnings.simplefilter('error', FutureWarning)
                consumer.re.purge()
                with self.assertRaisesRegex(ValueError, error):
                    self.check(starter + pattern + '\n')

    def test_nul_in_any_checked_ignore_file_is_named(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = (
            (starter + '!.env\0x\n', {}, '.gitignore'),
            (starter + '# comment\0\n', {}, '.gitignore'),
            (starter, {'sub/.gitignore': '.gitignore\n!.env\0x\n'}, 'sub/.gitignore'),
        )
        for body, nested, name in cases:
            with self.subTest(name=name):
                with self.assertRaises(ValueError) as caught:
                    self.check(body, nested)
                self.assertIn(name, str(caught.exception))
                self.assertIn('NUL byte', str(caught.exception))
                self.assertEqual(str(caught.exception).splitlines(), [name + ': NUL byte in ignore file'])

    def test_ineffective_parent_exception_remains_conservative(self):
        with self.assertRaisesRegex(ValueError, 'negation'):
            self.check('\n'.join(consumer.REQUIRED_IGNORES) + '\ndocs/\n!docs/.env\n')


class ShippedGateTests(unittest.TestCase):
    """The shipped gate stays consumer-only; no fixed-tree file selects a stage."""

    def environment(self, patterns):
        return git_isolation.fixture_env(
            GIT_AUTHOR_NAME='Example Agent', GIT_AUTHOR_EMAIL='person@example.com',
            GIT_COMMITTER_NAME='Example Agent', GIT_COMMITTER_EMAIL='person@example.com',
            PYTHONDONTWRITEBYTECODE='1', PROJECT_PRIVACY_FILE=str(patterns))

    def test_canonical_gate_has_no_development_path(self):
        source = (FIXED / 'tools/check.py').read_text(encoding='utf-8')
        for token in ('--development', 'is_template_source', 'development='):
            self.assertNotIn(token, source)
        self.assertNotIn('development', inspect.signature(consumer.main).parameters)
        for name in ('tools/check.py', 'examples/integer-total/tools/check.py'):
            self.assertEqual((ROOT / name).read_bytes(), (FIXED / 'tools/check.py').read_bytes())

    def test_a_fixed_tree_file_cannot_unlock_another_stage(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = Path(scratch) / 'consumer'
            shutil.copytree(FIXED, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            # A consumer that carries a fixed-tree file must not gain a mode.
            (repo / 'template').mkdir()
            (repo / 'template/manifest.json').write_text('{}\n', encoding='utf-8')
            (repo / 'project.json').write_text(
                json.dumps({'maturity': 1, 'visibility': 'private'}), encoding='utf-8')
            env = self.environment(Path(scratch) / 'missing-patterns.txt')
            subprocess.run(['git', 'init', '-b', 'consumer-task'], cwd=repo, env=env,
                           check=True, capture_output=True)
            refused = subprocess.run([sys.executable, 'tools/check.py', '--development'],
                                     cwd=repo, env=env, capture_output=True, encoding='utf-8')
            self.assertEqual(refused.stdout.strip(), 'FAIL: usage: check.py [--pre-push]')
            self.assertEqual(refused.returncode, 1)
            gate = subprocess.run([sys.executable, 'tools/check.py'], cwd=repo, env=env,
                                  capture_output=True, encoding='utf-8')
            self.assertEqual(gate.stdout.strip(),
                             'FAIL: missing or invalid kickoff answer: profile')
            self.assertEqual(gate.returncode, 1)
