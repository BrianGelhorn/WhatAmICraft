"""CI runs scripts/test_*.py; no render stack or provider credentials required."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'whatamicraft' / 'studio'))
import architecture as audit


class ArchitectureRegression(unittest.TestCase):
    def test_no_new_findings(self):
        report = audit.scan()
        self.assertEqual([], [i['key'] for i in report['issues'] if i['new']],
                         'Revisá la evidencia. No regeneres la referencia para silenciar el fallo.')

    def sample(self, sources):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, source in sources.items():
                (root / (name+'.py')).write_text(source)
            return audit.scan(root, baseline=None)

    def test_path_and_line_without_importing_code(self):
        result = self.sample({'composer': 'raise RuntimeError()\nfrom . import director',
                              'director': 'import art as graphics', 'art': 'import cairo'})
        self.assertIn('pistas:composer>director>art', {x['key'] for x in result['issues']})
        self.assertEqual(result['nodes']['composer']['edges'][0]['line'], 2)
        self.assertEqual(result['nodes']['composer']['cairo'], ['composer', 'director', 'art', 'cairo'])
        self.assertEqual(result['nodes']['art']['affected'], ['composer', 'director'])

    def test_roles_and_web_boundary(self):
        result = self.sample({'art':'from elevenlabs.client import Client', 'render':'import engine.composer',
                              'studio':'import server', 'difficulty':'import studio'})
        keys = {i['key'] for i in result['issues']}
        self.assertTrue({'voz:art>elevenlabs', 'ensamble:render>composer', 'estudio:difficulty>studio>server'} <= keys)
        self.assertNotIn('estudio:difficulty>studio', keys)

    def test_delayed_cycle_and_tests_are_not_runtime(self):
        result = self.sample({'art':'def f():\n import surfaces', 'surfaces':'import art', 'test_art':'import art'})
        self.assertEqual({i['key'] for i in result['issues']}, {'cycle:art>surfaces', 'cycle:surfaces>art'})
        self.assertTrue(result['nodes']['art']['edges'][0]['nested'])
        self.assertEqual(result['nodes']['art']['tests'], ['test_art'])
        self.assertNotIn('test_art', result['nodes'])

    def test_nested_stage_import_preserves_dependency_and_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for stage, filename, code in (
                ('planning', 'composer.py', 'from whatamicraft.engine.visual.art import draw'),
                ('visual', 'art.py', 'import cairo'),
            ):
                target = root / stage / filename
                target.parent.mkdir()
                target.write_text(code)
            result = audit.scan(root, baseline=None)
        self.assertEqual(result['nodes']['art']['path'], 'visual/art.py')
        self.assertEqual(result['nodes']['composer']['cairo'], ['composer', 'art', 'cairo'])
        self.assertIn('pistas:composer>art', {x['key'] for x in result['issues']})

    def test_unknown_syntax_dynamic_and_new_files_are_not_green(self):
        r = self.sample({'composer': 'import (', 'difficulty': '__import__("art")', 'new_module': ''})
        self.assertEqual({i['key'] for i in r['issues']}, {'scope:composer', 'dynamic:difficulty', 'scope:new_module'})


if __name__ == '__main__':
    unittest.main()
