"""Guard fixed-file versions in the development repository; never distributed."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = 'set a new template_version and run python3 tools/version_lock.py --update'


def snapshot(root=ROOT):
    template = root / 'template'
    manifest = json.loads((template / 'manifest.json').read_text())
    digest = hashlib.sha256()

    def add(value):
        digest.update(len(value).to_bytes(8, 'big'))
        digest.update(value)

    # Canonical metadata covers source, target, conditions and selection order.
    add(json.dumps(manifest['files'], sort_keys=True, separators=(',', ':')).encode())
    for entry in manifest['files']:
        relative = Path(entry['source'])
        source = template / relative
        if (relative.is_absolute() or '..' in relative.parts or
                relative.as_posix() != entry['source'] or
                not source.resolve().is_relative_to((template / 'files').resolve()) or
                source.is_symlink() or any(p.is_symlink() for p in source.parents) or
                not source.is_file()):
            raise ValueError('version lock source must be a regular file in template/files')
        add(source.read_bytes())
        add(b'1' if source.stat().st_mode & 0o111 else b'0')
    add(json.dumps(manifest['tailored_files'], separators=(',', ':')).encode())
    return dict(schema_version=1, template_version=manifest['template_version'],
                sha256=digest.hexdigest())


def check(root=ROOT):
    current = snapshot(root)
    path = root / 'template/version-lock.json'
    if not path.is_file():
        raise ValueError('template version lock missing; ' + ACTION)
    locked = json.loads(path.read_text())
    if locked != current:
        reason = ('template version lock differs from manifest version' if
                  locked.get('template_version') != current['template_version'] else
                  'fixed-file content or selection changed without a new template_version')
        raise ValueError(reason + '; ' + ACTION)
    return current


def update(root=ROOT):
    current = snapshot(root)
    path = root / 'template/version-lock.json'
    if path.exists():
        locked = json.loads(path.read_text())
        if (locked.get('sha256') != current['sha256'] and
                locked.get('template_version') == current['template_version']):
            raise ValueError('refusing changed fixed files with unchanged version; ' + ACTION)
    path.write_text(json.dumps(current, indent=2) + '\n')
    return current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true')
    args = parser.parse_args()
    try:
        (update if args.update else check)()
    except (ValueError, OSError) as error:
        parser.exit(1, 'FAIL: ' + str(error) + '\n')
    print('PASS: template version lock')


if __name__ == '__main__':
    main()
