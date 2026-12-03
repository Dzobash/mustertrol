"""The pull request title gate and the workflow that carries it in CI."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / 'tools'))
import dev_check
import pr_title_check

WORKFLOW = ROOT / '.github/workflows/pr-title.yml'
CHECK_WORKFLOW = ROOT / '.github/workflows/check.yml'


class TitleLogicTests(unittest.TestCase):
    """The title is a Conventional subject and one branch commit's subject."""

    SUBJECTS = ['fix(scope): two', 'feat: one']

    def test_a_conventional_title_matching_a_branch_subject_passes(self):
        self.assertEqual(pr_title_check.problems('feat: one', self.SUBJECTS), [])

    def test_a_conventional_title_matching_no_branch_subject_fails(self):
        self.assertEqual(pr_title_check.problems('chore: different', self.SUBJECTS),
                         ['the title equals no subject of a commit on the branch'])

    def test_a_non_conventional_title_reports_both_findings(self):
        self.assertEqual(
            pr_title_check.problems('no convention', self.SUBJECTS),
            ['the title is not a Conventional Commit subject (type: purpose)',
             'the title equals no subject of a commit on the branch'])

    def test_a_multiline_title_is_never_a_subject(self):
        self.assertEqual(
            pr_title_check.problems('feat: one\n\nbody', self.SUBJECTS),
            ['the title contains control or line-separator characters',
             'the title is not a Conventional Commit subject (type: purpose)',
             'the title equals no subject of a commit on the branch'])

    def test_control_characters_and_unicode_line_separators_are_rejected(self):
        cases = [
            ('tab', 'feat: one\ttwo'),
            ('u2028', 'feat: one\u2028two'),
            ('u2029', 'feat: one\u2029two'),
            ('u0085', 'feat: one\u0085two'),
            ('cr', 'feat: one\rtwo'),
            ('del', 'feat: one\x7ftwo'),
            ('c0-esc', 'feat: one\x1btwo'),
            ('c1-csi', 'feat: one\x9btwo'),
        ]
        for label, title in cases:
            with self.subTest(case=label):
                self.assertEqual(
                    pr_title_check.problems(title, [title]),
                    ['the title contains control or line-separator characters'])


