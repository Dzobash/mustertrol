"""PRIV-001: scan only message bodies in private scratch files, never Git identities."""
import json
import os
import stat
import subprocess
import tempfile
from pathlib import Path

from scanner import (check_personal_ignores, command, environment, executable, findings,
                     history_log_options, object_id)

PADDING = b' ' * 511 + b'\n'
MAX_OBJECT_BYTES = 8 * 1024 * 1024


def git(root, *args):
    result = subprocess.run(['git', *args], cwd=root, env=environment(), capture_output=True)
    if result.returncode:
        raise ValueError('history messages NOT RUN: Git object or scope unavailable')
    return result.stdout


def ids(data):
    try:
        values = data.decode('ascii').splitlines()
    except UnicodeError:
        raise ValueError('history messages NOT RUN: invalid object list') from None
    if any(not object_id(value) for value in values):
        raise ValueError('history messages NOT RUN: invalid object list')
    return values


def message_objects(root, scopes, updates):
    commits = set()
    for scope in scopes:
        history_log_options(scope)  # Validate every revision before Git sees it.
        commits.update(ids(git(root, 'rev-list', *(('--all',) if scope is None else scope), '--')))
    for oid in sorted(commits):
        yield 'commit', oid
    # Creation scans include every local tag, not only refs/tags; updates include
    # the actual pushed objects. Follow tag-of-tag chains without scanning headers.
    candidates = [local for local, remote in updates] if updates is not None else []
    if updates is None or any(set(remote) == {'0'} for local, remote in updates):
        candidates += ids(git(root, 'for-each-ref', '--format=%(objectname)'))
    seen = set()
    for candidate in candidates:
        while candidate not in seen:
            if not object_id(candidate):
                raise ValueError('history messages NOT RUN: invalid tag object ID')
            seen.add(candidate)
            kind = git(root, 'cat-file', '-t', candidate).strip()
            if kind != b'tag':
                break
            header, _body = raw_object(root, 'tag', candidate).split(b'\n\n', 1)
            targets = [line[7:] for line in header.splitlines() if line.startswith(b'object ')]
            if len(targets) != 1:
                raise ValueError('history messages NOT RUN: invalid tag header')
            target = ids(targets[0])
            if len(target) != 1:
                raise ValueError('history messages NOT RUN: invalid tag target')
            yield 'tag', candidate
            candidate = target[0]


def raw_object(root, kind, oid):
    size = git(root, 'cat-file', '-s', oid).strip()
    if not size.isdigit() or int(size) > MAX_OBJECT_BYTES:
        raise ValueError('history messages NOT RUN: Git message object exceeds supported size')
    raw = git(root, 'cat-file', kind, oid)
    if b'\n\n' not in raw:
        raise ValueError('history messages NOT RUN: invalid Git message object')
    return raw


def decoded_body(raw):
    if b'\n\n' not in raw:
        raise ValueError('history messages NOT RUN: invalid Git message object')
    header, body = raw.split(b'\n\n', 1)
    for line in header.split(b'\n'):
        if line.startswith(b'encoding ') and line[9:].lower() not in (b'utf-8',b'utf8'):
            raise ValueError('history messages NOT RUN: unsupported message encoding')
    try:
        body.decode('utf-8')
    except UnicodeError:
        raise ValueError('history messages NOT RUN: message is not UTF-8') from None
    if b'\0' in body:
        raise ValueError('history messages NOT RUN: message contains binary text')
    return body


def message_body(root, kind, oid):
    return decoded_body(raw_object(root,kind,oid))


def object_messages(root, kind, oid):
    raw = raw_object(root,kind,oid)
    yield kind, decoded_body(raw)
    if kind == 'commit':
        lines = iter(raw.split(b'\n\n',1)[0].split(b'\n'))
        pending = next(lines,None)
        while pending is not None:
            if not pending.startswith(b'mergetag '):
                pending = next(lines,None)
                continue
            embedded = [pending[len(b'mergetag '):]]
            pending = next(lines,None)
            while pending is not None and pending.startswith(b' '):
                embedded.append(pending[1:])
                pending = next(lines,None)
            yield 'mergetag', decoded_body(b'\n'.join(embedded))


