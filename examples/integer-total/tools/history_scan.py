"""PRIV-001, ADR 0034: both tiers on local history; no remote, report file or download."""
import subprocess
import sys
from pathlib import Path

from privacy import load_rules, pattern_path
from history_messages import MessageFailures, scan as scan_messages
from scanner import environment, object_id, run_scan

ROOT = Path(__file__).resolve().parents[1]


def pushed_updates(lines):
    updates = []
    for line in lines:
        fields = line.split()
        if len(fields) != 4:
            raise ValueError('pre-push input is malformed')
        _local_ref, local, _remote_ref, remote = fields
        if not object_id(local) or not object_id(remote):
            raise ValueError('pre-push object ID is malformed')
        if set(local) != {'0'}:  # Deletions have no object to scan, regardless of ref kind.
            updates.append((local, remote))
    return list(dict.fromkeys(updates))


def commit_exists(root, oid):
    if not object_id(oid):
        raise ValueError('history scan NOT RUN: invalid object ID')
    result = subprocess.run(['git', 'rev-parse', '--verify', oid + '^{commit}'],
                            cwd=root, env=environment(), capture_output=True, encoding='utf-8')
    return result.returncode == 0 and object_id(result.stdout.strip())


def push_scopes(root, updates):
    updates = list(dict.fromkeys(updates))
    for local, remote in updates:
        if not object_id(local) or not object_id(remote) or not commit_exists(root, local):
            raise ValueError('history scan NOT RUN: pushed object is unavailable or is not a commit')
    if any(set(remote) == {'0'} for local, remote in updates):
        ids = list(dict.fromkeys(local for local, remote in updates))
        # Even SHA-256 IDs stay well below Linux's per-argument size limit.
        return [(('--all',) if offset == 0 else ()) + tuple(ids[offset:offset+500])
                for offset in range(0,len(ids),500)]
    # Separate per-line differences: a global union of exclusions can hide new commits.
    return [(local, '^' + remote) if commit_exists(root, remote) else (local,)
            for local, remote in updates]


def scan_history(root=ROOT, *, updates=None):
    personal_config = load_rules(pattern_path(root), root)
    checks = [['rev-parse', '--is-shallow-repository']]
    if updates is None:
        checks.insert(0, ['rev-parse', '--verify', 'HEAD'])
    for args in checks:
        result = subprocess.run(['git', *args], cwd=root, env=environment(), capture_output=True, encoding='utf-8')
        if result.returncode or args[-1] == '--is-shallow-repository' and result.stdout.strip() != 'false':
            raise ValueError('history scan NOT RUN: committed, complete local Git history is required')
    scopes = [None] if updates is None else push_scopes(root, updates)
    failures = []
    for revisions in scopes:
        for rules in (None, personal_config):
            try:
                run_scan(root, root, personal_config=rules, history=True, revisions=revisions)
            except ValueError as error:
                failures.append(str(error))
    try:
        scan_messages(root, scopes, updates, personal_config)
    except MessageFailures as error:
        failures.extend(error.failures)
    except ValueError as error:
        failures.append(str(error))
    if failures:
        raise ValueError('; '.join(dict.fromkeys(failures)))
    print('PASS: history secrets and personal identifiers in requested commit scopes; '
          'reflogs are outside this scan')


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv == ['--pre-push']:
            updates = pushed_updates(sys.stdin)
            if updates:
                scan_history(updates=updates)
        elif not argv:
            scan_history()
        else:
            raise ValueError('usage: history_scan.py [--pre-push]')
    except OSError:
        print('history scan NOT RUN: required command or input unavailable')
        return 1
    except ValueError as error:
        print(str(error))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
