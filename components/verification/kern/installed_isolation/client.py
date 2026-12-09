"""Observe an unchanged installed KERN child with a benign 7 × 8 worksheet."""
import errno
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

sys.path.insert(0, '/usr/share/neinos-kern')
import sandbox

program = {'version': 1, 'title': 'Floor area', 'fields': [
    {'id': 'w', 'label': 'Width', 'kind': 'number', 'default': 7},
    {'id': 'h', 'label': 'Height', 'kind': 'number', 'default': 8}],
    'outputs': [{'id': 'area', 'label': 'Area', 'op': 'multiply', 'args': ['w', 'h']}]}
control = Path('/tmp/observation')
exchange = sandbox._exchange
observation = {'uid': os.getuid(), 'gid': os.getgid(), 'image_python': sys.version,
               'limits': {'request_bytes': sandbox.REQUEST_BYTES, 'response_bytes': sandbox.RESPONSE_BYTES,
                          'wall_seconds': sandbox.WALL_SECONDS}, 'worker_pids': []}

def no_children():
    try:
        os.waitpid(-1, os.WNOHANG)
    except ChildProcessError as exc:
        assert exc.errno == errno.ECHILD
        return 'ECHILD'
    raise AssertionError('The calculator still had a child')

def paused_for_readback(process, message, deadline):
    # Only the trusted parent briefly withholds the request. The installed Popen,
    # worker, policy, protocol and original deadline all remain in use.
    observation['worker_pids'].append(process.pid)
    temporary = control / 'pid.tmp'
    temporary.write_text(json.dumps({'client': os.getpid(), 'worker': process.pid}))
    temporary.rename(control / 'pid.json')
    while not (control / 'observed').exists():
        if time.monotonic() >= deadline: raise AssertionError('Host observation exceeded normal deadline')
        time.sleep(0.005)
    return exchange(process, message, deadline)

with patch.object(sandbox, '_exchange', paused_for_readback):
    observation['observed_calculation'] = sandbox.run(program, {})
assert observation['observed_calculation'] == {'area': 56}
observation['reaped_after_observation'] = no_children()
observation['ordinary_calculation'] = sandbox.run(program, {'w': 9, 'h': 8})
assert observation['ordinary_calculation'] == {'area': 72}
observation['reaped_after_ordinary'] = no_children()
try:
    sandbox.run(program, {'w':'invalid numeric field'})
except ValueError as exc:
    observation['validation_error'] = str(exc)
else:
    raise AssertionError('Invalid numeric field was accepted')
observation['reaped_after_rejection'] = no_children()

def hold_until_deadline(process, message, deadline):
    # No busy loop or excessive workload. Delay this single test parent's write
    # until the unchanged eight-second wall limit expires.
    observation['worker_pids'].append(process.pid)
    time.sleep(max(0, deadline - time.monotonic()) + 0.02)
    return exchange(process, message, deadline)

start = time.monotonic()
with patch.object(sandbox, '_exchange', hold_until_deadline):
    try:
        sandbox.run(program, {})
    except ValueError as exc:
        assert 'timed out' in str(exc)
        observation['timeout_error'] = str(exc)
    else:
        raise AssertionError('Expired job unexpectedly returned')
observation['timeout_elapsed_seconds'] = round(time.monotonic()-start, 3)
observation['reaped_after_production_deadline'] = no_children()
observation['ordinary_recovery'] = sandbox.run(program, {'w': 11, 'h': 9})
assert observation['ordinary_recovery'] == {'area':99}
observation['reaped_after_recovery'] = no_children()
print(json.dumps(observation, indent=2), flush=True)
