"""CORE-001: one fail-closed gate; no downloads and no formatting mutations."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from instructions import check as instruction_check
from commitlint import valid
from files import source_files
from privacy import pattern_path, scan
from strip_metadata import check as metadata_check
from policy import validate

ROOT = Path(__file__).resolve().parents[1]


# These six starter rules remain mandatory in a project's tailored .gitignore.
REQUIRED_IGNORES = ('__pycache__/', '*.pyc', '.cache/', '.env', '.tmp/', '.tools/')


def _glob_tokens(pattern):
    """Tokenize the final path component, keeping bracketed slashes intact."""
    classes = dict(alnum='A-Za-z0-9', alpha='A-Za-z', blank=r' \t',
                   cntrl=r'\x00-\x1f\x7f', digit='0-9', graph=r'\x21-\x7e',
                   lower='a-z', print=r'\x20-\x7e',
                   punct=r'\x21-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e',
                   space=r' \t\r\n\v\f', upper='A-Z', xdigit='A-Fa-f0-9')
    tokens = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == '\\' and i + 1 < len(pattern):
            i += 1
            if pattern[i] == '/':
                tokens = []
            else:
                tokens.append(re.compile(re.escape(pattern[i])))
        elif char == '*':
            tokens.append(None)
        elif char == '/':
            tokens = []
        elif char == '[':
            end = i + 1
            negate = end < len(pattern) and pattern[end] in '!^'
            if negate:
                end += 1
            parts = []
            if end < len(pattern) and pattern[end] == ']':
                parts.append(r'\]')
                end += 1
            while end < len(pattern) and pattern[end] != ']':
                close = pattern.find(']', end + 2)
                if pattern[end] == '\\' and end + 1 < len(pattern):
                    parts.append(re.escape(pattern[end + 1]))
                    end += 2
                elif pattern.startswith('[:', end) and close != -1 and pattern[close - 1] == ':':
                    kind = pattern[end + 2:close - 1]
                    if kind not in classes:
                        raise ValueError('unsupported character class')
                    parts.append(classes[kind])
                    end = close + 1
                else:
                    # Keep ranges, but escape literal hyphens so Python does
                    # not interpret '--' as future set-difference syntax.
                    is_range = (pattern[end] == '-' and parts and parts[-1] != '-'
                                and pattern[end + 1:end + 2] != ']')
                    parts.append('-' if is_range else re.escape(pattern[end]))
                    end += 1
            if end == len(pattern) or pattern[end] != ']':
                tokens.append(re.compile(r'\['))
            else:
                tokens.append(re.compile('[' + ('^' if negate else '') + ''.join(parts) + ']'))
                i = end
        elif char == '?':
            tokens.append(re.compile(r'[\s\S]'))
        else:
            tokens.append(re.compile(re.escape(char)))
        i += 1
    return tokens


def _glob_matches(tokens, suffix, arbitrary_prefix=False):
    """NFA matching, optionally allowing any filename prefix before suffix."""
    def closure(states):
        states = set(states)
        for i, token in enumerate(tokens):
            if i in states and token is None:
                states.add(i + 1)
        return states

    states = closure({0})
    if arbitrary_prefix:
        # Every nonempty character token can consume a prefix character.
        for i, token in enumerate(tokens):
            if i in states and (token is None or '(?!)' not in token.pattern):
                states.add(i + 1)
        states = closure(states)
    for char in suffix:
        states = closure({i if tokens[i] is None else i + 1 for i in states
                          if i < len(tokens) and
                          (tokens[i] is None or tokens[i].fullmatch(char))})
    return len(tokens) in states


def _ignore_lines(path):
    # Git splits on LF only, accepts a leading BOM and removes one terminal CR.
    data = path.read_bytes()
    if b'\0' in data:
        raise ValueError('NUL byte in ignore file')
    lines = data.decode('utf-8-sig').split('\n')
    for number, line in enumerate(lines, 1):
        line = line.removesuffix('\r')
        while line.endswith(' '):
            before = line[:-1]
            if (len(before) - len(before.rstrip('\\'))) % 2:
                break
            line = before
        yield number, line


def _ignore_files():
    """Read repository ignore files, pruning ignored parents and nested repos."""
    # A fresh Git directory has no local info/exclude or checkout config.
    # Keep the real worktree so Git evaluates its .gitignore files in place.
    with tempfile.TemporaryDirectory(prefix='ignore-probe-') as scratch:
        result = subprocess.run(['git', 'init', '--bare', '--template=', '-b', 'ignore-probe', scratch],
                                cwd=ROOT, capture_output=True)
        if result.returncode:
            raise ValueError('cannot initialize Git ignore probe')
        git = ['git', '-c', 'core.excludesFile=', '--git-dir=' + scratch,
               '--work-tree=' + str(ROOT)]
        directories = [ROOT]
        while directories:
            children = {}
            for directory in directories:
                path = directory / '.gitignore'
                if not path.is_symlink() and path.is_file():
                    yield path
                for child in directory.iterdir():
                    if child.name == '.git' or child.is_symlink() or not child.is_dir():
                        continue
                    marker = child / '.git'
                    if marker.exists():
                        nested = subprocess.run(git + ['rev-parse', '--resolve-git-dir', str(marker)],
                                                cwd=ROOT, capture_output=True)
                        if nested.returncode == 0:
                            continue
                    # './' prevents leading ':' from being a pathspec.
                    children['./' + child.relative_to(ROOT).as_posix()] = child
            if not children:
                break
            # No trailing slash: that can make Git apply a directory's own
            # rules (e.g. '*') to the probe, hiding its .gitignore file.
            result = subprocess.run(git + ['check-ignore', '--no-index', '-z', '--stdin'],
                                    cwd=ROOT, input=('\0'.join(children) + '\0').encode(),
                                    capture_output=True)
            if result.returncode not in (0, 1):
                raise ValueError('cannot determine ignored directories with Git')
            ignored = set(result.stdout.decode().split('\0'))
            directories = [path for name, path in children.items() if name not in ignored]


def required_ignores():
    root_ignore = ROOT / '.gitignore'
    errors = []
    root_lines = []
    negations = []
    for path in sorted(_ignore_files()):
        name = path.relative_to(ROOT).as_posix()
        if path == root_ignore:
            root_lines = None  # Do not call unreadable root rules "missing".
        try:
            lines = list(_ignore_lines(path))
        except UnicodeError:
            errors.append(f'{name}:1: invalid UTF-8 ignore file')
            continue
        except ValueError as error:
            errors.append(f'{name}: {error}')
            continue
        if path == root_ignore:
            root_lines = lines
        for number, line in lines:
            if not line.startswith('!'):
                continue
            # T2-5: conservatively check protected final path components even
            # when an ignored parent would prevent Git reopening the child.
            try:
                tokens = _glob_tokens(line[1:].rstrip('/'))
            except (ValueError, re.error):
                errors.append(f'{name}:{number}: invalid pattern in ignore negation')
                continue
            negations.append((path, name, number, tokens))
    for required in (REQUIRED_IGNORES if root_lines is not None else ()):
        positions = [number for number, line in root_lines
                     if line in (required, '**/' + required)]
        if not positions:
            errors.append('.gitignore: missing required line: ' + required)
            continue
        for path, name, number, tokens in negations:
            if path == root_ignore and number <= max(positions):
                continue
            matches = (_glob_matches(tokens, '.pyc', arbitrary_prefix=True)
                       if required == '*.pyc' else
                       _glob_matches(tokens, required.rstrip('/')))
            if matches:
                errors.append(f'{name}:{number}: negation can re-include required line: ' + required)
    if errors:
        raise ValueError('\n'.join(errors))
    print('PASS: required .gitignore lines and negations')


def structure(files):
    errors = []
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        if path.suffix == ".rej":
            errors.append(f"{name}: unresolved update rejection")
        try:
            content = path.read_text(encoding='utf-8')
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


def history():
    probe = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, capture_output=True)
    if probe.returncode:
        print("NOT RUN: commit history lint (unborn branch); commit-msg hook covers first commit")
        return
    subjects = subprocess.run(["git", "log", "--format=%s"], cwd=ROOT, check=True, capture_output=True, encoding='utf-8').stdout.splitlines()
    if not all(valid(s) for s in subjects):
        raise ValueError("commit history contains a non-Conventional subject")
    print("PASS: Conventional Commit history")


def is_template_source(root):
    """Only the template source keeps the fixed tree; a copy never receives it."""
    return (root / "template/manifest.json").is_file()


def main(*, pre_push=False, development=False):
    if development and not is_template_source(ROOT):
        raise ValueError("--development is only for the template source checkout; run make check")
    files = source_files(ROOT)
    config = json.loads((ROOT / "project.json").read_text(encoding='utf-8'))
    if not development:
        # A generated repository confirms kickoff answers; the template source
        # keeps maintenance configuration in project.json instead.
        validate(config)
    if config["maturity"] != 1:
        raise ValueError("NOT RUN: higher-level gates not implemented; refusing readiness claim")
    if config.get("visibility") not in {"public", "private"}:
        raise ValueError("visibility must be answered")
    required_ignores()
    structure(files)
    instruction_check(ROOT, files)
    # Metadata first: its fix line names the cause when a value such as
    # Inkscape's software note in a PNG would also trip tier 3.
    # Pre-push already checked the pushed blobs. Its gate still checks the worktree.
    metadata_check(ROOT, files, config, index=not pre_push)
    scan(ROOT, pattern_path(ROOT), files, config)
    history()
    subprocess.run([sys.executable, "tools/catalogue.py", "--check"], cwd=ROOT, check=True)
    if development:
        # The template source keeps its own content checks outside the shipped
        # tree: assembled samples and the regression suite, both root-only.
        subprocess.run([sys.executable, "tools/template_samples.py"], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                        "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, check=True)
    else:
        tailored = ROOT / "tools/project_checks.py"
        if not tailored.is_file():
            raise ValueError("language/content checks NOT RUN: tools/project_checks.py is missing")
        subprocess.run([sys.executable, str(tailored)], cwd=ROOT, check=True)
    print("PASS: make check at maturity 1; levels 2/3 inactive")


if __name__ == "__main__":
    try:
        args = sys.argv[1:]
        if (any(arg not in ("--pre-push", "--development") for arg in args)
                or len(set(args)) != len(args)):
            raise ValueError("usage: check.py [--pre-push] [--development]")
        main(pre_push="--pre-push" in args, development="--development" in args)
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
