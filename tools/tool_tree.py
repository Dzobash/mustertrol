"""Keep one canonical tools tree: copy it to the root and to the example.

`template/files/tools/` is the only source for every distributed tool file.
`tools/` and `examples/integer-total/tools/` hold copies; `tests/test_tool_parity.py`
fails on any byte, mode or extra entry that differs from the canonical tree
outside the lists below. Regenerate the copies with `make sync-tools` and
`make example`.

Root-only tools never reach the template: the development gate, the sample
assembler, the version lock, the container runner and this regeneration tool.
The example's only extra tool is its tailored content check.
"""
import argparse
import json
import shutil
import stat
import sys
from pathlib import Path

from template_samples import selection

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'template'
CANONICAL = TEMPLATE / 'files/tools'
EXAMPLE = ROOT / 'examples/integer-total'

ROOT_ONLY = (
    'container-run',
    'container_runner.py',
    'template_samples.py',
    'tool_tree.py',
    'version_lock.py',
)

EXAMPLE_ONLY = ('project_checks.py',)

IGNORED = '__pycache__'


def canonical_files():
    """Canonical tool files by name; refuse anything a flat copy cannot carry."""
    files = {}
    for path in sorted(CANONICAL.iterdir()):
        if path.name == IGNORED:
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError('canonical tools tree must hold regular files only: ' + path.name)
        files[path.name] = path
    if not files:
        raise ValueError('canonical tools tree is empty')
    return files


def differences(directory, allowed):
    """Copy names that differ from the canonical tree or are not listed."""
    canonical = canonical_files()
    if directory.is_symlink() or not directory.is_dir():
        return ['copies missing at ' + str(directory)]
    found, present, problems = {}, set(), []
    for path in sorted(directory.iterdir()):
        if path.name == IGNORED:
            continue
        present.add(path.name)
        if path.is_symlink() or not path.is_file():
            problems.append(path.name + ': copy must be a regular file')
        else:
            found[path.name] = path
    for name, source in canonical.items():
        target = found.get(name)
        if target is None:
            if name not in present:
                problems.append(name + ': canonical file has no copy')
        elif (source.read_bytes() != target.read_bytes()
              or stat.S_IMODE(source.stat().st_mode) != stat.S_IMODE(target.stat().st_mode)):
            problems.append(name + ': copy differs from template/files/tools')
    for name in sorted(set(found) - set(canonical) - set(allowed)):
        problems.append(name + ': neither canonical nor a listed exception')
    return problems


def _prune(directory, canonical, allowed):
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.name not in canonical and path.name not in allowed:
            path.unlink()
            try:
                name = path.relative_to(ROOT).as_posix()
            except ValueError:
                name = path.name
            print('removed ' + name + ': unlisted extra tool')


def _copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    target.chmod(stat.S_IMODE(source.stat().st_mode))


def sync(directory, allowed):
    """Write exact canonical copies and refuse a tree that does not match."""
    canonical = canonical_files()
    directory.mkdir(exist_ok=True)
    for name, source in canonical.items():
        _copy(source, directory / name)
    _prune(directory, canonical, allowed)
    problems = differences(directory, allowed)
    if problems:
        raise ValueError('\n'.join(problems))


def sync_example(example=EXAMPLE, template=TEMPLATE):
    """Regenerate every fixed file the example selects from the template."""
    manifest = json.loads((template / 'manifest.json').read_text(encoding='utf-8'))
    answers = json.loads((example / 'project.json').read_text(encoding='utf-8'))
    if answers.get('template_version') != manifest['template_version']:
        raise ValueError('example template_version must equal the manifest template_version')
    selected = selection(manifest, answers, template)
    for source, relative in selected:
        _copy(source, example / relative)
    _prune(example / 'tools', canonical_files(), EXAMPLE_ONLY)
    for source, relative in selected:
        target = example / relative
        if (source.read_bytes() != target.read_bytes()
                or stat.S_IMODE(source.stat().st_mode) != stat.S_IMODE(target.stat().st_mode)):
            raise ValueError('fixed copy bytes or modes differ after regeneration: '
                             + relative.as_posix())
    problems = differences(example / 'tools', EXAMPLE_ONLY)
    if problems:
        raise ValueError('\n'.join(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', action='store_true', help='regenerate the root tools/ copies')
    parser.add_argument('--example', action='store_true', help="regenerate the example's fixed files")
    args = parser.parse_args()
    if args.root == args.example:
        parser.error('choose exactly one of --root or --example')
    try:
        if args.root:
            sync(ROOT / 'tools', ROOT_ONLY)
            print('PASS: root tools/ copied from template/files/tools')
        else:
            sync_example()
            print('PASS: example fixed files copied from the template')
    except (ValueError, OSError) as error:
        print('FAIL:', error)
        sys.exit(1)


if __name__ == '__main__':
    main()
