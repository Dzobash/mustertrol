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
            if not k.startswith(("BETTERLEAKS_", "GITLEAKS_", "GIT_"))}


def executable(root=ROOT, tier=1):
    expected = pin(root)["version"]
    local = local_path(root)
    tool = str(local) if local.exists() else shutil.which("betterleaks") or shutil.which("betterleaks-v1")
    if not tool:
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks unavailable; choose scanner setup in the kickoff guide")
    try:
        result = subprocess.run([tool, "--version"], capture_output=True, text=True, env=environment(), check=True)
    except (OSError, subprocess.CalledProcessError):
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks version could not be verified") from None
    if result.stdout.strip() != "betterleaks version " + expected:
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks version differs from tools/scanner-pin.json")
    return tool


def command(tool, target, *, personal_config=None, history=False):
    # ADR 0034: default Git isolation is mandatory; never trust target-local config.
    args = [tool, "git" if history else "dir", str(target), "--redact=100", "--no-banner", "--log-level", "error",
            "--report-format", "json", "--report-path", "-"]
    if history:
        args += ["--log-opts=--all --full-history"]
    if personal_config is not None:
        args += ["--config", str(personal_config), "--ignore-gitleaks-allow"]
    return args


def findings(result, target, tier, filenames=None):
    # The stdout report is memory-only. Neither stderr nor unselected JSON fields
    # (including source context) may reach the terminal, even on malformed output.
    try:
        report = json.loads(result.stdout)
        if (result.returncode not in (0, 1) or result.stderr.strip()
                or not isinstance(report, list) or bool(report) != bool(result.returncode)):
            raise ValueError
        safe = []
        for item in report:
            rule, name, line = item['RuleID'], item['File'], item['StartLine']
            if not isinstance(rule, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', rule):
                raise ValueError
            if not isinstance(name, str) or type(line) is not int or line < 1:
                raise ValueError
            path = Path(name)
            if path.is_absolute():
                path = path.relative_to(target)
            if not path.parts or '..' in path.parts:
                raise ValueError
            name = path.as_posix()
            safe.append((rule, (filenames or {}).get(name, name), line))
    except (ValueError, TypeError, KeyError):
        raise ValueError(f'tier {tier} FAIL: scanner execution or report error (diagnostics withheld)') from None
    for rule, name, line in safe:
        print(f'FAIL tier {tier}: {rule} {json.dumps(name, ensure_ascii=True)}:{line}')
    if safe:
        raise ValueError(f'tier {tier} FAIL: scanner reported {len(safe)} finding(s)')


IGNORE_FILES = {'.betterleaksignore', '.gitleaksignore'}


def copy_scan_files(source, files, destination, *, personal=False):
    filenames = {}
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError('scanner input must be a regular file without symlinks')
        relative = path.relative_to(source)
        dest = destination / relative
        if personal and relative.as_posix() in IGNORE_FILES:
            # Still scan the bytes, but never expose the name as scanner metadata.
            fd, name = tempfile.mkstemp(prefix='personal-content-', suffix='.txt', dir=destination)
            os.close(fd)
            dest = Path(name)
            filenames[dest.name] = relative.as_posix()
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    return filenames


def _run_scan(root, target, *, personal_config=None, history=False, filenames=None):
    tier = 2 if personal_config is not None else 1
    tool = executable(root, tier=tier)
    with tempfile.TemporaryDirectory(prefix="scanner-config-") as scratch:
        config = None
        if personal_config is not None:
            config = Path(scratch) / 'personal.toml'
            fd = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w') as stream:
                stream.write(personal_config)
        try:
            result = subprocess.run(command(tool, target, personal_config=config, history=history),
                                    cwd=scratch, env=environment(), capture_output=True)
        except OSError:
            raise ValueError(f'tier {tier} NOT RUN: scanner could not execute') from None
        findings(result, target, tier, filenames)
    scope = 'Git history (--all --full-history)' if history else 'distributable worktree files'
    print(f'PASS: tier {tier} Betterleaks on {scope}')


def run_scan(root, target, *, personal_config=None, history=False):
    if personal_config is None:
        return _run_scan(root, target, history=history)
    if not history:
        with tempfile.TemporaryDirectory(prefix='personal-worktree-') as directory:
            clean = Path(directory)
            files = [p for p in target.rglob('*') if p.is_file() or p.is_symlink()]
            filenames = copy_scan_files(target, files, clean, personal=True)
            return _run_scan(root, clean, personal_config=personal_config, filenames=filenames)
    # Local mirror preserves all refs and commit IDs, without checkout/ignore files.
    # Disable non-file transports and ambient Git config; never copy target config.
    with tempfile.TemporaryDirectory(prefix='personal-history-') as directory:
        clean = Path(directory) / 'history.git'
        env = dict(environment(), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                   GIT_TERMINAL_PROMPT='0')
        args = ['git', '-c', 'protocol.allow=never', '-c', 'protocol.file.allow=always',
                'clone', '--mirror', '--no-local', '--no-hardlinks', '--', str(target.resolve()), str(clean)]
        try:
            result = subprocess.run(args, cwd=directory, env=env, capture_output=True)
        except OSError:
            raise ValueError('tier 2 NOT RUN: isolated local history copy unavailable') from None
        if result.returncode:
            raise ValueError('tier 2 NOT RUN: isolated local history copy failed (diagnostics withheld)')
        return _run_scan(root, clean, personal_config=personal_config, history=True)


def scan_files(root, files, *, personal_config=None):
    with tempfile.TemporaryDirectory(prefix="repository-scan-") as directory:
        target = Path(directory)
        filenames = copy_scan_files(root, files, target, personal=personal_config is not None)
        _run_scan(root, target, personal_config=personal_config, filenames=filenames)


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
