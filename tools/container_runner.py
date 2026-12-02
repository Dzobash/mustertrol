"""CONT-001..006, ADR 0026: fixed rootless operations, host proof, local ledger.

The public shell entry clears the environment before Python starts. No engine,
extra arguments, host paths or command text are accepted from the caller.
"""
import datetime
import fcntl
import hashlib
import json
import os
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CGROUP = Path('/sys/fs/cgroup')
PROC = Path('/proc')
LIMITS = {'memory.max': '536870912', 'memory.swap.max': '0', 'pids.max': '256'}


def require(condition, message):
    """CONT-001: refusal is final; no weaker execution path (ADR 0026)."""
    if not condition:
        raise ValueError(message)


def plain(value, expression):
    """CONT-001: data cannot become a flag, path or shell program (ADR 0026)."""
    return re.fullmatch(expression, value) is not None


def safe_path(path, directory=False):
    """CONT-005: never follow a ledger/workspace link (ADR 0026)."""
    require(not path.is_symlink(), 'linked runner path refused')
    if path.exists():
        require(path.is_dir() if directory else path.is_file(), 'wrong runner path type')
        if not directory:
            require(path.stat().st_nlink == 1, 'hard-linked runner file refused')


def environment(root):
    """CONT-001: derive only required host runtime values (ADR 0026)."""
    return {
        'PATH': '/usr/bin:/bin', 'HOME': pwd.getpwuid(os.getuid()).pw_dir,
        'XDG_RUNTIME_DIR': f'/run/user/{os.getuid()}',
        'CONTAINERS_CONF': str(root / 'containers/containers.conf'),
        'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
        'GIT_CONFIG_COUNT': '2', 'GIT_CONFIG_KEY_0': 'core.fsmonitor',
        'GIT_CONFIG_VALUE_0': 'false', 'GIT_CONFIG_KEY_1': 'core.hooksPath',
        'GIT_CONFIG_VALUE_1': '/dev/null', 'GIT_OPTIONAL_LOCKS': '0',
        'GIT_TERMINAL_PROMPT': '0', 'GIT_ASKPASS': '/bin/false',
        'GIT_SSH_COMMAND': '/bin/false', 'GIT_ALLOW_PROTOCOL': '',
    }


class Runner:
    """CONT-001: sole owner of engine arguments and subprocesses (ADR 0026)."""
    def __init__(self, root=ROOT):
        self.root = root
        self.env = environment(root)

    def call(self, args, capture=False):
        """CONT-001: argv only, fixed environment, never a shell (ADR 0026)."""
        return subprocess.run([str(arg) for arg in args], cwd=self.root,
                              env=self.env, check=True, encoding='utf-8',
                              stdout=subprocess.PIPE if capture else None).stdout

    def git(self, *args):
        """CONT-004: local metadata only, no transports (ADR 0026)."""
        return self.call(['/usr/bin/git', *args], capture=True).strip()

    def engine(self, work, *args, capture=False, build=False, nice=False):
        """CONT-001/002: no user defaults, hooks, auth or proxy (ADR 0026)."""
        command = ['/usr/bin/podman', '--remote=false',
                   '--default-mounts-file=/dev/null', f'--hooks-dir={self.root}/containers/empty-hooks']
        if build:
            command.append('--cgroup-manager=cgroupfs')
        if nice:
            command = ['/usr/bin/nice', '-n', '10', *command]
        return self.call([*command, *args], capture=capture)


def files_under(root):
    """CONT-001/004: hash regular recipe files only (ADR 0026)."""
    require(root.is_dir() and not root.is_symlink(), 'missing or linked recipe directory')
    result = []
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'recipe symlinks refused')
        if path.is_dir():
            continue
        require(stat.S_ISREG(path.stat().st_mode), 'recipe special files refused')
        result.append(path)
    return result


def pinned_bases(path):
    """CONT-001/002: accept digest bases or previously declared stages only."""
    stages = set()
    count = 0
    pending = ''
    for line in path.read_text(encoding='utf-8').splitlines():
        stripped = line.strip()
        # Alternate parser frontends/escape rules are outside this runner's grammar.
        require(not re.match(r'#\s*(syntax|escape)\s*=', stripped, re.IGNORECASE),
                'Containerfile parser directives refused')
        if not stripped or stripped.startswith('#'):
            continue
        pending += stripped
        if pending.endswith('\\'):
            pending = pending[:-1]
            continue
        parts = pending.split()
        pending = ''
        if parts[0].upper() != 'FROM':
            continue
        require(len(parts) == 2 or (len(parts) == 4 and parts[2].upper() == 'AS'
                and plain(parts[3], r'[a-zA-Z][a-zA-Z0-9_-]*')),
                'unsupported FROM syntax; require a digest or earlier stage')
        base = parts[1]
        require(base.lower() in stages or plain(
            base, r'[a-zA-Z0-9][a-zA-Z0-9./:_-]*@sha256:[a-fA-F0-9]{64}'),
            'FROM must use a sha256 digest or earlier stage')
        if len(parts) == 4:
            stages.add(parts[3].lower())
        count += 1
    require(not pending and count > 0, 'Containerfile needs complete pinned FROM instructions')


