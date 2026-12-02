"""Stdlib-only manifest assembly and executable sample checks; no AI or downloads."""
import json
import os
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'template'


def samples():
    common = dict(produces_runtime=False, logging_applicability='not-applicable', purpose='A small reference document', profile='docs', maturity=1,
                  visibility='private', forge='none', ai_tools=[], ai_data_allowlist=[],
                  ai_recipients={}, autonomy='normal', main_workflow='branch-owner',
                  review_timing='before-push', reviewers=1, container_engine='none',
                  container_runner=False, tool_memory='off', tier3_files=[], tier3_adr=None,
                  metadata_files=[], metadata_adr=None,
                  answers_confirmed=True, task_runner='make', hook='plain-git',
                  pin_file='mise.toml', secret_scanner='betterleaks-v1',
                  dependency_updates='not-applicable', scheduled_scan='none',
                  pipeline_location='this-repository', licence='Proposed',
                  visual_identity='later', tier2_path='external user-managed path',
                  security_contact={'status': 'Proposed'}, open_adrs=['licence', 'security-contact'])
    return [
        ('local-private-runtime', dict(common, profile='software', produces_runtime=True,
            logging_applicability='required', purpose='A tiny program that logs a decision')),
        ('local-private-human-normal', common),
        ('hosted-public-strict', dict(common, forge='example-forge', visibility='public',
            autonomy='strict', ai_tools=['claude'], ai_data_allowlist=['https://example.com/ai'],
            ai_recipients={'claude': 'https://example.com/ai'},
            dependency_updates='Proposed', scheduled_scan='forge-job-if-available')),
        ('local-public-full-auto-owner-merge', dict(common, visibility='public',
            autonomy='full-auto', container_engine='docker', ai_tools=['gemini'],
            ai_data_allowlist=['https://example.com/ai'],
            ai_recipients={'gemini': 'https://example.com/ai'})),
        ('local-private-full-auto-direct', dict(common, autonomy='full-auto',
            main_workflow='direct-main', review_timing='after-push', reviewers=2)),
    ]


def safe_relative(value):
    p = Path(value)
    if not value or p.is_absolute() or '..' in p.parts or p.as_posix() != value or value == '.':
        raise ValueError('manifest path must be canonical and relative')
    return p


def selection(manifest, answers, template=TEMPLATE):
    if manifest['schema_version'] != 1:
        raise ValueError('unsupported manifest schema')
    selected, targets, sources = [], set(), set()
    for entry in manifest['files']:
        source = template / safe_relative(entry['source'])
        target = safe_relative(entry['target'])
        if source.is_symlink() or any(p.is_symlink() for p in source.parents if p == template or p.is_relative_to(template)) or not source.is_file():
            raise ValueError('manifest source must be a regular fixed file')
        if not source.resolve().is_relative_to((template / 'files').resolve()):
            raise ValueError('manifest source escaped fixed tree')
        if target.as_posix() in targets or entry['source'] in sources:
            raise ValueError('duplicate manifest path')
        targets.add(target.as_posix())
        sources.add(entry['source'])
        when = entry.get('when')
        if when is not None and (set(when) != {'ai_tools_contains'} or not isinstance(when['ai_tools_contains'], str)):
            raise ValueError('unsupported manifest condition')
        if when is None or when['ai_tools_contains'] in answers['ai_tools']:
            selected.append((source, target))
    actual = {p.relative_to(template).as_posix() for p in (template / 'files').rglob('*')
              if p.is_file() and '__pycache__' not in p.parts}
    # These are starter references for user-owned files, never fixed copies.
    tailored_starters = {'files/.gitignore', 'files/mise.toml'}
    for name in tailored_starters:
        source = template / name
        target = Path(name).name
        if target not in manifest['tailored_files'] or target in targets:
            raise ValueError('starter must remain a tailored file')
        if source.is_symlink() or any(p.is_symlink() for p in source.parents if p == template or p.is_relative_to(template)) or not source.is_file():
            raise ValueError('tailored starter must be a regular file')
    if actual != sources | tailored_starters:
        raise ValueError('fixed tree and manifest inventory differ')
    for name in manifest['tailored_files']:
        if safe_relative(name).as_posix() in targets:
            raise ValueError('tailored file collides with fixed file')
    return selected


