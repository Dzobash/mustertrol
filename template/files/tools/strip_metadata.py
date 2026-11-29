"""Check photo/document metadata; the user approves any on-disk cleanup."""
import argparse
import os
import re
import shlex
import stat
import tempfile
from pathlib import Path

import metadata_documents
import metadata_images

MODULES = (metadata_images, metadata_documents)


def metadata_paths(config):
    names = config.get('metadata_files', [])
    adr = config.get('metadata_adr')
    if not isinstance(names, list) or any(not isinstance(n, str) for n in names):
        raise ValueError('metadata_files must be a list of exact paths')
    for name in names + ([] if adr is None else [adr]):
        if (not isinstance(name, str) or not name or Path(name).is_absolute()
                or Path(name).as_posix() != name or '..' in Path(name).parts
                or name == '.' or any(c in name for c in '*?[\\`\n\r\0')):
            raise ValueError('metadata paths must be canonical exact repository paths')
    if len(set(names)) != len(names):
        raise ValueError('metadata_files must not repeat paths')
    if names and (adr is None or not adr.startswith('docs/adr/') or not adr.endswith('.md')):
        raise ValueError('metadata files need metadata_adr in docs/adr/')
    if not names and adr is not None:
        raise ValueError('metadata_adr needs metadata_files')
    return names, adr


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


def check(root, files, config):
    names, adr = metadata_paths(config)
    if names:
        record = regular_path(root, adr).read_text(encoding='utf-8')
        if not re.search(r'^Status: Accepted(?:\s|$)', record, re.M):
            raise ValueError('metadata exemption requires an accepted ADR')
        if any('`' + name + '`' not in record for name in names):
            raise ValueError('metadata file must be named exactly in the ADR')
    for name in names:
        print(f'WARN metadata: {name}: exempt ({adr})')
    failed = False
    for path in files:
        name = path.relative_to(root).as_posix()
        if name in names:
            continue
        data = path.read_bytes()
        rows = findings(name, data)
        if not rows:
            continue
        for level, kind, where in rows:
            print(f'{level.upper()} metadata: {name}: {kind} ({where})')
            failed |= level == 'fail'
        if not data.startswith(b'PK\x03\x04') and metadata_documents.handles(name, data):
            print('Fix: export a clean copy')
            continue
        try:
            cleaned = clean_bytes(name, data)
        except ValueError:
            cleaned = data
        if cleaned != data:
            print(f'Fix: make strip-metadata FILE={shlex.quote(name)}')
        if any(kind in {'comment', 'tracked-change'} for _, kind, _ in findings(name, cleaned)):
            print('Fix: resolve the comments or changes in the program')
    if failed:
        raise ValueError('metadata findings need attention')
    print('PASS: photo and document metadata (limited formats; current files only)')


def strip_file(root, value):
    path = regular_path(root, value)
    name = path.relative_to(root).as_posix()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('file must be regular')
        data = stream.read()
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    for value in args.files:
        try:
            strip_file(root, value)
        except (OSError, ValueError):
            # Parser and OS exception text can contain values or external paths.
            print('FAIL metadata cleanup: refused or unsafe file; original retained or backed up')
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
