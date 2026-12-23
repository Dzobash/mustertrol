"""CORE-001: one fail-closed gate; no downloads and no formatting mutations."""
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

from instructions import check as instruction_check, warn_ignored
from commitlint import valid
from files import source_files
from adr_index import check as adr_check
from privacy import pattern_path, scan
from strip_metadata import check as metadata_check
from policy import validate

ROOT = Path(__file__).resolve().parents[1]


# These six starter rules remain mandatory in a project's tailored .gitignore.
REQUIRED_IGNORES = ('__pycache__/', '*.pyc', '.cache/', '.env', '.tmp/', '.tools/')

COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def _glob_tokens(pattern):
    """Tokenize the final path component, keeping bracketed slashes intact."""
    classes = dict(alnum='A-Za-z0-9', alpha='A-Za-z', blank=r' \t',
                   cntrl=r'\x00-\x1f\x7f', digit='0-9', graph=r'\x21-\x7e',
                   lower='a-z', print=r'\x20-\x7e',
                   punct=r'\x21-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e',
                   space=r' \t\r\n\v\f', upper='A-Z', xdigit='A-Fa-f0-9')
    tokens = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == '\\' and i + 1 < len(pattern):
            i += 1
            if pattern[i] == '/':
                tokens = []
            else:
                tokens.append(re.compile(re.escape(pattern[i])))
        elif char == '*':
            tokens.append(None)
        elif char == '/':
            tokens = []
        elif char == '[':
            end = i + 1
            negate = end < len(pattern) and pattern[end] in '!^'
            if negate:
                end += 1
            parts = []
            if end < len(pattern) and pattern[end] == ']':
                parts.append(r'\]')
                end += 1
            while end < len(pattern) and pattern[end] != ']':
                close = pattern.find(']', end + 2)
                if pattern[end] == '\\' and end + 1 < len(pattern):
                    parts.append(re.escape(pattern[end + 1]))
                    end += 2
                elif pattern.startswith('[:', end) and close != -1 and pattern[close - 1] == ':':
                    kind = pattern[end + 2:close - 1]
                    if kind not in classes:
                        raise ValueError('unsupported character class')
                    parts.append(classes[kind])
                    end = close + 1
                else:
                    # Keep ranges, but escape literal hyphens so Python does
                    # not interpret '--' as future set-difference syntax.
                    is_range = (pattern[end] == '-' and parts and parts[-1] != '-'
                                and pattern[end + 1:end + 2] != ']')
                    parts.append('-' if is_range else re.escape(pattern[end]))
                    end += 1
            if end == len(pattern) or pattern[end] != ']':
                tokens.append(re.compile(r'\['))
            else:
                tokens.append(re.compile('[' + ('^' if negate else '') + ''.join(parts) + ']'))
                i = end
        elif char == '?':
            tokens.append(re.compile(r'[\s\S]'))
        else:
            tokens.append(re.compile(re.escape(char)))
        i += 1
    return tokens


def _glob_matches(tokens, suffix, arbitrary_prefix=False):
    """NFA matching, optionally allowing any filename prefix before suffix."""
    def closure(states):
        states = set(states)
        for i, token in enumerate(tokens):
            if i in states and token is None:
                states.add(i + 1)
        return states

    states = closure({0})
    if arbitrary_prefix:
        # Every nonempty character token can consume a prefix character.
        for i, token in enumerate(tokens):
            if i in states and (token is None or '(?!)' not in token.pattern):
                states.add(i + 1)
        states = closure(states)
    for char in suffix:
        states = closure({i if tokens[i] is None else i + 1 for i in states
                          if i < len(tokens) and
                          (tokens[i] is None or tokens[i].fullmatch(char))})
    return len(tokens) in states


def _ignore_lines(path):
    # Git splits on LF only, accepts a leading BOM and removes one terminal CR.
    data = path.read_bytes()
    if b'\0' in data:
        raise ValueError('NUL byte in ignore file')
    lines = data.decode('utf-8-sig').split('\n')
    for number, line in enumerate(lines, 1):
        line = line.removesuffix('\r')
        while line.endswith(' '):
            before = line[:-1]
            if (len(before) - len(before.rstrip('\\'))) % 2:
                break
            line = before
        yield number, line


