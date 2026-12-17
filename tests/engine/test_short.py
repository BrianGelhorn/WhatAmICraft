"""Offline coverage for new editions and the legacy renderer."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np

from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.script.script_writer import (CUTS, LENGTH, REVEAL, STARTS, WINDOWS, assets, clip,
                           script, spoken)
from whatamicraft.engine.formats.formats import compile_short
from whatamicraft.engine.sound.short_audio import SR, cues, speech
from whatamicraft.engine.visual.short_scene import split_caption
from whatamicraft.engine.production.pipeline import stream


class ShortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_all_cards_have_three_drawable_shots(self):
        self.assertEqual(len(self.cards), 66)
        original = deepcopy(self.cards)
        for key, card in self.cards.items():
            with self.subTest(key=key):
                rows, lines = script(card)
                self.assertCountEqual(rows,card['clues'])
                self.assertEqual(len(lines),4)
                self.assertIn(key.replace('_',' '), lines[-1].lower())
                self.assertTrue(all(len(x)<=32 for x in lines[:3]))
                for line in lines[:3]:
                    self.assertTrue(all(split_caption(line)))
                    self.assertNotIn(key.replace('_',' '),line.lower())
                events = list(cues(card, rows))
                self.assertTrue(events)
                self.assertTrue(all(0 <= at < LENGTH for at,_,_ in events))
                (frame,_), meta = compile_short(card,'off')
                self.assertEqual(meta['lines'],lines)
                self.assertEqual(meta['voice'],'off')
                for t in (.12,2.92,5.81,6.55,7.04,8.28):
                    self.assertEqual(frame(t,108).get_height(),192)
        self.assertEqual(self.cards,original)

    def test_timing(self):
        self.assertLess(CUTS[1],3)
        self.assertLess(REVEAL,7)
        self.assertGreater(STARTS[-1],REVEAL)
        for start,duration,end in zip(STARTS,WINDOWS,(*CUTS[1:],LENGTH-.22),strict=True):
            self.assertLess(start+duration,end)
        card = self.cards['emerald_block']
        rows,_ = script(card)
        self.assertEqual(rows[0]['target'],'bit')
        self.assertLess(next(t for t,e,i in cues(card,rows) if e=='note_bit'),.1)
        self.assertEqual(script(self.cards['blue_ice'])[0][0]['action'],'boat')

    def test_cache_is_all_or_nothing(self):
        card = self.cards['blue_ice']
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertFalse(assets(card,'auto',root))
            for line in script(card)[1][:-1]:
                clip(line,root).touch()
            self.assertFalse(assets(card,'auto',root))
            with self.assertRaises(ValueError):
                assets(card,'kokoro',root)
            clip(script(card)[1][-1],root).touch()
            self.assertEqual(len(assets(card,'kokoro',root)),4)
            self.assertFalse(assets(card,'off',root))
            self.assertEqual(clip("can't",root),clip("can’t",root))
            self.assertNotEqual(clip('one',root),clip('two',root))
            self.assertIn('deep slate', spoken('deepslate diamond ore'))

    def test_stereo_and_voice_windows(self):
        from whatamicraft.engine.sound.short_audio import soundtrack
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'voice.wav'
            with wave.open(str(path),'wb') as out:
                out.setparams((1,2,24000,0,'NONE',''))
                out.writeframes((14000*np.sin(2*np.pi*201*np.arange(18000)/24000)).astype('<i2').tobytes())
            self.assertRaises(ValueError,speech,path,.4)
            self.assertEqual(len(speech(path,2)),36000)
            card = self.cards['emerald_block']
            for version in ('voice','off'):
                dst = Path(folder)/(version+'-mix.wav')
                soundtrack(dst,card=card,rows=script(card)[0],voices=[path]*4 if version=='voice' else [])
                with wave.open(str(dst),'rb') as f:
                    self.assertEqual((f.getframerate(),f.getnchannels(),f.getnframes()),(SR,2,SR*LENGTH))
                    raw = np.frombuffer(f.readframes(f.getnframes()),'<i2')
                    self.assertLess(np.max(abs(raw)),31000)
                    self.assertTrue(np.min(np.std(raw.reshape(LENGTH,-1),axis=1))>100)

    def test_parallel_and_loop(self):
        (frame,_),_ = compile_short(self.cards['emerald_block'],'off')
        self.assertEqual(bytes(frame(0,144).get_data()), bytes(frame(LENGTH-1/30,144).get_data()))
        tracks = []
        for workers in (1,2):
            dest = io.BytesIO()
            stream(frame,144,LENGTH,1,workers,dest)
            tracks.append(dest.getvalue())
        self.assertEqual(*tracks)

    def test_snappy_style_preserves_funnel_order(self):
        card = self.cards['magma_block']
        rows, lines = script(card, style='snappy')
        self.assertEqual([r['fact'] for r in rows], [r['fact'] for r in card['clues']])
        self.assertEqual(len(lines), 4)
        self.assertIn('magma block', lines[-1].lower())
        for line in lines[:3]:
            self.assertNotIn('magma block', line.lower())


if __name__=='__main__':
    unittest.main()
