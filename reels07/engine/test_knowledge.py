"""Test with local facts, negative mutations, & all automatic renderers. No JAR needed."""
from copy import deepcopy
from pathlib import Path
from collections import Counter
import unittest
from knowledge import Index, read, summary
from director import automatic, check_manual
from generate import load_cards, select
from studio import compile_episode
from cues04 import events
from library04 import catalog

class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read()
        cls.cards=automatic(cls.data)

    def test_integrity(self):
        d=self.data
        info=summary(d)
        self.assertEqual(len(d['recipes'])+info['omitted'],1515)
        self.assertEqual(len(d['blocks']),1170)
        self.assertEqual(len(d['recipes']),1421)
        items=set(d['items'])
        for rec in d['recipes'].values():
            self.assertIn(rec['output'],items)
            self.assertGreater(rec['count'],0)
            for slot in rec['slots']:
                for x in slot:
                    if x.startswith('#'):
                        self.assertIn(x[1:],d['item_tags'])
                    else:
                        self.assertIn(x,items)

    def test_nested_tags(self):
        ix=Index(self.data)
        self.assertIn('supports_cactus',ix.tags['sand'])
        self.assertIn('occludes_vibration_signals',ix.tags['blue_wool'])
        self.assertIn('glass',ix.uses['red_sand'])
        self.assertNotIn('glass',ix.uses['suspicious_sand'])

    def test_directions(self):
        r=self.data['recipes']['packed_ice']
        self.assertEqual((r['output'],r['count'],r['slots']),('packed_ice',1,[['ice']]*9))
        wrong=deepcopy(self.data)
        wrong['recipes']['packed_ice']['output']='ice'
        with self.assertRaises(ValueError):
            check_manual(wrong,catalog())
        self.assertNotIn('Nine of me make one.',str(catalog()))

    def test_missing_evidence(self):
        d=deepcopy(self.data)
        d['block_tags']['occludes_vibration_signals'].remove('red_wool')
        d['block_tags']['beacon_base_blocks'].remove('emerald_block')
        del d['hosts']['diamond_ore']
        d['recipes']['gold_block']['slots'].pop()
        got=automatic(d)
        for k in ('red_wool','emerald_block','diamond_ore','gold_block'):
            self.assertNotIn(k,got)
        self.assertIn('deepslate_diamond_ore',got)

    def test_inference(self):
        self.assertEqual(Counter(c['family'] for c in self.cards.values()),{'ore':18,'fabric':16,'metal':5})
        self.assertEqual({k:c for k,c in load_cards('auto',Path('missing.json')).items() if c['family']!='mix'},self.cards)
        self.assertEqual(len(load_cards()),66)
        self.assertNotIn('copper_block',self.cards)
        self.assertNotIn('blue_ice',self.cards)
        self.assertNotIn('ice',self.cards)
        facts={k:{r['fact'] for r in card['clues']} for k,card in self.cards.items()}
        self.assertIn('refine:diamond',facts['diamond_ore'])
        self.assertIn('strata:deepslate',facts['deepslate_diamond_ore'])
        self.assertIn('strata:stone',facts['diamond_ore'])
        self.assertIn('strata:netherrack',facts['nether_gold_ore'])
        self.assertEqual(len(set(tuple(sorted(v)) for v in facts.values())),39)

    def test_selection(self):
        for seed in range(40):
            chosen=select(self.cards,None,30,seed)
            self.assertEqual(len(set(chosen)),30)
            self.assertEqual(select(self.cards,None,30,seed),chosen)
            types=[self.cards[k]['family'] for k in chosen]
            self.assertTrue(all(a!=b for a,b in zip(types,types[1:])),seed)

    def test_all_shots(self):
        for name,card in self.cards.items():
            with self.subTest(name=name):
                frame,_=compile_episode(card)
                self.assertEqual(len(card['clues']),3)
                for i,row in enumerate(card['clues']):
                    self.assertTrue(row['evidence'])
                    self.assertLessEqual(len(row['caption']),32)
                    self.assertTrue(any(3*i<=t<3*i+3 for t,_,_ in events(card)))
                for t in (1.75,4.73,8.24,11.87):
                    self.assertEqual(frame(t,144).get_height(),256)

if __name__=='__main__':
    unittest.main()
