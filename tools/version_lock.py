"""Guard template-source versions in the development repository; never distributed."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = 'set a new template_version and run python3 tools/version_lock.py --update'
SEMVER_RE = re.compile(
    r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-dev\.([1-9][0-9]*))?',
    re.ASCII,
)
LEGACY_VERSION_RE = re.compile(r'round-[0-9]+[a-z]+-v[1-9][0-9]*', re.ASCII)


def parse_semver(version):
    """Parse SemVer M.m.p or M.m.p-dev.N (no leading zeros, N >= 1) into a sort key."""
    if not isinstance(version, str):
        raise ValueError(
            'template_version must be a SemVer string (for example 0.1.0-dev.1 or 0.1.0); ' + ACTION
        )
    match = SEMVER_RE.fullmatch(version)
    if not match:
        raise ValueError(
            f'invalid SemVer template_version {version!r} '
            '(expected MAJOR.MINOR.PATCH or MAJOR.MINOR.PATCH-dev.N without leading zeros); '
            + ACTION
        )
    major, minor, patch, dev = match.groups()
    if dev is None:
        return (int(major), int(minor), int(patch), 1, 0)
    return (int(major), int(minor), int(patch), 0, int(dev))


def is_semver(version):
    return isinstance(version, str) and SEMVER_RE.fullmatch(version) is not None


def is_legacy(version):
    return isinstance(version, str) and LEGACY_VERSION_RE.fullmatch(version) is not None


def validate_history(history, current_version, *, allow_legacy_tail=False):
    """Validate lock history: optional legacy codename prefix, then strictly increasing SemVer."""
    if (not isinstance(history, list) or not history or
            not all(isinstance(v, str) for v in history) or
            len(set(history)) != len(history)):
        raise ValueError('template version history missing or invalid; ' + ACTION)
    seen_semver = False
    last_semver = None
    for entry in history:
        if is_semver(entry):
            parsed = parse_semver(entry)
            if last_semver is not None and parsed <= last_semver:
                raise ValueError('template version history missing or invalid; ' + ACTION)
            last_semver = parsed
            seen_semver = True
        elif is_legacy(entry) and not seen_semver:
            continue
        else:
            raise ValueError('template version history missing or invalid; ' + ACTION)
    if not allow_legacy_tail and not seen_semver:
        raise ValueError('template version history missing or invalid; ' + ACTION)
    if history[-1] != current_version:
        raise ValueError('template version history missing or invalid; ' + ACTION)
    return last_semver


def snapshot(root=ROOT):
    template = root / 'template'
    if template.is_symlink():
        raise ValueError('version lock source must be a regular file in template/files')
    manifest = json.loads((template / 'manifest.json').read_text(encoding='utf-8'))
    template_version = manifest.get('template_version')
    parse_semver(template_version)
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
    return dict(schema_version=1, template_version=template_version,
                sha256=digest.hexdigest())


def check(root=ROOT):
    current = snapshot(root)
    path = root / 'template/version-lock.json'
    if path.is_symlink() or not path.is_file():
        raise ValueError('template version lock missing; ' + ACTION)
    locked = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(locked, dict):
        raise ValueError('template version lock invalid; ' + ACTION)
    if any(locked.get(key) != value for key, value in current.items()):
        reason = ('template version lock differs from manifest version' if
                  locked.get('template_version') != current['template_version'] else
                  'template source content or selection changed without a new template_version')
        raise ValueError(reason + '; ' + ACTION)
    validate_history(locked.get('history'), current['template_version'], allow_legacy_tail=False)
    return current


def update(root=ROOT):
    current = snapshot(root)
    current_version = current['template_version']
    current_parsed = parse_semver(current_version)
    path = root / 'template/version-lock.json'
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file():
            raise ValueError('template version lock must be a regular file; ' + ACTION)
        locked = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(locked, dict):
            raise ValueError('template version lock invalid; ' + ACTION)
        if 'history' in locked:
            if not isinstance(locked['history'], list):
                raise ValueError('template version history missing or invalid; ' + ACTION)
            history = list(locked['history'])
        else:
            history = []
        previous = locked.get('template_version')
        if isinstance(previous, str) and previous and previous not in history:
            history.append(previous)
        last_semver = validate_history(history, previous, allow_legacy_tail=True)
        if current_version == previous:
            if locked.get('sha256') != current['sha256']:
                raise ValueError('refusing changed template sources with unchanged version; ' + ACTION)
        else:
            if current_version in history:
                raise ValueError('refusing template_version already used; ' + ACTION)
            if last_semver is not None and current_parsed <= last_semver:
                raise ValueError(
                    f'refusing template_version {current_version} not greater than {previous}; '
                    + ACTION
                )
            history.append(current_version)
    else:
        history = [current_version]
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
