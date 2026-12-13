import unittest
from generate import load_cards
from formats09 import compile09
from short_script import compile_short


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
