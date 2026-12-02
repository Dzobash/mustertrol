"""User-run PRIV-001 helper. Agents never invoke this entry point on real data."""
import errno
import getpass
import os
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from privacy import BLANK_WARNING, ROOT, pattern_path, validate_external
from privacy_rules import CATEGORIES, add_value, literal_regex, parse_rules, render_rules


REFUSALS = {
    'permissions': 'Privacy initialization refused: personal file permissions must be owner-only.',
    'owner': 'Privacy initialization refused: personal file must belong to the current user.',
    'regular': 'Privacy initialization refused: personal file must be a regular file.',
    'repository': 'Privacy initialization refused: personal file must be outside every repository.',
    'symlink': 'Privacy initialization refused: personal file must not use symlinks.',
    'absolute': 'Privacy initialization refused: personal file path must be absolute.',
    'rules': 'Privacy initialization refused: invalid personal rules; existing file left unchanged.',
    'changed': 'Privacy initialization refused: personal file changed during the interview; left unchanged.',
    'terminal': 'Privacy initialization refused: input and output must both be real terminals.',
    'value': 'Privacy initialization refused: personal values must be valid single-line text.',
    'access': 'Privacy initialization refused: file access denied; check permissions.',
    'io': 'Privacy initialization refused: file operation failed (details withheld).',
}


class InitRefusal(ValueError):
    """Only allow fixed diagnostics, never paths, values or underlying exceptions."""
    def __init__(self, code):
        super().__init__(REFUSALS[code])


def validate_path(path, root):
    try:
        return validate_external(path, root)
    except ValueError as error:
        code = {
            'privacy pattern path must be absolute': 'absolute',
            'privacy pattern path must not use symlinks': 'symlink',
            'privacy pattern file must be outside every repository': 'repository',
        }.get(str(error), 'io')
        raise InitRefusal(code) from None


def enter_value(rules, category, value):
    try:
        return add_value(rules, category, value)
    except ValueError:
        raise InitRefusal('value') from None


