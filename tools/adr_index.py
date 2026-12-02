"""ADR headers, index and decisions-in-force view (STD-03).

Every numbered ADR in docs/adr/ carries a fixed machine-readable header: the
`# NNNN: title` line, a blank line, a `Status:` line with one keyword from
{Proposed, Accepted, Superseded, Withdrawn} plus optional parenthetical
metadata, then optional `Supersedes:`, `Superseded-by:` and `Amends:` lines
listing comma-separated ADR numbers, then a blank line and the body.
Supersession links are reciprocal; `Amends:` is one-directional.

Parsing and validation are pure (parse_header, validate, render_view); the
CLI is a thin wrapper. `--check` (the default) fails on any invalid header,
a file/index mismatch, a non-reciprocal supersession link, a missing required
section, a project.json ADR reference that is missing or not Accepted, or a
stale generated view. `--write` regenerates the decisions-in-force view.
"""
import argparse
import json
import re
from pathlib import Path, PurePosixPath

from policy import adr_references

ADR_DIR = Path('docs/adr')
INDEX_NAME = 'README.md'
TEMPLATE_NAME = 'template.md'
VIEW_NAME = 'decisions-in-force.md'
EXEMPT_NAMES = frozenset({INDEX_NAME, TEMPLATE_NAME, VIEW_NAME})
STATUS_KEYWORDS = ('Proposed', 'Accepted', 'Superseded', 'Withdrawn')
LINK_KEYS = ('Supersedes', 'Superseded-by', 'Amends')
REQUIRED_SECTIONS = ('Context', 'Decision')

NAME_RE = re.compile(r'[0-9]{4}-[a-z0-9]+(?:-[a-z0-9]+)*\.md')
TITLE_RE = re.compile(r'# ([0-9]{4}): (.+)')
STATUS_RE = re.compile(r'Status: (Proposed|Accepted|Superseded|Withdrawn)(?: \(([^()\n]+)\))?')
LINK_RE = re.compile(r'(Supersedes|Superseded-by|Amends): ((?:[0-9]{4})(?:, [0-9]{4})*)')
LINK_TARGET_RE = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s[^)]*)?\)')


def parse_header(name, text):
    """Parse one ADR's fixed header; the body is returned unchanged.

    Raises ValueError with a `file:line: cause` message on any deviation.
    """
    lines = text.split('\n')
    match = TITLE_RE.fullmatch(lines[0]) if lines else None
    if not match:
        raise ValueError(name + ':1: header must start with "# NNNN: title"')
    number, title = match.groups()
    if number != name[:4]:
        raise ValueError(name + ':1: title number ' + number + ' does not match the file name')
    if len(lines) < 4 or lines[1] != '':
        raise ValueError(name + ':2: expected one blank line after the title')
    match = STATUS_RE.fullmatch(lines[2])
    if not match:
        raise ValueError(name + ':3: Status must be one of ' + ', '.join(STATUS_KEYWORDS)
                         + ' with optional (metadata)')
    status, metadata = match.groups()
    links = {key: [] for key in LINK_KEYS}
    index = 3
    while index < len(lines) and lines[index] != '':
        match = LINK_RE.fullmatch(lines[index])
        if not match:
            raise ValueError(name + ':' + str(index + 1) + ': header lines after Status must be '
                             + '/'.join(LINK_KEYS) + ' lists of ADR numbers')
        key, values = match.groups()
        if links[key]:
            raise ValueError(name + ':' + str(index + 1) + ': duplicate ' + key + ' line')
        links[key] = values.split(', ')
        if len(set(links[key])) != len(links[key]):
            raise ValueError(name + ':' + str(index + 1) + ': repeated ADR number in ' + key)
        index += 1
    if index >= len(lines):
        raise ValueError(name + ':' + str(index + 1) + ': expected one blank line after the header')
    return dict(name=name, number=number, title=title, status=status, metadata=metadata,
                links=links, body='\n'.join(lines[index + 1:]))


