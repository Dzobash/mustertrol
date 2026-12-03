"""Message-only regressions, with real Git, synthetic text and a scanner double."""
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import history_messages
from privacy_rules import add_value,render_rules
from history_fixtures import HistoryRepository
import test_history_git as history_tests


class MessageTests(HistoryRepository,unittest.TestCase):
    prepare_history_cli = history_tests.HistoryGitTests.prepare_history_cli
    pre_push = history_tests.HistoryGitTests.pre_push

    def setUp(self):
        super().setUp()
        self.prepare_history_cli()
        (self.repo/'.git/info/exclude').write_text('tools/\n.tools/\n', encoding='utf-8')
        rules=[];add_value(rules,'host','truenas-example')
        self.patterns.write_text(render_rules(rules), encoding='utf-8')

    def manual(self):
        return subprocess.run([sys.executable,'tools/history_scan.py'],cwd=self.repo,env=self.env,
                              capture_output=True,encoding='utf-8',timeout=20)

    def found(self,result,kind,oid,line=3):
        self.assertNotEqual(result.returncode,0)
        for tier,rule in ((1,'github-pat'),(2,'personal-host-1')):
            self.assertIn(f'FAIL tier {tier}: {rule} {kind} message {oid[:12]}:{line}',result.stdout)
        self.assertNotIn('truenas-example',result.stdout+result.stderr)
        self.assertNotIn('NOT RUN',result.stdout)

    def message_commit(self):
        return self.commit('safe\n','test: harmless\n\ntruenas-example')

    def test_commit_message_only_has_exact_object_and_message_line(self):
        oid=self.message_commit();self.found(self.manual(),'commit',oid)

    def test_annotated_tag_and_tag_of_tag_manual_and_unreferenced_push(self):
        self.git('tag','-a','inner','-m','Synthetic\n\ntruenas-example')
        inner=self.git('rev-parse','refs/tags/inner').stdout.strip()
        self.git('tag','-a','outer','inner','-m','Synthetic\n\ntruenas-example')
        outer=self.git('rev-parse','refs/tags/outer').stdout.strip()
        result=self.manual();self.found(result,'tag',inner);self.found(result,'tag',outer)
        self.git('tag','-d','outer','inner')
        result=self.pre_push(f'{outer} {outer} refs/tags/new {"0"*40}\n')
        self.found(result,'tag',inner);self.found(result,'tag',outer)

    def test_merge_commit_message_only(self):
        self.git('branch','side');self.commit('main\n')
        self.git('switch','side');self.commit('side\n');self.git('switch','sample-task')
        self.assertEqual(self.git('merge','side',check=False).returncode,1)
        oid=self.commit('safe resolution\n','test: harmless merge\n\ntruenas-example')
        self.found(self.manual(),'commit',oid)

    def test_reset_away_pushed_commit_message(self):
        base=self.git('rev-parse','HEAD').stdout.strip();oid=self.message_commit()
        self.git('reset','--hard',base)
        self.found(self.pre_push(f'{oid} {oid} ref {"0"*40}\n'),'commit',oid)

    def test_existing_branch_new_messages_and_remote_exclusion(self):
        base=self.git('rev-parse','HEAD').stdout.strip();oid=self.message_commit()
        tip=self.commit('safe later\n')
        self.found(self.pre_push(f'ref {tip} ref {base}\n'),'commit',oid)
        clean=self.pre_push(f'ref {tip} ref {oid}\n')
        self.assertEqual(clean.returncode,0,clean.stdout)

    def test_secret_message_ignore_works_but_personal_message_cannot_be_dismissed(self):
        oid=self.message_commit()
        for name in ('.betterleaksignore','.gitleaksignore'):
            path=self.repo/name
            path.write_text(f'commit-message/{oid}:github-pat:3\n', encoding='utf-8')
            result=self.manual()
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn('FAIL tier 1:',result.stdout)
            self.assertIn(f'personal-host-1 commit message {oid[:12]}:3',result.stdout)
            self.patterns.write_text('rules = []\n', encoding='utf-8')
            self.assertEqual(self.manual().returncode,0)
            path.write_text(f'commit-message/{oid}:personal-host-1:3\n', encoding='utf-8')
            refused=self.manual()
            self.assertNotEqual(refused.returncode,0)
            self.assertIn('personal findings cannot be dismissed',refused.stdout)
            self.assertNotIn('truenas-example',refused.stdout)
            path.unlink()
            rules=[];add_value(rules,'host','truenas-example');self.patterns.write_text(render_rules(rules), encoding='utf-8')

    def raw_commit(self,message):
        tree=self.git('rev-parse','HEAD^{tree}').stdout.strip()
        raw=(f'tree {tree}\nauthor Example Agent <person@example.com> 1 +0000\n'
             'committer Example Agent <person@example.com> 1 +0000\n\n').encode()+message
        return subprocess.run(['git','hash-object','--literally','-t','commit','-w','--stdin'],cwd=self.repo,env=self.env,
                              input=raw,capture_output=True,check=True).stdout.decode().strip()

    def test_empty_invalid_utf8_and_very_long_messages(self):
        empty=self.raw_commit(b'')
        self.assertEqual(self.pre_push(f'ref {empty} ref {"0"*40}\n').returncode,0)
        for message in (b'\xff',b'embedded\0message',b'x'*(8*1024*1024+1)):
            oid=self.raw_commit(message)
            result=self.pre_push(f'ref {oid} ref {"0"*40}\n')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('NOT RUN',result.stdout)
        large=self.raw_commit(b'x'*(2*1024*1024)+b'\ntruenas-example\n')
        self.found(self.pre_push(f'ref {large} ref {"0"*40}\n'),'commit',large,2)

    def test_author_committer_and_tagger_fields_are_not_message_text(self):
        self.env.update(GIT_AUTHOR_NAME='truenas-example',GIT_COMMITTER_NAME='truenas-example')
        self.commit('safe\n');self.git('tag','-a','metadata','-m','Safe message')
        result=self.manual();self.assertEqual(result.returncode,0,result.stdout)

    def test_private_message_scratch_is_removed_after_findings(self):
        self.message_commit()
        created=[]; temporary=history_messages.tempfile.TemporaryDirectory
        def make(*args,**kwargs):
            result=temporary(*args,**kwargs);created.append(Path(result.name));return result
        with patch.object(history_messages.tempfile,'TemporaryDirectory',side_effect=make):
            with self.assertRaisesRegex(ValueError,'FAIL: scanner reported'):
                history_messages.scan(self.repo,[None],None,self.patterns.read_text(encoding='utf-8'))
        self.assertTrue(created)
        self.assertTrue(all(not path.exists() for path in created))

    def test_personal_ignore_refusal_prints_once_across_patch_and_message_runs(self):
        self.message_commit()
        path = self.repo/'.betterleaksignore'
        path.write_text('sample.txt:personal-host-1:1\n', encoding='utf-8')
        for duplicate in (False,True):
            if duplicate:
                # Also cover a compound message failure alongside a patch finding.
                self.commit('truenas-example\n','test: another synthetic commit')
            result = self.manual()
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(result.stdout.count('personal findings cannot be dismissed'),1)
            self.assertNotIn('truenas-example',result.stdout+result.stderr)
