"""Unit tests for cognitive pacing rules and PCM continuity in engine/pacing_check.py."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import unittest
import numpy as np

import whatamicraft.engine.quality.pacing_check as pc


def valid_sample_cues():
    words = []
    t = 0.15
    for idx in range(44):
        words.append({'word': f'w{idx}', 'start': round(t, 3), 'end': round(t + 0.27, 3)})
        t += 0.34
    return {
        'mode': 'standard',
        'total': 19,
        'clue1': 2.50, 'clue1_end': 4.70,
        'clue2_bridge': 5.68, 'clue2': 6.46, 'clue2_end': 8.69,
        'clue3_bridge': 9.88, 'clue3': 10.65, 'clue3_end': 12.90,
        'lock': 13.78, 'reveal': 15.66, 'cta': 16.90,
        'words': words,
        'text_cards': [
            {'id': 'intro', 'text': 'GUESS THE MINECRAFT BLOCK', 'start': 0.0, 'end': 2.50},
            {'id': 'clue1', 'text': 'Clue one: glowing cracks!', 'start': 2.50, 'end': 5.68},
            {'id': 'clue2', 'text': 'Underwater, it drags you down!', 'start': 5.68, 'end': 9.88},
            {'id': 'clue3', 'text': 'Fire burns forever on top!', 'start': 9.88, 'end': 13.78},
            {'id': 'lock', 'text': 'GOT IT?', 'start': 13.78, 'end': 15.66},
            {'id': 'reveal', 'text': 'MAGMA BLOCK!', 'start': 15.66, 'end': 16.90},
            {'id': 'cta', 'text': 'Drop your score! 3 / 2 / 1', 'start': 16.90, 'end': 18.75},
        ],
    }


class PacingCheckTests(unittest.TestCase):
    def test_valid_standard_passes(self):
        rep = pc.validate_cues(valid_sample_cues())
        self.assertTrue(rep.ok, rep.failures)

    def test_rejects_short_post_clue_beat(self):
        cues = valid_sample_cues()
        cues['clue2_bridge'] = cues['clue1_end'] + 0.15
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('clue1_processing_beat' in f for f in rep.failures))

    def test_rejects_excessively_long_pause(self):
        cues = valid_sample_cues()
        cues['clue2_bridge'] = cues['clue1_end'] + 2.10
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('clue1_processing_beat' in f for f in rep.failures))

    def test_rejects_short_final_recall(self):
        cues = valid_sample_cues()
        cues['reveal'] = cues['clue3_end'] + 1.10
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('final_recall' in f for f in rep.failures))

    def test_rejects_flashing_text_card_and_high_cps(self):
        cues = valid_sample_cues()
        cues['text_cards'].append({
            'id': 'flash_bridge', 'text': 'STILL GUESSING? 2 POINTS', 'start': 5.68, 'end': 6.20,
        })
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('flash_bridge' in f and 'dwell' in f for f in rep.failures))
        self.assertTrue(any('flash_bridge' in f and 'cps' in f for f in rep.failures))

    def test_rejects_rushed_speech_wpm(self):
        cues = valid_sample_cues()
        cues['words'] = [{'word': f'w{i}', 'start': i * 0.18, 'end': i * 0.18 + 0.14} for i in range(44)]
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('speech_wpm' in f for f in rep.failures))

    def test_rejects_short_intro(self):
        cues = valid_sample_cues()
        cues['clue1'] = 1.40
        rep = pc.validate_cues(cues)
        self.assertFalse(rep.ok)
        self.assertTrue(any('intro_sec' in f for f in rep.failures))

    def test_pcm_continuity_detects_silence_and_clipping(self):
        cues = valid_sample_cues()
        sr = 48000
        t = np.arange(cues['total'] * sr) / sr
        good = np.sin(2 * np.pi * 220 * t) * 0.12
        self.assertTrue(pc.validate_pcm_continuity(good, sr, cues).ok)

        silent = good.copy()
        silent[int(5.0 * sr):int(5.5 * sr)] = 0.0
        self.assertFalse(pc.validate_pcm_continuity(silent, sr, cues).ok)

        clipped = good * 10.0
        self.assertFalse(pc.validate_pcm_continuity(clipped, sr, cues).ok)


if __name__ == '__main__':
    unittest.main()
