"""Check photo/document metadata; the user approves any on-disk cleanup."""
import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import metadata_documents
import metadata_images
from history_messages import GitObjects
from policy import metadata_paths
from privacy import shown
from scanner import environment, object_id

MODULES = (metadata_images, metadata_documents)


class PDFCleanup(ValueError):
    """PDFs need an export from the user's document program."""


def regular_path(root, value):
    path = Path(value)
    path = path if path.is_absolute() else root / path
    try:
        relative = path.relative_to(root)
    except ValueError:
        raise ValueError('file must be inside the repository') from None
    if '..' in relative.parts or not relative.parts:
        raise ValueError('file must be inside the repository')
    current = root
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise ValueError('symlinks are refused')
    try:
        mode = path.stat().st_mode
    except OSError:
        raise ValueError('file must exist and be regular') from None
    if not stat.S_ISREG(mode):
        raise ValueError('file must be regular')
    return path


def modules_for(name, data):
    # A real document named .png must not also claim to be a broken image.
    actual = [module for module in MODULES if module.handles('', data)]
    return actual or [module for module in MODULES if module.handles(name, data)]


def findings(name, data):
    return [row for module in modules_for(name, data)
            for row in module.findings(name, data)]


def clean_bytes(name, data):
    modules = modules_for(name, data)
    if not modules:
        raise ValueError('file type is not supported')
    cleaned = data
    for module in modules:
        cleaned = module.strip(name, cleaned)
    for module in modules:
        # Document comments and tracked changes are content, left for the user.
        allowed = {'comment', 'tracked-change'} if module is metadata_documents else set()
        if any(level == 'fail' and kind not in allowed
               for level, kind, _ in module.findings(name, cleaned)):
            raise ValueError('metadata cleanup did not pass re-check')
        if module.strip(name, cleaned) != cleaned:
            raise ValueError('metadata cleanup did not stabilize')
    return cleaned


def exemptions(root, config):
    names, adr = metadata_paths(config)
    if names:
        record = regular_path(root, adr).read_text(encoding='utf-8')
        if not re.search(r'^Status: Accepted(?:\s|$)', record, re.M):
            raise ValueError('metadata exemption requires an accepted ADR')
        if any('`' + name + '`' not in record for name in names):
            raise ValueError('metadata file must be named exactly in the ADR')
    for name in names:
        print(f'WARN metadata: {name}: exempt ({adr})')
    return names


def git(root, *args, index=False):
    env = environment()
    # Git supplies a temporary index for e.g. commit --only. Check that index.
    if index and 'GIT_INDEX_FILE' in os.environ:
        env['GIT_INDEX_FILE'] = os.environ['GIT_INDEX_FILE']
    result = subprocess.run(['git', *args], cwd=root, env=env, capture_output=True)
    if result.returncode:
        raise ValueError('metadata NOT RUN: Git inventory unavailable')
    return result.stdout


def index_entries(root):
    for entry in git(root, 'ls-files', '--stage', '-z', index=True).split(b'\0'):
        if not entry:
            continue
        header, name = entry.split(b'\t', 1)
        mode, oid, stage = header.decode('ascii').split()
        if stage != '0' or mode == '120000':
            raise ValueError('metadata NOT RUN: unmerged or symlink index entry')
        if mode in {'100644', '100755'}:
            yield name.decode('utf-8'), oid


def remote_urls(root, name, *push):
    """Effective fetch (or push) URLs as exact bytes, after URL rewriting; [] if unknown.

    Git ends each URL with LF; any other byte, a carriage return included,
    stays part of the URL so distinct URLs never compare equal.
    """
    result = subprocess.run(['git', 'remote', 'get-url', '--all', *push, '--', name], cwd=root,
                            env=environment(), capture_output=True)
    if result.returncode or not result.stdout.endswith(b'\n'):
        return []
    return result.stdout[:-1].split(b'\n')


# https, http, ssh, git and file URLs, scp-like user@host:path (no "::"), or
# an absolute local path. Remote helpers (transport::address) never qualify.
PLAIN_TRANSPORT = re.compile(r'(?:(?:https?|ssh|git|file)://|[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:(?!:)|/)(?!.*::)')