class BranchTests(unittest.TestCase):
    """A real Git history: one base commit and two branch commits."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.dict(os.environ, dev_check.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git('init', '-b', 'main', '.')
        self.git('config', 'user.name', 'example')
        self.git('config', 'user.email', 'you@example.com')
        self.commit('feat: base work')
        self.base = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('checkout', '-b', 'feature')
        self.commit('feat: one')
        self.commit('fix(scope): two')
        self.head = self.git('rev-parse', 'HEAD').stdout.strip()

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, capture_output=True,
                              check=True, text=True, encoding='utf-8')

    def commit(self, subject):
        self.git('commit', '--allow-empty', '-m', subject)

    def environment(self, title):
        return dict(PR_TITLE=title, PR_HEAD_SHA=self.head, PR_BASE_SHA=self.base)

    def test_only_the_branch_subjects_are_read(self):
        self.assertEqual(
            pr_title_check.branch_subjects(self.root, self.base, self.head),
            ['fix(scope): two', 'feat: one'])

    def test_the_full_check_passes_for_a_matching_title(self):
        self.assertEqual(pr_title_check.main(self.environment('feat: one'),
                                             root=self.root), 0)

    def test_the_full_check_fails_for_a_title_no_branch_commit_has(self):
        self.assertEqual(pr_title_check.main(self.environment('feat: different'),
                                             root=self.root), 1)

    def test_a_non_commit_id_is_refused(self):
        environment = self.environment('feat: one')
        environment['PR_HEAD_SHA'] = 'main'
        self.assertEqual(pr_title_check.main(environment, root=self.root), 1)

    def test_missing_environment_is_refused(self):
        self.assertEqual(pr_title_check.main({}, root=self.root), 1)

    def test_unicode_and_cr_separators_inside_a_subject_never_split(self):
        self.commit('feat: alpha\u2028fix: spoofed-ls')
        self.commit('feat: beta\u0085fix: spoofed-nel')
        self.commit('feat: gamma\rfix: spoofed-cr')
        self.commit('feat: delta\ttab')
        self.head = self.git('rev-parse', 'HEAD').stdout.strip()
        subjects = pr_title_check.branch_subjects(self.root, self.base, self.head)
        self.assertIn('feat: alpha\u2028fix: spoofed-ls', subjects)
        self.assertIn('feat: beta\u0085fix: spoofed-nel', subjects)
        self.assertIn('feat: gamma\rfix: spoofed-cr', subjects)
        self.assertIn('feat: delta\ttab', subjects)
        for bad_title in (
            'feat: alpha', 'fix: spoofed-ls',
            'feat: beta', 'fix: spoofed-nel',
            'feat: gamma', 'fix: spoofed-cr',
            'feat: alpha\u2028fix: spoofed-ls',
            'feat: beta\u0085fix: spoofed-nel',
            'feat: gamma\rfix: spoofed-cr',
            'feat: delta\ttab',
        ):
            with self.subTest(title=repr(bad_title)):
                self.assertEqual(
                    pr_title_check.main(self.environment(bad_title), root=self.root), 1)

    def test_invalid_utf8_output_fails_closed(self):
        # Git re-encodes subjects to the output encoding, so this guard is
        # proven with a raw byte stream a future Git change could still emit.
        result = subprocess.CompletedProcess([], 0, stdout=b'feat: broken \xff\x00')
        with mock.patch.object(pr_title_check.subprocess, 'run',
                               return_value=result):
            with self.assertRaises(ValueError):
                pr_title_check.branch_subjects(self.root, self.base, self.head)

    def test_missing_nul_terminator_fails_closed(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'feat: one\n')
        with mock.patch.object(pr_title_check.subprocess, 'run',
                               return_value=result):
            with self.assertRaises(ValueError):
                pr_title_check.branch_subjects(self.root, self.base, self.head)

    def test_the_command_line_entry_point_refuses_missing_fields(self):
        result = subprocess.run([sys.executable, str(ROOT / 'tools/pr_title_check.py')],
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 1)
        self.assertIn('missing environment', result.stdout)


class WorkflowShapeTests(unittest.TestCase):
    """The workflow keeps the title out of shells and reuses pinned actions."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding='utf-8')

    def lines(self, prefix):
        return [line.strip() for line in self.text.splitlines()
                if line.strip().startswith(prefix)]

    def test_the_title_never_reaches_a_shell(self):
        self.assertEqual(self.lines('run:'),
                         ['run: python3 tools/pr_title_check.py'])

    def test_the_event_fields_enter_through_the_environment(self):
        self.assertIn('PR_TITLE: ${{ github.event.pull_request.title }}', self.text)
        self.assertIn('PR_HEAD_SHA: ${{ github.event.pull_request.head.sha }}', self.text)
        self.assertIn('PR_BASE_SHA: ${{ github.event.pull_request.base.sha }}', self.text)

    def test_the_workflow_triggers_only_on_the_four_pull_request_events(self):
        self.assertIn('types: [opened, edited, synchronize, reopened]', self.text)
        self.assertIn('pull_request:', self.text)
        self.assertNotIn('push:', self.text)

    def test_the_workflow_reads_only_and_owns_its_concurrency_group(self):
        self.assertIn('contents: read', self.text)
        self.assertIn('group: pr-title-${{ github.ref }}', self.text)
        self.assertIn('cancel-in-progress: true', self.text)

    @staticmethod
    def _job_names(text):
        """Return {job_id: (effective_check_name, has_explicit_name)} from jobs:."""
        jobs = {}
        in_jobs = False
        current = None
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            indent = len(line) - len(line.lstrip(' '))
            if indent == 0:
                in_jobs = stripped == 'jobs:'
                current = None
                continue
            if not in_jobs:
                continue
            if indent == 2 and stripped.endswith(':'):
                current = stripped[:-1].strip()
                jobs[current] = (current, False)
            elif indent == 4 and current is not None and stripped.startswith('name:'):
                value = stripped.split(':', 1)[1].strip().strip('\'"')
                jobs[current] = (value, True)
        return jobs

    def test_pr_title_job_name_is_explicit_and_distinct_from_check_workflow(self):
        check_jobs = self._job_names(CHECK_WORKFLOW.read_text(encoding='utf-8'))
        pr_title_jobs = self._job_names(self.text)
        self.assertTrue(check_jobs)
        self.assertTrue(pr_title_jobs)
        for job_id, (name, explicit) in pr_title_jobs.items():
            self.assertTrue(explicit, f'job {job_id} must set an explicit name:')
            self.assertEqual(name, 'pr-title')
        check_names = {name for name, _ in check_jobs.values()}
        pr_title_names = {name for name, _ in pr_title_jobs.values()}
        self.assertTrue(check_names.isdisjoint(pr_title_names),
                        f'colliding required job names: {check_names & pr_title_names}')

    def test_actions_reuse_only_pinned_check_yml_actions(self):
        used = self.lines('- uses:')
        pinned = re.compile(r'- uses: [^@\s]+@[0-9a-f]{40}( # .*)?$')
        for line in used:
            self.assertTrue(pinned.fullmatch(line), line)
        check_lines = [line.strip()
                       for line in CHECK_WORKFLOW.read_text(encoding='utf-8').splitlines()
                       if line.strip().startswith('- uses:')]
        self.assertTrue(set(used) <= set(check_lines))


if __name__ == '__main__':
    unittest.main()
