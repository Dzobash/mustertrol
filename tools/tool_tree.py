"""Keep one canonical tools tree: copy it to the root and to the example.

`template/files/tools/` is the only source for every distributed tool file.
`tools/` and `examples/integer-total/tools/` hold copies; `tests/test_tool_parity.py`
fails on any byte, mode or extra entry that differs from the canonical tree
outside the lists below. Regenerate the copies with `make sync-tools` and
`make example`.

Root-only tools never reach the template: the development gate, the sample
assembler, the version lock, the container runner and this regeneration tool.
The example's only extra tool is its tailored content check.

Regeneration validates every source and destination first: a symlinked tree,
symlinked ancestor or symlinked target is refused before a single write. Each
file then lands through a temporary in its own directory and is replaced
atomically, so a repository cannot redirect a copy outside its tree.
"""
import argparse
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from template_samples import selection

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'template'
CANONICAL = TEMPLATE / 'files/tools'
EXAMPLE = ROOT / 'examples/integer-total'

ROOT_ONLY = (
    'container-run',
    'container_runner.py',
    'dev_check.py',
    'merge_pr.py',
    'pr_title_check.py',
    'scope_guard.py',
    'setup_hooks.py',
    'template_samples.py',
    'tool_tree.py',
    'version_lock.py',
)

EXAMPLE_ONLY = ('project_checks.py',)

IGNORED = '__pycache__'


def tracked_cache(directory):
    """Git-tracked paths inside one tree's Python cache, relative to that tree.

    A tools directory outside a repository tracks nothing, so its cache is
    build noise; a committed cache file is an entry the copies must not carry.
    """
    result = subprocess.run(['git', 'ls-files', '-z', '--', IGNORED],
                            cwd=directory, capture_output=True)
    if result.returncode:
        return set()
    return {name for name in result.stdout.decode().split('\0') if name}


def cache_problems(directory):
    """Name every tracked cache file: only untracked Python artifacts are ignored."""
    return [name + ': tracked file under ' + IGNORED + ' is neither canonical nor a listed exception'
            for name in sorted(tracked_cache(directory))]


def canonical_files():
    """Canonical tool files by name; refuse anything a flat copy cannot carry."""
    files = {}
    problems = cache_problems(CANONICAL)
    if problems:
        raise ValueError('\n'.join(problems))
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
            problems.extend(cache_problems(directory))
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


def _real_tree(directory):
    """Refuse a destination tree that is, or is reached through, a symlink."""
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError('destination tree must not be a symlink: ' + str(directory))
    if not directory.is_dir():
        raise ValueError('destination tree must be a real directory: ' + str(directory))
    if directory.is_relative_to(ROOT):
        current = ROOT
        for part in directory.relative_to(ROOT).parts:
            current = current / part
            if current.is_symlink():
                raise ValueError('destination tree reached through a symlink: ' + str(current))
    return directory


def _real_target(root, target):
    """Keep every write or removal inside its tree and off symlinked paths."""
    root, target = Path(root), Path(target)
    if target == root or not target.is_relative_to(root):
        raise ValueError('destination must stay inside the tools tree: ' + str(target))
    current = root
    for part in target.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError('refusing a symlinked destination: ' + str(current))
    return target


def _checked_tree(directory, names):
    """Validate a destination tree and every path regeneration will touch."""
    directory = _real_tree(directory)
    for name in names:
        _real_target(directory, directory / name)
    for path in sorted(directory.iterdir()):
        _real_target(directory, path)
    return directory


def _atomic_copy(source, target, root):
    """Copy one validated file through a same-directory temporary, then verify it."""
    source = Path(source)
    if source.is_symlink() or not source.is_file():
        raise ValueError('source must be a regular file: ' + str(source))
    target = _real_target(root, target)
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    if (parent.is_symlink() or not parent.is_dir()
            or not parent.resolve().is_relative_to(Path(root).resolve())):
        raise ValueError('destination must stay inside the tools tree: ' + str(target))
    data = source.read_bytes()
    mode = stat.S_IMODE(source.stat().st_mode)
    handle, temporary = tempfile.mkstemp(dir=parent, prefix='.' + target.name + '.', suffix='.tmp')
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    if target.is_symlink() or target.read_bytes() != data or stat.S_IMODE(target.stat().st_mode) != mode:
        raise ValueError('copied file differs after writing: ' + str(target))


def _prune(directory, canonical, allowed):
    for path in sorted(directory.iterdir()):
        if path.name == IGNORED:
            continue
        if path.is_file() and path.name not in canonical and path.name not in allowed:
            name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
            path.unlink()
            print('removed ' + name + ': unlisted extra tool')


def sync(directory, allowed):
    """Write exact canonical copies and refuse a tree that does not match."""
    canonical = canonical_files()
    allowed = tuple(allowed)
    directory = _checked_tree(directory, sorted(set(canonical) | set(allowed)))
    for name, source in canonical.items():
        _atomic_copy(source, directory / name, directory)
    _prune(directory, canonical, allowed)
    problems = differences(directory, allowed)
    if problems:
        raise ValueError('\n'.join(problems))


def sync_example(example=EXAMPLE, template=TEMPLATE):
    """Regenerate every fixed file the example selects from the template."""
    example, template = _real_tree(example), Path(template)
    manifest = json.loads((template / 'manifest.json').read_text(encoding='utf-8'))
    answers = json.loads((example / 'project.json').read_text(encoding='utf-8'))
    if answers.get('template_version') != manifest['template_version']:
        raise ValueError('example template_version must equal the manifest template_version')
    selected = selection(manifest, answers, template)
    # Every source and destination is validated before the first write.
    for source, relative in selected:
        if source.is_symlink() or not source.is_file():
            raise ValueError('source must be a regular file: ' + str(source))
        _real_target(example, example / relative)
    canonical = canonical_files()
    _checked_tree(example / 'tools', sorted(set(canonical) | set(EXAMPLE_ONLY)))
    for source, relative in selected:
        _atomic_copy(source, example / relative, example)
    _prune(example / 'tools', canonical, EXAMPLE_ONLY)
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