def _ignore_files():
    """Read repository ignore files, pruning ignored parents and nested repos."""
    # A fresh Git directory has no local info/exclude or checkout config.
    # Keep the real worktree so Git evaluates its .gitignore files in place.
    with tempfile.TemporaryDirectory(prefix='ignore-probe-') as scratch:
        result = subprocess.run(['git', 'init', '--bare', '--template=', '-b', 'ignore-probe', scratch],
                                cwd=ROOT, capture_output=True)
        if result.returncode:
            raise ValueError('cannot initialize Git ignore probe')
        git = ['git', '-c', 'core.excludesFile=', '--git-dir=' + scratch,
               '--work-tree=' + str(ROOT)]
        directories = [ROOT]
        while directories:
            children = {}
            for directory in directories:
                path = directory / '.gitignore'
                if not path.is_symlink() and path.is_file():
                    yield path
                for child in directory.iterdir():
                    if child.name == '.git' or child.is_symlink() or not child.is_dir():
                        continue
                    marker = child / '.git'
                    if marker.exists():
                        nested = subprocess.run(git + ['rev-parse', '--resolve-git-dir', str(marker)],
                                                cwd=ROOT, capture_output=True)
                        if nested.returncode == 0:
                            continue
                    # './' prevents leading ':' from being a pathspec.
                    children['./' + child.relative_to(ROOT).as_posix()] = child
            if not children:
                break
            # No trailing slash: that can make Git apply a directory's own
            # rules (e.g. '*') to the probe, hiding its .gitignore file.
            result = subprocess.run(git + ['check-ignore', '--no-index', '-z', '--stdin'],
                                    cwd=ROOT, input=('\0'.join(children) + '\0').encode(),
                                    capture_output=True)
            if result.returncode not in (0, 1):
                raise ValueError('cannot determine ignored directories with Git')
            ignored = set(result.stdout.decode().split('\0'))
            directories = [path for name, path in children.items() if name not in ignored]


def required_ignores():
    root_ignore = ROOT / '.gitignore'
    errors = []
    root_lines = []
    negations = []
    for path in sorted(_ignore_files()):
        name = path.relative_to(ROOT).as_posix()
        if path == root_ignore:
            root_lines = None  # Do not call unreadable root rules "missing".
        try:
            lines = list(_ignore_lines(path))
        except UnicodeError:
            errors.append(f'{name}:1: invalid UTF-8 ignore file')
            continue
        except ValueError as error:
            errors.append(f'{name}: {error}')
            continue
        if path == root_ignore:
            root_lines = lines
        for number, line in lines:
            if not line.startswith('!'):
                continue
            # T2-5: conservatively check protected final path components even
            # when an ignored parent would prevent Git reopening the child.
            try:
                tokens = _glob_tokens(line[1:].rstrip('/'))
            except (ValueError, re.error):
                errors.append(f'{name}:{number}: invalid pattern in ignore negation')
                continue
            negations.append((path, name, number, tokens))
    for required in (REQUIRED_IGNORES if root_lines is not None else ()):
        positions = [number for number, line in root_lines
                     if line in (required, '**/' + required)]
        if not positions:
            errors.append('.gitignore: missing required line: ' + required)
            continue
        for path, name, number, tokens in negations:
            if path == root_ignore and number <= max(positions):
                continue
            matches = (_glob_matches(tokens, '.pyc', arbitrary_prefix=True)
                       if required == '*.pyc' else
                       _glob_matches(tokens, required.rstrip('/')))
            if matches:
                errors.append(f'{name}:{number}: negation can re-include required line: ' + required)
    if errors:
        raise ValueError('\n'.join(errors))
    print('PASS: required .gitignore lines and negations')


