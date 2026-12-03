import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import importlib.util
copied = Path(__file__).resolve().parents[1] / "template/files/tools/privacy.py"
spec = importlib.util.spec_from_file_location("consumer_privacy", copied)
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)
scan = consumer.scan
site_values, validate_external = consumer.site_values, consumer.validate_external
from commitlint import valid
from unittest.mock import patch
from privacy_rules import add_value, render_rules


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base = Path(self.space.name)
        self.root = self.base / "repo"
        self.root.mkdir()
        (self.root / ".git").mkdir()
        self.patterns = self.base / "personal.txt"
        self.file = self.root / "sample.txt"
        self.file.write_text("safe text\n", encoding='utf-8')
        self.double = patch.object(consumer, 'scan_files')
        self.scanner = self.double.start()
        self.addCleanup(self.double.stop)
        self.config = {"visibility": "public", "tier3_files": []}

    def test_missing_fails(self):
        with self.assertRaises(ValueError) as raised:
            scan(self.root, self.patterns, [self.file], self.config)
        self.assertEqual(str(raised.exception),
                         "tier 2 NOT RUN: external pattern file missing; run make privacy-init")
        self.scanner.assert_not_called()

    def test_empty_warns_each_run(self):
        self.patterns.touch(mode=0o600)
        for _ in range(2):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                scan(self.root, self.patterns, [self.file], self.config)
            self.assertIn("WARNING: Personal data is not checked: the rules file is blank. Run make privacy-init to add values.", output.getvalue())

    def test_personal_rules_are_passed_separately_after_upstream(self):
        rules = []
        add_value(rules, 'username', 'example-user')
        self.patterns.write_text(render_rules(rules), encoding='utf-8')
        self.patterns.chmod(0o600)
        scan(self.root, self.patterns, [self.file], self.config)
        self.assertEqual(self.scanner.call_count, 2)
        self.assertIsNone(self.scanner.call_args_list[0].kwargs['personal_config'])
        self.assertEqual(self.scanner.call_args_list[1].kwargs['personal_config'], render_rules(rules))

    def test_insecure_or_legacy_rules_fail_before_scanner(self):
        self.patterns.write_text('example-user\n', encoding='utf-8')
        self.patterns.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'owner-only'):
            scan(self.root, self.patterns, [self.file], self.config)
        self.patterns.chmod(0o600)
        with self.assertRaisesRegex(ValueError, 'convert legacy'):
            scan(self.root, self.patterns, [self.file], self.config)
        self.scanner.assert_not_called()

    def test_starter_is_commented_and_warns_on_every_scan(self):
        fresh = self.base / "starter.txt"
        fresh.write_bytes((copied.parent / "privacy-patterns.txt").read_bytes())
        fresh.chmod(0o600)
        text = fresh.read_text(encoding='utf-8')
        self.assertTrue(all(line.startswith("#") for line in text.splitlines()))
        for category in ("Full name", "Username", "E-mail", "Home path", "Host and device", "Phone", "Employer or client"):
            self.assertIn(category, text)
        for _ in range(2):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                scan(self.root, fresh, [self.file], self.config)
            self.assertIn("WARNING: Personal data is not checked: the rules file is blank. Run make privacy-init to add values.", output.getvalue())

    def test_patterns_reject_repos_other_repos_and_symlinks(self):
        with self.assertRaises(ValueError):
            validate_external(self.root / "patterns.txt", self.root)
        other = self.base / "other"
        other.mkdir()
        (other / ".git").write_text("gitdir: elsewhere", encoding='utf-8')
        with self.assertRaises(ValueError):
            validate_external(other / "patterns.txt", self.root)
        self.patterns.touch(mode=0o600)
        link = self.base / "link"
        link.symlink_to(self.patterns)
        with self.assertRaises(ValueError):
            validate_external(link, self.root)

    def test_tier3_public_blocks_private_warns(self):
        self.patterns.touch(mode=0o600)
        self.file.write_text("address = " + "10." + "23.45.67\n", encoding='utf-8')
        with self.assertRaises(ValueError):
            scan(self.root, self.patterns, [self.file], self.config)
        self.config["visibility"] = "private"
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            scan(self.root, self.patterns, [self.file], self.config)
        self.assertIn("WARNING tier 3", output.getvalue())

    def test_tier3_points_media_files_to_metadata_cleanup(self):
        self.patterns.touch(mode=0o600)
        image = self.root / "logo.png"
        # A PNG text chunk such as Inkscape's software note, built from parts.
        image.write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\x1ctEXtSoftware\0www." + b"inkscape" + b".org")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            scan(self.root, self.patterns, [image], self.config)
        self.assertIn("FAIL tier 3: logo.png (value redacted)", output.getvalue())
        self.assertIn("make strip-metadata FILE=logo.png", output.getvalue())
        self.file.write_text("address = " + "10." + "23.45.67\n", encoding='utf-8')
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            scan(self.root, self.patterns, [self.file], self.config)
        self.assertNotIn("strip-metadata", output.getvalue())
        pdf = self.root / "report.pdf"
        pdf.write_bytes(b"%PDF-1.4\n/Producer (host." + b"internal)\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            scan(self.root, self.patterns, [pdf], self.config)
        self.assertIn("export a clean copy from your PDF program", output.getvalue())
        self.assertNotIn("strip-metadata", output.getvalue())

    def test_tier3_binary_without_metadata_gets_a_source_remedy(self):
        self.patterns.touch(mode=0o600)
        build = self.root / "module.pyc"
        build.write_bytes(b"\0\0compiled host." + b"internal")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            scan(self.root, self.patterns, [build], self.config)
        self.assertIn("remove it at the source", output.getvalue())
        self.assertNotIn("strip-metadata", output.getvalue())

    def test_tier3_files_must_be_a_list(self):
        for value in ("sample.txt", 1, ["sample.txt", 2], False, 0, "", {}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "tier3_files"):
                consumer.tier3_designated(self.root, {"tier3_files": value})
        self.assertEqual(consumer.tier3_designated(self.root, {"tier3_files": None}), [])

    def test_names_print_on_one_line_and_format_remedies_fit(self):
        self.assertNotIn("\u202e", consumer.shown("a\u202egnp.exe"))
        for name in ("a\x85b", "a\u2028b", "a\nb", "a\x7fb"):
            self.assertEqual(len(consumer.shown(name).splitlines()), 1, name)
        self.assertIn("editor", consumer.media_hint("anim.gif", b"GIF89a"))
        self.assertIn("convert", consumer.media_hint("scan.tiff", b"II*\0"))
        self.assertNotIn("FILE='a", consumer.media_hint("a\nb.png", b"\x89PNG"))

    def test_tier3_hits_do_not_keep_file_contents(self):
        entries = [("a.txt", b"host." + b"internal " * 1000, "pushed blob", "c" * 40)]
        with contextlib.redirect_stdout(io.StringIO()):
            hits = consumer.tier3_flagged(entries, [], self.config, "pushed blob")
        self.assertEqual(hits, [("a.txt", "pushed blob", "c" * 40)])

    def test_tier3_designation_requires_exact_adr_path(self):
        self.patterns.touch(mode=0o600)
        self.file.write_text("address = " + "10." + "23.45.67\n", encoding='utf-8')
        self.config.update(tier3_files=["sample.txt"], tier3_adr="decision.md")
        (self.root / "decision.md").write_text("Status: Accepted\nAccept `sample.txt` as inventory.", encoding='utf-8')
        scan(self.root, self.patterns, [self.file], self.config)
        self.config["tier3_files"] = ["*.txt"]
        with self.assertRaises(ValueError):
            scan(self.root, self.patterns, [self.file], self.config)

    def test_invalid_visibility_cannot_downgrade_to_private(self):
        self.patterns.touch(mode=0o600)
        self.config["visibility"] = "typo"
        with self.assertRaisesRegex(ValueError, "visibility"):
            scan(self.root, self.patterns, [self.file], self.config)

    def test_fifo_cannot_block_scanner(self):
        os.mkfifo(self.patterns)
        with self.assertRaisesRegex(ValueError, "regular"):
            scan(self.root, self.patterns, [self.file], self.config)

    def test_proposed_adr_cannot_exempt_inventory(self):
        self.patterns.touch(mode=0o600)
        self.config.update(tier3_files=["sample.txt"], tier3_adr="decision.md")
        (self.root / "decision.md").write_text("Status: Proposed\nAccept `sample.txt`.", encoding='utf-8')
        with self.assertRaisesRegex(ValueError, "accepted"):
            scan(self.root, self.patterns, [self.file], self.config)

    def test_documentation_values_allowed(self):
        self.assertFalse(site_values("192.0.2.1 198.51.100.1 203.0.113.1 2001:db8::1 example.com home.arpa /home/you"))
        self.assertTrue(site_values("host." + "internal"))
        self.assertTrue(site_values(":".join(["2001", "4860", "", "1"])))

    def test_commit_subject(self):
        self.assertTrue(valid("feat(core): add checks"))
        self.assertTrue(valid("fix!: remove broken behavior"))
        self.assertFalse(valid("random change"))
        self.assertFalse(valid("feat: "))

    def test_personal_text_is_utf8_under_the_c_locale(self):
        # Locale text mode rejects a non-ASCII personal value. Tier 2 must read
        # the rules and hand the scanner the same UTF-8 bytes.
        probe = r"""
import contextlib, io, json, locale, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import privacy
import scanner
assert sys.flags.utf8_mode == 0, sys.flags.utf8_mode
assert locale.getencoding().lower() in ('ascii', 'ansi_x3.4-1968'), locale.getencoding()
base = Path(sys.argv[2])
root = base / 'repo'
root.mkdir()
(root / '.git').mkdir()
from privacy_rules import add_value, render_rules
rules = []
add_value(rules, 'username', 'caf\u00e9')
text = render_rules(rules)
patterns = base / 'rules.toml'
patterns.write_bytes(text.encode('utf-8'))
os.chmod(patterns, 0o600)
loaded = privacy.load_rules(patterns, root)
assert loaded == text, 'rules were not read as UTF-8'
(root / 'tools').mkdir()
(root / 'tools' / 'scanner-pin.json').write_text(json.dumps(
    {'version': '1.10.1', 'sha256': {'x64': '0' * 64, 'arm64': '0' * 64}}), encoding='utf-8')
tool = root / '.tools' / 'betterleaks' / 'betterleaks'
tool.parent.mkdir(parents=True)
tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                'if sys.argv[1:] == ["--version"]:\n'
                '    print("betterleaks version 1.10.1")\n'
                'sys.exit(0)\n', encoding='utf-8')
tool.chmod(0o755)
seen = base / 'seen.bin'
real_run = subprocess.run
def execute(args, **kwargs):
    if args and '--version' in args:
        return real_run(args, **kwargs)
    if '--config' in args:
        seen.write_bytes(Path(args[args.index('--config') + 1]).read_bytes())
    return subprocess.CompletedProcess(args, 0, b'[]', b'')
with patch.object(scanner.subprocess, 'run', side_effect=execute), contextlib.redirect_stdout(io.StringIO()):
    scanner.run_scan(root, root, personal_config=text)
assert seen.read_bytes() == text.encode('utf-8'), 'scanner config was not exact UTF-8'
"""
        env = git_isolation.fixture_env(LC_ALL='C', PYTHONUTF8='0', PYTHONCOERCECLOCALE='0')
        root = Path(__file__).resolve().parents[1]
        for label, tools in (('tools', root / 'tools'),
                             ('template', root / 'template/files/tools')):
            with self.subTest(copy=label):
                scratch = self.base / label
                scratch.mkdir()
                result = subprocess.run([sys.executable, '-B', '-c', probe, str(tools), str(scratch)],
                                        env=env, capture_output=True, encoding='utf-8', timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
