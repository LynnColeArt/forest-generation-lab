"""One local stdio MCP session per job."""
import base64
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def session(workspace):
    command = [os.getenv('STICK_MAN', 'stick-man'), '--mcp', '--workspace', str(workspace)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        serial = 0

        def request(method, params, notify=False):
            nonlocal serial
            msg = dict(jsonrpc='2.0', method=method, params=params)
            if not notify:
                serial += 1
                msg['id'] = serial
            print(json.dumps(msg, separators=(',', ':')), file=proc.stdin, flush=True)
            if notify:
                return
            for line in proc.stdout:
                response = json.loads(line)
                if response.get('id') != serial:
                    continue
                if 'error' in response:
                    raise RuntimeError(response['error']['message'])
                return response['result']
            raise RuntimeError('Stick Man disconnected')

        def call(name, **arguments):
            result = request('tools/call', dict(name=name, arguments=arguments))
            if result.get('isError'):
                raise RuntimeError(result['content'][0]['text'])
            if name == 'model_preview':
                image = next(c for c in result['content'] if c['type'] == 'image')
                return base64.b64decode(image['data'])
            return result['structuredContent']

        request('initialize', dict(protocolVersion='2025-11-25', capabilities={},
                                   clientInfo=dict(name='Forest Generation Lab', version='0.1')))
        request('notifications/initialized', {}, True)
        catalog = {t['name']: t['inputSchema'] for t in request('tools/list', {})['tools']}
        call.supports_surfaces = lambda: 'surface_sample' in catalog
        call.surface_motion = 'frame' in catalog.get('surface_sample', {}).get('properties', {})
        yield call


def preview(call, path, ops, yaw, frame, *, added_joints=0):
    state = call('model_info', path=path)
    model = state['model']
    # Conservative for imported stages containing ungrouped points.
    occupied = len(model['points']) + len(model.get('animation', {}).get('hierarchy', {}).get('groups', []))
    if occupied + added_joints > 4096:
        raise ValueError(f'Estimated {occupied + added_joints:,} joints exceed the 4,096 limit. '
                         'Reduce spacing, disable terrain or use fewer plants.')
    png = call('model_preview', path=path, expected_revision=state['revision'],
               operations=ops, view=dict(fit=True, yaw=yaw, pitch=17), frame=frame)
    return png, state['revision']


class Planting:
    """Keep native project bytes from preview for the subsequent guarded edit."""

    def __init__(self, operations):
        boundary = next((i for i, op in enumerate(operations) if op['op'] == 'surface_create'),
                        len(operations))
        self.operations = operations[:boundary]
        self.terrain = operations[boundary:]
        self.points = sum(op['op'] in ('add_point', 'surface_create') for op in operations)
        self.groups = sum(op['op'] == 'create_group' for op in operations)
        # Stick Man adds a joint per group, including import wrappers.
        wrappers = sum(1 for _ in self.chunks()) if len(self.operations) >= 800 else 0
        self.joints = self.points + self.groups + wrappers
        if self.joints > 4096:
            raise ValueError(f'{self.joints:,} joints exceed the 4,096 limit. '
                             'Reduce spacing, disable terrain or use fewer plants.')
        self._projects = {}

    def chunks(self):
        # The geometry stream always emits a group followed by optional keys.
        start = 0
        for index, op in enumerate(self.operations):
            if (index - start >= 550 and op['op'] == 'add_point' and
                    self.operations[index - 1]['op'] in ('create_group', 'set_group_key')):
                yield self.operations[start:index]
                start = index
        yield self.operations[start:]

    @contextmanager
    def batch(self, call, workspace):
        if len(self.operations) < 800:
            yield self.operations + self.terrain
            return
        imports = []
        children = {}
        with TemporaryDirectory(dir=workspace) as folder:
            for i, chunk in enumerate(self.chunks()):
                path = Path(folder) / f'plants{i}.stick'
                source = str(path.relative_to(workspace))
                if i in self._projects:
                    path.write_bytes(self._projects[i])
                else:
                    call('model_new', path=source, operations=chunk)
                    self._projects[i] = path.read_bytes()
                alias = f'block{i}'
                for op in chunk:
                    if op['op'] == 'create_group':
                        children['@'+op['as']] = ('@'+alias, op['name'])
                imports.append({'op': 'import_project', 'source': source, 'as': alias,
                                'mode': 'mesh_and_timeline', 'name': f'Planting {i+1}'})
            # Import IDs are chosen by Stick Man. Resolve each plant relative
            # to its own wrapper even when the live scene has duplicate names.
            for op in self.terrain:
                if op['op'] == 'surface_attach':
                    wrapper, name = children[op['group']]
                    op = dict(op, group=wrapper, child=name)
                imports.append(op)
            yield imports


def export_glb(source, output):
    """Export a saved project in the current workspace through Stick Man."""
    with session(Path.cwd()) as call:
        call('model_export', path=source, output=output)
