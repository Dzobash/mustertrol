"""PRIV-001, ADR 0034: both tiers on local history; no remote, report file or download."""
import re
import subprocess
import sys
from pathlib import Path

from privacy import load_rules, pattern_path
from scanner import environment, run_scan

ROOT = Path(__file__).resolve().parents[1]


def first_branch_push(lines):
    first = False
    for line in lines:
        fields = line.split()
        if len(fields) != 4:
            raise ValueError('pre-push input is malformed')
        local_ref, local_sha, remote_ref, remote_sha = fields
        if any(not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', sha) for sha in (local_sha, remote_sha)):
            raise ValueError('pre-push object ID is malformed')
        if remote_ref.startswith('refs/heads/') and set(remote_sha) == {'0'} and set(local_sha) != {'0'}:
            first = True
    return first


def scan_history(root=ROOT):
    personal_config = load_rules(pattern_path(), root)
    for args in (['rev-parse', '--verify', 'HEAD'], ['rev-parse', '--is-shallow-repository']):
        result = subprocess.run(['git', *args], cwd=root, env=environment(), capture_output=True, text=True)
        if result.returncode or args[-1] == '--is-shallow-repository' and result.stdout.strip() != 'false':
            raise ValueError('history scan NOT RUN: committed, complete local Git history is required')
    failures = []
    for rules in (None, personal_config):
        try:
            run_scan(root, root, personal_config=rules, history=True)
        except ValueError as error:
            failures.append(str(error))
    if failures:
        raise ValueError('; '.join(failures))
    print('PASS: history secrets and personal identifiers; unreachable objects are outside this scan')


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv == ['--pre-push']:
            if first_branch_push(sys.stdin):
                subprocess.run(['make', 'history-scan'], cwd=ROOT, check=True)
        elif not argv:
            scan_history()
        else:
            raise ValueError('usage: history_scan.py [--pre-push]')
    except subprocess.CalledProcessError:
        print('history scan FAIL: history-scan command failed; see scan results above')
        return 1
    except OSError:
        print('history scan NOT RUN: required command or input unavailable')
        return 1
    except ValueError as error:
        print(str(error))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
