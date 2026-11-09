"""CORE-001: one fail-closed gate; no downloads and no formatting mutations."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from instructions import check as instruction_check
from commitlint import valid
from files import source_files
from privacy import pattern_path, scan
from policy import validate

ROOT = Path(__file__).resolve().parents[1]


def structure(files):
    errors = []
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        if path.suffix == ".rej":
            errors.append(f"{name}: unresolved update rejection")
        try:
            content = path.read_text()
        except UnicodeError:
            continue
        if content and not content.endswith("\n"):
            errors.append(f"{name}: missing final newline")
        for line in content.splitlines():
            if line.rstrip() != line:
                errors.append(f"{name}: trailing whitespace")
            if re.match(r"^(<{7}|={7}|>{7})( |$)", line):
                errors.append(f"{name}: conflict marker")
        if path.suffix != ".md":
            continue
        if not content.startswith("# ") and path.name not in {"CLAUDE.md", "GEMINI.md"}:
            errors.append(f"{name}: missing Markdown title")
        for target in re.findall(r"(?<!!)\[[^\]]*\]\(([^ )]+)(?: [^)]*)?\)", content):
            parts = urlsplit(target.strip("<>"))
            if parts.scheme or target.startswith("#") or not parts.path:
                continue
            linked = (path.parent / unquote(parts.path)).resolve()
            if not linked.is_relative_to(ROOT) or not linked.exists():
                errors.append(f"{name}: broken or external local link")
    if errors:
        raise ValueError("\n".join(errors))
    print("PASS: formatting, local link targets and conflict markers")
    print("NOT RUN: external link availability and Markdown anchor validation (offline gate)")


def secrets(files):
    tool = shutil.which("gitleaks")
    if not tool:
        raise ValueError("tier 1 NOT RUN: gitleaks unavailable; obtain the pinned scanner through the reviewed dependency route")
    expected = __import__("tomllib").loads((ROOT / "mise.toml").read_text())["tools"]["gitleaks"]
    version = subprocess.run([tool, "version"], capture_output=True, text=True, check=True).stdout.strip()
    if version != expected:
        raise ValueError("tier 1 NOT RUN: gitleaks version differs from mise.toml")
    with tempfile.TemporaryDirectory(prefix="repository-scan-") as directory:
        root = Path(directory)
        for path in files:
            dest = root / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        result = subprocess.run([tool, "dir", str(root), "--config", str(ROOT / ".gitleaks.toml"), "--redact=100", "--no-banner", "--log-level", "error"], capture_output=True)
        if result.returncode:
            raise ValueError("tier 1 FAIL: secret scanner reported findings or an execution error (diagnostics withheld)")
    print("PASS: gitleaks on distributable worktree files (history scan is a release check)")


def history():
    probe = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, capture_output=True)
    if probe.returncode:
        print("NOT RUN: commit history lint (unborn branch); commit-msg hook covers first commit")
        return
    subjects = subprocess.run(["git", "log", "--format=%s"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
    if not all(valid(s) for s in subjects):
        raise ValueError("commit history contains a non-Conventional subject")
    print("PASS: Conventional Commit history")


def main():
    files = source_files(ROOT)
    config = json.loads((ROOT / "project.json").read_text())
    validate(config)
    if config["maturity"] != 1:
        raise ValueError("NOT RUN: higher-level gates not implemented; refusing readiness claim")
    if config.get("visibility") not in {"public", "private"}:
        raise ValueError("visibility must be answered")
    structure(files)
    instruction_check(ROOT, files)
    scan(ROOT, pattern_path(), files, config)
    secrets(files)
    history()
    subprocess.run([sys.executable, "tools/catalogue.py", "--check"], cwd=ROOT, check=True)
    tailored = ROOT / "tools/project_checks.py"
    if not tailored.is_file():
        raise ValueError("language/content checks NOT RUN: tools/project_checks.py is missing")
    subprocess.run([sys.executable, str(tailored)], cwd=ROOT, check=True)
    print("PASS: make check at maturity 1; levels 2/3 inactive")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
