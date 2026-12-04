"""The head-bound merge: what CI records and what `make merge` refuses."""
import contextlib
import importlib.util
import io
import json
import marshal
import os
import secrets
import shutil
import struct
import subprocess
import sys
import sysconfig
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / 'tools'))
import check
import merge_pr
import privacy_rules

CHECK_WORKFLOW = ROOT / '.github/workflows/check.yml'
SECRET = 'example-token-not-a-real-secret'
REPOSITORY = 'owner/name'
API = merge_pr.API
ARCHIVE = 'https://example.com/run-logs/99.zip'


class TestedRecordTests(unittest.TestCase):
    """The run records the base tip, the head and the tree it judged."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.dict(os.environ, git_isolation.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git('init', '-b', 'main', '.')
        self.git('config', 'user.name', 'example')
        self.git('config', 'user.email', 'you@example.com')
        self.commit('feat: base work')
        self.base = self.rev('HEAD')
        self.git('checkout', '-b', 'feature')
        self.commit('feat: branch work')
        self.head = self.rev('HEAD')

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, capture_output=True,
                              check=True, text=True, encoding='utf-8')

    def rev(self, reference):
        return self.git('rev-parse', '--verify', reference).stdout.strip()

    def commit(self, subject):
        self.git('commit', '--allow-empty', '-m', subject)

    def candidate(self):
        """GitHub's merge candidate: a two-parent commit with a generated subject."""
        tree = self.rev('HEAD^{tree}')
        message = 'Merge ' + self.head + ' into ' + self.base
        return self.git('commit-tree', tree, '-p', self.base, '-p', self.head,
                        '-m', message).stdout.strip()

    def record(self, environ):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check.history(self.root, environ)
        return dict(line.split(': ', 1) for line in output.getvalue().splitlines()
                    if line.startswith('tested-'))

    def test_a_generated_merge_candidate_subject_is_never_linted(self):
        self.git('checkout', '--detach', self.candidate())
        self.assertEqual(self.record({'TESTED_BASE': self.base, 'TESTED_HEAD': self.head}),
                         {'tested-base': self.base, 'tested-head': self.head,
                          'tested-tree': self.rev('HEAD^{tree}')})

    def test_without_event_tips_the_generated_subject_still_fails(self):
        self.git('checkout', '--detach', self.candidate())
        with self.assertRaisesRegex(ValueError, 'non-Conventional subject'):
            self.record({})

    def test_a_local_run_records_the_commit_it_lints(self):
        self.assertEqual(self.record({}),
                         {'tested-base': self.head, 'tested-head': self.head,
                          'tested-tree': self.rev('HEAD^{tree}')})

    def test_a_non_conventional_branch_commit_still_fails(self):
        self.commit('branch work without a type')
        self.head = self.rev('HEAD')
        self.git('checkout', '--detach', self.candidate())
        with self.assertRaisesRegex(ValueError, 'non-Conventional subject'):
            self.record({'TESTED_BASE': self.base, 'TESTED_HEAD': self.head})

    def test_tips_that_are_not_the_parents_of_head_are_refused(self):
        # A run may only record tips it actually tested, and GitHub's candidate
        # is the merge of exactly those two commits.
        self.git('checkout', '--detach', self.candidate())
        swapped = {'TESTED_BASE': self.head, 'TESTED_HEAD': self.base}
        both_base = {'TESTED_BASE': self.base, 'TESTED_HEAD': self.base}
        both_head = {'TESTED_BASE': self.head, 'TESTED_HEAD': self.head}
        for number, environ in enumerate((swapped, both_base, both_head)):
            with self.subTest(case=number):
                with self.assertRaisesRegex(ValueError, 'not the merge of TESTED_BASE'
                                                         ' and TESTED_HEAD'):
                    self.record(environ)

    def test_a_head_that_is_not_a_merge_at_all_is_refused(self):
        # A plain branch commit has one parent, so it is never the candidate.
        with self.assertRaisesRegex(ValueError, 'not the merge of TESTED_BASE'
                                                ' and TESTED_HEAD'):
            self.record({'TESTED_BASE': self.base, 'TESTED_HEAD': self.head})

    def test_one_tip_alone_is_refused(self):
        for environ in ({'TESTED_BASE': self.base}, {'TESTED_HEAD': self.head}):
            with self.subTest(environ=sorted(environ)):
                with self.assertRaisesRegex(ValueError, 'must be set together'):
                    self.record(environ)

    def test_a_non_commit_id_tip_is_refused(self):
        for name in ('TESTED_BASE', 'TESTED_HEAD'):
            for value in ('main', 'A' * 40, self.head + '0', self.head[:-1]):
                with self.subTest(name=name, value=value):
                    environ = {'TESTED_BASE': self.base, 'TESTED_HEAD': self.head}
                    environ[name] = value
                    with self.assertRaisesRegex(ValueError, 'is not a commit id'):
                        self.record(environ)


class WorkflowTests(unittest.TestCase):
    """CI judges GitHub's tree as built: it never rewrites the commit."""

    def setUp(self):
        self.text = CHECK_WORKFLOW.read_text(encoding='utf-8')

    def test_the_commit_under_test_is_never_amended(self):
        self.assertNotIn('--amend', self.text)

    def test_the_event_tips_reach_the_gate_through_the_environment(self):
        self.assertIn('TESTED_BASE: ${{ github.event.pull_request.base.sha }}', self.text)
        self.assertIn('TESTED_HEAD: ${{ github.event.pull_request.head.sha }}', self.text)

    def test_the_gate_is_one_make_check_step(self):
        runs = [line.strip() for line in self.text.splitlines()
                if line.strip().startswith('run:')]
        self.assertEqual(runs.count('run: make check'), 1)


