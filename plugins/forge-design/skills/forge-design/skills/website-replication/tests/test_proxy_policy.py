import http.server
import socket
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
from egress import MAX_RUN_BYTES, Handler, ProxyServer, connect_authority, endpoints, egress, source_origin, source_scope
from proxy_worker import local_origin


class ProxyPolicyTests(unittest.TestCase):
    def test_source_scope_is_exact_and_canonical(self):
        self.assertEqual(
            source_scope('https://Docs.Example:443/start?locale=en',
                         ['https://docs.example/', 'https://cdn.example', 'http://docs.example']),
            ('https://docs.example', 'https://cdn.example', 'http://docs.example'),
        )
        self.assertEqual(source_origin('https://[2606:4700:4700:0:0:0:0:1111]/'),
                         'https://[2606:4700:4700::1111]')
        for additional in ('https://*.example', 'https://docs.example:444', 'https://docs.example/path',
                           'https://docs.example?', 'https://user@docs.example', 'https://127.0.0.1',
                           'https://docs.example.', 'http://127.1', 'https://docs.example:'):
            with self.subTest(additional=additional), self.assertRaises(ValueError):
                source_scope('https://docs.example', [additional])

    def test_source_socket_requires_scope_before_opening(self):
        with patch('egress.socket.socket') as create:
            with self.assertRaisesRegex(ValueError, 'explicit origin scope'):
                ProxyServer(None, False, '/unused/forge-proxy.sock')
        create.assert_not_called()

    def test_source_scope_rejects_unlisted_http_and_connect_before_resolution(self):
        allowed = source_scope('https://docs.example/', ['http://cdn.example'])
        requests = {
            'CONNECT docs.example:443': ('docs.example:443', True),
            'CONNECT files.docs.example:443': ('files.docs.example:443', False),
            'CONNECT cdn.example:443': ('cdn.example:443', False),
            'GET http://docs.example/help': ('docs.example', False),
            'GET http://cdn.example/manual.css': ('cdn.example', True),
            'GET http://other.example/manual.css': ('other.example', False),
        }
        with patch.object(Handler, 'connect_upstream', side_effect=OSError('isolated fixture')) as connect, \
                egress(allowed_origins=allowed) as proxy:
            for target, (host, in_scope) in requests.items():
                with self.subTest(target=target):
                    connect.reset_mock()
                    with socket.create_connection(('127.0.0.1', proxy.server_port), timeout=2) as client:
                        client.sendall(f'{target} HTTP/1.1\r\nHost: {host}\r\n\r\n'.encode())
                        self.assertIn(b'403', client.recv(1024).splitlines()[0])
                    self.assertEqual(connect.called, in_scope)
                    self.assertEqual('reviewed source origin scope' in proxy.failures[-1], not in_scope)

    def test_rejects_ipv4_mapped_private_dns_answers(self):
        def mapped(*args, **kwargs):
            return [(10, 1, 6, '', ('::ffff:127.0.0.1', 443, 0, 0))]

        with self.assertRaisesRegex(ValueError, 'Nonpublic'):
            endpoints('mapped.example', 443, resolver=mapped)

    def test_rejects_mixed_public_and_private_dns_answers(self):
        def mixed(*args, **kwargs):
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', 443)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('10.0.0.7', 443)),
            ]

        with self.assertRaisesRegex(ValueError, 'Nonpublic'):
            endpoints('mixed.example', 443, resolver=mixed)

    def test_rejects_scoped_ipv6_even_when_embedded_address_is_global(self):
        with self.assertRaisesRegex(ValueError, 'zone identifiers'):
            endpoints('2606:4700:4700::1111%eth0', 443)

        def scoped(*args, **kwargs):
            return [(socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('2606:4700:4700::1111%eth0', 443, 0, 0))]

        with self.assertRaisesRegex(ValueError, 'zone identifiers'):
            endpoints('public.example', 443, resolver=scoped)

    def test_rejects_publicly_routed_protocol_special_use_ranges(self):
        for address in ('192.0.0.9', '192.0.0.10', '192.88.99.1'):
            with self.subTest(address=address):
                with self.assertRaisesRegex(ValueError, 'Nonpublic'):
                    endpoints(address, 443)

    def test_normalizes_checked_dns_answers_to_numeric_ips_once(self):
        calls = []

        def stable(*args, **kwargs):
            calls.append(args[0])
            return [(socket.AF_INET6, socket.SOCK_STREAM, 6, '', ('2606:4700:4700::1111', 443, 0, 0))]

        self.assertEqual(endpoints('public.example', 443, resolver=stable), ['2606:4700:4700::1111'])
        self.assertEqual(calls, ['public.example'])

    def test_connection_uses_the_prevalidated_numeric_address(self):
        handler = object.__new__(Handler)
        handler.server = SimpleNamespace(local=None, replica=False, unix_path=False)
        stream = Mock()
        with patch('egress.endpoints', return_value=['93.184.216.34']) as resolve, \
                patch('egress.socket.socket', return_value=stream) as create_socket:
            self.assertIs(handler.connect_upstream('rebinding.example', 443), stream)

        resolve.assert_called_once_with('rebinding.example', 443, None, False)
        create_socket.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
        stream.connect.assert_called_once_with(('93.184.216.34', 443))

    def test_proxy_run_byte_budget_fails_closed(self):
        server = object.__new__(ProxyServer)
        server.lock = threading.Lock()
        server.total = 0
        server.charge(MAX_RUN_BYTES)
        with self.assertRaisesRegex(ValueError, 'budget'):
            server.charge(1)

    def test_connect_authority_only_accepts_valid_https_authorities(self):
        self.assertEqual(connect_authority('example.com:443'), ('example.com', 443))
        self.assertEqual(connect_authority('[2606:4700:4700::1111]:443'), ('2606:4700:4700::1111', 443))
        for authority in (
            'example.com:80', 'example.com:444', 'example.com', 'user@example.com:443',
            'example.com:443/path', 'example.com:443?x', '[::1]:443',
            'example.com:443\r\nHost: evil', '2001:4860:4860::8888:443',
        ):
            with self.subTest(authority=authority), self.assertRaises(ValueError):
                connect_authority(authority)

    def test_proxy_worker_rejects_invalid_local_ports_and_scoped_ipv6(self):
        for origin in ('http://127.0.0.1:0', 'http://[::1%25lo]:4173'):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                local_origin(origin)

    def test_absolute_http_request_requires_canonical_matching_host(self):
        forwarded_referers = []

        class LocalHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                forwarded_referers.append(self.headers.get('Referer'))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'local fixture')

            def log_message(self, *_args):
                pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), LocalHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with egress(('http', '127.0.0.1', server.server_port), True) as proxy:
                def fetch(target, host, extra=''):
                    request = (f'GET {target} HTTP/1.1\r\nHost: {host}\r\n{extra}Connection: close\r\n\r\n').encode()
                    with socket.create_connection(('127.0.0.1', proxy.server_port), timeout=2) as client:
                        client.sendall(request)
                        client.settimeout(2)
                        chunks = []
                        while True:
                            chunk = client.recv(4096)
                            if not chunk:
                                return b''.join(chunks)
                            chunks.append(chunk)

                ok = fetch(f'http://127.0.0.1:{server.server_port}/', f'127.0.0.1:{server.server_port}')
                self.assertIn(b'local fixture', ok)
                fetch(f'http://127.0.0.1:{server.server_port}/', f'127.0.0.1:{server.server_port}',
                      'Referer: https://source.example/reset/secret-token\r\n')
                self.assertIsNone(forwarded_referers[-1])
                mismatch = fetch(f'http://127.0.0.1:{server.server_port}/', 'evil.test')
                self.assertTrue(mismatch.startswith((b'HTTP/1.0 403', b'HTTP/1.1 403')))
                duplicate = fetch(f'http://127.0.0.1:{server.server_port}/', f'127.0.0.1:{server.server_port}\r\nHost: evil.test')
                self.assertTrue(duplicate.startswith((b'HTTP/1.0 400', b'HTTP/1.1 400')))
                bad_port = fetch('http://127.0.0.1:0/', '127.0.0.1:0')
                self.assertTrue(bad_port.startswith((b'HTTP/1.0 403', b'HTTP/1.1 403')))

                credential_url = f'http://alice:private-token@127.0.0.1:{server.server_port}/?token=query-secret'
                denied_credentials = fetch(credential_url, f'127.0.0.1:{server.server_port}')
                self.assertTrue(denied_credentials.startswith((b'HTTP/1.0 403', b'HTTP/1.1 403')))
                self.assertTrue(proxy.failures)
                self.assertNotIn('private-token', proxy.failures[-1])
                self.assertNotIn('query-secret', proxy.failures[-1])

                connect_body = (b'CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n'
                                b'Content-Length: 1\r\n\r\nx')
                with socket.create_connection(('127.0.0.1', proxy.server_port), timeout=2) as client:
                    client.sendall(connect_body)
                    self.assertTrue(client.recv(4096).startswith((b'HTTP/1.0 400', b'HTTP/1.1 400')))

                for authority in ('example.com:443?token=query-secret', 'alice:private-token@example.com:443'):
                    request = (f'CONNECT {authority} HTTP/1.1\r\nHost: {authority}\r\n\r\n').encode()
                    with socket.create_connection(('127.0.0.1', proxy.server_port), timeout=2) as client:
                        client.sendall(request)
                        self.assertTrue(client.recv(4096).startswith((b'HTTP/1.0 403', b'HTTP/1.1 403')))
                    self.assertIn('<invalid-target>', proxy.failures[-1])
                    self.assertNotIn('query-secret', proxy.failures[-1])
                    self.assertNotIn('private-token', proxy.failures[-1])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
