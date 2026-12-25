"""Transfer bounded evidence through a one-run Unix socket to the supervisor."""
from __future__ import annotations

import hashlib
import json
import os
import socket
import stat
import struct
import sys
from pathlib import Path

ROOT = Path('/run/forge-evidence/capture')
MAX_FILES = 20000
MAX_BYTES = 768 * 1024**2
MAGIC = b'FORGE-EVIDENCE/1\n'

try:
    index = sys.argv.index('--sink')
    sink_path = sys.argv[index + 1]
    del sys.argv[index:index + 2]
except (ValueError, IndexError):
    raise SystemExit('Evidence sink socket is required')

sys.argv[0] = '/opt/forge/engine/forge.py'
from forge import main

status = main()
if status:
    raise SystemExit(status)

files = []
total = 0
for path in sorted(ROOT.rglob('*')):
    info = path.lstat()
    if stat.S_ISDIR(info.st_mode):
        continue
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_mode & (stat.S_ISUID | stat.S_ISGID)):
        raise SystemExit('Unsafe evidence file type')
    files.append(path)
    total += info.st_size
    if len(files) > MAX_FILES or total > MAX_BYTES:
        raise SystemExit('Evidence exceeded the sandbox transfer limits')
if not (ROOT / 'manifest.json').is_file():
    raise SystemExit('Capture did not produce a manifest')

try:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(30)
        connection.connect(sink_path)
        connection.sendall(MAGIC)
        sent = 0
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            before = path.lstat()
            digest = hashlib.sha256()
            with path.open('rb') as source:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    digest.update(block)
            metadata = json.dumps({'path': relative, 'size': before.st_size,
                                   'sha256': digest.hexdigest()}, separators=(',', ':')).encode()
            connection.sendall(struct.pack('!I', len(metadata)) + metadata)
            current = hashlib.sha256()
            with path.open('rb') as source:
                while block := source.read(1024 * 1024):
                    connection.sendall(block)
                    current.update(block)
                    sent += len(block)
            after = path.lstat()
            if (after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns
                    or current.hexdigest() != digest.hexdigest() or sent > MAX_BYTES):
                raise ValueError('Evidence changed during transfer')
        connection.sendall(struct.pack('!I', 0))
        if connection.recv(1) != b'\x00':
            raise ValueError('Supervisor rejected the evidence stream')
except (OSError, ValueError, struct.error) as exc:
    print(f'Forge evidence transfer: {type(exc).__name__}: {exc}', file=sys.stderr)
    raise SystemExit(2)
