from pathlib import Path as _Path
import sys as _sys
for _d in ('studio', 'engine'):
    _p = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch, Mock

import elevenlabs as el
import server as studio_server


class VoiceSettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = 'fictional-key-not-valid'
        self.payload = dict(op='save', key=self.key, model='eleven_v3', voice='demo')

    @patch('elevenlabs.voices', return_value={'demo':'Example'})
    def test_only_key_checks_catalog(self, provider):
        req = dict(op='save_key',key=self.key)
        self.assertEqual(el.settings(self.root,req),{'configured':True,'voices':1})
        path = self.root/'narration/elevenlabs.json'
        self.assertEqual(json.loads(path.read_text()),{'key':self.key})
        self.assertNotIn(self.key,json.dumps(el.settings(self.root)))
        for bad in ('', 'another-fictional-key'):
            with self.assertRaises(el.SettingsError):
                el.settings(self.root,dict(req,key=bad))
        provider.assert_called_with(self.key)

    @patch('elevenlabs.voices', side_effect=el.SettingsError('Clave inválida'))
    def test_rejected_key_is_not_saved(self, provider):
        with self.assertRaises(el.SettingsError):
            el.settings(self.root,dict(op='save_key',key=self.key))
        self.assertFalse((self.root/'narration/elevenlabs.json').exists())

    @patch('elevenlabs.voices', return_value={'demo':'Example'})
    def test_private_and_explicit_replacement(self, provider):
        result = el.settings(self.root, self.payload)
        self.assertTrue(result['configured'])
        self.assertNotIn(self.key, json.dumps(el.settings(self.root)))
        path = self.root/'narration/elevenlabs.json'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(el.SettingsError):
            el.settings(self.root, dict(self.payload, key='another-fictional-key'))
        el.settings(self.root, dict(self.payload, key='',model='eleven_multilingual_v2'))
        self.assertEqual(json.loads(path.read_text())['key'],self.key)
        self.assertEqual(len(list(path.parent.glob('previous-*'))),1)
        with self.assertRaises(el.SettingsError):
            el.settings(self.root, dict(self.payload, voice='unknown'))

    @patch('elevenlabs.http.client.HTTPSConnection')
    def test_read_only_and_no_redirect(self, factory):
        conn=factory.return_value
        conn.getresponse.return_value=Mock(status=200,read=lambda n:b'{"voices":[{"name":"Demo","voice_id":"demo"}]}')
        self.assertEqual(el.voices(self.key),{'demo':'Demo'})
        self.assertEqual(conn.request.call_args.args,('GET','/v2/voices?page_size=100'))
        for code in (301,401,403,429,500):
            conn.getresponse.return_value=Mock(status=code)
            with self.assertRaises(el.SettingsError) as err:
                el.voices(self.key)
            self.assertNotIn(self.key, str(err.exception))

    @patch('elevenlabs.voices', return_value={'demo':'Example'})
    def test_local_http(self, provider):
        with ThreadingHTTPServer(('127.0.0.1',0),studio_server.handler(None,None)) as server, \
                patch.object(studio_server,'PORT',server.server_port), patch.object(studio_server.inventory,'DATA',self.root):
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def req(path, body=None, origin=None):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=3)
                conn.request('GET' if body is None else 'POST',path,json.dumps(body) if body else None,
                             headers={'Origin':origin or f'http://127.0.0.1:{server.server_port}',
                                      'Content-Type':'application/json','X-Voice-Panel':'1'})
                response=conn.getresponse();raw=response.read();conn.close()
                self.assertNotIn(self.key.encode(),raw)
                return response.status
            try:
                for route in ('/', '/cuentas', '/metricas', '/publicaciones'):
                    self.assertEqual(req(route),200)
                self.assertEqual(req('/cuentas/elevenlabs'),302)
                html = studio_server.desktop_page().decode()
                self.assertIn('WhatAmICraft · Estudio', html)
                self.assertIn('id="narration"', html)
                self.assertIn('type="password"', html)
                self.assertNotIn('href="/cuentas/elevenlabs"', html)
                self.assertEqual(req('/api/publicaciones'),404)
                self.assertEqual(req('/action',self.payload),403)
                self.assertEqual(req('/api/elevenlabs',self.payload,'https://invalid.example'),403)
                self.assertEqual(req('/api/elevenlabs',dict(self.payload,op='check')),200)
                self.assertFalse((self.root/'narration').exists())
                self.assertEqual(req('/api/elevenlabs',self.payload),200)
                self.assertEqual(req('/api/elevenlabs'),200)
                provider.side_effect=RuntimeError(self.key)
                self.assertEqual(req('/api/elevenlabs',self.payload),502)
            finally:
                server.shutdown();thread.join()