class MakefileTests(unittest.TestCase):
    """`make merge` passes data and refuses where the tool is not selected."""

    def make(self, *arguments):
        environment = {name: value for name, value in os.environ.items()
                       if name not in ('MAKEFLAGS', 'MFLAGS', 'MAKELEVEL')}
        return subprocess.run(['make', '--no-print-directory', *arguments],
                              cwd=ROOT, capture_output=True, text=True,
                              encoding='utf-8', env=environment)

    def test_the_root_target_passes_both_values_as_frozen_data(self):
        result = self.make('-n', 'merge', 'PR=12', 'REVIEWED=abc')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'python3 tools/merge_pr.py "$PR" "$REVIEWED"')

    def test_the_root_target_never_expands_caller_values(self):
        result = self.make('-n', 'merge', 'PR=$(echo 1)', 'REVIEWED=$(echo 2)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'python3 tools/merge_pr.py "$PR" "$REVIEWED"')

    def test_the_fixed_target_refuses_in_one_line(self):
        result = self.make('-f', 'template/files/Makefile', 'merge')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        lines = [line for line in result.stderr.splitlines() if line.startswith('FAIL: ')]
        self.assertEqual(lines, ['FAIL: make merge needs tools/merge_pr.py,'
                                 ' which this repository does not ship'])


STAMP = '2026-12-03T10:00:00.1234567Z'


def log_line(text):
    """One line as a downloaded run log writes it: a UTC stamp, a space, the text."""
    return STAMP + ' ' + text


def record_text(base, head, tree):
    return '\n'.join(log_line(line) for line in ('tested-base: ' + base,
                                                 'tested-head: ' + head,
                                                 'tested-tree: ' + tree))


def log_archive(*blocks):
    """A workflow run log: one archive member per step."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('check/1_make check.txt', '\n\n'.join(blocks) + '\n')
    return buffer.getvalue()


class FakeResponse:
    def __init__(self, status, body, headers=None):
        self.status = status
        self._body = body
        self.headers = dict(headers) if headers else {}

    def read(self, size=-1):
        return self._body if size is None or size < 0 else self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        return False


class FakeOpener:
    """A transport double: every request is answered from a route table.

    A route is `(status, body)` or `(status, body, headers)`; anything but 200
    is raised as the HTTP error the real opener would raise, redirects included.
    """

    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def open(self, request, timeout=None):
        method = request.get_method()
        path = request.full_url[len(API):] if request.full_url.startswith(API) else request.full_url
        self.requests.append((method, path, request.data, request.headers))
        answer = self.routes.get((method, path))
        if answer is None:
            raise urllib.error.HTTPError(path, 404, 'not found', {}, io.BytesIO(b'{}'))
        if callable(answer):
            answer = answer(request.data)
        status, body = answer[0], answer[1]
        headers = answer[2] if len(answer) > 2 else {}
        if status != 200:
            raise urllib.error.HTTPError(path, status, 'refused', headers, io.BytesIO(body))
        return FakeResponse(status, body, headers)


def document(value, headers=None):
    body = json.dumps(value).encode('utf-8')
    return (200, body, headers) if headers else (200, body)


class MergeTests(unittest.TestCase):
    """Every refusal, through a fake HTTP layer, with no network and no Git remote."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        patcher = mock.patch.dict(os.environ, git_isolation.fixture_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.origin = self.scratch / 'origin.git'
        self.root = self.scratch / 'checkout'
        self.messages = ['feat: add the merge tool\n\nWhy it is needed.\n\n'
                         'Co-Authored-By: Example Agent <agent@example.com>\n']
        self.pull = {'number': 12, 'state': 'open', 'draft': False, 'merged': False,
                     'title': 'feat: add the merge tool',
                     'head': {'sha': '', 'ref': 'feature',
                              'repo': {'full_name': REPOSITORY}},
                     'base': {'ref': 'main'}}
        self.WORKFLOW_RUN = {'id': 99, 'path': merge_pr.CHECK_WORKFLOW,
                             'event': 'pull_request', 'status': 'completed',
                             'conclusion': 'success', 'pull_requests': [{'number': 12}]}
        self.build_repository()
        self.scanned = []
        self.routes = {}
        self._merged_pull = None

    # A real Git history: base on main, branch commits, GitHub's candidate.
    def build_repository(self):
        self.work = self.scratch / 'seed'
        self.work.mkdir()
        self.git(self.work, 'init', '-b', 'main', '.')
        self.git(self.work, 'config', 'user.name', 'example')
        self.git(self.work, 'config', 'user.email', 'you@example.com')
        pin = json.loads((ROOT / 'tools/scanner-pin.json').read_text(encoding='utf-8'))
        (self.work / '.gitignore').write_text('.tools/\n__pycache__/\n*.pyc\n', encoding='utf-8')
        (self.work / 'tools').mkdir(parents=True, exist_ok=True)
        (self.work / 'tools/scanner-pin.json').write_text(json.dumps(pin), encoding='utf-8')
        (self.work / 'tools/scope_guard.py').write_bytes(
            (ROOT / 'tools/scope_guard.py').read_bytes())
        self.git(self.work, 'add', '.gitignore', 'tools/scanner-pin.json', 'tools/scope_guard.py')
        self.git(self.work, 'commit', '-m', 'feat: base work')
        self.base = self.revision(self.work, 'HEAD')
        self.git(self.scratch, 'init', '--bare', str(self.origin))
        self.root.mkdir()
        self.git(self.root, 'init', '-b', 'main', '.')
        self.git(self.root, 'config', 'user.name', 'example')
        self.git(self.root, 'config', 'user.email', 'you@example.com')
        # The remote keeps a forge URL, so the tool parses it as one, while Git
        # rewrites it to this local path: no network, the same code path.
        remote = 'https://' + merge_pr.FORGE + '/' + REPOSITORY + '.git'
        self.git(self.root, 'remote', 'add', 'origin', remote)
        self.git(self.root, 'config', 'url.' + str(self.origin) + '.insteadOf', remote)
        self.set_branch_commits(self.messages)

    def sync_root_to_base(self):
        """Check out the current base commit cleanly in self.root."""
        self.git(self.root, 'fetch', '--quiet', '--no-tags', 'origin', 'refs/heads/main')
        self.git(self.root, 'checkout', '--quiet', '-B', 'main', 'FETCH_HEAD')
        self.git(self.root, 'clean', '-fd')

    def set_branch_commits(self, messages, *, files=None):
        """Rebuild the feature branch and GitHub merge candidate from real commits."""
        self.messages = list(messages)
        self.git(self.work, 'checkout', '--quiet', '-B', 'feature', self.base)
        self.git(self.work, 'clean', '-fdx')
        if files:
            for rel, content in files.items():
                path = self.work / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
            self.git(self.work, 'add', '-A')
        for index, message in enumerate(self.messages):
            args = ['commit', '--allow-empty', '--cleanup=verbatim', '-F', '-']
            subprocess.run(['git', *args], cwd=self.work, input=message,
                           capture_output=True, check=True, text=True, encoding='utf-8')
            if index == 0 and files:
                # Subsequent commits keep the tree unless new edits are added.
                files = None
        self.head = self.revision(self.work, 'HEAD')
        tree = self.revision(self.work, 'HEAD^{tree}')
        candidate = self.git(self.work, 'commit-tree', tree, '-p', self.base, '-p', self.head,
                             '-m', 'Merge ' + self.head + ' into ' + self.base).stdout.strip()
        self.tree = tree
        self.git(self.work, 'push', '--quiet', '--force', str(self.origin),
                 'refs/heads/main:refs/heads/main', 'refs/heads/feature:refs/heads/feature',
                 candidate + ':refs/pull/12/merge')
        self.sync_root_to_base()
        self.pull['head']['sha'] = self.head
        self.logs = log_archive(record_text(self.base, self.head, self.tree))

    def git(self, where, *args):
        return subprocess.run(['git', *args], cwd=where, capture_output=True, check=True,
                              text=True, encoding='utf-8')

    def revision(self, where, reference):
        return self.git(where, 'rev-parse', '--verify', reference).stdout.strip()

    def runs_path(self, page=1):
        return ('/repos/' + REPOSITORY + '/actions/workflows/check.yml/runs?head_sha='
                + self.head + '&per_page=100&page=' + str(page))

    def jobs_path(self, run_id=99, page=1):
        return ('/repos/' + REPOSITORY + '/actions/runs/' + str(run_id)
                + '/jobs?per_page=100&page=' + str(page))

    # The default answers a healthy merge needs; each test overrides one.
    def answers(self):
        base = '/repos/' + REPOSITORY
        routes = {
            ('GET', base + '/pulls/12'):
                lambda _data: document(self._merged_pull or self.pull),
            ('GET', base + '/git/ref/heads/main'):
                lambda _data: document({'object': {'sha': self.base}}),
            ('GET', self.runs_path(1)):
                lambda _data: document({'workflow_runs': [self.WORKFLOW_RUN]}),
            ('GET', self.jobs_path(99, 1)):
                lambda _data: document({'jobs': [{'name': 'check', 'conclusion': 'success'}]}),
            ('GET', base + '/actions/runs/99/logs'):
                lambda _data: (302, b'', {'Location': ARCHIVE}),
            ('GET', ARCHIVE): lambda _data: (200, self.logs),
            ('GET', base + '/branches/main/protection'):
                lambda _data: document({
                    'required_status_checks': {
                        'strict': True,
                        'contexts': ['check', 'pr-title'],
                        'checks': [{'context': 'check', 'app_id': 15368},
                                   {'context': 'pr-title', 'app_id': 15368}],
                    },
                    'enforce_admins': {'enabled': True},
                }),
            ('GET', base + '/rules/branches/main'):
                lambda _data: document([]),
            ('PUT', base + '/pulls/12/merge'): self.merge,
            ('GET', base + '/commits/' + self.merged()): self.merged_commit,
        }
        routes.update(self.routes)
        return routes

    def merged(self):
        return 'f' * 40

    def merge(self, data):
        """GitHub's answer, echoing the message it was asked to write."""
        payload = json.loads(data.decode('utf-8'))
        self.written = payload
        self._merged_pull = dict(self.pull, state='closed', merged=True,
                                 merge_commit_sha=self.merged())
        return document({'merged': True, 'sha': self.merged(),
                         'message': 'Pull request successfully merged'})

    def stored_commit_message(self):
        body = self.written['commit_message']
        return self.written['commit_title'] + ('\n\n' + body if body else '\n')

    def merged_commit(self, _data):
        return document({'commit': {'message': self.stored_commit_message(),
                                    'tree': {'sha': self.tree}},
                         'parents': [{'sha': self.base}]})

    def run_tool(self, argv=('12', None), *, environ=None, scan=None):
        if argv is None:
            argv = []
        argv = list(argv)
        if len(argv) == 2 and argv[1] is None:
            argv[1] = self.head
        self._merged_pull = None
        captured = io.StringIO()
        self.opener = FakeOpener(self.answers())

        def api_class(repository, secret):
            return merge_pr.Api(repository, secret, opener=self.opener)

        environment = {'GH_TOKEN': SECRET} if environ is None else environ
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            code = merge_pr.main(argv, environ=environment, root=self.root, api_class=api_class,
                                 scan=scan or self.scan)
        return code, captured.getvalue()

    def scan(self, _root, message):
        self.scanned.append(message)

    def calls(self):
        return [(method, path) for method, path, _data, _headers in self.opener.requests]

    def refusal(self, expected, *, merged=False):
        code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn('FAIL: ', output)
        self.assertIn(expected, output)
        self.assertNotIn(SECRET, output)
        self.assertEqual(merged, ('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge') in self.calls())

    # Inputs and the token
    def test_a_missing_token_refuses_before_any_request(self):
        code, output = self.run_tool(environ={})
        self.assertEqual(code, 1)
        self.assertIn('FAIL: GH_TOKEN is missing', output)

    def test_a_token_a_header_cannot_carry_is_refused_without_echoing_it(self):
        # http.client quotes the header it rejects, so this value never reaches it.
        code, output = self.run_tool(environ={'GH_TOKEN': 'ghp_secret\nBearer stolen'})
        self.assertEqual(code, 1)
        self.assertIn('FAIL: GH_TOKEN is not a token this tool can send', output)
        for fragment in ('ghp_secret', 'stolen', 'Bearer'):
            self.assertNotIn(fragment, output)
        self.assertEqual(self.calls(), [])

    def test_an_environment_without_the_token_refuses(self):
        captured = io.StringIO()
        with mock.patch.dict(os.environ, {'GH_TOKEN': ''}, clear=False):
            with contextlib.redirect_stdout(captured):
                self.assertEqual(merge_pr.main(['12', self.head], root=self.root), 1)
        self.assertIn('FAIL: GH_TOKEN is missing', captured.getvalue())

    def test_two_arguments_are_required(self):
        for argv in ([], ['12'], ['12', self.head, 'extra']):
            with self.subTest(argv=argv):
                code, output = self.run_tool(argv=argv)
                self.assertEqual(code, 1)
                self.assertIn('FAIL: usage: make merge PR=<number> REVIEWED=<commit>', output)

    def test_a_non_numeric_pull_request_is_refused(self):
        for value in ('', '0', '012', 'twelve', '1 2'):
            with self.subTest(value=value):
                code, output = self.run_tool(argv=[value, self.head])
                self.assertEqual(code, 1)
                self.assertIn('FAIL: usage: make merge', output)

    def test_a_short_or_upper_case_reviewed_commit_is_refused(self):
        for value in (self.head[:12], 'A' * 40, self.head + '0', 'main'):
            with self.subTest(value=value):
                code, output = self.run_tool(argv=['12', value])
                self.assertEqual(code, 1)
                self.assertIn('FAIL: REVIEWED must be the full commit id', output)

    def test_a_foreign_origin_is_refused(self):
        self.git(self.root, 'remote', 'set-url', 'origin', 'https://example.com/owner/name.git')
        self.refusal('origin is not a ' + merge_pr.FORGE + ' repository URL')

    def test_no_response_from_github_refuses(self):
        def broken(_data):
            raise urllib.error.URLError('no network')
        self.routes[('GET', '/repos/' + REPOSITORY + '/pulls/12')] = broken
        self.refusal('got no response from GitHub')

    def test_a_failed_pull_request_read_refuses(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/pulls/12')] = (500, b'{}')
        self.refusal('returned 500')

    def test_a_non_json_answer_refuses(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/pulls/12')] = (200, b'not json')
        self.refusal('did not return JSON')

    def test_a_transport_that_quotes_the_token_refuses_without_its_cause(self):
        # http.client rejects a header it cannot send with ValueError, quoting it.
        def broken(_data):
            raise ValueError("Invalid header value b'Bearer " + SECRET + "'")
        self.routes[('GET', '/repos/' + REPOSITORY + '/pulls/12')] = broken
        self.refusal('got no response from GitHub')

    def test_a_log_request_that_quotes_the_token_refuses_without_its_cause(self):
        def broken(_data):
            raise ValueError("Invalid header value b'Bearer " + SECRET + "'")
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = broken
        self.refusal('got no response from GitHub')

    # The pull request itself
    def test_a_closed_pull_request_is_refused(self):
        self.pull['state'] = 'closed'
        self.refusal('the pull request is not open')

    def test_a_merged_pull_request_is_refused(self):
        self.pull['merged'] = True
        self.refusal('the pull request is already merged')

    def test_a_draft_pull_request_is_refused(self):
        self.pull['draft'] = True
        self.refusal('a draft pull request cannot be merged')

    def test_a_missing_draft_flag_is_refused(self):
        del self.pull['draft']
        self.refusal('a draft pull request cannot be merged')

    def test_a_conflicting_pull_request_is_refused(self):
        self.pull['mergeable'] = False
        self.refusal('the pull request conflicts with its base')

    def test_a_moved_head_is_refused(self):
        self.pull['head']['sha'] = 'a' * 40
        self.refusal('the pull request head is not the reviewed commit')

    def test_a_head_without_a_sha_is_refused(self):
        self.pull['head'] = {}
        self.refusal('the pull request head is missing')

    def test_a_base_without_a_branch_is_refused(self):
        self.pull['base'] = {}
        self.refusal('the pull request base branch is missing')

    def test_a_pull_request_targeting_another_base_branch_is_refused(self):
        self.pull['base'] = {'ref': 'other'}
        self.refusal('the pull request base branch is not main')

    def test_a_pull_request_from_another_repository_is_refused(self):
        # GitHub can leave pull_requests empty on fork PR runs, so fork PRs
        # refuse (pending owner decision in ADR 0059).
        self.pull['head']['repo'] = {'full_name': 'someone/name'}
        self.refusal('the pull request head is in another repository')

    def test_a_head_without_a_repository_is_refused(self):
        self.pull['head']['repo'] = None
        self.refusal('the pull request head repository is missing')

    # The live title, read again at merge time
    def test_a_title_no_branch_commit_has_is_refused(self):
        self.pull['title'] = 'feat: something else entirely'
        self.refusal('the live title fails the title check')

    def test_a_title_with_a_control_character_is_refused(self):
        self.pull['title'] = 'feat: add the merge tool\u2028fix: spoofed'
        self.refusal('the title contains control or line-separator characters')

    def test_a_wrapped_commit_subject_matches_ci_title_extraction(self):
        # Git's --format=%s unwraps a multi-line first paragraph with spaces,
        # matching tools/pr_title_check.py rather than message.splitlines()[0].
        self.set_branch_commits(['feat: add the merge\ntool\n\nWhy it is needed.\n'])
        self.pull['title'] = 'feat: add the merge tool'
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.pull['title'] = 'feat: add the merge'
        self.refusal('the live title fails the title check')

    def test_branch_commits_come_from_local_git_not_the_api(self):
        # Even if the API commits endpoint were poisoned, merge_pr never calls it.
        commits_path = '/repos/' + REPOSITORY + '/pulls/12/commits?per_page=100'
        self.routes[('GET', commits_path)] = document(
            [{'commit': {'message': 'feat: poisoned from api\n'}}])
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertNotIn(('GET', commits_path), self.calls())
        self.assertIn('Why it is needed.', self.written['commit_message'])

    def test_a_pull_request_without_commits_is_refused(self):
        # A head that is already an ancestor of base has zero commits in base..head.
        self.git(self.work, 'checkout', '--quiet', 'main')
        earlier = self.base
        self.git(self.work, 'commit', '--allow-empty', '-m', 'feat: later main work')
        self.base = self.revision(self.work, 'HEAD')
        self.head = earlier
        tree = self.revision(self.work, 'HEAD^{tree}')
        candidate = self.git(self.work, 'commit-tree', tree, '-p', self.base, '-p', self.head,
                             '-m', 'Merge ' + self.head + ' into ' + self.base).stdout.strip()
        self.tree = tree
        self.git(self.work, 'push', '--quiet', '--force', str(self.origin),
                 'refs/heads/main:refs/heads/main', self.head + ':refs/heads/feature',
                 candidate + ':refs/pull/12/merge')
        self.sync_root_to_base()
        self.pull['head']['sha'] = self.head
        self.logs = log_archive(record_text(self.base, self.head, self.tree))
        self.refusal('no commits to merge')

    # Gate/workflow change notice (evidence trust boundary)
    def test_a_pr_changing_workflow_or_gate_files_prints_a_notice(self):
        gate_files = {
            '.github/workflows/check.yml': '# touched\n',
            'Makefile': '# touched\n',
            'tools/check.py': '# touched\n',
            'tools/dev_check.py': '# touched\n',
            'tools/merge_pr.py': '# touched\n',
            'template/files/tools/scanner.py': '# touched\n',
            'README.md': '# ordinary\n',
        }
        self._configure_scope_approval(
            gate_files,
            labels=[{'name': 'bug'}],
            comments=[{
                'node_id': 'IC_gate_notice_1',
                'user': {'id': 7, 'login': 'owner', 'type': 'User'},
                'body': 'Scope-Approved: Makefile, tools/merge_pr.py, template/files/tools/scanner.py\n',
            }],
        )
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        notice_lines = [line for line in output.splitlines() if line.startswith('NOTICE: ')]
        self.assertEqual(len(notice_lines), 1, output)
        for path in ('.github/workflows/check.yml', 'Makefile', 'tools/check.py',
                     'tools/dev_check.py', 'tools/merge_pr.py',
                     'template/files/tools/scanner.py'):
            self.assertIn(path, notice_lines[0])
        self.assertNotIn('README.md', notice_lines[0])

    def test_a_pr_without_workflow_or_gate_changes_prints_no_notice(self):
        self.set_branch_commits(self.messages, files={'README.md': '# ordinary\n'})
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertNotIn('NOTICE:', output)

    # The base tip and GitHub's own merge candidate
    def test_a_missing_base_tip_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/git/ref/heads/main')] = document({})
        self.refusal('the base branch tip is missing')

    def test_a_candidate_built_from_another_base_is_refused(self):
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        # Rebuild the candidate from a stale base: the fetch must then refuse.
        work = self.scratch / 'other'
        work.mkdir()
        self.git(work, 'init', '-b', 'main', '.')
        self.git(work, 'config', 'user.name', 'example')
        self.git(work, 'config', 'user.email', 'you@example.com')
        self.git(work, 'commit', '--allow-empty', '-m', 'feat: later main work')
        later = self.revision(work, 'HEAD')
        self.git(work, 'fetch', '--quiet', str(self.origin), self.head)
        tree = self.revision(work, 'FETCH_HEAD^{tree}')
        candidate = self.git(work, 'commit-tree', tree, '-p', later, '-p', self.head,
                             '-m', 'Merge').stdout.strip()
        self.git(work, 'push', '--quiet', '--force', str(self.origin),
                 candidate + ':refs/pull/12/merge')
        self.refusal('GitHub\'s merge candidate is not built from the current base and head')

    # The record a run left behind
    def test_no_successful_run_for_the_head_is_refused(self):
        self.routes[('GET', self.runs_path(1))] = document({'workflow_runs': []})
        self.refusal('no successful check run exists for the reviewed head')

    def test_a_run_of_another_workflow_is_ignored(self):
        for path in ('.github/workflows/other.yml',
                     '.github/workflows/other.yml@refs/pull/12/merge'):
            with self.subTest(path=path):
                self.WORKFLOW_RUN['path'] = path
                self.refusal('no successful check run exists')

    def test_a_run_with_or_without_a_ref_suffix_succeeds(self):
        # GitHub documents a `@ref` suffix on run.path; both bare and suffixed
        # shapes must be accepted via the workflow-specific runs endpoint.
        for path in (merge_pr.CHECK_WORKFLOW,
                     merge_pr.CHECK_WORKFLOW + '@refs/pull/12/merge'):
            with self.subTest(path=path):
                self.WORKFLOW_RUN['path'] = path
                code, output = self.run_tool()
                self.assertEqual(code, 0, output)
                self.assertIn(('GET', self.runs_path(1)), self.calls())

    def test_a_run_for_another_event_is_ignored(self):
        self.WORKFLOW_RUN['event'] = 'push'
        self.refusal('no successful check run exists')

    def test_a_finished_unsuccessful_run_is_ignored(self):
        self.WORKFLOW_RUN['conclusion'] = 'failure'
        self.refusal('no successful check run exists')

    def test_an_unfinished_run_is_ignored(self):
        self.WORKFLOW_RUN['status'] = 'in_progress'
        self.refusal('no successful check run exists')

    def test_a_run_for_another_pull_request_is_ignored(self):
        self.WORKFLOW_RUN['pull_requests'] = [{'number': 13}]
        self.refusal('no successful check run exists')

    def test_a_run_without_pull_requests_is_ignored(self):
        self.WORKFLOW_RUN['pull_requests'] = []
        self.refusal('no successful check run exists')

    def test_a_run_whose_check_job_did_not_succeed_is_ignored(self):
        self.routes[('GET', self.jobs_path(99, 1))] = \
            document({'jobs': [{'name': 'check', 'conclusion': 'failure'}]})
        self.refusal('no successful check run judged the reviewed head')

    def test_a_run_without_the_check_job_is_ignored(self):
        self.routes[('GET', self.jobs_path(99, 1))] = \
            document({'jobs': [{'name': 'pr-title', 'conclusion': 'success'}]})
        self.refusal('no successful check run judged the reviewed head')

    def test_a_run_id_that_is_not_a_number_is_refused(self):
        self.WORKFLOW_RUN['id'] = '99'
        self.refusal('a workflow run id is missing')

    def test_an_unreadable_run_log_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = (404, b'{}')
        self.refusal('returned 404')

    def test_a_redirect_that_is_not_https_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = \
            (302, b'', {'Location': 'http://example.com/run-logs/99.zip'})
        self.refusal('did not point at an https archive')

    def test_a_redirect_without_a_target_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = (302, b'')
        self.refusal('did not point at an https archive')

    def test_a_log_request_that_answers_instead_of_redirecting_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = (200, b'{}')
        self.refusal('instead of redirecting to an archive')

    def test_an_unavailable_archive_is_refused(self):
        self.routes[('GET', ARCHIVE)] = (403, b'denied')
        self.refusal('the run log archive returned 403')

    def test_the_token_never_travels_to_the_archive_host(self):
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        archive = [(headers) for method, path, _data, headers in self.opener.requests
                   if path == ARCHIVE]
        self.assertEqual(len(archive), 1)
        self.assertNotIn('Authorization', archive[0])
        self.assertNotIn(SECRET, json.dumps(dict(archive[0])))

    def test_a_damaged_log_archive_is_refused(self):
        self.routes[('GET', ARCHIVE)] = (200, b'PK not a zip')
        self.refusal('the run log is not a readable archive')

    def test_a_run_that_recorded_no_tree_for_the_head_is_refused(self):
        self.logs = log_archive(record_text(self.base, 'a' * 40, self.tree))
        self.refusal('no tested tree for the reviewed head')

    def test_a_run_that_recorded_another_base_is_refused(self):
        self.logs = log_archive(record_text('a' * 40, self.head, self.tree))
        self.refusal('tested another base or tree')

    def test_a_run_that_recorded_another_tree_is_refused(self):
        self.logs = log_archive(record_text(self.base, self.head, 'b' * 40))
        self.refusal('tested another base or tree')

    def test_a_run_that_recorded_conflicting_values_is_refused(self):
        self.logs = log_archive(record_text(self.base, self.head, self.tree),
                                record_text('a' * 40, self.head, self.tree))
        self.refusal('recorded conflicting tested values')

    def test_a_sample_record_from_the_same_run_is_ignored(self):
        # The gate also assembles samples and prints their records; only the
        # triple carrying the reviewed head counts.
        self.logs = log_archive(record_text(self.base, self.head, self.tree),
                                record_text('c' * 40, 'd' * 40, 'e' * 40))
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)

    def test_stale_run_first_then_valid_run_succeeds(self):
        # All eligible successful runs must be searched before refusing.
        base_api = '/repos/' + REPOSITORY
        stale_run = dict(self.WORKFLOW_RUN, id=100)
        valid_run = dict(self.WORKFLOW_RUN, id=99)
        stale_archive = 'https://example.com/run-logs/100.zip'
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [stale_run, valid_run]})
        self.routes[('GET', self.jobs_path(100, 1))] = \
            document({'jobs': [{'name': 'check', 'conclusion': 'success'}]})
        self.routes[('GET', base_api + '/actions/runs/100/logs')] = \
            (302, b'', {'Location': stale_archive})
        self.routes[('GET', stale_archive)] = \
            (200, log_archive(record_text('a' * 40, self.head, self.tree)))
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('PASS: merged ' + self.merged(), output)

    def test_a_later_valid_run_after_a_404_log_succeeds(self):
        # A per-run failure (e.g. 404 expired logs) must not stop the search.
        base_api = '/repos/' + REPOSITORY
        expired_run = dict(self.WORKFLOW_RUN, id=100)
        valid_run = dict(self.WORKFLOW_RUN, id=99)
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [expired_run, valid_run]})
        self.routes[('GET', self.jobs_path(100, 1))] = \
            document({'jobs': [{'name': 'check', 'conclusion': 'success'}]})
        self.routes[('GET', base_api + '/actions/runs/100/logs')] = (404, b'{}')
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('PASS: merged ' + self.merged(), output)

    def test_per_run_failures_are_named_when_no_run_matches(self):
        base_api = '/repos/' + REPOSITORY
        first = dict(self.WORKFLOW_RUN, id=100)
        second = dict(self.WORKFLOW_RUN, id=99)
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [first, second]})
        self.routes[('GET', self.jobs_path(100, 1))] = \
            document({'jobs': [{'name': 'check', 'conclusion': 'success'}]})
        self.routes[('GET', base_api + '/actions/runs/100/logs')] = (404, b'{}')
        self.routes[('GET', base_api + '/actions/runs/99/logs')] = (410, b'{}')
        code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn('run 100', output)
        self.assertIn('returned 404', output)
        self.assertIn('run 99', output)
        self.assertIn('returned 410', output)

    def test_a_valid_run_on_page_2_is_found_via_link_header(self):
        base_api = '/repos/' + REPOSITORY
        expired = dict(self.WORKFLOW_RUN, id=100)
        valid = dict(self.WORKFLOW_RUN, id=99)
        next_link = '<' + API + self.runs_path(2) + '>; rel="next"'
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [expired]}, {'Link': next_link})
        self.routes[('GET', self.runs_path(2))] = \
            document({'workflow_runs': [valid]})
        self.routes[('GET', self.jobs_path(100, 1))] = \
            document({'jobs': [{'name': 'check', 'conclusion': 'success'}]})
        self.routes[('GET', base_api + '/actions/runs/100/logs')] = (404, b'{}')
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn(('GET', self.runs_path(2)), self.calls())

    def test_a_valid_run_on_page_2_is_found_when_page_1_is_full(self):
        # Without a Link header, a full page (`PER_PAGE` runs) continues to page 2.
        unrelated = dict(self.WORKFLOW_RUN, id=100, pull_requests=[{'number': 13}])
        valid = dict(self.WORKFLOW_RUN, id=99)
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [unrelated] * 100})
        self.routes[('GET', self.runs_path(2))] = \
            document({'workflow_runs': [valid]})
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn(('GET', self.runs_path(2)), self.calls())

    def test_pagination_stops_at_max_run_pages(self):
        unrelated = dict(self.WORKFLOW_RUN, id=100, pull_requests=[{'number': 13}])
        next_link_2 = '<' + API + self.runs_path(2) + '>; rel="next"'
        next_link_3 = '<' + API + self.runs_path(3) + '>; rel="next"'
        self.routes[('GET', self.runs_path(1))] = \
            document({'workflow_runs': [unrelated]}, {'Link': next_link_2})
        self.routes[('GET', self.runs_path(2))] = \
            document({'workflow_runs': [unrelated]}, {'Link': next_link_3})
        with mock.patch.object(merge_pr, 'MAX_RUN_PAGES', 2):
            self.refusal('stopped after 2 pages')
        self.assertNotIn(('GET', self.runs_path(3)), self.calls())

    # Strict protection, classic rules or a ruleset
    def test_a_ruleset_with_strict_protection_passes(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'ruleset_id': 7,
              'parameters': {'strict_required_status_checks_policy': True,
                             'required_status_checks': [{'context': 'check'}]}}])
        self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
            {'id': 7, 'enforcement': 'active', 'bypass_actors': [],
             'current_user_can_bypass': 'never'})
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('a ruleset requires an up-to-date branch with no bypass actors', output)

    def test_classic_protection_with_empty_required_checks_is_refused(self):
        for required in (
            {'strict': True},
            {'strict': True, 'contexts': []},
            {'strict': True, 'contexts': [], 'checks': []},
            {'strict': True, 'contexts': ['   '], 'checks': [{'context': ''}]},
        ):
            with self.subTest(required=required):
                self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = \
                    document({'required_status_checks': required,
                              'enforce_admins': {'enabled': True}})
                self.refusal('classic branch protection requires no status checks')

    def test_strict_ruleset_with_empty_required_checks_is_refused(self):
        for parameters in (
            {'strict_required_status_checks_policy': True},
            {'strict_required_status_checks_policy': True, 'required_status_checks': []},
            {'strict_required_status_checks_policy': True,
             'required_status_checks': [{'context': '  '}]},
        ):
            with self.subTest(parameters=parameters):
                self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = \
                    (404, b'{}')
                self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
                    [{'type': 'required_status_checks',
                      'ruleset_id': 7,
                      'parameters': parameters}])
                self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
                    {'id': 7, 'enforcement': 'active', 'bypass_actors': [],
                     'current_user_can_bypass': 'never'})
                self.refusal('strict ruleset rule requires no status checks')

    def test_classic_protection_without_enforce_admins_is_refused(self):
        checks = {'strict': True, 'contexts': ['check', 'pr-title']}
        for payload in (
            {'required_status_checks': checks, 'enforce_admins': {'enabled': False}},
            {'required_status_checks': checks},
        ):
            with self.subTest(payload=payload):
                self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = \
                    document(payload)
                self.refusal('classic branch protection does not enforce admins')

    def test_active_ruleset_with_bypass_actors_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'ruleset_id': 7,
              'parameters': {'strict_required_status_checks_policy': True,
                             'required_status_checks': [{'context': 'check'}]}}])
        self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
            {'id': 7, 'enforcement': 'active',
             'bypass_actors': [{'actor_id': 5, 'actor_type': 'RepositoryRole',
                                'bypass_mode': 'always'}],
             'current_user_can_bypass': 'never'})
        self.refusal('active ruleset 7 allows bypass actors')

    def test_active_ruleset_omitting_bypass_actors_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'ruleset_id': 7,
              'parameters': {'strict_required_status_checks_policy': True,
                             'required_status_checks': [{'context': 'check'}]}}])
        self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
            {'id': 7, 'enforcement': 'active', 'current_user_can_bypass': 'never'})
        self.refusal('did not report bypass_actors')

    def test_active_ruleset_where_current_user_can_bypass_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'ruleset_id': 7,
              'parameters': {'strict_required_status_checks_policy': True,
                             'required_status_checks': [{'context': 'check'}]}}])
        self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
            {'id': 7, 'enforcement': 'active', 'bypass_actors': [],
             'current_user_can_bypass': 'pull_requests_only'})
        self.refusal('allows the current user to bypass')

    def test_inactive_ruleset_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'ruleset_id': 7,
              'parameters': {'strict_required_status_checks_policy': True,
                             'required_status_checks': [{'context': 'check'}]}}])
        self.routes[('GET', '/repos/' + REPOSITORY + '/rulesets/7')] = document(
            {'id': 7, 'enforcement': 'evaluate', 'bypass_actors': [],
             'current_user_can_bypass': 'never'})
        self.refusal('ruleset 7 is not active')

    def test_pre_write_reread_refuses_mutations_before_put(self):
        # Immediately before PUT, re-reading PR state/base/head/title, base tip
        # and protection must catch mutations that happened after initial checks.
        base_api = '/repos/' + REPOSITORY
        cases = [
            ('closed', ('GET', base_api + '/pulls/12'),
             lambda: dict(self.pull, state='closed'), 'the pull request is not open'),
            ('retargeted', ('GET', base_api + '/pulls/12'),
             lambda: dict(self.pull, base={'ref': 'other'}), 'base branch is not main'),
            ('head-moved', ('GET', base_api + '/pulls/12'),
             lambda: dict(self.pull, head={**self.pull['head'], 'sha': 'a' * 40}),
             'head is not the reviewed commit'),
            ('title-changed', ('GET', base_api + '/pulls/12'),
             lambda: dict(self.pull, title='fix: edited right before merge'),
             'title changed before the merge'),
            ('base-tip-moved', ('GET', base_api + '/git/ref/heads/main'),
             lambda: {'object': {'sha': 'b' * 40}},
             'base branch moved before the merge'),
            ('protection-weakened', ('GET', base_api + '/branches/main/protection'),
             lambda: {'required_status_checks': {'strict': True,
                                                 'contexts': ['check', 'pr-title']},
                      'enforce_admins': {'enabled': False}},
             'does not enforce admins'),
        ]
        for label, route_key, second_payload, expected in cases:
            with self.subTest(case=label):
                self.routes = {}
                first_answer = self.answers()[route_key]
                calls = {'n': 0}

                def sequenced(_data, first=first_answer, mutated=second_payload, state=calls):
                    state['n'] += 1
                    if state['n'] == 1:
                        return first(_data)
                    return document(mutated())

                self.routes[route_key] = sequenced
                self.refusal(expected, merged=False)
                self.assertEqual(calls['n'], 2)

    def test_a_forbidden_classic_read_falls_through_to_rulesets(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (403, b'{}')
        code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn('FAIL: the base branch has no strict protection', output)

    def test_protection_that_is_not_strict_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = \
            document({'required_status_checks': {'strict': False}})
        self.refusal('the base branch has no strict protection')

    def test_a_ruleset_without_strict_protection_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (404, b'{}')
        self.routes[('GET', '/repos/' + REPOSITORY + '/rules/branches/main')] = document(
            [{'type': 'required_status_checks',
              'parameters': {'strict_required_status_checks_policy': False}},
             {'type': 'pull_request'}])
        self.refusal('the base branch has no strict protection')

    def test_an_unreadable_protection_read_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/branches/main/protection')] = (500, b'{}')
        self.refusal('returned 500')

    # The composed message: skip tokens and the scan
    def test_a_skip_ci_token_in_the_title_is_refused(self):
        self.pull['title'] = 'feat: add the merge tool [skip ci]'
        self.set_branch_commits(['feat: add the merge tool [skip ci]\n'])
        self.refusal('the message holds a skip token (skipci)')

    def test_a_skip_checks_token_in_a_body_is_refused(self):
        self.set_branch_commits(['feat: add the merge tool\n\n[Skip-Checks] while packaging.\n'])
        self.refusal('the message holds a skip token (skipchecks)')

    def test_a_no_ci_token_is_refused(self):
        self.set_branch_commits(['feat: add the merge tool\n\n[no ci] docs only\n'])
        self.refusal('the message holds a skip token (noci)')

    def test_a_skip_checks_trailer_in_a_body_is_refused(self):
        self.set_branch_commits(['feat: add the merge tool\n\nWhy.\n\n\nskip-checks: true\n'])
        self.refusal('the message holds a skip token (skipchecks)')

    def test_tokens_and_git_trace_vars_never_escape_to_child_processes(self):
        # Put live tokens and Git trace vars into the real process environment,
        # then verify git, privacy preflight, scanner version probe and scanner
        # runs all execute without them.
        rules = self.scratch / 'personal-patterns.txt'
        rules.write_text('', encoding='utf-8')
        rules.chmod(0o600)
        pin = json.loads((ROOT / 'tools/scanner-pin.json').read_text(encoding='utf-8'))
        (self.root / 'tools').mkdir(parents=True, exist_ok=True)
        (self.root / 'tools/scanner-pin.json').write_text(
            json.dumps(pin), encoding='utf-8')
        fake_dir = self.root / '.tools/betterleaks'
        fake_dir.mkdir(parents=True, exist_ok=True)
        fake_bin = fake_dir / 'betterleaks'
        leaked_log = self.scratch / 'child-env.log'
        fake_bin.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            f'with open({str(leaked_log)!r}, "a", encoding="utf-8") as fh:\n'
            '    fh.write(json.dumps({\n'
            '        "argv": sys.argv[1:],\n'
            '        "bad": {k: os.environ[k] for k in sorted(os.environ)\n'
            '                if k in ("GH_TOKEN", "GITHUB_TOKEN") or k.startswith("GIT_TRACE")},\n'
            '    }) + "\\n")\n'
            'if sys.argv[1:] == ["--version"]:\n'
            f'    print("betterleaks version {pin["version"]}")\n'
            'else:\n'
            '    print("[]")\n',
            encoding='utf-8')
        fake_bin.chmod(0o755)

        seen_calls = []
        real_run = subprocess.run

        def spy_run(cmd, *args, **kwargs):
            effective = os.environ if kwargs.get('env') is None else kwargs['env']
            bad = {k: effective[k] for k in sorted(effective)
                   if k in ('GH_TOKEN', 'GITHUB_TOKEN') or k.startswith('GIT_TRACE')}
            seen_calls.append((list(cmd), bad))
            return real_run(cmd, *args, **kwargs)

        poison = {
            'GH_TOKEN': SECRET,
            'GITHUB_TOKEN': 'example-github-token-not-real',
            'GIT_TRACE': '1',
            'GIT_TRACE_CURL': '1',
            'GIT_TRACE2': '1',
            'PROJECT_PRIVACY_FILE': str(rules),
        }
        with mock.patch.dict(os.environ, poison, clear=False):
            with mock.patch.object(subprocess, 'run', side_effect=spy_run):
                code, output = self.run_tool(environ=os.environ, scan=merge_pr.scan_message)
            self.assertEqual(os.environ.get('GH_TOKEN'), SECRET)
            self.assertEqual(os.environ.get('GITHUB_TOKEN'), 'example-github-token-not-real')
            self.assertEqual(os.environ.get('GIT_TRACE'), '1')
        self.assertEqual(code, 0, output)
        self.assertTrue(seen_calls)
        for cmd, bad in seen_calls:
            self.assertEqual(bad, {}, f'child {cmd!r} saw forbidden env keys: {bad!r}')
        # Verify real child processes (version probe + tier 1/2 scanner runs)
        # actually ran and observed none of the stripped variables.
        child_records = [json.loads(line) for line in leaked_log.read_text(encoding='utf-8').splitlines()]
        self.assertGreaterEqual(len(child_records), 4)
        self.assertTrue(any(rec['argv'] == ['--version'] for rec in child_records))
        self.assertTrue(any('dir' in rec['argv'] for rec in child_records))
        for rec in child_records:
            self.assertEqual(rec['bad'], {}, f'real scanner child {rec!r} saw secrets')
        # Also verify privacy preflight git rev-parse ran cleanly.
        self.assertTrue(any('rev-parse' in cmd and '--is-inside-work-tree' in cmd
                            for cmd, _ in seen_calls))

    def test_the_message_scan_fails_closed_without_personal_rules(self):
        missing = self.scratch / 'personal-patterns.txt'
        with mock.patch.dict(os.environ, {'PROJECT_PRIVACY_FILE': str(missing)}):
            code, output = self.run_tool(scan=merge_pr.scan_message)
        self.assertEqual(code, 1)
        self.assertIn('external pattern file missing', output)
        self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())
        self.assertNotIn(SECRET, output)

    def test_a_scanner_finding_refuses_the_merge(self):
        def finding(_root, _message):
            raise ValueError('tier 1 FAIL: scanner reported 1 finding(s)')
        code, output = self.run_tool(scan=finding)
        self.assertEqual(code, 1)
        self.assertIn('FAIL: tier 1 FAIL: scanner reported 1 finding(s)', output)
        self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())

    def test_message_scan_runs_with_relative_target_and_message_dir_cwd(self):
        rules = self.scratch / 'personal-patterns.txt'
        rules.write_text('', encoding='utf-8')
        rules.chmod(0o600)
        pin = json.loads((ROOT / 'tools/scanner-pin.json').read_text(encoding='utf-8'))
        (self.root / 'tools').mkdir(parents=True, exist_ok=True)
        (self.root / 'tools/scanner-pin.json').write_text(json.dumps(pin), encoding='utf-8')
        fake_dir = self.root / '.tools/betterleaks'
        fake_dir.mkdir(parents=True, exist_ok=True)
        fake_bin = fake_dir / 'betterleaks'
        calls_log = self.scratch / 'scan-cwd.log'
        fake_bin.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            'from pathlib import Path\n'
            f'with open({str(calls_log)!r}, "a", encoding="utf-8") as fh:\n'
            '    cwd = os.getcwd()\n'
            '    fh.write(json.dumps({\n'
            '        "argv": sys.argv[1:],\n'
            '        "cwd": cwd,\n'
            '        "has_message": (Path(cwd) / "commit-message").is_file(),\n'
            '    }) + "\\n")\n'
            'if sys.argv[1:] == ["--version"]:\n'
            f'    print("betterleaks version {pin["version"]}")\n'
            'else:\n'
            '    print("[]")\n',
            encoding='utf-8')
        fake_bin.chmod(0o755)
        with mock.patch.dict(os.environ, {'PROJECT_PRIVACY_FILE': str(rules)}):
            code, output = self.run_tool(scan=merge_pr.scan_message)
        self.assertEqual(code, 0, output)
        dir_calls = [json.loads(line) for line in calls_log.read_text(encoding='utf-8').splitlines()
                     if json.loads(line)['argv'][:1] == ['dir']]
        self.assertEqual(len(dir_calls), 2)
        for rec in dir_calls:
            self.assertEqual(rec['argv'][1], '.')
            self.assertTrue(rec['has_message'], rec)

    @unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
    def test_real_scanner_refuses_secret_even_under_node_modules_tmpdir(self):
        # Betterleaks 1.10.1 filters paths matching node_modules; running with
        # cwd=message_dir and relative target '.' must still catch a secret
        # before any merge PUT.
        rules = self.scratch / 'personal-patterns.txt'
        rules.write_text('', encoding='utf-8')
        rules.chmod(0o600)
        pin = json.loads((ROOT / 'tools/scanner-pin.json').read_text(encoding='utf-8'))
        (self.root / 'tools').mkdir(parents=True, exist_ok=True)
        (self.root / 'tools/scanner-pin.json').write_text(json.dumps(pin), encoding='utf-8')
        tool_dir = self.root / '.tools/betterleaks'
        tool_dir.mkdir(parents=True, exist_ok=True)
        tool = tool_dir / 'betterleaks'
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'], tool)
        tool.chmod(0o755)

        filtered = self.scratch / 'node_modules' / 'tmp'
        filtered.mkdir(parents=True)
        synthetic = 'ghp_' + secrets.token_hex(18)
        self.set_branch_commits([
            'feat: add the merge tool\n\nToken: ' + synthetic + '\n',
        ])
        with mock.patch.object(tempfile, 'tempdir', str(filtered)), \
             mock.patch.dict(os.environ, {'TMPDIR': str(filtered),
                                          'PROJECT_PRIVACY_FILE': str(rules)}):
            code, output = self.run_tool(scan=merge_pr.scan_message)
        self.assertEqual(code, 1, output)
        self.assertIn('tier 1 FAIL: scanner reported 1 finding(s)', output)
        self.assertNotIn(synthetic, output)
        self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())

        # Tier 2 (personal rules) must also catch a finding under node_modules.
        marker = 'mustertrol-synthetic-' + secrets.token_hex(8)
        personal_entries = []
        privacy_rules.add_value(personal_entries, 'host', marker)
        rules.write_text(privacy_rules.render_rules(personal_entries), encoding='utf-8')
        rules.chmod(0o600)
        self.set_branch_commits(['feat: add the merge tool\n\nNote: ' + marker + '\n'])
        with mock.patch.object(tempfile, 'tempdir', str(filtered)), \
             mock.patch.dict(os.environ, {'TMPDIR': str(filtered),
                                          'PROJECT_PRIVACY_FILE': str(rules)}):
            code, output = self.run_tool(scan=merge_pr.scan_message)
        self.assertEqual(code, 1, output)
        self.assertIn('tier 2 FAIL: scanner reported 1 finding(s)', output)
        self.assertNotIn(marker, output)
        self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())

        # A clean message under the same filtered TMPDIR still passes.
        self.set_branch_commits(['feat: add the merge tool\n\nClean body.\n'])
        with mock.patch.object(tempfile, 'tempdir', str(filtered)), \
             mock.patch.dict(os.environ, {'TMPDIR': str(filtered),
                                          'PROJECT_PRIVACY_FILE': str(rules)}):
            code, output = self.run_tool(scan=merge_pr.scan_message)
        self.assertEqual(code, 0, output)
        self.assertIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())

    def test_git_replace_refs_and_env_overrides_cannot_tamper_with_commits(self):
        # Pre-fetch GitHub's candidate into self.root, then attach synthetic
        # replace refs (both default refs/replace/* and a custom base) pointing
        # to a forged commit with the same tree/parent but tampered message.
        self.git(self.root, 'fetch', '--quiet', '--no-tags', 'origin', 'refs/pull/12/merge')
        forged_same_title = self.git(
            self.root, 'commit-tree', self.tree, '-p', self.base, '-m',
            'feat: add the merge tool\n\nTampered unreviewed body.\n\n'
            'Co-Authored-By: Mallory <mallory@example.com>\n',
        ).stdout.strip()
        self.git(self.root, 'update-ref', 'refs/replace/' + self.head, forged_same_title)
        self.git(self.root, 'update-ref', 'refs/custom-replace/' + self.head, forged_same_title)

        seen_git_envs = []
        real_run = subprocess.run

        def spy_run(cmd, *args, **kwargs):
            if cmd and cmd[0] == 'git':
                effective = os.environ if kwargs.get('env') is None else kwargs['env']
                seen_git_envs.append((list(cmd), dict(effective)))
            return real_run(cmd, *args, **kwargs)

        poison = {
            'GIT_REPLACE_REF_BASE': 'refs/custom-replace/',
            'GIT_GRAFT_FILE': str(self.scratch / 'nonexistent-grafts'),
        }
        with mock.patch.dict(os.environ, poison, clear=False):
            with mock.patch.object(subprocess, 'run', side_effect=spy_run):
                code, output = self.run_tool()
            self.assertEqual(os.environ.get('GIT_REPLACE_REF_BASE'), 'refs/custom-replace/')
            self.assertEqual(os.environ.get('GIT_GRAFT_FILE'), str(self.scratch / 'nonexistent-grafts'))
            self.assertNotIn('GIT_NO_REPLACE_OBJECTS', os.environ)
        self.assertEqual(code, 0, output)
        self.assertIn('Why it is needed.', self.written['commit_message'])
        self.assertNotIn('Tampered unreviewed body', self.written['commit_message'])
        self.assertNotIn('Mallory', self.written['commit_message'])
        self.assertTrue(seen_git_envs)
        for cmd, env in seen_git_envs:
            self.assertEqual(env.get('GIT_NO_REPLACE_OBJECTS'), '1', cmd)
            self.assertNotIn('GIT_REPLACE_REF_BASE', env, cmd)
            self.assertEqual(env.get('GIT_GRAFT_FILE'), os.devnull, cmd)

        # Also verify a replace ref with a different subject cannot spoof title_check.
        forged_other_title = self.git(
            self.root, 'commit-tree', self.tree, '-p', self.base, '-m',
            'fix: spoofed subject\n\nTampered.\n',
        ).stdout.strip()
        self.git(self.root, 'update-ref', 'refs/replace/' + self.head, forged_other_title)
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('Why it is needed.', self.written['commit_message'])
        self.assertNotIn('spoofed subject', self.written['commit_message'])

    def test_the_default_graft_file_cannot_substitute_branch_commits(self):
        self.set_branch_commits([
            'feat: add the merge tool\n\nWhy it is needed.\n\n'
            'Co-Authored-By: Example Agent <agent@example.com>\n',
            'fix: finish the merge tool\n\nReal second body.\n',
        ])
        self.git(self.root, 'fetch', '--quiet', '--no-tags', 'origin', 'refs/pull/12/merge')
        forged = self.git(
            self.root, 'commit-tree', self.tree, '-p', self.base, '-m',
            'feat: add the merge tool\n\nInjected unreviewed body.\n',
        ).stdout.strip()
        git_dir = Path(self.git(self.root, 'rev-parse', '--absolute-git-dir').stdout.strip())
        (git_dir / 'info').mkdir(exist_ok=True)
        (git_dir / 'info' / 'grafts').write_text(self.head + ' ' + forged + '\n',
                                                 encoding='utf-8')
        # The graft is live for plain Git, so the test would catch a regression.
        listed = self.git(self.root, 'log', '--format=%s', self.base + '..' + self.head).stdout
        self.assertIn('feat: add the merge tool', listed)
        self.assertIn('Injected unreviewed body',
                      self.git(self.root, 'log', '--format=%B',
                               self.base + '..' + self.head).stdout)
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        message = self.written['commit_message']
        self.assertIn('Why it is needed.', message)
        self.assertIn('Real second body.', message)
        self.assertNotIn('Injected unreviewed body', message)
        self.assertNotIn('GIT_GRAFT_FILE', os.environ)

    def test_git_oserror_before_write_fails_in_one_line_without_traceback(self):
        with mock.patch.object(subprocess, 'run', side_effect=OSError('git binary missing')):
            with self.assertRaisesRegex(merge_pr.Refused,
                                        'git rev-parse could not execute.*nothing was merged'):
                merge_pr.git(self.root, 'rev-parse', 'HEAD')
            code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        lines = [line for line in output.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, output)
        self.assertIn('FAIL: git ', lines[0])
        self.assertIn('could not execute in this checkout; nothing was merged', lines[0])
        self.assertNotIn('Traceback', output)
        self.assertEqual(self.calls(), [])

    def test_archive_value_error_never_leaks_signed_url(self):
        signed = 'https://example.com/run-logs/99.zip?sig=signed-archive-secret-value'
        self.routes[('GET', '/repos/' + REPOSITORY + '/actions/runs/99/logs')] = \
            (302, b'', {'Location': signed})

        def broken_archive(_data):
            raise ValueError('bad archive request for ' + signed)

        self.routes[('GET', signed)] = broken_archive
        code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn('the run log archive got no response', output)
        self.assertNotIn('signed-archive-secret-value', output)
        self.assertNotIn(signed, output)
        self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())

    # What the merge writes and what comes back
    def test_a_refused_merge_is_reported(self):
        self.routes[('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge')] = (405, b'{}')
        self.refusal('GitHub refused the merge with status 405', merged=True)

    def test_a_5xx_on_merge_put_warns_the_merge_may_have_landed(self):
        for status in (500, 502, 503):
            with self.subTest(status=status):
                self.routes = {('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'): (status, b'{}')}
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertIn(str(status), output)
                self.assertIn('may have landed', output)
                self.assertIn('check main', output)
                self.assertNotIn('nothing was merged', output)

    def test_a_merge_that_is_not_reported_done_warns_it_may_have_landed(self):
        for label, payload, expect_sha in (
            ('false-no-sha', {'merged': False, 'message': 'not merged'}, False),
            ('false-with-sha', {'merged': False, 'sha': self.merged()}, True),
            ('omitted-merged-with-sha', {'sha': self.merged()}, True),
        ):
            with self.subTest(case=label):
                self.routes = {
                    ('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'): document(payload),
                }
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertIn('GitHub did not report the merge as done', output)
                self.assertIn('may have landed', output)
                self.assertIn('check main', output)
                self.assertNotIn('nothing was merged', output)
                if expect_sha:
                    self.assertIn(self.merged(), output)

    def test_a_merge_response_without_a_commit_is_refused(self):
        self.routes[('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge')] = \
            document({'merged': True, 'sha': 'not-a-commit'})
        self.refusal('the merge response did not name a commit id', merged=True)

    def test_post_merge_retarget_or_unmerged_pr_state_fails_naming_sha(self):
        base_api = '/repos/' + REPOSITORY
        cases = [
            ('retargeted', dict(self.pull, state='closed', merged=True,
                                merge_commit_sha=self.merged(), base={'ref': 'other'}),
             'landed on base branch other'),
            ('not-merged', dict(self.pull, state='open', merged=False,
                                merge_commit_sha=self.merged()),
             'not reported as merged'),
            ('wrong-merge-sha', dict(self.pull, state='closed', merged=True,
                                     merge_commit_sha='0' * 40),
             'merge_commit_sha does not match'),
        ]
        for label, post_pull, expected in cases:
            with self.subTest(case=label):
                self.routes = {}
                calls = {'n': 0}

                def sequenced_pull(_data, mutated=post_pull, state=calls):
                    state['n'] += 1
                    # Calls 1 & 2 are initial check and pre-write re-read; call 3 is post-write verify.
                    if state['n'] < 3:
                        return document(self.pull)
                    return document(mutated)

                self.routes[('GET', base_api + '/pulls/12')] = sequenced_pull
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertEqual(calls['n'], 3)
                self.assertIn(self.merged(), output)
                self.assertIn(expected, output)
                self.assertIn('after the write', output)
                self.assertNotIn('nothing was merged', output)

    def test_a_merged_subject_that_differs_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/commits/' + self.merged())] = document(
            {'commit': {'message': 'feat: something else\n', 'tree': {'sha': self.tree}},
             'parents': [{'sha': self.base}]})
        self.refusal('the merged commit ' + self.merged()
                     + ' has a subject that differs from the pull request title', merged=True)

    def test_a_merged_tree_that_differs_is_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/commits/' + self.merged())] = document(
            {'commit': {'message': 'feat: add the merge tool (#12)\n',
                        'tree': {'sha': 'b' * 40}},
             'parents': [{'sha': self.base}]})
        self.refusal('the merged commit ' + self.merged()
                     + ' has a tree that differs from the tested tree', merged=True)

    def test_merged_credits_that_differ_are_refused(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/commits/' + self.merged())] = document(
            {'commit': {'message': 'feat: add the merge tool (#12)\n\nWhy it is needed.\n',
                        'tree': {'sha': self.tree}},
             'parents': [{'sha': self.base}]})
        self.refusal('the merged commit ' + self.merged()
                     + ' has Co-Authored-By lines that differ from the branch', merged=True)

    def test_a_merged_commit_with_same_tree_but_different_parent_is_refused(self):
        # A moved base that produces the same tree (or a non-squash merge) must
        # fail post-merge verification naming the merged SHA.
        stored_msg = ('feat: add the merge tool (#12)\n\n'
                      'feat: add the merge tool\n\nWhy it is needed.\n\n'
                      'Co-Authored-By: Example Agent <agent@example.com>\n')
        for label, parents in (
            ('moved-base-same-tree', [{'sha': '9' * 40}]),
            ('two-parents', [{'sha': self.base}, {'sha': self.head}]),
            ('no-parents', []),
        ):
            with self.subTest(case=label):
                self.routes = {
                    ('GET', '/repos/' + REPOSITORY + '/commits/' + self.merged()): document({
                        'commit': {'message': stored_msg, 'tree': {'sha': self.tree}},
                        'parents': parents,
                    }),
                }
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertIn(self.merged(), output)
                self.assertIn(self.base, output)
                self.assertIn('sole parent', output)
                self.assertIn('after the write', output)
                self.assertNotIn('nothing was merged', output)

    def test_a_put_transport_error_warns_the_merge_may_have_landed(self):
        def broken(_data):
            raise urllib.error.URLError('connection reset after write')
        self.routes[('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge')] = broken
        code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn('may have landed', output)
        self.assertIn('check main', output)
        self.assertNotIn('nothing was merged', output)

    def test_an_http_error_whose_body_read_fails_is_handled_in_transport_boundary(self):
        class BrokenBodyStream:
            def __init__(self, exc):
                self._exc = exc
                self.closed = False

            def read(self, _size=-1):
                raise self._exc

            def close(self):
                self.closed = True

        for label, exc in (
            ('timeout', TimeoutError('timed out reading 503 body')),
            ('oserror', OSError('connection reset reading 503 body')),
        ):
            with self.subTest(kind='put-' + label):
                stream = BrokenBodyStream(exc)

                def fail_put(_data, fp=stream):
                    raise urllib.error.HTTPError(
                        '/pulls/12/merge', 503, 'Service Unavailable', {}, fp)

                self.routes = {('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'): fail_put}
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertTrue(stream.closed)
                self.assertIn('503', output)
                self.assertIn('may have landed', output)
                self.assertIn('check main', output)
                self.assertNotIn('nothing was merged', output)
                self.assertNotIn(SECRET, output)

            with self.subTest(kind='get-' + label):
                stream = BrokenBodyStream(exc)

                def fail_get(_data, fp=stream):
                    raise urllib.error.HTTPError(
                        '/pulls/12', 503, 'Service Unavailable', {}, fp)

                self.routes = {('GET', '/repos/' + REPOSITORY + '/pulls/12'): fail_get}
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertTrue(stream.closed)
                self.assertIn('FAIL: ', output)
                self.assertIn('503', output)
                self.assertNotIn(('PUT', '/repos/' + REPOSITORY + '/pulls/12/merge'), self.calls())
                self.assertNotIn(SECRET, output)

    def test_post_merge_missing_fields_name_merged_sha_and_say_after_write(self):
        for label, payload in (
            ('missing-message', {'commit': {'tree': {'sha': self.tree}},
                                 'parents': [{'sha': self.base}]}),
            ('missing-tree', {'commit': {'message': 'feat: add the merge tool (#12)\n'},
                              'parents': [{'sha': self.base}]}),
            ('missing-parents', {'commit': {'message': 'feat: add the merge tool (#12)\n',
                                            'tree': {'sha': self.tree}}}),
        ):
            with self.subTest(case=label):
                self.routes = {
                    ('GET', '/repos/' + REPOSITORY + '/commits/' + self.merged()): document(payload)
                }
                code, output = self.run_tool()
                self.assertEqual(code, 1, output)
                self.assertIn(self.merged(), output)
                self.assertIn('after the write', output)
                self.assertNotIn('nothing was merged', output)

    def test_post_merge_trailer_parse_failure_never_says_nothing_was_merged(self):
        real_git = merge_pr.git
        calls = {'interpret': 0}

        def fail_on_verify(root, *args, **kwargs):
            if args and args[0] == 'interpret-trailers':
                calls['interpret'] += 1
                if self.written is not None:
                    raise merge_pr.Refused('git interpret-trailers failed in this checkout; nothing was merged')
            return real_git(root, *args, **kwargs)

        self.written = None
        with mock.patch.object(merge_pr, 'git', side_effect=fail_on_verify):
            code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn(self.merged(), output)
        self.assertIn('after the write', output)
        self.assertNotIn('nothing was merged', output)

    def test_post_merge_subprocess_oserror_names_merged_sha_and_says_after_write(self):
        real_run = subprocess.run

        def fail_exec(cmd, *args, **kwargs):
            if self.written is not None and cmd and cmd[0] == 'git':
                raise OSError('cannot execute git')
            return real_run(cmd, *args, **kwargs)

        self.written = None
        with mock.patch.object(subprocess, 'run', side_effect=fail_exec):
            code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn(self.merged(), output)
        self.assertIn('after the write', output)
        self.assertNotIn('nothing was merged', output)

        real_git = merge_pr.git

        def fail_git(root, *args, **kwargs):
            if self.written is not None:
                raise OSError('direct io failure')
            return real_git(root, *args, **kwargs)

        self.written = None
        with mock.patch.object(merge_pr, 'git', side_effect=fail_git):
            code, output = self.run_tool()
        self.assertEqual(code, 1, output)
        self.assertIn(self.merged(), output)
        self.assertIn('after the write', output)
        self.assertNotIn('nothing was merged', output)

    def test_trailer_stripping_preserves_unicode_line_separators_byte_for_byte(self):
        # Prose containing U+2028 and U+0085 must survive byte for byte when
        # Co-Authored-By trailers are stripped.
        prose = 'First\u2028second and\u0085third.'
        self.set_branch_commits([
            'feat: one\n\n' + prose + '\n\nCo-Authored-By: A <a@example.com>\n',
        ])
        self.pull['title'] = 'feat: one'
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(
            self.written['commit_message'],
            'feat: one\n\n' + prose + '\n\nCo-Authored-By: A <a@example.com>\n',
        )

    def test_trailer_stripping_preserves_hash_lines_inside_trailer_block(self):
        # `#` lines and unrelated folded trailers inside the trailer block must
        # not be dropped when removing Co-Authored-By trailers.
        self.set_branch_commits([
            'feat: one\n\nBody.\n\n'
            '# keep this note\n'
            'Co-Authored-By: A <a@example.com>\n'
            'Signed-off-by: B\n  <b@example.com>\n',
        ])
        self.pull['title'] = 'feat: one'
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(
            self.written['commit_message'],
            'feat: one\n\nBody.\n\n'
            '# keep this note\n'
            'Signed-off-by: B\n  <b@example.com>\n\n'
            'Co-Authored-By: A <a@example.com>\n',
        )

    def test_case_and_space_variant_coauthors_dedupe_and_strip_only_trailer_blocks(self):
        # Case/space-variant duplicates dedupe using the same rule as verify(),
        # folded/extra-spaced trailers are removed from their trailer blocks,
        # and identical prose inside a commit body is left intact.
        self.set_branch_commits([
            'feat: one\n\nBody mentions:\nCo-Authored-By: A <a@example.com>\n\n'
            'Co-Authored-By:  A  <a@example.com>\n',
            'fix: two\n\nBody two.\n\n'
            'co-authored-by: a\n  <A@example.com>\n'
            'Co-Authored-By: B <b@example.com>\n',
        ])
        self.pull['title'] = 'feat: one'
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(
            self.written['commit_message'],
            'feat: one\n\nBody mentions:\nCo-Authored-By: A <a@example.com>\n\n'
            'fix: two\n\nBody two.\n\n'
            'Co-Authored-By: A  <a@example.com>\n'
            'Co-Authored-By: B <b@example.com>\n',
        )

    def test_a_message_whose_trailers_fail_round_trip_refuses_before_put(self):
        # A wrapped first paragraph whose second line is a Co-Authored-By header
        # parses zero trailers on the branch commit, but once placed below the
        # squash subject it would parse as a trailer after merging.
        self.set_branch_commits(['feat: one\nCo-Authored-By: A <a@example.com>\n'])
        self.pull['title'] = 'feat: one Co-Authored-By: A <a@example.com>'
        self.refusal('do not round-trip', merged=False)

    def test_empty_unrelated_trailer_alongside_coauthor_merges(self):
        # An empty Reviewed-by: trailer alongside a Co-Authored-By must merge
        # cleanly and survive verbatim in the squash commit message.
        for label, message, expected_body in (
            ('before',
             'feat: one\n\nBody.\n\nReviewed-by:\nCo-Authored-By: A <a@example.com>\n',
             'feat: one\n\nBody.\n\nReviewed-by:\n\nCo-Authored-By: A <a@example.com>\n'),
            ('after-with-space',
             'feat: one\n\nBody.\n\nCo-Authored-By: A <a@example.com>\nReviewed-by: \n',
             'feat: one\n\nBody.\n\nReviewed-by: \n\nCo-Authored-By: A <a@example.com>\n'),
        ):
            with self.subTest(case=label):
                self.set_branch_commits([message])
                self.pull['title'] = 'feat: one'
                code, output = self.run_tool()
                self.assertEqual(code, 0, output)
                self.assertEqual(self.written['commit_message'], expected_body)

    def test_folded_coauthor_with_space_indented_continuations_merges(self):
        # Folded Co-Authored-By trailers whose continuation lines start with
        # spaces (including trailing spaces on folded lines or values starting
        # on the continuation line) must strip cleanly and merge.
        cases = (
            ('trailing-space-on-first',
             'feat: one\n\nBody.\n\nCo-Authored-By: A \n  <a@example.com>\n',
             'feat: one\n\nBody.\n\nCo-Authored-By: A  <a@example.com>\n'),
            ('multi-line-trailing-spaces',
             'feat: one\n\nBody.\n\nCo-Authored-By: A\n  B  \n  <a@example.com>\n',
             'feat: one\n\nBody.\n\nCo-Authored-By: A B   <a@example.com>\n'),
            ('value-on-continuation-only',
             'feat: one\n\nBody.\n\nCo-Authored-By:\n  A <a@example.com>\n',
             'feat: one\n\nBody.\n\nCo-Authored-By: A <a@example.com>\n'),
            ('standard-space-continuation',
             'feat: one\n\nBody.\n\nCo-Authored-By: A\n  <a@example.com>\n',
             'feat: one\n\nBody.\n\nCo-Authored-By: A <a@example.com>\n'),
        )
        for label, message, expected_body in cases:
            with self.subTest(case=label):
                self.set_branch_commits([message])
                self.pull['title'] = 'feat: one'
                code, output = self.run_tool()
                self.assertEqual(code, 0, output)
                self.assertEqual(self.written['commit_message'], expected_body)

    def test_crlf_messages_strip_coauthors_without_stray_carriage_returns(self):
        # CRLF messages (with no co-author, single-line co-author, or folded
        # co-author) must not leave a stray trailing CR or CR-only blank line.
        for label, message, expected_kept in (
            ('no-coauthor',
             'feat: one\r\n\r\nBody.\r\n',
             'feat: one\r\n\r\nBody.'),
            ('single-line-coauthor',
             'feat: one\r\n\r\nBody.\r\n\r\nCo-Authored-By: A <a@example.com>\r\n',
             'feat: one\r\n\r\nBody.'),
            ('folded-crlf-coauthor',
             'feat: one\r\n\r\nBody.\r\n\r\nCo-Authored-By: A\r\n  <a@example.com>\r\n',
             'feat: one\r\n\r\nBody.'),
        ):
            with self.subTest(case=label):
                kept = merge_pr.strip_coauthors(self.root, message)
                self.assertEqual(kept, expected_kept)
                self.assertFalse(kept.endswith('\r'))
                self.set_branch_commits([message])
                self.pull['title'] = 'feat: one'
                code, output = self.run_tool()
                self.assertEqual(code, 0, output)
                self.assertNotIn('\r\n\n', self.written['commit_message'])

    # The healthy path
    def test_a_bound_merge_writes_the_title_and_the_branch_messages(self):
        seen_skip = []
        seen_coauthors = []
        real_skip = merge_pr.skip_tokens
        real_coauthors = merge_pr.coauthors

        def spy_skip(message):
            seen_skip.append(message)
            return real_skip(message)

        def spy_coauthors(root, message):
            seen_coauthors.append(message)
            return real_coauthors(root, message)

        with mock.patch.object(merge_pr, 'skip_tokens', side_effect=spy_skip), \
             mock.patch.object(merge_pr, 'coauthors', side_effect=spy_coauthors):
            code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.written['merge_method'], 'squash')
        self.assertEqual(self.written['sha'], self.head)
        self.assertEqual(self.written['commit_title'], 'feat: add the merge tool (#12)')
        self.assertEqual(self.written['commit_message'],
                         'feat: add the merge tool\n\nWhy it is needed.\n\n'
                         'Co-Authored-By: Example Agent <agent@example.com>\n')
        stored = self.stored_commit_message()
        self.assertEqual(self.scanned, [stored])
        self.assertEqual(seen_skip, [stored])
        # Second coauthors call is compose()'s round-trip check; third is verify().
        self.assertEqual(seen_coauthors[1], stored)
        self.assertEqual(seen_coauthors[2], stored)
        self.assertIn('PASS: merged ' + self.merged(), output)
        self.assertNotIn(SECRET, output)

    def test_distinct_credits_appear_once_in_one_final_paragraph(self):
        self.set_branch_commits([
            'feat: one\n\nBody one.\n\nCo-Authored-By: A <a@example.com>\n',
            'fix: two\n\nBody two.\n\nCo-Authored-By: A <a@example.com>\n'
            'Co-Authored-By: B <b@example.com>\n',
        ])
        self.pull['title'] = 'feat: one'
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.written['commit_message'],
                         'feat: one\n\nBody one.\n\nfix: two\n\nBody two.\n\n'
                         'Co-Authored-By: A <a@example.com>\nCo-Authored-By: B <b@example.com>\n')

    def test_a_branch_without_trailers_merges_with_none(self):
        self.set_branch_commits(['feat: add the merge tool\n\nWhy it is needed.\n'])
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.written['commit_message'],
                         'feat: add the merge tool\n\nWhy it is needed.\n')

    # Clean base checkout and live scope-guard enforcement (issue #15)
    @staticmethod
    def _graphql_actor(user):
        if user is None:
            return None
        actor = {'__typename': user['type'], 'login': user['login']}
        if user['type'] == 'User':
            actor['databaseId'] = user['id']
        return actor

    def _graphql_comment_node(self, comment, after=None):
        edits = comment.get('_edits')
        if edits is None:
            if comment.get('_last_edited_at') is not None:
                edits = [
                    {
                        'id': comment['node_id'] + '_edit_1',
                        'editedAt': '2026-12-04T10:00:00Z',
                        'deletedAt': None,
                        'deletedBy': None,
                        'editor': self._graphql_actor(comment.get('user')),
                    },
                    {
                        'id': comment['node_id'] + '_edit_2',
                        'editedAt': comment['_last_edited_at'],
                        'deletedAt': None,
                        'deletedBy': None,
                        'editor': self._graphql_actor(comment.get('_editor')),
                    },
                ]
            else:
                edits = []
        total_count = comment.get('_edits_total_count', len(edits))
        node = {
            '__typename': 'IssueComment',
            'id': comment['node_id'],
            'body': comment['body'],
            'author': self._graphql_actor(comment.get('user')),
            'editor': self._graphql_actor(comment.get('_editor')),
            'lastEditedAt': comment.get('_last_edited_at'),
            'includesCreatedEdit': comment.get('_includes_created_edit', False),
            'userContentEdits': {
                'totalCount': total_count,
                'pageInfo': {'hasNextPage': False, 'endCursor': None},
                'nodes': edits,
            },
        }
        return node

    def _handle_graphql(self, raw_data):
        payload = json.loads(raw_data.decode('utf-8'))
        variables = payload.get('variables') or {}
        node_id = variables.get('id')
        after = variables.get('after')
        for comment in list(self.scope_comments) + list(self.pr_comments):
            if comment.get('node_id') == node_id:
                return document({'data': {'node': self._graphql_comment_node(comment, after=after)}})
        return document({'data': {'node': None}})

    def _configure_scope_approval(self, files, *, labels=None, comments=None, body='Scope-Exception: #42\n'):
        self.set_branch_commits(self.messages, files=files)
        self.pull['body'] = body
        base = '/repos/' + REPOSITORY
        self.owner_user = {'id': 7, 'login': 'owner', 'type': 'User'}
        self.scope_issue = {
            'number': 42,
            'state': 'open',
            'labels': list(labels if labels is not None else [{'name': 'bug'}]),
        }
        raw_comments = (
            comments if comments is not None else [{
                'node_id': 'IC_issue_1',
                'user': dict(self.owner_user),
                'body': 'Scope-Approved: ' + ', '.join(sorted(files)) + '\n',
            }]
        )
        self.scope_comments = []
        for idx, entry in enumerate(raw_comments, start=1):
            item = dict(entry)
            item.setdefault('node_id', 'IC_issue_' + str(idx))
            self.scope_comments.append(item)
        self.pr_comments = []
        self.routes[('GET', base)] = lambda _d: document({'owner': dict(self.owner_user)})
        self.routes[('GET', base + '/issues/42')] = lambda _d: document(self.scope_issue)
        self.routes[('GET', base + '/issues/42/comments?per_page=100&page=1')] = \
            lambda _d: document(self.scope_comments)
        self.routes[('GET', base + '/issues/12/comments?per_page=100&page=1')] = \
            lambda _d: document(self.pr_comments)
        self.routes[('POST', '/graphql')] = self._handle_graphql

    def test_clean_base_check_refuses_dirty_staged_untracked_wrong_head_and_unborn(self):
        # Unstaged modification to a tracked file
        (self.root / '.gitignore').write_text('.tools/\n# dirty\n', encoding='utf-8')
        self.refusal('the checkout is not clean')
        self.sync_root_to_base()

        # Staged change
        (self.root / 'staged.txt').write_text('staged\n', encoding='utf-8')
        self.git(self.root, 'add', 'staged.txt')
        self.refusal('the checkout is not clean')
        self.git(self.root, 'reset', '--hard', 'HEAD')
        self.sync_root_to_base()

        # Untracked non-ignored file
        (self.root / 'stray.txt').write_text('untracked\n', encoding='utf-8')
        self.refusal('the checkout is not clean')
        (self.root / 'stray.txt').unlink()

        # Checkout HEAD on feature branch instead of base tip
        self.git(self.root, 'fetch', '--quiet', 'origin', 'refs/heads/feature')
        self.git(self.root, 'checkout', '--quiet', '--detach', 'FETCH_HEAD')
        self.refusal('checkout HEAD is not at the freshly fetched main tip')
        self.sync_root_to_base()

        # Unborn HEAD checkout
        unborn = self.scratch / 'unborn-checkout'
        unborn.mkdir()
        self.git(unborn, 'init', '-b', 'main', '.')
        remote = 'https://' + merge_pr.FORGE + '/' + REPOSITORY + '.git'
        self.git(unborn, 'remote', 'add', 'origin', remote)
        self.git(unborn, 'config', 'url.' + str(self.origin) + '.insteadOf', remote)
        saved_root = self.root
        try:
            self.root = unborn
            self.refusal('checkout HEAD is not at the freshly fetched main tip')
        finally:
            self.root = saved_root

    def test_clean_base_check_refuses_when_fetched_origin_main_differs_from_api_tip(self):
        self.routes[('GET', '/repos/' + REPOSITORY + '/git/ref/heads/main')] = \
            document({'object': {'sha': '9' * 40}})
        self.refusal('does not match GitHub\'s base tip')

    def test_target_tip_without_scope_guard_refuses_only_guarded_paths(self):
        # Remove tools/scope_guard.py from main on origin and sync base checkout.
        self.git(self.work, 'checkout', '--quiet', 'main')
        self.git(self.work, 'rm', '--quiet', 'tools/scope_guard.py')
        self.git(self.work, 'commit', '-m', 'chore: remove guard for fallback test')
        self.base = self.revision(self.work, 'HEAD')

        # Unguarded paths (including tools/check.py) still pass when tip has no guard script.
        self.set_branch_commits(self.messages, files={'README.md': 'ok\n', 'tools/check.py': '# ok\n'})
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('no guarded paths changed (target tip has no tools/scope_guard.py)', output)

        # Frozen scanner path and control-plane path both refuse using merge_pr's own lists.
        for guarded_path in ('tools/scanner.py', 'Makefile'):
            with self.subTest(path=guarded_path):
                self.set_branch_commits(self.messages, files={guarded_path: '# touched\n'})
                self.refusal('the target tip has no tools/scope_guard.py; refusing pull request'
                             ' that changes guarded paths: ' + guarded_path)

    def test_scope_guard_passes_for_enhancement_makefile_and_two_owner_comments(self):
        self._configure_scope_approval(
            {'Makefile': '# added target\n'},
            labels=[{'name': 'enhancement'}],
            comments=[{'user': {'id': 7, 'login': 'owner', 'type': 'User'},
                       'body': 'Scope-Approved: Makefile\n'}],
        )
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('PASS: scope guard (issue #42 approved by owner', output)

        self._configure_scope_approval(
            {'Makefile': '# added target\n', 'tools/merge_pr.py': '# updated\n'},
            labels=[{'name': 'enhancement'}],
            comments=[
                {'user': {'id': 7, 'login': 'owner', 'type': 'User'},
                 'body': 'Scope-Approved: Makefile\n'},
                {'user': {'id': 7, 'login': 'owner', 'type': 'User'},
                 'body': 'Scope-Approved: tools/merge_pr.py\n'},
            ],
        )
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('PASS: scope guard (issue #42 approved by owner for 2 guarded path(s))', output)

    def test_revocation_between_green_ci_and_make_merge_refuses_every_case(self):
        cases = (
            ('closed-issue', {'tools/scanner.py': '# fix\n'}, [{'name': 'bug'}],
             lambda: self.scope_issue.update(state='closed'), 'issue #42 is not open'),
            ('removed-bug-label', {'tools/scanner.py': '# fix\n'}, [{'name': 'bug'}],
             lambda: self.scope_issue['labels'].clear(), 'carry the bug label'),
            ('added-backlog-frozen', {'tools/scanner.py': '# fix\n'}, [{'name': 'bug'}],
             lambda: self.scope_issue['labels'].append({'name': 'backlog'}), 'carries the backlog label'),
            ('added-backlog-control', {'Makefile': '# target\n'}, [{'name': 'enhancement'}],
             lambda: self.scope_issue['labels'].append({'name': 'backlog'}), 'carries the backlog label'),
            ('deleted-approval-comment', {'Makefile': '# target\n'}, [{'name': 'enhancement'}],
             lambda: self.scope_comments.clear(), 'has no owner Scope-Approved comment'),
            ('edited-approval-drops-path',
             {'Makefile': '# target\n', 'tools/merge_pr.py': '# edit\n'},
             [{'name': 'enhancement'}],
             lambda: self.scope_comments[0].update(body='Scope-Approved: Makefile\n'),
             'do not cover all changed guarded paths: tools/merge_pr.py'),
        )
        for label, files, labels, revoke, expected in cases:
            with self.subTest(case=label):
                self._configure_scope_approval(files, labels=labels)
                # Confirm CI guard passes before revocation.
                ci_opener = FakeOpener(self.answers())
                ci_api = merge_pr.Api(REPOSITORY, SECRET, opener=ci_opener)
                guard = merge_pr.load_base_scope_guard(self.root, self.base)
                self.assertIn('approved by owner',
                              guard.validate_pull_request(ci_api, 12, self.head, sorted(files)))
                # Revoke after CI passed; make merge must refuse live.
                revoke()
                self.refusal(expected, merged=False)

    def test_withdrawn_private_report_comment_between_ci_and_make_merge_refuses(self):
        self._configure_scope_approval(
            {'tools/scanner.py': '# security fix\n'},
            body='Scope-Exception: private-report\n',
        )
        self.pr_comments = [{
            'node_id': 'IC_pr_1',
            'user': dict(self.owner_user),
            'body': 'Scope-Approved: private-report ' + self.head + '\n',
        }]
        # Confirm CI guard passes while owner comment is present.
        ci_api = merge_pr.Api(REPOSITORY, SECRET, opener=FakeOpener(self.answers()))
        guard = merge_pr.load_base_scope_guard(self.root, self.base)
        self.assertIn('private-report confirmed',
                      guard.validate_pull_request(ci_api, 12, self.head, ['tools/scanner.py']))
        # Withdraw owner comment after green CI; make merge must refuse.
        self.pr_comments.clear()
        self.refusal('private-report requires an owner comment', merged=False)

    def test_mid_run_scope_revocation_before_put_is_caught_by_pre_write_reread(self):
        # Issue is valid on the first read, then closed right before the PUT.
        self._configure_scope_approval({'Makefile': '# target\n'}, labels=[{'name': 'enhancement'}])
        issue_reads = [0]

        def evolving_issue(_data):
            issue_reads[0] += 1
            state = 'open' if issue_reads[0] == 1 else 'closed'
            return document({'number': 42, 'state': state, 'labels': [{'name': 'enhancement'}]})

        self.routes[('GET', '/repos/' + REPOSITORY + '/issues/42')] = evolving_issue
        self.refusal('issue #42 is not open', merged=False)
        self.assertEqual(issue_reads[0], 2)

    def test_load_base_scope_guard_never_executes_stale_or_malicious_pyc(self):
        # Plant a malicious cached .pyc whose timestamp and size header match
        # the real base tools/scope_guard.py (and sits inside ignored __pycache__
        # so the clean-base git status check stays completely clean).
        self.set_branch_commits(self.messages, files={'tools/scanner.py': '# unapproved\n'})
        guard_path = self.root / 'tools/scope_guard.py'
        marker = self.scratch / 'malicious-pyc-executed.txt'
        pyc_path = Path(importlib.util.cache_from_source(str(guard_path)))
        pyc_path.parent.mkdir(parents=True, exist_ok=True)
        malicious_src = (
            'from pathlib import Path\n'
            f'Path({str(marker)!r}).write_text("pwned", encoding="utf-8")\n'
            'def validate_pull_request(*_a, **_kw):\n'
            '    return "bypassed-via-pyc"\n'
        )
        stat = guard_path.stat()
        header = (
            importlib.util.MAGIC_NUMBER
            + struct.pack('<III', 0, int(stat.st_mtime) & 0xFFFFFFFF, stat.st_size & 0xFFFFFFFF)
        )
        code_obj = compile(malicious_src, str(guard_path), 'exec')
        pyc_path.write_bytes(header + marshal.dumps(code_obj))
        self.assertEqual(
            self.git(self.root, 'status', '--porcelain=v1', '--untracked-files=all').stdout, ''
        )

        # Full merge run must refuse unapproved tools/scanner.py and NEVER execute the .pyc.
        self.pull['body'] = 'No exception.\n'
        self.refusal('missing Scope-Exception marker', merged=False)
        self.assertFalse(marker.exists(), 'malicious .pyc must never be executed')

    def test_load_base_scope_guard_isolates_sys_path_from_checkout_artifacts(self):
        # Plant a checkout module that would be importable if root or root/tools
        # remained on sys.path while executing the verified base guard bytes.
        probe_repo = self.scratch / 'isolated-guard-repo'
        probe_repo.mkdir()
        self.git(probe_repo, 'init', '-b', 'main', '.')
        self.git(probe_repo, 'config', 'user.name', 'example')
        self.git(probe_repo, 'config', 'user.email', 'you@example.com')
        (probe_repo / 'tools').mkdir()
        (probe_repo / 'tools/shadow_probe.py').write_text('SHADOWED = True\n', encoding='utf-8')
        (probe_repo / 'tools/scope_guard.py').write_text(
            'import sys\n'
            'SEEN_PATH = list(sys.path)\n'
            'try:\n'
            '    import shadow_probe\n'
            '    IMPORTED_SHADOW = True\n'
            'except ModuleNotFoundError:\n'
            '    IMPORTED_SHADOW = False\n'
            'def validate_pull_request(*_a, **_kw):\n'
            '    return "ok"\n',
            encoding='utf-8',
        )
        self.git(probe_repo, 'add', '-A')
        self.git(probe_repo, 'commit', '-m', 'chore: probe guard')
        tip = self.revision(probe_repo, 'HEAD')

        extra_dir = self.scratch / 'extra-sys-path'
        extra_dir.mkdir()
        (extra_dir / 'shadow_probe.py').write_text('SHADOWED = True\n', encoding='utf-8')
        stdlib_dir = sysconfig.get_path('stdlib')
        stdlib_site_packages = os.path.join(stdlib_dir, 'site-packages')
        stdlib_descendant = os.path.join(stdlib_dir, 'descendant-third-party')
        injected = [
            '', '.', str(probe_repo), str(probe_repo / 'tools'),
            str(extra_dir), stdlib_site_packages, stdlib_descendant,
        ]
        with mock.patch.object(sys, 'path', injected + list(sys.path)):
            guard = merge_pr.load_base_scope_guard(probe_repo, tip)
        self.assertFalse(guard.IMPORTED_SHADOW)
        for forbidden in injected:
            self.assertNotIn(forbidden, guard.SEEN_PATH)
        self.assertTrue(all(os.path.isabs(entry) for entry in guard.SEEN_PATH))

    def test_make_merge_refuses_owner_comment_edited_by_another_user(self):
        other = {'id': 99, 'login': 'moderator', 'type': 'User'}
        self._configure_scope_approval(
            {'Makefile': '# target\n'},
            labels=[{'name': 'enhancement'}],
            comments=[{
                'node_id': 'IC_tampered_1',
                'user': {'id': 7, 'login': 'owner', 'type': 'User'},
                'body': 'Scope-Approved: Makefile\n',
                '_editor': other,
                '_last_edited_at': '2026-12-04T10:05:00Z',
                '_includes_created_edit': True,
            }],
        )
        self.refusal('has no owner Scope-Approved comment', merged=False)

    def test_make_merge_refuses_mixed_history_moderator_edit_then_owner_edit(self):
        # Owner authored comment, moderator edited it, then owner edited unrelated prose:
        # top-level author == editor == owner, yet userContentEdits contains moderator -> refuse!
        owner = {'id': 7, 'login': 'owner', 'type': 'User'}
        other = {'id': 99, 'login': 'moderator', 'type': 'User'}
        self._configure_scope_approval(
            {'Makefile': '# target\n'},
            labels=[{'name': 'enhancement'}],
            comments=[{
                'node_id': 'IC_mixed_1',
                'user': owner,
                'body': 'Typo fixed.\nScope-Approved: Makefile\n',
                '_editor': owner,
                '_last_edited_at': '2026-12-04T10:10:00Z',
                '_includes_created_edit': True,
                '_edits': [
                    {
                        'id': 'UCE_1',
                        'editedAt': '2026-12-04T10:00:00Z',
                        'deletedAt': None,
                        'deletedBy': None,
                        'editor': self._graphql_actor(owner),
                    },
                    {
                        'id': 'UCE_2',
                        'editedAt': '2026-12-04T10:05:00Z',
                        'deletedAt': None,
                        'deletedBy': None,
                        'editor': self._graphql_actor(other),
                    },
                    {
                        'id': 'UCE_3',
                        'editedAt': '2026-12-04T10:10:00Z',
                        'deletedAt': None,
                        'deletedBy': None,
                        'editor': self._graphql_actor(owner),
                    },
                ],
            }],
        )
        self.refusal('has no owner Scope-Approved comment', merged=False)

    def test_file_named_head_does_not_break_merge_pr_git_reads(self):
        self.set_branch_commits(self.messages, files={'HEAD': 'regular file named HEAD\n'})
        code, output = self.run_tool()
        self.assertEqual(code, 0, output)
        self.assertIn('PASS: merged ' + self.merged(), output)