def collect(root):
    """Read docs/adr/ into parsed entries plus naming/parse errors."""
    directory = root / ADR_DIR
    if directory.is_symlink() or not directory.is_dir():
        return [], ['docs/adr/ must be a real directory']
    entries, errors = [], []
    for path in sorted(directory.iterdir()):
        name = path.name
        if path.is_symlink() or not path.is_file():
            errors.append('docs/adr/' + name + ': only regular files are allowed')
            continue
        if name in EXEMPT_NAMES:
            continue
        if not NAME_RE.fullmatch(name):
            errors.append('docs/adr/' + name + ': numbered ADRs must be named NNNN-slug.md '
                          '(README.md, template.md and ' + VIEW_NAME + ' are exempt)')
            continue
        try:
            entries.append(parse_header(name, path.read_text(encoding='utf-8')))
        except ValueError as error:
            errors.append(str(error))
    return entries, errors


def _headings(body):
    return [re.findall(r"[a-z0-9]+", line[3:].lower()) for line in body.split('\n')
            if line.startswith('## ')]


def validate(entries, readme, references, view):
    """Cross-file checks; returns every error (pure: no I/O, no printing)."""
    errors = []
    by_number = {}
    for entry in entries:
        if entry['number'] in by_number:
            errors.append(entry['name'] + ': duplicate ADR number ' + entry['number'])
        by_number[entry['number']] = entry
    for entry in entries:
        headings = _headings(entry['body'])
        for section in REQUIRED_SECTIONS:
            if not any(section.lower() in heading for heading in headings):
                errors.append(entry['name'] + ": missing required section '" + section + "'")
    for entry in entries:
        for key in LINK_KEYS:
            for target in entry['links'][key]:
                if target == entry['number']:
                    errors.append(entry['name'] + ': ' + key + ' must not name itself')
                elif target not in by_number:
                    errors.append(entry['name'] + ': ' + key + ' ' + target
                                  + ' does not match any ADR file')
    for entry in entries:
        for target in entry['links']['Supersedes']:
            other = by_number.get(target)
            if other is not None and entry['number'] not in other['links']['Superseded-by']:
                errors.append(entry['name'] + ': Supersedes ' + target + ' but ' + other['name']
                              + ' has no reciprocal Superseded-by: ' + entry['number'])
        for source in entry['links']['Superseded-by']:
            other = by_number.get(source)
            if other is not None and entry['number'] not in other['links']['Supersedes']:
                errors.append(entry['name'] + ': Superseded-by ' + source + ' but ' + other['name']
                              + ' has no reciprocal Supersedes: ' + entry['number'])
    for entry in entries:
        if entry['status'] == 'Superseded' and not entry['links']['Superseded-by']:
            errors.append(entry['name'] + ': Superseded status needs a Superseded-by line')
    if readme is None:
        errors.append('docs/adr/README.md: the ADR index is missing')
    else:
        linked = set()
        for target in LINK_TARGET_RE.findall(readme):
            if '://' in target or target.startswith('#'):
                continue
            path = PurePosixPath(target.split('#')[0])
            if path.suffix == '.md' and len(path.parts) == 1:
                linked.add(path.name)
        names = {entry['name'] for entry in entries}
        for name in sorted(names - linked):
            errors.append('docs/adr/README.md: ADR ' + name + ' is not listed in the index')
        for name in sorted(linked - names - EXEMPT_NAMES):
            errors.append('docs/adr/README.md: the index links ' + name
                          + ' but no such ADR file exists')
    for key, reference in sorted(references.items()):
        basename = reference.split('/')[-1]
        entry = next((e for e in entries if e['name'] == basename), None)
        if entry is None:
            errors.append('project.json ' + key + ': ' + reference + ' does not name an existing ADR')
        elif entry['status'] != 'Accepted':
            errors.append('project.json ' + key + ': ' + reference + ' is ' + entry['status']
                          + ', not Accepted')
    if view is not None and view != render_view(entries):
        errors.append('docs/adr/' + VIEW_NAME + ': the decisions-in-force view is stale; '
                      'run python3 tools/adr_index.py --write')
    return errors


