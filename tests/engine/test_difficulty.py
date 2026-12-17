from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from copy import deepcopy
import unittest
from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.data.minecraft_data import read
from whatamicraft.engine.planning.composer import variants,diversify
from whatamicraft.engine.planning.difficulty import check
from whatamicraft.engine.formats.formats import compile_quiz

class Difficulty(unittest.TestCase):
    def test_every_route(self):
        data=read()
        stock=load_cards()
        for card in [*stock.values(),*diversify(stock,data).values(),*(c for cs in variants(data).values() for c in cs)]:
            check(card)
            self.assertEqual(len(card['clues']),3)
            for r in card['clues']:
                self.assertNotIn(r['action'],{'craft','assemble','loom','weave'})
                if r['action']=='matrix':
                    self.assertFalse(r['incoming'])
                    self.assertIn(card['id'],r['grid'])
                    self.assertIn(r['target'],{'coarse_dirt','furnace','piston'})
    def test_emerald_blind(self):
        c=load_cards()['emerald_block']
        self.assertEqual([r['target'] for r in c['clues']],['beacon','iron','bit'])
        self.assertNotIn('emerald',str(c['clues']).lower())
        self.assertTrue(all(r['action']!='matrix' for r in c['clues']))
    def test_refuse_bad_grid_even_after_planning(self):
        bad=deepcopy(load_cards()['emerald_block'])
        for r in [dict(action='assemble',target='emerald'),dict(action='matrix',incoming=True,grid=['emerald']*9),
                  dict(action='craft',target='ice'),dict(action='matrix',incoming=False,target='emerald')]:
            bad['clues'][2]=r
            with self.assertRaises(ValueError):compile_quiz(bad)
    def test_two_other_subjects(self):
        stock=load_cards()
        self.assertIn('chime',[r['target'] for r in stock['packed_ice']['clues']])
        self.assertIn('wax',[r['action'] for r in stock['copper_block']['clues']])
        self.assertIn('desert',[r['target'] for r in stock['sand']['clues']])

    def test_funnel_narrowing_and_standard_copy(self):
        stock = load_cards()
        for key, card in stock.items():
            f = card.get('funnel')
            self.assertIsNotNone(f, f'Missing funnel on {key}')
            rem = f['remaining']
            self.assertEqual(len(rem), 3)
            self.assertGreaterEqual(rem[0], rem[1])
            self.assertGreaterEqual(rem[1], rem[2])
            self.assertGreaterEqual(rem[2], 1)
            self.assertIn(f['tier'], ('Fácil', 'Media', 'Difícil'))
            for r in card['clues']:
                self.assertTrue(r.get('standard'), f'Missing standard copy on {key}:{r}')
                self.assertNotIn(key.replace('_', ' '), r['standard'].lower())
        # Verify real narrowing funnel on flagship blocks
        magma = stock['magma_block']['funnel']
        self.assertTrue(magma['unique'])
        self.assertGreater(magma['remaining'][0], magma['remaining'][1])
        self.assertGreater(magma['remaining'][1], magma['remaining'][2])
        self.assertEqual(magma['remaining'][2], 1)
        piston = stock['piston']['funnel']
        self.assertTrue(piston['unique'])
        self.assertEqual(piston['remaining'][2], 1)
        emerald = stock['emerald_block']['funnel']
        self.assertTrue(emerald['unique'])
        self.assertEqual(emerald['remaining'][2], 1)
