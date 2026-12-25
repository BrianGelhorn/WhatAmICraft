"""Offline regression tests for continuous Alex takes, no ElevenLabs key required."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from whatamicraft.studio import voice_synth as v


def ms(value):
    return round(value * v.SR / 1000)


def take():
    # Alternating polarity makes even a short leak detectable after normalization.
    names = 'intro clue1 clue2_bridge clue2 clue3_bridge clue3 lock reveal cta'.split()
    raw = np.zeros(ms(500 * len(names)), dtype=np.float32)
    matched = []
    for i, name in enumerate(names):
        base = i * 500
        raw[ms(base + 40):ms(base + 440)] = (-1)**i * .15
        # Late end, late next onset: old fixed padding leaks 25 ms and
        # then drops the beginning of the next word.
        matched.append((name, [dict(word=name, start=(base + 150)/1000, end=(base + 530)/1000)]))
    return raw, matched


class VoiceCuts(unittest.TestCase):
    def test_tags_punctuation_and_split_words_do_not_move_boundaries(self):
        words = [dict(word=w) for w in '[excited] See through! — [curious] Not yet?'.split()]
        segments = [('a', '', 'See-through!'), ('b', '', 'Not yet?')]
        self.assertEqual(v._match_segments(words, segments), [('a', words[1:3]), ('b', words[5:])])
        for bad in (words[:-1], words + [dict(word='extra')]):
            with self.assertRaisesRegex(ValueError, 'Alex'):
                v._match_segments(bad, segments)

    def test_every_phrase_is_complete_and_only_plays_once(self):
        raw, matched = take()
        pcm, cues = v._build_timed_audio(raw, matched, {})
        self.assertEqual(np.count_nonzero(pcm), np.count_nonzero(raw))
        for i, ((name, _), word) in enumerate(zip(matched, cues['words'], strict=True)):
            start = ms(200) if not i else round(cues[name] * v.SR)
            stop = round(cues[matched[i+1][0]] * v.SR) if i < 8 else len(pcm)
            part = pcm[start:stop]
            with self.subTest(name=name):
                self.assertEqual(np.count_nonzero(part), ms(400))
                self.assertTrue(np.all(part * (-1)**i >= 0))
                self.assertEqual(part[0], 0)
                self.assertEqual(part[-1], 0)
                self.assertTrue(start/v.SR <= word['start'] < word['end'] <= stop/v.SR)
        self.assertGreaterEqual(cues['clue2_bridge'] - cues['clue1'], 2.5)

    def test_overlapping_timestamps_do_not_duplicate_samples(self):
        raw, matched = take()
        matched[1][1][0]['start'] = .51
        ranges = v._speech_ranges(raw, matched)
        for (_, end), (start, _) in zip(ranges, ranges[1:]):
            self.assertLessEqual(end, start)
            self.assertFalse(raw[end:start].any())

    def test_no_safe_cut_or_abrupt_eof_is_rejected_before_fading(self):
        raw, matched = take()
        raw[ms(440):ms(540)] = .1
        with self.assertRaisesRegex(ValueError, 'intro y clue1'):
            v._build_timed_audio(raw, matched, {})
        raw, matched = take()
        with self.assertRaisesRegex(ValueError, 'cortado en cta'):
            v._build_timed_audio(raw[:-ms(60)], matched, {})

    def test_detached_tail_is_not_hidden_by_final_silence(self):
        raw, matched = take()
        raw = np.r_[raw, np.zeros(ms(60)), np.full(ms(25), .1), np.zeros(ms(100))]
        with self.assertRaisesRegex(ValueError, 'fragmento aislado.*cta'):
            v._build_timed_audio(raw, matched, {})

    @patch.object(v.http.client, 'HTTPSConnection')
    def test_failed_take_is_saved_for_review_not_charged_twice(self, connection):
        raw, matched = take()
        segments = [(name, '', name) for name, _ in matched]
        raw[ms(440):ms(540)] = .1
        alignment = dict(characters=[], character_start_times_seconds=[], character_end_times_seconds=[])
        for name, (word,) in matched:
            for ch in name + ' ':
                alignment['characters'].append(ch)
                alignment['character_start_times_seconds'].append(word['start'])
                alignment['character_end_times_seconds'].append(word['end'])
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.getheader.return_value = '50'
        response.read.return_value = json.dumps(dict(
            audio_base64=base64.b64encode((raw * 32767).astype('<i2').tobytes()).decode(),
            alignment=alignment))
        with tempfile.TemporaryDirectory() as tmp, patch.object(v, 'script_segments', return_value=segments):
            root = Path(tmp)
            folder = root / 'narration/alex/test'
            (root / 'narration').mkdir()
            (root / 'narration/elevenlabs.json').write_text('{"key":"fake"}')
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'intro y clue1'):
                    v.ensure_alex_voice({'id': 'test'}, root)
            connection.return_value.request.assert_called_once()
            self.assertTrue((folder / 'alex-raw.wav').exists())
            self.assertFalse((folder / 'standard-timed.wav').exists())
            self.assertFalse((folder / 'standard-cues.json').exists())

    @patch.object(v.http.client, 'HTTPSConnection', side_effect=AssertionError('network'))
    def test_repair_from_raw_only_once_and_preserve_special_editions(self, _network):
        raw, matched = take()
        segments = [(name, '', name) for name, _ in matched]
        with tempfile.TemporaryDirectory() as tmp, patch.object(v, 'script_segments', return_value=segments):
            root = Path(tmp)
            folder = root / 'narration/alex/test'
            folder.mkdir(parents=True)
            timed = folder / 'standard-timed.wav'
            timed.write_bytes(b'old')
            cues = folder / 'standard-cues.json'
            cues.write_text('{"epilogue": 21.75}')
            meta = dict(voice_id=v.VOICE_ID, script=' '.join(n for n, _ in matched),
                        words=[w[0] for _, w in matched])
            (folder / 'alex-meta.json').write_text(json.dumps(meta))
            with wave.open(str(folder / 'alex-raw.wav'), 'wb') as w:
                w.setparams((1, 2, v.SR, 0, 'NONE', ''))
                w.writeframes((raw * 32767).astype('<i2').tobytes())
            card = {'id': 'test'}
            v.ensure_alex_voice(card, root)
            self.assertEqual(timed.read_bytes(), b'old')
            cues.write_text('{}')
            _, updated, info = v.ensure_alex_voice(card, root, allow_tts=False)
            self.assertEqual(info['cost'], 0)
            self.assertEqual(updated['splice_version'], v.SPLICE_VERSION)
            with wave.open(str(timed)) as w:
                self.assertEqual(w.getnframes(), updated['total'] * v.SR)
            with patch.object(v, '_save_timed', side_effect=AssertionError('rebuilt')):
                self.assertEqual(v.ensure_alex_voice(card, root)[1], updated)

class OpeningVoiceTests(unittest.TestCase):
    def test_long_intro_preserves_end_without_borrowing_clue(self):
        from whatamicraft.engine.sound.intro_audio import _opening_voice
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp)/'alex.wav'
            x = np.zeros(4*48000, dtype='<i2')
            x[48000:round(2.85*48000)] = 4000
            x[3*48000:] = -5000
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,48000,0,'NONE',''))
                w.writeframes(x.tobytes())
            out = _opening_voice(wav,4*48000,3.)
            self.assertTrue(np.array_equal(out[:3*48000],x[:3*48000]/32768))
            self.assertFalse(out[3*48000:].any())
            with self.assertRaisesRegex(ValueError, 'recortar'):
                _opening_voice(wav,2*48000,3.)