def target_tracking(root, target):
    """`--remotes=<name>` when the push target's tracking refs can be trusted.

    target is Git's (remote name, push URL) pair. Tracking refs are filled by
    fetching from the remote's URL, so they only show what the push target
    has when that one URL is also the one pushed to (no separate pushurl).
    Another remote, such as a private backup, proves nothing about a public
    target. Names with `/` or glob characters, and a name another remote
    nests under (its refs would share the namespace), are not trusted.
    Only plain transports qualify: a remote helper such as ext:: can send
    the query and the push to different repositories through one URL.
    Anything else gives None: every pushed commit is checked.
    """
    name, url = (tuple(target) + (None, None))[:2] if target else (None, None)
    if not name or not url or name.startswith('-') or any(c in name for c in '*?[\\/'):
        return None
    if not PLAIN_TRANSPORT.match(url):
        return None
    names = git(root, 'remote').decode('utf-8', errors='replace').split()
    if name not in names or any(other.startswith(name + '/') for other in names):
        return None
    raw = os.fsencode(url)
    if remote_urls(root, name) != [raw] or remote_urls(root, name, '--push') != [raw]:
        return None
    return '--remotes=' + name


LS_REMOTE_TIMEOUT = 30
MAX_ADVERTISEMENT = 4 * 1024 * 1024  # bytes; a larger answer checks every commit
MAX_TIPS = 2000  # passed as arguments; more would risk E2BIG


def quiet_environment():
    """Git environment for the target query: no prompt of any kind, no lazy fetch."""
    env = environment()
    env.update(GIT_TERMINAL_PROMPT='0', GIT_ASKPASS='false', SSH_ASKPASS='false',
               SSH_ASKPASS_REQUIRE='never', GIT_SSH_COMMAND='ssh -o BatchMode=yes',
               GIT_NO_LAZY_FETCH='1')
    return env


QUIET_CONFIG = ('-c', 'credential.helper=', '-c', 'core.askPass=false')


