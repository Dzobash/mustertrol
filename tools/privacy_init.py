"""User-run PRIV-001 helper. Agents never invoke this entry point on real data."""
import getpass
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from privacy import ROOT, pattern_path, validate_external
from privacy_rules import CATEGORIES, add_value, literal_regex, parse_rules, render_rules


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


def collect(rules, candidates, ask, value_input):
    for category, label in CATEGORIES.items():
        print(label + ':')
        for source, value in candidates.get(category, []):
            # Normal terminal input is deliberate: the user must see the offer.
            literal_regex(value)  # Refuse control characters before displaying a local offer.
            if ask('Use ' + source + ' ' + value + '? [y/N] ').strip().lower() == 'y':
                add_value(rules, category, value)
        first = True
        while True:
            prompt = (label if first else 'Another ' + label.lower()) + '? (Enter to finish) '
            value = value_input(prompt)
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


def interview(path, root, *, ask=None, value_input=None, candidates=local_candidates):
    ask = input if ask is None else ask
    value_input = ask if value_input is None else value_input
    path = validate_external(path, root)
    original = read_private(path)
    rules, legacy = existing_rules(original)
    if legacy and ask('Convert the legacy literal file to rules? [y/N] ').strip().lower() != 'y':
        print('File left unchanged.')
        return
    offers = candidates(root) if ask('Offer locally available values on screen? [y/N] ').strip().lower() == 'y' else {}
    collect(rules, offers, ask, value_input)
    print('Proposed total rule count: ' + str(len(rules)))
    if ask('Save these rules? [y/N] ').strip().lower() != 'y':
        print('File left unchanged.')
        return
    save(path, root, original, rules)


def main():
    if sys.argv[1:]:
        print('No value arguments accepted. Set PROJECT_PRIVACY_FILE, then run make privacy-init yourself.')
        return 1
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print('Privacy initialization refused: input and output must both be real terminals.')
        return 1
    try:
        print('This helper shows the values you type and the local values it offers.')
        print('Run it once in a private place, not during a screen share or recording,')
        print('and not where other people can see the screen.')
        input('Press Enter to continue, or Ctrl-C to cancel. ')
        interview(pattern_path(), ROOT)
    except (OSError, ValueError, EOFError, KeyboardInterrupt, UnicodeError):
        print('Privacy initialization stopped; file operation or input refused (details withheld).')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
