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

import architecture_probe as probe
import server as studio_server


class Isolation(unittest.TestCase):
    def test_absent_sandbox_never_falls_back(self):
        with patch('architecture_probe.Path.is_file', return_value=False), patch('subprocess.run') as run:
            self.assertEqual(probe.probe()[1], 503)
            run.assert_not_called()

    def test_busy(self):
        with probe.LOCK:
            self.assertEqual(probe.probe()[1], 429)

    def test_failure_is_not_a_pass(self):
        with patch('architecture_probe.Path.is_file',return_value=True), \
             patch('architecture_probe.scan',return_value={'revision':'v1'}), \
             patch('architecture_probe.one',side_effect=[('ok','a'),('cairo',''),('ok','a'),('error',''),('different','')]):
            data, status = probe.probe()
            self.assertEqual(status, 200)
            self.assertEqual(data['results']['composer']['verdict'], 'blocked')
            self.assertEqual(data['results']['difficulty']['verdict'], 'unknown')
            self.assertEqual(data['results']['short_audio']['verdict'], 'different')

    def test_changed_revision(self):
        with patch('architecture_probe.Path.is_file',return_value=True), \
             patch('architecture_probe.scan',side_effect=[{'revision':'a'},{'revision':'b'}]), \
             patch('architecture_probe.one',return_value=('ok','a')):
            self.assertEqual(probe.probe()[1], 409)

    def test_http(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(None,None)) as server, \
             patch.object(studio_server,'PORT',server.server_port), \
             patch.object(probe,'probe',return_value=({'results':{}},200)) as run, \
             patch.object(probe,'simulate',return_value=({'block':'magma_block','stages':{}},200)) as sim:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def request(url, body=None, origin=None, header='1'):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                conn.request('GET' if body is None else 'POST',url,body,
                             {'Origin':origin or f'http://127.0.0.1:{server.server_port}',
                              'Content-Type':'application/json','X-Architecture':header})
                res=conn.getresponse();raw=res.read();conn.close()
                return res.status, raw
            try:
                self.assertIn(b'Arquitectura',request('/arquitectura')[1])
                self.assertIn(b'mountArchitecture',request('/architecture.js')[1])
                status,raw=request('/api/arquitectura')
                self.assertEqual(status,200)
                self.assertIn('composer',json.loads(raw)['nodes'])
                self.assertNotIn(b'/home/',raw)
                path='/api/arquitectura/probar'
                self.assertEqual(request(path)[0],404)
                self.assertEqual(request(path,'{}','https://invalid.example')[0],403)
                self.assertEqual(request(path,'{}',header='')[0],400)
                self.assertEqual(request(path,'{"cmd":"other"}')[0],400)
                self.assertEqual(request('/api/arquitectura','{}')[0],403)
                run.assert_not_called()
                self.assertEqual(request(path,'{}')[0],200)
                run.assert_called_once_with()
                sim_path='/api/arquitectura/simular'
                self.assertEqual(request(sim_path,'{"block":"../bad"}')[0],400)
                self.assertEqual(request(sim_path,'{"extra":1}')[0],400)
                self.assertEqual(request(sim_path,'{"block":"obsidian"}','https://invalid.example')[0],403)
                self.assertEqual(request(sim_path,'{"block":"obsidian"}')[0],200)
                sim.assert_called_once_with('obsidian')
            finally:
                server.shutdown();thread.join()
