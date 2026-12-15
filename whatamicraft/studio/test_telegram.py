"""Offline end-to-end tests for Telegram API settings, review queue, auto-scheduling, and ApprovalBot."""
from datetime import datetime
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory
import review_queue as rq
import server as studio_server
from social_api import NETWORKS
import telegram_api as tg
from telegram_bot import ApprovalBot


class _FakeProvider:
    def __init__(self, path, net, config=None):
        self.net = net
        self.c = config or {}

    def check_publishing(self):
        pass

    def missing(self):
        return []

    def account(self):
        return f'uid-{self.net}', f'WhatAmICraft {self.net}'


class _FakeTelegramServer:
    def __init__(self):
        self.requests = []
        self.updates = []
        self.reject_token = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                n = int(self.headers.get('Content-Length', '0'))
                raw = self.rfile.read(n)
                outer.requests.append((self.path, raw, self.headers.get('Content-Type', '')))
                method = self.path.rsplit('/', 1)[-1]
                if outer.reject_token:
                    body = json.dumps({'ok': False, 'description': 'Unauthorized'}).encode()
                    self.send_response(401)
                elif method == 'getMe':
                    body = json.dumps({'ok': True, 'result': {'id': 999, 'username': 'whatamicraft_bot', 'first_name': 'WhatAmICraft'}}).encode()
                    self.send_response(200)
                elif method == 'getUpdates':
                    body = json.dumps({'ok': True, 'result': outer.updates}).encode()
                    self.send_response(200)
                else:
                    body = json.dumps({'ok': True, 'result': {'message_id': len(outer.requests)}}).encode()
                    self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f'http://127.0.0.1:{self.httpd.server_port}'

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)

    def messages(self) -> list[dict]:
        out = []
        for path, raw, ctype in self.requests:
            if path.endswith('/sendMessage') and 'application/json' in ctype:
                out.append(json.loads(raw))
        return out


