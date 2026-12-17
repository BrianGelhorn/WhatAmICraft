"""Tests for viral thumbnail specs (zero-Cairo, zero-spoiler) and Cairo renderer."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import cairo as ca

from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.generate import load_cards
from whatamicraft.engine.script.thumbnail_specs import (
    FAMILY_THEMES,
    THUMBNAIL_STYLES,
    assert_no_spoiler,
    build_thumbnail_plan,
    classify_family,
)
from whatamicraft.engine.visual.thumbnails import render_thumbnail, render_variants_sheet, save_thumbnail


def _surface_digest(surf: ca.ImageSurface) -> str:
    return hashlib.sha256(bytes(surf.get_data())).hexdigest()


class ThumbnailSpecsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_thumbnail_specs_is_pure_zero_cairo(self):
        code = (
            "import sys; sys.modules['cairo'] = None; "
            "from whatamicraft.engine.script.thumbnail_specs import build_thumbnail_plan, THUMBNAIL_STYLES; "
            "plan = build_thumbnail_plan({'id': 'magma_block', 'answer': ['MAGMA', 'BLOCK'], 'clues': []}); "
            "assert plan.family == 'heat' and plan.style in THUMBNAIL_STYLES"
        )
        res = subprocess.run(
            [sys.executable, '-c', code],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_zero_spoiler_across_entire_catalog_and_all_styles(self):
        self.assertGreater(len(self.cards), 20)
        for key, card in self.cards.items():
            for st in THUMBNAIL_STYLES:
                plan = build_thumbnail_plan(card, style=st)
                self.assertEqual(plan.style, st)
                self.assertIn(plan.family, FAMILY_THEMES)
                self.assertNotEqual(plan.decoy_material, appearance_key(card))
                assert_no_spoiler(plan, card)

    def test_spoiler_guard_rejects_leaked_block_name(self):
        card = self.cards['magma_block']
        with self.assertRaises(ValueError):
            build_thumbnail_plan(card, headline=('IS THIS', 'MAGMA?!'))

    def test_family_classification_covers_key_blocks(self):
        expected = {
            'magma_block': 'heat',
            'soul_sand': 'soul',
            'slime_block': 'bounce',
            'honey_block': 'bounce',
            'blue_ice': 'ice',
            'obsidian': 'portal',
            'note_block': 'music',
            'piston': 'redstone',
        }
        for block_id, family in expected.items():
            if block_id in self.cards:
                self.assertEqual(classify_family(self.cards[block_id]), family)

    def test_invalid_style_or_aspect_rejected(self):
        card = self.cards['magma_block']
        with self.assertRaises(ValueError):
            build_thumbnail_plan(card, style='unknown_style')
        with self.assertRaises(ValueError):
            build_thumbnail_plan(card, aspect='4:3')


class ThumbnailRendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_all_four_styles_render_distinct_9_16_images(self):
        card = self.cards['magma_block']
        digests = set()
        for st in THUMBNAIL_STYLES:
            surf = render_thumbnail(card, style=st, width=270, aspect='9:16')
            self.assertEqual((surf.get_width(), surf.get_height()), (270, 480))
            digests.add(_surface_digest(surf))
        self.assertEqual(len(digests), len(THUMBNAIL_STYLES))

    def test_production_dimensions_9_16_and_16_9(self):
        card = self.cards['blue_ice']
        v_surf = render_thumbnail(card, style='split_peek', width=1080, aspect='9:16')
        self.assertEqual((v_surf.get_width(), v_surf.get_height()), (1080, 1920))

        h_surf = render_thumbnail(card, style='macro_zoom', width=1280, aspect='16:9')
        self.assertEqual((h_surf.get_width(), h_surf.get_height()), (1280, 720))

    def test_different_blocks_produce_visually_distinct_covers(self):
        blocks = [b for b in ('magma_block', 'soul_sand', 'honey_block', 'blue_ice') if b in self.cards]
        digests = set()
        for b in blocks:
            surf = render_thumbnail(self.cards[b], style='split_peek', width=270)
            digests.add(_surface_digest(surf))
        self.assertEqual(len(digests), len(blocks))

    def test_thumbnail_never_renders_secret_block_material(self):
        """Hard visual spoiler guard: thumbnail rendering must NEVER draw appearance_key(card)."""
        import whatamicraft.engine.visual.art as art
        orig_texture = art.texture
        for block_id in ('magma_block', 'soul_sand', 'honey_block', 'blue_ice'):
            card = self.cards[block_id]
            seen = []

            def spy(name, face):
                seen.append(name)
                return orig_texture(name, face)

            art.texture = spy
            try:
                for st in THUMBNAIL_STYLES:
                    render_thumbnail(card, style=st, width=270, aspect='9:16')
            finally:
                art.texture = orig_texture
            self.assertNotIn(appearance_key(card), seen, f'{block_id} material leaked into thumbnail')

    def test_pipeline_stream_embeds_cover_as_frame_zero(self):
        import io
        from whatamicraft.engine.production.pipeline import stream

        card = self.cards['magma_block']
        cover = render_thumbnail(card, style='split_peek', width=90, aspect='9:16')
        cover_bytes = bytes(cover.get_data())

        def body_frame(t, w):
            s = ca.ImageSurface(ca.FORMAT_RGB24, w, w * 16 // 9)
            c = ca.Context(s)
            c.set_source_rgb(0.1, 0.2, 0.3)
            c.paint()
            return s

        body_bytes = bytes(body_frame(0.1, 90).get_data())
        frame_size = len(cover_bytes)
        for workers in (1, 2):
            buf = io.BytesIO()
            stream(body_frame, 90, 4, 30, workers, buf, first_frame=cover)
            out = buf.getvalue()
            self.assertEqual(len(out), 4 * frame_size)
            self.assertEqual(out[:frame_size], cover_bytes)
            self.assertEqual(out[frame_size:2 * frame_size], body_bytes)

    def test_save_thumbnail_and_variants_sheet(self):
        card = self.cards['honey_block']
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_png, plan = save_thumbnail(card, tmp_dir / 'honey.png', style='versus_bait', width=540)
            self.assertTrue(out_png.is_file())
            self.assertEqual(plan.style, 'versus_bait')
            loaded = ca.ImageSurface.create_from_png(str(out_png))
            self.assertEqual((loaded.get_width(), loaded.get_height()), (540, 960))

            sheet = render_variants_sheet(card, tmp_dir / 'sheet.png', tile_width=180)
            self.assertTrue(sheet.is_file())
            s_img = ca.ImageSurface.create_from_png(str(sheet))
            self.assertGreater(s_img.get_width(), 720)
            self.assertGreater(s_img.get_height(), 360)


if __name__ == '__main__':
    unittest.main()
