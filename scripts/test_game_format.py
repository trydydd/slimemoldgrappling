"""Regression tests for game files that are no longer represented in the library."""
import unittest

import yaml

from game_format import game_errors, split_frontmatter
from migrate_games import convert


class GameFormatTest(unittest.TestCase):
    def test_legacy_markdown_keeps_role_order_and_surrounding_content(self):
        def block(label, position):
            return (f'**{label}**:\n  * **Position**: {position}\n'
                    '  * **Objective**: Continue\n  * **Constraints**: None\n'
                    '  * **Win Condition**: None\n')

        old = ('---\ntitle: "Practice --- round"\n---\n\nAn introduction.\n\n'
               + block('Defensive Player', 'Standing')
               + '\n![Diagram](/diagram.png)\n\n'
               + block('Offensive Player', 'Seated')
               + '\nReset if the defensive player wins.\n\n**Attribution**: Club\n')
        migrated = convert(old)
        data, body = split_frontmatter(migrated)
        self.assertEqual(data['player_a']['position'], 'Standing')
        self.assertEqual(data['player_b']['position'], 'Seated')
        self.assertEqual(data['player_b']['constraints'], 'None')
        self.assertEqual(data['notes'], 'Reset if Player A wins.')
        self.assertEqual([line for line in body.splitlines() if line],
                         ['An introduction.', '![Diagram](/diagram.png)', '**Attribution**: Club'])
        self.assertEqual(convert(migrated), migrated)

    def test_duplicate_nested_key_reports_field(self):
        with self.assertRaisesRegex(yaml.YAMLError, 'duplicate key.*position'):
            split_frontmatter('---\nplayer_a:\n  position: First\n  position: Second\n---\n')

    def test_missing_mistyped_and_legacy_fields(self):
        data = {'title': 'Practice', 'top_player': {}, 'player_a': {'position': ['Standing']}}
        errors = game_errors(data, '**Bottom Player**:\n')
        for name in ('top_player', 'Bottom Player', 'player_a.position', 'player_a.win_condition', 'player_b'):
            with self.subTest(field=name):
                self.assertTrue(any(name in message for message in errors), errors)


if __name__ == '__main__':
    unittest.main()