class TelegramWorkflowTests(unittest.TestCase):
    TOKEN = '123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456'
    CHAT_ID = '555123456'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.fake_tg = _FakeTelegramServer()
        self.addCleanup(self.fake_tg.close)
        env = patch.dict(os.environ, {
            'WAC_TEST_TELEGRAM': '1',
            'WAC_TELEGRAM_API_BASE': self.fake_tg.base_url,
        })
        env.start()
        self.addCleanup(env.stop)

        self.cards = {
            'magma_block': {'family': 'fire', 'clues': [{'caption': 'Burns underfoot'}], 'funnel': {'difficulty': 'Media'}},
            'slime_block': {'family': 'slime', 'clues': [{'caption': 'Bounces mobs'}], 'funnel': {'difficulty': 'Fácil'}},
            'blue_ice': {'family': 'ice', 'clues': [{'caption': 'Fast boats'}]},
            'obsidian': {'family': 'fire', 'clues': [{'caption': 'Nether portal'}]},
        }
        self.studio = studio_server.Studio(self.data, self.cards, _FakeProvider)
        self.addCleanup(self.studio.db.close)
        for n in NETWORKS:
            self.studio.probe(n)
        p = patch('inventory.validate')
        p.start()
        self.addCleanup(p.stop)

    def _make_trio(self, key: str, *, payload: bytes = b'fake-mp4-video', epilogue: str = 'mallow_share') -> Path:
        folder = self.data / 'src' / key
        folder.mkdir(parents=True, exist_ok=True)
        meta, cover, video = inventory.paths(folder, key)
        meta.write_text(json.dumps({
            'edition': 10, 'style': 'quiz', 'seconds': 24, 'voice': 'alex-cached',
            'epilogue_id': epilogue, 'shots': ['fire:gold', 'bubbles:down'], 'lines': ['Clue 1'],
        }), encoding='utf-8')
        cover.write_bytes(b'\x89PNG\r\n\x1a\ncover')
        video.write_bytes(payload)
        return folder

    def test_settings_validation_permissions_and_http_guards(self):
        self.fake_tg.updates = [{'update_id': 1, 'message': {'chat': {'id': int(self.CHAT_ID), 'username': 'brian'}}}]
        detected = tg.settings(self.data, {'op': 'detect_chat', 'bot_token': self.TOKEN})
        self.assertEqual(detected['chat_id'], self.CHAT_ID)

        status = tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        self.assertTrue(status['configured'])
        self.assertEqual(status['bot_username'], 'whatamicraft_bot')
        self.assertNotIn(self.TOKEN, json.dumps(status))
        cfg_file = self.data / 'telegram.json'
        self.assertEqual(cfg_file.stat().st_mode & 0o777, 0o600)

        # Invalid token is rejected without overwriting
        self.fake_tg.reject_token = True
        with self.assertRaises(tg.TelegramError):
            tg.settings(self.data, {'op': 'save', 'bot_token': '999999999:BADTOKEN_012345678901234567890', 'replace': True, 'chat_id': self.CHAT_ID})
        self.fake_tg.reject_token = False

        # HTTP endpoint enforces X-Telegram-Panel and X-Studio
        secret = 'test-secret'
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(self.studio, secret)) as httpd, \
             patch.object(studio_server, 'PORT', httpd.server_port):
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                def call_http(method, path, body=None, panel='1', tok=secret):
                    c = HTTPConnection('127.0.0.1', httpd.server_port, timeout=5)
                    h = {'Origin': f'http://127.0.0.1:{httpd.server_port}', 'Content-Type': 'application/json'}
                    if tok is not None:
                        h['X-Studio'] = tok
                    if panel is not None:
                        h['X-Telegram-Panel'] = panel
                    c.request(method, path, json.dumps(body) if body is not None else None, h)
                    r = c.getresponse()
                    raw = r.read()
                    c.close()
                    return r.status, raw

                self.assertEqual(call_http('GET', '/api/telegram', panel=None)[0], 403)
                self.assertEqual(call_http('GET', '/api/telegram', tok='wrong')[0], 403)
                st, raw = call_http('GET', '/api/telegram')
                self.assertEqual(st, 200)
                self.assertNotIn(self.TOKEN.encode(), raw)
                self.assertEqual(json.loads(raw)['bot_username'], 'whatamicraft_bot')

                st, raw = call_http('POST', '/api/telegram', {'op': 'test'})
                self.assertEqual(st, 200)
                self.assertTrue(json.loads(raw)['sent'])
            finally:
                httpd.shutdown()
                t.join(timeout=3)

    def test_end_to_end_approvals_auto_schedule_reject_regen_and_scenes(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)

        # Stage 4 videos and 1 reusable scene demo
        for key in ('magma_block', 'slime_block', 'blue_ice', 'obsidian'):
            rq.stage_video(self.data, key, self._make_trio(key, payload=f'mp4-{key}'.encode()))
        demo_mp4 = self.data / 'chick.mp4'
        demo_mp4.write_bytes(b'demo-scene-mp4')
        rq.stage_scene_demo(
            self.data, 'chick_toast', demo_mp4,
            title='Pollito tostando malvavisco', kind='remate',
            branch='lab/chick-toast', families=['fire', 'heat'],
            summary='Reutilizable para toda la familia fuego/calor.',
        )

        # 1. Send pending -> delivers 4 videos + 1 scene, second call sends 0 (idempotent by SHA-256)
        first = bot.send_pending()
        self.assertEqual(first, {'videos_sent': 4, 'scenes_sent': 1})
        second = bot.send_pending()
        self.assertEqual(second, {'videos_sent': 0, 'scenes_sent': 0})

        # 2. Unauthorized chat callback is silently ignored
        bot.process_update({
            'update_id': 10,
            'callback_query': {
                'id': 'cb-unauth',
                'data': 'video:approve:magma_block',
                'message': {'message_id': 1, 'chat': {'id': 99999999}},
            },
        })
        self.assertTrue((self.data / 'pending_review/magma_block').is_dir())
        self.assertFalse((self.data / 'ready/magma_block').exists())

        # 3. Authorized approve magma_block -> moves to ready/ + schedules across IG, YT, TT with unique spoiler-free title
        bot.process_update({
            'update_id': 11,
            'callback_query': {
                'id': 'cb-1',
                'data': 'video:approve:magma_block',
                'message': {'message_id': 2, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        self.assertTrue((self.data / 'ready/magma_block').is_dir())
        self.assertFalse((self.data / 'pending_review/magma_block').exists())
        posts_magma = [p for p in self.studio.snapshot('publicaciones')['posts'] if p['key'] == 'magma_block']
        self.assertEqual({p['net'] for p in posts_magma}, {'instagram', 'youtube', 'tiktok'})
        self.assertTrue(all(p['phase'] == 'queued' for p in posts_magma))
        self.assertNotIn('magma', posts_magma[0]['title'].lower())
        self.assertIn('#shorts', posts_magma[0]['caption'].lower())
        self.assertIn('Aprobado y programado', self.fake_tg.messages()[-1]['text'])

        # 4. Approve second video (slime_block) -> scheduled on next free day (no slot collision!)
        bot.process_update({
            'update_id': 12,
            'callback_query': {
                'id': 'cb-2',
                'data': 'video:approve:slime_block',
                'message': {'message_id': 3, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        posts_slime = [p for p in self.studio.snapshot('publicaciones')['posts'] if p['key'] == 'slime_block']
        self.assertEqual(len(posts_slime), 3)
        self.assertGreaterEqual(abs(posts_slime[0]['due'] - posts_magma[0]['due']), 23 * 3600)
        self.assertNotEqual(posts_slime[0]['title'], posts_magma[0]['title'])

        # 5. Regenerate blue_ice + text feedback
        bot.process_update({
            'update_id': 13,
            'callback_query': {
                'id': 'cb-3',
                'data': 'video:regen:blue_ice',
                'message': {'message_id': 4, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        bot.process_update({
            'update_id': 14,
            'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': 'Bajá un poco el ritmo en la pista 2'},
        })
        rev = json.loads((self.data / 'pending_review/blue_ice/review.json').read_text())
        self.assertEqual(rev['status'], 'regenerate_requested')
        self.assertIn('pista 2', rev['regen_reason'])

        # 6. Reject obsidian + text feedback
        bot.process_update({
            'update_id': 15,
            'callback_query': {
                'id': 'cb-4',
                'data': 'video:reject:obsidian',
                'message': {'message_id': 5, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        bot.process_update({
            'update_id': 16,
            'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': 'La portada spoilea demasiado'},
        })
        self.assertFalse((self.data / 'pending_review/obsidian').exists())
        rej = json.loads((self.data / 'rejected/obsidian/rejection.json').read_text())
        self.assertIn('spoilea', rej['reason'])

        # 7. Approve reusable scene demo
        bot.process_update({
            'update_id': 17,
            'callback_query': {
                'id': 'cb-5',
                'data': 'scene:approve:chick_toast',
                'message': {'message_id': 6, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        sc = json.loads((self.data / 'pending_scenes/chick_toast/scene.json').read_text())
        self.assertEqual(sc['status'], 'approved')

        # 8. Commands /reanudar, /estado, /cola
        bot.process_update({'update_id': 18, 'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': '/reanudar'}})
        self.assertFalse(self.studio.snapshot('publicaciones')['paused'])
        bot.process_update({'update_id': 19, 'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': '/estado'}})
        self.assertIn('Envíos programados en cola: 6', self.fake_tg.messages()[-1]['text'])
        bot.process_update({'update_id': 20, 'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': '/cola'}})
        self.assertIn('Magma Block', self.fake_tg.messages()[-1]['text'])

    def test_run_buttons_trigger_background_job_and_prevent_duplicates(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)
        gate = threading.Event()
        done = threading.Event()

        def fake_produce(data_dir, **kwargs):
            gate.wait(timeout=3)
            done.set()
            return {'status': 'produced', 'key': 'red_sandstone', 'voice': {'cached': False, 'cost': 95}}

        with patch('auto_produce.produce_one', side_effect=fake_produce) as mocked:
            bot.process_update({
                'update_id': 30,
                'callback_query': {
                    'id': 'cb-run-1', 'data': 'run:video:now',
                    'message': {'message_id': 10, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            # Second click while running is rejected cleanly
            bot.process_update({
                'update_id': 31,
                'callback_query': {
                    'id': 'cb-run-2', 'data': 'run:video:now',
                    'message': {'message_id': 10, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            texts_during = [m['text'] for m in self.fake_tg.messages()]
            self.assertTrue(any('Generando video nuevo' in t for t in texts_during))
            self.assertTrue(any('Ya hay una corrida en curso' in t for t in texts_during))
            gate.set()
            self.assertTrue(done.wait(timeout=3))
            # Wait briefly for worker thread to send final message
            for _ in range(30):
                if any('Corrida terminada: Red Sandstone' in m['text'] for m in self.fake_tg.messages()):
                    break
                threading.Event().wait(0.05)
            mocked.assert_called_once()
            self.assertTrue(any('Corrida terminada: Red Sandstone' in m['text'] for m in self.fake_tg.messages()))

    def test_next_publish_slot_skips_occupied_days(self):
        base = int(datetime(2026, 12, 15, 16, 0, tzinfo=rq.TZ).timestamp())
        slot1 = rq.next_publish_slot([], slot_time='19:30', now_ts=base)
        dt1 = datetime.fromtimestamp(slot1, tz=rq.TZ)
        self.assertEqual((dt1.day, dt1.hour, dt1.minute), (15, 19, 30))
        slot2 = rq.next_publish_slot([slot1], slot_time='19:30', now_ts=base)
        dt2 = datetime.fromtimestamp(slot2, tz=rq.TZ)
        self.assertEqual((dt2.day, dt2.hour, dt2.minute), (16, 19, 30))


if __name__ == '__main__':
    unittest.main()
