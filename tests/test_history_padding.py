"""Message padding and fingerprint regressions with synthetic Git objects only."""
import contextlib
import io
import json
import os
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
from unittest.mock import patch

import history_messages as messages
from history_fixtures import HistoryRepository
import test_history_messages as existing
from privacy_rules import add_value, render_rules

OPENINGS = (b'SQLite: upgrade', b'MZ-12: fix parser', b'%PDF-1.7', b'%!PS',
            b'BZh', b'!<arch>', b'MSCF', b'Cr24', b'PK\x03\x04', b'x'*257+b'ustar')


class PaddingTests(HistoryRepository, unittest.TestCase):
    prepare_history_cli = existing.MessageTests.prepare_history_cli
    pre_push = existing.MessageTests.pre_push
    def setUp(self):
        super().setUp()
        self.prepare_history_cli()
        (self.repo/'.git/info/exclude').write_text('tools/\n.tools/\n', encoding='utf-8')
        rules = []; add_value(rules,'host','truenas-example')
        self.patterns.write_text(render_rules(rules), encoding='utf-8')
    manual = existing.MessageTests.manual
    found = existing.MessageTests.found
    raw_commit = existing.MessageTests.raw_commit

    def test_every_binary_looking_opening_in_commit_and_tag_is_scanned(self):
        for number, opening in enumerate(OPENINGS):
            oid = self.raw_commit(opening+b'\ntruenas-example\n')
            self.git('update-ref', f'refs/heads/item-{number}', oid)
            self.git('tag', '-a', f'item-{number}', '-m', opening.decode()+'\ntruenas-example')
        result = self.manual()
        for number in range(len(OPENINGS)):
            oid = self.git('rev-parse', f'refs/heads/item-{number}').stdout.strip()
            tag = self.git('rev-parse', f'refs/tags/item-{number}').stdout.strip()
            self.found(result, 'commit', oid, 2)
            self.found(result, 'tag', tag, 2)

    def test_real_lines_and_secret_ignores_for_both_message_kinds(self):
        oid = self.raw_commit(b'SQLite: upgrade\ntruenas-example\n')
        self.git('update-ref', 'refs/heads/item', oid)
        self.git('tag', '-a', 'item', '-m', 'MZ-12: fix parser\ntruenas-example')
        tag = self.git('rev-parse', 'refs/tags/item').stdout.strip()
        self.found(self.manual(), 'commit', oid, 2)
        for filename in ('.betterleaksignore', '.gitleaksignore'):
            ignore = self.repo/filename
            for line, rule, identity, dismissed in ((2,'github-pat',oid,True),
                    (1,'github-pat',oid,False), (2,'other-rule',oid,False),
                    (2,'github-pat','f'*40,False)):
                ignore.write_text(f'commit-message/{identity}:{rule}:{line}\ntag-message/{tag}:github-pat:2\n', encoding='utf-8')
                result = self.manual()
                self.assertEqual(f'github-pat commit message {oid[:12]}:2' not in result.stdout, dismissed)
                self.assertNotIn(f'github-pat tag message {tag[:12]}', result.stdout)
                for kind, value in (('commit',oid), ('tag',tag)):
                    self.assertIn(f'personal-host-1 {kind} message {value[:12]}:2', result.stdout)
            ignore.unlink()

    def test_padding_line_finding_is_not_run_without_printing_text(self):
        self.raw_commit(b'safe\n')
        run = messages.subprocess.run
        def execute(args, **kwargs):
            if len(args)>1 and args[1]=='dir':
                path = next((kwargs['cwd']/'commit-message').iterdir())
                self.assertEqual(path.read_bytes().split(b'\n',1)[0],b' '*511)
                report = [dict(RuleID='synthetic-rule',File='commit-message/'+path.name,StartLine=1)]
                return subprocess.CompletedProcess(args,1,json.dumps(report).encode(),b'')
            return run(args,**kwargs)
        output = io.StringIO()
        with patch.dict(os.environ,self.env), patch.object(messages.subprocess,'run',side_effect=execute), contextlib.redirect_stdout(output):
            with self.assertRaisesRegex(ValueError,'NOT RUN'):
                messages.scan(self.repo,[None],None,self.patterns.read_text(encoding='utf-8'))
        self.assertNotIn('FAIL tier', output.getvalue())


@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
class RealPaddingTests(PaddingTests):
    def setUp(self):
        super().setUp()
        import shutil
        tool = self.repo/'.tools/betterleaks/betterleaks'
        tool.unlink()
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'], tool)

    def test_every_binary_looking_opening_in_commit_and_tag_is_scanned(self):
        import secrets
        payload = ('ghp_'+secrets.token_hex(18)+' truenas-example\n').encode()
        bodies = [opening+b'\n'+payload for opening in OPENINGS]
        bodies += [(b'SQLite: upgrade\n'+payload).ljust(262,b' ')]
        objects = []
        target = self.git('rev-parse','HEAD').stdout.strip()
        for number, body in enumerate(bodies):
            oid = self.raw_commit(body)
            self.git('update-ref',f'refs/heads/item-{number}',oid)
            raw = (f'object {target}\ntype commit\ntag item-{number}\n'
                   'tagger Example Agent <person@example.com> 1 +0000\n\n').encode()+body
            tag = subprocess.run(['git','hash-object','--literally','-t','tag','-w','--stdin'],
                    cwd=self.repo,env=self.env,input=raw,capture_output=True,check=True).stdout.decode().strip()
            self.git('update-ref',f'refs/tags/item-{number}',tag)
            objects += [('commit',oid),('tag',tag)]
        result = self.manual()
        for kind, oid in objects:
            self.found(result,kind,oid,2)
        self.assertEqual(len(bodies[-1]),262)

    # Ignore probes use an actual random secret rather than the double's host trigger.
    def test_real_lines_and_secret_ignores_for_both_message_kinds(self):
        import secrets
        body = 'MZ-12: fix parser\n'+'ghp_'+secrets.token_hex(18)+' truenas-example\n'
        oid = self.raw_commit(body.encode()); self.git('update-ref','refs/heads/item',oid)
        self.git('tag','-a','item','-m',body)
        tag = self.git('rev-parse','refs/tags/item').stdout.strip()
        self.found(self.manual(),'commit',oid,2)
        for filename in ('.betterleaksignore','.gitleaksignore'):
            ignore = self.repo/filename
            for line,rule,identity,dismissed in ((2,'github-pat',oid,True),
                    (1,'github-pat',oid,False), (2,'other-rule',oid,False),
                    (2,'github-pat','f'*40,False)):
                ignore.write_text(f'commit-message/{identity}:{rule}:{line}\ntag-message/{tag}:github-pat:2\n', encoding='utf-8')
                result = self.manual()
                self.assertEqual(f'github-pat commit message {oid[:12]}:2' not in result.stdout,dismissed)
                self.assertNotIn(f'github-pat tag message {tag[:12]}',result.stdout)
                self.assertIn(f'personal-host-1 commit message {oid[:12]}:2',result.stdout)
                self.assertIn(f'personal-host-1 tag message {tag[:12]}:2',result.stdout)
            ignore.unlink()