def read_private(path):
    """Nonblocking, no-follow read; all errors are reported without file contents."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    except PermissionError:
        raise InitRefusal('access') from None
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise InitRefusal('symlink') from None
        raise
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise InitRefusal('regular')
        if info.st_uid != os.getuid():
            raise InitRefusal('owner')
        if info.st_mode & 0o077:
            raise InitRefusal('permissions')
        return stream.read()


def existing_rules(data):
    if data is None:
        return [], False
    try:
        text = data.decode('utf-8')
    except UnicodeError:
        raise InitRefusal('rules') from None
    try:
        return parse_rules(text), False
    except ValueError:
        # Never reinterpret a malformed rules/config document as legacy literals.
        if re.search(r'^\s*(?:\[|(?:rules|id|description|regex|filter|prefilter|title)\s*=)', text, re.M):
            raise InitRefusal('rules') from None
        rules = []
        for line in text.splitlines():
            if line.strip() and not line.startswith('#'):
                try:
                    add_value(rules, 'other', line.strip())
                except ValueError:
                    raise InitRefusal('rules') from None
        return rules, True


def local_candidates(root):
    """Called only by the user-run helper after the user requests local offers."""
    result = {key: [] for key in CATEGORIES}
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    for key, setting, label in (('fullname', 'user.name', 'Git user name'),
                                ('email', 'user.email', 'Git e-mail address')):
        try:
            found = subprocess.run(['git', 'config', '--get', setting], cwd=root,
                                   env=env, capture_output=True, encoding='utf-8')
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
            try:
                literal_regex(value)  # Refuse controls before displaying a local offer.
            except ValueError:
                raise InitRefusal('value') from None
            if ask('Use ' + source + ' ' + value + '? [y/N] ').strip().lower() == 'y':
                enter_value(rules, category, value)
        first = True
        while True:
            prompt = (label if first else 'Another ' + label.lower()) + '? (Enter to finish) '
            value = value_input(prompt)
            if not value:
                break
            enter_value(rules, category, value)
            first = False
    return rules


TEMPORARY_PREFIX = '.personal-rules-'


LEFTOVER_NAME = re.compile(re.escape(TEMPORARY_PREFIX) + r'[a-z0-9_]{8}')


def remove_leftovers(folder, keep=None):
    """Remove save leftovers in the rules folder only; report a count, never names.

    Only the exact name shape that mkstemp gives save() matches, and never the rules file.
    """
    try:
        directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return 0
    removed = 0
    try:
        with os.scandir(directory) as entries:
            names = [e.name for e in entries if e.name != keep and LEFTOVER_NAME.fullmatch(e.name)]
        for name in names:
            try:
                info = os.lstat(name, dir_fd=directory)
                if stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid():
                    os.unlink(name, dir_fd=directory)
                    removed += 1
            except OSError:
                continue
    except OSError:
        pass
    finally:
        os.close(directory)
    return removed


def sync_folder(folder):
    """Make the new directory entry durable; return False if that cannot be confirmed."""
    try:
        directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except OSError:
        return False
    return True


class DeferInterrupts:
    """Hold Ctrl-C while a save runs, so the user is never told a finished save was cancelled."""
    def __enter__(self):
        self.pending = False
        try:
            self.previous = signal.signal(signal.SIGINT, self.hold)
        except ValueError:  # Not the main thread: nothing to defer.
            self.previous = None
        return self

    def hold(self, signum, frame):
        self.pending = True

    def __exit__(self, *exc):
        if self.previous is not None:
            signal.signal(signal.SIGINT, self.previous)
        return False


def save(path, root, original, rules):
    with DeferInterrupts():
        write_rules(path, root, original, rules)


def write_rules(path, root, original, rules):
    # Validate the complete output and destination before creating any directory.
    try:
        content = (ROOT / 'tools/privacy-patterns.txt').read_text(encoding='utf-8') + render_rules(rules)
        parse_rules(content)
    except (ValueError, UnicodeError):
        raise InitRefusal('rules') from None
    path = validate_path(path, root)
    if read_private(path) != original:
        raise InitRefusal('changed')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=TEMPORARY_PREFIX, dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        validate_path(path, root)
        if read_private(path) != original:
            raise InitRefusal('changed')
        if original is None:
            os.link(temporary, path)  # Atomic refusal if another writer created it.
        else:
            os.replace(temporary, path)
    except FileExistsError:
        raise InitRefusal('changed') from None
    finally:
        temporary.unlink(missing_ok=True)
    durable = sync_folder(path.parent)
    print('Saved personal rules by category:')
    show_counts(rules)
    if not rules:
        print(BLANK_WARNING)
    if not durable:
        print('The file is saved, but the disk could not confirm it. Check it by running again.')


def show_counts(rules):
    for category, label in CATEGORIES.items():
        print(label + ': ' + str(sum(r['id'].startswith('personal-' + category + '-') for r in rules)))


def existing_choice(rules, ask):
    print('Existing personal rules by category:')
    show_counts(rules)
    while True:
        print('[k] Keep these and add more')
        print('[n] Start new (the existing rules are replaced when you save)')
        print('[q] Quit without changes')
        choice = ask('Choice [k/n/q]: ').strip().lower()
        if choice in ('k', 'n', 'q'):
            return choice


def existing_rule_count(count):
    return str(count) + ' existing rule' + ('' if count == 1 else 's')


def confirm_without_rules(ask, replaced=None):
    print('Going without means:')
    print('- Your name, e-mail address, user name, host names and similar values')
    print('  are NOT checked before commits and pushes.')
    print('- If one of them ends up in a file, nothing warns you. Once it is pushed')
    print('  to a public repository, it cannot be taken back.')
    print('- Still checked: passwords and tokens, and addresses of your own systems.')
    print('You can add values at any time with: make privacy-init')
    print()
    prompt = ('Save a blank file and go without? [y/N] ' if replaced is None else
              'Save a blank file, replace ' + existing_rule_count(replaced) + ' and go without? [y/N] ')
    return ask(prompt).strip().lower() == 'y'


def start_without_rules(path, root, original, ask):
    while True:
        print('No personal rules file yet.' if original is None else
              'Personal rules file exists, but has no values yet.')
        print('[a] Add personal values now')
        print('[b] Go without: save a blank file' if original is None else '[b] Keep it blank')
        print('[q] Quit' if original is None else '[q] Quit without changes')
        choice = ask('Choice [a/b/q]: ').strip().lower()
        if choice == 'a':
            return True
        if choice == 'q':
            print('File left unchanged.')
            return False
        if choice == 'b':
            if original is not None:
                print(BLANK_WARNING)
                print('File left unchanged.')
                return False
            if confirm_without_rules(ask):
                save(path, root, original, [])
                return False


def interview(path, root, *, ask=None, value_input=None, candidates=None):
    ask = input if ask is None else ask
    value_input = ask if value_input is None else value_input
    path = validate_path(path, root)
    removed = remove_leftovers(path.parent, path.name)
    if removed:
        print('Removed ' + str(removed) + ' leftover temporary file' + ('' if removed == 1 else 's') +
              ' from an earlier interrupted save.')
    original = read_private(path)
    rules, legacy = existing_rules(original)
    if legacy and ask('Convert the legacy literal file to rules? [y/N] ').strip().lower() != 'y':
        print('File left unchanged.')
        return
    replaced = None
    if rules:
        choice = existing_choice(rules, ask)
        if choice == 'q':
            print('File left unchanged.')
            return
        if choice == 'n':
            replaced = len(rules)
            rules = []
    elif not start_without_rules(path, root, original, ask):
        return
    offers = (local_candidates if candidates is None else candidates)(root) if ask(
        'Offer locally available values on screen? [y/N] ').strip().lower() == 'y' else {}
    collect(rules, offers, ask, value_input)
    print('Proposed total rule count: ' + str(len(rules)))
    save_prompt = ('Save these rules? [y/N] ' if replaced is None else
                   'Save these rules and replace ' + existing_rule_count(replaced) + '? [y/N] ')
    confirmed = confirm_without_rules(ask, replaced) if not rules else ask(save_prompt).strip().lower() == 'y'
    if not confirmed:
        print('File left unchanged.')
        return
    save(path, root, original, rules)


def main():
    if sys.argv[1:]:
        print('No value arguments accepted. Set PROJECT_PRIVACY_FILE, then run make privacy-init yourself.')
        return 1
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print(REFUSALS['terminal'])
        return 1
    try:
        path = pattern_path(ROOT)
    except ValueError as error:
        print(str(error))
        return 1
    try:
        print('This helper shows the values you type and the local values it offers.')
        print('Run it once in a private place, not during a screen share or recording,')
        print('and not where other people can see the screen.')
        input('Press Enter to continue, or Ctrl-C to cancel. ')
        interview(path, ROOT)
    except InitRefusal as error:
        print(str(error))
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Privacy initialization cancelled.')
        return 1
    except PermissionError:
        print(REFUSALS['access'])
        return 1
    except (OSError, ValueError, UnicodeError, KeyError):
        print(REFUSALS['io'])
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
