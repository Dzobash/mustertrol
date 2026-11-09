"""CONT-001: the legacy direct-engine interface must fail closed."""
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WrapperTests(unittest.TestCase):
    def test_CONT001_copier_commands_remain_disabled(self):
        for args in (['image-build'], ['version'], ['new', 'target', '--vcs-ref', 'v1'], ['update']):
            result = subprocess.run([str(ROOT / 'mustertrol'), *args], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('disabled', result.stderr)

    def test_CONT001_docker_and_arbitrary_engines_are_refused(self):
        for engine in ('docker', '/usr/bin/podman', 'sh', ''):
            result = subprocess.run([str(ROOT / 'mustertrol'), 'self-test'],
                                    env=dict(os.environ, MUSTERTROL_ENGINE=engine), capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Refusing', result.stderr)
