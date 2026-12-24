#!/usr/bin/env python3
"""Convert older YAML or Markdown game roles to player_a and player_b."""

import argparse
import re
from pathlib import Path

import yaml

from game_format import (KEY_ORDER, LEGACY_HEADER, LEGACY_KEYS, PLAYER_KEYS, ROLE_FIELDS,
                         game_errors, split_frontmatter)


FIELD = re.compile(r'\s*\*\s+\*\*(Position|Objective|Constraints|Win Condition)\*\*:\s*(.*)')


def markdown_roles(body):
    """Remove the two legacy role blocks, retaining surrounding Markdown and notes."""
    lines = body.splitlines(keepends=True)
    headers = [i for i, line in enumerate(lines) if LEGACY_HEADER.fullmatch(line.rstrip())]
    if len(headers) != 2:
        raise ValueError(f'expected two legacy role blocks, found {len(headers)}')

    roles = []
    remaining = []
    end = 0
    for start in headers:
        remaining.extend(lines[end:start])
        role = {'label': LEGACY_HEADER.fullmatch(lines[start].rstrip())[1]}
        end = start + 1
        while end < len(lines):
            line = lines[end].strip()
            if not line and len(role) <= len(ROLE_FIELDS):
                end += 1
                continue
            match = FIELD.fullmatch(line)
            if not match:
                break
            field = match[1].lower().replace(' ', '_')
            if field in role:
                raise ValueError(f'duplicate field {field} in {role["label"]}')
            role[field] = match[2]
            end += 1
        roles.append(role)

    notes = []
    for line in lines[end:]:
        stripped = line.strip()
        if stripped.startswith('**Notes**:'):
            notes.append(stripped.removeprefix('**Notes**:').strip())
        elif stripped.startswith(('Reset if ', 'Reset when ', 'This game is continuous')):
            notes.append(stripped)
        else:
            remaining.append(line)
    prose = ''.join(remaining).strip('\n')
    return roles, '\n' + prose + '\n' if prose else '', '\n'.join(notes)


def convert(text):
    data, body = split_frontmatter(text)
    if any(key in data for key in PLAYER_KEYS):
        errors = game_errors(data, body)
        if errors:
            raise ValueError(', '.join(errors))
        return text

    if any(key in data for key in LEGACY_KEYS):
        if not all(isinstance(data.get(key), dict) for key in LEGACY_KEYS):
            raise ValueError('expected both top_player and bottom_player mappings')
        roles = [data.pop(key) for key in LEGACY_KEYS]
    else:
        roles, body, notes = markdown_roles(body)
        if notes:
            original_notes = data.get('notes', '')
            if not isinstance(original_notes, str):
                raise ValueError('notes must be text')
            data['notes'] = '\n'.join(filter(None, [original_notes, notes]))

    labels = []
    for key, role in zip(PLAYER_KEYS, roles):
        label = role.pop('label', None)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f'{key} is missing its original label')
        if set(role) != set(ROLE_FIELDS):
            raise ValueError(f'{key} must contain ' + ', '.join(ROLE_FIELDS))
        labels.append(label.lower())
        data[key] = {field: role[field] for field in ROLE_FIELDS}

    if labels[0] == labels[1]:
        raise ValueError('ambiguous duplicate player labels')
    names = dict(zip(labels, ('Player A', 'Player B')))
    reference = re.compile(r'\b(?:the )?(' + '|'.join(map(re.escape, labels)) + r')\b', re.I)

    def rename(value):
        return reference.sub(lambda match: names[match[1].lower()], value)

    ordered = {key: data[key] for key in KEY_ORDER if key in data}
    ordered.update(data)  # Retain additional Hugo metadata.
    errors = game_errors(ordered, body)
    if errors:
        raise ValueError(', '.join(errors))
    for key in PLAYER_KEYS:
        ordered[key] = {field: rename(value) for field, value in ordered[key].items()}
    if 'notes' in ordered:
        ordered['notes'] = rename(ordered['notes'])

    header = yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False, width=1000)
    return f'---\n{header}---\n{body}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='preview changed files')
    parser.add_argument('paths', nargs='*', type=Path)
    args = parser.parse_args()
    paths = args.paths or sorted(Path('content/games').rglob('*.md'))
    changes = {}
    for path in paths:
        if path.name == '_index.md':
            continue
        try:
            original = path.read_text()
            migrated = convert(original)
        except (OSError, ValueError, yaml.YAMLError) as error:
            parser.exit(1, f'{path}: {error}\n')
        if migrated != original:
            changes[path] = migrated

    for path, migrated in changes.items():
        if args.dry_run:
            print(f'=== {path} ===\n{migrated}')
        else:
            path.write_text(migrated)
    print(f"{'Would migrate' if args.dry_run else 'Migrated'} {len(changes)} game files.")


if __name__ == '__main__':
    main()
