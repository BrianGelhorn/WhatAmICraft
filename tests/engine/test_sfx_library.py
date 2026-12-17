from pathlib import Path as _Path
import sys as _sys
_ENG = str(_Path(__file__).resolve().parents[2] / 'whatamicraft' / 'engine')
if _ENG not in _sys.path:
    _sys.path.insert(0, _ENG)
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
import numpy as np
from whatamicraft.engine.sound.sfx_library import Foley, SR


class TestFoley(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.bank = Path(td.name)
        env = patch.dict(os.environ, {'WAC_SFX':'auto'})
        env.start()
        self.addCleanup(env.stop)
        self.path = self.bank/'aaaaaaaaaaaa.wav'
        with wave.open(str(self.path), 'wb') as w:
            w.setparams((1,2,SR,0,'NONE',''))
            w.writeframes((np.sin(np.arange(4800)*.4)*4100).astype('<i2').tobytes())
        row = dict(id='aaaaaaaaaaaa', frames=4800, anchor=480, hz=730,
                   sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
        (self.bank/'index.json').write_text(json.dumps([dict(row, slot=s) for s in ('bounce','click')]))

    def test_sync_and_spacing(self):
        f = Foley('seed', self.bank)
        start,x = f.pick('bounce',1.5)
        self.assertAlmostEqual(start,1.49)
        self.assertEqual(len(x),4800)
        self.assertIsNone(f.pick('bounce',4))
        self.assertIsNone(f.pick('click',1.6))
        self.assertIsNone(f.pick('unknown',8))

    def test_bad_missing_or_disabled_bank(self):
        os.environ['WAC_SFX']='synth'
        self.assertIsNone(Foley('seed',self.bank).pick('bounce',3))
        os.environ['WAC_SFX']='auto'
        self.path.write_bytes(b'bad')
        self.assertIsNone(Foley('seed',self.bank).pick('bounce',3))
        self.assertIsNone(Foley('seed',self.bank/'missing').pick('click',2))
        (self.bank/'index.json').write_text('[{}, null, {"slot":"bounce","id":"../../bad"}]')
        self.assertIsNone(Foley('seed',self.bank).pick('bounce',1))
