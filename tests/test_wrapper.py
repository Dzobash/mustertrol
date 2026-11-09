"""Boundary tests use a fake engine, never start real containers."""
import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WrapperTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base = Path(self.space.name)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        engine = self.bin / "docker"
        engine.write_text('#!/bin/sh\nif [ "$1" = image ]; then exit 0; fi\nprintf "%s\\n" "$@" > "$ARG_RECORD"\n')
        engine.chmod(0o755)
        self.record = self.base / "args"
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"], MUSTERTROL_ENGINE="docker", XDG_CACHE_HOME=str(self.base), ARG_RECORD=str(self.record))
        key = hashlib.sha256((ROOT / "Containerfile").read_bytes() + (ROOT / "requirements.lock").read_bytes()).hexdigest()
        folder = self.base / "mustertrol"
        folder.mkdir()
        self.image_file = folder / f"docker-{key}.image"
        self.image_file.write_text("sha256:" + "a" * 64 + "\n")

    def invoke(self, *args):
        return subprocess.run([str(ROOT / "mustertrol"), *args], cwd=self.base, env=self.env, capture_output=True, text=True)

    def test_version_is_hardened_and_only_template_is_mounted(self):
        result = self.invoke("version")
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.record.read_text().splitlines()
        for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pull=never"):
            self.assertIn(flag, args)
        mounts = [a for a in args if a.startswith("type=bind")]
        self.assertEqual(len(mounts), 1)
        self.assertIn("dst=/template,readonly", mounts[0])
        self.assertIn("sha256:" + "a" * 64, args)
        self.assertEqual(args[-1], "--version")

    def test_invalid_or_missing_image_never_runs_engine(self):
        self.image_file.write_text("mutable:tag\n")
        self.assertNotEqual(self.invoke("version").returncode, 0)
        self.assertFalse(self.record.exists())
        self.image_file.unlink()
        self.assertNotEqual(self.invoke("version").returncode, 0)
        self.assertFalse(self.record.exists())

    def test_arbitrary_copier_flags_and_engine_rejected(self):
        self.assertNotEqual(self.invoke("version", "--trust").returncode, 0)
        self.env["MUSTERTROL_ENGINE"] = "sh"
        self.assertNotEqual(self.invoke("version").returncode, 0)
        self.assertFalse(self.record.exists())


if __name__ == "__main__":
    unittest.main()
