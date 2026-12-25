"""Exercise small, real resource ceilings on the locked Docker profile."""
import os
import sys
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import sandbox


MEMORY_MIB = 48
PID_LIMIT = 8
PROBE_TMPFS = '/run/forge-resource-probe'
PROBE_DEADLINE = 15

CGROUP_GUARDS = f"""
import os
from pathlib import Path

cgroup = Path('/sys/fs/cgroup')
assert (cgroup / 'memory.max').read_text().strip() == '{MEMORY_MIB * 1024**2}'
assert (cgroup / 'memory.swap.max').read_text().strip() == '0'
assert (cgroup / 'pids.max').read_text().strip() == '{PID_LIMIT}'
assert set(os.listdir('/sys/class/net')) == {{'lo'}}

def count(file, key):
    entries = dict(line.split() for line in (cgroup / file).read_text().splitlines())
    return int(entries[key])
"""


class ResourceLimitIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = os.environ.get('FORGE_TEST_RUNTIME', 'docker')
        if cls.runtime != 'docker':
            raise unittest.SkipTest('NOT RUN: resource probes require the validated local Docker profile')
        info = sandbox._runtime_info(cls.runtime)
        if not info.get('eligible'):
            raise unittest.SkipTest(f"NOT RUN: local Docker is unavailable: {info.get('reason')}")
        cls.profile, checks = sandbox._profile(cls.runtime)
        if not cls.profile or not all(checks.values()):
            raise unittest.SkipTest('NOT RUN: a locked Docker sandbox image matching the build inputs is required')

    def run_probe(self, script, *, small_tmpfs=False):
        run_id, _ = sandbox._new_run(self.runtime, 'resource-test-')
        self.addCleanup(self.clean_probe, run_id)
        env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp'}
        command = ['python3', '-I', '-c', CGROUP_GUARDS + textwrap.dedent(script)]
        args = sandbox._create_args(self.runtime, run_id, 'browser', self.profile['image_id'],
                                    'none', MEMORY_MIB, 1, PID_LIMIT, [], env, command,
                                    evidence_tmpfs=True, deadline=PROBE_DEADLINE)
        extra = ['--memory-swap', f'{MEMORY_MIB}m']
        if small_tmpfs:
            tmpfs = f'rw,nosuid,nodev,noexec,size=64k,nr_inodes=8,uid={sandbox.UID},gid={sandbox.GID},mode=700'
            extra.extend(['--tmpfs', f'{PROBE_TMPFS}:{tmpfs}'])
        args[1:1] = extra
        created = sandbox._run(self.runtime, args, timeout=20)
        self.assertEqual(created.returncode, 0, created.stderr)
        container = sandbox._container_id(created.stdout)
        verified = sandbox._verify_container(self.runtime, container, 'browser', 'none',
                                              self.profile['image_id'], MEMORY_MIB, 1, PID_LIMIT, [], env)
        self.assertTrue(all(verified['checks'].values()), verified['checks'])
        host = verified['config']['HostConfig']
        config = verified['config']['Config']
        entrypoint, *argv = sandbox._bounded_command(command, PROBE_DEADLINE)
        self.assertEqual((config['Entrypoint'], config['Cmd']), ([entrypoint], argv))
        self.assertEqual(host['MemorySwap'], MEMORY_MIB * 1024**2)
        if small_tmpfs:
            self.assertEqual(host['Tmpfs'].get(PROBE_TMPFS), tmpfs)
        result = sandbox._start(self.runtime, container, attach=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), 'resource limit enforced', result.stderr)

    def clean_probe(self, run_id):
        result = sandbox.cleanup(self.runtime, run_id)
        self.assertIn(result['status'], ('CLEANED', 'NOOP'), result)

    def test_memory_cgroup_kills_only_the_bounded_worker(self):
        self.run_probe('''
            import signal

            before = count('memory.events', 'oom_kill')
            worker = os.fork()
            if worker == 0:
                chunks = []
                for _ in range(64):
                    chunks.append(bytearray(b'x' * 1024**2))
                os._exit(0)
            _, status = os.waitpid(worker, 0)
            assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL, status
            assert count('memory.events', 'oom_kill') == before + 1
            print('resource limit enforced')
        ''')

    def test_pid_cgroup_refuses_new_process_at_ceiling(self):
        self.run_probe(f'''
            import errno
            import signal

            before = count('pids.events', 'max')
            children = []
            try:
                for _ in range(12):
                    try:
                        child = os.fork()
                    except OSError as exc:
                        assert exc.errno == errno.EAGAIN, exc
                        assert int((cgroup / 'pids.current').read_text()) == {PID_LIMIT}
                        assert count('pids.events', 'max') > before
                        break
                    if child == 0:
                        signal.pause()
                        os._exit(0)
                    children.append(child)
                else:
                    raise AssertionError('PID ceiling did not refuse a fork')
                assert children
            finally:
                for child in children:
                    os.kill(child, signal.SIGTERM)
                    os.waitpid(child, 0)
            print('resource limit enforced')
        ''')

    def test_tmpfs_enforces_byte_and_inode_ceilings(self):
        self.run_probe(f'''
            import errno

            path = Path('{PROBE_TMPFS}')
            stats = os.statvfs(path)
            assert stats.f_blocks * stats.f_frsize == 64 * 1024
            assert stats.f_files == 8

            payload = path / 'payload'
            with payload.open('wb', buffering=0) as stream:
                for _ in range(32):
                    try:
                        stream.write(b'x' * 4096)
                    except OSError as exc:
                        assert exc.errno == errno.ENOSPC, exc
                        assert payload.stat().st_size == 64 * 1024
                        break
                else:
                    raise AssertionError('tmpfs byte ceiling did not refuse a write')
            payload.unlink()

            for index in range(16):
                try:
                    (path / str(index)).touch(exist_ok=False)
                except OSError as exc:
                    assert exc.errno == errno.ENOSPC, exc
                    assert index == stats.f_favail
                    assert os.statvfs(path).f_favail == 0
                    break
            else:
                raise AssertionError('tmpfs inode ceiling did not refuse a new file')
            print('resource limit enforced')
        ''', small_tmpfs=True)
