"""Pinned upstream v1 scanner: explicit setup only; the check never downloads."""
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE = 64 * 1024 * 1024


def pin(root=ROOT):
    data = json.loads((root / "tools/scanner-pin.json").read_text())
    if not re.fullmatch(r"1\.\d+\.\d+", data["version"]) or set(data["sha256"]) != {"x64", "arm64"}:
        raise ValueError("invalid stable v1 scanner pin")
    if any(not re.fullmatch(r"[a-f0-9]{64}", v) for v in data["sha256"].values()):
        raise ValueError("invalid archive hash")
    return data


def local_path(root):
    path = root / ".tools/betterleaks/betterleaks"
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("scanner path must not use symlinks")
    return path


def install(root=ROOT, *, system=None, machine=None, opener=urlopen):
    data = pin(root)
    system = system or platform.system()
    machine = machine or platform.machine()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine)
    if system != "Linux" or arch is None:
        raise ValueError("scanner setup supports Linux x64 and arm64 only")
    dest = local_path(root)
    if dest.exists() and not dest.is_file():
        raise ValueError("existing scanner is not a regular file")
    name = f"betterleaks_{data['version']}_linux_{arch}.tar.gz"
    url = f"https://github.com/betterleaks/betterleaks/releases/download/v{data['version']}/{name}"
    with opener(url, timeout=60) as response:
        archive = response.read(MAX_ARCHIVE + 1)
    if len(archive) > MAX_ARCHIVE or hashlib.sha256(archive).hexdigest() != data["sha256"][arch]:
        raise ValueError("scanner archive SHA-256 mismatch or size limit exceeded")
    # Never extract archive paths, links, devices or metadata to the filesystem.
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        members = bundle.getmembers()
        for member in members:
            p = Path(member.name)
            if p.is_absolute() or ".." in p.parts or not member.isfile() or member.size > MAX_ARCHIVE:
                raise ValueError("unsafe scanner archive member")
        binaries = [m for m in members if m.name == "betterleaks"]
        if len(binaries) != 1 or binaries[0].size == 0:
            raise ValueError("archive must contain one regular betterleaks file")
        binary = bundle.extractfile(binaries[0]).read()
    if dest.exists():
        if dest.read_bytes() != binary or dest.stat().st_mode & 0o777 != 0o755:
            raise ValueError("existing scanner differs; refusing replacement")
        print("PASS: existing repository scanner equals the pinned archive")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scanner-", dir=dest.parent) as scratch:
        candidate = Path(scratch) / "betterleaks"
        candidate.write_bytes(binary)
        candidate.chmod(0o755)
        os.link(candidate, dest)  # Atomic no-clobber publication, including racing creators.
    print("PASS: repository-local scanner archive hash verified; signature verification NOT RUN")


def environment():
    # Built-in upstream rules only. Do not inherit custom configs or live validation.
    return {k: v for k, v in os.environ.items()
            if not k.startswith(("BETTERLEAKS_", "GITLEAKS_"))}


def executable(root=ROOT):
    expected = pin(root)["version"]
    local = local_path(root)
    tool = str(local) if local.exists() else shutil.which("betterleaks") or shutil.which("betterleaks-v1")
    if not tool:
        raise ValueError("tier 1 NOT RUN: Betterleaks unavailable; choose scanner setup in the kickoff guide")
    try:
        result = subprocess.run([tool, "--version"], capture_output=True, text=True, env=environment(), check=True)
    except (OSError, subprocess.CalledProcessError):
        raise ValueError("tier 1 NOT RUN: Betterleaks version could not be verified") from None
    if result.stdout.strip() != "betterleaks version " + expected:
        raise ValueError("tier 1 NOT RUN: Betterleaks version differs from tools/scanner-pin.json")
    return tool


def command(tool, target):
    # v1 README + cmd/root.go: no custom config, filtering override or live API validation.
    return [tool, "dir", str(target), "--redact=100", "--no-banner", "--log-level", "error"]


def scan_files(root, files):
    tool = executable(root)
    with tempfile.TemporaryDirectory(prefix="repository-scan-") as directory:
        target = Path(directory)
        for path in files:
            dest = target / path.relative_to(root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        result = subprocess.run(command(tool, target), cwd=target, env=environment(), capture_output=True)
        if result.returncode:
            raise ValueError("tier 1 FAIL: secret scanner reported findings or an execution error (diagnostics withheld)")
    print("PASS: Betterleaks on distributable worktree files (history scan is a release check)")


if __name__ == "__main__":
    try:
        if sys.argv[1:]:
            raise ValueError("usage: scanner.py (explicit download setup only)")
        install()
    except (ValueError, OSError, tarfile.TarError):
        print("FAIL: scanner setup refused; check platform, pin, archive and existing file; nothing is overwritten")
        sys.exit(1)
