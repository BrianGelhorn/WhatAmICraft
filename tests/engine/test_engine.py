"""Offline regression and integration tests for the catalog."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import json
import io
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from whatamicraft.engine.data.block_catalog import ROOT, catalog, compile_card, FACTS
from whatamicraft.engine.visual.shots import ACTIONS
from whatamicraft.engine.formats.formats import compile_quiz
from whatamicraft.engine.generate import select, run
from whatamicraft.engine.production.pipeline import stream

class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=json.loads((ROOT/'catalog.json').read_text())
        cls.cards=catalog()

    def test_no_repeats(self):
        sample=select(self.cards,None,8,42)
        self.assertEqual(set(self.cards),set(sample))
        self.assertEqual(sample,select(self.cards,None,8,42))
        for blocks,n in [(['ice','ice'],1),(['missing'],1),(None,9),(None,0)]:
            with self.assertRaises(ValueError):
                select(self.cards,blocks,n,42)

    def test_cards_reject_bad_data(self):
        for clue in (['glide','I am ice.'],['glide',' '*4],['glide','! '*17],
                     ['resist','Not true'],['bad','Test'],['melt','Duplicate']):
            card=deepcopy(self.raw['ice'])
            card['clues'][0]=clue
            with self.assertRaises(ValueError):
                compile_card('ice',card)
        for field,value in [('answer',['BAD']),('cover',12),('clues',[]),('material','packed'),('theme','music')]:
            with self.assertRaises(ValueError):
                compile_card('ice',dict(self.raw['ice'],**{field:value}))

    def test_all_actions(self):
        tested=set()
        for key,card in self.cards.items():
            (frame,sound),meta=compile_quiz(card, "off")
            self.assertEqual(meta["style"], "standard")
            self.assertTrue(callable(sound))
            if card['id'] not in ('note_block','daylight_detector'):
                tested.update(q['action'] for q in card['clues'])
            for t in [0,.15,.9,1.9,3.3,4.61,6,7.2,8.66,9.33,10.5,12.16,13.8]:
                self.assertEqual(frame(t,144).get_height(),256,key)
        self.assertTrue({'lily','timbre','hop','terrain','grow','wall','fall','bounce'}<=tested)
        self.assertNotIn('craft',tested)

    def test_degenerate_scale(self):
        for key in ['ice','packed_ice','honey_block']:
            card=self.cards[key]
            index=next(i for i,r in enumerate(card['clues']) if r['action'] in ('lily','timbre','hop'))
            (frame,_),_=compile_quiz(card, "off")
            for n in range(0,46,9):
                frame(3*index+n/30,180)

    def test_parallel_order_and_pixels(self):
        (frame,_),_=compile_quiz(self.cards['sand'])
        output=[]
        for workers in [1,3]:
            sink=io.BytesIO()
            stream(frame,144,13,1,workers,sink)
            output.append(sink.getvalue())
        self.assertEqual(output[0],output[1])

    def test_no_overwrite(self):
        with TemporaryDirectory() as td:
            p=Path(td)/'WhatAmICraft-sand.json'
            p.write_text('untouched')
            with self.assertRaises(ValueError):
                run(self.cards,['ice','sand'],Path(td),False,1)
            self.assertEqual(p.read_text(),'untouched')
            self.assertEqual(list(Path(td).iterdir()),[p])

if __name__=='__main__':
    unittest.main()