def structure(files):
    errors = []
    offered = {}
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        if path.suffix == ".rej":
            errors.append(f"{name}: unresolved update rejection")
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeError:
            continue
        if content and not content.endswith("\n"):
            errors.append(f"{name}: missing final newline")
        for line in content.splitlines():
            if line.rstrip() != line:
                errors.append(f"{name}: trailing whitespace")
            if re.match(r"^(<{7}|={7}|>{7})( |$)", line):
                errors.append(f"{name}: conflict marker")
        if path.suffix != ".md":
            continue
        title = content
        if re.fullmatch(r"\.(?:agents|claude)/skills/[^/]+/SKILL\.md", name) and content.startswith("---\n"):
            # Only the title check skips the skill header. Check all text and links.
            _, _, title = content[4:].partition("\n---\n")
            title = title.lstrip("\n")
        if not title.startswith("# ") and path.name not in {"CLAUDE.md", "GEMINI.md"}:
            errors.append(f"{name}: missing Markdown title")
        for number, problem in (line.split(": ", 1) for line in table_errors(content)):
            errors.append(f"{name}:{number}: {problem}")
        for target in link_targets(content):
            parts = urlsplit(target)
            if parts.scheme or not (parts.path or parts.fragment):
                continue
            if parts.path:
                linked = (path.parent / unquote(parts.path)).resolve()
                if not linked.is_relative_to(ROOT) or not linked.exists():
                    errors.append(f"{name}: broken or external local link")
                    continue
            else:
                linked = path
            fragment = unquote(parts.fragment)
            if not fragment or linked.suffix != ".md" or not linked.is_file():
                continue
            if linked not in offered:
                try:
                    offered[linked] = anchors(linked.read_text(encoding='utf-8'))
                except UnicodeError:
                    offered[linked] = None
            if offered[linked] is not None and fragment not in offered[linked]:
                errors.append(f"{name}: broken local anchor: {target}")
    if errors:
        raise ValueError("\n".join(errors))
    print("PASS: formatting, local link targets, local anchors, tables and conflict markers")
    print("NOT RUN: external link availability (offline gate)")


FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ATX_RE = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
SETEXT_RE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
BLOCK_START_RE = re.compile(r"^ {0,3}(?:#|>|\||[-*+] |\d+[.)] |(?:`{3,}|~{3,}))")
TABLE_DELIMITER_RE = re.compile(r"^ {0,3}\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
HTML_ANCHOR_RE = re.compile(r"""<[a-zA-Z][^>]*?\s(?:id|name)=["']([^"']+)["']""")
THEMATIC_BREAK_RE = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
# Blockquote markers and one list-item marker in front of a heading.
CONTAINER_PREFIX_RE = re.compile(r"^(?: {0,3}>[ \t]?)*(?: {0,3}(?:[-*+]|\d{1,9}[.)])[ \t]{1,4})?")
# A backslash escape or a code span, whichever starts first. A span stays inside
# one paragraph and closes on a backtick run of the same length.
ESCAPE_OR_CODE_RE = re.compile(r"\\([!-/:-@\[-`{-~])|(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\2(?!`)", re.DOTALL)
ESCAPE_RE = re.compile(r"\\([!-/:-@\[-`{-~])")
PUNCT = r"[!-/:-@\[-`{-~]"
ESC = r"\\" + PUNCT
LONE = r"\\(?!" + PUNCT + ")"  # a backslash before anything else is a plain character
# Every destination form consumes a backslash escape before it looks for a terminator.
ANGLE = r"<((?:" + ESC + r"|[^<>\\\n]|" + LONE + r")*)>"
BARE = r"((?!<)(?:" + ESC + r"|[^\s\\]|" + LONE + r")+)"
INLINE_BARE = r"((?!<)(?:" + ESC + r"|[^\s)\\]|" + LONE + r")+)"
# A backslash escape is consumed first, so an escaped bracket never opens a link.
INLINE_LINK_RE = re.compile(
    ESC + r"|(?<!!)\[(?:\\.|[^\]\\])*\]\((?:" + ANGLE + "|" + INLINE_BARE + r")(?:\s[^)]*)?\)", re.DOTALL)
DEFINITION_RE = re.compile(
    r"^( {0,3})\[(?!\^)[^\]\n]+\]:([ \t]*)(?:" + ANGLE + "|" + BARE + ")", re.MULTILINE)
ENTITY_RE = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")


def blank_comments(line, inside):
    """Blank HTML comment text in one line; report whether a comment is still open.

    The result has the length of the line: comment characters become spaces and
    nothing is deleted. Outside a comment, a code span or backslash escape that
    starts before a "<!--" hides it: that text is literal. A span is recognised
    when it opens and closes on this line.
    """
    kept = []
    position = 0
    while True:
        if inside:
            end = line.find("-->", position)
            if end < 0:
                kept.append(" " * (len(line) - position))
                return "".join(kept), True
            kept.append(" " * (end + 3 - position))
            position, inside = end + 3, False
        else:
            start = line.find("<!--", position)
            literal = next((found for found in ESCAPE_OR_CODE_RE.finditer(line, position)
                            if found.end() > start >= 0 and found.start() <= start), None)
            if literal:
                kept.append(line[position:literal.end()])
                position = literal.end()
                continue
            if start < 0:
                kept.append(line[position:])
                return "".join(kept), False
            kept.append(line[position:start] + " " * 4)
            position, inside = start + 4, True


def blank_lines(content):
    """Every line with fenced code and HTML comments blanked to spaces of equal length.

    One left-to-right pass in document order: a fence marker inside a comment is
    comment text, and a comment marker inside a fence is code. Invariant A:
    excluded text is replaced, never deleted, so no step can join the text on
    both sides of it, and line count, line lengths and columns hold. Lines are
    split on "\\n" only, so joining them again restores the exact length.
    """
    fence = None
    comment = False
    lines = []
    for line in content.split("\n"):
        match = None if comment else FENCE_RE.match(line)
        if fence:
            # A closing fence uses the same character, is at least as long and has no text.
            if (match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence)
                    and not line.strip().strip(fence[0])):
                fence = None
            lines.append(" " * len(line))
        elif match and not (match.group(1)[0] == "`" and "`" in line[match.end():]):
            fence = match.group(1)
            lines.append(" " * len(line))
        else:
            line, comment = blank_comments(line, comment)
            lines.append(line)
    return lines


