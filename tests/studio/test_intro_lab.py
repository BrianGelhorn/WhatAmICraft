from pathlib import Path as _Path
import sys as _sys
for _d in ('studio', 'engine'):
    _p = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import threading
import intro_lab as lab
import review_queue as rq
from telegram_bot import ApprovalBot
from whatamicraft.engine.script.intro_specs import RECIPES, parts, BASE, concept, STORIES


class IntroTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name);self.clip=self.data/'source.mp4';self.clip.write_bytes(b'private preview')

    def store(self,key):
        return rq.stage_scene_demo(self.data,'intro_'+key,self.clip,title=lab.title(key),kind='intro',intro_id=key)

    def test_no_duplicates_until_exhaustion(self):
        for k in ('portal_stars_up','spring_heart_down','balloon_crown_skip'):
            lab.decide(self.data,self.store(k)['slug'],'approved')
        run=[lab.reserve(self.data,'video')[0] for _ in range(36)]
        self.assertEqual(set(run),{k for k in RECIPES if concept(k)=='fall'})
        self.assertNotEqual(run[-1],lab.reserve(self.data,'video')[0])
        self.assertGreaterEqual(sum(parts(a)[0]!=parts(b)[0] for a,b in zip(run,run[1:])),32)

    def test_reserved_rejected_and_unapproved(self):
        demo=lab.reserve(self.data,'demo')[0];self.assertNotEqual(parts(demo)[0],'drop')
        rec=self.store(demo)
        self.assertRaises(ValueError,lab.pin,self.data,demo)
        self.assertTrue(all(lab.reserve(self.data,'video')[0].startswith('drop_') for i in range(12)))
        lab.decide(self.data,rec['slug'],'rejected')
        self.assertRaises(ValueError,lab.decide,self.data,rec['slug'],'approved')
        self.assertNotIn(demo,[lab.reserve(self.data,'demo')[0] for _ in range(40)])

    def test_one_shot_and_rollback(self):
        lab.pin(self.data,BASE);r=lab.reserve(self.data,'video');self.assertEqual(r[0],BASE)
        self.assertIsNone(lab.next_choice(self.data));lab.rollback(self.data,r)
        self.assertEqual(lab.next_choice(self.data),BASE);self.assertEqual(lab.reserve(self.data,'video')[0],BASE)
        self.assertNotEqual(lab.reserve(self.data,'video')[0],BASE)

    def test_buttons_do_not_publish(self):
        bot=ApprovalBot(self.data);ready=threading.Event()
        with patch.object(bot,'_require_config',return_value=('test','99',{})),patch('telegram_bot.tg.send_message',return_value={}),patch('telegram_bot.tg.answer_callback'),patch('telegram_bot.tg.edit_reply_markup'),patch('telegram_bot.tg.send_video',side_effect=lambda *a,**kw:ready.set()) as sent,patch('intro_lab.demo',return_value=self.clip),patch('review_queue.approve_video') as promote:
            def click(data,chat=99):
                bot.process_update({'callback_query':{'id':'btn','message':{'message_id':44,'chat':{'id':chat}},'data':data}})
            click('run:intro:now',chat=12);self.assertFalse(ready.is_set())
            click('run:intro:now');self.assertTrue(ready.wait(4))
            for _ in range(100):
                if not bot._active_job:break
                threading.Event().wait(.01)
            row=rq.list_pending_scenes(self.data)[0]
            click(sent.call_args.kwargs['keyboard'][0][0]['callback_data'])
            self.assertIn(row['intro_id'],lab.catalog(self.data)[0]);click('intro:list:all');click('intro:pick:'+row['intro_id'])
            self.assertEqual(lab.next_choice(self.data),row['intro_id']);click('intro:pick:auto');self.assertIsNone(lab.next_choice(self.data))
            promote.assert_not_called();self.assertFalse((self.data/'ready').exists());self.assertFalse((self.data/'social.sqlite3').exists())

    def test_different_stories_first_then_variants(self):
        demos=[]
        for _ in range(9*len(STORIES)):
            key=lab.reserve(self.data,'demo')[0]
            demos.append(key);item=self.store(key)
            if len(demos)<=len(STORIES):lab.decide(self.data,item['slug'],'approved')
        self.assertEqual(len(set(demos)),9*len(STORIES))
        self.assertEqual({concept(k) for k in demos[:len(STORIES)]},set(STORIES))
        self.assertTrue(all(concept(a)!=concept(b) for a,b in zip(demos,demos[1:])))
        self.assertRaises(ValueError,lab.reserve,self.data,'demo')
        group=[concept(lab.reserve(self.data,'video')[0]) for _ in range(2*(1+len(STORIES)))]
        for j in (0,len(STORIES)+1):self.assertEqual(set(group[j:j+len(STORIES)+1]),set(STORIES)|{'fall'})

    def test_discovery_and_retired_history(self):
        from whatamicraft.engine.script.intro_specs import DISCOVERY, ACTIVE, RETIRED, HEADLINES, SYNOPSIS, CONCEPTS
        self.assertEqual(set(STORIES),set(SYNOPSIS))
        self.assertEqual({HEADLINES[k] for k in STORIES},{'Guess the block!'})
        self.assertEqual({concept(k) for k in ACTIVE},set(STORIES)|{'fall'})
        for old in RETIRED:
            key=old+'_heart_up'
            self.assertEqual(CONCEPTS[concept(key)],RETIRED[old])
            rec=self.store(key)
            self.assertRaises(ValueError,lab.decide,self.data,rec['slug'],'approved')
            rq.decide_scene(self.data,rec['slug'],'approved')
            self.assertNotIn(key,lab.catalog(self.data)[0])
            with lab.ledger(self.data) as db:
                for lane in ('video','demo'):
                    db.execute('INSERT INTO picks(lane,recipe) VALUES(?,?)',(lane,key))
                db.execute('INSERT OR REPLACE INTO forced VALUES(1,?)',(key,))
        self.assertIsNone(lab.next_choice(self.data))
        lab.decide(self.data,self.store(DISCOVERY)['slug'],'approved')
        new=[concept(lab.reserve(self.data,'demo')[0]) for _ in range(3)]
        self.assertEqual(set(new),set(STORIES)-{'mine'})
        vids=[lab.reserve(self.data,'video')[0] for _ in range(12)]
        self.assertEqual(vids[0],DISCOVERY)
        self.assertEqual([concept(k) for k in vids],['mine','fall']*6)
        self.assertEqual(len(set(vids)),12)

    def test_style_balancing(self):
        import auto_produce,json
        from whatamicraft.engine.script.thumbnail_specs import THUMBNAIL_STYLES
        for j,style in enumerate(THUMBNAIL_STYLES[:-1]):
            f=self.data/'ready'/str(j)/'WhatAmICraft-test.json';f.parent.mkdir(parents=True)
            f.write_text(json.dumps({'thumbnail_style':style,'intro_id':BASE}))
        self.assertEqual(auto_produce.choose_thumbnail(self.data,'next',BASE),THUMBNAIL_STYLES[-1])
