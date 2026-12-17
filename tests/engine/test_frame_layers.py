"""Unit tests for the 4-stage Cairo frame pipeline (backdrop -> subject -> fx -> overlay)."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import base64
from pathlib import Path
import tempfile
import unittest

from whatamicraft.engine.visual.frame_layers import STAGE_IDS, STAGE_VIDEO_FILES, compose_frame, inspect_layers, render_stage_videos
from whatamicraft.engine.formats.formats import frame as f09_frame, setup
from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.sound.short_audio import soundtrack


class FrameLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.card = load_cards()['magma_block']
        cls.rows, cls.lines = setup(cls.card, 'macro')

    def test_each_stage_adds_visible_pixels(self):
        for t in (1.2, 3.4, 7.6):
            snapshots = [
                bytes(compose_frame(t, 180, card=self.card, mode='macro',
                                    rows=self.rows, lines=self.lines, until=sid).get_data())
                for sid in STAGE_IDS
            ]
            # Every consecutive stage must visibly alter the image!
            for idx in range(1, len(snapshots)):
                self.assertNotEqual(
                    snapshots[idx - 1], snapshots[idx],
                    f'Stage {STAGE_IDS[idx]} did not modify frame at t={t}',
                )
            # Final stage matches formats.frame()
            full = bytes(f09_frame(t, 180, card=self.card, mode='macro',
                                   rows=self.rows, lines=self.lines).get_data())
            self.assertEqual(snapshots[-1], full)

    def test_inspect_layers_produces_progressive_pngs(self):
        layers = inspect_layers([('Macro', 1.2), ('Pista 2', 3.4), ('Revelación', 7.6)],
                                w=144, card=self.card, mode='macro', rows=self.rows, lines=self.lines)
        self.assertEqual(tuple(layers.keys()), STAGE_IDS)
        for sid in STAGE_IDS:
            self.assertEqual(len(layers[sid]['frames']), 3)
            self.assertEqual(len(layers[sid]['raw_frames']), 3)
            for fr, rfr in zip(layers[sid]['frames'], layers[sid]['raw_frames']):
                raw = base64.b64decode(fr['png'])
                iso = base64.b64decode(rfr['png'])
                self.assertTrue(raw.startswith(b'\x89PNG'))
                self.assertTrue(iso.startswith(b'\x89PNG'))
                if sid != 'backdrop':
                    self.assertNotEqual(raw, iso)

    def test_render_stage_videos_writes_all_mp4s(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            wav = td / 'audio.wav'
            soundtrack(wav, card=self.card, rows=self.rows, voices=())
            meta = render_stage_videos(td, card=self.card, mode='macro', rows=self.rows, lines=self.lines,
                                       wav_path=wav, w=180, fps=6, duration=1)
            for fname in (*STAGE_VIDEO_FILES, 'final.mp4'):
                path = td / fname
                self.assertTrue(path.is_file(), f'Missing {fname}')
                self.assertGreater(path.stat().st_size, 2000, f'Empty {fname}')
            self.assertEqual(meta['frames'], 6)


if __name__ == '__main__':
    unittest.main()