def validate_bases(root, recipe_file):
    """CONT-002: check probe and recipe before any engine operation."""
    pinned_bases(root / 'containers/probe.Containerfile')
    pinned_bases(recipe_file)


def recipe_inputs(folder):
    """CONT-004: reserve the enforcement archive namespace before hashing/copying."""
    inputs = {}
    for path in files_under(folder):
        name = path.relative_to(folder).as_posix()
        require(name != '_runner' and not name.startswith('_runner/'),
                'recipe path uses reserved _runner namespace')
        inputs[name] = path.read_bytes()
    return inputs


def recipe_hash(root, recipe):
    """CONT-004: changing recipe or enforcement invalidates images (ADR 0026)."""
    for name in ('containers', 'containers/recipes', 'containers/empty-hooks', 'tools'):
        safe_path(root / name, directory=True)
    require([p.name for p in files_under(root / 'containers/empty-hooks')] == ['.keep'],
            'OCI hooks directory must stay empty')
    folder = root / 'containers/recipes' / recipe
    inputs = list(recipe_inputs(folder).items())
    require({'Containerfile', 'commands.sh'} <= {name for name, _ in inputs},
            'recipe needs Containerfile and commands.sh')
    for name in ('tools/container-run', 'tools/container_runner.py',
                 'containers/containers.conf', 'containers/probe.Containerfile', 'containers/probe.sh',
                 'containers/empty-hooks/.keep'):
        path = root / name
        safe_path(path)
        inputs.append((name, path.read_bytes()))
    validate_bases(root, folder / 'Containerfile')
    digest = hashlib.sha256()
    for name, data in inputs:
        digest.update(name.encode() + b'\0' + str(len(data)).encode() + b'\0' + data)
    return digest.hexdigest()


def snapshot(root, recipe, digest):
    """CONT-004: retain exact content with no host paths in git (ADR 0026)."""
    parent = root / '.audit/recipes'
    safe_path(parent, directory=True)
    parent.mkdir(exist_ok=True)
    target = parent / digest
    safe_path(target, directory=True)
    source = root / 'containers/recipes' / recipe
    expected = recipe_inputs(source)
    # The probe and runner are also part of the hash and the archived recipe.
    for name in ('tools/container-run', 'tools/container_runner.py',
                 'containers/containers.conf', 'containers/probe.Containerfile', 'containers/probe.sh',
                 'containers/empty-hooks/.keep'):
        expected['_runner/' + name] = (root / name).read_bytes()
    if target.exists():
        actual = {p.relative_to(target).as_posix(): p.read_bytes() for p in files_under(target)}
        require(actual == expected, 'existing audit recipe differs from hash inputs')
    else:
        target.mkdir()
        for name, data in expected.items():
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    return target


def cgroup_path(text):
    """CONT-002/003: require a single v2 cgroup path (ADR 0026)."""
    lines = text.splitlines()
    require(len(lines) == 1 and lines[0].startswith('0::/'), 'cgroup v2 required')
    group = lines[0][3:]
    require(group != '/' and '..' not in group and '\n' not in group, 'invalid cgroup path')
    return group


def prove_limits(group, cgroups=CGROUP):
    """CONT-002/003: kernel evidence, never image-reported success (ADR 0026)."""
    base = cgroups / group.lstrip('/')
    for file, value in LIMITS.items():
        require((base / file).read_text(encoding='utf-8').strip() == value, f'kernel {file} proof failed')
    return base


