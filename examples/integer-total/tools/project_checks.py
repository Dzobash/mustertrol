"""Runtime release-line check, syntax and standard-library tests; no installs."""
import tomllib
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
expected = tomllib.loads((ROOT / "mise.toml").read_text(encoding='utf-8'))["tools"]["python"]
if platform.python_implementation() != "CPython" or ".".join(platform.python_version_tuple()[:2]) != expected:
    print("NOT RUN: example requires the recorded CPython 3.14 release line")
    sys.exit(1)
for path in [ROOT / "total.py", *sorted((ROOT / "tests").glob("*.py"))]:
    compile(path.read_text(encoding='utf-8'), str(path.relative_to(ROOT)), "exec")
print("PASS: example Python syntax (not comprehensive style lint)")
subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, check=True)
