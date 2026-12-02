"""Pinned upstream v1 scanner: explicit setup only; the check never downloads."""
import hashlib
from http.client import HTTPException
import io
import json
import os
import platform
import re
import secrets
import stat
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
PADDING_LINE = b" " * 511 + b"\n"
# h2non/filetype v1.1.3 (matchers/archive.go, Iso) reads buf[32769:32774] with
# len(buf) > 32773, and Betterleaks v1.10.1 skips a whole input whose type is
# application/x-iso9660-image: the only application matcher reaching past a
# 512-byte padding line. A padding line one space longer still removes exactly
# one line number, and moves a signature on the window one byte further on.
ISO_SIGNATURE = b"CD001"
ISO_WINDOW = 32769
ISO_PADDING_LINE = b" " * 512 + b"\n"
ISO_PROBE = ISO_WINDOW + len(ISO_SIGNATURE) - len(PADDING_LINE)
# Betterleaks v1.10.1 also skips a directory-scan input by NAME: the default
# configuration's path prefilter (config/betterleaks.toml) matches binary,
# media, document and archive type extensions at the end of any walked path,
# including a directory pruned with its subtree, and the archive route
# (sources/file.go with mholt/archives) identifies archives by the base name
# alone. A Git-text file is copied under neutral names for such components;
# other name rules (lock files, vendored or generated paths) keep upstream's
# skips, and Git-binary inputs keep today's handling entirely.
TYPE_NAME_SUFFIXES = ('bmp', 'gif', 'jpg', 'jpeg', 'png', 'svg', 'tif', 'tiff',
                      'eot', 'otf', 'ttf', 'woff', 'woff2', 'doc', 'docx', 'xls',
                      'xlsx', 'pdf', 'bin', 'socket', 'vsidx', 'v2', 'suo',
                      'wsuo', 'dll', 'pdb', 'exe', 'gltf', 'gem')
ARCHIVE_NAME_SUFFIXES = ('zip', 'gz', 'tgz', 'bz2', 'xz', 'zst', 'lz4', 'lz',
                         'rar', '7z', 'br', 'sz', 's2', 'zz', 'mz')
NEUTRAL_PREFIX = 'scan-input-'
CANARY_PREFIX = 'scan-canary-'


class SetupRefusal(ValueError):
    """A fixed, public diagnostic; never include paths, URLs or exception text."""


def pin(root=ROOT):
    try:
        data = json.loads((root / "tools/scanner-pin.json").read_text(encoding='utf-8'))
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
    # Do not inherit custom configs, Git overrides or live validation.
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("BETTERLEAKS_", "GITLEAKS_", "GIT_"))}
    clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1")
    return clean


def executable(root=ROOT, tier=1):
    expected = pin(root)["version"]
    local = local_path(root)
    tool = str(local) if local.exists() else shutil.which("betterleaks") or shutil.which("betterleaks-v1")
    if not tool:
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks unavailable; choose scanner setup in the kickoff guide")
    try:
        result = subprocess.run([tool, "--version"], capture_output=True, encoding='utf-8', env=environment(), check=True)
    except (OSError, subprocess.CalledProcessError):
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks version could not be verified") from None
    if result.stdout.strip() != "betterleaks version " + expected:
        raise ValueError(f"tier {tier} NOT RUN: Betterleaks version differs from tools/scanner-pin.json")
    return tool


def object_id(value):
    return isinstance(value, str) and re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', value) is not None


def history_log_options(revisions=None):
    revisions = ('--all',) if revisions is None else revisions
    if not isinstance(revisions, (tuple, list)) or not revisions:
        raise ValueError('history scan NOT RUN: invalid revision scope')
    for index, revision in enumerate(revisions):
        if revision == '--all' and index == 0:
            continue
        if not object_id(revision) and not (isinstance(revision, str) and revision.startswith('^')
                                            and object_id(revision[1:])):
            raise ValueError('history scan NOT RUN: invalid revision scope')
    if not any(object_id(revision) for revision in revisions) and tuple(revisions) != ('--all',):
        raise ValueError('history scan NOT RUN: missing positive revision')
    return ' '.join([*revisions, '--full-history', '--diff-merges=first-parent', '--'])