def without_code(text):
    """Blank code spans with spaces of equal length; backslash escapes stay as written.

    A span is replaced, never deleted: deleting it would join the text on both
    sides, so "[x]`c`(#a)" would turn into a link. Newlines stay, so columns and
    line numbers hold.
    """
    return ESCAPE_OR_CODE_RE.sub(
        lambda found: found.group(0) if found.group(1) else re.sub(r"[^\n]", " ", found.group(0)), text)


def masked_text(content):
    """The text with fenced code, HTML comments and code spans blanked; same length, same newlines."""
    return without_code("\n".join(blank_lines(content)))


def prose_lines(content):
    """Lines for block-level checks: blank where excluded, one marker where a comment starts the line.

    A line that begins with an HTML comment starts an HTML block, so it is not a
    heading, rule or table row. Its leading blanks would otherwise read as
    indentation, so the first one becomes a NUL, a character no block pattern
    matches. A fully blank line stays blank and ends the paragraph or table
    around it.
    """
    lines = []
    for masked, original in zip(blank_lines(content), content.split("\n")):
        lead = len(masked) - len(masked.lstrip(" "))
        if masked.strip() and original[:lead] != masked[:lead]:
            masked = "\0" + masked[1:]
        lines.append(masked)
    return lines


def intact(content, masked, start, end):
    """True when no character of content[start:end + 1] was blanked.

    The extra character is the one after the span: a destination that a blanked
    code span or comment cuts short is not a destination, so it is not a link.
    """
    return content[start:end + 1] == masked[start:end + 1]


def link_targets(content, *, inline_only=False):
    """Targets of inline links and reference definitions outside excluded text, escapes decoded.

    Both run on the masked text. A destination, and the character after it, must
    be untouched by masking, as must the indent and the gap of a definition.
    """
    masked = masked_text(content)
    targets = []
    for found in INLINE_LINK_RE.finditer(masked):
        if inline_only:
            start = content.rfind("\n", 0, found.start()) + 1
            prefix = content[start:found.start()].expandtabs(4)
            # Consume quotes once, without ambiguous runs of optional spaces.
            rest = re.sub(r"^(?: {0,3}>)+ ?", "", prefix)
            if rest.startswith("    ") or re.match(r"^ {0,3}(?:[-+*]|[0-9]{1,9}[.)]) {5}", rest):
                continue
        group = 1 if found.group(1) is not None else 2
        target = found.group(group)
        if target and intact(content, masked, found.start(group), found.end(group)):
            targets.append(ESCAPE_RE.sub(r"\1", target))
    if inline_only:
        return targets
    for found in DEFINITION_RE.finditer(masked):
        group = 3 if found.group(3) is not None else 4
        if (intact(content, masked, found.start(), found.end(1) - 1)
                and intact(content, masked, found.start(2), found.end())):
            targets.append(ESCAPE_RE.sub(r"\1", found.group(group)))
    return targets


