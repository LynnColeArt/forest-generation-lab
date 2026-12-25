"""One local stdio MCP session per job."""
import base64
import json
import os
import subprocess
from contextlib import contextmanager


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
        yield call


def preview(call, path, ops, yaw, frame):
    state = call('model_info', path=path)
    png = call('model_preview', path=path, expected_revision=state['revision'],
               operations=ops, view=dict(fit=True, yaw=yaw, pitch=17), frame=frame)
    return png, state['revision']
