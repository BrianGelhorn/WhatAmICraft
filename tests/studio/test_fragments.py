"""Exercise actual Studio routes, Telegram callbacks, and render provenance offline."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from zipfile import ZipFile

from whatamicraft.engine.generate import load_cards, compile_quiz
from whatamicraft.engine.script.fragments import snapshot, timeline, choreograph
from whatamicraft.engine.visual.quiz_layers import compose_frame
from whatamicraft.studio import telegram_bot as bot
import fragment_review as fr
import inventory
import review_queue as rq
import server


class FragmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = load_cards()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.key = 'ice'
        self.src = self.data/'src'
        self.src.mkdir()

    def stage(self, payload=b'first', **kwargs):
        meta, png, mp4 = inventory.paths(self.src,self.key)
        _, edition = compile_quiz(self.cards[self.key], 'off', variation='first')
        source = meta.with_suffix('.source.zip')
        if not source.exists():
            self.digest = snapshot(source)
        meta.write_text(json.dumps(dict(fragments=timeline(edition),seconds=edition['seconds'],
                                         source_hash=self.digest,variation='first')))
        png.write_bytes(b'png')
        mp4.write_bytes(payload)
        return rq.stage_video(self.data,self.key,self.src,**kwargs)['sha256']

    def test_archive_reuse_and_fallback(self):
        rev = self.stage()
        self.stage(b'second',expected_revision=rev)
        root = self.data/'fragment-library'
        old = json.loads((root/'versions/ice'/f'{rev}.json').read_text())
        with ZipFile(root/'sources'/f'{self.digest}.zip') as bundle:
            self.assertIn('whatamicraft/engine/visual/clue_scene.py',bundle.namelist())
        part = old['fragments']['clue1']
        card = self.cards['sand']
        _, meta = compile_quiz(card,'off',reuse={'clue2':part})
        q = meta['cues']
        self.assertEqual(part['program']['move'],q['clues'][1]['program']['move'])
        self.assertNotEqual(part['fact'],q['clues'][1]['fact'])
        self.assertEqual(len({c['program']['move'] for c in q['clues']}),3)
        choreograph(q,'new',set())
        self.assertEqual(q['clues'][0]['program']['renderer'],'diagram')
        frames = [bytes(compose_frame(q['clue1']+dt,90,card=card,cues=q).get_data()) for dt in (.2,1.2)]
        self.assertNotEqual(*frames)
        with self.assertRaises(ValueError):
            self.stage(b'outdated',expected_revision=rev)

    def test_dashboard_and_telegram_share_revision_and_queue(self):
        rev = self.stage()
        host = ThreadingHTTPServer(('127.0.0.1',0),server.handler(SimpleNamespace(data=self.data),'test'))
        self.addCleanup(host.server_close)
        self.addCleanup(host.shutdown)
        threading.Thread(target=host.serve_forever, daemon=True).start()
        def request(path, payload=None, secret='test'):
            conn = HTTPConnection(*host.server_address)
            conn.request('POST' if payload else 'GET',path,json.dumps(payload) if payload else None,
                         {'X-Studio':secret,'Content-Type':'application/json',
                          'Origin':f'http://127.0.0.1:{host.server_port}'})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status,body
        with patch.object(server,'PORT',host.server_port):
            self.assertEqual(request('/api/fragments',secret='')[0],403)
            self.assertEqual(request(f'/pending/ice/{rev}'),(200,b'first'))
            obj = dict(key='ice',revision=rev,part='clue2',prompt='Más movimiento')
            self.assertEqual(request('/api/fragments',obj)[0],200)
            self.assertEqual(request('/api/fragments',dict(obj,part='bad'))[0],400)
            b = bot.ApprovalBot(self.data)
            msg = {'chat':{'id':1},'message_id':5}
            with patch.object(bot,'_safe_answer_callback'), patch.object(bot.tg,'send_message',return_value={'message_id':11}) as send:
                cb = b._video_keyboard('ice',rev)[0][0]['callback_data']
                b._handle_callback(dict(data=cb,message=msg),'x','1',{}, {})
                buttons = sum(send.call_args.kwargs['keyboard'],[])
                button = next(i for i in buttons if i['text']=='Outro')
                b._handle_callback(dict(data=button['callback_data'],message=msg),'x','1',{}, {})
                b._handle_message(dict(msg,text='Cierre corto',reply_to_message={'message_id':11}),'x','1',{})
            listing = json.loads(request('/api/fragments')[1])[0]
            self.assertEqual([h['part'] for h in listing['history']],['outro','clue2'])
            with patch.object(b,'_start_feedback_run',return_value=(True,'')) as run:
                b._dispatch_fragments('x','1')
                self.assertEqual(len(run.call_args.args[2]['instructions']),2)
                self.assertIsNone(fr.claim(self.data))
            self.stage(b'next')
            self.assertEqual(request('/api/fragments',obj)[0],400)
            self.assertEqual(request(f'/pending/ice/{rev}')[0],404)
            self.assertEqual(len(fr.history(self.data,'ice')),2)
            self.assertFalse((self.data/'ready/ice').exists())