def translated_ignores(root, destination, index):
    # Match upstream's preferred basename, but never write into the repository.
    content = ''
    for basename in ('.betterleaksignore', '.gitleaksignore'):
        try:
            fd = os.open(root/basename, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        with os.fdopen(fd) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('history messages NOT RUN: ignore file unavailable or not regular')
            try:
                content = stream.read()
            except UnicodeError:
                raise ValueError('history messages NOT RUN: ignore file cannot be parsed safely') from None
        break
    aliases = {}
    for name, (kind, oid, _lines) in index.items():
        aliases.setdefault(kind+'-message/'+oid,[]).append(name)
    translated = []
    for entry in content.splitlines():
        fields = entry.strip().split(':')
        if (len(fields) == 3 and fields[0].replace('\\','/') in aliases
                and fields[2].isascii() and fields[2].isdigit() and int(fields[2]) >= 1):
            fields[2] = str(int(fields[2])+1)
            for name in aliases[fields[0].replace('\\','/')]:
                translated.append(':'.join([name,*fields[1:]]))
        else:
            translated.append(entry)
    fd = os.open(destination, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    with os.fdopen(fd,'w') as stream:
        stream.write('\n'.join(translated)+'\n')
    return destination


def unpad_report(result, tier):
    try:
        report = json.loads(result.stdout)
        if not isinstance(report, list):
            raise ValueError
        for item in report:
            for field in ('StartLine', 'EndLine'):
                if field == 'EndLine' and field not in item:
                    continue
                line = item[field]
                if type(line) is not int or line <= 1:
                    raise ValueError
                item[field] = line-1
    except (ValueError, TypeError, KeyError):
        raise ValueError(f'tier {tier} NOT RUN: scanner execution or report error (diagnostics withheld)') from None
    return subprocess.CompletedProcess(result.args, result.returncode, json.dumps(report), result.stderr)


def scan(root, scopes, updates, personal_config):
    with tempfile.TemporaryDirectory(prefix='history-messages-') as directory:
        scratch = Path(directory)
        target = scratch/'messages'; target.mkdir(mode=0o700)
        index = {}
        for kind, oid in message_objects(root, scopes, updates):
            for ordinal, (message_kind, body) in enumerate(object_messages(root,kind,oid)):
                name = message_kind+'-message/'+oid
                if message_kind == 'mergetag':
                    name += '/'+str(ordinal)
                path = target/name
                parent = target
                for part in Path(name).parts[:-1]:
                    parent /= part
                    parent.mkdir(mode=0o700, exist_ok=True)
                fd = os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
                with os.fdopen(fd,'wb') as stream:
                    stream.write(PADDING+body)
                index[name] = (message_kind, oid, max(1,body.count(b'\n') + int(not body.endswith(b'\n'))))
        failures = []
        for tier, rules in ((1,None),(2,personal_config)):
            try:
                if rules is not None:
                    check_personal_ignores(root)
                    check_personal_ignores(target)
                    config = scratch/'personal.toml'
                    fd = os.open(config, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
                    with os.fdopen(fd,'w') as stream:
                        stream.write(rules)
                else:
                    config = None
                args = command(executable(root,tier=tier), '.', personal_config=config)
                if rules is not None and '--ignore-gitleaks-allow' not in args:
                    args.append('--ignore-gitleaks-allow')
                if rules is None:
                    args += ['--gitleaks-ignore-path',str(translated_ignores(root,scratch/'secret.ignore',index))]
                result = subprocess.run(args,cwd=target,env=environment(),capture_output=True)
                findings(unpad_report(result,tier),target,tier,messages=index)
                print(f'PASS: tier {tier} commit, tag and mergetag message bodies')
            except OSError:
                failures.append(f'tier {tier} messages NOT RUN: required file or command unavailable')
            except ValueError as error:
                failures.append(str(error))
        if failures:
            raise ValueError('; '.join(failures))