def github_slug(text):
    """GitHub section-link slug: rendered text, lower case, punctuation dropped, spaces to hyphens."""
    literal = []

    def keep(value):
        literal.append(value)
        return f"\0{len(literal) - 1}\0"

    def protect(found):
        # Escapes and code spans are literal text: no markup, no entities.
        if found.group(1):
            return keep(found.group(1))
        body = found.group(3).replace("\n", " ")
        if body.startswith(" ") and body.endswith(" ") and body.strip():
            body = body[1:-1]
        return keep(body)

    text = ESCAPE_OR_CODE_RE.sub(protect, text.replace("\0", "").strip())
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # an image has no text
    text = re.sub(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])", r"\1", text)
    text = re.sub(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*)>", r"\1", text)
    text = re.sub(r"</?[A-Za-z][^>]*>|<!--.*?-->", "", text)
    text = re.sub(r"(?<!\w)(__|_)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)
    text = ENTITY_RE.sub(lambda found: html.unescape(found.group(0)), text)
    text = re.sub(r"\0(\d+)\0", lambda found: literal[int(found.group(1))], text)
    kept = [char for char in text.lower()
            if char in "- " or unicodedata.category(char)[0] in "LMN" or unicodedata.category(char) == "Pc"]
    return "".join(kept).replace(" ", "-")


def anchors(content):
    """Every fragment a Markdown file offers: heading slugs (with -N repeats) and HTML ids.

    Block structure comes from the blanked lines; the heading text is read from
    the original line, so a comment inside it is removed as rendered text, not
    as an exclusion.
    """
    found = {"top"}
    used = {}
    previous_view = previous_text = ""
    for view, text in zip(prose_lines(content), content.split("\n")):
        heading = None
        # A blank line, or one that starts with a comment, is no heading or underline.
        structural = bool(view.strip()) and not view.startswith("\0")
        atx = ATX_RE.match(text[CONTAINER_PREFIX_RE.match(text).end():]) if structural else None
        if atx:
            heading = atx.group(1) or ""
        elif (structural and SETEXT_RE.match(text) and previous_view.strip()
              and not previous_view.startswith("\0") and not BLOCK_START_RE.match(previous_view)):
            heading = previous_text
        previous_view, previous_text = view, text
        found.update(HTML_ANCHOR_RE.findall(without_code(view)))
        if heading is None:
            continue
        base = github_slug(heading)
        slug = base
        while slug in used:
            used[base] += 1
            slug = f"{base}-{used[base]}"
        used.setdefault(slug, 0)
        found.add(slug)
    return found


def table_width(row):
    """Cells in a table row: edge pipes optional, escaped pipes do not split."""
    row = row.strip()
    row = row[1:] if row.startswith("|") else row
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return len(re.split(r"(?<!\\)\|", row))


def table_errors(content):
    """Name each pipe row that is not part of a table (header, delimiter row, then rows)."""
    errors = []
    lines = prose_lines(content)
    in_table = False
    for index, line in enumerate(lines):
        number = index + 1
        if not line.strip():
            in_table = False
            continue
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if (not in_table and "|" in line and TABLE_DELIMITER_RE.match(following) and "-" in following
                and table_width(line) == table_width(following)):
            in_table = True
            continue
        if re.match(r"^ {0,3}\|", line):
            if not in_table:
                errors.append(f"{number}: table row outside a table")
        elif in_table and (BLOCK_START_RE.match(line) or THEMATIC_BREAK_RE.match(line)):
            in_table = False
    return errors


def tested_tips(environ):
    """The two tips a pull request run tests, or None without an event context.

    GitHub builds the commit CI checks out for a pull request, so its own
    subject is generated rather than written; the lint reads the target history
    and the pull request's own commits instead of looking at `HEAD` (ADR 0059).
    """
    base = environ.get("TESTED_BASE") or None
    head = environ.get("TESTED_HEAD") or None
    if base is None and head is None:
        return None
    if base is None or head is None:
        raise ValueError("TESTED_BASE and TESTED_HEAD must be set together")
    for name, value in (("TESTED_BASE", base), ("TESTED_HEAD", head)):
        if not COMMIT_ID.fullmatch(value):
            raise ValueError(name + " is not a commit id")
    return base, head


def git_output(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                          encoding='utf-8').stdout


def history(root=None, environ=None):
    """Lint the tested commits, then record the base, head and tree that ran.

    `make merge` refuses unless a successful run recorded the base tip, the
    reviewed head and the tree the merge produces (ADR 0059), so the record is
    printed in a fixed, machine-readable form on every run. Event tips are only
    recorded when the checked-out commit is GitHub's merge of exactly those two,
    so a run cannot name a base and head it never tested. The root defaults to
    the module ROOT at call time, so a patched ROOT is honoured.
    """
    if root is None:
        root = ROOT
    environ = os.environ if environ is None else environ
    tips = tested_tips(environ)
    probe = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True)
    if probe.returncode:
        print("NOT RUN: commit history lint (unborn branch); commit-msg hook covers first commit")
        return
    head = git_output(root, "rev-parse", "--verify", "HEAD").strip()
    if tips is not None:
        parents = git_output(root, "log", "--format=%P", "-1", head).split()
        if parents != list(tips):
            raise ValueError("the checked-out commit is not the merge of "
                             "TESTED_BASE and TESTED_HEAD")
    tested_base, tested_head = (head, head) if tips is None else tips
    subjects = git_output(root, "log", "--format=%s", tested_base, tested_head).splitlines()
    if not all(valid(s) for s in subjects):
        raise ValueError("commit history contains a non-Conventional subject")
    tree = git_output(root, "rev-parse", "--verify", "HEAD^{tree}").strip()
    for value in (tested_base, tested_head, tree):
        if not COMMIT_ID.fullmatch(value):
            raise ValueError("cannot read the tested base, head and tree")
    print("tested-base: " + tested_base)
    print("tested-head: " + tested_head)
    print("tested-tree: " + tree)
    print("PASS: Conventional Commit history")


