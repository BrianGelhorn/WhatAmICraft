"""Tests for nearest-neighbor Minecraft JAR / resource pack texture loading."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

import cairo as ca

from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.generate import load_cards
import whatamicraft.engine.visual.mc_textures as mct


class MinecraftTextureLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_custom_non_minecraft_materials_return_none(self):
        for name in ('mystery', 'plinth', 'fluff', 'beak', 'wing', 'eye', 'handle'):
            self.assertIsNone(mct.resolve_stem(name, 0))
            self.assertIsNone(mct.resolve_stem(name, 2))

    def test_articulated_piston_parts_and_raw_block_ids_resolve(self):
        self.assertEqual(mct.resolve_stem('base', 0), 'piston_side')
        self.assertEqual(mct.resolve_stem('base', 2), 'piston_inner')
        self.assertEqual(mct.resolve_stem('head', 2), 'piston_top_sticky')
        self.assertEqual(mct.resolve_stem('rod', 0), 'oak_planks')
        self.assertEqual(mct.resolve_stem('crying_obsidian', 0), 'crying_obsidian')
        if mct.active_source() is not None:
            for mat in ('base', 'rod', 'head', 'crying_obsidian'):
                for face in (0, 2):
                    surf = mct.load_face(mat, face)
                    self.assertIsNotNone(surf, f'{mat} face {face} failed to load')
                    self.assertEqual((surf.get_width(), surf.get_height()), (384, 384))

    def test_every_catalog_material_resolves_and_loads_if_jar_present(self):
        has_jar = mct.active_source() is not None
        for key, card in self.cards.items():
            mat = appearance_key(card)
            for face in (0, 1, 2):
                stem = mct.resolve_stem(mat, face)
                self.assertIsNotNone(stem, f'{key} ({mat}) face {face} did not resolve')
                if has_jar:
                    surf = mct.load_face(mat, face)
                    self.assertIsNotNone(surf, f'{key} ({mat} -> {stem}) missing in local JAR')
                    self.assertEqual((surf.get_width(), surf.get_height()), (384, 384))

    def test_env_off_disables_jar_and_falls_back(self):
        prev = os.environ.get('WAC_TEXTURE_PACK')
        os.environ['WAC_TEXTURE_PACK'] = 'off'
        try:
            self.assertIsNone(mct.active_source())
            self.assertIsNone(mct.load_face('mix:magma_block', 0))
        finally:
            if prev is None:
                os.environ.pop('WAC_TEXTURE_PACK', None)
            else:
                os.environ['WAC_TEXTURE_PACK'] = prev

    def test_custom_zip_texture_pack_override_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            png_path = tmp_dir / 'red.png'
            s = ca.ImageSurface(ca.FORMAT_ARGB32, 16, 16)
            c = ca.Context(s)
            c.set_source_rgb(1.0, 0.0, 0.5)
            c.paint()
            s.write_to_png(str(png_path))

            pack_zip = tmp_dir / 'custom_pack.zip'
            with zipfile.ZipFile(pack_zip, 'w') as zf:
                zf.write(png_path, 'assets/minecraft/textures/block/magma.png')

            prev = os.environ.get('WAC_TEXTURE_PACK')
            os.environ['WAC_TEXTURE_PACK'] = str(pack_zip)
            try:
                loaded = mct.load_face('mix:magma_block', 0)
                self.assertIsNotNone(loaded)
                self.assertEqual((loaded.get_width(), loaded.get_height()), (384, 384))
                # RGB24 pixel order in little-endian Cairo is B, G, R, X
                raw = bytes(loaded.get_data()[:4])
                self.assertGreater(raw[2], 240)  # strong red channel
                self.assertLess(raw[1], 15)      # near-zero green channel
            finally:
                if prev is None:
                    os.environ.pop('WAC_TEXTURE_PACK', None)
                else:
                    os.environ['WAC_TEXTURE_PACK'] = prev


if __name__ == '__main__':
    unittest.main()
