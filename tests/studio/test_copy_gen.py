"""Offline tests for AI-powered dynamic spoiler-free titles and descriptions (copy_gen)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[2] / 'whatamicraft' / 'studio'
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import copy_gen
import inventory
import review_queue as rq
import server as studio_server
import telegram_api as tg
from telegram_bot import ApprovalBot


class CopyGenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.card = {
            'id': 'crying_obsidian',
            'family': 'nether',
            'funnel': {'difficulty': 'hard'},
            'clues': [
                {'caption': 'Glows purple with dripping particles'},
                {'caption': 'Used to craft a Respawn Anchor'},
                {'caption': 'Found near Ruined Portals in the Nether'},
            ],
        }
        self.info = {
            'edition': 10,
            'seconds': 24,
            'voice': 'alex-cached',
            'epilogue_id': 'night_lamp',
            'shots': ['glow', 'portal', 'anchor'],
            'lines': [
                'I drip glowing purple tears in the dark.',
                'Piglin bartering can drop me.',
                'You need me to build a Respawn Anchor.',
            ],
        }

    def _make_trio(self, key: str) -> Path:
        d = self.data / f'src_{key}'
        d.mkdir(parents=True, exist_ok=True)
        meta, cover, vid = inventory.paths(d, key)
        meta.write_text(json.dumps(self.info), encoding='utf-8')
        cover.write_bytes(b'\x89PNG\r\n\x1a\ncov')
        vid.write_bytes(b'fake-mp4-bytes')
        return d

    def test_validate_blocks_spoilers_and_repetition(self):
        recent = [{
            'key': 'magma_block',
            'title': 'Can you name this glowing block before clue 3?',
            'caption': 'Clue 1 fools almost every veteran player.\nDrop your guess below!\n\n#shorts #minecraft #whatamicraft',
        }]
        # Spoiler in title
        ok, msg = copy_gen.validate_copy(
            'crying_obsidian',
            'Can you guess Crying Obsidian in 3 clues?',
            'Glowing mystery from the Nether.\nTell me your clue!\n\n#shorts #minecraft #whatamicraft',
            card=self.card, recent=recent,
        )
        self.assertFalse(ok)
        self.assertIn('spoiler', msg.lower())

        # Spoiler inside hashtag
        ok, msg = copy_gen.validate_copy(
            'crying_obsidian',
            'Only Nether veterans crack this purple mystery by clue 2',
            'Dripping glow and a sneaky bartering twist.\nWhich clue did it?\n\n#shorts #minecraft #obsidian',
            card=self.card, recent=recent,
        )
        self.assertFalse(ok)
        self.assertIn('spoiler', msg.lower())

        # Duplicate title
        ok, msg = copy_gen.validate_copy(
            'crying_obsidian',
            'Can you name this glowing block before clue 3?',
            'Fresh opener about ruined portals.\nDrop your score 1-3!\n\n#shorts #minecraft #minecraftquiz',
            card=self.card, recent=recent,
        )
        self.assertFalse(ok)
        self.assertIn('repite', msg.lower())

        # Duplicate first line of description
        ok, msg = copy_gen.validate_copy(
            'crying_obsidian',
            'Only Nether veterans crack this purple mystery by clue 2',
            'Clue 1 fools almost every veteran player.\nDifferent CTA here!\n\n#shorts #minecraft #minecraftquiz',
            card=self.card, recent=recent,
        )
        self.assertFalse(ok)
        self.assertIn('repite', msg.lower())

        # Clean valid dynamic copy passes
        ok, msg = copy_gen.validate_copy(
            'crying_obsidian',
            'Only Nether veterans crack this purple mystery by clue 2',
            'A glowing purple block hides a sneaky Respawn Anchor twist.\nDid you lock your guess on clue 1 or wait for clue 3?\n\n#shorts #minecraft #minecraftquiz #guesstheblock #whatamicraft',
            card=self.card, recent=recent,
        )
        self.assertTrue(ok, msg)

    def test_generate_ai_copy_retries_after_spoiler_and_saves_clean_result(self):
        calls = []

        def fake_runner(prompt, sid, model, timeout):
            calls.append((sid, prompt))
            if len(calls) == 1:
                # Attempt 1 accidentally leaks "obsidian" -> must trigger retry!
                return json.dumps({
                    'title': 'Can you guess this purple Obsidian block in 3 clues?',
                    'description': 'Glowing tears from a ruined portal.\nComment 1, 2 or 3!\n\n#shorts #minecraft #whatamicraft',
                })
            # Attempt 2 fixes the spoiler cleanly
            self.assertIn('PREVIOUS ATTEMPT FAILED', prompt)
            return '```json\n' + json.dumps({
                'title': 'Only Nether pros name this purple glowing block by clue 2',
                'description': 'Dripping purple light and a tricky bartering clue.\nWhich hint gave it away for you — 1, 2, or 3?\n\n#shorts #minecraft #minecrafttrivia #guesstheblock #whatamicraft',
            }) + '\n```'

        res = copy_gen.generate_ai_copy(
            'crying_obsidian', self.card, self.info, self.data,
            allow_ai=True, runner=fake_runner,
        )
        self.assertEqual(len(calls), 2)
        self.assertTrue(res['copy_source'].startswith('ai:'))
        self.assertEqual(res['attempts'], 2)
        self.assertNotIn('obsidian', res['title'].lower())
        self.assertNotIn('obsidian', res['caption'].lower())

    def test_ai_copy_flows_through_stage_telegram_approve_schedule_and_card_summary(self):
        ai_copy = {
            'title': 'Only Nether pros name this purple glowing block by clue 2',
            'caption': 'Dripping purple light and a tricky bartering clue.\nWhich hint gave it away — 1, 2, or 3?\n\n#shorts #minecraft #minecrafttrivia #guesstheblock #whatamicraft',
            'copy_source': 'ai:openai/gpt-6-luna',
            'copy_generated_at': 1797370000,
        }
        src = self._make_trio('crying_obsidian')
        rq.stage_video(self.data, 'crying_obsidian', src, copy=ai_copy)

        # Telegram caption displays AI title & description preview
        pending = rq.list_pending_videos(self.data)
        self.assertEqual(len(pending), 1)
        bot = ApprovalBot(self.data)
        tg_cap = bot._video_caption(pending[0])
        self.assertIn('🏷 Título (IA): Only Nether pros name this purple glowing block by clue 2', tg_cap)
        self.assertIn('Dripping purple light', tg_cap)
        self.assertLessEqual(len(tg_cap), 1024)

        # Approve into ready + auto-schedule uses the exact AI title & description!
        studio = studio_server.Studio(self.data, {'crying_obsidian': self.card})
        self.addCleanup(studio.db.close)
        studio.sql("INSERT INTO accounts VALUES('youtube','yt-1','WhatAmICraft',1700000000,'')")
        tg.save_config(self.data, {'bot_token': '123456:ABCDEFGHIJKLMNOPQRSTUVWX', 'chat_id': '100'})
        # Stub out missing credentials check for youtube client in approve_video
        orig_client = studio.client

        class FakeClient:
            def missing(self):
                return []

        studio.client = lambda net: FakeClient() if net == 'youtube' else orig_client(net)
        res = rq.approve_video(
            self.data, 'crying_obsidian', studio=studio,
            auto_schedule=True, slot_time='19:30', networks=['youtube'],
        )
        self.assertTrue(res['scheduled'])
        self.assertEqual(res['title'], ai_copy['title'])
        self.assertEqual(res['caption'], ai_copy['caption'])
        self.assertEqual(res['copy_source'], 'ai:openai/gpt-6-luna')

        post = studio.post('crying_obsidian', 'youtube')
        self.assertEqual(post['title'], ai_copy['title'])
        self.assertEqual(post['caption'], ai_copy['caption'])

        # copy.json survived into ready/ so Studio manual scheduling pre-fills it too
        summary = studio.card_summary('crying_obsidian')
        self.assertEqual(summary.get('suggested_title'), ai_copy['title'])
        self.assertEqual(summary.get('suggested_caption'), ai_copy['caption'])

    def test_adapt_caption_for_network_replaces_platform_tags_and_is_idempotent(self):
        base = (
            'Three quick visual clues and one tricky Minecraft block.\n'
            'Comment the clue number where it finally clicked for you.\n\n'
            '#shorts #minecraft #minecraftshorts #minecrafttrivia #whatamicraft'
        )
        fb = copy_gen.adapt_caption_for_network(base, 'facebook')
        ig = copy_gen.adapt_caption_for_network(base, 'instagram')
        tt = copy_gen.adapt_caption_for_network(base, 'tiktok')
        yt = copy_gen.adapt_caption_for_network(base, 'youtube')

        self.assertIn('#reels', fb)
        self.assertIn('#minecraftreels', fb)
        self.assertNotIn('#shorts', fb.lower())
        self.assertNotIn('#minecraftshorts', fb.lower())

        self.assertIn('#reels', ig)
        self.assertIn('#minecraftreels', ig)
        self.assertNotIn('#shorts', ig.lower())

        self.assertIn('#fyp', tt)
        self.assertIn('#minecrafttiktok', tt)
        self.assertNotIn('#shorts', tt.lower())
        self.assertNotIn('#reels', tt.lower())

        self.assertEqual(yt, base)

        # Idempotent across all networks
        for net, adapted in (('facebook', fb), ('instagram', ig), ('tiktok', tt), ('youtube', yt)):
            self.assertEqual(copy_gen.adapt_caption_for_network(adapted, net), adapted)

        # Neutral hashtags without a platform tag still get each network's native tag
        neutral = 'Guess this block!\nDrop 1, 2 or 3!\n\n#minecraft #minecraftquiz #whatamicraft'
        self.assertTrue(copy_gen.adapt_caption_for_network(neutral, 'facebook').endswith('#reels #minecraft #minecraftquiz #whatamicraft'))
        self.assertTrue(copy_gen.adapt_caption_for_network(neutral, 'youtube').endswith('#shorts #minecraft #minecraftquiz #whatamicraft'))
        self.assertTrue(copy_gen.adapt_caption_for_network(neutral, 'tiktok').endswith('#fyp #minecraft #minecraftquiz #whatamicraft'))

        # Plain-text caption without hashtags is untouched
        self.assertEqual(copy_gen.adapt_caption_for_network('Plain caption without tags', 'facebook'), 'Plain caption without tags')

    def test_schedule_adapts_hashtags_per_network(self):
        ai_copy = {
            'title': 'Only Nether pros name this purple glowing block by clue 2',
            'caption': 'Dripping purple light and a tricky bartering clue.\nWhich hint gave it away?\n\n#shorts #minecraft #minecraftshorts #mcyt #whatamicraft',
            'copy_source': 'ai:openai/gpt-6-luna',
            'copy_generated_at': 1797370000,
        }
        src = self._make_trio('crying_obsidian')
        rq.stage_video(self.data, 'crying_obsidian', src, copy=ai_copy)

        studio = studio_server.Studio(self.data, {'crying_obsidian': self.card})
        self.addCleanup(studio.db.close)
        for net, uid in (('youtube', 'yt-1'), ('facebook', 'fb-1'), ('instagram', 'ig-1'), ('tiktok', 'tt-1')):
            studio.sql("INSERT INTO accounts VALUES(?,?,?,1700000000,'')", (net, uid, 'WhatAmICraft'))
        tg.save_config(self.data, {'bot_token': '123456:ABCDEFGHIJKLMNOPQRSTUVWX', 'chat_id': '100'})

        class FakeClient:
            def missing(self):
                return []

        studio.client = lambda net: FakeClient()
        res = rq.approve_video(
            self.data, 'crying_obsidian', studio=studio,
            auto_schedule=True, slot_time='19:30',
            networks=['youtube', 'facebook', 'instagram', 'tiktok'],
        )
        self.assertTrue(res['scheduled'])
        fb_cap = studio.post('crying_obsidian', 'facebook')['caption'].lower()
        ig_cap = studio.post('crying_obsidian', 'instagram')['caption'].lower()
        tt_cap = studio.post('crying_obsidian', 'tiktok')['caption'].lower()
        yt_cap = studio.post('crying_obsidian', 'youtube')['caption'].lower()

        self.assertIn('#reels', fb_cap)
        self.assertIn('#minecraftreels', fb_cap)
        self.assertIn('#minecraftgaming', fb_cap)
        self.assertNotIn('#shorts', fb_cap)
        self.assertNotIn('#mcyt', fb_cap)

        self.assertIn('#reels', ig_cap)
        self.assertIn('#minecraftcommunity', ig_cap)
        self.assertNotIn('#shorts', ig_cap)

        self.assertIn('#fyp', tt_cap)
        self.assertIn('#minecrafttiktok', tt_cap)
        self.assertNotIn('#shorts', tt_cap)

        self.assertIn('#shorts', yt_cap)
        self.assertIn('#minecraftshorts', yt_cap)


if __name__ == '__main__':
    unittest.main()
