import json
import os
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from forest import Plot
from studio import session, preview


class ForestTests(unittest.TestCase):
    def test_repeatable(self):
        a = Plot(trees=2, grass=0).operations()
        b = Plot(trees=2, grass=20).operations()
        self.assertEqual(a, b[:len(a)])
        self.assertNotEqual(a, Plot(trees=2, grass=0, seed=1).operations())

    def test_topology(self):
        ops = Plot(trees=4, grass=40).operations()
        points = {}
        children = set()
        for op in ops:
            if op['op'] == 'add_point':
                ref = '@' + op['as']
                self.assertNotIn(ref, points)
                self.assertTrue(all(.04 <= x <= 6 for x in op['size']))
                points[ref] = op['position']
            elif op['op'] == 'connect':
                parent, child = op['endpoints']
                self.assertIn(parent, points)
                self.assertIn(child, points)
                self.assertNotIn(child, children)
                children.add(child)
        groups = [op for op in ops if op['op'] == 'create_group']
        self.assertEqual(len(groups), 44)
        self.assertEqual(len(points) - len(children), len(groups))
        self.assertCountEqual(points.keys(), [p for g in groups for p in g['points']])
        for group in groups:
            self.assertEqual(points[group['points'][0]], group['pivot'])
        for tuft in groups[4:]:
            for tree in groups[:4]:
                x, _, z = tuft['pivot']
                a, _, b = tree['pivot']
                self.assertGreaterEqual((x-a)**2 + (z-b)**2, .3598)

    def test_wind(self):
        ops = Plot(trees=0, grass=1, wind=1).operations()
        keys = [o for o in ops if o['op'] == 'set_group_key']
        self.assertEqual([o['frame'] for o in keys], list(range(1, 98, 12)))
        self.assertEqual(keys[0]['radians'], keys[-1]['radians'])
        self.assertGreater(len({o['radians'][2] for o in keys}), 3)

    @unittest.skipUnless(shutil.which(os.getenv('STICK_MAN', 'stick-man')), 'requires Stick Man')
    def test_mcp(self):
        with TemporaryDirectory() as d, session(d) as call:
            path = 'trial.stick.json'
            file = Path(d) / path
            call('model_new', path=path)
            original = file.read_bytes()
            ops = Plot(trees=2, grass=3, wind=.5).operations()
            png, revision = preview(call, path, ops, 28, 1)
            self.assertTrue(png.startswith(b'\x89PNG'))
            self.assertEqual(original, file.read_bytes())
            call('model_edit', path=path, operations=ops, expected_revision=revision)
            scene = json.loads(file.read_bytes())
            hierarchy = scene['animation']['hierarchy']
            self.assertEqual(len(hierarchy['groups']), 5)
            self.assertEqual(len(hierarchy['keys']), 45)
            self.assertTrue(all(k['value']['position'] == [0, 0, 0] for k in hierarchy['keys']))
            self.assertNotEqual(png, call('model_preview', path=path, frame=25,
                                          view=dict(fit=True, yaw=28, pitch=17)))
