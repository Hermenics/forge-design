"""Loopback-only TCP front end for the per-run Unix egress socket."""
from __future__ import annotations

import select
import socket
import socketserver
import threading
import time
from contextlib import contextmanager


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        peer = self.request
        upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            peer.settimeout(10)
            upstream.settimeout(10)
            upstream.connect(self.server.socket_path)
            start = last = time.monotonic()
            while time.monotonic() - start < 200 and time.monotonic() - last < 20:
                ready, _, _ = select.select([peer, upstream], [], [], 1)
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    (upstream if source is peer else peer).sendall(data)
                    last = time.monotonic()
        except (OSError, TimeoutError):
            return
        finally:
            upstream.close()


class _Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 32

    def __init__(self, socket_path):
        self.socket_path = socket_path
        self._slots = threading.BoundedSemaphore(24)
        super().__init__(('127.0.0.1', 0), _Handler)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


@contextmanager
def proxy_forwarder(socket_path):
    """Expose only the fixed Unix socket as an ephemeral 127.0.0.1 proxy."""
    server = _Server(socket_path)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
