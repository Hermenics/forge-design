"""Real container-network tests; skipped unless sandbox setup and doctor pass."""
import json
import os
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'engine'
sys.path.insert(0, str(ENGINE))
import sandbox


class SandboxNetworkIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = os.environ.get('FORGE_TEST_RUNTIME', 'docker')
        if not shutil.which(cls.runtime):
            raise unittest.SkipTest(f'NOT RUN: {cls.runtime} runtime is unavailable')
        runtime_info = sandbox._runtime_info(cls.runtime)
        profile, image_checks = sandbox._profile(cls.runtime)
        if not runtime_info.get('eligible') or not profile or not all(image_checks.values()):
            raise unittest.SkipTest('NOT RUN: runtime or locked sandbox image is not ready for integration probes')
        report = sandbox.doctor(cls.runtime)
        cls.doctor_report = report

    def test_real_network_and_container_bypass_probes(self):
        checks = self.doctor_report['checks']
        for key in (
            'network.no_non_loopback_interface', 'network.no_ipv4_routes', 'network.no_ipv6_external_routes',
            'network.public_ipv4_tcp_blocked', 'network.public_dns_tcp_blocked',
            'network.public_ipv6_tcp_blocked', 'network.direct_udp_dns_blocked',
            'network.direct_udp_quic_blocked', 'network.private_ipv4_blocked',
            'network.metadata_ipv4_blocked', 'network.metadata_ipv6_blocked',
            'network.host_gateway_probe',
            'proxy.replica_preview_path', 'proxy.direct_network_still_blocked',
            'proxy.authorized_public_https', 'proxy.browser_direct_egress_blocked',
            'proxy.forbidden_destinations_blocked',
            'network.runtime_socket_absent', 'network.home_credentials_absent',
            'network.lsm_confinement_active', 'network.tmpfs_mounts_hardened',
            'network.file_descriptor_limit_enforced',
            'container.memory_limit', 'container.cpu_limit', 'container.pid_limit',
            'container.file_descriptor_limit',
            'container.evidence_inode_quota',
        ):
            with self.subTest(check=key):
                self.assertIs(checks.get(key), True, f'{key}: {checks.get(key)!r}')

    def test_real_container_resolver_mixed_answer_is_rejected_by_proxy(self):
        profile, profile_checks = sandbox._profile(self.runtime)
        self.assertTrue(profile and all(profile_checks.values()))
        host = 'forge-mixed-dns.test'
        run_id = 'mixed-dns-' + os.urandom(8).hex()
        args = [
            'run', '--rm', '--name', f'forge-v51-{run_id}-proxy',
            '--label', f'{sandbox.MANAGED_LABEL}={sandbox.MANAGED_VALUE}',
            '--label', f'{sandbox.PROFILE_LABEL}={sandbox.PROFILE_VALUE}',
            '--label', f'{sandbox.RUN_LABEL}={run_id}',
            '--label', f'{sandbox.COMPONENT_LABEL}=proxy',
            '--network', 'bridge', '--user', f'{sandbox.UID}:{sandbox.GID}',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
            '--memory', '256m', '--cpus', '1', '--pids-limit', '64',
            '--shm-size', '128m', '--ipc', 'private', '--ulimit', 'nofile=256:256',
            '--tmpfs', f'/tmp:rw,nosuid,nodev,noexec,size=32m,nr_inodes=1024,uid={sandbox.UID},gid={sandbox.GID},mode=700',
            '--add-host', f'{host}:8.8.8.8', '--add-host', f'{host}:10.0.0.1',
            '--mount', f'type=bind,source={ENGINE / "egress.py"},target=/opt/forge/engine/egress.py,readonly',
        ]
        if self.runtime == 'podman':
            args.extend(['--userns', 'keep-id', '--log-driver', 'k8s-file', '--log-opt', 'max-size=1m'])
        else:
            args.extend(['--log-driver', 'local', '--log-opt', 'max-size=1m', '--log-opt', 'max-file=2'])
        script = f'''import socket
from egress import egress
with egress() as proxy:
    client = socket.create_connection(("127.0.0.1", proxy.server_port), timeout=3)
    client.sendall(b"CONNECT {host}:443 HTTP/1.1\\r\\nHost: {host}:443\\r\\n\\r\\n")
    response = bytearray()
    while b"\\r\\n\\r\\n" not in response and len(response) < 4096:
        response.extend(client.recv(1024))
    client.close()
    status = int(bytes(response).split(b" ", 2)[1])
    assert status == 403, bytes(response)
    assert any("Nonpublic DNS answer" in row for row in proxy.failures), proxy.failures
'''
        args.extend(['--workdir', '/opt/forge/engine', '--entrypoint', 'python3', profile['image_id'], '-c', script])
        try:
            result = sandbox._run(self.runtime, args, timeout=40)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        finally:
            sandbox.cleanup(self.runtime, run_id)

    def test_chromium_sandbox_is_usable(self):
        self.assertIs(self.doctor_report['checks'].get('network.chromium_sandbox'), True)

    def test_sigkill_supervisor_orphan_is_recovered(self):
        script = r'''import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import sandbox
runtime = sys.argv[2]
profile, checks = sandbox._profile(runtime)
run_id, work = sandbox._new_run(runtime, 'kill-test-')
mounts = [(sandbox.ENGINE, '/opt/forge/engine', True)]
env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp'}
container_id, _ = sandbox._create(runtime, run_id, 'browser', profile, 'none', 256, 1, 64,
                                  mounts, env, ['python3', '-c', 'import time; time.sleep(600)'],
                                  evidence_tmpfs=True)
started = sandbox._start(runtime, container_id)
if started.returncode:
    raise SystemExit(started.stderr or 'container failed to start')
print(run_id, flush=True)
time.sleep(600)
'''
        process = subprocess.Popen([sys.executable, '-c', script, str(ENGINE), self.runtime],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        run_id = None
        try:
            ready, _, _ = select.select([process.stdout], [], [], 30)
            self.assertTrue(ready, 'orphan test supervisor did not start its disposable container')
            run_id = process.stdout.readline().strip()
            self.assertRegex(run_id, r'^kill-test-[0-9a-f]{20}$')
            process.kill()
            process.wait(timeout=5)
            recovered = sandbox._recover_orphans(self.runtime)
            row = next((item for item in recovered if item['run_id'] == run_id), None)
            self.assertIsNotNone(row, f'run {run_id} was not inspected during orphan recovery')
            self.assertEqual(row['status'], 'CLEANED')
            self.assertEqual(sandbox.inspect(self.runtime, run_id)['containers'], [])
            self.assertFalse((sandbox._state_dir() / 'runs' / f'{run_id}.json').exists())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            if run_id:
                sandbox.cleanup(self.runtime, run_id)
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

    def test_preview_relay_blocks_redirect_host_and_websocket_attempts(self):
        if not self.doctor_report.get('supported'):
            self.skipTest(f"NOT RUN: capture profile is blocked: {self.doctor_report.get('reason')}")
        escaped_requests = []
        escaped = ThreadingHTTPServer(('127.0.0.1', 0), type('EscapedHandler', (BaseHTTPRequestHandler,), {
            'do_GET': lambda self: (escaped_requests.append(self.path), self.send_response(200), self.end_headers()),
            'log_message': lambda self, *_args: None,
        }))

        html = f'''<!doctype html><title>Relay test</title><main>safe preview</main>
        <img src="http://127.0.0.1:{escaped.server_port}/direct">
        <script>
          fetch('/redirect').catch(() => {{}});
          try {{ new WebSocket('wss://example.com/forge-replication-test'); }} catch (_) {{}}
        </script>'''.encode()

        class PreviewHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/redirect':
                    self.send_response(302)
                    self.send_header('Location', f'http://127.0.0.1:{escaped.server_port}/redirect-target')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(html)))
                self.end_headers()
                self.wfile.write(html)

            def log_message(self, *_args):
                pass

        preview = ThreadingHTTPServer(('127.0.0.1', 0), PreviewHandler)
        for server in (escaped, preview):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'capture'
                command = [sys.executable, str(ENGINE / 'forge.py'), 'capture',
                           f'http://127.0.0.1:{preview.server_port}/', '--side', 'replica',
                           '--strategy', 'import', '--authorized', '--sandbox', 'required',
                           '--views', 'desktop', '--deadline', '90', '--out', str(output)]
                result = subprocess.run(command, capture_output=True, text=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                capture = json.loads(result.stdout)
                manifest = json.loads((output / 'manifest.json').read_text())
                view = manifest['views']['desktop']
                self.assertEqual(view['status'], 'captured')
                self.assertTrue(any(row.get('type') == 'websocket' for row in view['blocked_requests']))
                self.assertTrue(any(str(escaped.server_port) in row.get('url', '')
                                    for row in view['blocked_requests']))
                self.assertEqual(escaped_requests, [])
                resources = sandbox.inspect(self.runtime, capture['run_id'])
                self.assertEqual(resources['status'], 'OK')
                self.assertEqual(resources['containers'], [])
        finally:
            for server in (preview, escaped):
                server.shutdown()
                server.server_close()

    def test_sigterm_cleans_the_active_run(self):
        if not self.doctor_report.get('supported'):
            self.skipTest(f"NOT RUN: capture profile is blocked: {self.doctor_report.get('reason')}")
        request_started = threading.Event()
        release_request = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                request_started.set()
                release_request.wait(20)
                body = b'<!doctype html><title>interrupt test</title><main>capture</main>'
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        run_dir = sandbox._state_dir() / 'runs'
        before = {path.name for path in run_dir.glob('*.json')}
        with tempfile.TemporaryDirectory() as folder:
            command = [sys.executable, str(ENGINE / 'forge.py'), 'capture',
                       f'http://127.0.0.1:{server.server_port}/', '--side', 'replica',
                       '--strategy', 'import', '--authorized', '--sandbox', 'required',
                       '--views', 'desktop,mobile', '--deadline', '90', '--out', str(Path(folder) / 'capture')]
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                deadline = time.monotonic() + 45
                active = False
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        break
                    resources = sandbox.inspect(self.runtime)
                    active = bool(resources.get('containers'))
                    if active and request_started.is_set():
                        break
                    time.sleep(0.2)
                self.assertTrue(active and request_started.is_set(),
                                'capture did not hold an active sandbox request long enough for SIGTERM')
                process.send_signal(signal.SIGTERM)
                process.wait(timeout=25)
                self.assertEqual(process.returncode, 128 + signal.SIGTERM)
                self.assertEqual(sandbox.inspect(self.runtime)['containers'], [])
                after = {path.name for path in run_dir.glob('*.json')}
                self.assertEqual(after - before, set(), 'run state survived SIGTERM cleanup')
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                for stream in (process.stdout, process.stderr):
                    if stream:
                        stream.close()
                release_request.set()
                server.shutdown()
                server.server_close()


if __name__ == '__main__':
    unittest.main()
