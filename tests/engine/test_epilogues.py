"""Contract tests for the plug-in epilogue registry, gestures, reusable actions, and declarative SFX."""
from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from whatamicraft.engine.visual.shots import ACTIONS
from whatamicraft.engine.visual.animation import trajectory
from whatamicraft.engine.script.epilogue_specs import (
    DEFAULT_EPILOGUE,
    EPILOGUE_SPECS,
    clue_sfx,
    epilogue_sfx,
    has_water_before,
    select_epilogue,
    uses_soul_flame,
)
from whatamicraft.engine.visual.epilogues import EPILOGUES
from whatamicraft.engine.formats.formats import compile_quiz
from whatamicraft.engine.generate import load_cards
import whatamicraft.engine.quality.pacing_check as pc


class EpilogueContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def test_specs_and_registry_match_1_to_1(self):
        self.assertEqual(set(EPILOGUE_SPECS.keys()), set(EPILOGUES.keys()))
        self.assertIn(DEFAULT_EPILOGUE, EPILOGUES)
        self.assertGreaterEqual(len(EPILOGUES), 3)
        self.assertIn('sticky_piston', ACTIONS)

    def test_epilogue_specs_is_pure_zero_cairo(self):
        code = (
            "import sys; sys.modules['cairo'] = None; "
            "from whatamicraft.engine.script.epilogue_specs import select_epilogue, epilogue_sfx, EPILOGUE_SPECS; "
            "assert select_epilogue({'id': 'magma_block', 'clues': []}) == 'mallow_share'; "
            "assert select_epilogue({'id': 'slime_block', 'clues': []}) == 'crown_bounce'; "
            "assert select_epilogue({'id': 'blue_ice', 'clues': []}) == 'high_wing'; "
            "assert len(epilogue_sfx('crown_bounce', pulse=True)) >= 4"
        )
        res = subprocess.run(
            [sys.executable, '-B', '-c', code],
            cwd=str(Path(__file__).resolve().parents[2]),
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_family_selection_and_override(self):
        self.assertEqual(select_epilogue(self.cards['magma_block']), 'mallow_share')
        self.assertEqual(select_epilogue(self.cards['soul_sand']), 'mallow_share')
        self.assertEqual(select_epilogue(self.cards['netherite_block']), 'mallow_share')
        self.assertTrue(uses_soul_flame(self.cards['soul_sand']))
        self.assertFalse(uses_soul_flame(self.cards['magma_block']))

        self.assertEqual(select_epilogue(self.cards['slime_block']), 'crown_bounce')
        self.assertEqual(select_epilogue(self.cards['honey_block']), 'crown_bounce')
        self.assertEqual(select_epilogue(self.cards['piston']), 'crown_bounce')

        self.assertEqual(select_epilogue(self.cards['blue_ice']), 'high_wing')
        self.assertEqual(select_epilogue(self.cards['obsidian']), 'high_wing')
        self.assertEqual(select_epilogue(self.cards['diamond_block']), 'high_wing')

        # Override works and invalid override raises ValueError
        self.assertEqual(select_epilogue(self.cards['blue_ice'], override='mallow_share'), 'mallow_share')
        with self.assertRaises(ValueError):
            select_epilogue(self.cards['blue_ice'], override='does_not_exist')

    def test_each_epilogue_renders_distinct_materials_and_passes_audio_continuity(self):
        # Every epilogue must accept arbitrary compatible blocks and render distinct frames
        # (proving it uses the revealed `material` rather than hardcoding a single block).
        trios = {
            'mallow_share': ('magma_block', 'soul_sand', 'netherite_block'),
            'crown_bounce': ('slime_block', 'honey_block', 'piston'),
            'high_wing': ('blue_ice', 'obsidian', 'diamond_block'),
        }
        with tempfile.TemporaryDirectory() as td:
            for ep_id, block_ids in trios.items():
                ep_frames = set()
                for bid in block_ids:
                    card = self.cards[bid]
                    (frame, sound), meta = compile_quiz(card, 'off', epilogue='auto')
                    self.assertEqual(meta['epilogue_id'], ep_id)
                    self.assertIsNotNone(meta['epilogue'])
                    # Frame inside epilogue has zero overlay text and differs by block material
                    raw = bytes(frame(meta['epilogue'] + 1.8, 144).get_data())
                    ep_frames.add(raw)
                    # Declarative SFX audio passes continuity check
                    wav = Path(td) / f'{bid}.wav'
                    stats, pcm = sound(wav, return_pcm=True)
                    rep = pc.validate_pcm_continuity(pcm, stats['sr'], meta['cues'])
                    self.assertTrue(rep.ok, f'{bid} ({ep_id}) failed audio: {rep.failures}')
                self.assertEqual(len(ep_frames), 3, f'{ep_id} did not vary across {block_ids}')

    def test_dry_off_and_curious_duck_are_reusable_across_blocks(self):
        self.assertTrue(has_water_before([{'theme': 'neutral'}, {'theme': 'water'}, {'theme': 'fire'}], 2))
        self.assertFalse(has_water_before([{'theme': 'neutral'}, {'theme': 'neutral'}, {'theme': 'fire'}], 2))
        self.assertFalse(has_water_before([{'theme': 'neutral'}, {'theme': 'water'}, {'theme': 'water'}], 2))

        # Curious duck runs on ANY block in pulse mode (e.g. blue_ice, honey_block, slime_block)
        for bid in ('blue_ice', 'honey_block', 'slime_block'):
            (frame, _), _ = compile_quiz(self.cards[bid], 'off', epilogue='auto')
            with patch('whatamicraft.engine.visual.epilogues.duck') as duck_mock:
                frame(1.1, 144)
                duck_mock.assert_called_once()

        # A water shot can now open an episode. Check both transitions.
        for bid, dry_after in [('ice', 1), ('magma_block', 2), ('soul_sand', 2), ('blue_ice', None)]:
            (frame, _), meta = compile_quiz(self.cards[bid], 'off', epilogue='auto')
            q = meta['cues']
            for n in (2, 3):
                with self.subTest(bid=bid, clue=n), patch('whatamicraft.engine.visual.epilogues.dry_off') as dry_mock:
                    frame(q[f'clue{n}_end'] + 0.2, 144)
                    self.assertEqual(dry_mock.call_count, int(dry_after == n - 1))

    def test_new_materials_match_declared_families_without_known_ids(self):
        for spec in EPILOGUE_SPECS.values():
            for tag in spec.families:
                self.assertEqual(select_epilogue({'id': 'new', 'tags': [tag]}), spec.id)
                self.assertEqual(select_epilogue({'id': 'new', 'family': tag}), spec.id)
        self.assertEqual(clue_sfx('sticky_piston', pulse=True), clue_sfx('lift', pulse=True))

    def test_bounce_audio_lands_on_contact_in_short_and_cached_tails(self):
        from whatamicraft.engine.visual.epilogues import crown_bounce
        for length in (4., 4.25):
            events = epilogue_sfx('crown_bounce', pulse=True, duration=length)
            contacts = [ev.offset for ev in events if ev.kind == 'bounce']
            self.assertEqual(len(contacts), 4)
            for sec in contacts:
                with patch('whatamicraft.engine.visual.epilogues.trajectory', wraps=trajectory) as path:
                    import cairo
                    ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 90, 160))
                    ctx.scale(1 / 12, 1 / 12)
                    crown_bounce(ctx, sec, length, 'jelly', pulse=True)
                    self.assertAlmostEqual(trajectory(*path.call_args.args), 0., places=6)

    def test_no_double_tail_or_wrong_family_on_cached_voice(self):
        from whatamicraft.engine.script.quiz_cues import build_cues
        card = self.cards['slime_block']
        cached = build_cues(card)
        cached.update(total=26, epilogue=21.75)
        with patch('whatamicraft.engine.formats.formats.load_cached_voice', return_value=(None, cached)):
            for ending in (None, 'auto'):
                _, meta = compile_quiz(card, epilogue=ending)
                self.assertEqual(meta['seconds'], 26)
                self.assertEqual(meta['epilogue'], 21.75)
                self.assertEqual(meta['epilogue_id'], 'crown_bounce')
        _, meta = compile_quiz(card, 'off', epilogue='high_wing')
        self.assertEqual(meta['style'], 'standard')
        self.assertEqual(meta['epilogue_id'], 'high_wing')

    def test_reusable_actions_and_trajectory_physics(self):
        self.assertAlmostEqual(trajectory(0.0, [0.6, 1.5], [200], 100), 100.0)
        self.assertAlmostEqual(trajectory(0.6, [0.6, 1.5], [200], 100), 0.0)
        self.assertAlmostEqual(trajectory(1.05, [0.6, 1.5], [200], 100), 200.0)
        self.assertEqual(trajectory(2.0, [0.6, 1.5], [200], 100), 0.0)
        self.assertGreaterEqual(len(clue_sfx('lift', pulse=True)), 2)
        self.assertGreaterEqual(len(clue_sfx('bounce', pulse=True)), 4)

        # Render slime_block and honey_block pulse frames through clue 2 & 3 (lift/bounce)
        for bid in ('slime_block', 'honey_block'):
            (frame, _), meta = compile_quiz(self.cards[bid], 'off', epilogue='auto')
            q = meta['cues']
            for t in (0.9, q['clue2'] + 0.5, q['clue3'] + 0.5, q['epilogue'] + 2.1):
                surf = frame(t, 144)
                self.assertEqual(surf.get_height(), 256)


if __name__ == '__main__':
    unittest.main()
