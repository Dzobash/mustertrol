"""One failing case per ADR checker rule, plus the real repositories passing."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / 'template/files'
EXAMPLE = ROOT / 'examples/integer-total'
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('adr_index', FIXED / 'tools/adr_index.py')
adr_index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adr_index)
import policy


def adr(number, title='A decision', status='Accepted', metadata=None, links=(),
        sections=('Context', 'Decision')):
    lines = ['# ' + number + ': ' + title, '',
             'Status: ' + status + (' (' + metadata + ')' if metadata else '')]
    lines += list(links)
    lines.append('')
    body = ''.join('## ' + section + '\n\nSome text.\n\n' for section in sections)
    return '\n'.join(lines) + '\n' + body


def index_of(names):
    return '# Decisions\n\n' + ''.join('- [ADR ' + n[:4] + '](' + n + ')\n' for n in names)


class AdrRepo:
    """A synthetic docs/adr tree in a temporary directory."""

    def __init__(self, scratch, adrs, readme=None, config=None, view=None):
        self.root = Path(scratch) / 'repo'
        directory = self.root / 'docs/adr'
        directory.mkdir(parents=True)
        for name, text in adrs.items():
            (directory / name).write_text(text, encoding='utf-8')
        (directory / 'README.md').write_text(
            index_of(adrs) if readme is None else readme, encoding='utf-8')
        (directory / 'template.md').write_text('# NNNN: One decision\n', encoding='utf-8')
        if view is not None:
            (directory / 'decisions-in-force.md').write_text(view, encoding='utf-8')
        self.config = config or {}

    def problems(self):
        return adr_index.problems(self.root, self.config)


class NamingTests(unittest.TestCase):
    def test_numbered_adr_must_be_named_nnnn_slug(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001'), 'notes.md': adr('0002')},
                           readme=index_of(['0001-good.md']))
            problems = repo.problems()
            self.assertTrue(any(p.startswith('docs/adr/notes.md:') and 'NNNN-slug.md' in p
                                for p in problems), problems)
            # README.md and template.md stay exempt from the naming rule.
            self.assertFalse(any(p.startswith('docs/adr/README.md:') or p.startswith('docs/adr/template.md:')
                                 for p in problems), problems)

    def test_title_number_must_match_the_file_name(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0002')})
            self.assertTrue(any('does not match the file name' in p for p in repo.problems()))


class IndexTests(unittest.TestCase):
    def test_index_and_files_must_agree(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001'), '0002-other.md': adr('0002')},
                           readme=index_of(['0001-good.md']))
            problems = repo.problems()
            self.assertTrue(any('0002-other.md' in p and 'not listed in the index' in p
                                for p in problems), problems)
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')},
                           readme=index_of(['0001-good.md', '0009-ghost.md']))
            problems = repo.problems()
            self.assertTrue(any('0009-ghost.md' in p and 'no such ADR file' in p for p in problems),
                            problems)


class StatusTests(unittest.TestCase):
    def test_status_keyword_must_be_valid(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Approved')})
            self.assertTrue(any('Status must be one of' in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='accepted')})
            self.assertTrue(any('Status must be one of' in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', metadata='owner, 2026-12-02')})
            self.assertEqual(repo.problems(), [])


class LinkTests(unittest.TestCase):
    def test_supersession_link_must_be_reciprocal(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {
                '0001-good.md': adr('0001', links=('Supersedes: 0002',)),
                '0002-other.md': adr('0002'),
            })
            problems = repo.problems()
            self.assertTrue(any('0001-good.md' in p and 'Supersedes 0002' in p
                                and 'reciprocal' in p for p in problems), problems)
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {
                '0001-good.md': adr('0001'),
                '0002-other.md': adr('0002', links=('Superseded-by: 0001',)),
            })
            problems = repo.problems()
            self.assertTrue(any('0002-other.md' in p and 'Superseded-by 0001' in p
                                and 'reciprocal' in p for p in problems), problems)

    def test_link_targets_must_exist_and_superseded_needs_a_link(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', links=('Supersedes: 0099',))})
            self.assertTrue(any('does not match any ADR file' in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Superseded')})
            self.assertTrue(any('needs a Superseded-by line' in p for p in repo.problems()))

    def test_amends_is_one_directional(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {
                '0001-good.md': adr('0001'),
                '0002-other.md': adr('0002', links=('Amends: 0001',)),
            })
            self.assertEqual(repo.problems(), [])


class SectionTests(unittest.TestCase):
    def test_required_section_must_be_present(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', sections=('Context',))})
            self.assertTrue(any("missing required section 'Decision'" in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', sections=('Context and evidence',
                                                                          'Decision: the choice'))})
            self.assertEqual(repo.problems(), [])


class ReferenceTests(unittest.TestCase):
    def test_project_json_reference_must_exist_and_be_accepted(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')},
                           config={'published_blobs_adr': 'docs/adr/0009-ghost.md'})
            self.assertTrue(any('published_blobs_adr' in p and 'does not name an existing ADR' in p
                                for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Proposed')},
                           config={'tier3_adr': 'docs/adr/0001-good.md'})
            self.assertTrue(any('tier3_adr' in p and 'not Accepted' in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')},
                           config={'metadata_adr': 'docs/adr/0001-good.md'})
            self.assertEqual(repo.problems(), [])

    def test_policy_adr_references_validates_shape(self):
        self.assertEqual(policy.adr_references({'tier3_adr': None}), {})
        self.assertEqual(policy.adr_references({'metadata_adr': 'docs/adr/0001-a.md'}),
                         {'metadata_adr': 'docs/adr/0001-a.md'})
        for bad in ('/etc/passwd', 'docs/adr/x.txt', 'docs/adr/../a.md', 'adr/0001-a.md'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                policy.adr_references({'tier3_adr': bad})


class ViewTests(unittest.TestCase):
    def test_stale_view_fails_and_write_regenerates_it(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')}, view='# Decisions in force\n\nwrong\n')
            self.assertTrue(any('stale' in p for p in repo.problems()))
            adr_index.write_view(repo.root)
            self.assertEqual(repo.problems(), [])
            view = (repo.root / 'docs/adr/decisions-in-force.md').read_text(encoding='utf-8')
            self.assertEqual(view, adr_index.render_view(adr_index.collect(repo.root)[0]))

    def test_view_lists_only_accepted_newest_first(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {
                '0001-old.md': adr('0001', status='Superseded', links=('Superseded-by: 0003',)),
                '0002-mid.md': adr('0002', status='Withdrawn'),
                '0003-new.md': adr('0003', links=('Supersedes: 0001',)),
            })
            self.assertEqual(repo.problems(), [])
            view = adr_index.render_view(adr_index.collect(repo.root)[0])
            self.assertIn('- [0003: A decision](0003-new.md)', view)
            self.assertNotIn('0001-old.md', view)
            self.assertNotIn('0002-mid.md', view)

    def test_absent_view_is_reported_not_run_not_a_failure(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')})
            self.assertEqual(repo.problems(), [])
            adr_index.check(repo.root, {})


class HeaderParseTests(unittest.TestCase):
    def test_malformed_headers_are_named(self):
        cases = [
            ('# 0001: t\n\nStatus: Accepted\nSupersedes: ADR 0002\n\n## Context\n', 'header lines after Status'),
            ('# 0001: t\nStatus: Accepted\n\n## Context\n', 'blank line after the title'),
            ('# 0001: t\n\nStatus: Accepted\nSupersedes: 0002\nSupersedes: 0003\n\n## Context\n', 'duplicate'),
            ('# 0001: t\n\nStatus: Accepted\nSupersedes: 0002, 0002\n\n## Context\n', 'repeated ADR number'),
            ('# 0001: t\n\nStatus: Accepted\nSupersedes: 0002', 'blank line after the header'),
        ]
        for text, cause in cases:
            with self.subTest(cause=cause), tempfile.TemporaryDirectory() as scratch:
                repo = AdrRepo(scratch, {'0001-good.md': text})
                self.assertTrue(any(cause in p for p in repo.problems()), (cause, repo.problems()))


class RealRepoTests(unittest.TestCase):
    def test_stage_without_adr_tree_reports_not_run(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / 'repo'
            (root / 'tools').mkdir(parents=True)
            adr_index.check(root, {}, files=[root / 'tools/check.py'])

    def test_stage_with_adr_tree_runs_the_check(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Bogus')})
            files = [p for p in repo.root.rglob('*') if p.is_file()]
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, {}, files=files)

    def test_root_and_example_repositories_pass(self):
        for root in (ROOT, EXAMPLE):
            with self.subTest(root=root.name):
                config = json.loads((root / 'project.json').read_text(encoding='utf-8'))
                self.assertEqual(adr_index.problems(root, config), [])
                entries, errors = adr_index.collect(root)
                self.assertEqual(errors, [])
                view = (root / 'docs/adr/decisions-in-force.md').read_text(encoding='utf-8')
                self.assertEqual(view, adr_index.render_view(entries))

    def test_check_stage_raises_on_problems(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Bogus')})
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, {})


if __name__ == '__main__':
    unittest.main()
