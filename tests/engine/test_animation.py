"""Time sampling, scene isolation and Standard episodes with an epilogue."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import unittest
from unittest.mock import patch
from whatamicraft.engine.visual.animation import swim, handoff, cube_pose
from whatamicraft.engine.visual.animation_life import acting
from whatamicraft.engine.formats.formats import compile_quiz
from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.script.quiz_cues import build_cues, natural_profile
from whatamicraft.engine.visual.quiz_layers import compose_frame


class AnimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()
        cls.magma = cls.cards['magma_block']

    def test_no_wait_no_reversal_no_vertical_snap(self):
        for up in [True, False]:
            for fps in [15, 30, 60]:
                y = [swim('duck', i/fps, 4.4, up).y for i in range(round(4.4*fps)+1)]
                speed = [(b-a)*fps*(-1 if up else 1) for a,b in zip(y,y[1:])]
                self.assertGreater(min(speed), 24)
                self.assertLess(max(speed), 94)
                self.assertAlmostEqual(abs(y[-1]-y[0]), 266)
                self.assertLess(max(abs(b-a)*fps for a,b in zip(speed,speed[1:])), 48)

    def test_same_pose_out_of_order_different_variants(self):
        first = swim('magma', 1.25, 4.4)
        swim('magma', 3., 4.4)
        self.assertEqual(first, swim('magma', 1.25, 4.4))
        self.assertNotEqual(first, swim('other', 1.25, 4.4))
        self.assertNotEqual(cube_pose('a',1), cube_pose('b',1))
        self.assertEqual(acting('abc',0,0).blink, 0.)
        self.assertEqual(handoff(2.7)[1], 0.)
        self.assertEqual(handoff(3.4)[:2], (1.,1.))

    def test_catalog_compilation_and_frames(self):
        for key, card in self.cards.items():
            with self.subTest(key=key):
                (frame,_),meta = compile_quiz(card, 'off', epilogue='auto')
                self.assertEqual(meta['bpm'],110)
                self.assertIsNotNone(meta['epilogue'])
                self.assertIn(meta['epilogue_id'], ('mallow_share', 'crown_bounce', 'high_wing'))
                for t in ('clue1','clue2','clue3','reveal'):
                    frame(meta['cues'][t]+.4,90)

    def test_only_one_duck_during_water_and_no_overlay_on_gift(self):
        q = natural_profile(build_cues(self.magma), card=self.magma)
        with patch('whatamicraft.engine.visual.mix_art.duck') as draw, patch('whatamicraft.engine.visual.epilogues.duck') as pair:
            compose_frame(q['clue2']+.5,144,card=self.magma,cues=q)
            draw.assert_called_once()
            self.assertIn('face',draw.call_args.kwargs)
            pair.assert_not_called()
            with patch('whatamicraft.engine.visual.quiz_layers.label') as label:
                compose_frame(q['epilogue']+1,144,card=self.magma,cues=q)
                self.assertEqual(pair.call_count,2)
                label.assert_not_called()

    def test_take_is_reproducible_and_loop_closes(self):
        def sample(n):
            (frame,_),meta = compile_quiz(self.magma, 'off', epilogue='auto', take=n)
            self.assertEqual(bytes(frame(0,144).get_data()),bytes(frame(meta['seconds']-1/30,144).get_data()))
            return bytes(frame(meta['cues']['clue2']+.4,144).get_data())
        self.assertEqual(sample(1),sample(1))
        self.assertNotEqual(sample(1),sample(2))

    def test_pulse_changes_music_not_reading_or_speech(self):
        for card in (self.magma, self.cards['blue_ice']):
            plain = natural_profile(build_cues(card), card=card)
            plain['animation_key'] = card['id']
            from whatamicraft.engine.script.fragments import choreograph
            choreograph(plain, card['id'], {clue['action'] for clue in plain['clues']})
            pulse = compile_quiz(card, 'off', epilogue='auto')[1]['cues']
            self.assertEqual(pulse['bpm'], 110)
            for field, value in plain.items():
                if field not in ('pulse', 'bpm'):
                    self.assertEqual(value, pulse[field], field)

    def test_pulse_swim_continuous_and_early(self):
        y = [swim('duck', i/30, 4.4, pulse=True).y for i in range(133)]
        self.assertTrue(all(0 < b-a < 3.3 for a,b in zip(y,y[1:])))
        self.assertGreater(y[30], swim('duck', 1, 4.4).y)
        self.assertAlmostEqual(y[-1]-y[0], 266)

    def test_pulse_duck_positions_and_quiet_decision(self):
        (frame,_),meta = compile_quiz(self.magma, 'off', epilogue='auto')
        q = meta['cues']
        with patch('whatamicraft.engine.visual.epilogues.duck') as duck:
            frame(1.1,144)
            duck.assert_called_once()
            duck.reset_mock()
            for t in (q['clue1']+.3, q['clue3']+.1, q['lock']+.4, q['cta']+.3):
                frame(t,144)
            duck.assert_not_called()
            frame(q['clue3_end']+.32,144)
            duck.assert_called_once()
            duck.reset_mock()
            frame(q['epilogue']+2.88,144)
            self.assertEqual(duck.call_count,2)
            self.assertLess(duck.call_args.args[2],1169)
