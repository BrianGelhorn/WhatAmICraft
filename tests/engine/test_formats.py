from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import unittest
from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.formats.formats import compile09, compile_short


class FormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_macro_catalog(self):
        for key, card in self.cards.items():
            with self.subTest(key=key):
                (frame, _), meta = compile09(card, 'off', 'macro')
                self.assertEqual(meta['edition'], 9)
                self.assertEqual(meta['shots'][0], 'texture')
                self.assertEqual(len(meta['lines']), 4)
                for t in (.1, 2.4, 4.75, 7.3):
                    self.assertEqual(frame(t, 270).get_height(), 480)

    def test_loop_and_rollback(self):
        card = self.cards['magma_block']
        for mode in ('macro', 'dive', 'duel'):
            (frame, _), meta = compile09(card, 'off', mode)
            self.assertEqual(bytes(frame(0, 270).get_data()), bytes(frame(269/30, 270).get_data()))
            self.assertEqual(meta['visual_format'], mode)
        self.assertEqual(compile_short(card, 'off')[1]['edition'], 8)

    def test_do_not_invent_facts(self):
        for mode in ('duel','dive'):
            with self.assertRaises(ValueError):
                compile09(self.cards['ice'], 'off', mode)