def assemble(destination, supplied, manifest=None):
    manifest = manifest or json.loads((TEMPLATE / 'manifest.json').read_text(encoding='utf-8'))
    answers = dict(supplied, template_version=manifest['template_version'])
    answers.setdefault('container_engine', manifest['recommendations']['container_engine'])
    runpy.run_path(str(TEMPLATE / 'files/tools/policy.py'))['validate'](answers)
    selected = selection(manifest, answers)
    if destination.exists() or destination.is_symlink():
        raise ValueError('sample destination must be absent')
    # All validation above happens before any write.
    destination.mkdir()
    for source, relative in selected:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name in ('.gitignore', 'mise.toml'):
        shutil.copy2(TEMPLATE / 'files' / name, destination / name)
    (destination / 'project.json').write_text(json.dumps(answers, indent=2) + '\n', encoding='utf-8')
    (destination / 'README.md').write_text('# Sample reference\n\nSynthetic assembly fixture, not an example repository or language stack.\n', encoding='utf-8')
    (destination / 'docs/adr/README.md').write_text('# Decisions\n\n[Kickoff](0001-kickoff.md). Licence and security contact remain Proposed.\n', encoding='utf-8')
    (destination / 'docs/adr/0001-kickoff.md').write_text(
        '# 0001: Synthetic kickoff\n\nStatus: Accepted\n\n## Context\n\nDisposable test answers.\n\n'
        '## Decision\n\nSee project.json for the complete synthetic answer set.\n\n'
        '## Rejected options\n\nOther answers are tested in separate samples.\n\n'
        '## Consequences\n\nNo real service, licence or publication is approved.\n', encoding='utf-8')
    subprocess.run([sys.executable, 'tools/adr_index.py', '--write'], cwd=destination,
                   check=True, capture_output=True)
    (destination / 'docs/requirements.md').write_text('# Requirements\n\nDOC-001: The reference MUST have a title and a stable requirement ID.\n', encoding='utf-8')
    (destination / 'tools/project_checks.py').write_text(
        '"""Content checks for this synthetic document, not a shipped stack."""\n'
        'from pathlib import Path\n'
        'root = Path(__file__).resolve().parents[1]\n'
        'assert (root / "README.md").read_text(encoding="utf-8").startswith("# Sample reference\\n")\n'
        'assert "DOC-001:" in (root / "docs/requirements.md").read_text(encoding="utf-8")\n'
        'print("PASS: sample document checks")\n', encoding='utf-8')
    if answers['produces_runtime']:
        (destination / 'sample.py').write_text(
            '"""Synthetic runnable sample: a fixed decision record on stdout."""\n'
            'import json\n'
            'if __name__ == "__main__":\n'
            '    print(json.dumps(dict(time="2026-09-30T13:45:56.412+02:00", level="info",\n'
            '        msg="skipped", decision="skip", reason="no-work")))\n', encoding='utf-8')
        (destination / 'tools/project_checks.py').write_text(
            '"""Exercise runtime logging; no third-party tooling."""\n'
            'import json, subprocess, sys\n'
            'from pathlib import Path\n'
            'root = Path(__file__).resolve().parents[1]\n'
            'assert "DOC-001:" in (root / "docs/requirements.md").read_text(encoding="utf-8")\n'
            'result = subprocess.run([sys.executable, str(root / "sample.py")], check=True, capture_output=True, encoding="utf-8")\n'
            'record = json.loads(result.stdout)\n'
            'assert len(result.stdout.splitlines()) == 1 and not result.stderr\n'
            'assert record == dict(time="2026-09-30T13:45:56.412+02:00", level="info", msg="skipped", decision="skip", reason="no-work")\n'
            'assert not any(isinstance(value, (dict, list)) for value in record.values())\n'
            'for name in ("Body", "SeverityText", "Attributes"):\n'
            '    assert name not in record\n'
            'print("PASS: runtime sample decision log")\n', encoding='utf-8')
    for source, relative in selected:
        target = destination / relative
        if source.read_bytes() != target.read_bytes() or stat.S_IMODE(source.stat().st_mode) != stat.S_IMODE(target.stat().st_mode):
            raise ValueError('fixed copy bytes or mode differ')
    return answers