def prove_runtime(pid, proc=PROC, cgroups=CGROUP):
    """CONT-003: prove stopped OCI process before any entrypoint (ADR 0026)."""
    require(plain(str(pid), r'[1-9][0-9]*'), 'initialized container has no host PID')
    folder = proc / str(pid)
    group = cgroup_path((folder / 'cgroup').read_text(encoding='utf-8'))
    prove_limits(group, cgroups)
    fields = (folder / 'stat').read_text(encoding='utf-8').rpartition(') ')[2].split()
    require(len(fields) > 16 and fields[16] == '10', 'runtime nice proof failed')
    interfaces = [line.split(':')[0].strip() for line in
                  (folder / 'net/dev').read_text(encoding='utf-8').splitlines()[2:]]
    require(interfaces == ['lo'], 'runtime network proof failed')
    mounts = [line.split() for line in (folder / 'mountinfo').read_text(encoding='utf-8').splitlines()]
    selected = [parts for parts in mounts if len(parts) > 6 and parts[4] == '/sys/fs/cgroup']
    require(len(selected) == 1 and 'ro' in selected[0][5].split(',')
            and ' - cgroup2 ' in ' '.join(selected[0]), 'runtime cgroup must be read-only')
    print('PASS: host-read runtime memory, swap, tasks, nice, network and cgroup mount', flush=True)


def build_worker(work, digest):
    """CONT-002: all builds share the limited scope ancestor (ADR 0026)."""
    runner = Runner()
    require(plain(work.name, r'run-[a-z0-9]{8}'), 'invalid build workspace')
    require(work.parent == ROOT / '.tmp', 'build workspace outside checkout')
    require(plain(digest, r'[a-f0-9]{64}'), 'invalid recipe digest')
    validate_bases(ROOT, ROOT / '.audit/recipes' / digest / 'Containerfile')
    group = cgroup_path((PROC / 'self/cgroup').read_text(encoding='utf-8'))
    require(group.endswith(f'/mustertrol-build-{work.name}.scope'), 'dedicated user scope required')
    base = prove_limits(group)
    supervisor = base / 'supervisor'
    supervisor.mkdir()
    (supervisor / 'cgroup.procs').write_text(str(os.getpid()), encoding='utf-8')
    (base / 'cgroup.subtree_control').write_text('+memory +pids', encoding='utf-8')
    certs = work / 'registry-certs'
    certs.mkdir()
    auth = work / 'registry-auth.json'
    auth.write_text('{"auths":{}}\n', encoding='utf-8')
    args = [f'--cgroup-parent={group}/build', '--memory=512m', '--memory-swap=512m',
            '--http-proxy=false', '--jobs=1', f'--authfile={auth}', f'--cert-dir={certs}',
            '--pull=missing', '--no-cache', '--layers=false']
    probe_id = work / 'probe.image'
    try:
        runner.engine(work, 'build', *args, '--cgroupns=host',
                      '--build-arg', f'EXPECTED_SCOPE={group}', '--iidfile', probe_id,
                      '--file', ROOT / 'containers/probe.Containerfile', ROOT / 'containers',
                      build=True, nice=True)
        probe = read_image(probe_id)
        runner.engine(work, 'image', 'rm', probe, build=True)
        probe_id.unlink()
        runner.engine(work, 'build', *args, '--cgroupns=private',
                      '--iidfile', work / 'recipe.image',
                      '--tag', f'localhost/mustertrol:{digest}',
                      '--file', ROOT / '.audit/recipes' / digest / 'Containerfile',
                      ROOT / '.audit/recipes' / digest, build=True, nice=True)
        read_image(work / 'recipe.image')
    finally:
        auth.unlink(missing_ok=True)
        certs.rmdir()


def read_image(path):
    """CONT-001: validate the entire immutable image ID (ADR 0026)."""
    text = path.read_text(encoding='utf-8')
    require(plain(text, r'sha256:[a-f0-9]{64}\n?'), 'invalid image ID')
    return text.rstrip('\n')


def create_args(root, work, container, image, digest):
    """CONT-001/003: two host mounts, no session or image environment (ADR 0026)."""
    return ['create', '--name', container, '--pull=never', '--network=none',
            '--memory=512m', '--memory-swap=512m', '--pids-limit=256',
            '--http-proxy=false', '--unsetenv-all', '--image-volume=ignore',
            '--systemd=false', '--cgroupns=private', '--read-only', '--cap-drop=ALL',
            '--security-opt=no-new-privileges', '--user=0:0', '--workdir=/work',
            '--env', 'PATH=/usr/bin:/bin', '--env', 'HOME=/work/home',
            '--mount', f'type=bind,src={root},dst=/src,ro=true',
            '--mount', f'type=bind,src={work},dst=/work,rw=true',
            '--entrypoint', '/bin/sh', image, f'/src/.audit/recipes/{digest}/commands.sh']


