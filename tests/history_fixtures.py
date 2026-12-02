"""Real disposable Git repositories with synthetic identities and an empty home."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()


class HistoryRepository:
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base = Path(self.space.name)
        self.repo = self.base/'repo'; self.repo.mkdir()
        self.home = self.base/'home'; self.home.mkdir()
        self.patterns = self.base/'synthetic.toml'
        self.patterns.write_text('rules = []\n', encoding='utf-8'); self.patterns.chmod(0o600)
        self.env = git_isolation.fixture_env(
            HOME=str(self.home), XDG_CONFIG_HOME=str(self.home),
            PROJECT_PRIVACY_FILE=str(self.patterns),
            GIT_AUTHOR_NAME='Example Agent', GIT_COMMITTER_NAME='Example Agent',
            GIT_AUTHOR_EMAIL='person@example.com', GIT_COMMITTER_EMAIL='person@example.com',
            GIT_CONFIG_COUNT='0')
        self.git('init', '-b', 'sample-task')
        self.commit('base\n')

    def git(self, *args, check=True):
        return subprocess.run(['git', *args], cwd=self.repo, env=self.env,
                              check=check, capture_output=True, encoding='utf-8')

    def commit(self, content, message='test: synthetic history'):
        (self.repo/'sample.txt').write_text(content, encoding='utf-8')
        self.git('add', '.')
        self.git('commit', '-m', message, '-m', 'Co-Authored-By: GPT-6.1-Sol <person@example.com>')
        return self.git('rev-parse', 'HEAD').stdout.strip()

    def evil_merge(self, value='truenas-example'):
        self.git('branch', 'side')
        self.commit('main\n')
        self.git('switch', 'side'); self.commit('side\n')
        self.git('switch', 'sample-task')
        result = self.git('merge', 'side', check=False)
        self.assertEqual(result.returncode, 1)
        return self.commit(value+'\n', 'test: resolve synthetic conflict')

    def transient_side_value(self, value='truenas-example'):
        self.git('branch', 'side')
        (self.repo/'other.txt').write_text('main\n', encoding='utf-8'); self.commit('base\n')
        self.git('switch', 'side')
        introduced = self.commit(value+'\n')
        self.commit('base\n')
        self.git('switch', 'sample-task')
        self.git('merge', '--no-ff', 'side', '-m', 'test: merge synthetic side branch',
                 '-m', 'Co-Authored-By: GPT-6.1-Sol <person@example.com>')
        self.git('branch', '-D', 'side')
        return introduced