def check_plan_rule(root):
    text = (root / 'AGENTS.md').read_text(encoding='utf-8')
    rule = ' '.join(text.split())
    required = (
        'In every plan, list each choice you would make, including defaults and libraries',
        'each with its options and one recommendation.',
        'Choose nothing silently.',
        "Under `strict` and `normal`, wait for the user's answer.",
        'Under `full-auto`, continue with the recommendations and list them in the handover.',
    )
    if any(part not in rule for part in required):
        raise ValueError('sample AGENTS.md is missing the visible-choice planning rule')


def command(root, env, argv):
    return subprocess.run(argv, cwd=root, env=env, encoding='utf-8', capture_output=True)


def run_sample(base, name, answers, extra_path=None):
    repo = base / name
    assemble(repo, answers)
    check_plan_rule(repo)
    patterns = base / (name + '-patterns.txt')
    env = dict(PATH=(str(extra_path) + os.pathsep if extra_path else '') + os.environ.get('PATH', ''),
               LANG='C.UTF-8', TMPDIR=os.environ['TMPDIR'] if 'TMPDIR' in os.environ else tempfile.gettempdir(),
               PROJECT_PRIVACY_FILE=str(patterns),
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               PYTHONDONTWRITEBYTECODE='1')
    init = command(repo, env, ['git', 'init', '-b', 'sample-task'])
    if init.returncode:
        raise ValueError('sample Git initialization failed')
    missing = command(repo, env, ['make', 'check'])
    if missing.returncode == 0 or 'tier 2 NOT RUN: external pattern file missing' not in missing.stdout:
        raise ValueError('missing external pattern refusal failed; scratch must be outside every Git repository')
    # Synthetic fixture only. Agents/tests never invoke the interactive user helper.
    patterns.write_text((TEMPLATE / 'files/tools/privacy-patterns.txt').read_text(encoding='utf-8'), encoding='utf-8')
    patterns.chmod(0o600)
    starter = patterns.read_bytes()
    if command(repo, env, ['make', 'setup']).returncode:
        raise ValueError('sample hook installation failed')
    hooks = command(repo, env, ['git', 'config', '--local', '--get', 'core.hooksPath'])
    if hooks.stdout.strip() != '.githooks':
        raise ValueError('sample hook path differs')
    results = [command(repo, env, ['make', 'check']) for _ in range(2)]
    if any('WARNING: Personal data is not checked: the rules file is blank. Run make privacy-init to add values.' not in r.stdout for r in results):
        raise ValueError('unfilled patterns did not warn every run')
    if patterns.read_bytes() != starter:
        raise ValueError('starter was overwritten')
    result = results[-1]
    if result.returncode:
        reason = 'NOT RUN: pinned secret scanner unavailable or mismatched' if 'tier 1 NOT RUN:' in result.stdout else 'FAIL: sample gate'
        print(name + ': ' + reason)
    else:
        print(name + ': PASS: assembled make check (synthetic patterns only)')
    if answers['forge'] != 'none':
        print(name + ': NOT RUN: hosted CI and native security; no fixed forge files')
    return result


def main():
    failures = 0
    with tempfile.TemporaryDirectory(prefix='template-samples-') as scratch:
        for name, answers in samples():
            result = run_sample(Path(scratch), name, answers)
            failures += bool(result.returncode)
    if failures:
        raise ValueError('sample checks incomplete or failed: ' + str(failures))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print('FAIL:', error)
        sys.exit(1)
