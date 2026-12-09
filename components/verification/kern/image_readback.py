#!/usr/bin/env python3
"""Read a powered-off QA child's saved Objectives with qemu-img, debugfs and SQLite."""

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import uuid


ROOT_TYPE = uuid.UUID('b921b045-1df0-41c3-af44-4c6f280d3fae')
STATE = '/home/neinos/.local/share/neinos/kern'
UNIT = '/usr/lib/systemd/user/neinos-model.service'


def root_filesystem(raw):
    with raw.open('rb') as disk:
        disk.seek(512)
        header = disk.read(92)
        if header[:8] != b'EFI PART':
            raise ValueError('Expected GPT')
        table_lba, entries, entry_size = struct.unpack_from('<QII', header, 72)
        if not 0 < entries <= 4096 or not 128 <= entry_size <= 4096:
            raise ValueError('Invalid GPT entry bounds')
        disk.seek(table_lba * 512)
        for _ in range(entries):
            entry = disk.read(entry_size)
            if uuid.UUID(bytes_le=entry[:16]) == ROOT_TYPE:
                start = struct.unpack_from('<Q', entry, 32)[0]
                return f'{raw}?offset={start * 512}'
    raise ValueError('ARM64 root filesystem absent')


def read_file(filesystem, path, *, optional=False):
    result = subprocess.run(['debugfs', '-R', f'cat {path}', filesystem],
                            capture_output=True, check=True)
    errors = result.stderr.decode().splitlines()[1:]  # The first line is the version banner.
    if errors:
        if optional and len(errors) == 1 and 'File not found' in errors[0]:
            return None
        raise RuntimeError('\n'.join(errors))
    return result.stdout


def observe(disk, work):
    subprocess.run(['qemu-img', 'check', str(disk)], check=True, stdout=subprocess.DEVNULL)
    raw = work / 'disk.raw'
    subprocess.run(['qemu-img', 'convert', '-O', 'raw', str(disk), str(raw)], check=True)
    fs = root_filesystem(raw)
    report = {'service_unit_sha256': hashlib.sha256(read_file(fs, UNIT)).hexdigest()}
    selection = read_file(fs, '/home/neinos/.config/neinos-kern/model', optional=True)
    report['model_preference'] = selection.decode().strip() if selection is not None else None
    for phase in ('first', 'second'):
        profile = read_file(fs, f'/home/neinos/{phase}-qa', optional=True)
        if profile is not None:
            report[phase + '_observation'] = profile.decode().splitlines()
        sample = read_file(fs, f'/home/neinos/{phase}-provider', optional=True)
        if sample is not None:
            lines = [line.split() for line in sample.decode().splitlines() if line.strip()]
            report[phase + '_provider_observation'] = {
                'samples_with_server': len(lines), 'pids': sorted({line[0] for line in lines}),
                'max_sampled_rss_kib': max((int(line[-1]) for line in lines), default=None),
            }
    heartbeat = read_file(fs, '/home/neinos/second-heartbeat', optional=True)
    if heartbeat:
        times = [int(value) for value in heartbeat.split()]
        report['second_monitor'] = {'samples': len(times), 'first_unix_s': times[0], 'last_unix_s': times[-1]}
    display = read_file(fs, '/home/neinos/first-display', optional=True)
    if display is not None:
        report['display_after_confirmation'] = display.decode().splitlines()
    release = read_file(fs, '/usr/share/neinos-kern/release.json', optional=True)
    if release is not None:
        report['packaged_release'] = json.loads(release)
    for phase in ('baseline', 'failed-preview', 'revert', 'keep', 'cold', 'edited'):
        data = read_file(fs, f'/home/neinos/qa-{phase}.json', optional=True)
        if data is not None:
            report.setdefault('native_screen_probes', {})[phase] = json.loads(data)
    for name in ('qa-times', 'qa-dryrun', 'qa-compositor', 'qa-prompt.sha'):
        data = read_file(fs, '/home/neinos/' + name, optional=True)
        if data is not None:
            report.setdefault('guest_checks', {})[name] = data.decode().splitlines()
    log = read_file(fs, '/home/neinos/qa-searchlight.log', optional=True)
    if log is not None:
        events = []
        for line in log.decode().splitlines():
            if line.startswith('KERN compact '):
                event = line.removeprefix('KERN compact ')
                final = event.startswith('outcome ')
                events.append({'type': 'outcome' if final else 'progress',
                               'data': json.loads(event.removeprefix('outcome '))})
        report['compact_synthesis_events'] = events
    database = STATE + '/objectives.sqlite3'
    for suffix in ('-wal', '-journal'):
        if read_file(fs, database + suffix, optional=True):
            raise ValueError('Uncheckpointed guest database; cleanly shut down first')
    contents = read_file(fs, database, optional=True)
    report['objectives'] = []
    if contents is not None:
        local = work / 'objectives.sqlite3'
        local.write_bytes(contents)
        with sqlite3.connect(local.as_uri() + '?mode=ro&immutable=1', uri=True) as db:
            if db.execute('pragma integrity_check').fetchall() != [('ok',)]:
                raise ValueError('SQLite integrity check failed')
            for blob, checksum in db.execute('select record, sha256 from objective order by id'):
                if hashlib.sha256(blob).hexdigest() != checksum:
                    raise ValueError('Saved Objective digest mismatch')
                record = json.loads(blob)
                report['objectives'].append(record)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disk', type=Path, help='Powered-off QCOW2 child with its backing file accessible')
    parser.add_argument('--work', type=Path, required=True, help='Existing directory for the sparse temporary raw disk')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as directory:
        print(json.dumps(observe(args.disk.resolve(strict=True), Path(directory)), indent=2))


if __name__ == '__main__':
    main()