def stages(files, config, *, pre_push=False):
    """Run the stages the consumer gate and the root-only development gate share."""
    if config["maturity"] != 1:
        raise ValueError("NOT RUN: higher-level gates not implemented; refusing readiness claim")
    if config.get("visibility") not in {"public", "private"}:
        raise ValueError("visibility must be answered")
    required_ignores()
    structure(files)
    adr_check(ROOT, config, files)
    instruction_check(ROOT, files)
    warn_ignored(ROOT)
    # Metadata first: its fix line names the cause when a value such as
    # Inkscape's software note in a PNG would also trip tier 3.
    # Pre-push already checked the pushed blobs. Its gate still checks the worktree.
    metadata_check(ROOT, files, config, index=not pre_push)
    scan(ROOT, pattern_path(ROOT), files, config)
    history()


def main(*, pre_push=False):
    """The consumer gate: confirmed kickoff answers, then the fixed checks.

    No development mode lives here. The template source runs the root-only
    tools/dev_check.py instead, so a copy that happens to hold a fixed-tree file
    such as template/manifest.json can never select other stages.
    """
    files = source_files(ROOT)
    config = json.loads((ROOT / "project.json").read_text(encoding='utf-8'))
    # A generated repository confirms its kickoff answers in project.json.
    validate(config)
    stages(files, config, pre_push=pre_push)
    subprocess.run([sys.executable, "tools/catalogue.py", "--check"], cwd=ROOT, check=True)
    tailored = ROOT / "tools/project_checks.py"
    if not tailored.is_file():
        raise ValueError("language/content checks NOT RUN: tools/project_checks.py is missing")
    subprocess.run([sys.executable, str(tailored)], cwd=ROOT, check=True)
    print("PASS: make check at maturity 1; levels 2/3 inactive")


if __name__ == "__main__":
    try:
        args = sys.argv[1:]
        if any(arg != "--pre-push" for arg in args) or len(set(args)) != len(args):
            raise ValueError("usage: check.py [--pre-push]")
        main(pre_push="--pre-push" in args)
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}")
        sys.exit(1)
