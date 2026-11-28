"""Exact-origin, read-only relay from a Unix socket to one host loopback port."""
from __future__ import annotations

import ipaddress
import os
import select
import socket
import socketserver
import threading
import time
from urllib.parse import urlsplit

MAX_HEADER = 64 * 1024
MAX_RESPONSE = 128 * 1024**2
MAX_RUN_RESPONSE = 512 * 1024**2
MAX_CONNECTIONS = 4


def _origin(value):
    parsed = urlsplit(value)
    if parsed.scheme != 'http' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Preview relay accepts one plain HTTP loopback origin')
    if parsed.path not in ('', '/') or parsed.query or parsed.fragment:
        raise ValueError('Preview relay needs an origin, not a URL path')
    host = parsed.hostname.rstrip('.').lower()
    if '%' in host:
        raise ValueError('IPv6 zone identifiers are not accepted for the preview')
    if host == 'localhost':
        address = '127.0.0.1'
    else:
        try:
            ip = ipaddress.ip_address(host)
        except ValueError as exc:
            raise ValueError('Preview host must be a loopback IP or localhost') from exc
        if not ip.is_loopback:
            raise ValueError('Preview host must be loopback')
        address = ip.compressed
    port = parsed.port if parsed.port is not None else 80
    if not 1 <= port <= 65535:
        raise ValueError('Invalid preview port')
    authority = parsed.netloc
    if '@' in authority:
        raise ValueError('Preview credentials are forbidden')
    return address, port, authority.casefold()


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            header = bytearray()
            deadline = time.monotonic() + 10
            while b'\r\n\r\n' not in header and len(header) <= MAX_HEADER:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._reject(408, 'Request headers timed out')
                    return
                self.request.settimeout(min(5, remaining))
                block = self.request.recv(min(4096, MAX_HEADER + 1 - len(header)))
                if not block:
                    return
                header.extend(block)
            split = header.find(b'\r\n\r\n')
            if split < 0 or header[split + 4:]:
                self._reject(400, 'Invalid request framing')
                return
            request, headers = self._parse(bytes(header[:split]))
            if request is None:
                self._reject(400, 'Malformed request')
                return
            method, target, version = request
            if method not in ('GET', 'HEAD'):
                self._reject(405, 'Method blocked')
                return
            if not target.startswith('/') or target.startswith('//') or version not in ('HTTP/1.0', 'HTTP/1.1'):
                self._reject(400, 'Origin-form request required')
                return
            if headers['host'].casefold() != self.server.authority:
                self._reject(403, 'Preview authority mismatch')
                return
            upstream = socket.socket(socket.AF_INET6 if ':' in self.server.address else socket.AF_INET, socket.SOCK_STREAM)
            try:
                self.server.register(upstream)
                upstream.settimeout(5)
                upstream.connect((self.server.address, self.server.port))
                lines = [f'{method} {target} {version}', f'Host: {self.server.authority}', 'Connection: close']
                lines.extend(f'{name}: {value}' for name, value in headers.items()
                             if name.lower() in self.server.allowed_headers)
                upstream.sendall(('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1'))
                self._copy_response(upstream)
            finally:
                self.server.unregister(upstream)
                upstream.close()
        except (OSError, TimeoutError, ValueError):
            return

    @staticmethod
    def _parse(raw):
        try:
            lines = raw.decode('latin-1').split('\r\n')
            parts = lines[0].split(' ')
            if len(parts) != 3 or any(ord(char) < 32 for char in lines[0]):
                return None, None
            headers = {}
            for line in lines[1:]:
                if not line or line[0] in ' \t' or ':' not in line:
                    return None, None
                name, value = line.split(':', 1)
                key = name.strip().lower()
                if not key or not key.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in name) or key in headers:
                    return None, None
                if any(ord(char) < 32 and char != '\t' for char in value):
                    return None, None
                headers[key] = value.strip()
            if 'host' not in headers or 'transfer-encoding' in headers or 'upgrade' in headers:
                return None, None
            if headers.get('content-length', '0') != '0':
                return None, None
            if any(key in headers for key in ('authorization', 'cookie', 'proxy-authorization', 'expect')):
                return None, None
            return (parts[0], parts[1], parts[2]), headers
        except (UnicodeError, IndexError):
            return None, None

    def _copy_response(self, upstream):
        total = 0
        deadline = time.monotonic() + 30
        upstream.settimeout(5)
        while time.monotonic() < deadline:
            ready, _, _ = select.select([upstream], [], [], 1)
            if not ready:
                continue
            data = upstream.recv(65536)
            if not data:
                return
            if total + len(data) > MAX_RESPONSE:
                raise ValueError('Preview response limit exceeded')
            self.server.charge(len(data))
            total += len(data)
            self.request.sendall(data)

    def _reject(self, status, reason):
        body = (reason + '\n').encode()
        try:
            self.request.sendall(
                f'HTTP/1.1 {status} {reason}\r\nConnection: close\r\nContent-Length: {len(body)}\r\n\r\n'.encode() + body
            )
        except OSError:
            pass


class PreviewRelay(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = False
    block_on_close = True
    request_queue_size = MAX_CONNECTIONS
    allowed_headers = frozenset({
        'accept', 'accept-encoding', 'accept-language', 'cache-control', 'if-modified-since',
        'if-none-match', 'pragma', 'range', 'user-agent',
    })

    def __init__(self, path, origin):
        address, port, authority = _origin(origin)
        self.address, self.port, self.authority = address, port, authority
        if os.path.lexists(path):
            raise FileExistsError(path)
        old = os.umask(0o177)
        try:
            super().__init__(path, _Handler)
        finally:
            os.umask(old)
        os.chmod(path, 0o600)
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._lock = threading.Lock()
        self._sockets = set()
        self._closing = False
        self._response_bytes = 0

    def register(self, stream):
        with self._lock:
            if self._closing:
                raise OSError('Preview relay is shutting down')
            self._sockets.add(stream)

    def unregister(self, stream):
        with self._lock:
            self._sockets.discard(stream)

    def charge(self, count):
        with self._lock:
            if self._closing or self._response_bytes + count > MAX_RUN_RESPONSE:
                raise ValueError('Preview run response budget exceeded')
            self._response_bytes += count

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            request.close()
            return
        try:
            self.register(request)
            super().process_request(request, client_address)
        except Exception:
            self.unregister(request)
            self._slots.release()
            request.close()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.unregister(request)
            self._slots.release()

    def server_close(self):
        with self._lock:
            self._closing = True
            sockets = tuple(self._sockets)
        for stream in sockets:
            try:
                stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            stream.close()
        super().server_close()