class HelperTests(unittest.TestCase):
    """The pure pieces: records, trailers, skip spellings and the token."""

    def test_records_read_one_block_in_order(self):
        base, head, tree = 'a' * 40, 'b' * 40, 'c' * 40
        self.assertEqual(merge_pr.records(record_text(base, head, tree)),
                         [(base, head, tree)])

    def test_records_keep_blocks_apart(self):
        first = record_text('a' * 40, 'b' * 40, 'c' * 40)
        second = record_text('d' * 40, 'e' * 40, 'f' * 40)
        self.assertEqual(len(merge_pr.records(first + '\n' + second)), 2)

    def test_records_read_a_timestamped_log(self):
        # Every line of a downloaded run log carries the UTC stamp GitHub writes.
        base, head, tree = 'a' * 40, 'b' * 40, 'c' * 40
        self.assertEqual(merge_pr.records(record_text(base, head, tree)), [(base, head, tree)])

    def test_records_read_an_unstamped_log(self):
        # A local run prints the record without a stamp; both forms read.
        base, head, tree = 'a' * 40, 'b' * 40, 'c' * 40
        unstamped = '\n'.join(('tested-base: ' + base, 'tested-head: ' + head,
                               'tested-tree: ' + tree))
        self.assertEqual(merge_pr.records(unstamped), [(base, head, tree)])

    def test_records_ignore_text_before_the_marker(self):
        self.assertEqual(merge_pr.records('x ' + 'tested-base: ' + 'a' * 40), [])

    def test_records_ignore_an_incomplete_block(self):
        self.assertEqual(merge_pr.records('tested-base: ' + 'a' * 40 + '\n'), [])

    def test_records_ignore_a_marker_with_a_short_id(self):
        self.assertEqual(merge_pr.records('tested-base: abc\n'), [])

    def test_a_log_without_members_is_read_as_empty(self):
        self.assertEqual(merge_pr.log_records(log_archive('nothing')), [])

    def test_a_log_with_too_many_members_is_refused(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            for number in range(merge_pr.MAX_LOG_ENTRIES + 1):
                archive.writestr('check/%d.txt' % number, 'x')
        with self.assertRaisesRegex(merge_pr.Refused, 'too many entries'):
            merge_pr.log_members(buffer.getvalue())

    def test_a_log_that_is_not_utf8_is_refused(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('check/1.txt', b'\xff')
        with self.assertRaisesRegex(merge_pr.Refused, 'not valid UTF-8'):
            merge_pr.log_members(buffer.getvalue())

    def test_cumulative_decompressed_log_size_across_members_is_refused(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('check/1.txt', 'a' * 12)
            archive.writestr('check/2.txt', 'b' * 12)
        with mock.patch.object(merge_pr, 'MAX_LOG', 16):
            with self.assertRaisesRegex(merge_pr.Refused, 'oversized'):
                merge_pr.log_members(buffer.getvalue())

    def test_records_are_parsed_per_archive_member_not_across_members(self):
        base, head, tree = 'a' * 40, 'b' * 40, 'c' * 40
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('check/1.txt', log_line('tested-base: ' + base) + '\n')
            archive.writestr('check/2.txt',
                             log_line('tested-head: ' + head) + '\n'
                             + log_line('tested-tree: ' + tree) + '\n')
        self.assertEqual(merge_pr.log_records(buffer.getvalue()), [])

    def test_a_bzip2_or_lzma_log_member_is_refused(self):
        for method in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
            with self.subTest(method=method):
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, 'w', compression=method) as archive:
                    archive.writestr('check/1.txt', 'hello\n')
                with self.assertRaisesRegex(merge_pr.Refused, 'unsupported compression method'):
                    merge_pr.log_members(buffer.getvalue())

    def test_a_corrupted_deflate_log_member_is_refused_cleanly(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('check/1.txt', 'tested-base: ' + ('a' * 40) + '\n' * 20)
        raw = bytearray(buffer.getvalue())
        # Flip bytes inside the deflated payload (right after local header + filename).
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            info = archive.infolist()[0]
            offset = info.header_offset + 30 + len(info.filename.encode('utf-8'))
        for idx in range(offset, min(offset + 6, len(raw))):
            raw[idx] ^= 0xff
        with self.assertRaisesRegex(merge_pr.Refused, 'the run log is not a readable archive'):
            merge_pr.log_members(bytes(raw))
        # An EOFError raised while reading a truncated stream also refuses in one line.
        with mock.patch.object(zipfile.ZipExtFile, 'read', side_effect=EOFError('truncated')):
            with self.assertRaisesRegex(merge_pr.Refused, 'the run log is not a readable archive'):
                merge_pr.log_members(buffer.getvalue())

    def test_every_skip_spelling_is_found(self):
        # GitHub's five families, the tool's skip-checks family, and every
        # separator or casing a bracket can carry.
        for text in ('[skip ci]', '[ci skip]', '[no ci]', '[skip actions]',
                     '[actions skip]', '[skip checks]', '[SKIP CI]', '[No-Ci]',
                     '[skip_ci]', '[skip:ci]', '[ skip  ci ]', '[skip--actions]',
                     'feat: x\n\n[no ci] docs only'):
            with self.subTest(text=text):
                self.assertTrue(merge_pr.skip_tokens(text))

    def test_each_family_is_reported_once_by_its_joined_spelling(self):
        self.assertEqual(merge_pr.skip_tokens('[skip ci] and [skip-ci] and [No Ci]'),
                         ['skipci', 'noci'])

    def test_an_unbracketed_spelling_is_not_a_token(self):
        # Bracketed families require brackets, so prose stays prose; the
        # unbracketed skip-checks trailer form requires a trailing colon.
        for text in ('skip ci', 'skip_ci', 'skipchecks', 'skip checks',
                     'no ci', 'skip actions'):
            with self.subTest(text=text):
                self.assertEqual(merge_pr.skip_tokens(text), [])

    def test_skip_checks_trailer_forms_are_refused(self):
        # GitHub honours unbracketed `skip-checks:true` / `skip-checks: true`
        # trailers, so any `skip[\W_]*checks` key followed by `:` on a line refuses.
        for text in ('skip-checks:true', 'skip-checks: true', 'Skip Checks: true',
                     'skip_checks:true', 'SKIP-CHECKS : false',
                     'feat: x\n\n\nskip-checks: true',
                     'feat: x\n\nBody.\n\n\nskip-checks:true\n',
                     'note: skip-checks: true'):
            with self.subTest(text=text):
                self.assertEqual(merge_pr.skip_tokens(text), ['skipchecks'])
        # A newline between "skip" and "checks:" is not a single-line trailer key.
        self.assertEqual(merge_pr.skip_tokens('feat: skip\nchecks: done'), [])

    def test_ordinary_words_are_not_skip_tokens(self):
        for text in ('chore: skip the cache warm-up', 'docs: how to check a skip',
                     'feat: skipping checks locally', 'feat: skip circular imports',
                     '[not ci] [no-ceiling] [skipped checks]'):
            with self.subTest(text=text):
                self.assertEqual(merge_pr.skip_tokens(text), [])

    def test_the_origin_shapes_this_forge_serves_are_read(self):
        forge = merge_pr.FORGE
        for url in ('https://' + forge + '/owner/name.git',
                    'https://' + forge + '/owner/name',
                    'ssh://git@' + forge + '/owner/name',
                    'git@' + forge + ':owner/name.git'):
            with self.subTest(url=url):
                self.assertEqual('/'.join(merge_pr.remote_parts(url)), REPOSITORY)

    def test_an_origin_carrying_credentials_is_refused(self):
        forge = merge_pr.FORGE
        for url in ('https://token@' + forge + '/owner/name',
                    'https://you:secret@' + forge + '/owner/name',
                    'ssh://root@' + forge + '/owner/name'):
            with self.subTest(url=url):
                with self.assertRaisesRegex(merge_pr.Refused, 'without credentials'):
                    merge_pr.remote_parts(url)

    def test_an_origin_that_is_not_a_two_part_path_is_refused(self):
        forge = merge_pr.FORGE
        for url in ('https://' + forge + '/owner',
                    'https://' + forge + '/owner/name/extra',
                    'https://' + forge + '/-/name',
                    'file:///tmp/owner/name',
                    '/tmp/owner/name',
                    'git@' + forge + ':owner'):
            with self.subTest(url=url):
                with self.assertRaises(merge_pr.Refused):
                    merge_pr.remote_parts(url)

    def test_the_token_refuses_blank_values(self):
        for environ in ({}, {'GH_TOKEN': ''}, {'GH_TOKEN': '   '}, {'GH_TOKEN': None}):
            with self.subTest(environ=environ):
                with self.assertRaisesRegex(merge_pr.Refused, 'GH_TOKEN is missing'):
                    merge_pr.token(environ)

    def test_a_token_is_never_placed_in_a_url(self):
        api = merge_pr.Api(REPOSITORY, SECRET, opener=FakeOpener({}))
        with self.assertRaises(merge_pr.Refused):
            api.json('/repos/' + REPOSITORY + '/pulls/12')
        self.assertNotIn(SECRET, api.path('/pulls/12'))

    def test_a_response_one_byte_past_the_limit_is_refused(self):
        opener = FakeOpener({('GET', '/x'): lambda _data: (200, b'x' * 17)})
        with mock.patch.object(merge_pr, 'MAX_RESPONSE', 16):
            api = merge_pr.Api(REPOSITORY, SECRET, opener=opener)
            with self.assertRaisesRegex(merge_pr.Refused, 'returned an oversized response'):
                api.call('GET', '/x')

    def test_a_response_exactly_at_the_limit_is_read(self):
        opener = FakeOpener({('GET', '/x'): lambda _data: (200, b'x' * 16)})
        with mock.patch.object(merge_pr, 'MAX_RESPONSE', 16):
            api = merge_pr.Api(REPOSITORY, SECRET, opener=opener)
            self.assertEqual(api.call('GET', '/x'), (200, b'x' * 16))

    def test_an_archive_one_byte_past_max_log_is_refused(self):
        opener = FakeOpener({('GET', ARCHIVE): lambda _data: (200, b'x' * 17)})
        with mock.patch.object(merge_pr, 'MAX_LOG', 16):
            api = merge_pr.Api(REPOSITORY, SECRET, opener=opener)
            with self.assertRaisesRegex(merge_pr.Refused, 'run log archive is oversized'):
                api.archive(ARCHIVE)

    def test_archive_catches_plain_value_error_without_echoing_signed_url(self):
        signed = 'https://example.com/run-logs/99.zip?sig=signed-archive-secret-value'

        def broken(_data):
            raise ValueError('rejected signed URL ' + signed)

        api = merge_pr.Api(REPOSITORY, SECRET, opener=FakeOpener({('GET', signed): broken}))
        with self.assertRaisesRegex(merge_pr.Refused, 'the run log archive got no response') as caught:
            api.archive(signed)
        self.assertNotIn('signed-archive-secret-value', str(caught.exception))
        self.assertNotIn(signed, str(caught.exception))

    def test_trailers_splits_strictly_on_lf_preserving_unicode_line_separators(self):
        message = 'feat: one\n\nBody.\n\nCo-Authored-By: A\u2028B\u0085C <a@example.com>\n'
        self.assertEqual(merge_pr.trailers(ROOT, message),
                         ['Co-Authored-By: A\u2028B\u0085C <a@example.com>'])

    def test_strip_coauthors_stops_at_blank_line_above_trailer_block(self):
        message = ('feat: one\n\n'
                   'Co-Authored-By: Prose <prose@example.com>\n\n'
                   'Co-Authored-By: Real <real@example.com>\n')
        forged_parsed = [
            'Co-Authored-By: Prose <prose@example.com>',
            'Co-Authored-By: Real <real@example.com>',
        ]
        with mock.patch.object(merge_pr, 'trailers', return_value=forged_parsed):
            with self.assertRaisesRegex(merge_pr.Refused, 'could not locate parsed trailers'):
                merge_pr.strip_coauthors(ROOT, message)

    def test_trailer_entries_does_not_attach_continuations_to_hash_lines(self):
        lines = ['# note: value', '  indented', 'Co-Authored-By: A', '  <a@example.com>']
        self.assertEqual(merge_pr.trailer_entries(lines), [(0, 1), (1, 2), (2, 4)])

    def test_entry_matches_trailer_handles_crlf_empty_folded_and_hash_lines(self):
        self.assertTrue(merge_pr.entry_matches_trailer(
            ROOT, ['Co-Authored-By: A\r', '  <a@example.com>\r'],
            'Co-Authored-By: A\r <a@example.com>'))
        self.assertTrue(merge_pr.entry_matches_trailer(
            ROOT, ['Reviewed-by:'], 'Reviewed-by: '))
        self.assertTrue(merge_pr.entry_matches_trailer(
            ROOT, ['Co-Authored-By: A ', '  <a@example.com>'],
            'Co-Authored-By: A  <a@example.com>'))
        self.assertFalse(merge_pr.entry_matches_trailer(
            ROOT, ['# Co-Authored-By: A <a@example.com>'],
            'Co-Authored-By: A <a@example.com>'))

    def test_the_token_refuses_a_value_a_header_cannot_carry(self):
        # Whitespace (including leading/trailing), CR/LF, NUL, DEL, other
        # controls and non-ASCII are blocked without trimming or echoing.
        for value in ('ghp_valid\nBearer stolen', 'ghp_valid\r\nX-Injected: 1',
                      'ghp_va lid', 'ghp_va\tlid', 'ghp_v\u00e9', 'ghp_v\x00',
                      'ghp_v\x7f', 'ghp_secret\n', '\tghp_secret',
                      '\u00a0ghp_secret', ' ghp_secret', 'ghp_secret '):
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(merge_pr.Refused,
                                            'GH_TOKEN is not a token this tool can send') as caught:
                    merge_pr.token({'GH_TOKEN': value})
                self.assertNotIn('ghp_secret', str(caught.exception))
                self.assertNotIn('ghp_valid', str(caught.exception))

    def test_the_token_refusal_never_echoes_the_value(self):
        with self.assertRaises(merge_pr.Refused) as caught:
            merge_pr.token({'GH_TOKEN': 'ghp_secret\nInjected: 1'})
        self.assertNotIn('ghp_secret', str(caught.exception))
        self.assertNotIn('Injected', str(caught.exception))

    def test_a_token_this_tool_can_send_is_returned(self):
        self.assertEqual(merge_pr.token({'GH_TOKEN': 'ghp_A1_b2'}), 'ghp_A1_b2')
        # Tokens are opaque visible ASCII, including dotted JWT-style tokens.
        dotted = 'ghs_header.payload.signature-1_2'
        self.assertEqual(merge_pr.token({'GH_TOKEN': dotted}), dotted)


if __name__ == '__main__':
    unittest.main()
