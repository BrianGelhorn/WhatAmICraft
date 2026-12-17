from pathlib import Path as _Path
import sys as _sys
for _d in ('studio', 'engine'):
    _p = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import roadmap
import server as studio_server


class RoadmapTests(unittest.TestCase):
    def test_load_has_real_metrics_and_no_path_leaks(self):
        data = roadmap.load()
        raw = json.dumps(data)
        self.assertNotIn('/home/', raw)
        self.assertGreaterEqual(len(data['stages']), 5)
        self.assertGreaterEqual(len(data['catalog']), 10)
        live = data['live']
        self.assertGreater(live['minecraft_blocks'], 1000)
        self.assertGreaterEqual(live['reusable_actions'], 11)
        self.assertGreaterEqual(live['cards_total'], 60)
        self.assertEqual(live['cairo_crossings'], 0)

    def test_coverage_uses_real_cards_and_audit_issues(self):
        issues = [{'rule': 'cycle', 'new': False}, {'rule': 'pistas', 'new': True}]
        with patch('roadmap.architecture.scan', return_value={'issues': issues}):
            data = roadmap.load()
        live = data['live']
        self.assertEqual((live['baseline_findings'], live['new_findings'], live['cairo_crossings']), (1, 1, 1))
        groups = live['epilogue_coverage']
        self.assertEqual(set(groups), {row['engine_id'] for row in data['catalog']
                                       if row['kind'] == 'remate' and row['status'] == 'in_engine'})
        self.assertEqual(len(groups), live['epilogues_registered'])
        ids = [key for group in groups.values() for key in group]
        self.assertEqual(len(ids), live['cards_total'])
        self.assertEqual(len(set(ids)), len(ids))
        self.assertIn('soul_sand', groups['mallow_share'])
        self.assertIn('honey_block', groups['crown_bounce'])
        self.assertIn('blue_ice', groups['high_wing'])

    def test_http_endpoints(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(None, None)) as server, \
             patch.object(studio_server, 'PORT', server.server_port):
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def request(url, body=None):
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                conn.request('GET' if body is None else 'POST', url, body, {
                    'Origin': f'http://127.0.0.1:{server.server_port}',
                    'Content-Type': 'application/json',
                })
                res = conn.getresponse()
                raw = res.read()
                conn.close()
                return res.status, raw

            try:
                status, html = request('/plan')
                self.assertEqual(status, 200)
                self.assertIn(b'Plan a largo plazo', html)

                status, js = request('/roadmap.js')
                self.assertEqual(status, 200)
                self.assertIn(b'mountRoadmap', js)

                status, raw = request('/api/plan')
                self.assertEqual(status, 200)
                self.assertNotIn(b'/home/', raw)
                payload = json.loads(raw)
                self.assertIn('stages', payload)
                self.assertIn('live', payload)
                self.assertIn('catalog', payload)

                self.assertEqual(request('/api/plan', '{}')[0], 403)
            finally:
                server.shutdown()
                thread.join()


if __name__ == '__main__':
    unittest.main()
