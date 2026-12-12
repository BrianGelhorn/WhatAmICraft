from copy import deepcopy
import unittest
from generate import load_cards
from knowledge import read
from composer import variants,diversify
from difficulty import check
from studio import compile_episode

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
            with self.assertRaises(ValueError):compile_episode(bad)
    def test_two_other_subjects(self):
        stock=load_cards()
        self.assertIn('chime',[r['target'] for r in stock['packed_ice']['clues']])
        self.assertIn('wax',[r['action'] for r in stock['copper_block']['clues']])
        self.assertIn('desert',[r['target'] for r in stock['sand']['clues']])