def render_view(entries):
    """Render the generated decisions-in-force view (pure).

    One entry per decision topic: every ADR whose status is Accepted, newest
    first, with its links. Proposed, Superseded and Withdrawn ADRs are not in
    force.
    """
    lines = [
        '# Decisions in force',
        '',
        'Generated by `python3 tools/adr_index.py --write`; do not edit by hand.',
        '`make check` fails while this file is stale.',
        '',
        'One entry per decision topic: every ADR with `Status: Accepted`, newest',
        'first. Proposed, Superseded and Withdrawn ADRs are not in force.',
        '',
    ]
    in_force = [entry for entry in entries if entry['status'] == 'Accepted']
    for entry in sorted(in_force, key=lambda item: item['number'], reverse=True):
        notes = []
        if entry['links']['Supersedes']:
            notes.append('supersedes ' + ', '.join(entry['links']['Supersedes']))
        if entry['links']['Superseded-by']:
            notes.append('superseded in stated scope by ' + ', '.join(entry['links']['Superseded-by']))
        if entry['links']['Amends']:
            notes.append('amends ' + ', '.join(entry['links']['Amends']))
        line = '- [' + entry['number'] + ': ' + entry['title'] + '](' + entry['name'] + ') — Accepted'
        if entry['metadata']:
            line += ' (' + entry['metadata'] + ')'
        if notes:
            line += '; ' + '; '.join(notes)
        lines.append(line)
    if not in_force:
        lines.append('None.')
    lines.append('')
    return '\n'.join(lines)


def problems(root, config):
    """Every ADR problem in the repository, as a list of strings."""
    entries, errors = collect(root)
    readme_path = root / ADR_DIR / INDEX_NAME
    readme = readme_path.read_text(encoding='utf-8') if readme_path.is_file() else None
    view_path = root / ADR_DIR / VIEW_NAME
    view = view_path.read_text(encoding='utf-8') if view_path.is_file() else None
    return errors + validate(entries, readme, adr_references(config), view)


def tracked_adr_names(root, files):
    """Tracked distributable files under docs/adr/, relative to that directory."""
    prefix = ADR_DIR.as_posix() + '/'
    return [name[len(prefix):] for name in sorted(p.relative_to(root).as_posix() for p in files)
            if name.startswith(prefix)]


def check(root, config, files=None):
    """The make-check stage: fail closed on any ADR problem.

    `files` is the gate's distributable file list; a repository without a
    tracked docs/adr/ tree has no ADR subject and reports NOT RUN, like the
    other stages. With files=None (the CLI) the directory is read directly.
    """
    if files is not None and not tracked_adr_names(root, files):
        print('NOT RUN: ADR checks (no docs/adr/ files in the distributable tree)')
        return
    errors = problems(root, config)
    if errors:
        raise ValueError('\n'.join(errors))
    print('PASS: ADR headers, index, links and project.json ADR references')
    view_path = root / ADR_DIR / VIEW_NAME
    if view_path.is_file():
        print('PASS: decisions-in-force view is current (' + ADR_DIR.as_posix() + '/' + VIEW_NAME + ')')
    else:
        print('NOT RUN: decisions-in-force view (' + ADR_DIR.as_posix() + '/' + VIEW_NAME
              + ' absent; run python3 tools/adr_index.py --write)')


def write_view(root):
    """Regenerate the decisions-in-force view from the current headers."""
    entries, errors = collect(root)
    if errors:
        raise ValueError('\n'.join(errors))
    path = root / ADR_DIR / VIEW_NAME
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(str(path) + ' must be a regular file')
    path.write_text(render_view(entries), encoding='utf-8')
    print('wrote ' + path.relative_to(root).as_posix())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true',
                      help='validate everything (default)')
    mode.add_argument('--write', action='store_true',
                      help='regenerate the decisions-in-force view')
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        if args.write:
            write_view(root)
        else:
            config = json.loads((root / 'project.json').read_text(encoding='utf-8'))
            check(root, config)
    except (ValueError, OSError) as error:
        print('FAIL: ' + str(error))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
