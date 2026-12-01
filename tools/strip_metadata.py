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
from policy import metadata_paths, published_blobs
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


def accepted_adr(record):
    """True only when the ADR's fixed header says Accepted: a '# ' title line,
    a blank line, then the status line. Nothing later in the file counts, so
    examples, notes or comments cannot change the decision."""
    # Only real newlines end a line: str.splitlines() would also split on
    # Unicode separators such as U+2028 and fake a header inside the title.
    lines = [line[:-1] if line.endswith('\r') else line for line in record.split('\n')]
    # A lone CR is a Markdown line ending too; it could move the status into
    # a code block, so the header lines must not contain one.
    if any('\r' in line for line in lines[:3]):
        return False
    return (len(lines) > 2 and lines[0].startswith('# ') and lines[1] == ''
            and re.fullmatch(r'Status: Accepted(?: .*)?', lines[2]) is not None)


def committed(root, commit, name):
    """A regular file's bytes in a pushed commit, or None when the commit has
    no regular file there. A symlink's target text never counts as a file.
    Reads stay local: a partial clone may not fetch a missing blob."""
    env = dict(environment(), GIT_NO_LAZY_FETCH='1')
    listing = subprocess.run(['git', 'ls-tree', '-z', '--full-tree', commit, '--', name], cwd=root,
                             env=env, capture_output=True)
    if listing.returncode:
        raise ValueError('published blob policy NOT RUN: Git inventory unavailable')
    if not listing.stdout:
        return None
    meta, _, found = listing.stdout.rstrip(b'\0').partition(b'\t')
    mode, kind, oid = meta.split(b' ')
    if found != name.encode('utf-8', 'surrogateescape') or kind != b'blob' or mode not in (b'100644', b'100755'):
        return None
    result = subprocess.run(['git', 'cat-file', 'blob', oid.decode('ascii')], cwd=root,
                            env=env, capture_output=True)
    if result.returncode:
        raise ValueError('published blob policy NOT RUN: blob unavailable locally')
    return result.stdout


def published_pairs(root, commit):
    """The (path, blob) exemptions authorized by one pushed commit's own
    project.json and ADR, never by the working tree."""
    data = committed(root, commit, 'project.json')
    if data is None:
        return set(), None
    config = json.loads(data)
    if not isinstance(config, dict):
        raise ValueError('project.json in the pushed commit must be a JSON object')
    pairs, adr = published_blobs(config)
    if not pairs:
        return set(), None
    record = committed(root, commit, adr)
    record = '' if record is None else record.decode('utf-8')
    if not accepted_adr(record):
        raise ValueError('published blob exemption requires an accepted ADR in the pushed commit')
    if any('`' + blob + '`' not in record for _, blob in pairs):
        raise ValueError('published blob must be named in its ADR')
    return set(pairs), adr


def lazy_fetch_off(root):
    """GIT_NO_LAZY_FETCH exists from Git 2.45; older Git would ignore it."""
    result = subprocess.run(['git', 'version'], cwd=root, env=environment(), capture_output=True, text=True)
    found = re.match(r'git version (\d+)\.(\d+)', result.stdout)
    return result.returncode == 0 and bool(found) and (int(found[1]), int(found[2])) >= (2, 45)


def unpublished(root, entries, updates):
    """Pushed entries minus exact versions listed as already public (ADR 0052).
    The list is project.json's published_blobs in the pushed commits; a pair is
    exempt only when every pushed tip authorizes it. Any other version of the
    same path, or the same blob under another path, is still checked."""
    if not lazy_fetch_off(root):
        # Fail closed: without a no-fetch guarantee, nothing is exempt.
        print('published_blobs NOT RUN: exemptions need Git 2.45 or later; no published_blobs entry is skipped')
        return entries
    exempt, adrs = None, set()
    for local, _remote in updates:
        pairs, adr = published_pairs(root, local)
        exempt = pairs if exempt is None else exempt & pairs
        if adr:
            adrs.add(adr)
    exempt = exempt or set()
    source = shown(', '.join(sorted(adrs)))
    for name, blob in sorted(exempt):
        print(f'WARN pushed: {shown(name)} {blob[:12]}: already published, exempt ({source})')
    return [entry for entry in entries if (entry[0], entry[1]) not in exempt]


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


def pushed_scopes(root, updates):
    """Revision scopes for the commits a push sends.

    An updated ref is diffed against its old commit. A new ref has no old
    commit, and nothing local proves what the target already holds (tracking
    refs can be stale, and an advertised tip does not prove its history), so
    every commit reachable from it is checked (ADR 0051, council 2026-12-01).
    """
    from history_scan import commit_exists
    scopes = []
    for local, remote in dict.fromkeys(updates):
        if set(remote) != {'0'} and commit_exists(root, remote):
            scopes.append((local, '^' + remote))
        else:
            scopes.append((local,))
    return scopes


def pushed_entries(root, updates):
    """Yield (name, blob ID, commit ID) for blobs the pushed commits add or change.

    Oldest commits come first, so a repeated blob names the commit that added it.
    """
    from history_scan import push_scopes
    push_scopes(root, updates)  # Validates every pushed object ID first.
    for scope in pushed_scopes(root, updates):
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
            'OK and a new review. If a public repository already has that commit, list this exact '
            'version (path and `git rev-parse <commit>:<path>`) in published_blobs with an accepted '
            'ADR; otherwise an exact-path exemption accepted in an ADR is the alternative')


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


def pre_push(root):
    from history_scan import pushed_updates, scan_history
    try:
        updates = pushed_updates(sys.stdin)
        if updates:
            scan_history(root, updates=updates)
            config = json.loads((root / 'project.json').read_text())
            entries = unpublished(root, list(pushed_entries(root, updates)), updates)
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
        # Git's remote name and URL may follow; the scope does not depend on them.
        return pre_push(root)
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
