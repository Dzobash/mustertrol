"""Deep ISO signatures must not skip otherwise valid message text."""
import os
import secrets
import shutil
import sys
import unittest
from pathlib import Path

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()

import test_history_padding as padding


class IsoTests(padding.PaddingTests):
    test_every_binary_looking_opening_in_commit_and_tag_is_scanned = None
    test_real_lines_and_secret_ignores_for_both_message_kinds = None
    test_padding_line_finding_is_not_run_without_printing_text = None

    def iso_commit(self, offset=32257):
        payload = ('ghp_'+secrets.token_hex(18)+' truenas-example\n').encode()
        body = (b'x'*offset+b'CD001').ljust(39999-len(payload), b'x')+b'\n'+payload
        self.assertEqual(len(body), 40000)
        oid = self.raw_commit(body)
        self.git('update-ref', 'refs/heads/iso', oid)
        return oid

    def test_deep_iso_message_is_found_in_both_tiers_manual_and_pre_push(self):
        oid = self.iso_commit()
        self.found(self.manual(), 'commit', oid, 2)
        self.found(self.pre_push(f'ref {oid} ref {"0"*40}\n'), 'commit', oid, 2)

    def test_iso_shift_preserves_original_line_ignores_and_personal_findings(self):
        oid = self.iso_commit()
        (self.repo/'.betterleaksignore').write_text(f'commit-message/{oid}:github-pat:2\n', encoding='utf-8')
        result = self.manual()
        self.assertNotIn('FAIL tier 1:', result.stdout)
        self.assertIn(f'personal-host-1 commit message {oid[:12]}:2', result.stdout)

    def test_nearby_signature_keeps_normal_padding(self):
        oid = self.iso_commit(offset=32256)
        self.found(self.manual(), 'commit', oid, 2)


@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
class RealIsoTests(IsoTests):
    def setUp(self):
        super().setUp()
        tool = self.repo/'.tools/betterleaks/betterleaks'
        tool.unlink()
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'], tool)
