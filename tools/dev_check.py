"""Root-only development gate: the shared stages plus template-source checks.

The shipped `tools/check.py` is the consumer gate and holds no development
path, so a generated repository cannot select these stages by creating a file
at `template/manifest.json`. This entry point never reaches the template; the
root Makefile runs it for the template source checkout only.
"""
import json
import subprocess
import sys
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parents[1]


def is_template_source(root):
    """Only the template source keeps the fixed tree; a copy never receives it."""
    return (root / "template/manifest.json").is_file()


def main():
    if not is_template_source(ROOT):
        raise ValueError("the development gate is only for the template source checkout")
    files = check.source_files(ROOT)
    config = json.loads((ROOT / "project.json").read_text(encoding='utf-8'))
    # The template source records maintenance configuration, not confirmed
    # kickoff answers, so it runs the shared stages without policy validation.
    check.stages(files, config)
    subprocess.run([sys.executable, "tools/catalogue.py", "--check", "--playbook"],
                   cwd=ROOT, check=True)
    # Template-source content checks, both root-only: assembled samples and the
    # regression suite.
    subprocess.run([sys.executable, "tools/template_samples.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                    "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, check=True)
    print("PASS: development gate at maturity 1; levels 2/3 inactive")


if __name__ == "__main__":
    try:
        if sys.argv[1:]:
            raise ValueError("usage: dev_check.py")
        main()
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
