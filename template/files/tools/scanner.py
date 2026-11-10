"""Pinned upstream v1 scanner: explicit setup only; the check never downloads."""
import hashlib
from http.client import HTTPException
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
from zlib import error as ZlibError

ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE = 64 * 1024 * 1024


class SetupRefusal(ValueError):
    """A fixed, public diagnostic; never include paths, URLs or exception text."""


def pin(root=ROOT):
    try:
        data = json.loads((root / "tools/scanner-pin.json").read_text())
        valid = (isinstance(data, dict) and re.fullmatch(r"1\.\d+\.\d+", data["version"])
                 and isinstance(data["sha256"], dict) and set(data["sha256"]) == {"x64", "arm64"}
                 and all(re.fullmatch(r"[a-f0-9]{64}", v) for v in data["sha256"].values()))
    except (OSError, ValueError, KeyError, TypeError):
        raise SetupRefusal("invalid scanner pin") from None
    if not valid:
        raise SetupRefusal("invalid scanner pin")
    return data


def local_path(root):
    path = root / ".tools/betterleaks/betterleaks"
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise SetupRefusal("scanner path must not use symlinks")
    return path


def install(root=ROOT, *, system=None, machine=None, opener=urlopen):
    data = pin(root)
    system = system or platform.system()
    machine = machine or platform.machine()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine)
    if system != "Linux" or arch is None:
        raise SetupRefusal("wrong platform; scanner setup supports Linux x64 and arm64 only")
    dest = local_path(root)
    if dest.exists() and not dest.is_file():
        raise SetupRefusal("existing scanner is not a regular file; refusing replacement")
    name = f"betterleaks_{data['version']}_linux_{arch}.tar.gz"
    url = f"https://github.com/betterleaks/betterleaks/releases/download/v{data['version']}/{name}"
    try:
        with opener(url, timeout=60) as response:
            archive = response.read(MAX_ARCHIVE + 1)
    except (OSError, HTTPException):
        raise SetupRefusal("download failed") from None
    if len(archive) > MAX_ARCHIVE:
        raise SetupRefusal("scanner archive size limit exceeded")
    if hashlib.sha256(archive).hexdigest() != data["sha256"][arch]:
        raise SetupRefusal("scanner archive SHA-256 mismatch")
    # Never extract archive paths, links, devices or metadata to the filesystem.
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
            members = bundle.getmembers()
            for member in members:
                p = Path(member.name)
                if p.is_absolute() or ".." in p.parts or not member.isfile() or member.size > MAX_ARCHIVE:
                    raise SetupRefusal("unsafe scanner archive member")
            binaries = [m for m in members if m.name == "betterleaks"]
            if len(binaries) != 1 or binaries[0].size == 0:
                raise SetupRefusal("unsafe scanner archive; expected one regular betterleaks file")
            binary = bundle.extractfile(binaries[0]).read()
    except (tarfile.TarError, OSError, EOFError, ZlibError):
        raise SetupRefusal("unsafe scanner archive") from None
    if dest.exists():
        if dest.read_bytes() != binary or dest.stat().st_mode & 0o777 != 0o755:
            raise SetupRefusal("existing scanner differs; refusing replacement")
        print("PASS: existing repository scanner equals the pinned archive")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scanner-", dir=dest.parent) as scratch:
        candidate = Path(scratch) / "betterleaks"
        candidate.write_bytes(binary)
        candidate.chmod(0o755)
        try:
            os.link(candidate, dest)  # Atomic no-clobber publication, including racing creators.
        except FileExistsError:
            raise SetupRefusal("existing scanner appeared; refusing replacement") from None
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


def main(argv=None):
    try:
        args = sys.argv[1:] if argv is None else argv
        if args:
            raise SetupRefusal("usage: scanner.py (explicit download setup only)")
        install()
    except SetupRefusal as error:
        print("FAIL: scanner setup refused: " + str(error))
        return 1
    except (ValueError, OSError, tarfile.TarError):
        print("FAIL: scanner setup refused: file operation failed (details withheld)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
