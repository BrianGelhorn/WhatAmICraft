"""Unit tests for the migrated A6c Snappy pipeline (cues + 116 BPM ASMR audio + 4-stage Cairo layers)."""
import base64
from pathlib import Path
import tempfile
import unittest

from composer import compose
from difficulty import check
from knowledge import read
import pacing_check as pc
from snappy_audio import render_snappy_audio
from snappy_cues import build_cues
from snappy_layers import STAGE_IDS, compose_frame, inspect_layers


class SnappyPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = {k: check(v) for k, v in compose(read()).items()}

    def test_all_blocks_build_valid_cognitive_pacing_cues(self):
        self.assertGreaterEqual(len(self.cards), 15)
        for bid, card in self.cards.items():
            cues = build_cues(card)
            rep = pc.validate_cues(cues)
            self.assertTrue(rep.ok, f'{bid} failed pacing: {rep.failures}')
            self.assertEqual(len(cues['clues']), 3)
            # Ensure clues never leak the answer name
            ans = cues['answer'].lower()
            for clue in cues['clues']:
                self.assertNotIn(ans, clue['text'].lower(), f'{bid} leaked answer in clue: {clue["text"]}')

    def test_snappy_audio_passes_continuity_for_multiple_themes(self):
        with tempfile.TemporaryDirectory() as td:
            for bid in ('magma_block', 'blue_ice', 'redstone_block'):
                cues = build_cues(self.cards[bid])
                wav = Path(td) / f'{bid}.wav'
                stats, pcm = render_snappy_audio(wav, cues, return_pcm=True)
                self.assertTrue(wav.is_file())
                self.assertEqual(stats['bpm'], 116)
                self.assertEqual(stats['duration_sec'], cues['total'])
                rep = pc.validate_pcm_continuity(pcm, stats['sr'], cues)
                self.assertTrue(rep.ok, f'{bid} audio continuity failed: {rep.failures}')

    def test_snappy_layers_are_progressive_and_seamless_loop(self):
        card = self.cards['magma_block']
        cues = build_cues(card)
        layers = inspect_layers(w=144, card=card, cues=cues)
        self.assertEqual(tuple(layers.keys()), STAGE_IDS)
        for idx in range(4):
            pngs = [layers[sid]['frames'][idx]['png'] for sid in STAGE_IDS]
            self.assertEqual(len(set(pngs)), 4, f'Stage snapshots collided at slot {idx}')
            for sid in STAGE_IDS:
                raw = base64.b64decode(layers[sid]['frames'][idx]['png'])
                iso = base64.b64decode(layers[sid]['raw_frames'][idx]['png'])
                self.assertTrue(raw.startswith(b'\x89PNG'))
                self.assertTrue(iso.startswith(b'\x89PNG'))
                if sid != 'backdrop':
                    self.assertNotEqual(raw, iso)
        # Seamless loop check: first frame == last frame
        f0 = bytes(compose_frame(0.0, 144, card=card, cues=cues).get_data())
        f_end = bytes(compose_frame((cues['total'] * 30 - 1) / 30.0, 144, card=card, cues=cues).get_data())
        self.assertEqual(f0, f_end)

    def test_compile_snappy_is_edition_10(self):
        from formats09 import compile_snappy
        (frame_fn, sound_fn), meta = compile_snappy(self.cards['magma_block'], voice='off')
        self.assertEqual(meta['edition'], 10)
        self.assertEqual(meta['style'], 'snappy')
        self.assertGreaterEqual(meta['seconds'], 19)
        self.assertTrue(callable(frame_fn) and callable(sound_fn))


if __name__ == '__main__':
    unittest.main()
