import json
import os
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from forest import Plot
from studio import Planting, preview, session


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

    def test_detail_keeps_positions_and_respects_budget(self):
        pivots = []
        counts = []
        for level in range(4):
            scene = Planting(Plot(trees=2, grass=40, detail=level).operations())
            pivots.append([o['pivot'] for o in scene.operations if o['op'] == 'create_group'])
            counts.append(scene.points)
            self.assertFalse(any(o['op'].endswith('_key') for o in scene.operations))
        for roots in pivots:
            self.assertEqual(roots, pivots[0])
        self.assertEqual(counts, sorted(set(counts)))
        with self.assertRaisesRegex(ValueError, '4,096'):
            Plot(detail=2).operations()

    def test_bends(self):
        scene = Planting(Plot(trees=2, grass=0, detail=1, wind=1).operations())
        for chunk in scene.chunks():
            edges = {tuple(o['endpoints']) for o in chunk if o['op'] == 'connect'}
            tracks = {}
            for op in chunk:
                if op['op'] == 'set_bend_key':
                    edge = tuple(op['edge'])
                    self.assertIn(edge, edges)
                    tracks.setdefault(edge, []).append(op)
            self.assertGreater(len(tracks), 1)
            for keys in tracks.values():
                self.assertEqual(keys[0]['radians'], keys[-1]['radians'])
                self.assertEqual([k['frame'] for k in keys], list(range(1, 98, 12)))

    @unittest.skipUnless(shutil.which(os.getenv('STICK_MAN', 'stick-man')), 'requires Stick Man')
    def test_prepared_projects(self):
        plot = Plot(trees=2, grass=2, detail=1, wind=.5)
        scene = Planting(plot.operations())
        with TemporaryDirectory() as folder, session(folder) as call:
            path = 'trees.stick.json'
            call('model_new', path=path)
            with scene.batch(call, folder) as batch:
                png, revision = preview(call, path, batch, 28, 25)
            self.assertEqual(list(Path(folder).iterdir()), [Path(folder) / path])
            with scene.batch(call, folder) as batch:
                call('model_edit', path=path, operations=batch, expected_revision=revision)
            model = json.loads((Path(folder) / path).read_bytes())
            self.assertEqual(len(model['points']), scene.points)
            self.assertEqual(len(model['animation']['tracks']), 21)
            self.assertEqual(png, call('model_preview', path=path, frame=25,
                                       view=dict(fit=True, yaw=28, pitch=17)))
            with self.assertRaisesRegex(ValueError, '4,096'):
                preview(call, path, [], 28, 1, added_points=4096)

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
