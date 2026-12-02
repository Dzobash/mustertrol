import copy
import importlib.util
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'template/files/tools/policy.py'
spec = importlib.util.spec_from_file_location('template_policy', path)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def answers():
    return dict(produces_runtime=False, logging_applicability='not-applicable', purpose='A documentation project', forge='none', visibility='private',
                profile='docs', autonomy='normal', main_workflow='branch-owner',
                review_timing='before-push', reviewers=1, container_engine='none',
                container_runner=False, tool_memory='off', ai_tools=[],
                ai_data_allowlist=[], ai_recipients={}, maturity=1,
                template_version='round-2e-v1', answers_confirmed=True)


class TemplatePolicyTests(unittest.TestCase):
    def test_autonomy_never_selects_merge_workflow(self):
        for autonomy in ('strict', 'normal', 'full-auto'):
            for workflow in ('branch-owner', 'branch-agent', 'direct-main'):
                config = answers()
                config.update(autonomy=autonomy, main_workflow=workflow)
                policy.validate(config)

    def test_bad_or_unconfirmed_choices_refuse(self):
        for key, value in (('autonomy', 'guess'), ('main_workflow', None),
                           ('reviewers', 0), ('answers_confirmed', False),
                           ('container_runner', True), ('visibility', 'guess')):
            config = answers()
            config[key] = value
            with self.assertRaises(ValueError):
                policy.validate(config)

    def test_ai_tool_names_do_not_grant_data_permission(self):
        config = answers()
        config['ai_tools'] = ['example-tool']
        with self.assertRaises(ValueError):
            policy.validate(config)
        config['ai_recipients'] = {'example-tool': 'https://example.com/ai'}
        with self.assertRaises(ValueError):
            policy.validate(config)
        config['ai_data_allowlist'] = ['https://example.com/ai']
        policy.validate(config)

    def test_logging_follows_runtime_for_every_profile(self):
        for profile in ('software', 'infrastructure', 'docs'):
            config = answers()
            config['profile'] = profile
            policy.validate(config)
            config['produces_runtime'] = True
            with self.assertRaisesRegex(ValueError, 'logging'):
                policy.validate(config)
            config['logging_applicability'] = 'required'
            policy.validate(config)
            config['produces_runtime'] = False
            with self.assertRaisesRegex(ValueError, 'logging'):
                policy.validate(config)

    def test_container_engine_is_optional_and_invalid_explicit_values_refuse(self):
        config = answers()
        del config['container_engine']
        policy.validate(config)
        config['container_engine'] = 'guess'
        with self.assertRaisesRegex(ValueError, 'container_engine'):
            policy.validate(config)

    def test_skeleton_is_short_and_independent_of_answers(self):
        text = (path.parents[1] / 'AGENTS.md').read_text(encoding='utf-8')
        self.assertLess(len(text.splitlines()), 150)
        self.assertIn('including under full auto', text)
        self.assertNotIn('never Docker', text)

    def test_review_and_logging_rules_have_one_clear_contract(self):
        fixed = path.parents[1]
        agents = ' '.join((fixed / 'AGENTS.md').read_text(encoding='utf-8').split())
        self.assertIn('Amend only a local commit neither pushed nor reviewed.', agents)
        self.assertIn('After review or push, a fix is a new commit and needs a new review.', agents)
        self.assertIn('Co-Authored-By: <model name> <address>', agents)
        self.assertIn('for the full format.', agents)
        self.assertNotIn('terminal   INFO', (fixed / 'AGENTS.md').read_text(encoding='utf-8'))
        standard = (fixed / 'standards/01-structured-logging.md').read_text(encoding='utf-8')
        self.assertIn('Each record is flat:', standard)
        self.assertIn('terminal   INFO', standard)
