"""Contract tests for the shot plugin registry (metadata, cues, themes)."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import unittest

from whatamicraft.engine.visual.shots import ACTIONS
from whatamicraft.engine.data.block_catalog import catalog
from whatamicraft.engine.formats.classic_reveal import block_reveal, BLOCK_REVEALS
from whatamicraft.engine.sound.sound_cues import events
from whatamicraft.engine.visual.shots import SHOT_SPECS
from whatamicraft.engine.visual.shots.common import HEAT, LAND
from whatamicraft.engine.script.quiz_cues import action_theme
from whatamicraft.engine.visual.quiz_layers import _shot_supports_natural
from whatamicraft.engine.script.timeline import BOUNDS, REVEAL


class ShotContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = catalog()

    def test_registry_matches_actions(self):
        self.assertEqual(set(ACTIONS), set(SHOT_SPECS))
        for name, spec in SHOT_SPECS.items():
            self.assertEqual(spec.name, name)
            self.assertIs(spec.draw, ACTIONS[name])
            self.assertTrue(callable(spec.draw))
            self.assertTrue(callable(spec.cues), name)

    def test_migrated_shots_declare_cues(self):
        torch_cues = SHOT_SPECS['torch'].cues
        self.assertIsNotNone(torch_cues)
        water = torch_cues({'target': 'water'})
        self.assertEqual(water[-1], (HEAT, 'splash', 1))
        self.assertEqual(len(water), 7)
        stable = torch_cues({'target': 'stable'})
        self.assertEqual(stable[-1], (1.18, 'ding', 1))
        self.assertEqual(SHOT_SPECS['fall'].cues({}),
                         [(.27, 'swish', 0), (LAND, 'impact', 0)])
        self.assertEqual(SHOT_SPECS['bounce'].cues({}),
                         [(b, 'jump', i) for i, b in enumerate(BOUNDS[:4])])

    def test_classic_events_consume_registry_cues(self):
        for card in self.cards.values():
            if card['id'] in ('note_block', 'daylight_detector'):
                continue
            emitted = list(events(card))
            for index, row in enumerate(card['clues']):
                spec = SHOT_SPECS.get(row['action'])
                if not spec or spec.cues is None:
                    continue
                for t, s, n in spec.cues(row):
                    self.assertIn((index * 3 + t, s, n), emitted, card['id'])

    def test_classic_blocks_declare_reveal_behaviour(self):
        for material in ('ice', 'packed_ice', 'honey_block', 'sand', 'concrete_powder', 'slime_block', 'daylight_detector', 'note_block'):
            self.assertIn(material, BLOCK_REVEALS)
        for material, reveal in BLOCK_REVEALS.items():
            self.assertIn('cues', reveal, material)
            self.assertIn('stand', reveal, material)
        for card in self.cards.values():
            self.assertIn('cues', block_reveal(card['id']))
        ice = next(c for c in self.cards.values() if c['id'] == 'ice')
        self.assertIn((REVEAL + .94, 'swish', 1), list(events(ice)))

    def test_metadata_drives_quiz_wiring(self):
        self.assertEqual(action_theme('torch'), 'fire')
        self.assertEqual(action_theme('boat'), 'water')
        self.assertEqual(action_theme('flood'), 'water')
        self.assertEqual(action_theme('bounce'), 'neutral')
        self.assertTrue(_shot_supports_natural('bounce'))
        self.assertTrue(_shot_supports_natural('lift'))
        self.assertTrue(_shot_supports_natural('sticky_piston'))
        self.assertFalse(_shot_supports_natural('torch'))


if __name__ == '__main__':
    unittest.main()
