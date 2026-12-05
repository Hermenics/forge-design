import socket
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import egress
import source_broker


class SourceBrokerTests(unittest.TestCase):
    def test_only_an_exact_reviewed_origin_reaches_dns(self):
        policy = source_broker.SourcePolicy(('https://docs.example', 'http://cdn.example'))
        with patch('source_broker.endpoints') as resolve:
            for request in (b'https://other.example\n', b'http://docs.example\n',
                            b'https://docs.example:443\n', b'https://docs.example/page\n'):
                with self.subTest(request=request), self.assertRaisesRegex(ValueError, 'Unapproved'):
                    policy.connect(request)
            resolve.assert_not_called()

    def test_approved_name_connects_only_to_checked_numeric_addresses(self):
        policy = source_broker.SourcePolicy(('https://docs.example',))
        with patch('source_broker.endpoints', return_value=['93.184.216.34']) as resolve, \
                patch('source_broker.connect_numeric', return_value='fixture') as connect:
            self.assertEqual(policy.connect(b'https://docs.example\n'), 'fixture')
        resolve.assert_called_once_with('docs.example', 443)
        connect.assert_called_once_with(['93.184.216.34'], 443)

    def test_mixed_dns_answer_is_denied_before_connecting(self):
        policy = source_broker.SourcePolicy(('https://docs.example',))
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 0, '', ('93.184.216.34', 443)),
                   (socket.AF_INET, socket.SOCK_STREAM, 0, '', ('10.0.0.2', 443))]
        with patch('source_broker.endpoints', side_effect=lambda host, port: egress.endpoints(
                    host, port, resolver=lambda *a, **kw: answers)), \
                patch('source_broker.connect_numeric') as connect:
            with self.assertRaisesRegex(ValueError, 'Nonpublic DNS answer'):
                policy.connect(b'https://docs.example\n')
            connect.assert_not_called()

    def test_connection_and_total_budgets_are_enforced_at_broker(self):
        policy = source_broker.SourcePolicy(('https://docs.example',))
        policy.remaining = 4
        policy.charge(3)
        with self.assertRaisesRegex(ValueError, 'byte budget'):
            policy.charge(2)
        with patch('source_broker.endpoints') as resolve, self.assertRaisesRegex(ValueError, 'byte budget'):
            policy.connect(b'https://docs.example\n')
        resolve.assert_not_called()
        peer, client = socket.socketpair()
        upstream, origin = socket.socketpair()
        with peer, client, upstream, origin, patch('source_broker.MAX_CONNECTION_BYTES', 2), \
                patch('source_broker.select.select', return_value=([peer], [], [])), \
                patch.object(source_broker.SourcePolicy, 'charge') as charge:
            client.sendall(b'abc')
            with self.assertRaisesRegex(ValueError, 'connection byte budget'):
                source_broker.relay(peer, upstream, policy)
            charge.assert_not_called()

    def test_broker_protocol_relays_bytes_over_socketpair(self):
        policy = source_broker.SourcePolicy(('https://docs.example',))
        client, peer = socket.socketpair()
        upstream, origin = socket.socketpair()
        with client, peer, upstream, origin, patch.object(policy, 'connect', return_value=upstream) as dial:
            for stream in (client, origin):
                stream.settimeout(2)
            worker = threading.Thread(target=source_broker._Handler,
                                      args=(peer, None, SimpleNamespace(policy=policy)), daemon=True)
            worker.start()
            try:
                client.sendall(b'https://docs.example\n')
                self.assertEqual(client.recv(1), egress.BROKER_ALLOWED)
                client.sendall(b'request')
                self.assertEqual(origin.recv(7), b'request')
                origin.sendall(b'response')
                self.assertEqual(client.recv(8), b'response')
                self.assertEqual(policy.remaining, egress.MAX_RUN_BYTES - 15)
            finally:
                client.shutdown(socket.SHUT_WR)
                worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
            dial.assert_called_once_with(b'https://docs.example\n')

    def test_broker_protocol_denies_an_unlisted_origin(self):
        policy = source_broker.SourcePolicy(('https://docs.example',))
        client, peer = socket.socketpair()
        with client, peer, patch('source_broker.endpoints') as resolve:
            client.settimeout(2)
            client.sendall(b'https://unlisted.example\n')
            source_broker._Handler(peer, None, SimpleNamespace(policy=policy))
            self.assertEqual(client.recv(1), egress.BROKER_DENIED)
            resolve.assert_not_called()


if __name__ == '__main__':
    unittest.main()