def command(tool, target, *, personal_config=None, history=False, revisions=None, ignore_path=None):
    # ADR 0034: default Git isolation is mandatory; never trust target-local config.
    args = [tool, "git" if history else "dir", str(target), "--redact=100", "--no-banner", "--log-level", "error",
            "--report-format", "json", "--report-path", "-"]
    if history:
        args += ["--log-opts=" + history_log_options(revisions)]
    if personal_config is not None:
        args += ["--config", str(personal_config), "--ignore-gitleaks-allow"]
    if ignore_path is not None:
        args += ["--gitleaks-ignore-path", str(ignore_path)]
    return args


def findings(result, target, tier, *, history=False, messages=None, padded=None, renamed=None):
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
            # Neutral scan-copy names map back to real repository paths.
            rel = renamed.get(path.as_posix(), path.as_posix()) if renamed is not None else path.as_posix()
            commit = item.get('Commit') if history else None
            if history and (not object_id(commit)):
                raise ValueError
            if padded is not None and rel in padded:
                if line == 1:
                    raise ValueError
                line -= 1
            message = None
            if messages is not None:
                message = messages[rel]
                if line > message[2]:
                    raise ValueError
            safe.append((rule, rel, line, commit, message))
    except (ValueError, TypeError, KeyError):
        status = 'NOT RUN' if history or messages is not None else 'FAIL'
        raise ValueError(f'tier {tier} {status}: scanner execution or report error (diagnostics withheld)') from None
    for rule, name, line, commit, message in safe:
        if message is not None:
            kind, oid, _lines = message
            print(f'FAIL tier {tier}: {rule} {kind} message {oid[:12]}:{line}')
            continue
        suffix = ' commit ' + commit[:12] if history else ''
        print(f'FAIL tier {tier}: {rule} {json.dumps(name, ensure_ascii=True)}:{line}' + suffix)
    if safe:
        raise ValueError(f'tier {tier} FAIL: scanner reported {len(safe)} finding(s)')


IGNORE_FILES = ('.betterleaksignore', '.gitleaksignore')


def check_personal_ignores(directory):
    # v1.10.1 AddGitleaksIgnore trims whole lines and splits on ':'. Its ignore()
    # compares both global and commit fingerprints, including the exact rule ID.
    # Inspect both names, even when upstream would prefer the first. For unusual
    # field counts/spacing, reject any personal-rule token rather than infer safety.
    for name in IGNORE_FILES:
        try:
            fd = os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        except OSError:
            raise ValueError(f'tier 2 NOT RUN: ignore file unavailable or not regular ({name})') from None
        try:
            regular = stat.S_ISREG(os.fstat(fd).st_mode)
        except OSError:
            os.close(fd)
            raise ValueError(f'tier 2 NOT RUN: ignore file unavailable or not regular ({name})') from None
        if not regular:
            os.close(fd)
            raise ValueError(f'tier 2 NOT RUN: ignore file unavailable or not regular ({name})')
        with os.fdopen(fd, 'rb') as stream:
            try:
                for number, raw in enumerate(stream, 1):
                    line = raw.decode('utf-8').strip()
                    if not line or line.startswith('#'):
                        continue
                    parts = line.split(':')
                    # In normal global/commit forms only the penultimate field is
                    # the rule; a file may legitimately have a personal-looking name.
                    fields = parts[-2:-1] if len(parts) in (3, 4) else parts
                    if any(re.fullmatch(r'personal-[a-z][a-z0-9_-]*-[0-9]+', part.strip())
                           for part in fields):
                        raise ValueError('tier 2 FAIL: personal findings cannot be dismissed with an ignore file '
                                         f'({name}:{number})')
            except UnicodeError:
                raise ValueError(f'tier 2 NOT RUN: ignore file cannot be parsed safely ({name}:{number})') from None
            except OSError:
                raise ValueError(f'tier 2 NOT RUN: ignore file unavailable or not regular ({name})') from None


def _name_component_skipped(name, *, base):
    # True when this path component's name makes Betterleaks v1.10.1 skip the
    # file: a type-name extension on any component (the default configuration's
    # prefilter), plus the archive-name route on the file's base name only.
    lowered = name.lower()
    suffixes = TYPE_NAME_SUFFIXES + ARCHIVE_NAME_SUFFIXES if base else TYPE_NAME_SUFFIXES
    if any(lowered.endswith('.' + suffix) for suffix in suffixes):
        return True
    return base and 'tar' in lowered.split('.')[1:]


