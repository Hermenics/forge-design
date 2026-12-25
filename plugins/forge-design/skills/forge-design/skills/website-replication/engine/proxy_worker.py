"""Disposable sandbox egress proxy entry point."""
from __future__ import annotations

import argparse
import ipaddress
import os
import stat
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from egress import ProxyServer, source_scope


AUDIT_PATH = '/tmp/forge-proxy-audit.jsonl'
AUDIT_BYTES = 1024**2


def verify_storage():
    socket_path, max_bytes, max_inodes, memory_mib, cpus, pids = sys.argv[1:]
    cgroup = Path('/sys/fs/cgroup')
    cpu_quota, cpu_period = map(int, (cgroup / 'cpu.max').read_text().split())
    if (not 0 < cpu_quota <= int(cpus) * cpu_period
            or not 0 < int((cgroup / 'memory.max').read_text()) <= int(memory_mib) * 1024**2
            or not 0 < int((cgroup / 'pids.max').read_text()) <= int(pids)):
        raise RuntimeError('Unexpected proxy cgroup limits')
    directory = str(Path(socket_path).parent)
    mounts = {}
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        row, filesystem = line.split(' - ', 1)
        fields = row.split()
        mounts[fields[4]] = (filesystem.split()[0], set(fields[5].split(',')))
    for path, size, inodes in ((directory, int(max_bytes), int(max_inodes)), ('/tmp', 256 * 1024**2, 8192)):
        filesystem, options = mounts[path]
        info = os.statvfs(path)
        if (filesystem != 'tmpfs' or not {'rw', 'nosuid', 'nodev', 'noexec'} <= options
                or info.f_frsize * info.f_blocks != size or info.f_files != inodes):
            raise RuntimeError(f'Unexpected proxy filesystem or quota at {path}')
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        try:
            if stat.S_ISSOCK(os.lstat(socket_path).st_mode):
                return
        except FileNotFoundError:
            pass
        time.sleep(0.05)
    raise RuntimeError('Proxy socket did not become ready')


def export_audit():
    fd = os.open(AUDIT_PATH, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as audit:
        info = os.fstat(audit.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError('Unsafe proxy audit file')
        data = audit.read(AUDIT_BYTES + 1)
    if len(data) > AUDIT_BYTES:
        raise ValueError('Proxy audit file exceeds its export budget')
    sys.stdout.buffer.write(data)


def local_origin(value):
    parsed = urlsplit(value)
    if parsed.scheme != 'http' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Replica origin must be plain HTTP loopback')
    if parsed.path not in ('', '/') or parsed.query or parsed.fragment:
        raise ValueError('Replica origin must not include a path, query, or fragment')
    host = parsed.hostname.rstrip('.').lower()
    if '%' in host:
        raise ValueError('IPv6 zone identifiers are not accepted for the preview')
    if host != 'localhost':
        try:
            if not ipaddress.ip_address(host).is_loopback:
                raise ValueError('Replica origin must be loopback')
        except ValueError as exc:
            raise ValueError('Replica origin must be loopback') from exc
    port = parsed.port if parsed.port is not None else 80
    if not 1 <= port <= 65535:
        raise ValueError('Invalid replica preview port')
    return ('http', host, port)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--socket', required=True)
    parser.add_argument('--policy', choices=('source', 'replica'), required=True)
    parser.add_argument('--origin')
    parser.add_argument('--source-origin', action='append', default=[])
    parser.add_argument('--preview-socket')
    parser.add_argument('--broker-socket')
    args = parser.parse_args()
    replica = args.policy == 'replica'
    if replica and (not args.origin or not args.preview_socket):
        parser.error('replica policy requires an exact origin and preview relay socket')
    if not replica and (args.origin or args.preview_socket):
        parser.error('source policy cannot use a local preview relay')
    if replica and (args.source_origin or args.broker_socket):
        parser.error('replica policy cannot specify a source origin or broker')
    if not replica and (not args.source_origin or not args.broker_socket):
        parser.error('source policy requires reviewed origins and an independent broker socket')
    local = local_origin(args.origin) if replica else None
    try:
        allowed = source_scope(args.source_origin[0], args.source_origin[1:]) if not replica else None
    except ValueError as exc:
        parser.error(str(exc))
    fd = os.open(AUDIT_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    server = ProxyServer(local, replica, args.socket, args.preview_socket, AUDIT_PATH,
                         allowed_origins=allowed, broker_socket=args.broker_socket)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
