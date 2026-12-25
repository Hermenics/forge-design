"""Per-run TCP egress gate for a networkless source proxy."""
from __future__ import annotations

import argparse
import os
import select
import signal
import socket
import socketserver
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from egress import (BROKER_ALLOWED, BROKER_DENIED, DEFAULT_PORTS, MAX_CONNECTION_BYTES, MAX_RUN_BYTES,
                    MAX_SOURCE_ORIGINS, connect_numeric, endpoints, source_origin)

MAX_REQUEST = 272


class SourcePolicy:
    def __init__(self, origins):
        if not 1 <= len(origins) <= MAX_SOURCE_ORIGINS:
            raise ValueError('Source broker requires a bounded set of approved origins')
        self.targets = {}
        for value in origins:
            origin = source_origin(value, origin_only=True)
            parsed = urlsplit(origin)
            self.targets[origin.encode('ascii') + b'\n'] = parsed.hostname, DEFAULT_PORTS[parsed.scheme]
        self.remaining = MAX_RUN_BYTES
        self.lock = threading.Lock()

    def connect(self, request):
        target = self.targets.get(request)
        if target is None:
            raise ValueError('Unapproved source origin')
        with self.lock:
            if self.remaining <= 0:
                raise ValueError('Source broker byte budget exhausted')
        host, port = target
        return connect_numeric(endpoints(host, port), port)

    def charge(self, size):
        with self.lock:
            if size > self.remaining:
                self.remaining = 0
                raise ValueError('Source broker byte budget exhausted')
            self.remaining -= size


def relay(peer, upstream, policy):
    start = last = time.monotonic()
    remaining = MAX_CONNECTION_BYTES
    while time.monotonic() - start < 180 and time.monotonic() - last < 20:
        ready, _, _ = select.select([peer, upstream], [], [], 1)
        for source in ready:
            data = source.recv(65536)
            if not data:
                return
            remaining -= len(data)
            if remaining < 0:
                raise ValueError('Source broker connection byte budget exhausted')
            policy.charge(len(data))
            destination = upstream if source is peer else peer
            destination.sendall(data)
            last = time.monotonic()


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        try:
            request = self.rfile.readline(MAX_REQUEST)
            upstream = self.server.policy.connect(request)
        except (OSError, ValueError):
            try:
                self.connection.sendall(BROKER_DENIED)
            except OSError:
                pass
            return
        with upstream:
            try:
                self.connection.sendall(BROKER_ALLOWED)
                relay(self.connection, upstream, self.server.policy)
            except (OSError, ValueError):
                pass


class _Broker(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 24

    def __init__(self, socket_path, policy):
        self.policy = policy
        self.slots = threading.BoundedSemaphore(24)
        super().__init__(str(socket_path), _Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket', required=True, type=Path)
    parser.add_argument('--origin', required=True, action='append')
    parser.add_argument('--deadline', required=True, type=int)
    args = parser.parse_args()
    if not 1 <= args.deadline <= 7500:
        parser.error('Invalid source broker deadline')
    if args.socket.parent.stat().st_mode & 0o077:
        parser.error('Source broker needs a private socket directory')
    os.umask(0o177)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL, args.deadline)
    with _Broker(args.socket, SourcePolicy(args.origin)) as broker:
        broker.serve_forever(poll_interval=0.2)


if __name__ == '__main__':
    main()
