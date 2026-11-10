"""Exact runtime check, syntax validation and standard-library tests; no installs."""
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
expected = json.loads((ROOT / "project.json").read_text())["tool_pins"]["python"]
if platform.python_implementation() != "CPython" or platform.python_version() != expected:
    print("NOT RUN: example requires its exact recorded CPython pin")
    sys.exit(1)
for path in [ROOT / "total.py", *sorted((ROOT / "tests").glob("*.py"))]:
    compile(path.read_text(), str(path.relative_to(ROOT)), "exec")
print("PASS: example Python syntax (not comprehensive style lint)")
subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, check=True)
