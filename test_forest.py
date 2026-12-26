import json
from itertools import combinations
from math import hypot, sqrt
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
        plot = Plot(trees=2, grass=2, detail=1, wind=.5, spacing=3.5, relief=1)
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
            hierarchy = model['animation']['hierarchy']
            groups = hierarchy['groups']
            self.assertEqual(len(groups) + scene.points, scene.joints)
            ground = next(g for g in groups if g['name'] == 'Terrain')
            members = [m for m in hierarchy['members'] if m['link'].get('parent') == ground['id']]
            self.assertEqual(len(members), len(scene.operations[-1]['points']))
            animated = {k['group'] for k in hierarchy['keys']}
            self.assertEqual({g['name'] for g in groups if g['id'] in animated},
                             {'Pine 1', 'Oak 2', 'Grass 3', 'Grass 4'})
            self.assertEqual(png, call('model_preview', path=path, frame=25,
                                       view=dict(fit=True, yaw=28, pitch=17)))
            with self.assertRaisesRegex(ValueError, '4,096'):
                preview(call, path, [], 28, 1, added_joints=4096)

    def test_spacing(self):
        for seed in (0, 42, 1933):
            def roots(n):
                ops = Plot(seed=seed, trees=n, spacing=4.5, grass=0).operations()
                return [op['pivot'] for op in ops if op['op'] == 'create_group']

            trees = roots(16)
            self.assertEqual(trees[:7], roots(7))
            for (x, _, z), (u, _, v) in combinations(trees, 2):
                self.assertGreaterEqual(hypot(x-u, z-v), 4.5)

    def test_terrain_budget(self):
        plot = Plot(detail=1, wind=.5, spacing=3.5, relief=1)
        scene = Planting(plot.operations())
        self.assertEqual(scene.joints, scene.points + scene.groups + len(list(scene.chunks())))
        self.assertLessEqual(scene.joints, 4096)
        with self.assertRaisesRegex(ValueError, '4,096'):
            Planting(Plot(detail=1, wind=.5, spacing=3.5, relief=1, grass=65).operations())

    def test_ground_contact(self):
        ops = Plot(trees=4, grass=12, spacing=3.5, relief=1, detail=1, wind=.5).operations()
        points = {'@'+op['as']: op for op in ops if op['op'] == 'add_point'}
        groups = [op for op in ops if op['op'] == 'create_group']
        terrain = groups.pop()
        self.assertEqual(terrain['name'], 'Terrain')
        self.assertFalse(any(op.get('group') == '@'+terrain['as'] for op in ops))
        self.assertEqual(len(groups), 16)
        contacts = [g['pivot'] for g in groups]
        for tree in groups[:4]:
            contacts.extend(points[p]['position'] for p in tree['points'][2:13:2])
        for x, y, z in contacts:
            heights = []
            for ref in terrain['points']:
                patch = points[ref]
                u, v, w = patch['position']
                diameter, thickness, _ = patch['size']
                q = (2*hypot(x-u, z-w)/diameter)**2
                if q < 1:
                    heights.append(v + thickness/2*sqrt(1-q))
            self.assertAlmostEqual(y, max(heights), delta=.001)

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

    @unittest.skipUnless(shutil.which(os.getenv('STICK_MAN', 'stick-man')), 'requires Stick Man')
    def test_continuous_terrain(self):
        with TemporaryDirectory() as folder, session(folder) as call:
            if not call.supports_surfaces():
                self.skipTest('Stick Man has no surface support')
            for trees in (0, 2):
                plot = Plot(trees=trees, grass=8, spacing=3.5, relief=1.5, wind=.5,
                            detail=1, continuous=True)
                scene = Planting(plot.operations())
                self.assertEqual([op for chunk in scene.chunks() for op in chunk], scene.operations)
                path = f'terrain{trees}.stick'
                with scene.batch(call, folder) as operations:
                    built = call('model_new', path=path, operations=operations)
                model = built['model']
                patch, = model['surfaces']
                anchors = model['animation']['hierarchy']['groups']
                self.assertEqual(len(anchors)+len(model['points']), scene.joints)
                self.assertEqual(sum('attachment' in g for g in anchors), trees + plot.grass)
                net = [[x, y + .35, z] for x, y, z in patch['controls']]
                edited = call('model_edit', path=path, expected_revision=built['revision'],
                              operations=[dict(op='surface_update', point=patch['point'],
                                               controls=net, steps=24)])
                groups = edited['model']['animation']['hierarchy']['groups']
                for before, after in zip(anchors, groups, strict=True):
                    if 'attachment' in before:
                        self.assertAlmostEqual(after['pivot'][1]-before['pivot'][1], .35, places=5)
                    else:
                        self.assertEqual(before['pivot'], after['pivot'])

    @unittest.skipUnless(shutil.which(os.getenv('STICK_MAN', 'stick-man')), 'requires Stick Man')
    def test_wave_and_grass_alignment(self):
        with TemporaryDirectory() as folder, session(folder) as call:
            if not call.surface_motion:
                self.skipTest('Stick Man has no surface key support')
            scene = Planting(Plot(trees=2, grass=8, detail=1, spacing=3.5, relief=1,
                                  continuous=True, wave=1.2, align_grass=True).operations())
            path = 'wave.stick'
            with scene.batch(call, folder) as ops:
                built = call('model_new', path=path, operations=ops)
            model = built['model']
            self.assertEqual(model['version'], 9)
            patch, = model['surfaces']
            keys = patch['keys']
            self.assertEqual([k['frame'] for k in keys], list(range(1, 98, 8)))
            self.assertEqual(keys[0]['controls'], keys[-1]['controls'])
            groups = model['animation']['hierarchy']['groups']
            attached = [g['attachment'] for g in groups if 'attachment' in g]
            self.assertEqual(len(attached), 10)
            self.assertEqual(sum(bool(a.get('align_normal')) for a in attached), 8)

            def height(frame):
                return call('surface_sample', path=path, point=patch['point'], frame=frame,
                            uv=[.5, .5])['sample']['position'][1]

            self.assertAlmostEqual(height(5), (height(1) + height(9))/2, places=5)
            self.assertAlmostEqual(height(1), height(97))
            self.assertGreater(abs(height(25) - height(73)), 1)
            a, b, c = [call('model_preview', path=path, frame=f, view=dict(fit=True))
                       for f in (1, 25, 97)]
            self.assertNotEqual(a, b)
            self.assertEqual(a, c)
            removed = call('model_edit', path=path, expected_revision=built['revision'],
                           operations=[dict(op='surface_unkey', point=patch['point'], frame=9)])
            self.assertEqual(len(removed['model']['surfaces'][0]['keys']), 12)
