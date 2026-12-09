"""Capture the normal EFI boot of a fresh offline writable child of the sealed disk."""
import json
import os
from pathlib import Path
import socket
import subprocess
import time

from PIL import Image

work = Path(os.environ['RUNNER_TEMP']) / 'core'
image = work / os.environ['CORE_IMAGE']
run = work / 'normal'
out = work / 'evidence'
child = work / 'boot-child.qcow2'
subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'qcow2', '-b', str(image), str(child)], check=True)
launcher = Path('source/components/foundation/run-delta-arm64-vm.sh').resolve()
with subprocess.Popen([launcher, child, run]) as guest:
    try:
        start = time.monotonic()
        for _ in range(120):
            if (run / 'qmp.sock').exists():
                break
            if guest.poll() is not None:
                raise RuntimeError(f'QEMU exited at startup with status {guest.returncode}')
            time.sleep(0.5)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(10)
            sock.connect(str(run / 'qmp.sock'))
            wire = sock.makefile('rwb', buffering=0)
            assert 'QMP' in json.loads(wire.readline())

            def command(name, args=None):
                wire.write((json.dumps({'execute': name, 'arguments': args or {}}) + '\n').encode())
                while True:
                    response = json.loads(wire.readline())
                    if 'error' in response:
                        raise RuntimeError(response)
                    if 'return' in response:
                        return response['return']

            command('qmp_capabilities')
            serial = run / 'serial.log'
            for _ in range(130):
                if 'login:' in serial.read_text(errors='replace'):
                    break
                if guest.poll() is not None:
                    raise RuntimeError(f'QEMU exited before boot with status {guest.returncode}')
                time.sleep(2)
            else:
                raise TimeoutError('No ordinary serial login prompt after normal EFI boot')
            login_seconds = time.monotonic() - start
            time.sleep(25)
            command('screendump', {'filename': str(work / 'normal.ppm')})
            with Image.open(work / 'normal.ppm') as frame:
                frame.save(out / 'normal-boot.png')
                frame_size = frame.size
            blocks = command('query-block')
            nic = command('human-monitor-command', {'command-line':'info network'})
            (out / 'normal-boot.json').write_text(json.dumps({
                'mode':'ordinary EFI, no kernel/initrd/seed, disposable child',
                'host':'GitHub Ubuntu x86_64, QEMU TCG, virtio-gpu software display',
                'serial_login_seconds': round(login_seconds, 2), 'frame_size': frame_size,
                'network_devices': nic, 'qemu_blocks': blocks,
                'argv': Path(f'/proc/{guest.pid}/cmdline').read_bytes().decode().rstrip('\0').split('\0'),
            }, indent=2)+'\n')
            args = Path(f'/proc/{guest.pid}/cmdline').read_bytes().decode().split('\0')
            assert args[args.index('-nic') + 1] == 'none' and '-kernel' not in args and '-initrd' not in args
            command('system_powerdown')
        try:
            guest.wait(timeout=45)
        except subprocess.TimeoutExpired:
            guest.terminate()
    finally:
        if guest.poll() is None:
            guest.terminate()
            guest.wait(timeout=30)
subprocess.run(['sha256sum', '--strict', '-c', image.name + '.sha256'], cwd=work, check=True)