def prove_mounts(raw, root, work):
    """CONT-003: inherited host mounts fail before init (ADR 0026)."""
    data = json.loads(raw)
    require(isinstance(data, list) and len(data) == 1, 'invalid container inspection')
    mounts = data[0]['Mounts']
    actual = sorted((m['Source'], m['Destination'], m['RW'], m['Type']) for m in mounts)
    expected = sorted([(str(root), '/src', False, 'bind'), (str(work), '/work', True, 'bind')])
    require(actual == expected, 'unexpected container mounts')


def no_mounts_below(work, text):
    """CONT-005: same-filesystem bind mounts are not safe to remove (ADR 0026)."""
    for line in text.splitlines():
        parts = line.split()
        require(len(parts) >= 6, 'cannot parse host mount inventory')
        mount = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), parts[4])
        require(not (Path(mount) == work or work in Path(mount).parents),
                'workspace contains a mount; cleanup refused')


def audit(root, record):
    """CONT-004/005: one durable, privacy-safe line per attempted run (ADR 0026)."""
    safe_path(root / '.audit', directory=True)
    path = root / '.audit/runs.log'
    safe_path(path)
    flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, 'a', encoding='utf-8') as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode)
                and os.fstat(stream.fileno()).st_nlink == 1, 'ledger must be a regular, unlinked file')
        fcntl.flock(stream, fcntl.LOCK_EX)
        now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        line = ' '.join(f'{key}={value}' for key, value in record.items())
        require('\n' not in line and '\r' not in line, 'unsafe audit value')
        stream.write(f'{now} {line}\n')
        stream.flush()
        os.fsync(stream.fileno())


def transaction(runner, recipe, label, digest, work, source):
    """CONT-003..006: cleanup then audit, even on failed proof (ADR 0026)."""
    root = runner.root
    container = 'mustertrol-' + work.name
    record = dict(run=work.name, agent=label, **source, recipe=recipe, hash=digest,
                  image='none', jobs=1, result='FAIL', seconds=0)
    began = time.monotonic()
    log = root / '.audit/logs' / (work.name + '.log')
    created = False
    image = None
    success = False
    with log.open('x', encoding='utf-8') as output:
        saved = os.dup(1), os.dup(2)
        try:
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(output.fileno(), 1)
            os.dup2(output.fileno(), 2)
            validate_bases(root, root / 'containers/recipes' / recipe / 'Containerfile')
            available = re.search(r'^MemAvailable:\s+(\d+) kB$',
                                  (PROC / 'meminfo').read_text(encoding='utf-8'), re.MULTILINE)
            require(available and int(available[1]) >= 4194304 + 524288,
                    'cannot reserve 4 GiB for host plus 512 MiB for one run')
            require(os.getuid() != 0, 'rootless user required')
            rootless = runner.engine(work, 'info', '--format', '{{.Host.Security.Rootless}}', capture=True)
            require(rootless.strip() == 'true', 'Podman rootless proof failed')
            snapshot(root, recipe, digest)
            print(f'host {root} -> /src read-only; host {work} -> /work writable', flush=True)
            runner.call(['/usr/bin/systemd-run', '--user', '--scope',
                         f'--unit=mustertrol-build-{work.name}', '-p', 'Delegate=yes',
                         '-p', 'TasksMax=256', '-p', 'MemoryMax=512M', '-p', 'MemorySwapMax=0',
                         '/usr/bin/env', '-i', 'PATH=/usr/bin:/bin', '/usr/bin/python3', '-I',
                         root / 'tools/container_runner.py', '@build', work, digest])
            image = read_image(work / 'recipe.image')
            record['image'] = image
            created = True
            runner.engine(work, *create_args(root, work, container, image, digest), nice=True)
            prove_mounts(runner.engine(work, 'inspect', container, capture=True), root, work)
            runner.engine(work, 'init', container, nice=True)
            pid = runner.engine(work, 'inspect', '--format', '{{.State.Pid}}', container, capture=True).strip()
            prove_runtime(pid)
            runner.engine(work, 'start', '--attach', container, nice=True)
            code = runner.engine(work, 'inspect', '--format', '{{.State.ExitCode}}', container, capture=True)
            require(code.strip() == '0', 'recipe exit status failed')
            success = True
        except Exception as error:
            print(f'FAIL: {error}', flush=True)
        finally:
            try:
                if created:
                    runner.engine(work, 'rm', '--force', '--ignore', container)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                success = False
                print(f'FAIL: container cleanup: {error}', flush=True)
            try:
                # A scope can fail after writing its image ID. Never re-read an ID
                # after recipe code has had access to the writable workspace.
                if image is None and (work / 'recipe.image').exists():
                    image = read_image(work / 'recipe.image')
                    record['image'] = image
                if image is not None:
                    runner.engine(work, 'image', 'rm', image)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                success = False
                print(f'FAIL: image cleanup: {error}', flush=True)
            try:
                if success:
                    safe_path(root / '.tmp', directory=True)
                    safe_path(work, directory=True)
                    no_mounts_below(work, (PROC / 'self/mountinfo').read_text(encoding='utf-8'))
                    runner.engine(work, 'unshare', '/bin/rm', '-rf', '--one-file-system', '--', work)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                success = False
                print(f'FAIL: cleanup: {error}', flush=True)
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(saved[0], 1)
            os.dup2(saved[1], 2)
            os.close(saved[0])
            os.close(saved[1])
    record.update(result='PASS' if success else 'FAIL', seconds=int(time.monotonic() - began))
    audit(root, record)
    # Full logs may contain private values: do not echo them into an agent session.
    print(f'{record["result"]}: {work.name}, recipe={recipe}; audit=.audit/runs.log', flush=True)
    if success:
        log.unlink()
    else:
        print(f'Failed workspace/log retained: .tmp/{work.name}, .audit/logs/{work.name}.log', flush=True)
    return 0 if success else 1


