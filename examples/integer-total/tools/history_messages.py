"""PRIV-001: scan only message bodies in private scratch files, never Git identities."""
import os
import subprocess
import tempfile
from pathlib import Path

from scanner import (check_personal_ignores, command, environment, executable, findings,
                     history_log_options, object_id)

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


def message_body(root, kind, oid):
    body = raw_object(root, kind, oid).split(b'\n\n', 1)[1]
    try:
        body.decode('utf-8')
    except UnicodeError:
        raise ValueError('history messages NOT RUN: message is not UTF-8') from None
    if b'\0' in body:
        raise ValueError('history messages NOT RUN: message contains binary text')
    return body


def scan(root, scopes, updates, personal_config):
    with tempfile.TemporaryDirectory(prefix='history-messages-') as directory:
        scratch = Path(directory)
        target = scratch/'messages'; target.mkdir(mode=0o700)
        index = {}
        for kind, oid in message_objects(root, scopes, updates):
            body = message_body(root, kind, oid)
            name = kind+'-message/'+oid
            path = target/name; path.parent.mkdir(mode=0o700, exist_ok=True)
            fd = os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
            with os.fdopen(fd,'wb') as stream:
                stream.write(body)
            index[name] = (kind, oid, max(1,body.count(b'\n') + int(not body.endswith(b'\n'))))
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
                if rules is None:
                    args += ['--gitleaks-ignore-path',str(root)]
                result = subprocess.run(args,cwd=target,env=environment(),capture_output=True)
                findings(result,target,tier,messages=index)
                print(f'PASS: tier {tier} commit and tag message bodies')
            except OSError:
                failures.append(f'tier {tier} messages NOT RUN: required file or command unavailable')
            except ValueError as error:
                failures.append(str(error))
        if failures:
            raise ValueError('; '.join(failures))