def _neutral_name(parent_parts, taken):
    # Fresh dotless names: unguessable, carrying no part of the real name, and
    # never colliding with a real scanned path or an earlier neutral name.
    while True:
        name = NEUTRAL_PREFIX + secrets.token_hex(12)
        if '/'.join([*parent_parts, name]) not in taken:
            taken.add('/'.join([*parent_parts, name]))
            return name


def _scan_copy_rel(rel, taken):
    parts = rel.split('/')
    scan_parts = []
    for index, part in enumerate(parts):
        if _name_component_skipped(part, base=index == len(parts) - 1):
            scan_parts.append(_neutral_name(scan_parts, taken))
        else:
            scan_parts.append(part)
    return '/'.join(scan_parts)


def padding_line(head):
    """Choose one padding line without exposing the fixed-offset ISO signature."""
    start = ISO_WINDOW - len(PADDING_LINE)
    return ISO_PADDING_LINE if head[start:start + len(ISO_SIGNATURE)] == ISO_SIGNATURE else PADDING_LINE


def copy_scan_files(source, files, destination):
    padded = set()
    renamed = {}
    taken = {path.relative_to(source).as_posix() for path in files}
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError('scanner input must be a regular file without symlinks')
        rel = path.relative_to(source)
        with path.open('rb') as src:
            head = src.read(ISO_PROBE)
            text = 0 not in head[:8000]
            # Only Git-text inputs can refute the type their name claims; a
            # Git-binary input keeps its real path, bytes and upstream handling.
            scan_rel = _scan_copy_rel(rel.as_posix(), taken) if text else rel.as_posix()
            dest = destination / scan_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('wb') as out:
                if text:
                    padded.add(rel.as_posix())
                    out.write(padding_line(head))
                out.write(head)
                shutil.copyfileobj(src, out)
        if scan_rel != rel.as_posix():
            renamed[scan_rel] = rel.as_posix()
    return padded, renamed


def _read_worktree_ignore(root):
    # Upstream findIgnoreFile (cmd/root.go) loads the first existing non-directory
    # among .betterleaksignore and .gitleaksignore. Fail closed on symlinks,
    # non-regular files (such as FIFOs) or read errors.
    for name in IGNORE_FILES:
        try:
            fd = os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        except OSError:
            raise ValueError(f'tier 1 NOT RUN: ignore file unavailable or not regular ({name})') from None
        try:
            mode = os.fstat(fd).st_mode
        except OSError:
            os.close(fd)
            raise ValueError(f'tier 1 NOT RUN: ignore file unavailable or not regular ({name})') from None
        if stat.S_ISDIR(mode):
            os.close(fd)
            continue
        if not stat.S_ISREG(mode):
            os.close(fd)
            raise ValueError(f'tier 1 NOT RUN: ignore file unavailable or not regular ({name})')
        with os.fdopen(fd, 'rb') as stream:
            try:
                return stream.read().decode('utf-8', errors='surrogateescape')
            except OSError:
                raise ValueError(f'tier 1 NOT RUN: ignore file unavailable or not regular ({name})') from None
    return None


def translated_ignore_lines(root, target, padded, scanned, *, renamed=None):
    text = _read_worktree_ignore(Path(root))
    if text is None:
        return None
    target = Path(target)
    scan_by_real = {real: scan for scan, real in (renamed or {}).items()}
    lines = []
    for raw in text.split('\n'):
        stripped = raw.rstrip('\r').strip()
        if not stripped or stripped.startswith('#'):
            continue
        parts = stripped.split(':')
        if len(parts) != 3:
            continue
        file_part, rule, line_part = parts
        if (not re.fullmatch(r'[A-Za-z0-9_.-]+', rule)
                or re.fullmatch(r'personal-[a-z][a-z0-9_-]*-[0-9]+', rule)
                or not re.fullmatch(r'[1-9][0-9]*', line_part)):
            continue
        normalized = file_part.replace('\\', '/')
        if normalized not in scanned:
            continue
        shifted = int(line_part) + (1 if normalized in padded else 0)
        # Entries name real paths; the fingerprint names the scan copy, whose
        # path may be a neutral name for a type-named component.
        lines.append(f'{(target / scan_by_real.get(normalized, normalized)).as_posix()}:{rule}:{shifted}')
    return lines


