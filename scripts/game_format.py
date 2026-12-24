"""The shared YAML front matter format for game pages."""

import re

import yaml

PLAYER_KEYS = ('player_a', 'player_b')
ROLE_FIELDS = ('position', 'objective', 'constraints', 'win_condition')
KEY_ORDER = ('archetype', 'title', 'tags', 'weight', 'draft', 'hidden', 'aliases',
             *PLAYER_KEYS, 'notes')
LEGACY_KEYS = ('top_player', 'bottom_player')
LEGACY_HEADER = re.compile(
    r'^\s*\*\*((?:Top|Bottom|Attacking|Defending|Offensive|Defensive) Player)\*\*:[ \t]*$',
    re.MULTILINE,
)


class GameLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node)
            if not isinstance(key, str) or key in keys:
                problem = f'duplicate key {key!r}' if isinstance(key, str) else 'expected a text key'
                raise yaml.constructor.ConstructorError(None, None, problem, key_node.start_mark)
            keys.add(key)
        return super().construct_mapping(node, deep=deep)


def split_frontmatter(text):
    header = re.match(r'\A---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)', text, re.MULTILINE | re.DOTALL)
    if not header:
        raise ValueError('missing YAML front matter delimiters')
    data = yaml.load(header[1], Loader=GameLoader)
    if not isinstance(data, dict):
        raise ValueError('front matter must be a mapping')
    return data, text[header.end():]


def game_errors(data, body):
    errors = []
    if not isinstance(data.get('title'), str) or not data['title'].strip():
        errors.append('title must be nonempty text')
    for key in LEGACY_KEYS:
        if key in data:
            errors.append(f'legacy {key} mapping')
    if match := LEGACY_HEADER.search(body):
        errors.append(f'legacy Markdown role block: {match[1]}')
    expected = [key for key in KEY_ORDER if key in data]
    if [key for key in data if key in KEY_ORDER] != expected:
        errors.append('expected field order: ' + ', '.join(expected))
    for key in PLAYER_KEYS:
        player = data.get(key)
        if not isinstance(player, dict):
            errors.append(f'{key} must be a mapping')
            continue
        if tuple(player) != ROLE_FIELDS:
            errors.append(f'{key} must contain these fields in order: ' + ', '.join(ROLE_FIELDS))
        for field in ROLE_FIELDS:
            value = player.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f'{key}.{field} must be nonempty text')
    if 'notes' in data and not isinstance(data['notes'], str):
        errors.append('notes must be text')
    return errors
