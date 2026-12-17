"""Tests for the 3-layer general block animation detector and JSON-driven catalog."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import whatamicraft.engine.data.block_catalog as bc
from whatamicraft.engine.data.block_palettes import GEMS, PIGMENTS
from whatamicraft.engine.data.minecraft_data import Index, read
from whatamicraft.engine.planning.composer import check_manual


class BlockCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read()
        cls.ix = Index(cls.data)

    def test_supported_blocks_have_visual_palettes(self):
        self.assertEqual(set(bc.WOOL_COLORS), set(PIGMENTS))
        self.assertLessEqual(bc.SUPPORTED_RESOURCES, GEMS.keys())

    def test_layer1_detects_pickaxe_tags_recipes_and_strata(self):
        # Magma block: Layer 1 pickaxe + bubbles:down + fire:gold
        magma = bc.detect_animations(self.ix, 'magma_block')
        actions = {(a['layer'], a['action'], a['target']) for a in magma}
        self.assertIn((1, 'tool', 'wooden:pickaxe'), actions)
        self.assertIn((1, 'bubbles', 'down'), actions)
        self.assertIn((1, 'fire', 'gold'), actions)
        self.assertNotIn((2, 'glow', 'light'), actions)

        # Oak planks: crafting survives; diagnostic-only axe, timbre and burn do not.
        planks = bc.detect_animations(self.ix, 'oak_planks')
        p_actions = {(a['layer'], a['action']) for a in planks}
        self.assertIn((1, 'matrix'), p_actions)
        self.assertTrue({(1, 'tool'), (1, 'timbre'), (2, 'burn')}.isdisjoint(p_actions))

        # Diamond ore: Layer 1 strata + iron pickaxe + bake
        ore = bc.detect_animations(self.ix, 'diamond_ore')
        o_actions = {(a['layer'], a['action']) for a in ore}
        self.assertIn((1, 'tool'), o_actions)
        self.assertIn((1, 'strata'), o_actions)
        self.assertIn((1, 'bake'), o_actions)

    def test_gravity_blocks_supports_direct_ids_and_tags(self):
        sand = {(a['layer'], a['action']) for a in bc.detect_animations(self.ix, 'sand')}
        self.assertIn((2, 'fall'), sand)

        # Concrete powder falls via #concrete_powders tag in JSON!
        cp = {(a['layer'], a['action']) for a in bc.detect_animations(self.ix, 'red_concrete_powder')}
        self.assertIn((2, 'fall'), cp)
        self.assertNotIn((1, 'tool'), cp)

    def test_layer3_curated_exceptions_are_pure_json(self):
        # Verify adding a brand-new exception purely via JSON (no Python edits!) works immediately
        rules = deepcopy(bc.load_rules())
        rules['exceptions']['facts']['absorb'] = {'blocks': ['sponge'], 'action': 'soak', 'target': 'water'}
        rules['exceptions']['facts']['dry'] = {'blocks': ['sponge'], 'action': 'bake', 'target': 'dry'}
        rules['exceptions']['facts']['holes'] = {'blocks': ['sponge'], 'action': 'swatch', 'target': 'yellow'}

        cat_json = {
            'sponge': {
                'answer': ['SPONGE'], 'theme': 'amber',
                'clues': [
                    ['absorb', 'I soak up water fast.'],
                    ['dry', 'A furnace dries me out.'],
                    ['holes', 'Yellow and full of holes.'],
                ],
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'catalog.json'
            p.write_text(json.dumps(cat_json))
            cards = bc.catalog(p, rules=rules)
            self.assertIn('sponge', cards)
            anims = bc.detect_animations(self.ix, 'sponge', rules=rules, exceptions=cards)
            self.assertIn((3, 'soak', 'water'), {(a['layer'], a['action'], a['target']) for a in anims})

    def test_coverage_across_real_minecraft_blocks(self):
        rep = bc.coverage_report(self.ix)
        self.assertEqual(rep['total_blocks'], len(self.ix.blocks))
        self.assertGreaterEqual(rep['total_blocks'], rep['blocks_with_1plus'])
        self.assertGreaterEqual(rep['blocks_with_1plus'], rep['blocks_with_2plus'])
        self.assertGreaterEqual(rep['blocks_with_2plus'], rep['blocks_with_3plus'])
        self.assertGreater(rep['blocks_with_3plus'], 0)
        self.assertTrue({'glow', 'burn', 'blast'}.isdisjoint(rep['by_action']))
        # Every layer and every declared rule action must actually cover >= 1 block (no dead rules)
        self.assertEqual(set(rep['by_layer']), {1, 2, 3})
        rules = bc.load_rules()
        declared_actions = (
            {'tool', 'timbre', 'bake', 'cut', 'matrix', 'strata'}
            | {s['action'] for s in rules['tag_clues']}
            | {s['action'] for s in rules['gravity_blocks']}
        )
        missing_actions = declared_actions - set(rep['by_action'])
        self.assertEqual(missing_actions, set(), f'Acciones sin cobertura real: {missing_actions}')

    def test_validate_against_knowledge_catches_missing_tags_and_blocks(self):
        self.assertTrue(bc.validate_against_knowledge(self.ix))

        # Missing Layer 1 tag
        broken_tag = deepcopy(self.data)
        del broken_tag['block_tags']['convertible_to_mud']
        with self.assertRaises(ValueError) as ctx:
            bc.validate_against_knowledge(Index(broken_tag))
        self.assertIn('convertible_to_mud', str(ctx.exception))

        # Missing Layer 2 physics #tag
        broken_phys_tag = deepcopy(self.data)
        del broken_phys_tag['block_tags']['concrete_powders']
        with self.assertRaises(ValueError) as ctx:
            bc.validate_against_knowledge(Index(broken_phys_tag))
        self.assertIn('concrete_powders', str(ctx.exception))

        # Missing Layer 2 physics direct block
        broken_phys_blk = deepcopy(self.data)
        broken_phys_blk['blocks'].remove('dragon_egg')
        with self.assertRaises(ValueError) as ctx:
            bc.validate_against_knowledge(Index(broken_phys_blk))
        self.assertIn('dragon_egg', str(ctx.exception))

    def test_sand_card_does_not_depend_on_glass_recipe(self):
        data = deepcopy(self.data)
        del data['recipes']['glass']
        card = check_manual(data, {'sand': bc.catalog()['sand']})['sand']
        self.assertEqual([r['fact'] for r in card['clues']], ['gravity', 'cactus', 'dunes'])


if __name__ == '__main__':
    unittest.main()
