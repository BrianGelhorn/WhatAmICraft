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

HERE = Path(__file__).resolve().parents[2] / 'whatamicraft' / 'studio'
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
            'edition': 10, 'style': 'standard', 'seconds': 24, 'voice': 'alex-cached',
            'epilogue_id': epilogue, 'shots': ['fire:gold', 'bubbles:down'], 'lines': ['Clue 1'],
        }), encoding='utf-8')
        cover.write_bytes(b'\x89PNG\r\n\x1a\ncover')
        video.write_bytes(payload)
        return folder

    def _feedback_setup(self):
        tg.settings(self.data,dict(op='save',bot_token=self.TOKEN,chat_id=self.CHAT_ID,
                                   networks=['instagram'],auto_schedule=True))
        bot = ApprovalBot(self.data,studio=self.studio)
        key = 'blue_ice'
        rq.stage_video(self.data,key,self._make_trio(key))
        rec = rq.record_feedback_prompt(self.data,'video',key,'Sonido al pato')
        return bot, rec

    def test_feedback_no_output_is_failure_even_on_exit_zero(self):
        bot, rec = self._feedback_setup()
        with patch.object(bot, '_openclaw_cmd', return_value=['fake']), \
             patch('telegram_bot.subprocess.Popen') as popen, patch.object(tg, 'send_video') as video, \
             patch.object(tg, 'send_message', return_value={}), patch('telegram_bot.threading') as thread_module:
            thread = thread_module.Thread
            popen.return_value.returncode = 0
            popen.return_value.communicate.return_value = (json.dumps(dict(result=dict(payloads=[
                dict(text='Falló min_250ms_rms=0.0249 < 0.025')]))), '')
            bot._start_feedback_run('video',rec['key'],rec,'Sonido al pato',self.TOKEN,self.CHAT_ID)
            thread.call_args.kwargs['target']()
            video.assert_called_once()
            self.assertIn('0.0249', video.call_args.kwargs['caption'])
            self.assertEqual(bot.send_pending()['videos_sent'],0)
            retry = video.call_args.kwargs['keyboard'][0][0]['callback_data']
            msg = {'chat': {'id':int(self.CHAT_ID)},'message_id':1}
            with patch.object(bot, '_start_feedback_run',return_value=(True,'')) as start:
                for n in (1,2):
                    bot.process_update(dict(update_id=n,callback_query=dict(id=str(n),message=msg,data=retry)))
                start.assert_called_once()
                self.assertEqual(start.call_args.args[3], 'Sonido al pato')
                self.assertNotEqual(start.call_args.args[2]['feedback_id'],rec['feedback_id'])

    def test_feedback_edit_history_and_discard(self):
        bot, rec = self._feedback_setup()
        failed = bot._fail_video(rec,'timeout')
        msg = {'chat':{'id':int(self.CHAT_ID)},'message_id':12}
        with patch.object(tg,'send_message',return_value={'message_id':22}) as send, patch.object(tg,'send_video') as video:
            bot._history(self.TOKEN,self.CHAT_ID)
            self.assertIn('fix:view:'+failed['feedback_id'],str(send.call_args.kwargs))
            bot._resume_feedback('edit',failed['feedback_id'],self.TOKEN,self.CHAT_ID)
            with patch.object(bot,'_start_feedback_run',return_value=(True,'')) as start:
                bot.process_update(dict(update_id=3,message=dict(msg,text='Solo al inicio',reply_to_message={'message_id':22})))
                self.assertEqual(start.call_args.args[3], 'Solo al inicio')
                new = bot._fail_video(start.call_args.args[2],'audio')
            bot._resume_feedback('discard',new['feedback_id'],self.TOKEN,self.CHAT_ID)
            self.assertIn('video:approve:', str(video.call_args.kwargs))
            item = rq.list_pending_videos(self.data)[0]
            self.assertEqual(item['sha256'],rec['sha256'])
            self.assertEqual(item['status'],'pending')
            self.assertFalse(self.studio.post(rec['key'],'instagram'))

    def test_only_current_feedback_can_replace_video(self):
        bot, rec = self._feedback_setup()
        key = rec['key']
        src = self._make_trio(key,payload=b'changed')
        for stale in (None,'old'):
            with self.assertRaises(ValueError):
                rq.stage_video(self.data,key,src,feedback_id=stale)
        updated = rq.stage_video(self.data,key,src,feedback_id=rec['feedback_id'])
        self.assertEqual(updated['status'],'pending')
        self.assertEqual(updated['feedback_history'][-1]['result'],'updated')
        with self.assertRaises(ValueError):
            bot._fail_video(rec,'late error')

    def test_manual_b_needs_confirmation(self):
        import time
        tg.settings(self.data,dict(op='save',bot_token=self.TOKEN,chat_id=self.CHAT_ID,
                                   networks=['instagram'],auto_schedule=True))
        bot=ApprovalBot(self.data,studio=self.studio)
        key='blue_ice'
        src=self._make_trio(key)
        meta=inventory.paths(src,key)[0]
        meta.write_text(json.dumps(dict(json.loads(meta.read_text()),ab_variant='B')))
        rec=rq.stage_video(self.data,key,src)
        msg={'message_id':1,'chat':{'id':int(self.CHAT_ID)},'text':'/publicarb'}
        with patch.object(tg,'send_message') as send:
            bot.process_update(dict(update_id=1,message=msg))
            keys=send.call_args.kwargs['keyboard']
            now=next(b['callback_data'] for row in keys for b in row if 'Publicar ahora' in b['text'])
            bot.process_update(dict(update_id=2,callback_query=dict(id='1',message=msg,data=now)))
            self.assertTrue((self.data/'pending_review'/key).is_dir())
            confirm=send.call_args.kwargs['keyboard'][0][0]['callback_data']
            bot.process_update(dict(update_id=3,callback_query=dict(id='2',message=msg,data=confirm)))
            post=self.studio.post(key,'instagram')
            self.assertTrue(post)
            self.assertLess(abs(post['due']-time.time()),10)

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
        by_net = {p['net']: p for p in posts_magma}
        self.assertEqual(set(by_net), {'instagram', 'youtube', 'tiktok'})
        self.assertTrue(all(p['phase'] == 'queued' for p in posts_magma))
        self.assertNotIn('magma', posts_magma[0]['title'].lower())
        self.assertIn('#shorts', by_net['youtube']['caption'].lower())
        self.assertIn('#reels', by_net['instagram']['caption'].lower())
        self.assertNotIn('#shorts', by_net['instagram']['caption'].lower())
        self.assertNotIn('#shorts', by_net['tiktok']['caption'].lower())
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

        def fake_daily(block):
            gate.wait(timeout=3)
            done.set()
            return 'Producción diaria terminada'

        with patch.object(bot,'_daily_video',side_effect=fake_daily) as mocked:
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
            for _ in range(30):
                if not bot._active_job:
                    break
                threading.Event().wait(0.05)
            mocked.assert_called_once_with(None)
            self.assertTrue(any(b'Producci' in raw and b'diaria terminada' in raw
                                for _,raw,_ in self.fake_tg.requests))

    def test_manual_calls_exact_daily_job_and_limits_requested_block(self):
        import auto_produce
        import subprocess
        bot=ApprovalBot(self.data,studio=self.studio)
        jobs=[dict(name='whatamicraft-creative-lab',job_id='lab'),
              dict(name='whatamicraft-daily-video',job_id='daily')]
        def run(cmd,**kwargs):
            self.assertEqual(cmd[:4],['oc','automations','run','daily'])
            self.assertIn('--wait',cmd)
            self.assertNotIn('--force',cmd)
            self.assertEqual(auto_produce.take_daily_selection(self.data),'ice')
            self.assertIsNone(auto_produce.take_daily_selection(self.data))
            return subprocess.CompletedProcess(cmd,0,'{"ok":true,"summary":"OK"}','')
        with patch.object(bot,'_openclaw_cmd',return_value=['oc']), patch(
                'telegram_bot.read_openclaw_crons',return_value=jobs), patch(
                'telegram_bot.subprocess.run',side_effect=run) as cli:
            self.assertEqual(bot._daily_video('ice'),'OK')
            jobs[-1]['receipt_status']='running'
            with self.assertRaises(RuntimeError):
                bot._daily_video()
            jobs.pop()
            with self.assertRaises(RuntimeError):
                bot._daily_video()
            cli.assert_called_once()
        with auto_produce.daily_selection(self.data,'ice'), patch(
                'telegram_api.public_status',return_value={'max_pending':1}), patch(
                'review_queue.list_pending_videos',return_value=[{'status':'pending'}]), patch(
                'voice_synth.ensure_alex_voice') as voice:
            result=auto_produce.produce_one(self.data,allow_ai_copy=False,send_telegram=False)
            self.assertEqual(result['status'],'skipped_max_pending')
            voice.assert_not_called()
        self.assertIsNone(auto_produce.take_daily_selection(self.data))

    def test_failed_scene_and_video_feedback_prompt_flow(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)

        # Stage a scene demo that failed validation after 3 rounds + a pending video
        demo_mp4 = self.data / 'brillito.mp4'
        demo_mp4.write_bytes(b'failed-demo-mp4')
        rq.stage_scene_demo(
            self.data, 'brillito', demo_mp4,
            title='Brillito en el pico', branch='lab/brillito', worktree='/tmp/wac-lab-brillito',
            tests_ok=False, failure_reason='verify.py: segundo 23 con variación visual < 1',
        )
        rq.stage_video(self.data, 'magma_block', self._make_trio('magma_block', payload=b'mp4-magma'))
        res = bot.send_pending()
        self.assertEqual(res, {'videos_sent': 1, 'scenes_sent': 1})

        # Verify failed scene caption & keyboard contain failure_reason and feedback button (no approve)
        sent_videos = [raw.decode('utf-8', 'replace') for path, raw, _ in self.fake_tg.requests if path.endswith('/sendVideo')]
        scene_req = next(s for s in sent_videos if 'Brillito en el pico' in s)
        self.assertIn('segundo 23 con variación visual', scene_req)
        self.assertIn('scene:feedback:brillito', scene_req)
        self.assertNotIn('scene:approve:brillito', scene_req)

        # Tap feedback button on video -> sends ForceReply prompt box
        bot.process_update({
            'update_id': 40,
            'callback_query': {
                'id': 'cb-fb-v', 'data': 'video:feedback:magma_block',
                'message': {'message_id': 20, 'chat': {'id': int(self.CHAT_ID)}},
            },
        })
        last_msg = self.fake_tg.messages()[-1]
        self.assertTrue((last_msg.get('reply_markup') or {}).get('force_reply'))

        # Send user prompt -> saves feedback_history and triggers _start_feedback_run
        with patch.object(bot, '_start_feedback_run', return_value=(True, '')) as run_fb:
            bot.process_update({
                'update_id': 41,
                'message': {'chat': {'id': int(self.CHAT_ID)}, 'text': 'Cambiá la portada a macro_zoom y hacé el pato más grande'},
            })
            run_fb.assert_called_once()
            self.assertEqual(run_fb.call_args.args[:2], ('video', 'magma_block'))
            self.assertIn('macro_zoom', run_fb.call_args.args[3])
        rev = json.loads((self.data / 'pending_review/magma_block/review.json').read_text())
        self.assertEqual(len(rev['feedback_history']), 1)
        self.assertIn('macro_zoom', rev['feedback_history'][0]['prompt'])

    def test_next_publish_slot_skips_occupied_days(self):
        base = int(datetime(2026, 12, 15, 16, 0, tzinfo=rq.TZ).timestamp())
        slot1 = rq.next_publish_slot([], slot_time='19:30', now_ts=base)
        dt1 = datetime.fromtimestamp(slot1, tz=rq.TZ)
        self.assertEqual((dt1.day, dt1.hour, dt1.minute), (15, 19, 30))
        slot2 = rq.next_publish_slot([slot1], slot_time='19:30', now_ts=base)
        dt2 = datetime.fromtimestamp(slot2, tz=rq.TZ)
        self.assertEqual((dt2.day, dt2.hour, dt2.minute), (16, 19, 30))

    def test_publication_alert_survives_failed_send_without_blocking_poll(self):
        tg.settings(self.data, dict(op='save', bot_token=self.TOKEN, chat_id=self.CHAT_ID,
                                    networks=['instagram'], slot_time='19:30', max_pending=3))
        bot = ApprovalBot(self.data, studio=self.studio)
        self.studio.sql("INSERT INTO posts(key,net,phase,due) VALUES('blue_ice','instagram','queued',100)")
        row = self.studio.post('blue_ice','instagram')
        studio_server.retry_policy.fail(self.studio.db, row, 'DNS', 100, transient=True)
        with patch.object(bot,'_notify_finished_crons'), patch.object(bot,'_check_service_health'), \
                patch.object(bot,'_notify_boot_recovery'):
            with patch.object(tg, 'send_message', side_effect=tg.TelegramError('offline')):
                self.assertEqual(bot.poll_once(timeout_sec=1), 0)
            for _ in range(2):
                bot.poll_once(timeout_sec=1)
        alerts=[m for m in self.fake_tg.messages() if 'Fallas de publicación' in m['text']]
        self.assertEqual(len(alerts),1)
        self.assertEqual(str(alerts[0]['chat_id']),self.CHAT_ID)
        for part in ('blue_ice','instagram','DNS','Reintento previsto'):
            self.assertIn(part,alerts[0]['text'])

    def test_notify_finished_crons_preserves_sent_scenes_and_avoids_duplicate(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)
        demo_mp4 = self.data / 'night-lamp.mp4'
        demo_mp4.write_bytes(b'night-lamp-demo-bytes')
        rq.stage_scene_demo(
            self.data, 'night-lamp', demo_mp4,
            title='Luciérnaga de noche', branch='lab/night-lamp',
            families=['light'], summary='Demo listo.',
        )
        import time as _time
        now_ms = int(_time.time() * 1000)
        fake_crons = [{
            'job_id': 'job-lab-1',
            'name': 'whatamicraft-creative-lab',
            'label': 'Taller creativo',
            'next_ms': now_ms + 3600_000,
            'receipt_status': 'ok',
            'started_ms': now_ms - 60_000,
            'finished_ms': now_ms,
            'error_text': None,
            'run_id': 'run-1',
            'task_status': 'succeeded',
            'tool_count': 12,
            'last_tool': 'exec',
            'progress': '',
            'summary': 'Demo listo.',
            'outcome': 'ok',
        }]
        with patch('telegram_bot.read_openclaw_crons', return_value=fake_crons):
            bot._notify_finished_crons(self.TOKEN, self.CHAT_ID)
            # Subsequent poll_once / send_pending must NOT re-send the same scene
            second = bot.send_pending()
            self.assertEqual(second, {'videos_sent': 0, 'scenes_sent': 0})

        send_video_calls = [p for p, _, _ in self.fake_tg.requests if p.endswith('/sendVideo')]
        self.assertEqual(len(send_video_calls), 1)
        persisted = bot.load_state()
        self.assertIn('night-lamp', persisted['sent_scenes'])
        self.assertEqual(persisted['reported_crons'].get('job-lab-1'), now_ms)

    def test_concurrent_send_pending_delivers_scene_only_once(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        demo_mp4 = self.data / 'race-scene.mp4'
        demo_mp4.write_bytes(b'race-scene-demo-bytes')
        rq.stage_scene_demo(
            self.data, 'race-scene', demo_mp4,
            title='Escena concurrente', branch='lab/race-scene',
        )

        real_send_video = tg.send_video
        started = threading.Event()

        def slow_send_video(*args, **kwargs):
            started.set()
            threading.Event().wait(0.15)
            return real_send_video(*args, **kwargs)

        results = []
        errors = []

        def run_sender():
            try:
                # Separate ApprovalBot instance (mirrors daemon + CLI subprocess / auto_produce)
                b = ApprovalBot(self.data)
                results.append(b.send_pending())
            except Exception as exc:
                errors.append(exc)

        with patch('telegram_bot.tg.send_video', side_effect=slow_send_video):
            t1 = threading.Thread(target=run_sender)
            t2 = threading.Thread(target=run_sender)
            t1.start()
            started.wait(timeout=2)
            t2.start()
            t1.join(timeout=5)
            t2.join(timeout=5)

        self.assertEqual(errors, [])
        self.assertEqual(sum(r['scenes_sent'] for r in results), 1)
        send_video_calls = [p for p, _, _ in self.fake_tg.requests if p.endswith('/sendVideo')]
        self.assertEqual(len(send_video_calls), 1)

    def test_reboot_button_requires_confirmation_and_invokes_host_reboot(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data)
        self.assertTrue(any(
            btn.get('callback_data') == 'sys:reboot:ask'
            for row in bot.menu_keyboard() for btn in row
        ))

        reboot_calls = []
        with patch.object(bot, '_trigger_host_reboot', side_effect=lambda: (reboot_calls.append(1) or (True, ''))):
            # Step 1: ask -> must NOT reboot yet, asks confirmation
            bot.process_update({
                'update_id': 900,
                'callback_query': {
                    'id': 'cb-ask', 'data': 'sys:reboot:ask',
                    'message': {'message_id': 50, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            self.assertEqual(reboot_calls, [])

            # Cancel -> still must NOT reboot
            bot.process_update({
                'update_id': 901,
                'callback_query': {
                    'id': 'cb-cancel', 'data': 'sys:reboot:cancel',
                    'message': {'message_id': 51, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            self.assertEqual(reboot_calls, [])

            # Confirm -> triggers reboot once
            bot.process_update({
                'update_id': 902,
                'callback_query': {
                    'id': 'cb-confirm', 'data': 'sys:reboot:confirm',
                    'message': {'message_id': 52, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            self.assertEqual(len(reboot_calls), 1)

    def test_cron_error_extraction_and_persistent_lab_worktrees(self):
        from telegram_bot import _extract_cron_detail, active_lab_worktrees

        entry_timeout = {
            'status': 'error',
            'error': 'cron: job execution timed out (last phase: tool-execution-started)',
            'diagnostics': {'summary': 'cron: job execution timed out (last phase: tool-execution-started)'},
        }
        self.assertIn('timed out', _extract_cron_detail(entry_timeout))

        entry_diag_only = {
            'status': 'error',
            'diagnostics': {'entries': [{'message': 'cron: isolated agent setup timed out before runner start'}]},
        }
        self.assertIn('setup timed out', _extract_cron_detail(entry_diag_only))

        (self.data / 'lab-worktrees' / 'bamboo-sprout').mkdir(parents=True, exist_ok=True)
        self.assertIn('bamboo-sprout', active_lab_worktrees(self.data))

        # _notify_finished_crons prioritizes receipt error_text over stale task_runs outcome
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)
        import time as _time
        now_ms = int(_time.time() * 1000)
        fake_crons = [{
            'job_id': 'job-lab-err',
            'name': 'whatamicraft-creative-lab',
            'label': 'Taller creativo',
            'next_ms': now_ms + 3600_000,
            'receipt_status': 'error',
            'started_ms': now_ms - 65_000,
            'finished_ms': now_ms,
            'error_text': 'cron: isolated agent setup timed out before runner start',
            'run_id': 'run-err',
            'task_status': 'succeeded',
            'tool_count': 0,
            'last_tool': '',
            'progress': '',
            'summary': 'Stale previous summary',
            'outcome': 'ok',
        }]
        with patch('telegram_bot.read_openclaw_crons', return_value=fake_crons):
            bot._notify_finished_crons(self.TOKEN, self.CHAT_ID)
        msgs = self.fake_tg.messages()
        self.assertTrue(any('setup timed out before runner start' in m.get('text', '') for m in msgs))
        self.assertFalse(any('Stale previous summary' in m.get('text', '') for m in msgs))

    def test_lab_background_run_polls_sqlite_without_spawning_cli_runs(self):
        import types
        import time as _time
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)
        calls = []

        def fake_subproc(cmd, **kwargs):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0, stdout='{"ok": true}', stderr='')

        t0 = int(_time.time() * 1000)
        seq = [
            [{'job_id': 'lab-123', 'name': 'whatamicraft-creative-lab', 'receipt_status': 'ok', 'started_ms': t0 - 90000, 'finished_ms': t0 - 80000}],
            [{'job_id': 'lab-123', 'name': 'whatamicraft-creative-lab', 'receipt_status': 'running', 'started_ms': t0, 'finished_ms': None}],
            [{'job_id': 'lab-123', 'name': 'whatamicraft-creative-lab', 'receipt_status': 'ok', 'started_ms': t0, 'finished_ms': t0 + 15000, 'outcome': 'ok', 'summary': 'Demo listo'}],
        ]
        idx = {'i': 0}

        def fake_crons():
            i = min(idx['i'], len(seq) - 1)
            idx['i'] += 1
            return seq[i]

        with patch.object(bot, '_openclaw_cmd', return_value=['/fake/openclaw']), \
             patch('telegram_bot.read_openclaw_crons', side_effect=fake_crons), \
             patch('telegram_bot.subprocess.run', side_effect=fake_subproc), \
             patch('telegram_bot.time.sleep', return_value=None):
            ok, _ = bot._start_background_run('lab', self.TOKEN, self.CHAT_ID)
            self.assertTrue(ok)
            deadline = _time.time() + 5
            while bot._active_job is not None and _time.time() < deadline:
                _time.sleep(0.02)

        self.assertIsNone(bot._active_job)
        # Only a single 'automations run' call should be made — zero 'list' and zero 'runs' polls!
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:3], ['/fake/openclaw', 'automations', 'run'])

    def test_expired_callback_query_does_not_abort_reboot_or_mask_errors(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot = ApprovalBot(self.data, studio=self.studio)
        expired_err = tg.TelegramError(
            'Telegram devolvió HTTP 400 (Bad Request: query is too old and response timeout expired or query ID is invalid)'
        )
        reboot_calls = []
        with patch('telegram_bot.tg.answer_callback', side_effect=expired_err), \
             patch.object(bot, '_trigger_host_reboot', side_effect=lambda: (reboot_calls.append(1) or (True, ''))):
            bot.process_update({
                'update_id': 950,
                'callback_query': {
                    'id': 'cb-expired-reboot', 'data': 'sys:reboot:confirm',
                    'message': {'message_id': 60, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            self.assertEqual(len(reboot_calls), 1)
            self.assertTrue(any('Enviando orden de reinicio' in m.get('text', '') for m in self.fake_tg.messages()))
            self.assertIsNotNone(bot.load_state().get('reboot_requested_at'))

        # If a handler raises after/with expired answer_callback, error message must still be sent to chat
        with patch('telegram_bot.tg.answer_callback', side_effect=expired_err), \
             patch.object(bot, 'status_text', side_effect=RuntimeError('boom-test')):
            bot.process_update({
                'update_id': 951,
                'callback_query': {
                    'id': 'cb-expired-err', 'data': 'menu:status:now',
                    'message': {'message_id': 61, 'chat': {'id': int(self.CHAT_ID)}},
                },
            })
            self.assertTrue(any('boom-test' in m.get('text', '') for m in self.fake_tg.messages()))

    def test_boot_recovery_notifies_once_when_boot_id_changes(self):
        tg.settings(self.data, {
            'op': 'save', 'bot_token': self.TOKEN, 'chat_id': self.CHAT_ID,
            'slot_time': '19:30', 'auto_schedule': True,
            'networks': ['instagram', 'youtube', 'tiktok'], 'max_pending': 3,
        })
        bot1 = ApprovalBot(self.data, studio=self.studio)
        with patch('telegram_bot._read_boot_id', return_value='boot-uuid-1'):
            bot1._notify_boot_recovery(self.TOKEN, self.CHAT_ID)
        # First observation records boot_id without spamming
        self.assertEqual(self.fake_tg.messages(), [])
        self.assertEqual(bot1.load_state().get('last_boot_id'), 'boot-uuid-1')

        # Normal bot restart on same boot sends nothing
        bot2 = ApprovalBot(self.data, studio=self.studio)
        with patch('telegram_bot._read_boot_id', return_value='boot-uuid-1'):
            bot2._notify_boot_recovery(self.TOKEN, self.CHAT_ID)
        self.assertEqual(self.fake_tg.messages(), [])

        # Host reboot changes boot_id -> sends confirmation once and clears reboot_requested_at
        bot2.update_state(lambda s: s.__setitem__('reboot_requested_at', 1700000000))
        bot3 = ApprovalBot(self.data, studio=self.studio)
        with patch('telegram_bot._read_boot_id', return_value='boot-uuid-2'), \
             patch('telegram_bot.shutil.which', return_value=None):
            bot3._notify_boot_recovery(self.TOKEN, self.CHAT_ID)
            bot3._notify_boot_recovery(self.TOKEN, self.CHAT_ID)
        msgs = self.fake_tg.messages()
        self.assertEqual(len(msgs), 1)
        self.assertIn('Mini PC reiniciada y de vuelta online', msgs[0].get('text', ''))
        st = bot3.load_state()
        self.assertEqual(st.get('last_boot_id'), 'boot-uuid-2')
        self.assertIsNone(st.get('reboot_requested_at'))


if __name__ == '__main__':
    unittest.main()
