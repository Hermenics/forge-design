import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
from preview_relay import MAX_RUN_RESPONSE, PreviewRelay


class PreviewRelayTests(unittest.TestCase):
    def test_exact_authority_and_read_only_methods(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'preview-ok'
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        upstream = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        upstream_thread.start()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'relay.sock'
            origin = f'http://127.0.0.1:{upstream.server_port}'
            relay = PreviewRelay(str(path), origin)
            worker = threading.Thread(target=relay.serve_forever, daemon=True)
            worker.start()
            try:
                def request(raw):
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.settimeout(3)
                        client.connect(str(path))
                        client.sendall(raw)
                        response = bytearray()
                        while True:
                            block = client.recv(4096)
                            if not block:
                                return bytes(response)
                            response.extend(block)

                good = request(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{upstream.server_port}\r\nConnection: close\r\n\r\n'.encode())
                self.assertIn(b'200', good)
                self.assertTrue(good.endswith(b'preview-ok'))
                wrong_host = request(b'GET / HTTP/1.1\r\nHost: 127.0.0.1:1\r\n\r\n')
                self.assertIn(b'403', wrong_host)
                wrong_method = request(f'POST / HTTP/1.1\r\nHost: 127.0.0.1:{upstream.server_port}\r\nContent-Length: 0\r\n\r\n'.encode())
                self.assertIn(b'405', wrong_method)
                body = request(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{upstream.server_port}\r\nContent-Length: 1\r\n\r\nx'.encode())
                self.assertIn(b'400', body)
            finally:
                relay.shutdown()
                relay.server_close()
                worker.join(timeout=2)
        upstream.shutdown()
        upstream.server_close()
        upstream_thread.join(timeout=2)

    def test_origin_rejects_non_loopback_and_https(self):
        for origin in ('http://192.168.1.2:4173', 'https://127.0.0.1:4173',
                       'http://127.0.0.1:4173/path', 'http://user@127.0.0.1:4173',
                       'http://127.0.0.1:0', 'http://[::1%25lo]:4173'):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                PreviewRelay('/tmp/unused-forge-preview.sock', origin)

    def test_preview_run_byte_budget_is_global_and_bounded(self):
        with tempfile.TemporaryDirectory() as folder:
            relay = PreviewRelay(str(Path(folder) / 'relay.sock'), 'http://127.0.0.1:4173')
            try:
                relay.charge(MAX_RUN_RESPONSE)
                with self.assertRaisesRegex(ValueError, 'budget exceeded'):
                    relay.charge(1)
            finally:
                relay.server_close()

    def test_shutdown_closes_active_preview_sockets(self):
        waiting = threading.Event()
        release = threading.Event()

        class SlowHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                waiting.set()
                release.wait(5)
                try:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'done')
                except OSError:
                    pass

            def log_message(self, *_args):
                pass

        upstream = ThreadingHTTPServer(('127.0.0.1', 0), SlowHandler)
        upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        upstream_thread.start()
        with tempfile.TemporaryDirectory() as folder:
            relay = PreviewRelay(str(Path(folder) / 'relay.sock'), f'http://127.0.0.1:{upstream.server_port}')
            worker = threading.Thread(target=relay.serve_forever, daemon=True)
            worker.start()
            def request():
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.settimeout(5)
                        client.connect(str(Path(folder) / 'relay.sock'))
                        client.sendall(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{upstream.server_port}\r\n\r\n'.encode())
                        client.recv(1024)
                except OSError:
                    pass
            client_thread = threading.Thread(target=request)
            client_thread.start()
            try:
                self.assertTrue(waiting.wait(2))
                started = time.monotonic()
                relay.shutdown()
                relay.server_close()
                client_thread.join(2)
                self.assertFalse(client_thread.is_alive())
                self.assertLess(time.monotonic() - started, 2)
            finally:
                release.set()
                if worker.is_alive():
                    relay.shutdown()
                relay.server_close()
                worker.join(timeout=2)
                client_thread.join(timeout=2)
                upstream.shutdown()
                upstream.server_close()
                upstream_thread.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
