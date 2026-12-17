"""Unit tests for remote_render SSH/rsync delegation."""
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[2] / 'whatamicraft' / 'studio'
ENGINE = STUDIO.parent / 'engine'
for _p in (str(STUDIO), str(ENGINE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import remote_render


class RemoteRenderTests(unittest.TestCase):
    def test_config_parsing_and_validation(self):
        cfg_off = remote_render.config({})
        self.assertFalse(cfg_off['enabled'])
        self.assertEqual(cfg_off['workers'], 6)
        self.assertFalse(cfg_off['fallback'])

        cfg_on = remote_render.config({
            'WAC_RENDER_HOST': 'whatamicraft@192.168.0.202',
            'WAC_RENDER_WORKERS': '12',
            'WAC_RENDER_TIMEOUT': '900',
            'WAC_RENDER_FALLBACK': '1',
        })
        self.assertTrue(cfg_on['enabled'])
        self.assertEqual(cfg_on['host'], 'whatamicraft@192.168.0.202')
        self.assertEqual(cfg_on['workers'], 8)
        self.assertEqual(cfg_on['timeout'], 900)
        self.assertTrue(cfg_on['fallback'])

        with self.assertRaises(remote_render.RemoteRenderError):
            remote_render.config({'WAC_RENDER_HOST': 'bad;rm -rf /'})

    def test_render_video_syncs_runs_and_cleans_up(self):
        cfg = remote_render.config({
            'WAC_RENDER_HOST': 'whatamicraft@192.168.0.202',
            'WAC_RENDER_SSH_KEY': '/tmp/fake-key',
            'WAC_RENDER_WORKERS': '6',
        })
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0, stdout='lenovo-host\n', stderr='')

        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / 'data'
            (data_dir / 'narration' / 'alex' / 'slime_block').mkdir(parents=True)
            (data_dir / 'narration' / 'alex' / 'slime_block' / 'standard-timed.wav').write_bytes(b'wav')
            out_dir = Path(td) / 'out'
            with patch('remote_render.shutil.which', return_value='/usr/bin/fake'), \
                 patch('remote_render.subprocess.run', side_effect=fake_run):
                res = remote_render.render_video(
                    data_dir, 'slime_block', out_dir,
                    draft=True, voice='auto', intro='pulse_a_chime', keep_failed=True, cfg=cfg,
                )

        self.assertEqual(res['host'], 'whatamicraft@192.168.0.202')
        self.assertEqual(res['workers'], 6)
        ssh_cmds = [c[-1] for c in calls if c[0] == 'ssh']
        rsync_cmds = [c for c in calls if c[0] == 'rsync']
        # Must probe, run generate.py with --workers 6 --draft --intro --keep-failed, and clean up remote job dir
        self.assertTrue(any('generate.py' in s and '--workers 6' in s and '--draft' in s and '--intro pulse_a_chime' in s and '--keep-failed' in s for s in ssh_cmds))
        self.assertTrue(any(s.startswith('rm -rf -- "$HOME"/render-jobs/job-') for s in ssh_cmds))
        # Must push code + narration and pull out_dir back
        self.assertTrue(any('narration/alex/slime_block/' in c[-1] for c in rsync_cmds))
        self.assertTrue(any(c[-1] == str(out_dir) + '/' for c in rsync_cmds))

    def test_render_video_raises_clear_error_when_offline(self):
        cfg = remote_render.config({'WAC_RENDER_HOST': 'whatamicraft@192.168.0.202'})
        fail = types.SimpleNamespace(returncode=255, stdout='', stderr='Connection timed out')
        with tempfile.TemporaryDirectory() as td:
            with patch('remote_render.shutil.which', return_value='/usr/bin/ssh'), \
                 patch('remote_render.subprocess.run', return_value=fail):
                with self.assertRaises(remote_render.RemoteRenderError) as ctx:
                    remote_render.render_video(Path(td), 'slime_block', Path(td) / 'out', cfg=cfg)
        self.assertIn('no responde por SSH', str(ctx.exception))

    def test_render_intro_transfers_demo_and_cleans_up(self):
        cfg = remote_render.config({'WAC_RENDER_HOST': 'whatamicraft@192.168.0.202'})
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if cmd[0] == 'rsync' and cmd[-1].endswith('demo.mp4'):
                Path(cmd[-1]).write_bytes(b'fake-mp4')
            return types.SimpleNamespace(returncode=0, stdout='lenovo\n', stderr='')

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / 'intro_out'
            with patch('remote_render.shutil.which', return_value='/usr/bin/fake'), \
                 patch('remote_render.subprocess.run', side_effect=fake_run):
                demo_path = remote_render.render_intro(Path(td), 'base_pulse', out_dir, cfg=cfg)
            self.assertEqual(demo_path, out_dir / 'demo.mp4')
            self.assertTrue(demo_path.is_file())
            ssh_cmds = [c[-1] for c in calls if c[0] == 'ssh']
            self.assertTrue(any('intro_lab.demo' in s for s in ssh_cmds))
            self.assertTrue(any(s.startswith('rm -rf -- "$HOME"/render-jobs/intro-') for s in ssh_cmds))


if __name__ == '__main__':
    unittest.main()