def _write_scan_canary(target):
    # One unpadded file at the scan-copy root. It is not one of the copied
    # inputs, so it stays out of padded, renamed and the ignore translation.
    while True:
        name = CANARY_PREFIX + secrets.token_hex(12) + '.txt'
        path = target / name
        if not path.exists():
            break
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        stream.write('ghp_' + secrets.token_hex(18) + '\n')
    return name


def _finding_is_canary(item, target, canary):
    if not isinstance(item, dict):
        return False
    name = item.get('File')
    if not isinstance(name, str):
        return False
    path = Path(name)
    if path.is_absolute():
        try:
            path = path.relative_to(target)
        except ValueError:
            return False
    return path.as_posix() == canary


def _without_canary(result, target, canary):
    # Leave a report findings() must reject, so the scanner error stays a
    # scanner error instead of the unread-copy stop.
    code = result.returncode
    stderr = result.stderr or b''
    if code not in (0, 1) or stderr.strip():
        return result
    try:
        report = json.loads(result.stdout)
    except (ValueError, TypeError):
        return result
    if not isinstance(report, list) or (code == 0 and report):
        return result
    hits = [item for item in report
            if _finding_is_canary(item, target, canary) and item.get('RuleID') == 'github-pat']
    if len(hits) != 1:
        raise ValueError('tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)')
    kept = [item for item in report if not _finding_is_canary(item, target, canary)]
    if code == 1 and not kept:
        code = 0
    stdout = json.dumps(kept)
    if isinstance(result.stdout, bytes):
        stdout = stdout.encode()
    return subprocess.CompletedProcess(result.args, code, stdout, result.stderr)


def run_scan(root, target, *, personal_config=None, history=False, revisions=None, padded=None,
             ignore_path=None, renamed=None, canary=None):
    tier = 2 if personal_config is not None else 1
    if personal_config is not None:
        if ignore_path is not None:
            raise ValueError('tier 2 FAIL: personal scans cannot load repository ignore files')
        check_personal_ignores(target)
    tool = executable(root, tier=tier)
    with tempfile.TemporaryDirectory(prefix="scanner-config-") as scratch:
        config = None
        if personal_config is not None:
            config = Path(scratch) / 'personal.toml'
            fd = os.open(config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                stream.write(personal_config)
            check_personal_ignores(Path(scratch))  # Default ignore-path is the process cwd.
        try:
            result = subprocess.run(command(tool, target, personal_config=config, history=history,
                                            revisions=revisions, ignore_path=ignore_path),
                                    cwd=scratch, env=environment(), capture_output=True)
        except OSError:
            raise ValueError(f'tier {tier} NOT RUN: scanner could not execute') from None
        if canary is not None:
            result = _without_canary(result, Path(target), canary)
        findings(result, target, tier, history=history, padded=padded, renamed=renamed)
    scope = 'Git history (' + history_log_options(revisions) + ')' if history else 'distributable worktree files'
    print(f'PASS: tier {tier} Betterleaks on {scope}')


def scan_files(root, files, *, personal_config=None):
    if personal_config is not None:
        check_personal_ignores(root)
    with tempfile.TemporaryDirectory(prefix="repository-scan-") as directory:
        target = Path(directory)
        padded, renamed = copy_scan_files(root, files, target)
        if personal_config is not None:
            run_scan(root, target, personal_config=personal_config, padded=padded, renamed=renamed)
            return
        canary = _write_scan_canary(target)
        scanned = {path.relative_to(root).as_posix() for path in files}
        lines = translated_ignore_lines(root, target, padded, scanned, renamed=renamed)
        if not lines:
            run_scan(root, target, padded=padded, renamed=renamed, canary=canary)
            return
        with tempfile.TemporaryDirectory(prefix="scanner-ignore-") as ignore_dir:
            generated = Path(ignore_dir) / 'worktree.ignore'
            fd = os.open(generated, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8', errors='surrogateescape') as stream:
                stream.write('\n'.join(lines) + '\n')
            run_scan(root, target, padded=padded, ignore_path=generated, renamed=renamed, canary=canary)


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
