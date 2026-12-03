"""One canonical tools tree: every copy is checked byte for byte and by mode."""
import contextlib
import io
import shutil
import stat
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
import tool_tree

TOOLS = ROOT / 'tools'
EXAMPLE_TOOLS = ROOT / 'examples/integer-total/tools'


class ToolParityTests(unittest.TestCase):
    def test_root_copies_match_the_canonical_tree(self):
        self.assertEqual(tool_tree.differences(TOOLS, tool_tree.ROOT_ONLY), [])

    def test_example_copies_match_the_canonical_tree(self):
        self.assertEqual(tool_tree.differences(EXAMPLE_TOOLS, tool_tree.EXAMPLE_ONLY), [])

    def test_exception_lists_are_explicit_and_present(self):
        canonical = set(tool_tree.canonical_files())
        self.assertFalse(canonical & set(tool_tree.ROOT_ONLY))
        self.assertFalse(canonical & set(tool_tree.EXAMPLE_ONLY))
        for name in tool_tree.ROOT_ONLY:
            self.assertTrue((TOOLS / name).is_file(), name)
        for name in tool_tree.EXAMPLE_ONLY:
            self.assertTrue((EXAMPLE_TOOLS / name).is_file(), name)

    def test_a_byte_or_mode_difference_is_reported(self):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY), [])
            name = sorted(tool_tree.canonical_files())[0]
            target = copy / name
            target.write_bytes(target.read_bytes() + b'\n')
            self.assertIn(name + ': copy differs', ' '.join(tool_tree.differences(copy, tool_tree.ROOT_ONLY)))
            shutil.copy2(TOOLS / name, target)
            target.chmod(stat.S_IMODE(target.stat().st_mode) ^ 0o100)
            self.assertIn(name + ': copy differs', ' '.join(tool_tree.differences(copy, tool_tree.ROOT_ONLY)))

    def test_an_unlisted_extra_tool_is_reported(self):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            (copy / 'stray.py').write_text('# unlisted\n', encoding='utf-8')
            self.assertIn('stray.py: neither canonical nor a listed exception',
                          tool_tree.differences(copy, tool_tree.ROOT_ONLY))

    def test_a_symlinked_copy_is_reported_once(self):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            names = sorted(tool_tree.canonical_files())
            (copy / names[0]).unlink()
            (copy / names[0]).symlink_to(copy / names[1])
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY),
                             [names[0] + ': copy must be a regular file'])

    def test_a_subdirectory_is_reported(self):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            (copy / 'nested').mkdir()
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY),
                             ['nested: copy must be a regular file'])

    def test_a_tracked_file_under_pycache_fails_parity(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = Path(scratch) / 'repo'
            copy = repo / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            cache = copy / '__pycache__'
            cache.mkdir()
            (cache / 'committed.cpython-314.pyc').write_bytes(b'synthetic cache file\n')
            # Unmatched cache noise is ignored; a committed cache file is an entry.
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY), [])
            subprocess.run(['git', 'init', '-b', 'parity-task'], cwd=repo,
                           check=True, capture_output=True)
            subprocess.run(['git', 'add', '-f', '--', 'tools/__pycache__/committed.cpython-314.pyc'],
                           cwd=repo, check=True, capture_output=True)
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY),
                             ['__pycache__/committed.cpython-314.pyc: tracked file under __pycache__ '
                              'is neither canonical nor a listed exception'])

    def test_sync_repairs_drift_and_removes_unlisted_tools(self):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            name = sorted(tool_tree.canonical_files())[0]
            (copy / name).write_bytes(b'drifted\n')
            (copy / name).chmod(0o600)
            (copy / 'stray.py').write_text('# unlisted\n', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                tool_tree.sync(copy, tool_tree.ROOT_ONLY)
            self.assertEqual(tool_tree.differences(copy, tool_tree.ROOT_ONLY), [])
            self.assertFalse((copy / 'stray.py').exists())

    def test_sync_refuses_a_symlinked_destination_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            copy = base / 'tools'
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns('__pycache__'))
            outside = base / 'outside-tool.py'
            outside.write_bytes(b'# outside file that must keep its bytes\n')
            name = sorted(tool_tree.canonical_files())[0]
            (copy / name).unlink()
            (copy / name).symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'symlinked destination'):
                tool_tree.sync(copy, tool_tree.ROOT_ONLY)
            self.assertEqual(outside.read_bytes(), b'# outside file that must keep its bytes\n')
            self.assertTrue((copy / name).is_symlink())

    def test_sync_refuses_a_symlinked_tools_tree(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            linked = base / 'tools'
            shutil.copytree(TOOLS, base / 'real-tools', ignore=shutil.ignore_patterns('__pycache__'))
            linked.symlink_to(base / 'real-tools', target_is_directory=True)
            name = sorted(tool_tree.canonical_files())[0]
            (base / 'real-tools' / name).write_bytes(b'drifted\n')
            before = (base / 'real-tools' / name).read_bytes()
            with self.assertRaisesRegex(ValueError, 'must not be a symlink'):
                tool_tree.sync(linked, tool_tree.ROOT_ONLY)
            self.assertEqual((base / 'real-tools' / name).read_bytes(), before)

    def test_example_sync_refuses_a_symlinked_fixed_file(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            example = base / 'example'
            shutil.copytree(EXAMPLE_TOOLS.parent, example,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            outside = base / 'outside-Makefile'
            outside.write_bytes(b'# outside Makefile that must keep its bytes\n')
            (example / 'Makefile').unlink()
            (example / 'Makefile').symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'symlinked destination'):
                tool_tree.sync_example(example, ROOT / 'template')
            self.assertEqual(outside.read_bytes(), b'# outside Makefile that must keep its bytes\n')

    def test_example_sync_refuses_a_symlinked_ancestor(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            example = base / 'example'
            shutil.copytree(EXAMPLE_TOOLS.parent, example,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            outside = base / 'outside-docs'
            (example / 'docs').rename(outside)
            (example / 'docs').symlink_to(outside, target_is_directory=True)
            marker = outside / 'reference/checks.md'
            marker.write_bytes(b'# outside checks that must keep its bytes\n')
            with self.assertRaisesRegex(ValueError, 'symlinked destination'):
                tool_tree.sync_example(example, ROOT / 'template')
            self.assertEqual(marker.read_bytes(), b'# outside checks that must keep its bytes\n')

    def test_the_development_gate_is_root_only_and_listed(self):
        makefile = (ROOT / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('python3 tools/dev_check.py', makefile)
        self.assertNotIn('--development', makefile)
        self.assertIn('python3 tools/tool_tree.py --root', makefile)
        self.assertIn('python3 tools/tool_tree.py --example', makefile)
        self.assertIn('dev_check.py', tool_tree.ROOT_ONLY)
        self.assertFalse((ROOT / 'template/files/tools/dev_check.py').exists())

    def test_development_gate_needs_the_template_source(self):
        self.assertTrue(dev_check.is_template_source(ROOT))
        with tempfile.TemporaryDirectory() as scratch:
            with mock.patch.object(dev_check, 'ROOT', Path(scratch)):
                with self.assertRaisesRegex(ValueError, 'only for the template source'):
                    dev_check.main()


if __name__ == '__main__':
    unittest.main()
