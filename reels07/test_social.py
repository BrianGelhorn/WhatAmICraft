import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import control
from social import Studio, Problem, handler, now, when
from social_api import Client, NETWORKS, checked_upload, write_config


class Fake:
    sent = []
    wrong = False
    def __init__(self, config, net):
        self.net=net
        self.c={}
    def missing(self):
        return []
    def account(self):
        return ('wrong' if self.wrong else self.net), 'Channel'
    def publish(self,video,title,caption,checkpoint):
        self.sent.append(self.net)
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
        for file in control.paths(path,'ice'):
            file.write_bytes(b'file')
        for n in NETWORKS:
            self.s.probe(n)
        self.job=dict(op='schedule',key='ice',due=now(),nets=['instagram'],accounts={n:n for n in NETWORKS},
                      title='Quiz',caption='Guess',approve=True)
        self.link=dict(op='link',key='ice',net='instagram',published=now()-3600,remote='123',own=2)
        p=patch('control.validate')
        p.start()
        self.addCleanup(p.stop)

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
            'instagram':[{'id':'123'},{'success':True},{'status_code':'FINISHED'},{'id':'987'}],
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
                    self.assertEqual(call.call_args_list[0].kwargs['form']['upload_type'],'resumable')
        self.assertRaises(Problem,checked_upload,'https://googleapis.com.example.com/a',('googleapis.com',))

    def test_zernio_tiktok_delivers_only_a_draft(self):
        f = self.data/'clip.mp4'
        f.write_bytes(b'media')
        write_config(self.s.cfg, {'ZERNIO_API_KEY':'mock'})
        c = Client(self.s.cfg, 'tiktok')
        account = dict(id='tt1', platform='tiktok', status='connected', username='test')
        upload = 'https://bucket.r2.cloudflarestorage.com/signed'
        media = 'https://media.zernio.com/temp/clip.mp4'
        target = dict(platform='tiktok', accountId='tt1', status='published')
        responses = [{'data':[account]}, {'id':'up1','uploadUrl':upload}, {},
                     {'url':media}, {'id':'post1'}, {'platforms':[target]}]
        with patch('social_api.call', side_effect=responses) as api:
            self.assertEqual(c.account(), ('tt1','test'))
            checkpoint = []
            phase, remote = c.publish(f, 'Título', 'Descripción', lambda *args:checkpoint.append(args))
            self.assertEqual((phase,remote), ('processing','post1'))
            self.assertEqual(checkpoint, [('finishing','')])
            self.assertEqual(c.poll(phase, remote, None), ('inbox','post1'))
            self.assertEqual(c.poll('inbox', remote, None), ('inbox','post1'))
            self.assertEqual(api.call_count, 6)
            put = api.call_args_list[2]
            self.assertEqual(put.args, (upload,))
            self.assertNotIn('token', put.kwargs)
            post = api.call_args_list[4]
            self.assertEqual(post.args, ('https://api.zernio.com/v2/posts',))
            self.assertTrue(post.kwargs['headers']['Idempotency-Key'])
            self.assertTrue(post.kwargs['body']['platforms'][0]['platformOptions']['draft'])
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

    def test_instagram_facebook_login_distinguishes_page_and_profile(self):
        config = dict(INSTAGRAM_USER_ID='100', INSTAGRAM_ACCESS_TOKEN='mock', INSTAGRAM_LOGIN='facebook')
        write_config(self.s.cfg, config)
        client = Client(self.s.cfg, 'instagram')
        page = {'id':'100', 'connected_instagram_account':{'id':'200'}}
        with patch('social_api.call', return_value=page) as request:
            with self.assertRaisesRegex(Problem, 'pegá 200'):
                client.account()
            request.assert_called_once()
        self.assertEqual(client.c['INSTAGRAM_USER_ID'], '100')
        client.c['INSTAGRAM_USER_ID'] = '200'
        with patch('social_api.call', side_effect=[page, {'id':'200', 'username':'test_ig'}]):
            self.assertEqual(client.account(), ('200', 'test_ig'))
        with patch('social_api.call', return_value={'id':'100'}):
            with self.assertRaisesRegex(Problem, 'no mostró un Instagram vinculado'):
                client.account()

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
        with patch('control.validate',side_effect=lambda *_:self.s.action(dict(op='pause',value=True))):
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
