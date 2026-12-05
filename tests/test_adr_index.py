"""One failing case per ADR checker rule, plus the real repositories passing."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / 'template/files'
EXAMPLE = ROOT / 'examples/integer-total'
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('adr_index', FIXED / 'tools/adr_index.py')
adr_index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adr_index)
import policy


def adr(number, title='A decision', status='Accepted', metadata=None, links=(),
        sections=('Context', 'Decision', 'Rejected options', 'Consequences')):
    lines = ['# ' + number + ': ' + title, '',
             'Status: ' + status + (' (' + metadata + ')' if metadata else '')]
    lines += list(links)
    lines.append('')
    body = ''.join('## ' + section + '\n\nSome text.\n\n' for section in sections)
    return '\n'.join(lines) + '\n' + body


def index_of(names):
    return '# Decisions\n\n' + ''.join('- [ADR ' + n[:4] + '](' + n + ') — retained scope\n' for n in names)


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
        if view is None:
            entries, _ = adr_index.collect(self.root)
            view = adr_index.render_view(entries, (directory / 'README.md').read_text(encoding='utf-8'))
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
                                                                          'Decision: the choice', 'Alternatives', 'Consequences'))})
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
            self.assertEqual(view, adr_index.render_view(adr_index.collect(repo.root)[0], (repo.root / 'docs/adr/README.md').read_text(encoding='utf-8')))

    def test_view_lists_only_accepted_newest_first(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {
                '0001-old.md': adr('0001', status='Superseded', links=('Superseded-by: 0003',)),
                '0002-mid.md': adr('0002', status='Withdrawn'),
                '0003-new.md': adr('0003', links=('Supersedes: 0001',)),
            })
            self.assertEqual(repo.problems(), [])
            view = adr_index.render_view(adr_index.collect(repo.root)[0], (repo.root / 'docs/adr/README.md').read_text(encoding='utf-8'))
            self.assertIn('- [0003: A decision](0003-new.md)', view)
            self.assertNotIn('0001-old.md', view)
            self.assertNotIn('0002-mid.md', view)

    def test_absent_view_fails(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')})
            (repo.root / 'docs/adr/decisions-in-force.md').unlink()
            self.assertTrue(any('view is missing' in p for p in repo.problems()))
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, {})


class ReviewRegressionTests(unittest.TestCase):
    def test_gate_respects_eligible_paths_and_full_reference(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Proposed')})
            target = repo.root / 'docs/adr/0001-good.md'
            files = [p for p in (repo.root / 'docs/adr').iterdir() if p != target]
            config = {'tier3_adr': 'docs/adr/0001-good.md'}
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, config, files=[])
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, config, files=files)
            self.assertTrue(any('does not name an existing ADR' in p for p in
                                adr_index.problems(repo.root, {'tier3_adr': 'docs/adr/absent/0001-good.md'})))

    def test_all_roles_and_fenced_headings(self):
        for missing in ('Rejected options', 'Consequences'):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as scratch:
                sections = [x for x in ('Context', 'Decision', 'Rejected options', 'Consequences') if x != missing]
                repo = AdrRepo(scratch, {'0001-good.md': adr('0001', sections=sections)})
                self.assertTrue(any('missing required section' in p for p in repo.problems()))
        with tempfile.TemporaryDirectory() as scratch:
            text = adr('0001', sections=('Context', 'Rejected options', 'Consequences')) + '\n```md\n## Decision\n```\n'
            repo = AdrRepo(scratch, {'0001-good.md': text})
            self.assertTrue(any("missing required section 'Decision'" in p for p in repo.problems()))

    def test_symlink_boundaries_stop_reads_and_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch); outside = base / 'outside'; outside.mkdir()
            (outside / 'adr').mkdir()
            root = base / 'repo'; root.mkdir(); (root / 'docs').symlink_to(outside, target_is_directory=True)
            for call in (lambda: adr_index.problems(root, {}), lambda: adr_index.write_view(root)):
                with self.assertRaises(ValueError): call()
            self.assertFalse((outside / 'adr/decisions-in-force.md').exists())
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001')})
            path = repo.root / 'docs/adr/0001-good.md'; path.unlink(); path.symlink_to('/nonexistent')
            for call in (repo.problems, lambda: adr_index.write_view(repo.root)):
                with self.assertRaises(ValueError): call()

    def test_scanner_chain_uses_current_and_retained_scope(self):
        readme = (ROOT / 'docs/adr/README.md').read_text(encoding='utf-8')
        entries, _ = adr_index.collect(ROOT)
        view = adr_index.render_view(entries, readme)
        self.assertIn('[ADR 0034 retained scope](0034-betterleaks-v1-10-1-and-personal-rules.md) — Betterleaks v1.10.1 pin retained', view)
        self.assertIn('[ADR 0031 retained scope](0031-betterleaks-new-maintenance-flag.md) — Pin superseded by 0034; known detection limit and update triggers retained', view)
        scanner_line = next(line for line in view.splitlines() if '[ADR 0031 retained scope]' in line)
        self.assertIn('current [ADR 0034](0034-betterleaks-v1-10-1-and-personal-rules.md) — Betterleaks v1.10.1 pin retained', scanner_line)
        self.assertNotIn('[0031: Use upstream Betterleaks v1.10.0', view)

    @staticmethod
    def _adr_body(text, header_links):
        lines = text.splitlines(keepends=True)
        i = 3
        if header_links:
            while i < len(lines) and lines[i].strip():
                i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
        return ''.join(lines[i:])

    def _strip_approved_historical_notes(self, name, current):
        # The owner withdrew ADR 0025 on 2026-12-02; that change appended one
        # dated line to its status note without altering any existing text.
        adr_0025_note = '\nThe owner withdrew this proposal on 2026-12-02.\n'
        # Issue #15 appended one dated note to ADR 0043 clarifying that since
        # #14 new scanner findings go to GitHub issues (security via SECURITY.md)
        # without altering any existing text.
        adr_0043_note = (
            '\n## Consequences note (2026-12-04, GitHub issues #14 and #15)\n'
            '\n'
            'The line above stating that new scanner findings "go to known issues" reflects\n'
            'the pre-roadmap workflow. Since GitHub issue #14, new non-security scanner\n'
            'findings are tracked as public GitHub issues (with `backlog` issues listed in\n'
            '[known issues](../reference/known-issues.md) while open), and security findings\n'
            'go through private reporting ([SECURITY.md](../../SECURITY.md)), never public\n'
            'issues. GitHub issue #15 enforces the scanner stop in `AGENTS.md`,\n'
            '`tools/scope_guard.py`, `.github/workflows/scope-guard.yml` and `make merge`.\n'
        )
        # ADR 0056 (issue #11) appended three dated supersession notes to ADR 0053,
        # and issue #24 appended one dated note on 2026-12-03 recording
        # HISTORY_REAL_SCANNER in CI and the samples-python-3-11 job, all without
        # altering any existing text.
        adr_0053_notes = (
            '\nNote (2026-12-03, [ADR 0059](0059-head-bound-merge-command.md)): the subject\n'
            'replacement above is superseded in stated scope. CI now keeps GitHub\'s merge\n'
            'candidate unmodified and lints the event\'s base and head instead, so the\n'
            'tested commit is the one GitHub built.\n',
            '\nNote (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)):\n'
            '"`main` has no branch protection" above is superseded in stated scope: a\n'
            'pull request is required, merging is squash-only with a Conventional title\n'
            'equal to one branch commit\'s subject, and the owner applies and verifies\n'
            'those settings.\n',
            '\nNote (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)):\n'
            '"Merge commits on `main` must keep Conventional subjects ... or\n'
            'rebase-merge" above is superseded in stated scope: merging is squash-only,\n'
            'the pull request title (a Conventional subject equal to one branch commit\'s\n'
            'subject) is the default squash commit subject, and the branch commit messages\n'
            'are the default body (kept unedited by the merger). Dependabot keeps the `ci`\n'
            'prefix.\n',
            '- Note (2026-12-02, [ADR 0056](0056-squash-only-prs-with-title-check.md)): the\n'
            '  default-merge subject handling in the previous bullet is superseded in\n'
            '  stated scope by squash-only merging with the pull request title as the\n'
            '  default commit subject and branch commit messages as the default body (kept\n'
            '  unedited by the merger); its rename-and-force-push precedent stays the\n'
            '  recorded recovery route for a bad subject already on `main`.\n',
            '\n## Note (2026-12-03, real-scanner CI wiring and Python 3.11 sample job)\n'
            '\n'
            'Issue #24 extended `.github/workflows/check.yml` without adding new\n'
            'third-party actions (both jobs reuse the SHA-pinned `actions/checkout` and\n'
            '`actions/setup-python` commits recorded above):\n'
            '\n'
            '- The `check` job continues to use the exact Python version pinned in\n'
            '  `mise.toml` for the full development gate (`make check`), now also\n'
            '  exporting `HISTORY_REAL_SCANNER` to `.tools/betterleaks/betterleaks` so\n'
            '  real-scanner unit probes execute and any skipped test fails the gate.\n'
            '- A second job, `samples-python-3-11`, installs Python 3.11 via\n'
            '  `actions/setup-python` and runs `tools/template_samples.py` (with\n'
            '  `-X warn_default_encoding -W error::EncodingWarning`) to verify the lowest\n'
            '  Python release line promised in `KICKOFF.md`, qualifying the single-Python\n'
            '  description in the Decision section above.\n'
            '- The `check` job remains the required status check on `main`; adding\n'
            '  `samples-python-3-11` as a required check stays the owner\'s repository\n'
            '  setting choice.\n',
        )
        if name == 'docs/adr/0025-toolchain-maintenance-checkpoint.md':
            self.assertIn(adr_0025_note, current, name)
            current = current.replace(adr_0025_note, '', 1)
        if name == 'docs/adr/0043-scan-copy-canary-and-scanner-stop.md':
            self.assertIn(adr_0043_note, current, name)
            current = current.replace(adr_0043_note, '', 1)
        if name == 'docs/adr/0053-github-ci-and-native-security.md':
            for note in adr_0053_notes:
                self.assertIn(note, current, name)
                current = current.replace(note, '', 1)
        return current

    def test_historical_bodies_match_origin_main(self):
        # origin/main at the start of this migration, before header changes.
        baseline = '05f5446c5e2dcee77323dbcf23411185430361f1'
        git_env = git_isolation.fixture_env()
        listing = subprocess.run(['git', 'ls-tree', '-r', '--name-only', baseline, '--',
                                  'docs/adr', 'examples/integer-total/docs/adr'],
                                 cwd=ROOT, env=git_env, capture_output=True, text=True, encoding='utf-8')
        if listing.returncode:
            self.skipTest('baseline commit unavailable in this checkout')
        names = [name for name in listing.stdout.splitlines()
                 if adr_index.NAME_RE.fullmatch(Path(name).name)]
        self.assertTrue(names, 'baseline must contain numbered ADRs')
        for name in names:
            result = subprocess.run(['git', 'show', baseline + ':' + name], cwd=ROOT,
                                    env=git_env, capture_output=True, text=True, encoding='utf-8', check=True)
            current = self._adr_body((ROOT / name).read_text(encoding='utf-8'), True)
            current = self._strip_approved_historical_notes(name, current)
            self.assertEqual(self._adr_body(result.stdout, False), current, name)

    def test_adr_0053_historical_guard_rejects_mutated_note(self):
        name = 'docs/adr/0053-github-ci-and-native-security.md'
        current = self._adr_body((ROOT / name).read_text(encoding='utf-8'), True)
        expected = self._strip_approved_historical_notes(name, current)
        mutated = current.replace('samples-python-3-11', 'samples-python-3-12', 1)
        self.assertNotEqual(mutated, current)
        with self.assertRaises(AssertionError):
            self._strip_approved_historical_notes(name, mutated)
        appended = current + '\nUnapproved trailing edit.\n'
        self.assertNotEqual(self._strip_approved_historical_notes(name, appended), expected)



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
                self.assertEqual(view, adr_index.render_view(entries, (root / 'docs/adr/README.md').read_text(encoding='utf-8')))

    def test_check_stage_raises_on_problems(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = AdrRepo(scratch, {'0001-good.md': adr('0001', status='Bogus')})
            with self.assertRaises(ValueError):
                adr_index.check(repo.root, {})


if __name__ == '__main__':
    unittest.main()
