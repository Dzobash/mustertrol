"""Only synthetic literals; format contract independent of the scanner binary."""
import re
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from privacy_rules import add_value, literal_regex, literal_value, parse_rules, render_rules


class PersonalRuleTests(unittest.TestCase):
    def test_case_boundaries_and_escaped_metacharacters(self):
        for value in ('example-user', 'truenas-example', 'person@example.com',
                      '/home/you', '+43(000)123', r'a.b[1]\\x', "O'Example", 'Änne Beispiel'):
            pattern = literal_regex(value)
            self.assertEqual(literal_value(pattern), value)
            self.assertIsNotNone(re.search(pattern, ' ' + value.upper() + ' '))
        self.assertIsNone(re.search(literal_regex('example-user'), 'prefixexample-user'))
        self.assertIsNone(re.search(literal_regex('example-user'), 'example-userSuffix'))
        self.assertIsNone(re.search(literal_regex('a.b'), 'aXb'))

    def test_categories_many_values_and_round_trip(self):
        rules = []
        for category, value in (('username', 'example-user'), ('username', 'another-user'),
                                ('email', 'person@example.com'), ('host', 'truenas-example')):
            self.assertTrue(add_value(rules, category, value))
        self.assertFalse(add_value(rules, 'host', 'truenas-example'))
        self.assertEqual([r['id'] for r in rules[:2]], ['personal-username-1', 'personal-username-2'])
        self.assertEqual(parse_rules(render_rules(rules)), rules)
        self.assertNotIn('truenas-example', rules[-1]['description'])
        self.assertEqual(parse_rules('# Empty\n' + render_rules([])), [])

    def test_case_variants_are_duplicates_without_expanding_unicode_literals(self):
        for original,variant in (('Example-User','EXAMPLE-USER'),('Änne Beispiel','ÄNNE BEISPIEL'),
                                  ('Σ','ς'),('ß','ẞ')):
            rules=[];self.assertTrue(add_value(rules,'username',original))
            self.assertFalse(add_value(rules,'username',variant))
            self.assertEqual(len(rules),1)
        rules=[];add_value(rules,'username','ß')
        self.assertTrue(add_value(rules,'username','SS'))

    def test_extra_rule_fields_cannot_weaken_personal_matching(self):
        rules = []
        add_value(rules, 'username', 'example-user')
        minimal = render_rules(rules)
        for field, value, toml in (
                ('keywords', ['unrelated'], 'keywords = ["unrelated"]'),
                ('allowlists', [{'regexes': ['.*']}], 'allowlists = [{ regexes = [".*"] }]')):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, 'allow only'):
                    parse_rules(minimal + '\n' + toml + '\n')
                with self.assertRaisesRegex(ValueError, 'allow only'):
                    render_rules([dict(rules[0], **{field: value})])

    def test_all_c0_del_and_c1_controls_are_refused(self):
        for number in (*range(32), *range(127,160)):
            with self.subTest(number=number), self.assertRaises(ValueError):
                literal_regex('example' + chr(number) + 'user')

    def test_refuse_unsafe_fields_operators_ids_and_controls(self):
        for text in ('[extend]\nuseDefault=true\n', 'filter="true"\n', 'example-user\n',
                     '[[rules]]\nid="personal-host-1"\ndescription="Host and device names"\nregex="(?i).*"\n'):
            with self.assertRaises(ValueError):
                parse_rules(text)
        for value in ('', 'line\nbreak', '\x00', 'tab\tvalue'):
            with self.assertRaises(ValueError):
                literal_regex(value)
        rules=[]
        add_value(rules, 'host', 'truenas-example')
        for field, value in (('description', 'personal value'), ('id', 'personal-host-0'),
                             ('regex', '(?i)truenas-example')):
            changed=[dict(rules[0], **{field: value})]
            with self.assertRaises(ValueError):
                render_rules(changed)
        with self.assertRaises(ValueError):
            render_rules(rules + rules)
