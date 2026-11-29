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
from scanner import scan_files
from policy import validate

ROOT = Path(__file__).resolve().parents[1]


# These six starter rules remain mandatory in a project's tailored .gitignore.
REQUIRED_IGNORES = ('__pycache__/', '*.pyc', '.cache/', '.env', '.tmp/', '.tools/')


def _glob_tokens(pattern):
    """Split a Git filename glob into character matchers and star transitions."""
    import fnmatch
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
            tokens.append(re.compile(re.escape(pattern[i])))
        elif char == '*':
            tokens.append(None)
        elif char == '[':
            end = i + 1
            if end < len(pattern) and pattern[end] in '!^':
                end += 1
            if end < len(pattern) and pattern[end] == ']':
                end += 1
            while end < len(pattern):
                if pattern.startswith('[:', end):
                    close = pattern.find(':]', end + 2)
                    if close == -1:
                        break
                    end = close + 2
                elif pattern[end] == ']':
                    break
                else:
                    end += 1
            if end == len(pattern):
                end = -1
            if end == -1:
                tokens.append(re.compile(r'\['))
            else:
                character_class = pattern[i:end + 1]
                if character_class.startswith('[^'):
                    character_class = '[!' + character_class[2:]
                if '[:' in character_class:
                    for kind, value in classes.items():
                        character_class = character_class.replace('[:' + kind + ':]', value)
                    if '[:' in character_class:
                        raise ValueError('.gitignore: unsupported negation character class')
                    if character_class.startswith('[!'):
                        character_class = '[^' + character_class[2:]
                    tokens.append(re.compile(character_class))
                else:
                    tokens.append(re.compile(fnmatch.translate(character_class)))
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


def required_ignores():
    path = ROOT / '.gitignore'
    lines = path.read_text().splitlines() if path.is_file() else []
    errors = []
    for required in REQUIRED_IGNORES:
        positions = [i for i, line in enumerate(lines) if line == required]
        if not positions:
            errors.append('.gitignore: missing required line: ' + required)
            continue
        for line in lines[max(positions) + 1:]:
            if not line.startswith('!'):
                continue
            pattern = line[1:].rstrip()
            # A child cannot be re-included until its ignored parent is open.
            # Check negations of the protected names themselves at any depth.
            component = pattern.rstrip('/').rsplit('/', 1)[-1]
            tokens = _glob_tokens(component)
            matches = (_glob_matches(tokens, '.pyc', arbitrary_prefix=True)
                       if required == '*.pyc' else
                       _glob_matches(tokens, required.rstrip('/')))
            if matches:
                errors.append('.gitignore: later negation can re-include required line: ' + required)
                break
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
    scan_files(ROOT, files)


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
    required_ignores()
    structure(files)
    instruction_check(ROOT, files)
    scan(ROOT, pattern_path(), files, config)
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
