"""PRIV-001: pure minimal Betterleaks rules; no personal-file I/O."""
import json
import re
import tomllib

CATEGORIES = {
    'fullname': 'Full name',
    'username': 'Username or account name',
    'email': 'E-mail address',
    'home': 'Home path',
    'host': 'Host and device names',
    'phone': 'Phone number',
    'organisation': 'Employer or client names',
    'other': 'Other identifying values',
}
META = frozenset(r'\.^$*+?{}[]|()')
WORD = re.compile(r'[A-Za-z0-9_]')  # RE2 word boundaries are ASCII, even for Unicode literals.


def literal_regex(value):
    if not isinstance(value, str) or not value or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
        raise ValueError('personal values must be nonempty single-line text without controls')
    escaped = ''.join('\\' + c if c in META else c for c in value)
    return '(?i)' + (r'\b' if WORD.fullmatch(value[0]) else '') + escaped + (r'\b' if WORD.fullmatch(value[-1]) else '')


def literal_value(pattern):
    """Accept only the canonical literal grammar emitted here, never arbitrary regex."""
    if not isinstance(pattern, str) or not pattern.startswith('(?i)'):
        raise ValueError('personal rules must use generated case-insensitive literals')
    body = pattern[4:]
    if body.startswith(r'\b'):
        body = body[2:]
    if body.endswith(r'\b'):
        body = body[:-2]
    value, pos = '', 0
    while pos < len(body):
        char = body[pos]
        if char == '\\':
            pos += 1
            if pos == len(body) or body[pos] not in META:
                raise ValueError('personal rules must use generated literal escaping')
            char = body[pos]
        elif char in META:
            raise ValueError('personal rules must not contain regex operators')
        value += char
        pos += 1
    if literal_regex(value) != pattern:
        raise ValueError('personal rule boundaries must match the literal')
    return value


def validate_rules(rules):
    if not isinstance(rules, list):
        raise ValueError('personal rules must be an array')
    ids = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {'id', 'description', 'regex'}:
            raise ValueError('personal rules allow only id, description and regex')
        rule_id = rule['id']
        if not isinstance(rule_id, str):
            raise ValueError('invalid personal rule ID')
        match = re.fullmatch(r'personal-([a-z]+)-[1-9][0-9]*', rule_id)
        if not match or match[1] not in CATEGORIES or rule_id in ids:
            raise ValueError('invalid or duplicate personal rule ID')
        if rule['description'] != CATEGORIES[match[1]]:
            raise ValueError('personal descriptions must contain category text only')
        literal_value(rule['regex'])
        ids.add(rule_id)
    return rules


def parse_rules(text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise ValueError('tier 2 NOT RUN: invalid rules file; user must run make privacy-init to convert legacy literals') from None
    if set(data) - {'rules'}:
        raise ValueError('tier 2 NOT RUN: personal config must contain rules only; no extension or filters')
    return validate_rules(data.get('rules', []))


def render_rules(rules):
    validate_rules(rules)
    if not rules:
        return 'rules = []\n'
    return '\n'.join('[[rules]]\n' + '\n'.join(key + ' = ' + json.dumps(rule[key], ensure_ascii=False)
                     for key in ('id', 'description', 'regex')) + '\n' for rule in rules)


def case_key(value):
    # RE2 ignores simple Unicode case variants, not multi-character expansions
    # such as sharp-s versus SS. Keep those distinct while merging ß and ẞ.
    result = []
    for char in value:
        folded = char.casefold()
        if len(folded) != 1:
            folded = char.lower()
        result.append(folded if len(folded) == 1 else char)
    return ''.join(result)


def add_value(rules, category, value):
    validate_rules(rules)
    if category not in CATEGORIES:
        raise ValueError('unknown personal-data category')
    pattern = literal_regex(value)
    if any(case_key(literal_value(rule['regex'])) == case_key(value) for rule in rules):
        return False
    prefix = 'personal-' + category + '-'
    number = max((int(r['id'][len(prefix):]) for r in rules if r['id'].startswith(prefix)), default=0) + 1
    rules.append(dict(id=prefix + str(number), description=CATEGORIES[category], regex=pattern))
    return True