def main(recipe, label):
    """CONT-001/004/006: one conservative slot shared across worktrees (ADR 0026)."""
    require(plain(recipe, r'[a-zA-Z0-9][a-zA-Z0-9-]*'), 'invalid recipe name')
    require(plain(label, r'[a-zA-Z0-9][a-zA-Z0-9.-]{0,63}'), 'invalid audit label')
    require(not any(c in str(ROOT) for c in ',\n\r'), 'checkout path contains mount delimiters')
    runner = Runner()
    require(runner.git('rev-parse', '--show-toplevel') == str(ROOT), 'git describes another checkout')
    require(runner.git('branch', '--show-current') != 'main', 'run from a task branch or detached checkout')
    digest = recipe_hash(ROOT, recipe)
    for name in ('.tmp', '.audit', '.audit/logs'):
        safe_path(ROOT / name, directory=True)
        (ROOT / name).mkdir(exist_ok=True)
    safe_path(ROOT / '.audit/runs.log')
    common = Path(runner.git('rev-parse', '--path-format=absolute', '--git-common-dir'))
    lock = common / 'mustertrol-containers.lock'
    safe_path(lock)
    # A serialized runner uses fewer than the eight allowed slots and holds the
    # shared worktree budget until its started work has drained (CONT-006).
    with os.fdopen(os.open(lock, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), 'w', encoding='utf-8') as budget:
        try:
            fcntl.flock(budget, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Waiting for the shared container slot...', flush=True)
            fcntl.flock(budget, fcntl.LOCK_EX)
        source = dict(branch=runner.git('branch', '--show-current'), commit=runner.git('rev-parse', 'HEAD'),
                      dirty='yes' if runner.git('status', '--porcelain', '--untracked-files=normal', '--',
                                               '.', ':!.audit/runs.log') else 'no')
        # Exclusive creation never replaces another invocation's retained work.
        work = ROOT / '.tmp' / ('run-' + os.urandom(4).hex())
        work.mkdir()
        canceled = []

        def drain(signum, _frame):
            if not canceled:
                canceled.append(signum)

        previous = {sig: signal.signal(sig, drain) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            pid = os.fork()
            if pid == 0:
                os.setsid()
                for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGTTOU):
                    signal.signal(sig, signal.SIG_IGN)
                null = os.open('/dev/null', os.O_RDONLY)
                os.dup2(null, 0)
                os.close(null)
                try:
                    result = transaction(runner, recipe, label, digest, work, source)
                except BaseException:
                    os._exit(1)
                os._exit(result)
            while True:
                try:
                    _, status = os.waitpid(pid, 0)
                    break
                except InterruptedError:
                    continue
            return 128 + canceled[0] if canceled else os.waitstatus_to_exitcode(status)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


if __name__ == '__main__':
    try:
        if sys.argv[1:2] == ['@build']:
            require(len(sys.argv) == 4, 'private build worker arguments invalid')
            os.environ.clear()
            # engine subprocesses receive environment() explicitly.
            build_worker(Path(sys.argv[2]), sys.argv[3])
            sys.exit(0)
        require(len(sys.argv) == 3, 'use tools/container-run RECIPE')
        sys.exit(main(sys.argv[1], sys.argv[2]))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f'FAIL: runner preflight: {error}', file=sys.stderr)
        sys.exit(1)
