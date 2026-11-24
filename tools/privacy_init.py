"""User-run PRIV-001 helper. Agents never invoke this entry point on real data."""
import getpass
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

from privacy import ROOT, pattern_path, validate_external
from privacy_rules import CATEGORIES, add_value, parse_rules, render_rules


def read_private(path):
    """Nonblocking, no-follow read; all errors are reported without file contents."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ValueError('personal file must be regular, user-owned and owner-only')
        return stream.read()


def existing_rules(data):
    if data is None:
        return [], False
    text = data.decode('utf-8')
    try:
        return parse_rules(text), False
    except ValueError:
        # Never reinterpret a malformed rules/config document as legacy literals.
        if re.search(r'^\s*(?:\[|(?:rules|id|description|regex|filter|prefilter|title)\s*=)', text, re.M):
            raise ValueError('invalid personal rules; existing file left unchanged') from None
        rules = []
        for line in text.splitlines():
            if line.strip() and not line.startswith('#'):
                add_value(rules, 'other', line.strip())
        return rules, True


def local_candidates(root):
    """Called only by the user-run helper after the user requests local offers."""
    result = {key: [] for key in CATEGORIES}
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    for key, setting, label in (('fullname', 'user.name', 'Git user name'),
                                ('email', 'user.email', 'Git e-mail address')):
        try:
            found = subprocess.run(['git', 'config', '--get', setting], cwd=root,
                                   env=env, capture_output=True, text=True)
            value = found.stdout.strip() if found.returncode == 0 else ''
        except OSError:
            value = ''
        if value:
            result[key].append((label, value))
    for key, label, value in (('username', 'login name', getpass.getuser()),
                              ('home', 'home path', str(Path.home())),
                              ('host', 'host name', socket.gethostname())):
        if value:
            result[key].append((label, value))
    return result


def collect(rules, candidates, ask, secret):
    for category, label in CATEGORIES.items():
        print(label + ':')
        for source, value in candidates.get(category, []):
            # Name the source, never display its value; even manual input is hidden.
            if ask('Use local ' + source + '? [y/N] ').strip().lower() == 'y':
                add_value(rules, category, value)
        first = True
        while True:
            prompt = (label if first else 'Another ' + label.lower()) + '? (Enter to finish) '
            value = secret(prompt)
            if not value:
                break
            add_value(rules, category, value)
            first = False
    return rules


def save(path, root, original, rules):
    # Validate the complete output and destination before creating any directory.
    content = (ROOT / 'tools/privacy-patterns.txt').read_text() + render_rules(rules)
    parse_rules(content)
    path = validate_external(path, root)
    if read_private(path) != original:
        raise ValueError('personal file changed during the interview; left unchanged')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.personal-rules-', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        validate_external(path, root)
        if read_private(path) != original:
            raise ValueError('personal file changed during the interview; left unchanged')
        if original is None:
            os.link(temporary, path)  # Atomic refusal if another writer created it.
        else:
            os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    print('Saved personal rules by category:')
    for category, label in CATEGORIES.items():
        print(label + ': ' + str(sum(r['id'].startswith('personal-' + category + '-') for r in rules)))
    if not rules:
        print('WARNING: no rules; no personal identifiers can be detected.')


def hidden_input(prompt):
    # getpass otherwise falls back to echoing input when a terminal is absent.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        return getpass.getpass(prompt)


def interview(path, root, *, ask=input, secret=hidden_input, candidates=local_candidates):
    path = validate_external(path, root)
    original = read_private(path)
    rules, legacy = existing_rules(original)
    if legacy and ask('Convert the legacy literal file to rules? [y/N] ').strip().lower() != 'y':
        print('File left unchanged.')
        return
    offers = candidates(root) if ask('Offer locally available values without displaying them? [y/N] ').strip().lower() == 'y' else {}
    collect(rules, offers, ask, secret)
    print('Proposed total rule count: ' + str(len(rules)))
    if ask('Save these rules? [y/N] ').strip().lower() != 'y':
        print('File left unchanged.')
        return
    save(path, root, original, rules)


def main():
    if sys.argv[1:]:
        print('No value arguments accepted. Set PROJECT_PRIVACY_FILE, then run make privacy-init yourself.')
        return 1
    try:
        interview(pattern_path(), ROOT)
    except (OSError, ValueError, EOFError, KeyboardInterrupt, UnicodeError, getpass.GetPassWarning):
        print('Privacy initialization stopped; file operation or input refused (details withheld).')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
