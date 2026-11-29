"""PRIV-001: scan only message bodies in private scratch files, never Git identities."""
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

from scanner import (PADDING_LINE as PADDING, check_personal_ignores, command, environment,
                     executable, findings,
                     history_log_options, object_id)

MAX_OBJECT_BYTES = 8 * 1024 * 1024


class MessageFailures(ValueError):
    """Preserve individual failures for the caller's single diagnostic summary."""
    def __init__(self, failures):
        self.failures = failures
        super().__init__('; '.join(failures))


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


class GitObjects:
    """One isolated reader; ask for size/type before requesting any object body."""
    def __init__(self, root):
        self.process = subprocess.Popen(['git','cat-file','--batch-command'], cwd=root,
                                        env=environment(), stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        # Kill on refusal: do not drain a body whose declared size was rejected.
        failed = False
        if kind is not None:
            try:
                self.process.kill()
            except OSError:
                failed = True
        for stream in (self.process.stdin, self.process.stdout):
            try:
                stream.close()
            except OSError:
                failed = True
        status = self.process.wait()
        if kind is None and (status or failed):
            raise ValueError('history messages NOT RUN: Git batch reader failed')

    def header(self, action, oid):
        if not object_id(oid):
            raise ValueError('history messages NOT RUN: invalid object ID')
        try:
            self.process.stdin.write(action+b' '+oid.encode('ascii')+b'\n')
            self.process.stdin.flush()
            fields = self.process.stdout.readline(160).split()
        except OSError:
            raise ValueError('history messages NOT RUN: Git batch reader failed') from None
        if (len(fields) != 3 or fields[0] != oid.encode('ascii')
                or fields[1] not in (b'commit',b'tag',b'blob',b'tree') or not fields[2].isdigit()):
            raise ValueError('history messages NOT RUN: Git object or batch command unavailable')
        return fields[1].decode('ascii'), int(fields[2])

    def info(self, oid):
        return self.header(b'info',oid)

    def read(self, kind, oid, metadata=None):
        actual, size = metadata if metadata is not None else self.info(oid)
        if size > MAX_OBJECT_BYTES:
            raise ValueError('history messages NOT RUN: Git message object exceeds supported size')
        if actual != kind or kind not in ('commit','tag'):
            raise ValueError('history messages NOT RUN: invalid Git message object type')
        if self.header(b'contents',oid) != (actual,size):
            raise ValueError('history messages NOT RUN: inconsistent Git object metadata')
        raw = self.process.stdout.read(size)
        if len(raw) != size or self.process.stdout.read(1) != b'\n' or b'\n\n' not in raw:
            raise ValueError('history messages NOT RUN: invalid Git message object')
        return raw


def message_objects(root, scopes, updates, objects):
    commits = set()
    for scope in scopes:
        history_log_options(scope)  # Validate every revision before Git sees it.
        commits.update(ids(git(root, 'rev-list', *(('--all',) if scope is None else scope), '--')))
    for oid in sorted(commits):
        yield 'commit', oid, objects.read('commit',oid)
    candidates = [local for local, remote in updates] if updates is not None else []
    if updates is None or any(set(remote) == {'0'} for local, remote in updates):
        candidates += ids(git(root, 'for-each-ref', '--format=%(objectname)'))
    seen = set(commits)
    for candidate in candidates:
        while candidate not in seen:
            seen.add(candidate)
            metadata = objects.info(candidate)
            if metadata[0] != 'tag':
                break
            raw = objects.read('tag',candidate,metadata)
            header, _body = raw.split(b'\n\n',1)
            targets = [line[7:] for line in header.splitlines() if line.startswith(b'object ')]
            if len(targets) != 1:
                raise ValueError('history messages NOT RUN: invalid tag header')
            target = ids(targets[0])
            if len(target) != 1:
                raise ValueError('history messages NOT RUN: invalid tag target')
            yield 'tag', candidate, raw
            candidate = target[0]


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
    with GitObjects(root) as objects:
        return decoded_body(objects.read(kind,oid))


def object_messages(kind, raw):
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
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('history messages NOT RUN: ignore file unavailable or not regular')
        except (OSError, ValueError):
            os.close(fd)
            raise
        with os.fdopen(fd, encoding='utf-8') as stream:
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
                and re.fullmatch(r'[1-9][0-9]*', fields[2])):
            fields[2] = str(int(fields[2])+1)
            for name in aliases[fields[0].replace('\\','/')]:
                translated.append(':'.join([name,*fields[1:]]))
    fd = os.open(destination, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    with os.fdopen(fd,'w', encoding='utf-8') as stream:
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


def write_messages(root, scopes, updates, objects, target, index):
    for kind, oid, raw in message_objects(root, scopes, updates, objects):
        for ordinal, (message_kind, body) in enumerate(object_messages(kind,raw)):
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
                # ISO 9660 is sniffed at a deep offset, without a byte-zero signature.
                padding = PADDING
                if body[32769-len(padding):32774-len(padding)] == b'CD001':
                    padding = b' '+padding
                stream.write(padding+body)
            index[name] = (message_kind, oid, max(1,body.count(b'\n') + int(not body.endswith(b'\n'))))


def scan(root, scopes, updates, personal_config):
    with tempfile.TemporaryDirectory(prefix='history-messages-') as directory:
        scratch = Path(directory)
        target = scratch/'messages'; target.mkdir(mode=0o700)
        index = {}
        with GitObjects(root) as objects:
            write_messages(root, scopes, updates, objects, target, index)
        failures = []
        for tier, rules in ((1,None),(2,personal_config)):
            try:
                if rules is not None:
                    check_personal_ignores(root)
                    check_personal_ignores(target)
                    config = scratch/'personal.toml'
                    fd = os.open(config, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
                    with os.fdopen(fd,'w', encoding='utf-8') as stream:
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
            raise MessageFailures(failures)
