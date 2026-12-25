import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from whatamicraft.studio import daily_ab as ab, editorial as ed
from whatamicraft.studio.review_queue import ab_slot


class Daily(unittest.TestCase):
    def test_fixed_slots(self):
        now = datetime(2026,12,18,9,tzinfo=ab.TZ).timestamp()
        def slot(arm,dues):
            return ab_slot(arm,dues,now_ts=now)
        a = slot('A',[])
        b = slot('B',[a])
        self.assertEqual([datetime.fromtimestamp(t,ab.TZ).strftime('%d %H:%M')
                          for t in (a,b,slot('A',[a,b]),slot('B',[a,b]))],
                         ['18 19:30','18 12:30','19 19:30','19 12:30'])

    def test_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ed,'full',return_value=False) as full, \
                patch.object(ed.ap.remote_render,'config',return_value={'enabled':True}), \
                patch.object(ed.ap,'produce_one',return_value={'status':'produced'}) as make:
            root=Path(tmp)
            self.assertEqual(ab.run(root,'B')['status'],'produced')
            self.assertEqual(make.call_args.kwargs['ab_variant'],'B')
            self.assertTrue(make.call_args.kwargs['send_telegram'])
            self.assertEqual(ab.run(root,'B')['status'],'skipped_already_attempted')
            full.return_value=True
            self.assertEqual(ab.run(root,'A')['status'],'skipped_max_pending')
            make.assert_called_once()

    def test_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ab.mark(ab.folder(root)/'2026-12-18-B.json',dict(arm='B',state='produced',block='sand'))
            with sqlite3.connect(root/'social.sqlite3') as db:
                db.executescript("""CREATE TABLE posts(key,net,published,phase);
                CREATE TABLE samples(key,net,stamp,metrics);
                INSERT INTO posts VALUES ('sand','instagram',1000,'live');
                INSERT INTO samples VALUES ('sand','instagram',1010,'{"views":1}');
                INSERT INTO samples VALUES ('sand','instagram',88000,'{"views":120}');""")
            group=ab.report(root)['medians'][0]
            self.assertEqual(group['views'],120)
            self.assertIsNone(group['skip'])
            self.assertFalse(ab.report(root,48)['posts'])
