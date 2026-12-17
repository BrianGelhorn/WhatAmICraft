"""Offline checkpoints across interruptions, edits, dispatch and review."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from whatamicraft.studio import auto_produce as auto
from whatamicraft.engine import generate
from whatamicraft.engine.script.quiz_cues import build_cues
import attempts
import inventory
import telegram_bot


class Attempts(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)
        self.card=generate.load_cards()['ice']
        self.wav=self.data/'fake.wav'
        self.wav.write_bytes(b'voice')
        def mock(name,**kw):
            p=patch(name,**kw)
            self.addCleanup(p.stop)
            return p.start()
        mock('inventory.catalog',return_value={'ice':self.card})
        mock('remote_render.config',return_value={'enabled':True})
        mock('telegram_api.public_status',return_value={'configured':True})
        self.send=mock('telegram_bot.ApprovalBot.send_pending',return_value={})
        self.voice=mock('voice_synth.ensure_alex_voice',return_value=(self.wav,build_cues(self.card),{'cached':True}))
        mock('inventory.validate')
        mock('whatamicraft.engine.generate.verify')
        self.copy=mock('copy_gen.generate_ai_copy',return_value={'title':'Title','caption':'Caption'})
        self.render=mock('remote_render.render_video',side_effect=self.render_ok)
        mock('intro_lab.reserve',return_value=('mine_heart_up',1,False))

    def render_ok(self,data,key,out,**kw):
        def fake_encode(path,*args,compiled,**kwargs):
            frame,audio=compiled
            self.assertEqual(frame(7,90).get_height(),160)
            path.write_bytes(b'movie')
            path.with_suffix('.png').write_bytes(b'cover')
        with patch.object(generate,'render',fake_encode):
            generate.run({key:self.card},[key],out,workers=1,
                         **{k:v for k,v in kw.items() if k not in ('cfg','make_sheet')})
        (out/'contact-sheet.png').write_bytes(b'sheet')
        return {'host':'test'}

    def test_render_retry_keeps_script_voice_and_style(self):
        self.render.side_effect=RuntimeError('renderer offline')
        with self.assertRaisesRegex(RuntimeError,'offline'):
            auto.produce_one(self.data,block='ice')
        row=attempts.listing(self.data)[0]
        self.assertEqual((row['status'],row['step']),('failed','render'))
        self.assertEqual(len(row['lines']),3)
        checkpoint=self.render.call_args.kwargs['checkpoint']
        self.assertEqual((checkpoint/'alex.wav').read_bytes(),b'voice')
        self.render.side_effect=self.render_ok
        attempts.action(self.data,'resume',row['id'])
        uid=attempts.next_queued(self.data)
        res=auto.produce_one(self.data,resume=uid,queued_only=True)
        self.assertEqual(res['status'],'produced')
        self.assertEqual(self.render.call_args.kwargs['checkpoint'],checkpoint)
        self.voice.assert_called_once()
        self.assertEqual(attempts.listing(self.data)[0]['step'],'done')
        self.assertTrue((self.data/'pending_review/ice/review.json').exists())
        self.assertFalse((self.data/'ready/ice').exists())

    def test_copy_and_delivery_failures_do_not_rerender(self):
        self.copy.side_effect=RuntimeError('copy')
        with self.assertRaisesRegex(RuntimeError,'copy'):
            auto.produce_one(self.data,block='ice')
        row=attempts.listing(self.data)[0]
        self.assertEqual(row['step'],'copy')
        self.copy.side_effect=None
        self.send.side_effect=RuntimeError('network')
        with self.assertRaisesRegex(RuntimeError,'network'):
            auto.produce_one(self.data,resume=row['id'])
        self.assertEqual(attempts.listing(self.data)[0]['step'],'deliver')
        self.send.side_effect=None
        auto.produce_one(self.data,resume=row['id'])
        self.voice.assert_called_once()
        self.render.assert_called_once()
        self.assertEqual(self.copy.call_count,2)

    def test_history_actions_and_interrupted_lock(self):
        uid=attempts.action(self.data,'create',key='ice',note='Idea')
        attempts.action(self.data,'resume',uid)
        attempts.action(self.data,'pause',uid)
        self.assertIsNone(attempts.next_queued(self.data))
        with attempts.locked(self.data,uid) as job:
            attempts.save(self.data,job,status='running')
            with self.assertRaises(ValueError):
                attempts.action(self.data,'resume',uid)
        self.assertEqual(attempts.listing(self.data)[0]['status'],'paused')
        attempts.action(self.data,'trash',uid)
        with self.assertRaises(ValueError):
            attempts.action(self.data,'resume',uid)
        attempts.action(self.data,'restore',uid)
        attempts.action(self.data,'edit',uid,note='Otra')
        self.assertEqual(attempts.listing(self.data)[0]['note'],'Otra')
        bot=telegram_bot.ApprovalBot(self.data)
        with patch('telegram_api.send_message') as send:
            bot._attempt('view',uid,'x','1')
            buttons=send.call_args.kwargs['keyboard']
            cb=buttons[0][0]['callback_data']
            self.assertLessEqual(len(cb),64)
            bot._attempt(*cb.split(':')[1:],'x','1')
            self.assertEqual(attempts.next_queued(self.data),uid)

    def test_edit_invalidates_only_affected_steps(self):
        self.render.side_effect=RuntimeError('failed')
        with self.assertRaises(RuntimeError):
            auto.produce_one(self.data,block='ice')
        row=attempts.listing(self.data)[0]
        attempts.action(self.data,'edit',row['id'],intro='parcel_heart_up')
        self.assertEqual(attempts.listing(self.data)[0]['step'],'render')
        row['lines'][0]='Boats slide fast on top!'
        attempts.action(self.data,'edit',row['id'],lines=row['lines'])
        self.assertEqual(attempts.listing(self.data)[0]['step'],'voice')

    def test_edited_idea_uses_separate_recording_and_saved_script(self):
        uid=attempts.action(self.data,'create',key='ice')
        lines=attempts.listing(self.data)[0]['lines']
        lines[0]='Boats slide fast on top!'
        attempts.action(self.data,'edit',uid,lines=lines)
        def record(card,data,**kwargs):
            self.assertTrue(kwargs['cache_dir'].is_relative_to(attempts.folder(data,uid)))
            self.assertEqual(kwargs['segments'][1][2],lines[0])
            clues=build_cues(card)['clues']
            clues[0]['text']=lines[0]
            return self.wav,build_cues(card,saved_clues=clues),{'cached':False}
        self.voice.side_effect=record
        result=auto.produce_one(self.data,resume=uid)
        self.assertEqual(result['staged']['fragments']['clue1']['text'],lines[0])
        self.assertFalse((self.data/'narration/alex/ice').exists())
