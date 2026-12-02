"""Guard template-source versions in the development repository; never distributed."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = 'set a new template_version and run python3 tools/version_lock.py --update'


def snapshot(root=ROOT):
    template = root / 'template'
    if template.is_symlink():
        raise ValueError('version lock source must be a regular file in template/files')
    manifest = json.loads((template / 'manifest.json').read_text(encoding='utf-8'))
    digest = hashlib.sha256()

    def add(value):
        digest.update(len(value).to_bytes(8, 'big'))
        digest.update(value)

    # Canonical metadata covers source, target, conditions and selection order.
    add(json.dumps(manifest['files'], sort_keys=True, separators=(',', ':')).encode())
    sources = [entry['source'] for entry in manifest['files']]
    sources += ['files/.gitignore', 'files/mise.toml']
    for name in sources:
        relative = Path(name)
        source = template / relative
        if (relative.is_absolute() or '..' in relative.parts or
                relative.as_posix() != name or
                relative.parts[:1] != ('files',) or
                any((template / Path(*relative.parts[:i])).is_symlink()
                    for i in range(len(relative.parts) + 1)) or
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
    locked = json.loads(path.read_text(encoding='utf-8'))
    if any(locked.get(key) != value for key, value in current.items()):
        reason = ('template version lock differs from manifest version' if
                  locked.get('template_version') != current['template_version'] else
                  'template source content or selection changed without a new template_version')
        raise ValueError(reason + '; ' + ACTION)
    history = locked.get('history', [])
    if (not isinstance(history, list) or not all(isinstance(v, str) for v in history) or
            len(set(history)) != len(history) or current['template_version'] not in history):
        raise ValueError('template version history missing or invalid; ' + ACTION)
    return current


def update(root=ROOT):
    current = snapshot(root)
    path = root / 'template/version-lock.json'
    history = []
    if path.exists():
        locked = json.loads(path.read_text(encoding='utf-8'))
        history = list(locked.get('history', []))
        previous = locked.get('template_version')
        if previous and previous not in history:
            history.append(previous)
        if current['template_version'] != previous and current['template_version'] in history:
            raise ValueError('refusing template_version already used; ' + ACTION)
        if (locked.get('sha256') != current['sha256'] and
                locked.get('template_version') == current['template_version']):
            raise ValueError('refusing changed template sources with unchanged version; ' + ACTION)
    if current['template_version'] not in history:
        history.append(current['template_version'])
    path.write_text(json.dumps(dict(current, history=history), indent=2) + '\n', encoding='utf-8')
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
