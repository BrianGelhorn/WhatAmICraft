"""Offline unit and HTTP tests for the Studio Activity monitor (/actividad)."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[2] / 'whatamicraft' / 'studio'
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import activity
import inventory
import review_queue as rq
import server as studio_server


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.oc_db = self.data / 'openclaw.sqlite'
        self.agent_db = self.data / 'openclaw-agent.sqlite'
        self._init_fake_openclaw_db()
        self._init_fake_agent_db()

    def _init_fake_openclaw_db(self):
        con = sqlite3.connect(self.oc_db)
        con.executescript("""
            CREATE TABLE cron_jobs(
                job_id TEXT PRIMARY KEY, name TEXT, description TEXT, enabled INT,
                job_json TEXT, state_json TEXT, sort_order INT
            );
            CREATE TABLE cron_run_receipts(
                cursor_id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT, status TEXT, started_at_ms INT, finished_at_ms INT, error_text TEXT
            );
            CREATE TABLE task_runs(
                task_id TEXT PRIMARY KEY, runtime TEXT, source_id TEXT, child_session_key TEXT,
                label TEXT, status TEXT, created_at INT, started_at INT, ended_at INT,
                tool_use_count INT, last_tool_name TEXT, error TEXT,
                progress_summary TEXT, terminal_summary TEXT, terminal_outcome TEXT
            );
        """)
        now_ms = int(time.time() * 1000)
        con.execute(
            'INSERT INTO cron_jobs VALUES(?,?,?,?,?,?,?)',
            ('job-daily', 'whatamicraft-daily-video', 'Video diario', 1,
             json.dumps({'schedule': {'expr': '0 10 * * *', 'tz': 'America/Argentina/Buenos_Aires'},
                         'payload': {'model': 'openai/gpt-6-luna'}}),
             json.dumps({'nextRunAtMs': now_ms + 3600_000}), 1),
        )
        con.execute(
            'INSERT INTO cron_jobs VALUES(?,?,?,?,?,?,?)',
            ('job-lab', 'whatamicraft-creative-lab', 'Taller creativo', 1,
             json.dumps({'schedule': {'expr': '0 4 * * 2,5', 'tz': 'America/Argentina/Buenos_Aires'},
                         'payload': {'model': 'openai/gpt-6.3-astra'}}),
             json.dumps({'nextRunAtMs': now_ms + 7200_000}), 2),
        )
        con.execute(
            'INSERT INTO cron_run_receipts(job_id,status,started_at_ms,finished_at_ms,error_text) VALUES(?,?,?,?,?)',
            ('job-lab', 'running', now_ms - 45_000, None, None),
        )
        con.execute(
            'INSERT INTO task_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            ('t-1', 'cron', 'job-lab', 'agent:coordinator:cron:job-lab:run:sess-wac-1', 'lab', 'succeeded',
             now_ms - 300_000, now_ms - 300_000, now_ms - 120_000, 14, 'exec', '',
             'Corriendo tests', 'Demo listo con bot123456:SECRETTOKEN_ABCDEFGHIJKLMNOP', 'ok'),
        )
        con.commit()
        con.close()

    def _init_fake_agent_db(self):
        con = sqlite3.connect(self.agent_db)
        con.executescript("""
            CREATE TABLE session_windows(
                session_id TEXT PRIMARY KEY, session_key TEXT, status TEXT,
                model_provider TEXT, model TEXT, started_at INT, ended_at INT,
                created_at INT, transcript_updated_at INT, display_name TEXT
            );
            CREATE TABLE transcript_events(
                session_id TEXT, seq INT, event_json TEXT, created_at INT,
                event_zstd BLOB, message_role TEXT
            );
            CREATE TABLE session_usage_sources(
                source_id INTEGER PRIMARY KEY, session_id TEXT
            );
            CREATE TABLE session_usage_quarters(
                source_id INT, input INT, output INT, cache_read INT,
                total_tokens INT, total_cost REAL, tool_calls INT, errors INT
            );
        """)
        now_ms = int(time.time() * 1000)
        # 1. Completed WhatAmICraft creative-lab session
        con.execute(
            'INSERT INTO session_windows VALUES(?,?,?,?,?,?,?,?,?,?)',
            ('sess-wac-1', 'agent:coordinator:cron:job-lab', 'done', 'openai', 'gpt-6.3-astra',
             now_ms - 300_000, now_ms - 120_000, now_ms - 300_000, now_ms - 120_000, 'Automation: whatamicraft-creative-lab'),
        )
        # 2. Live Telegram feedback session (not in task_runs)
        con.execute(
            'INSERT INTO session_windows VALUES(?,?,?,?,?,?,?,?,?,?)',
            ('wac-fb-demo-1', 'agent:coordinator:main:wac-fb-demo-1', None, 'openai', 'gpt-6-luna',
             now_ms - 15_000, None, now_ms - 15_000, now_ms - 2_000, 'Feedback'),
        )
        # 3. Unrelated private chat (must NEVER be exposed)
        con.execute(
            'INSERT INTO session_windows VALUES(?,?,?,?,?,?,?,?,?,?)',
            ('sess-private-99', 'agent:coordinator:direct:personal', 'done', 'openai', 'gpt-6-luna',
             now_ms - 50_000, now_ms - 40_000, now_ms - 50_000, now_ms - 40_000, 'Personal chat'),
        )

        prompt_ev = json.dumps({
            'type': 'message',
            'message': {'role': 'user', 'content': 'Disena una nueva escena con ELEVENLABS_API_KEY=sk_supersecret1234567890'},
        })
        prompt_json, prompt_zstd = prompt_ev, None
        if shutil.which('zstd'):
            res = subprocess.run(['zstd', '-c'], input=prompt_ev.encode('utf-8'), capture_output=True, check=False)
            if res.returncode == 0 and res.stdout:
                prompt_json, prompt_zstd = None, res.stdout

        events = [
            ('sess-wac-1', 0, json.dumps({'type': 'model_change', 'provider': 'openai', 'modelId': 'gpt-6.3-astra'}), now_ms - 299_000, None, None),
            ('sess-wac-1', 1, prompt_json, now_ms - 298_000, prompt_zstd, 'user'),
            ('sess-wac-1', 2, json.dumps({
                'type': 'message',
                'message': {
                    'role': 'assistant',
                    'content': [
                        {'type': 'text', 'text': 'Voy a correr las pruebas del motor.'},
                        {'type': 'toolCall', 'name': 'exec', 'arguments': {'command': 'python3 -m unittest # bot999999:HIDDEN_SECRET_9876543210'}},
                    ],
                },
            }), now_ms - 290_000, None, 'assistant'),
            ('sess-wac-1', 3, json.dumps({
                'type': 'message',
                'message': {
                    'role': 'toolResult',
                    'toolName': 'exec',
                    'isError': False,
                    'content': [{'type': 'text', 'text': 'Ran 32 tests in 1.1s\nOK'}],
                    'details': {'exitCode': 0, 'durationMs': 1120},
                },
            }), now_ms - 288_000, None, 'toolResult'),
            ('sess-wac-1', 4, json.dumps({
                'type': 'message',
                'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': 'Listo, pasaron todas las pruebas.'}]},
            }), now_ms - 280_000, None, 'assistant'),
            ('wac-fb-demo-1', 0, json.dumps({
                'type': 'message',
                'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': 'Aplicando cambio pedido por Telegram...'}]},
            }), now_ms - 5_000, None, 'assistant'),
            ('sess-private-99', 0, json.dumps({
                'type': 'message',
                'message': {'role': 'user', 'content': 'Mensaje privado que nunca debe filtrarse'},
            }), now_ms - 45_000, None, 'user'),
        ]
        con.executemany('INSERT INTO transcript_events VALUES(?,?,?,?,?,?)', events)
        con.execute('INSERT INTO session_usage_sources VALUES(1, ?)', ('sess-wac-1',))
        con.execute('INSERT INTO session_usage_quarters VALUES(1, 5000, 1200, 20000, 26200, 0.145, 7, 1)')
        con.commit()
        con.close()

    def test_collect_reads_openclaw_queues_and_redacts_secrets(self):
        # Stage 1 video + 1 failed scene + 1 rejected video
        src = self.data / 'src'
        src.mkdir()
        meta, cover, vid = inventory.paths(src, 'magma_block')
        meta.write_text(json.dumps({'edition': 10, 'seconds': 24, 'voice': 'alex-cached'}))
        cover.write_bytes(b'\x89PNG\r\n\x1a\ncov')
        vid.write_bytes(b'fake-mp4')
        rq.stage_video(self.data, 'magma_block', src)

        demo = self.data / 'demo.mp4'
        demo.write_bytes(b'scene-demo')
        rq.stage_scene_demo(
            self.data, 'ice_skate', demo, title='Patinada en hielo',
            branch='lab/ice_skate', tests_ok=False, failure_reason='verify.py: segundo 22 quieto',
        )

        snap = activity.collect(self.data, openclaw_db=self.oc_db, agent_db=self.agent_db, include_system=False)
        self.assertTrue(snap['openclaw']['available'])
        self.assertEqual(len(snap['openclaw']['crons']), 2)
        lab = next(c for c in snap['openclaw']['crons'] if c['name'] == 'whatamicraft-creative-lab')
        self.assertTrue(lab['running'])
        self.assertEqual(lab['session_id'], 'sess-wac-1')
        run_sids = {r.get('session_id') for r in snap['openclaw']['runs']}
        self.assertIn('sess-wac-1', run_sids)
        self.assertIn('wac-fb-demo-1', run_sids)
        self.assertNotIn('sess-private-99', run_sids)
        self.assertEqual(snap['active_now'][0]['label'], 'Taller creativo')
        self.assertEqual(len(snap['queues']['pending_videos']), 1)
        self.assertEqual(len(snap['queues']['pending_scenes']), 1)
        self.assertFalse(snap['queues']['pending_scenes'][0]['tests_ok'])
        raw = json.dumps(snap)
        self.assertNotIn('SECRETTOKEN_ABCDEFGHIJKLMNOP', raw)
        self.assertNotIn('Mensaje privado', raw)
        self.assertIn('[REDACTED]', raw)

    def test_run_detail_parses_events_zstd_incremental_and_blocks_private_sessions(self):
        # Private non-WhatAmICraft session must be invisible
        self.assertIsNone(activity.run_detail('sess-private-99', openclaw_db=self.oc_db, agent_db=self.agent_db))
        with self.assertRaises(ValueError):
            activity.run_detail('../etc/passwd', openclaw_db=self.oc_db, agent_db=self.agent_db)

        det = activity.run_detail('sess-wac-1', openclaw_db=self.oc_db, agent_db=self.agent_db)
        self.assertIsNotNone(det)
        self.assertEqual(det['source'], 'Taller creativo')
        self.assertEqual(det['model'], 'openai/gpt-6.3-astra')
        self.assertFalse(det['running'])
        self.assertEqual(det['usage']['total_tokens'], 26200)
        self.assertEqual(det['last_seq'], 4)
        kinds = [e['kind'] for e in det['events']]
        self.assertEqual(kinds, ['meta', 'prompt', 'assistant', 'tool_call', 'tool_result', 'assistant'])
        tr = next(e for e in det['events'] if e['kind'] == 'tool_result')
        self.assertTrue(tr['ok'])
        self.assertEqual(tr['exit_code'], 0)
        self.assertEqual(tr['duration_ms'], 1120)
        raw = json.dumps(det)
        self.assertNotIn('sk_supersecret1234567890', raw)
        self.assertNotIn('HIDDEN_SECRET_9876543210', raw)
        self.assertIn('[REDACTED]', raw)

        # Incremental poll after seq 2 keeps turn numbering and returns only seq 3 & 4
        inc = activity.run_detail('sess-wac-1', after_seq=2, openclaw_db=self.oc_db, agent_db=self.agent_db)
        self.assertEqual([e['seq'] for e in inc['events']], [3, 4])
        self.assertEqual(inc['events'][-1]['turn'], 2)

        # Live feedback session reports running=True
        fb = activity.run_detail('wac-fb-demo-1', openclaw_db=self.oc_db, agent_db=self.agent_db)
        self.assertTrue(fb['running'])
        self.assertEqual(fb['source'], 'Feedback Telegram')

        # Stale orphaned ad-hoc session (>4m old with ended_at=None) is marked timeout, not running
        now_ms = int(time.time() * 1000)
        is_run, st = activity._session_state(
            None, None, None, now_ms - 2 * 3600_000,
            session_id='wac-copy-stale-1', session_key='agent:coordinator:explicit:wac-copy-stale-1',
            event_count=0, now_ms=now_ms,
        )
        self.assertFalse(is_run)
        self.assertEqual(st, 'timeout')

    def test_http_endpoints_enforce_studio_auth(self):
        studio = studio_server.Studio(self.data, {'magma_block': {'clues': [{'caption': 'Hot'}]}})
        self.addCleanup(studio.db.close)
        secret = 'activity-secret'
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(studio, secret)) as server, \
             patch.object(studio_server, 'PORT', server.server_port), \
             patch.object(activity, 'OPENCLAW_SQLITE_CANDIDATES', (self.oc_db,)), \
             patch.object(activity, 'AGENT_SQLITE_CANDIDATES', (self.agent_db,)):
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                def req(path, tok=secret):
                    c = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                    h = {'Origin': f'http://127.0.0.1:{server.server_port}'}
                    if tok is not None:
                        h['X-Studio'] = tok
                    c.request('GET', path, headers=h)
                    r = c.getresponse()
                    raw = r.read()
                    c.close()
                    return r.status, raw

                st, html = req('/actividad', tok=None)
                self.assertEqual(st, 200)
                self.assertIn(b'/activity.js', html)
                st, js = req('/activity.js', tok=None)
                self.assertEqual(st, 200)
                self.assertIn(b'mountActivity', js)
                self.assertEqual(req('/api/actividad', tok=None)[0], 403)
                self.assertEqual(req('/api/actividad/run/sess-wac-1', tok=None)[0], 403)
                st, raw = req('/api/actividad')
                self.assertEqual(st, 200)
                data = json.loads(raw)
                self.assertIn('openclaw', data)
                self.assertIn('queues', data)
                self.assertIn('services', data)

                self.assertEqual(req('/api/actividad/run/sess-private-99')[0], 404)
                self.assertEqual(req('/api/actividad/run/sess-wac-1?after=abc')[0], 400)
                st, raw = req('/api/actividad/run/sess-wac-1')
                self.assertEqual(st, 200)
                det = json.loads(raw)
                self.assertEqual(det['session_id'], 'sess-wac-1')
                self.assertGreaterEqual(len(det['events']), 5)
            finally:
                server.shutdown()
                t.join(timeout=3)


if __name__ == '__main__':
    unittest.main()