def bounded(command, root, *, data=None):
    """Run command in its own process group; kill the whole group on timeout.

    Returns stdout bytes, or None on failure, timeout or an oversized answer.
    """
    try:
        process = subprocess.Popen(command, cwd=root, env=quiet_environment(), start_new_session=True,
                                   stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    try:
        out, _ = process.communicate(data, timeout=LS_REMOTE_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, 9)
        except OSError:
            pass
        # A child that left the group may keep the pipe open: do not wait for it.
        for stream in (process.stdin, process.stdout):
            if stream:
                try:
                    stream.close()
                except OSError:
                    pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        return None
    if process.returncode or len(out) > MAX_ADVERTISEMENT:
        return None
    return out


def routed_elsewhere(root):
    """True when Git traffic is routed in a way the isolated query would not follow.

    That covers a proxy, an own SSH command, configuration passed through the
    environment, and per-remote transport settings (proxy, uploadpack,
    receivepack, vcs) that could send the query to another repository. Such
    pushes get a full check instead of a query.
    """
    if any(os.environ.get(key) for key in ('GIT_PROXY_COMMAND', 'GIT_SSH_COMMAND', 'GIT_SSH',
                                           'GIT_CONFIG_PARAMETERS', 'GIT_CONFIG', 'GIT_NAMESPACE')):
        return True
    if os.environ.get('GIT_CONFIG_COUNT', '0').strip() not in ('', '0'):
        return True
    pattern = (r'^(http\..*proxy|core\.gitproxy|core\.sshcommand|'
               r'remote\..*\.(proxy|uploadpack|receivepack|vcs))$')
    # Read both the user's view and the query's isolated view, so neither an
    # inherited setting nor the isolation itself can hide a rerouting key.
    for env in (None, quiet_environment()):
        try:
            result = subprocess.run(['git', 'config', '--get-regexp', pattern], cwd=root, env=env,
                                    capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return True
        if result.returncode != 1:  # 1: none set; anything else counts as set or unknown
            return True
    return False


def advertised_tips(root, name):
    """Object IDs the push target advertises and this repository has, or (None, reason).

    Queries the remote by name, after target_tracking showed that its fetch
    and push URLs are both exactly Git's push URL, so URL rewriting is not
    applied a second time to an already rewritten URL. Never prompts and
    never fetches; any failure means the caller trusts nothing.
    """
    if routed_elsewhere(root):
        return None, 'Git traffic here is routed by settings the query would not follow'
    out = bounded(['git', *QUIET_CONFIG, 'ls-remote', '--', name], root)
    if out is None:
        return None, 'the push target could not be asked'
    advertised = []
    for line in out.split(b'\n'):
        if not line:
            continue
        oid, tab, _ref = line.partition(b'\t')
        oid = oid.decode('ascii', errors='replace')
        if not tab or not object_id(oid):
            return None, 'the push target gave unexpected output'
        advertised.append(oid)
    advertised = list(dict.fromkeys(advertised))
    if not advertised:
        return [], None
    if len(advertised) > MAX_TIPS:
        return None, 'the push target advertises too many refs'
    # One batch query keeps only objects present here (commits or tags).
    out = bounded(['git', *QUIET_CONFIG, 'cat-file', '--batch-check=%(objectname) %(objecttype)'],
                  root, data=('\n'.join(advertised) + '\n').encode('ascii'))
    if out is None:
        return None, 'local objects could not be checked'
    present = []
    for line in out.decode('ascii', errors='replace').splitlines():
        fields = line.split()
        if len(fields) == 2 and object_id(fields[0]) and fields[1] in ('commit', 'tag'):
            present.append(fields[0])
    return present, None


def pushed_scopes(root, updates, target=None):
    """Revision scopes for commits the push target does not have yet.

    A new ref has no old ID to diff against. Local tracking refs only decide
    whether asking the target is worthwhile: when they would exempt commits,
    `git ls-remote` asks the push target what it really has, and only commits
    reachable from tips it advertises are skipped. Otherwise, or on any
    failure, every pushed commit is checked.
    """
    from history_scan import commit_exists
    updates = list(dict.fromkeys(updates))
    count = lambda *scope: int(git(root, 'rev-list', '--count', *scope, '--'))
    tips = None  # Asked once per push, and only when it can matter.
    scopes = []
    for local, remote in updates:
        if set(remote) == {'0'}:
            trusted = target_tracking(root, target)
            if trusted and tips is None and count(local) - count(local, '--not', trusted):
                tips, reason = advertised_tips(root, trusted[len('--remotes='):])
                if tips is None:
                    tips = []
                    print(f'WARN: {reason}; checking every pushed commit')
            if trusted and tips:
                scopes.append((local, '--not', *tips))
                skipped = count(local) - count(local, '--not', *tips)
                if skipped:
                    print(f'WARN: {skipped} pushed commit(s) not re-checked: the push target '
                          'already has them')
            else:
                scopes.append((local,))
        elif commit_exists(root, remote):
            scopes.append((local, '^' + remote))
        else:
            scopes.append((local,))
    return scopes


def pushed_entries(root, updates, target=None):
    """Yield (name, blob ID, commit ID) for blobs the pushed commits add or change.

    Oldest commits come first, so a repeated blob names the commit that added it.
    """
    from history_scan import push_scopes
    push_scopes(root, updates)  # Validates every pushed object ID first.
    for scope in pushed_scopes(root, updates, target):
        output = git(root, 'log', '--format=%H', '--reverse', '--raw', '-z', '--no-abbrev',
                     '--no-renames', '--no-ext-diff', '--no-textconv', '--root',
                     '--full-history', '--diff-merges=first-parent', *scope, '--')
        if output and not output.endswith(b'\0'):
            raise ValueError('metadata NOT RUN: unexpected Git log output')
        fields = iter(output.split(b'\0'))
        commit = None
        for header in fields:
            header = header.strip()
            if not header:
                continue
            if not header.startswith(b':'):
                if not object_id(header.decode('ascii', errors='replace')):
                    raise ValueError('metadata NOT RUN: unexpected Git log output')
                commit = header.decode('ascii')
                continue
            oldmode, mode, old, oid, status = header[1:].split()
            # Undecodable names stay checkable; output escapes them.
            name = next(fields, None)
            if not name or commit is None:
                raise ValueError('metadata NOT RUN: unexpected Git log output')
            name = name.decode('utf-8', 'surrogateescape')
            if status != b'D' and mode in {b'100644', b'100755', b'120000'}:
                yield name, oid.decode('ascii'), commit


def blobs(root, entries, source):
    # A persistent reader avoids one Git process per file. Repeated versions
    # (including overlapping push ranges) are read only once per path.
    # Entries are (name, oid) or (name, oid, commit). Every commit that adds
    # the same version is passed on, oldest first, so a rewrite misses none.
    commits = {}
    for name, oid, *commit in entries:
        found = commits.setdefault((name, oid), [])
        if commit and commit[0] not in found:
            found.append(commit[0])
    with GitObjects(root) as objects:
        for (name, oid), commit in commits.items():
            if not object_id(oid):
                raise ValueError('metadata NOT RUN: invalid blob ID')
            kind, size = objects.header(b'contents', oid)
            if kind != 'blob':
                raise ValueError('metadata NOT RUN: expected a blob')
            data = objects.process.stdout.read(size)
            if len(data) != size or objects.process.stdout.read(1) != b'\n':
                raise ValueError('metadata NOT RUN: incomplete blob')
            yield (name, data, source, *commit)


TEXT_SUFFIXES = {'.md', '.markdown', '.txt', '.text'}
def rewrite_line(name, *commits):
    """Remedy for a finding in pushed commits: only a rewrite removes it."""
    more = len(commits) - 10
    listed = ', '.join(c[:12] for c in commits[:10]) + (
        f' and {more} more (`git log --raw --no-abbrev` on the pushed range lists them)' if more > 0 else '')
    where = f'commit {listed}' if commits else 'a pushed commit'
    return (f'Fix: {shlex.quote(shown(name))} gets this version in {where}, which this push '
            'sends. A later cleanup commit does not help: the old version is still '
            'pushed. Rewrite every commit that adds this version before pushing and clean the file '
            'there (for example with `git rebase -i`); rewriting a reviewed commit needs the owner\'s '
            'OK and a new review')


def worktree_dirty(root, name):
    try:
        data = regular_path(root, name).read_bytes()
    except (OSError, ValueError):
        return False
    return any(level == 'fail' for level, _, _ in findings(name, data))


def fix_line(name, data, rows):
    """One remedy per file. Markdown and text never get a strip line."""
    suffix = Path(name).suffix.lower()
    kinds = {kind for _, kind, _ in rows}
    where = [place for _, _, place in rows]
    if suffix == '.pdf' or data.startswith(b'%PDF-'):
        return 'Fix: export a clean copy from your PDF program'
    if kinds & {'unsupported', 'unreadable'}:
        return 'Fix: convert or re-save a supported clean copy in your program'
    if suffix in TEXT_SUFFIXES:
        return 'Fix: remove the metadata in your editor'
    if any(place.startswith('GIF') for place in where):
        return 'Fix: remove the comment in your editor'
    if any(place.startswith('SVG') for place in where):
        return 'Fix: export as plain SVG'
    if data.startswith(b'PK\x03\x04') and 'embedded-file' in kinds:
        return 'Fix: re-save without embedded packages, or use an accepted file exemption'
    if shown(name) != name:
        return 'Fix: rename the file to plain characters, then run make strip-metadata FILE=<new name>'
    return f'Fix: make strip-metadata FILE={shlex.quote(name)}'


def report(entries, names, root=None):
    failed = False
    seen = set()
    for name, data, source, *commit in entries:
        if name in names:
            continue
        key = name, hashlib.sha256(data).digest()
        if key in seen:
            continue
        seen.add(key)
        rows = findings(name, data)
        if not rows:
            continue
        for level, kind, where in rows:
            print(f'{level.upper()} metadata: {shown(name)}: {kind} ({where}) [{source}]')
            failed |= level == 'fail'
        # Remedies use the existing findings, never trial-strip/reparse files.
        line = fix_line(name, data, rows)
        pushed = source == 'pushed blob'
        # Strip only helps while the worktree copy is itself still dirty.
        strip = line.startswith('Fix: make strip-metadata')
        if not (pushed and strip) or (root is not None and worktree_dirty(root, name)):
            print(line)
        if pushed:
            print(rewrite_line(name, *commit))
        if any(kind in {'comment', 'tracked-change'} for _, kind, _ in rows):
            print('Fix: resolve the comments or changes in the program')
    if failed:
        raise ValueError('metadata findings need attention')


def check(root, files, config, *, index=False):
    # The pre-push hook already checked the pushed blobs; unrelated staged
    # files are not its business. Worktree files are still checked.
    if os.environ.get('MUSTERTROL_PRE_PUSH') == '1':
        index = False
    names = exemptions(root, config)

    def entries():
        for path in files:
            yield path.relative_to(root).as_posix(), path.read_bytes(), 'worktree'
        if index:
            yield from blobs(root, index_entries(root), 'index')

    report(entries(), names)
    print('PASS: photo and document metadata (worktree' + (' and index)' if index else ')'))


def tier3_pushed(root, entries, config):
    """Infrastructure values in pushed blobs, even when a later commit removed them."""
    from privacy import tier3_designated, tier3_flagged
    hits = tier3_flagged(blobs(root, entries, 'pushed blob'), tier3_designated(root, config),
                         config, 'pushed blob',
                         on_hit=lambda entry: print(rewrite_line(entry[0], *entry[3:])))
    if hits:
        raise ValueError(f'privacy gate failed: {len(hits)} tier-3 finding(s) in pushed commits')
    print('PASS: privacy tier 3 in pushed commit changes (heuristic coverage; not proof of absence)')


def pre_push(root, target=None):
    from history_scan import pushed_updates, scan_history
    try:
        updates = pushed_updates(sys.stdin)
        if updates:
            scan_history(root, updates=updates)
            config = json.loads((root / 'project.json').read_text())
            entries = list(pushed_entries(root, updates, target))
            failures = []
            # Run both checks so one push shows every finding.
            for run in (lambda: report(blobs(root, entries, 'pushed blob'), exemptions(root, config), root),
                        lambda: tier3_pushed(root, entries, config)):
                try:
                    run()
                except ValueError as error:
                    failures.append(str(error))
            if failures:
                raise ValueError('; '.join(failures))
            print('PASS: photo and document metadata in pushed commit changes')
    except (OSError, UnicodeError):
        print('metadata/history NOT RUN: required command or input unavailable')
        return 1
    except ValueError as error:
        print(str(error))
        return 1
    return 0


def strip_file(root, value):
    path = regular_path(root, value)
    name = path.relative_to(root).as_posix()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('file must be regular')
        data = stream.read()
    if metadata_documents in modules_for(name, data) and b'%PDF-' in data[:1024]:
        raise PDFCleanup('export a clean copy from your PDF program')
    cleaned = clean_bytes(name, data)  # Validate everything before making a backup.
    if cleaned == data:
        print('Removed metadata: none')
        return
    backup = root
    for part in ('.tmp', 'metadata-backup'):
        backup /= part
        if backup.is_symlink():
            raise ValueError('backup symlinks are refused')
        backup.mkdir(exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix='original-', dir=backup))
    original = folder / 'original'
    with original.open('xb') as stream:
        os.chmod(original, 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd, temporary = tempfile.mkstemp(prefix='.metadata-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), stat.S_IMODE(before.st_mode))
            stream.write(cleaned)
            stream.flush()
            os.fsync(stream.fileno())
        now = regular_path(root, path).stat()
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        if any(getattr(now, key) != getattr(before, key) for key in fields) or path.read_bytes() != data:
            raise ValueError('file changed during cleanup')
        os.replace(temporary, path)
        if path.read_bytes() != cleaned or clean_bytes(name, path.read_bytes()) != cleaned:
            raise ValueError('written file failed re-check; original is in .tmp/metadata-backup/')
    finally:
        Path(temporary).unlink(missing_ok=True)
    remaining = findings(name, cleaned)
    removed = sorted({row[1] for row in findings(name, data) if row not in remaining})
    print('Removed metadata: ' + ', '.join(removed))
    print(f'run `git add {shlex.quote(name)}` to stage the cleaned file')


def main():
    root = Path(__file__).resolve().parents[1]
    if sys.argv[1:2] == ['--pre-push'] and len(sys.argv) <= 4:
        # Git passes the remote name (or URL) and the push URL to the hook.
        return pre_push(root, tuple(sys.argv[2:4]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    for value in args.files:
        try:
            strip_file(root, value)
        except PDFCleanup:
            print('export a clean copy from your PDF program')
            return 1
        except (OSError, ValueError):
            # Parser and OS exception text can contain values or external paths.
            print('FAIL metadata cleanup: refused or unsafe file; original retained or backed up')
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
