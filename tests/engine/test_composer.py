from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from copy import deepcopy
import unittest
from whatamicraft.engine.planning.composer import compose, variants, diversify, visual, variety, signature
from whatamicraft.engine.data.knowledge import read
from whatamicraft.engine.generate import load_cards,select
from whatamicraft.engine.formats.studio import compile_episode
from whatamicraft.engine.sound.sound_cues import events

class Composed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=read()
        cls.v=variants(cls.d)

    def test_coverage(self):
        self.assertEqual(len(self.v),19)
        self.assertEqual(sum(map(len,self.v.values())),46)
        self.assertEqual(len(load_cards('auto')),58)
        self.assertEqual(load_cards('mix'),compose(self.d))
        self.assertEqual(len({variety(c) for vs in self.v.values() for c in vs}),29)

    def test_takes(self):
        seen=set()
        for k,vs in self.v.items():
            for i,c in enumerate(vs):
                self.assertEqual((len(vs),i),(c['options'],c['take']))
                self.assertEqual(len(set(variety(c))),3)
                self.assertEqual(len(c['clues']),3)
                key=frozenset(signature(r) for r in c['clues'])
                self.assertNotIn(key,seen)
                seen.add(key)
                for r in c['clues']:
                    self.assertTrue(0<len(r['caption'])<=32)
                    self.assertNotIn(k.replace('_',' '),r['caption'].lower())
                    self.assertTrue(r['evidence'])
                    for source in r['evidence']:
                        if source.startswith('recipe/'):
                            self.assertIn(source.split('/',1)[1],self.d['recipes'])
                audio=list(events(c))
                for j in range(3):
                    self.assertTrue(any(3*j<=t<3*j+3 for t,_,_ in audio))
                self.assertTrue(all(0<=t<14 for t,_,_ in audio))
                frame,_=compile_episode(c)
                for t in (c['cover'],4.63,8.57,12.04):
                    self.assertEqual(frame(t,144).get_height(),256)

    def test_guardrails(self):
        d=deepcopy(self.d)
        d['recipes']['coarse_dirt']['slots'].reverse()
        d['recipes']['coarse_dirt']['count']=3
        d['recipes']['red_sandstone']['slots'][0]=['sand']
        d['block_tags']['supports_nether_wart'].remove('soul_sand')
        d['blocks'].remove('nether_portal')
        c=compose(d)
        for k in ['gravel','soul_sand','obsidian','glowstone','redstone_lamp']:
            self.assertNotIn(k,c)
        self.assertIn('magma_block',c)
        self.assertIn('red_sand',c)
        self.assertTrue(all(any(r['target']=='badlands' for r in c['clues']) for c in self.v['red_sand']))

    def test_batch_variety(self):
        for source,n in [('mix',18),('auto',23),('all',31)]:
            cards=diversify(load_cards(source),self.d)
            for seed in range(10):
                keys=select(cards,None,len(cards),seed)
                self.assertEqual(keys,select(cards,None,len(cards),seed))
                self.assertEqual(len(set(keys)),len(cards))
                self.assertEqual(len(set(variety(cards[k]) for k in keys[:n])),n)

    def test_portal_tween(self):
        f,_=compile_episode(self.v['obsidian'][0])
        for i in range(90):f(6+i/30,144)
