from pathlib import Path as _Path
import sys as _sys
for _d in ('studio', 'engine'):
    _p = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import inventory
import publication_retry
from social_api import TransportError, GrantExpired
from server import Studio, Problem, handler, now, when
from social_api import Client, NETWORKS, checked_upload, write_config


class Fake:
    sent = []
    wrong = False
    def __init__(self, path, net, config=None):
        self.net=net
        self.c=config or {}
    def check_publishing(self):
        pass
    def instagram_id(self):
        return self.net
    def missing(self):
        return []
    def account(self):
        return ('wrong' if self.wrong else self.net), 'Channel'
    def publish(self,video,title,caption,checkpoint,*,cover=None):
        self.sent.append(self.net)
        self.last_cover=cover
        checkpoint('finishing','temp')
        if self.net=='facebook':
            raise TimeoutError('should not be logged')
        return 'processing','test001'
    def poll(self,phase,mid,checkpoint):
        return 'live',mid
    def metrics(self,mid):
        return dict(views=100,likes=3,comments=0,skip=42.5)


class LocalTests(unittest.TestCase):
    def setUp(self):
        Fake.wrong=False
        Fake.sent=[]
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data=Path(folder.name)
        self.s=Studio(self.data,{'ice':{'clues':[{'caption':'Guess'}]}},Fake)
        self.addCleanup(self.s.db.close)
        self.assertTrue(self.s.snapshot()['paused'])
        self.s.action(dict(op='pause',value=False))
        path=self.data/'ready/ice'
        path.mkdir()
        for file in inventory.paths(path,'ice'):
            file.write_bytes(b'file')
        for n in NETWORKS:
            self.s.probe(n)
        self.job=dict(op='schedule',key='ice',due=now(),nets=['instagram'],accounts={n:n for n in NETWORKS},
                      title='Quiz',caption='Guess',approve=True)
        self.link=dict(op='link',key='ice',net='instagram',published=now()-3600,remote='123',own=2)
        p=patch('inventory.validate')
        p.start()
        self.addCleanup(p.stop)

    def test_dns_retry_survives_restart_preserves_slot_and_sends_once(self):
        start=when('2026-12-17T19:30:00-03:00')
        with patch('server.now',return_value=start) as clock:
            self.s.action(dict(self.job,due=start))
            with patch.object(Fake,'account',side_effect=TransportError('DNS')):
                self.s.tick()
            row=self.s.post('ice','instagram')
            self.assertEqual((row['phase'],row['due']),('queued',start))
            self.assertIn('19:31:00 ART',row['error'])
            again=Studio(self.data,self.s.q.cards,Fake)
            self.addCleanup(again.db.close)
            clock.return_value=start+59
            again.tick()
            self.assertFalse(Fake.sent)
            clock.return_value=start+60
            again.tick()
            self.assertEqual(Fake.sent,['instagram'])
            self.assertEqual(again.post('ice','instagram')['phase'],'processing')
            self.assertFalse(again.sql('SELECT * FROM publication_retry').fetchall())

    def test_retry_limits_and_telegram_outage(self):
        start=when('2026-12-17T19:30:00-03:00')
        with patch('server.now',return_value=start) as clock, patch.object(
                Fake,'check_publishing',side_effect=TransportError('DNS')):
            self.s.action(dict(self.job,due=start))
            for delay in (60,180,300,600,900):
                self.s.tick()
                clock.return_value+=delay
                self.assertEqual(self.s.sql('SELECT next_at FROM publication_retry').fetchone()[0],clock.return_value)
            self.s.tick()
        self.assertFalse(Fake.sent)
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')
        def offline(text):
            raise OSError('offline')
        self.assertRaises(OSError,publication_retry.deliver,self.data,offline)
        alerts=[]
        for _ in range(2):
            publication_retry.deliver(self.data,alerts.append)
        self.assertEqual(len(alerts),1)
        for token in ('ice','instagram','DNS','Revisá'):
            self.assertIn(token,alerts[0])

    def test_no_automatic_replay_after_handoff(self):
        self.s.action(self.job)
        def uncertain(video,title,caption,checkpoint,**kwargs):
            checkpoint('finishing','id123')
            raise TransportError('DNS')
        with patch.object(Fake,'publish',side_effect=uncertain) as publish:
            self.s.tick()
            self.s.tick()
            publish.assert_called_once()
        self.assertEqual(self.s.post('ice','instagram')['remote'],'id123')
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')
        self.assertFalse(self.s.sql('SELECT * FROM publication_retry').fetchall())

    def test_retry_poll_does_not_repeat_upload(self):
        start=when('2026-12-17T19:30:00-03:00')
        with patch('server.now',return_value=start) as clock:
            self.s.action(dict(self.job,due=start))
            self.s.tick()
            clock.return_value+=31
            with patch.object(Fake,'poll',side_effect=TransportError('timeout')):
                self.s.tick()
            self.assertEqual(self.s.post('ice','instagram')['phase'],'processing')
            clock.return_value+=60
            self.s.tick()
        self.assertEqual(Fake.sent,['instagram'])
        self.assertEqual(self.s.post('ice','instagram')['phase'],'live')

    def test_expired_credentials_require_review(self):
        self.s.action(self.job)
        with patch.object(Fake,'account',side_effect=GrantExpired('token vencido')):
            self.s.tick()
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')
        self.assertFalse(self.s.sql('SELECT * FROM publication_retry').fetchall())
        self.assertEqual(self.s.sql('SELECT reason FROM publication_alert').fetchone()[0],'token vencido')

    def test_bot_open_does_not_interrupt_active_upload(self):
        self.s.action(self.job)
        self.s.sql("UPDATE posts SET phase='uploading'")
        other=Studio(self.data,self.s.q.cards,Fake,recover=False)
        other.db.close()
        self.assertEqual(self.s.post('ice','instagram')['phase'],'uploading')

    def test_retry_respects_art_midnight(self):
        start=when('2026-12-17T23:59:30-03:00')
        with patch('server.now',return_value=start), patch.object(Fake,'account',side_effect=TransportError('DNS')):
            self.s.action(dict(self.job,due=start))
            self.s.tick()
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')

    def test_archive_after_confirmation_and_sync(self):
        self.s.action(self.job)
        self.s.tick()
        self.assertTrue((self.data/'ready/ice').exists())
        self.s.sql('UPDATE posts SET updated=0')
        self.s.tick()
        self.assertTrue((self.data/'published/ice').exists())
        self.s.tick()
        self.assertEqual(self.s.snapshot()['samples'][0]['metrics']['comments'],0)
        self.assertNotIn('reach',self.s.snapshot()['samples'][0]['metrics'])
        self.assertEqual(Fake.sent,['instagram'])

    def test_partial_failure_is_not_replayed(self):
        self.s.action(dict(self.job,nets=['facebook','instagram']))
        for i in range(5):
            self.s.sql('UPDATE posts SET updated=0')
            self.s.tick()
        self.assertEqual(sorted(Fake.sent),['facebook','instagram'])
        self.assertEqual(self.s.post('ice','facebook')['phase'],'review')
        self.assertNotIn('should not',str(self.s.snapshot()))
        self.assertTrue((self.data/'ready/ice').exists())
        self.assertEqual(self.s.post('ice','instagram')['phase'],'live')

    def test_consent_and_no_repeat(self):
        for bad in [dict(approve=False),dict(nets=['tiktok']),dict(accounts={}),dict(due=now()-500)]:
            self.assertRaises(Problem,self.s.action,dict(self.job,**bad))
        self.s.action(self.link)
        self.assertRaises(Problem,self.s.action,self.job)
        self.assertEqual(Fake.sent,[])

    def test_changed_account(self):
        self.s.action(self.job)
        Fake.wrong=True
        self.s.tick()
        self.assertEqual(Fake.sent,[])
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')

    def test_pause_cancel(self):
        self.s.action(self.job)
        self.s.action(dict(op='pause',value=True))
        self.s.tick()
        self.s.action(dict(op='cancel',net='instagram',key='ice'))
        self.s.action(dict(op='pause',value=False))
        self.s.tick()
        self.assertEqual(self.s.snapshot()['posts'],[])
        self.assertFalse(Fake.sent)

    def test_interruption(self):
        self.s.action(self.job)
        self.s.sql("UPDATE posts SET phase='finishing'")
        again=Studio(self.data,self.s.q.cards,Fake)
        again.tick()
        self.assertEqual(again.post('ice','instagram')['phase'],'review')
        self.assertFalse(Fake.sent)
        again.db.close()

    def test_manual_and_automatic(self):
        self.s.action(dict(self.link,metrics=dict(likes=3,skip=42.5),stamp=now()-10))
        self.s.tick()
        snap=self.s.snapshot()
        self.assertEqual(len(snap['samples']),2)
        self.assertEqual(snap['posts'][0]['own'],2)
        self.assertRaises(Problem,self.s.action,dict(self.link,metrics=dict(skip=107)))
        self.assertEqual(when('2025-01-02T22:00'),when('2025-01-03T01:00+00:00'))

    def test_http_without_network(self):
        class Wire:
            def makefile(self,*a,**kw):return io.BytesIO(self.req)
            def sendall(self,buf):self.out+=bytes(buf)
        for path,secret,status in [('/', '',200),('/state','bad',403),('/state','test',200),('/video/ice','test',200),('/video/../x','test',404)]:
            w=Wire()
            w.out=b''
            w.req=(f'GET {path} HTTP/1.1\r\nHost: 127.0.0.1:8767\r\nX-Studio: {secret}\r\n\r\n').encode()
            handler(self.s,'test')(w,('127.0.0.1',1234),None)
            self.assertIn(f' {status} '.encode(),w.out.splitlines()[0])

    def test_providers(self):
        f=self.data/'clip.mp4'
        f.write_bytes(b'media')
        cfg=self.data/'config.json'
        write_config(cfg,{'INSTAGRAM_USER_ID':'123','INSTAGRAM_ACCESS_TOKEN':'secret','INSTAGRAM_LOGIN':'facebook',
                          'FACEBOOK_PAGE_ID':'456','META_ACCESS_TOKEN':'secret'})
        responses={
            'instagram':[{'id':'456','instagram_business_account':{'id':'123'}},{'id':'123'},{'success':True},{'status_code':'FINISHED'},{'id':'987'}],
            'facebook':[{'video_id':'123','upload_url':'https://rupload.facebook.com/u'},{},{'success':True},
                        {'status':{'publishing_phase':{'publish_status':'published'}}}],
            'youtube':['https://www.googleapis.com/upload',{'id':'123'},
                       {'items':[{'status':{'privacyStatus':'public','uploadStatus':'processed'}}]}]}
        for n,items in responses.items():
            c=Client(cfg,n)
            c.token='mock'
            with patch('social_api.call',side_effect=items) as call:
                phase,ident=c.publish(f,'title','caption',lambda *_:None)
                self.assertNotEqual(phase,'live')
                self.assertEqual(c.poll(phase,ident,lambda *_:None)[0],'live')
                if n=='instagram':
                    self.assertEqual(call.call_args_list[1].kwargs['form']['upload_type'],'resumable')
        self.assertRaises(Problem,checked_upload,'https://googleapis.com.example.com/a',('googleapis.com',))

    def test_zernio_tiktok_direct_publishes_and_handles_inbox_fallback(self):
        f = self.data/'clip.mp4'
        f.write_bytes(b'media')
        write_config(self.s.cfg, {'ZERNIO_API_KEY':'mock'})
        c = Client(self.s.cfg, 'tiktok')
        account = dict(id='tt1', platform='tiktok', status='connected', username='test')
        upload = 'https://bucket.r2.cloudflarestorage.com/signed'
        media = 'https://media.zernio.com/temp/clip.mp4'
        target_live = dict(platform='tiktok', accountId='tt1', status='published', platformPostId='771999111222')
        target_inbox = dict(platform='tiktok', accountId='tt1', status='published', platformPostId='v_inbox_url~v2.999')
        responses = [{'data':[account]}, {'id':'up1','uploadUrl':upload}, {},
                     {'url':media}, {'id':'post1'}, {'platforms':[target_live]}, {'platforms':[target_inbox]}]
        with patch('social_api.call', side_effect=responses) as api:
            self.assertEqual(c.account(), ('tt1','test'))
            checkpoint = []
            phase, remote = c.publish(f, 'Título', 'Descripción', lambda *args:checkpoint.append(args))
            self.assertEqual((phase,remote), ('processing','post1'))
            self.assertEqual(checkpoint, [('finishing','')])
            self.assertEqual(c.poll(phase, remote, None), ('live','771999111222'))
            self.assertEqual(c.poll(phase, remote, None), ('inbox','post1'))
            self.assertEqual(c.poll('inbox', remote, None), ('inbox','post1'))
            self.assertEqual(api.call_count, 7)
            put = api.call_args_list[2]
            self.assertEqual(put.args, (upload,))
            self.assertNotIn('token', put.kwargs)
            post = api.call_args_list[4]
            self.assertEqual(post.args, ('https://api.zernio.com/v2/posts',))
            self.assertTrue(post.kwargs['headers']['Idempotency-Key'])
            opts = post.kwargs['body']['platforms'][0]['platformOptions']
            self.assertFalse(opts['draft'])
            self.assertEqual(opts['privacyLevel'], 'PUBLIC_TO_EVERYONE')
            self.assertEqual(post.kwargs['body']['mediaItems'], [{'type':'video','url':media}])

    def test_zernio_tiktok_account_and_metrics_use_the_selected_destination(self):
        account = dict(id='tt1', platform='tiktok', status='connected', username='test')
        write_config(self.s.cfg, {'ZERNIO_API_KEY':'mock'})
        c = Client(self.s.cfg, 'tiktok')
        with patch('social_api.call', return_value={'data':[account,dict(account,id='tt2')]}):
            self.assertRaisesRegex(Problem, 'varias cuentas', c.account)
        c.c['ZERNIO_TIKTOK_ACCOUNT_ID'] = 'tt1'
        post = dict(accountId='tt1', platform='tiktok', platformPostId='123', metrics={'likes':0,'views':10})
        recent = dict(id='123', platform='tiktok', message='Video', createdTime='2026-12-13T00:00:00Z')
        with patch('social_api.call', side_effect=[
            account, {'data':[recent]}, {'data':[dict(post,accountId='tt2'),post]},
        ]):
            self.assertEqual(c.recent()[0]['id'], '123')
            self.assertEqual(c.metrics('123'), {'likes':0,'views':10})

    def test_instagram_facebook_login_accepts_page_or_profile(self):
        config = dict(INSTAGRAM_USER_ID='100', INSTAGRAM_ACCESS_TOKEN='mock', INSTAGRAM_LOGIN='facebook')
        write_config(self.s.cfg, config)
        client = Client(self.s.cfg, 'instagram')
        page = {'id':'100', 'connected_instagram_account':{'id':'200'}}
        with patch('social_api.call', side_effect=[page, {'id':'200','username':'test_ig'}]) as request:
            self.assertEqual(client.account(), ('200','test_ig'))
            self.assertTrue(request.call_args_list[-1].args[0].endswith('/200'))
        self.assertEqual(client.c['INSTAGRAM_USER_ID'], '100')
        client = Client(self.s.cfg,'instagram',config=dict(config,INSTAGRAM_USER_ID='200'))
        with patch('social_api.call', side_effect=[page, {'id':'200', 'username':'test_ig'}]):
            self.assertEqual(client.account(), ('200', 'test_ig'))
        with patch('social_api.call', return_value={'id':'100'}):
            with self.assertRaisesRegex(Problem, 'no mostró la cuenta profesional'):
                Client(self.s.cfg,'instagram').account()
        with patch('social_api.call', return_value=page):
            with self.assertRaisesRegex(Problem, 'no coincide'):
                Client(self.s.cfg,'instagram',config=dict(config,INSTAGRAM_USER_ID='999')).account()

    def test_experiment_labels_do_not_change_posts(self):
        d=dict(op='experiment',key='ice',hook='Acción',format='Pulso')
        with self.assertRaises(Problem): self.s.action(d)
        self.s.action(self.link)
        before=self.s.snapshot('metricas')['posts']
        self.s.action(d)
        state=self.s.snapshot('metricas')
        self.assertEqual(state['posts'],before)
        self.assertEqual(state['experiments']['ice']['hook'],'Acción')
        with self.assertRaises(Problem): self.s.action(dict(d,hook='a'*65))

    def test_retention_optional(self):
        from server import valid_metrics
        m=valid_metrics(dict(views=12,followers=0,retention_seconds=[[3,.5],[0,1]],retention_ratio=[[3,2]]))
        self.assertEqual(m['retention_seconds'],[[0,1],[3,.5]])
        self.assertNotIn('retention_ratio',m)
        self.assertEqual(m['followers'],0)
        self.assertNotIn('followers',valid_metrics(dict(views=5)))

    def test_insights(self):
        c=Client(self.data/'missing','instagram')
        c.token='mock'
        with patch('social_api.call',return_value={'data':[{'name':k,'values':[{'value':v}]} for k,v in
                [('ig_reels_avg_watch_time',5300),('reels_skip_rate',42.5),('views',90),('shares',0)]]}):
            row=c.metrics('123')
            self.assertEqual(row['avg'],5.3)
            self.assertEqual(row['skip'],42.5)
            self.assertEqual(row['shares'],0)

    def test_pause_during_validation(self):
        self.s.action(self.job)
        with patch('inventory.validate',side_effect=lambda *_:self.s.action(dict(op='pause',value=True))):
            self.s.tick()
        self.assertEqual(self.s.post('ice','instagram')['phase'],'queued')
        self.assertFalse(Fake.sent)

    def test_old_container_never_calls_publish(self):
        self.s.action(self.job)
        self.s.sql("UPDATE posts SET phase='container',remote='123',due=0,updated=0")
        with patch.object(Fake,'poll') as poll:
            self.s.tick()
            poll.assert_not_called()
        self.assertEqual(self.s.post('ice','instagram')['phase'],'review')

    def test_renew_youtube_before_retry(self):
        import urllib.error
        from social_api import call, GrantExpired
        error=urllib.error.HTTPError('https://oauth2.googleapis.com/token',400,'',{},
            io.BytesIO(b'{"error":"invalid_grant","error_description":"private info"}'))
        with patch('urllib.request.OpenerDirector.open',side_effect=error):
            with self.assertRaises(GrantExpired) as failure:
                call(error.url,form={})
        self.assertNotIn('private info',str(failure.exception))
        self.s.action(dict(self.job,nets=['youtube']))
        with patch.object(Fake,'account',side_effect=failure.exception):
            self.s.tick()
        self.assertFalse(self.s.account('youtube')['uid'])
        self.assertEqual(self.s.post('ice','youtube')['phase'],'review')
        retry=dict(op='retry',key='ice',net='youtube',checked=True)
        self.assertRaises(Problem,self.s.action,retry)
        self.s.probe('youtube')
        self.s.action(retry)
        self.s.tick()
        self.assertEqual(Fake.sent,['youtube'])

    def test_ig_login_needs_media_url_to_schedule(self):
        write_config(self.s.cfg,dict(INSTAGRAM_USER_ID='123',INSTAGRAM_ACCESS_TOKEN='mock'))
        self.s.client=lambda n:Client(self.s.cfg,n)
        self.assertEqual(self.s.client('instagram').missing(),['INSTAGRAM_PUBLIC_BASE'])
        self.assertRaises(Problem,self.s.action,self.job)

    def test_meta_token_handling_and_rejections(self):
        import json
        import urllib.error
        from social_api import call, AccessDenied, GrantExpired
        for host,path,code,sub,msg,expected,match in [
            ('graph.facebook.com','me',190,463,'private-token',GrantExpired,'Venció el token'),
            ('graph.facebook.com','me',100,33,'Unsupported get request private-token',Problem,'no existe'),
            ('graph.facebook.com','me',100,0,'Tried accessing nonexisting field (can_post) on node type (User) private-token',Problem,'token de usuario'),
            ('graph.facebook.com','me',100,0,'Tried accessing nonexisting field (instagram_business_account) on node type (IGUser) private-token',Problem,'no corresponde'),
            ('graph.facebook.com','123/content_publishing_limit',10,0,'private-token',AccessDenied,'instagram_content_publish'),
            ('graph.facebook.com','123/scheduled_posts',200,0,'private-token',AccessDenied,'pages_manage_posts'),
            ('graph.facebook.com','123/video_reels?fields=id',200,0,'private-token',AccessDenied,'pages_read_engagement'),
            ('graph.facebook.com','123/video_reels',200,0,'private-token',AccessDenied,'pages_manage_posts'),
            ('graph.facebook.com','123/insights?metric=page_views_total&period=day',200,0,'private-token',AccessDenied,'read_insights'),
            ('graph.facebook.com','123/insights',10,0,'private-token',AccessDenied,'instagram_manage_insights')]:
            endpoint = f'https://{host}/v26.0/{path}'
            body = {'error':{'message':msg, 'code':code, 'error_subcode':sub}}
            failure = urllib.error.HTTPError(endpoint,400,'',{},io.BytesIO(json.dumps(body).encode()))
            with patch('urllib.request.OpenerDirector.open',side_effect=failure) as req:
                with self.assertRaisesRegex(expected,match) as caught:
                    call(endpoint,token='private-token')
                self.assertNotIn('private-token',str(caught.exception))
                self.assertEqual(req.call_count,1)
        yt_tok_err = urllib.error.HTTPError('https://oauth2.googleapis.com/tokeninfo',400,'',{},
            io.BytesIO(b'{"error":"invalid_token","error_description":"private-token"}'))
        with patch('urllib.request.OpenerDirector.open',side_effect=yt_tok_err):
            with self.assertRaisesRegex(GrantExpired,'YouTube venció') as caught:
                call(yt_tok_err.url,token='private-token')
            self.assertNotIn('private-token',str(caught.exception))
        yt_api_err = urllib.error.HTTPError('https://youtubeanalytics.googleapis.com/v2/reports',403,'',{},
            io.BytesIO(b'{"error":{"code":403,"message":"private-token"}}'))
        with patch('urllib.request.OpenerDirector.open',side_effect=yt_api_err):
            with self.assertRaisesRegex(AccessDenied,'HTTP 403') as caught:
                call(yt_api_err.url,token='private-token')
            self.assertNotIn('private-token',str(caught.exception))

    def test_retry_only_safe_reads(self):
        import socket
        import urllib.error
        from social_api import call, TransportError
        url = 'https://example.org/id'
        with patch('time.sleep'), patch('urllib.request.OpenerDirector.open',
                side_effect=[urllib.error.URLError(socket.gaierror()),io.BytesIO(b'{"id":"123"}')]) as req:
            self.assertEqual(call(url),{'id':'123'})
            self.assertEqual(req.call_count,2)
        for issue, description in [(TimeoutError(),'tardó'),(socket.gaierror(),'DNS'),
                                   (ConnectionError(),'interrumpió')]:
            with patch('urllib.request.OpenerDirector.open',side_effect=issue) as req:
                with self.assertRaisesRegex(TransportError,description):
                    call(url,form={'value':'private'})
                self.assertEqual(req.call_count,1)
        with patch('urllib.request.OpenerDirector.open',return_value=io.BytesIO(b'<html>private</html>')) as req:
            with self.assertRaisesRegex(TransportError,'ilegible') as err:
                call(url,body={'caption':'One'})
            self.assertEqual(req.call_count,1)
            self.assertNotIn('private',str(err.exception))
        with patch('urllib.request.OpenerDirector.open') as req:
            with self.assertRaisesRegex(Problem,'espacios'):
                call(url, token='bad value')
            req.assert_not_called()

    def test_candidate_does_not_erase_verified_account(self):
        from social_api import GrantExpired, AccessDenied
        config = dict(INSTAGRAM_USER_ID='123',INSTAGRAM_LOGIN='facebook',INSTAGRAM_ACCESS_TOKEN='previous')
        write_config(self.s.cfg,config)
        payload = dict(op='connect',net='instagram',values={**config,'INSTAGRAM_ACCESS_TOKEN':'candidate'})
        with patch.object(Fake,'account',side_effect=GrantExpired('Venció el token')):
            with self.assertRaisesRegex(Problem,'Venció'):
                self.s.action(payload)
        self.assertEqual(self.s.account('instagram')['uid'],'instagram')
        self.assertEqual(Client(self.s.cfg,'instagram').c,config)
        with patch.object(Fake,'check_publishing',side_effect=AccessDenied('Falta instagram_content_publish')):
            with self.assertRaisesRegex(Problem,'instagram_content_publish'):
                self.s.action(payload)
        self.assertEqual(self.s.account('instagram')['uid'],'instagram')
        self.assertEqual(Client(self.s.cfg,'instagram').c,config)
        with patch.object(Fake,'check_publishing',side_effect=AccessDenied('Falta instagram_content_publish')):
            with self.assertRaisesRegex(Problem,'instagram_content_publish'):
                self.s.action(dict(op='probe',net='instagram'))
        self.assertEqual(self.s.account('instagram')['uid'],'')
        self.assertIn('instagram_content_publish',self.s.account('instagram')['error'])
        result = self.s.action(payload)
        self.assertEqual(result['uid'],'instagram')
        self.assertEqual(result['publishing'],'')
        self.assertEqual(Client(self.s.cfg,'instagram').c['INSTAGRAM_ACCESS_TOKEN'],'candidate')
        self.assertNotIn('candidate',str(self.s.snapshot()))
        self.assertEqual(self.s.action(dict(op='probe',net='instagram'))['publishing'],'')

    def test_instagram_page_id_is_resolved_for_all_operations(self):
        config = dict(INSTAGRAM_USER_ID='111',INSTAGRAM_ACCESS_TOKEN='secret',INSTAGRAM_LOGIN='facebook')
        write_config(self.s.cfg,config)
        page = {'id':'111','instagram_business_account':{'id':'222'}}
        responses=[page,{'id':'222','username':'test'},
                   {'data':[{'quota_usage':0}]}, {'data':[]}, {'data':[]},
                   {'data':[]}, {'id':'container'}, {'success':True}, {'status_code':'FINISHED'},
                   page, {'id':'published'}]
        with patch('social_api.call',side_effect=responses) as calls:
            c=Client(self.s.cfg,'instagram')
            self.assertEqual(c.account(),('222','test'))
            c.check_publishing()
            self.assertEqual(c.recent(),[])
            phase,remote=c.publish(self.s.media('ice')[2],'a','b',lambda *args:None)
            self.assertEqual(Client(self.s.cfg,'instagram').poll(phase,remote,lambda *args:None),('live','published'))
        paths=[req.args[0] for req in calls.call_args_list]
        self.assertFalse(any('/111/' in path for path in paths))
        self.assertTrue(paths[-1].endswith('/222/media_publish'))
        self.assertEqual(c.c['INSTAGRAM_USER_ID'],'111')

    def test_latest_uses_only_linked_reel(self):
        reel = {'id':'123','when':'2026-01-01','reel':True}
        with patch.object(Fake,'recent',return_value=[{'id':'999','reel':False},reel],create=True):
            latest = dict(op='latest',net='instagram')
            result = self.s.action(latest)
            self.assertEqual(result['reel'],reel)
            self.assertIsNone(result['key'])
            self.assertEqual(self.s.snapshot()['samples'],[])
            self.s.action(self.link)
            result = self.s.action(latest)
            self.assertEqual(result['key'],'ice')
            self.assertEqual(self.s.snapshot()['samples'][0]['metrics']['skip'],42.5)

    def test_reset_only_confirmed_inbox(self):
        self.s.action(dict(self.job,nets=['tiktok'],inbox=True))
        reset = dict(op='reset_inbox',net='tiktok',key='ice',checked=True,remote='draft-1')
        self.assertRaises(Problem,self.s.action,reset)
        self.s.sql("UPDATE posts SET phase='inbox', remote='draft-1'")
        for bad in [dict(checked=False),dict(remote='draft-2'),dict(net='instagram')]:
            self.assertRaises(Problem,self.s.action,dict(reset,**bad))
        self.s.action(reset)
        self.assertFalse(self.s.post('ice','tiktok'))
        self.assertFalse(Fake.sent)
        self.s.action(dict(self.link,net='tiktok',remote='draft-1'))
        self.assertRaises(Problem,self.s.action,reset)

    def test_version_lock(self):
        change=dict(op='edition',key='ice',version='short')
        self.assertRaises(Problem,self.s.action,change)
        alt=self.data/'ready/ice/v08'
        alt.mkdir()
        for path in inventory.paths(alt,'ice'):
            path.write_bytes(b'new')
        self.s.action(change)
        self.assertEqual(self.s.media('ice')[2].read_bytes(),b'new')
        self.assertEqual(self.s.media('ice','base')[2].read_bytes(),b'file')
        self.assertRaises(Problem,self.s.action,self.job)
        self.s.action(dict(self.job,version='short'))
        self.assertRaises(Problem,self.s.action,dict(change,version='base'))
        self.s.tick()
        self.s.sql("UPDATE posts SET updated=0")
        self.s.tick()
        self.assertEqual(self.s.media('ice')[2].parent,self.data/'published/ice/v08')

    def test_instrumental_preview_and_selection(self):
        import json
        alt = self.data/'ready/ice/instrumental'
        alt.mkdir()
        for folder, voice in [(alt.parent,'alex-cached'),(alt,'off')]:
            for path in inventory.paths(folder,'ice'):
                path.write_bytes(b'test')
            inventory.paths(folder,'ice')[0].write_text(json.dumps(dict(edition=10,style='standard',seconds=19,lines=['Question'],voice=voice)))
        formats=self.s.snapshot('publicaciones')['cards']['ice']
        self.assertTrue(formats['voice'])
        self.assertEqual(set(formats['versions']),{'base','instrumental'})
        self.s.action(dict(op='edition',key='ice',version='instrumental'))
        self.assertFalse(self.s.snapshot('publicaciones')['cards']['ice']['voice'])
        self.assertEqual(self.s.media('ice')[0].parent,alt)
        self.assertRaises(Problem,self.s.action,self.job)
        self.s.action(dict(self.job,version='instrumental'))
        self.assertRaises(Problem,self.s.action,dict(op='edition',key='ice',version='base'))
        self.assertRaises(Problem,self.s.media,'ice','../../')

    def test_incomplete_provider_reply_is_private(self):
        from server import message
        for err in [KeyError('token value'), IndexError('secret')]:
            self.assertIn('Faltan datos',message(err))
            self.assertNotIn(type(err).__name__,message(err))
            self.assertNotIn(str(err),message(err))

    def test_separate_endpoints(self):
        import json
        class Wire:
            out=b''
            def makefile(self,*args,**kwargs):return io.BytesIO(self.req)
            def sendall(self,buf):self.out+=bytes(buf)
        def req(path,action=None,key='test',origin='http://127.0.0.1:8767'):
            wire=Wire()
            body=json.dumps(action).encode() if action else b''
            method='POST' if action else 'GET'
            wire.req=(f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8767\r\nX-Studio: {key}\r\n'
                      f'Origin: {origin}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n').encode()+body
            handler(self.s,'test')(wire,('127.0.0.1',1234),None)
            headers,data=wire.out.split(b'\r\n\r\n')
            return int(headers.split()[1]),data
        for section in ('metricas','publicaciones','cuentas'):
            self.assertEqual(req('/'+section)[0],200)
            path='/api/'+section
            self.assertEqual(req(path,key='bad')[0],403)
            status,reply=req(path)
            self.assertEqual(status,200)
            data=json.loads(reply)
            self.assertEqual('samples' in data,section=='metricas')
            self.assertEqual('inventory' in data,section=='publicaciones')
            self.assertEqual('posts' in data,section!='cuentas')
            self.assertEqual('publishing' in data['accounts']['instagram'], section=='cuentas')
            self.assertEqual('missing' in data['accounts']['instagram'], section!='metricas')
        for path in ('/api/cuentas','/api/metricas'):
            self.assertEqual(req(path,dict(op='pause',value=True))[0],400)
        self.assertEqual(req('/api/publicaciones',dict(op='pause',value=True),origin='https://example.org')[0],403)
        self.assertFalse(self.s.snapshot()['paused'])
        self.assertEqual(req('/api/publicaciones',dict(op='pause',value=True))[0],200)
        self.assertTrue(self.s.snapshot()['paused'])
        self.assertEqual(req('/api/metricas',dict(op='sync'))[0],200)
        self.assertEqual(req('/api/cuentas',dict(op='probe',net='instagram'))[0],200)
        self.assertEqual(req('/api/extra')[0],404)

    def test_instagram_login_checks_id_account_type_and_public_base(self):
        from social_api import AccessDenied
        base_cfg = dict(INSTAGRAM_USER_ID='200', INSTAGRAM_ACCESS_TOKEN='mock',
                        INSTAGRAM_LOGIN='instagram', INSTAGRAM_PUBLIC_BASE='https://videos.example.com/reels')
        with patch('social_api.call', return_value={'id':'100','user_id':'999','username':'ig_user','account_type':'BUSINESS'}):
            with self.assertRaisesRegex(Problem, 'no coincide'):
                Client(self.s.cfg, 'instagram', config=base_cfg).account()
        with patch('social_api.call', return_value={'id':'100','user_id':'200','username':'ig_user','account_type':'PERSONAL'}):
            with self.assertRaisesRegex(AccessDenied, 'profesional'):
                Client(self.s.cfg, 'instagram', config=base_cfg).account()
        c_no_base = Client(self.s.cfg, 'instagram', config=dict(base_cfg, INSTAGRAM_PUBLIC_BASE=''))
        with patch('social_api.call', return_value={'id':'100','user_id':'200','username':'ig_user','account_type':'BUSINESS'}):
            self.assertEqual(c_no_base.account(), ('200', 'ig_user'))
            with self.assertRaisesRegex(Problem, 'HTTPS'):
                c_no_base.check_publishing()
        c_ok = Client(self.s.cfg, 'instagram', config=base_cfg)
        with patch('social_api.call', side_effect=[
            {'id':'100','user_id':'200','username':'ig_user','account_type':'BUSINESS'},
            {'data':[{'quota_usage':1,'config':{'quota_total':50}}]},
            {'data':[]},
            {'data':[]},
        ]):
            self.assertEqual(c_ok.account(), ('200', 'ig_user'))
            c_ok.check_publishing()

    def test_facebook_check_publishing_requires_publish_read_and_insights(self):
        from social_api import AccessDenied
        cfg = dict(FACEBOOK_PAGE_ID='456', META_ACCESS_TOKEN='secret')
        with patch('social_api.call', return_value={'id':'999','name':'Wrong Page','can_post':True}):
            with self.assertRaisesRegex(Problem, 'no corresponde'):
                Client(self.s.cfg, 'facebook', config=cfg).account()
        c_no_post = Client(self.s.cfg, 'facebook', config=cfg)
        with patch('social_api.call', return_value={'id':'456','name':'Page','can_post':False}):
            c_no_post.account()
            with self.assertRaisesRegex(AccessDenied, 'CREATE_CONTENT'):
                c_no_post.check_publishing()
        c_bad_sched = Client(self.s.cfg, 'facebook', config=cfg)
        with patch('social_api.call', side_effect=[{'id':'456','name':'Page','can_post':True}, {}]):
            c_bad_sched.account()
            with self.assertRaisesRegex(Problem, 'pages_manage_posts'):
                c_bad_sched.check_publishing()
        c_bad_ins = Client(self.s.cfg, 'facebook', config=cfg)
        with patch('social_api.call', side_effect=[
            {'id':'456','name':'Page','can_post':True}, {'data':[]}, {'data':[]}, {}
        ]):
            c_bad_ins.account()
            with self.assertRaisesRegex(Problem, 'read_insights'):
                c_bad_ins.check_publishing()
        c_ok = Client(self.s.cfg, 'facebook', config=cfg)
        with patch('social_api.call', side_effect=[
            {'id':'456','name':'Page','can_post':True}, {'data':[]}, {'data':[]}, {'data':[]}
        ]):
            self.assertEqual(c_ok.account(), ('456', 'Page'))
            c_ok.check_publishing()

    def test_youtube_check_publishing_verifies_channel_scopes_and_analytics(self):
        from social_api import AccessDenied
        cfg = dict(YOUTUBE_CLIENT_ID='cid', YOUTUBE_CLIENT_SECRET='sec', YOUTUBE_REFRESH_TOKEN='ref')
        with patch('social_api.call', side_effect=[{'access_token':'tok'}, {'items':[]}]):
            with self.assertRaisesRegex(Problem, 'canal de YouTube'):
                Client(self.s.cfg, 'youtube', config=cfg).account()
        full_scopes = 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly'
        for missing_scope, expected in [
            ('https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly', 'youtube.upload'),
            ('https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/yt-analytics.readonly', 'youtube.readonly'),
            ('https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly', 'yt-analytics.readonly'),
        ]:
            c = Client(self.s.cfg, 'youtube', config=cfg)
            with patch('social_api.call', side_effect=[
                {'access_token':'tok'},
                {'items':[{'id':'UC1','snippet':{'title':'Chan'},'status':{'isLinked':True}}]},
                {'scope':missing_scope},
            ]):
                c.account()
                with self.assertRaisesRegex(AccessDenied, expected):
                    c.check_publishing()
        c_api_denied = Client(self.s.cfg, 'youtube', config=cfg)
        with patch('social_api.call', side_effect=[
            {'access_token':'tok'},
            {'items':[{'id':'UC1','snippet':{'title':'Chan'},'status':{'isLinked':True}}]},
            {'scope':full_scopes},
            AccessDenied('Google/YouTube rechazó el permiso (HTTP 403).'),
        ]):
            c_api_denied.account()
            with self.assertRaisesRegex(AccessDenied, '403'):
                c_api_denied.check_publishing()
        c_ok = Client(self.s.cfg, 'youtube', config=cfg)
        with patch('social_api.call', side_effect=[
            {'access_token':'tok'},
            {'items':[{'id':'UC1','snippet':{'title':'Chan'},'status':{'isLinked':True}}]},
            {'scope':full_scopes},
            {'rows':[]},
        ]) as calls:
            self.assertEqual(c_ok.account(), ('UC1', 'Chan'))
            c_ok.check_publishing()
        tokeninfo_call = calls.call_args_list[2]
        self.assertEqual(tokeninfo_call.kwargs.get('token'), 'tok')
        self.assertIsNone(tokeninfo_call.kwargs.get('query'))

    def test_tiktok_check_publishing_rejects_broken_state(self):
        from social_api import AccessDenied, GrantExpired
        cfg = dict(ZERNIO_API_KEY='mock', ZERNIO_TIKTOK_ACCOUNT_ID='tt1')
        base_acc = dict(id='tt1', platform='tiktok', status='connected', isEnabled=True,
                        isActive=True, needsReconnection=False, username='test_tt',
                        # Zernio's own token TTL can look stale while it auto-refreshes.
                        tokenExpiresAt='2020-01-01T00:00:00Z')
        for patch_fields, exc_type, msg in [
            ({'needsReconnection': True}, GrantExpired, 'reconexión'),
            ({'isActive': False}, Problem, 'desactivada'),
            ({'parkedAt': '2026-12-13T00:00:00Z'}, Problem, 'pausada'),
        ]:
            c = Client(self.s.cfg, 'tiktok', config=cfg)
            with patch('social_api.call', return_value=dict(base_acc, **patch_fields)):
                with self.assertRaisesRegex(exc_type, msg):
                    c.account()
        c_no_pub = Client(self.s.cfg, 'tiktok', config=cfg)
        with patch('social_api.call', return_value=dict(base_acc, capabilities={'canPublish': False})):
            c_no_pub.account()
            with self.assertRaisesRegex(AccessDenied, 'permiso de publicación'):
                c_no_pub.check_publishing()
        c_bad_posts = Client(self.s.cfg, 'tiktok', config=cfg)
        with patch('social_api.call', side_effect=[base_acc, {}]):
            c_bad_posts.account()
            with self.assertRaisesRegex(Problem, 'no confirmó acceso'):
                c_bad_posts.check_publishing()
        c_ok = Client(self.s.cfg, 'tiktok', config=cfg)
        with patch('social_api.call', side_effect=[base_acc, {'data':[]}]):
            self.assertEqual(c_ok.account(), ('tt1', 'test_tt'))
            c_ok.check_publishing()

    def test_desktop_accounts_connect_probe_and_guards(self):
        import json, threading
        from http.client import HTTPConnection
        from http.server import ThreadingHTTPServer
        import server as studio_server
        secret_tok = 'super-secret-fb-page-token-xyz'
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / 'desktop_accounts'
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(None, None)) as server, \
                patch.object(studio_server, 'PORT', server.server_port), \
                patch.object(studio_server.inventory, 'DATA', root):
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def req(path, body=None, origin=None, panel='1'):
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                headers = {'Origin': origin or f'http://127.0.0.1:{server.server_port}',
                           'Content-Type': 'application/json'}
                if panel is not None:
                    headers['X-Accounts-Panel'] = panel
                conn.request('GET' if body is None else 'POST', path,
                             json.dumps(body) if body is not None else None, headers)
                r = conn.getresponse()
                raw = r.read()
                conn.close()
                self.assertNotIn(secret_tok.encode(), raw)
                return r.status, json.loads(raw) if raw else {}
            try:
                # Header and origin guards
                self.assertEqual(req('/api/cuentas', panel=None)[0], 403)
                self.assertEqual(req('/api/cuentas', dict(op='probe', net='facebook'), origin='https://evil.example')[0], 403)
                self.assertEqual(req('/api/publicaciones')[0], 404)
                self.assertEqual(req('/action', dict(op='pause', value=False))[0], 403)

                # Read-only GET returns live missing fields without creating local files
                code, snap = req('/api/cuentas')
                self.assertEqual(code, 200)
                self.assertEqual(snap['accounts']['tiktok']['missing'], ['ZERNIO_API_KEY'])
                self.assertEqual(snap['accounts']['facebook']['missing'], ['FACEBOOK_PAGE_ID', 'META_ACCESS_TOKEN'])
                self.assertFalse(root.exists())

                # Disallowed operations are rejected
                for bad_op in ('schedule', 'retry', 'pause', 'latest', 'link'):
                    self.assertEqual(req('/api/cuentas', dict(op=bad_op, net='facebook'))[0], 400)

                # Rejected connect must NOT persist credentials
                with patch('social_api.call', side_effect=Problem('Token inválido')):
                    code, err = req('/api/cuentas', dict(
                        op='connect', net='facebook',
                        values=dict(FACEBOOK_PAGE_ID='456', META_ACCESS_TOKEN=secret_tok)))
                self.assertEqual(code, 400)
                self.assertIn('Token inválido', err['error'])
                self.assertFalse((root / 'accounts.json').exists())

                # Successful connect verifies identity + publishing, writes 0600 config, updates snapshot
                with patch('social_api.call', side_effect=[
                    {'id': '456', 'name': 'WhatAmICraft Page', 'can_post': True},
                    {'data': []}, {'data': []}, {'data': []},
                ]):
                    code, res = req('/api/cuentas', dict(
                        op='connect', net='facebook',
                        values=dict(FACEBOOK_PAGE_ID='456', META_ACCESS_TOKEN=secret_tok)))
                self.assertEqual(code, 200)
                self.assertEqual(res['uid'], '456')
                self.assertEqual(res['name'], 'WhatAmICraft Page')
                cfg_path = root / 'accounts.json'
                self.assertTrue(cfg_path.is_file())
                self.assertEqual(cfg_path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(json.loads(cfg_path.read_text())['META_ACCESS_TOKEN'], secret_tok)

                code, snap = req('/api/cuentas')
                self.assertEqual(code, 200)
                self.assertEqual(snap['accounts']['facebook']['name'], 'WhatAmICraft Page')
                self.assertEqual(snap['accounts']['facebook']['missing'], [])

                # Probe and recent work in desktop mode
                with patch('social_api.call', side_effect=[
                    {'id': '456', 'name': 'WhatAmICraft Page', 'can_post': True},
                    {'data': []}, {'data': []}, {'data': []},
                ]):
                    self.assertEqual(req('/api/cuentas', dict(op='probe', net='facebook'))[0], 200)
                with patch('social_api.call', side_effect=[
                    {'id': '456', 'name': 'WhatAmICraft Page', 'can_post': True},
                    {'data': [{'id': 'vid1', 'description': 'Magma', 'created_time': '2026-12-14T10:00:00Z'}]},
                ]):
                    code, items = req('/api/cuentas', dict(op='recent', net='facebook'))
                self.assertEqual(code, 200)
                self.assertEqual(items[0]['id'], 'vid1')
            finally:
                server.shutdown()
                thread.join()

        html = studio_server.desktop_page().decode()
        self.assertIn('X-Accounts-Panel', html)
        self.assertIn('Configurar', html)

    def test_serve_mode_exposes_architecture_and_plan_with_studio_auth(self):
        import json, sqlite3, threading
        from http.client import HTTPConnection
        from http.server import ThreadingHTTPServer
        import server as studio_server
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        # Pre-existing DB without paused flag (e.g. created by desktop accounts)
        db = sqlite3.connect(root / 'social.sqlite3', isolation_level=None)
        db.executescript(studio_server.DB_SCHEMA)
        db.close()
        studio = Studio(root, {'magma_block': {'clues': [{'caption': 'Hot'}]}}, client=Fake)
        self.assertEqual(studio.flag('paused'), '1')
        secret = 'test-serve-secret-token'
        with ThreadingHTTPServer(('127.0.0.1', 0), studio_server.handler(studio, secret)) as server, \
                patch.object(studio_server, 'PORT', server.server_port):
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def req(path, body=None, tok=secret):
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                headers = {'Origin': f'http://127.0.0.1:{server.server_port}',
                           'Content-Type': 'application/json', 'X-Architecture': '1'}
                if tok is not None:
                    headers['X-Studio'] = tok
                conn.request('GET' if body is None else 'POST', path, body, headers)
                r = conn.getresponse()
                raw = r.read()
                conn.close()
                return r.status, raw
            try:
                for p in ('/arquitectura', '/plan', '/architecture.js', '/roadmap.js'):
                    self.assertEqual(req(p, tok=None)[0], 200)
                self.assertEqual(req('/api/arquitectura', tok=None)[0], 403)
                self.assertEqual(req('/api/plan', tok=None)[0], 403)
                self.assertEqual(req('/api/arquitectura')[0], 200)
                self.assertEqual(req('/api/plan')[0], 200)
            finally:
                server.shutdown()
                thread.join()

    def test_publish_attaches_cover_thumbnail_across_all_four_networks(self):
        vid = self.data / 'clip.mp4'
        vid.write_bytes(b'video-bytes')
        pic = self.data / 'clip.png'
        pic.write_bytes(b'\x89PNG\r\n\x1a\nfake-cover')
        cfg = self.data / 'thumb-config.json'
        write_config(cfg, {
            'INSTAGRAM_USER_ID': '123', 'INSTAGRAM_ACCESS_TOKEN': 'secret', 'INSTAGRAM_LOGIN': 'facebook',
            'FACEBOOK_PAGE_ID': '456', 'META_ACCESS_TOKEN': 'secret',
            'ZERNIO_API_KEY': 'mock',
        })

        # 1. YouTube uploads PNG to thumbnails/set after video upload
        yt = Client(cfg, 'youtube'); yt.token = 'mock'
        with patch('social_api.call', side_effect=['https://www.googleapis.com/upload', {'id': 'yt123'}, {'items': []}]) as api:
            self.assertEqual(yt.publish(vid, 'T', 'C', lambda *_: None, cover=pic), ('processing', 'yt123'))
            self.assertEqual(api.call_count, 3)
            thumb_call = api.call_args_list[2]
            self.assertEqual(thumb_call.args[0], 'https://www.googleapis.com/upload/youtube/v3/thumbnails/set')
            self.assertEqual(thumb_call.kwargs['query']['videoId'], 'yt123')
            self.assertEqual(thumb_call.kwargs['headers']['Content-Type'], 'image/png')
            self.assertEqual(thumb_call.kwargs['raw'], pic.read_bytes())

        # YouTube thumbnail rejection must NOT fail the already-uploaded video
        from social_api import AccessDenied
        with patch('social_api.call', side_effect=['https://www.googleapis.com/upload', {'id': 'yt999'}, AccessDenied('no custom thumb')]):
            self.assertEqual(yt.publish(vid, 'T', 'C', lambda *_: None, cover=pic), ('processing', 'yt999'))

        # 2. Facebook Reels uploads multipart PNG to /{video_id}/thumbnails
        fb = Client(cfg, 'facebook'); fb.token = 'mock'
        with patch('social_api.call', side_effect=[
            {'video_id': 'fb123', 'upload_url': 'https://rupload.facebook.com/u'}, {}, {'success': True}, {'id': 'th1'}
        ]) as api:
            self.assertEqual(fb.publish(vid, 'T', 'C', lambda *_: None, cover=pic), ('processing', 'fb123'))
            self.assertEqual(api.call_count, 4)
            thumb_call = api.call_args_list[3]
            self.assertTrue(thumb_call.args[0].endswith('/fb123/thumbnails'))
            self.assertIn('multipart/form-data; boundary=', thumb_call.kwargs['headers']['Content-Type'])
            self.assertIn(b'fake-cover', thumb_call.kwargs['raw'])
            self.assertIn(b'name="is_preferred"\r\n\r\ntrue', thumb_call.kwargs['raw'])

        # 3. Instagram Reels sets thumb_offset='0' to select embedded Frame 0
        ig = Client(cfg, 'instagram'); ig.token = 'mock'
        with patch('social_api.call', side_effect=[
            {'id': '456', 'instagram_business_account': {'id': '123'}}, {'id': 'c1'}, {'success': True}
        ]) as api:
            self.assertEqual(ig.publish(vid, 'T', 'C', lambda *_: None, cover=pic), ('container', 'c1'))
            self.assertEqual(api.call_args_list[1].kwargs['form']['thumb_offset'], '0')

        # 4. TikTok (Zernio) uploads PNG cover + sets videoCoverTimestampMs=0 & thumbnailUrl
        tt = Client(cfg, 'tiktok')
        account = dict(id='tt1', platform='tiktok', status='connected', username='test')
        responses = [
            {'data': [account]},
            {'id': 'upv', 'uploadUrl': 'https://bucket.r2.cloudflarestorage.com/v'}, {}, {'url': 'https://media.zernio.com/v.mp4'},
            {'id': 'upc', 'uploadUrl': 'https://bucket.r2.cloudflarestorage.com/c'}, {}, {'url': 'https://media.zernio.com/c.png'},
            {'id': 'post1'},
        ]
        with patch('social_api.call', side_effect=responses) as api:
            self.assertEqual(tt.publish(vid, 'T', 'C', lambda *_: None, cover=pic), ('processing', 'post1'))
            opts = api.call_args_list[-1].kwargs['body']['platforms'][0]['platformOptions']
            self.assertEqual(opts['videoCoverTimestampMs'], 0)
            self.assertEqual(opts['thumbnailUrl'], 'https://media.zernio.com/c.png')

    def test_inventory_thumbnail_picker_and_selection(self):
        import json
        class Wire:
            out=b''
            def makefile(self,*args,**kwargs):return io.BytesIO(self.req)
            def sendall(self,buf):self.out+=bytes(buf)
        def req(path,action=None,key='test',origin='http://127.0.0.1:8767'):
            wire=Wire()
            body=json.dumps(action).encode() if action else b''
            method='POST' if action else 'GET'
            wire.req=(f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8767\r\nX-Studio: {key}\r\n'
                      f'Origin: {origin}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n').encode()+body
            handler(self.s,'test')(wire,('127.0.0.1',1234),None)
            headers,data=wire.out.split(b'\r\n\r\n',1)
            return int(headers.split()[1]),data

        orig_bytes = b'original-cover-bytes'
        cover_path = inventory.paths(self.data/'ready/ice','ice')[1]
        cover_path.write_bytes(orig_bytes)

        # Requires X-Studio auth
        self.assertEqual(req('/api/thumbnails/ice',key='bad')[0],403)
        self.assertEqual(req('/thumbnail/ice/split_peek',key='bad')[0],403)

        # Lists 6 viral styles + original backup and detects current='original'
        status,body = req('/api/thumbnails/ice')
        self.assertEqual(status,200)
        info = json.loads(body)
        self.assertEqual(info['current'],'original')
        self.assertTrue(info['editable'])
        ids = [v['id'] for v in info['variants']]
        self.assertEqual(ids,['split_peek','macro_zoom','versus_bait','danger_clue','close_up','case_file','original'])

        # Serves PNG bytes for each variant and 404 for unknown style
        status,png_bytes = req('/thumbnail/ice/versus_bait')
        self.assertEqual(status,200)
        self.assertTrue(png_bytes.startswith(b'\x89PNG\r\n\x1a\n'))
        self.assertEqual(req('/thumbnail/ice/unknown')[0],404)

        # Select versus_bait via /api/publicaciones -> replaces active cover file and updates card_summary
        status,res = req('/api/publicaciones',dict(op='thumbnail',key='ice',style='versus_bait'))
        self.assertEqual(status,200)
        self.assertEqual(json.loads(res)['style'],'versus_bait')
        self.assertEqual(cover_path.read_bytes(),png_bytes)
        snap = self.s.snapshot('publicaciones')
        self.assertEqual(snap['cards']['ice']['thumb'],'versus_bait')
        self.assertIn('thumb_rev',snap['cards']['ice'])

        # /cover/ice/base?v=... serves the updated cover bytes
        status,served_cover = req(f"/cover/ice/base?v={snap['cards']['ice']['thumb_rev']}")
        self.assertEqual(status,200)
        self.assertEqual(served_cover,png_bytes)

        # Switching back to original restores exact original bytes
        status,_ = req('/api/publicaciones',dict(op='thumbnail',key='ice',style='original'))
        self.assertEqual(status,200)
        self.assertEqual(cover_path.read_bytes(),orig_bytes)

        # Switching is blocked while an upload is in flight
        self.s.sql("INSERT INTO posts(key,net,phase,remote,due,updated,title,caption,uid) VALUES('ice','instagram','uploading','',0,0,'t','c','instagram')")
        status,_ = req('/api/publicaciones',dict(op='thumbnail',key='ice',style='split_peek'))
        self.assertEqual(status,400)

    def test_sync_reports_progress_and_wakes_worker(self):
        # No live posts -> sync finishes immediately with total=0
        empty = self.s.action(dict(op='sync'))
        self.assertFalse(empty['sync']['active'])
        self.assertEqual(empty['sync']['total'], 0)

        # Link posts across all 4 networks + a 5th live post to verify manual sync processes all (>4)
        for n in NETWORKS:
            self.s.action(dict(self.link, net=n, remote='r-'+n))
        self.s.sql("INSERT INTO posts(key,net,phase,remote,due,published,updated,title,caption,uid,last_fetch) VALUES('other','instagram','live','r-extra',0,?,0,'t','c','instagram',?)",
                   (now()-3600, now()))
        self.s.wake.clear()
        started = self.s.action(dict(op='sync'))
        self.assertTrue(self.s.wake.is_set())
        self.assertTrue(started['sync']['active'])
        self.assertEqual(started['sync']['total'], 5)
        self.assertEqual(started['sync']['done'], 0)
        self.assertTrue(self.s.snapshot('metricas')['sync']['active'])

        seen = []
        orig_metrics = Fake.metrics
        def tracked_metrics(fake_self, remote):
            seen.append((fake_self.net, remote, dict(self.s.snapshot('metricas')['sync'])))
            if remote == 'r-tiktok':
                raise Problem('Sin métricas todavía')
            return orig_metrics(fake_self, remote)

        with patch.object(Fake, 'metrics', tracked_metrics):
            self.s.tick()

        self.assertEqual(len(seen), 5)
        self.assertTrue(all(st['active'] and st['current'] is not None for _, _, st in seen))
        final = self.s.snapshot('metricas')['sync']
        self.assertFalse(final['active'])
        self.assertEqual(final['total'], 5)
        self.assertEqual(final['done'], 5)
        self.assertEqual(final['errors'], 1)
        self.assertIsNone(final['current'])
        self.assertGreater(final['finished'], 0)

class CreativeTests(unittest.TestCase):
    def test_freeze_per_upload_and_manual_override(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            data=Path(folder);s=Studio(data,{'ice':{'clues':[{'caption':'Guess'}]}},Fake)
            self.addCleanup(s.db.close);Fake.wrong=False
            s.action(dict(op='pause',value=False));path=data/'ready/ice';path.mkdir()
            meta,cover,video=inventory.paths(path,'ice');video.write_bytes(b'video')
            meta.write_text(json.dumps(dict(edition=10,intro_id='spring_stars_up',intro_seconds=4.8,thumbnail_style='close_up')))
            cover.write_bytes(b'cover');s.probe('instagram');s.probe('youtube')
            for net in ('instagram','youtube'):
                s.action(dict(op='schedule',key='ice',due=now(),nets=[net],accounts={net:net},title='Quiz',caption='Quiz',approve=True))
            with patch('inventory.validate'):
                s.tick();first=s.sql("SELECT net FROM posts WHERE phase='processing'").fetchone()[0]
                (path/'thumbnails').mkdir();(path/'thumbnails/case_file.png').write_bytes(b'case');cover.write_bytes(b'case');s.setflag('thumb:ice','case_file');s.tick()
            rows={net:json.loads(s.flag('creative:ice:'+net)) for net in ('instagram','youtube')}
            self.assertEqual(rows[first]['thumb'],'close_up');self.assertEqual(rows[first]['concept'],'fall')
            self.assertEqual(rows['youtube' if first=='instagram' else 'instagram']['thumb'],'case_file')
            s.sql("UPDATE posts SET phase='live'");self.assertTrue(all(p['creative']['source']=='submission' for p in s.snapshot('metricas')['posts']))
            self.assertEqual(s.creative('ice',archived=True)['source'],'archive')

    def test_ctr_validated_not_estimated_from_views(self):
        from server import valid_metrics
        self.assertRaises(Problem,valid_metrics,dict(cover_clicks=3))
        self.assertRaises(Problem,valid_metrics,dict(cover_impressions=2,cover_clicks=3))
        self.assertNotIn('cover_clicks',valid_metrics(dict(views=500)))
        self.assertEqual(valid_metrics(dict(cover_impressions=5,cover_clicks=0))['cover_clicks'],0)
