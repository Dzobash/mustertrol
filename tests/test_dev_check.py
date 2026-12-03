"""Verify honest skip reporting in the development gate and CI workflow wiring."""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / "tools"))
import check
import dev_check


class DevCheckSkipTests(unittest.TestCase):
    def _env_without_scanner(self):
        env = dict(os.environ)
        env.pop("HISTORY_REAL_SCANNER", None)
        return env

    def _quiet_run(self, root, env=None):
        real_run = subprocess.run

        def run(cmd, **kw):
            if not kw.get("capture_output"):
                kw["stderr"] = subprocess.DEVNULL
            return real_run(cmd, **kw)

        ctx = patch.dict(os.environ, env, clear=True) if env is not None else contextlib.nullcontext()
        with ctx, patch.object(dev_check.subprocess, "run", side_effect=run):
            return dev_check.run_unit_suite(root=root, start_dir="tests")

    def test_format_skips_summarizes_counts_and_unique_reasons(self):
        self.assertIsNone(dev_check.format_skips([]))
        self.assertEqual(
            dev_check.format_skips([
                ["test_a", "real scanner probe is opt-in"],
                ["test_b", "real scanner probe is opt-in"],
            ]),
            "NOT RUN: 2 skipped tests (real scanner probe is opt-in)",
        )
        self.assertEqual(
            dev_check.format_skips([
                ["test_a", "beta\nreason"],
                ["test_b", "alpha"],
                ["test_c", "   "],
            ]),
            "NOT RUN: 3 skipped tests (alpha; beta reason; no reason given)",
        )

    def test_unset_history_real_scanner_defaults_to_local_scanner(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            scanner = root / ".tools/betterleaks/betterleaks"
            scanner.parent.mkdir(parents=True)
            scanner.write_text("#!/bin/sh\necho betterleaks version 1.10.1\n", encoding="utf-8")
            scanner.chmod(0o755)
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_real_probe.py").write_text(
                "import os, unittest\n"
                "from pathlib import Path\n\n"
                "@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')\n"
                "class SyntheticRealProbe(unittest.TestCase):\n"
                "    def test_probe_uses_default_local_scanner(self):\n"
                f"        self.assertEqual(Path(os.environ['HISTORY_REAL_SCANNER']), Path({str(scanner.resolve())!r}))\n",
                encoding="utf-8",
            )
            summary = self._quiet_run(root, env=self._env_without_scanner())
            self.assertEqual(summary["tests_run"], 1)
            self.assertEqual(summary["skipped"], [])

            # Empty HISTORY_REAL_SCANNER also falls back to the local scanner.
            empty_env = dict(self._env_without_scanner(), HISTORY_REAL_SCANNER="")
            summary_empty = self._quiet_run(root, env=empty_env)
            self.assertEqual(summary_empty["tests_run"], 1)
            self.assertEqual(summary_empty["skipped"], [])

            # An explicit out-of-tree regular executable override is preserved.
            override_path = root / "custom-scanner"
            override_path.write_text("#!/bin/sh\necho betterleaks version 1.10.1\n", encoding="utf-8")
            override_path.chmod(0o755)
            override = str(override_path.resolve())
            self.assertEqual(
                dev_check.resolve_real_scanner(root, {"HISTORY_REAL_SCANNER": override}),
                override,
            )

    def test_history_real_scanner_override_contract(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            root = base / "repo"
            root.mkdir()
            tests_dir = root / "tests"
            tests_dir.mkdir()
            outside_bin = base / "outside-betterleaks"
            outside_bin.write_text("#!/bin/sh\necho betterleaks version 1.10.1\n", encoding="utf-8")
            outside_bin.chmod(0o755)
            outside_str = str(outside_bin.resolve())

            # Out-of-tree regular executable file is allowed and passed to probes.
            (tests_dir / "test_override_probe.py").write_text(
                "import os, unittest\n\n"
                "@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')\n"
                "class OverrideProbe(unittest.TestCase):\n"
                "    def test_uses_override(self):\n"
                f"        self.assertEqual(os.environ['HISTORY_REAL_SCANNER'], {outside_str!r})\n",
                encoding="utf-8",
            )
            env_with_override = dict(self._env_without_scanner(), HISTORY_REAL_SCANNER=outside_str)
            summary = self._quiet_run(root, env=env_with_override)
            self.assertEqual(summary["tests_run"], 1)
            self.assertEqual(summary["skipped"], [])

            # Prepare invalid override targets.
            symlink_to_exec = base / "symlink-betterleaks"
            symlink_to_exec.symlink_to(outside_bin)
            broken_symlink = base / "broken-betterleaks"
            broken_symlink.symlink_to(base / "does-not-exist")
            non_exec = base / "non-exec-betterleaks"
            non_exec.write_text("#!/bin/sh\n", encoding="utf-8")
            non_exec.chmod(0o644)
            dir_target = base / "dir-betterleaks"
            dir_target.mkdir()
            dir_target.chmod(0o755)
            rel_existing = root / "rel-betterleaks"
            rel_existing.write_text("#!/bin/sh\n", encoding="utf-8")
            rel_existing.chmod(0o755)
            dotdot_path = str(base / "sub" / ".." / "outside-betterleaks")

            invalid_cases = (
                ("relative-bare", "betterleaks", "absolute path"),
                ("relative-existing", "./rel-betterleaks", "absolute path"),
                ("relative-dot-tools", ".tools/betterleaks/betterleaks", "absolute path"),
                ("dotdot-segment", dotdot_path, "absolute path"),
                ("whitespace-only", "   ", "absolute path"),
                ("nul-byte", "/tmp/better\x00leaks", "valid absolute path"),
                ("missing", str((base / "missing-betterleaks").resolve()), "existing regular executable"),
                ("symlink", str(symlink_to_exec), "must not be a symlink"),
                ("broken-symlink", str(broken_symlink), "must not be a symlink"),
                ("directory", str(dir_target.resolve()), "regular executable file"),
                ("non-executable", str(non_exec.resolve()), "must be executable"),
                ("trailing-slash", outside_str + "/", "regular executable file"),
                ("trailing-slash-dot", outside_str + "/.", "regular executable file"),
            )
            for label, bad_value, expected_msg in invalid_cases:
                with self.subTest(case=label):
                    with self.assertRaises(ValueError) as caught:
                        dev_check.resolve_real_scanner(root, {"HISTORY_REAL_SCANNER": bad_value})
                    self.assertIn(expected_msg, str(caught.exception))
                    if "\x00" not in bad_value:
                        bad_env = dict(self._env_without_scanner(), HISTORY_REAL_SCANNER=bad_value)
                        with self.assertRaises(ValueError) as suite_caught:
                            self._quiet_run(root, env=bad_env)
                        self.assertIn(expected_msg, str(suite_caught.exception))

            # CLI (both default gate and --test) refuses invalid HISTORY_REAL_SCANNER cleanly.
            cli_cases = (
                ("relative/betterleaks", "FAIL: HISTORY_REAL_SCANNER must be an absolute path"),
                (outside_str + "/", "FAIL: HISTORY_REAL_SCANNER must name a regular executable file"),
                (outside_str + "/.", "FAIL: HISTORY_REAL_SCANNER must name a regular executable file"),
            )
            for bad_cli_value, expected_cli_msg in cli_cases:
                bad_cli_env = dict(self._env_without_scanner(), HISTORY_REAL_SCANNER=bad_cli_value)
                for cli_args in ([], ["--test", "discover", "-s", "tests"]):
                    with self.subTest(cli_value=bad_cli_value, cli_args=cli_args):
                        cli = subprocess.run(
                            [sys.executable, str(ROOT / "tools/dev_check.py"), *cli_args],
                            cwd=root, env=bad_cli_env, capture_output=True, encoding="utf-8",
                        )
                        self.assertEqual(cli.returncode, 1, cli.stdout + cli.stderr)
                        self.assertIn(expected_cli_msg, cli.stdout)
                        self.assertNotIn("PASS:", cli.stdout)

    def test_missing_or_unusable_local_scanner_reports_actionable_not_run(self):
        cases = ("missing", "not_executable", "symlink")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                if case == "not_executable":
                    scanner = root / ".tools/betterleaks/betterleaks"
                    scanner.parent.mkdir(parents=True)
                    scanner.write_text("#!/bin/sh\n", encoding="utf-8")
                    scanner.chmod(0o644)
                elif case == "symlink":
                    target = root / "outside-betterleaks"
                    target.write_text("#!/bin/sh\n", encoding="utf-8")
                    target.chmod(0o755)
                    scanner = root / ".tools/betterleaks/betterleaks"
                    scanner.parent.mkdir(parents=True)
                    scanner.symlink_to(target)
                tests_dir = root / "tests"
                tests_dir.mkdir()
                (tests_dir / "test_real_probe.py").write_text(
                    "import os, unittest\n\n"
                    "@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')\n"
                    "class SyntheticRealProbe(unittest.TestCase):\n"
                    "    def test_probe(self):\n"
                    "        self.fail('should skip when scanner is unavailable')\n",
                    encoding="utf-8",
                )
                with self.assertRaises(dev_check.NotRunError) as caught:
                    self._quiet_run(root, env=self._env_without_scanner())
                message = str(caught.exception)
                self.assertIn("NOT RUN: 1 skipped tests (real scanner probe is opt-in)", message)
                self.assertIn(".tools/betterleaks/betterleaks", message)
                self.assertIn("make scanner", message)
                self.assertNotIn("PASS:", message)

    def test_sample_environment_exposes_only_scanner_and_does_not_shadow_other_commands(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            root = base / "repo"
            root.mkdir()
            sys_bin = base / "sys-bin"
            sys_bin.mkdir()
            real_make = sys_bin / "make"
            real_make.write_text("#!/bin/sh\necho REAL_MAKE\n", encoding="utf-8")
            real_make.chmod(0o755)
            base_env = {"PATH": str(sys_bin)}

            # Without a local scanner, PATH is unchanged.
            with dev_check.sample_environment(root, base_env) as env_missing:
                self.assertEqual(env_missing["PATH"], str(sys_bin))

            # Install both the scanner and a planted shadowing `make` in .tools/betterleaks/.
            scanner_dir = root / ".tools/betterleaks"
            scanner_dir.mkdir(parents=True)
            scanner = scanner_dir / "betterleaks"
            scanner.write_text("#!/bin/sh\necho betterleaks version 1.10.1\n", encoding="utf-8")
            scanner.chmod(0o755)
            planted_make = scanner_dir / "make"
            planted_make.write_text("#!/bin/sh\necho SHADOWED_MAKE\nexit 99\n", encoding="utf-8")
            planted_make.chmod(0o755)

            with dev_check.sample_environment(root, base_env) as sample_env:
                path_parts = sample_env["PATH"].split(os.pathsep)
                exposed_dir = Path(path_parts[0])
                self.assertNotIn(str(scanner_dir.resolve()), path_parts)
                self.assertEqual([p.name for p in exposed_dir.iterdir()], ["betterleaks"])
                found_scanner = shutil.which("betterleaks", path=sample_env["PATH"])
                self.assertIsNotNone(found_scanner)
                self.assertEqual(Path(found_scanner).resolve(), scanner.resolve())
                found_make = shutil.which("make", path=sample_env["PATH"])
                self.assertEqual(Path(found_make).resolve(), real_make.resolve())
                make_result = subprocess.run(
                    ["make"], env=sample_env, capture_output=True, encoding="utf-8", check=True,
                )
                self.assertEqual(make_result.stdout.strip(), "REAL_MAKE")
                scanner_result = subprocess.run(
                    ["betterleaks"], env=sample_env, capture_output=True, encoding="utf-8", check=True,
                )
                self.assertEqual(scanner_result.stdout.strip(), "betterleaks version 1.10.1")
            self.assertFalse(exposed_dir.exists())

    def test_skipped_tests_report_not_run_and_never_count_as_pass(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_synthetic_skip.py").write_text(
                "import unittest\n\n"
                "@unittest.skipUnless(False, 'real scanner probe is opt-in')\n"
                "class OptInProbe(unittest.TestCase):\n"
                "    def test_probe(self):\n"
                "        self.fail('should be skipped')\n\n"
                "class MixedTests(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n\n"
                "    def test_missing_prereq(self):\n"
                "        self.skipTest('missing prerequisite')\n",
                encoding="utf-8",
            )
            clean_env = self._env_without_scanner()
            with self.assertRaises(dev_check.NotRunError) as caught:
                self._quiet_run(root, env=clean_env)
            self.assertIn(
                "NOT RUN: 2 skipped tests (missing prerequisite; real scanner probe is opt-in)",
                str(caught.exception),
            )
            self.assertIn("make scanner", str(caught.exception))

            # Prove dev_check.main() never prints PASS when tests skip.
            (root / "template").mkdir()
            (root / "template/manifest.json").write_text("{}\n", encoding="utf-8")
            (root / "project.json").write_text('{"maturity": 1, "visibility": "public"}\n', encoding="utf-8")
            output = io.StringIO()
            real_run = subprocess.run
            with patch.dict(os.environ, clean_env, clear=True), \
                    patch.object(dev_check, "ROOT", root), \
                    patch.object(check, "source_files", return_value=[]), \
                    patch.object(check, "stages"), \
                    patch.object(dev_check.subprocess, "run", side_effect=lambda cmd, **kw: (
                        real_run(cmd, **({**kw, "stderr": subprocess.DEVNULL}
                                         if not kw.get("capture_output") else kw))
                        if "-c" in cmd or kw.get("capture_output")
                        else subprocess.CompletedProcess(cmd, 0)
                    )), \
                    contextlib.redirect_stdout(output):
                with self.assertRaises(dev_check.NotRunError) as main_caught:
                    dev_check.main()
            self.assertIn(
                "NOT RUN: 2 skipped tests (missing prerequisite; real scanner probe is opt-in)",
                str(main_caught.exception),
            )
            self.assertNotIn("PASS:", output.getvalue())

            # Prove the dev_check.py CLI entry point exits 1 and prints NOT RUN (never PASS).
            harness = (
                "import runpy, subprocess, sys\n"
                "from pathlib import Path\n"
                "from unittest.mock import patch\n"
                "tools = Path(sys.argv[1])\n"
                "root = Path(sys.argv[2])\n"
                "sys.path.insert(0, str(tools))\n"
                "import check\n"
                "real_run = subprocess.run\n"
                "sys.argv = [str(tools / 'dev_check.py')]\n"
                "with patch.object(check, 'source_files', return_value=[]), "
                "patch.object(check, 'stages'), "
                "patch.object(subprocess, 'run', side_effect=lambda cmd, **kw: "
                "real_run(cmd, **{**kw, 'cwd': root}) if '-c' in cmd or kw.get('capture_output') "
                "else subprocess.CompletedProcess(cmd, 0)):\n"
                "    runpy.run_path(str(tools / 'dev_check.py'), run_name='__main__')\n"
            )
            cli = subprocess.run(
                [sys.executable, "-c", harness, str(ROOT / "tools"), str(root)],
                capture_output=True, encoding="utf-8", env=clean_env,
            )
            self.assertEqual(cli.returncode, 1, cli.stdout + cli.stderr)
            self.assertIn(
                "NOT RUN: 2 skipped tests (missing prerequisite; real scanner probe is opt-in)",
                cli.stdout,
            )
            self.assertNotIn("PASS:", cli.stdout)

    def test_failing_suite_still_prints_not_run_for_skips_and_fails(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_fail_and_skip.py").write_text(
                "import unittest\n\n"
                "class FailAndSkip(unittest.TestCase):\n"
                "    def test_fail(self):\n"
                "        self.fail('deliberate failure')\n\n"
                "    def test_skip(self):\n"
                "        self.skipTest('synthetic skip')\n",
                encoding="utf-8",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaises(subprocess.CalledProcessError):
                self._quiet_run(root)
            self.assertIn("NOT RUN: 1 skipped tests (synthetic skip)", output.getvalue())

    def test_zero_discovered_tests_is_not_run_not_pass(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "tests").mkdir()
            with self.assertRaisesRegex(dev_check.NotRunError, r"^NOT RUN: 0 unit tests executed$"):
                self._quiet_run(root)

    def test_passing_suite_with_zero_skips_succeeds(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_pass.py").write_text(
                "import unittest\n\n"
                "class PassOnly(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual(1 + 1, 2)\n",
                encoding="utf-8",
            )
            summary = self._quiet_run(root)
            self.assertEqual(summary["tests_run"], 1)
            self.assertEqual(summary["skipped"], [])

    def test_genuinely_unavailable_checks_keep_not_run_output(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            env = git_isolation.fixture_env(GIT_CONFIG_SYSTEM=os.devnull)
            subprocess.run(["git", "init", "-b", "unborn-task"], cwd=root, env=env,
                           check=True, capture_output=True)
            readme = root / "README.md"
            readme.write_text("# Sample\n", encoding="utf-8")
            output = io.StringIO()
            with patch.object(check, "ROOT", root), contextlib.redirect_stdout(output):
                check.structure([readme])
                check.history()
            text = output.getvalue()
            self.assertIn(
                "PASS: formatting, local link targets, local anchors, tables and conflict markers",
                text,
            )
            self.assertIn(
                "NOT RUN: external link availability (offline gate)",
                text,
            )
            self.assertIn(
                "NOT RUN: commit history lint (unborn branch); commit-msg hook covers first commit",
                text,
            )

    def test_real_skip_route_tests_do_not_collect_double_only_methods(self):
        tests_dir = str(ROOT / "tests")
        if tests_dir not in sys.path:
            sys.path.insert(0, tests_dir)
        import test_worktree_skips

        double_only = (
            "test_tier1_canary_is_unpadded_and_left_out_of_the_report",
            "test_canary_match_and_bad_reports_do_not_hide_a_real_result",
            "test_scanner_that_reports_nothing_is_not_run_not_pass",
        )
        double_names = set(unittest.defaultTestLoader.getTestCaseNames(test_worktree_skips.SkipRouteTests))
        real_names = set(unittest.defaultTestLoader.getTestCaseNames(test_worktree_skips.RealSkipRouteTests))
        for name in double_only:
            self.assertIn(name, double_names)
            self.assertNotIn(name, real_names)
        self.assertGreater(len(real_names), 0)

    def test_ci_workflow_enables_real_scanner_and_lowest_python_with_sha_pins(self):
        workflow = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
        uses_lines = [line.strip() for line in workflow.splitlines() if re.match(r"^\s*-?\s*uses:", line)]
        self.assertGreaterEqual(len(uses_lines), 4)
        for line in uses_lines:
            self.assertRegex(line, r"uses:\s+[^@\s]+@[0-9a-f]{40}(\s+#.*)?$")
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn('HISTORY_REAL_SCANNER=$GITHUB_WORKSPACE/.tools/betterleaks/betterleaks', workflow)
        self.assertIn('python-version: "3.11"', workflow)
        self.assertIn("tools/template_samples.py", workflow)

    def test_docs_state_tested_git_version_and_mark_minimum_not_run(self):
        for name in ("KICKOFF.md", "README.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            with self.subTest(doc=name):
                self.assertIn("2.56.1", text)
                self.assertIn("2.45", text)
                self.assertRegex(text, r"Git 2\.36\s+minimum\s+is\s+NOT RUN")
                self.assertRegex(text, r"HISTORY_REAL_SCANNER`\s+only\s+supplies\s+the\s+unit-test\s+probes")
                self.assertRegex(text, r"discoverable\s+scanner")
                self.assertRegex(text, r"final\s+gate\s+`PASS`")
                self.assertRegex(text, r"or\s+on\s+`PATH`\s+together\s+with\s+`HISTORY_REAL_SCANNER`")
        adr_0053 = (ROOT / "docs/adr/0053-github-ci-and-native-security.md").read_text(encoding="utf-8")
        self.assertIn("## Note (2026-12-03, real-scanner CI wiring and Python 3.11 sample job)", adr_0053)
        self.assertIn("samples-python-3-11", adr_0053)
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for token in ("make scanner", "Git 2.45", "shallow clone", "HISTORY_REAL_SCANNER"):
            self.assertIn(token, contributing)
        self.assertRegex(contributing, r"HISTORY_REAL_SCANNER`\s+only\s+supplies\s+the\s+unit-test\s+probes")
        self.assertRegex(contributing, r"discoverable\s+scanner")
        self.assertRegex(contributing, r"final\s+gate\s+`PASS`")
        self.assertRegex(contributing, r"or\s+put\s+it\s+on\s+`PATH`\s+together\s+with\s+`HISTORY_REAL_SCANNER`")


if __name__ == "__main__":
    unittest.main()
