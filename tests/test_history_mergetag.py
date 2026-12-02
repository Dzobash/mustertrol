"""Hand-built, multiline mergetag messages use commit identity and embedded lines."""
import os
import secrets
import subprocess
import unittest
import sys
from pathlib import Path
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))

import test_history_padding as padding


class MergetagTests(padding.PaddingTests):
    test_every_binary_looking_opening_in_commit_and_tag_is_scanned = None
    test_real_lines_and_secret_ignores_for_both_message_kinds = None
    test_padding_line_finding_is_not_run_without_printing_text = None

    def merge_object(self, bodies, encoding=None):
        head = self.git('rev-parse','HEAD').stdout.strip()
        tree = self.git('rev-parse','HEAD^{tree}').stdout.strip()
        raw = (f'tree {tree}\nparent {head}\nauthor Example Agent <person@example.com> 1 +0000\n'
               'committer Example Agent <person@example.com> 1 +0000\n').encode()
        for number, body in enumerate(bodies):
            embedded = (f'object {head}\ntype commit\ntag item-{number}\n'
                        'tagger Example Agent <person@example.com> 1 +0000\n').encode()
            if encoding is not None:
                embedded += b'encoding '+encoding+b'\n'
            embedded += b'\n'+body
            raw += b'mergetag '+embedded.rstrip(b'\n').replace(b'\n',b'\n ')+b'\n'
        # An unrelated non-identity header and a continued signature are out of scope.
        raw += b'custom truenas-example\ngpgsig synthetic\n truenas-example\n\nSafe message\n'
        oid = subprocess.run(['git','hash-object','--literally','-t','commit','-w','--stdin'],
                cwd=self.repo,env=self.env,input=raw,capture_output=True,check=True).stdout.decode().strip()
        return oid, head

    def test_each_embedded_message_manual_creation_and_update_scopes(self):
        oid, head = self.merge_object([b'SQLite: upgrade\ntruenas-example',b'MZ-12: fix\n\ntruenas-example'])
        self.git('update-ref','refs/heads/item',oid)
        for result in (self.manual(),self.pre_push(f'ref {oid} ref {"0"*40}\n'),
                       self.pre_push(f'ref {oid} ref {head}\n')):
            self.found(result,'mergetag',oid,2)
            self.found(result,'mergetag',oid,3)
            self.assertNotIn('commit message '+oid[:12],result.stdout)
        clean = self.commit('later safe\n')
        self.assertEqual(self.pre_push(f'ref {clean} ref {head}\n').returncode,0)

    def test_mergetag_ignores_keep_embedded_message_lines_and_no_personal_dismissal(self):
        oid, _ = self.merge_object([b'Header\ntruenas-example',b'Another\ntruenas-example'])
        self.git('update-ref','refs/heads/item',oid)
        self.found(self.manual(),'mergetag',oid,2)
        for name in ('.betterleaksignore','.gitleaksignore'):
            path = self.repo/name
            for line, dismissed in ((1,False),(2,True)):
                path.write_text(f'mergetag-message/{oid}:github-pat:{line}\n', encoding='utf-8')
                result = self.manual()
                self.assertEqual('FAIL tier 1:' not in result.stdout,dismissed)
                self.assertEqual(result.stdout.count(f'personal-host-1 mergetag message {oid[:12]}:2'),2)
            path.write_text(f'mergetag-message/{oid}:personal-host-1:2\n', encoding='utf-8')
            self.assertIn('personal findings cannot be dismissed',self.manual().stdout)
            path.unlink()

    def test_mergetag_encoding_refusal_and_other_header_scope(self):
        oid, _ = self.merge_object([b'Safe'],encoding=b'ISO-2022-JP')
        self.assertIn('NOT RUN: unsupported message encoding',self.pre_push(f'ref {oid} ref {"0"*40}\n').stdout)
        oid, _ = self.merge_object([b'Safe'])
        result = self.pre_push(f'ref {oid} ref {"0"*40}\n')
        self.assertEqual(result.returncode,0,result.stdout)


@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
class RealMergetagTests(MergetagTests):
    def setUp(self):
        super().setUp()
        import shutil
        tool = self.repo/'.tools/betterleaks/betterleaks'; tool.unlink()
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'],tool)

    def merge_object(self, bodies, encoding=None):
        payload = ('ghp_'+secrets.token_hex(18)+' truenas-example').encode()
        return super().merge_object([b.replace(b'truenas-example',payload) for b in bodies],encoding)
