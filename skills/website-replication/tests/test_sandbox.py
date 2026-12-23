import hashlib
import io
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import sandbox
import sandbox_probe


class EvidenceTransferTests(unittest.TestCase):
    def test_publication_never_replaces_an_empty_output_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder) / 'stage'
            stage.mkdir()
            output = Path(folder) / 'output'
            output.mkdir()
            original = output.stat()
            with self.assertRaises(FileExistsError):
                sandbox._publish_evidence(stage, output)
            self.assertEqual(output.stat().st_ino, original.st_ino)
            self.assertTrue(stage.is_dir())

    def test_valid_stream_is_acknowledged_only_once(self):
        manifest = b'{}'
        entry = dict(path='manifest.json', size=len(manifest), sha256=hashlib.sha256(manifest).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            server = self.receiver(folder)
            first = self.transfer(server, entry, manifest, terminal=True)
            second = self.transfer(server, entry, manifest, terminal=True)
            first.sendall.assert_called_once_with(b'\x00')
            second.recv.assert_not_called()
            self.assertTrue(server.received.is_set())
            self.assertEqual((server.count, server.total), (1, len(manifest)))
            self.assertEqual((server.stage / 'manifest.json').read_bytes(), manifest)

    def test_malformed_or_truncated_stream_never_sets_received(self):
        manifest = b'{}'
        entry = dict(path='manifest.json', size=len(manifest), sha256=hashlib.sha256(manifest).hexdigest())
        for header, body, reason in (
            ([], b'', 'must be an object'),
            (entry, b'{', 'ended unexpectedly'),
            ({**entry, 'sha256': '0' * 64}, manifest, 'digest mismatch'),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as folder:
                server = self.receiver(folder)
                request = self.transfer(server, header, body)
                request.sendall.assert_called_once_with(b'\x01')
                self.assertFalse(server.received.is_set())
                self.assertIn(reason, server.error)

    def test_evidence_directories_use_the_entry_budget(self):
        manifest = b'{}'
        entry = dict(path='desktop/initial/state.json', size=len(manifest), sha256=hashlib.sha256(manifest).hexdigest())
        with tempfile.TemporaryDirectory() as folder, patch.object(sandbox, 'EVIDENCE_MAX_ENTRIES', 2):
            server = self.receiver(folder)
            request = self.transfer(server, entry, manifest, terminal=True)
            request.sendall.assert_called_once_with(b'\x01')
            self.assertIn('exceeded sandbox limits', server.error)
            self.assertFalse((server.stage / 'desktop' / 'initial').exists())

    def test_evidence_transfer_has_an_absolute_deadline(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(sandbox.time, 'monotonic', side_effect=(0, 31)):
            server = self.receiver(folder)
            request = self.transfer(server, {}, b'')
            request.recv.assert_not_called()
            self.assertIn('exceeded its deadline', server.error)

    def test_stopping_sink_releases_active_connection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.sock'
            sink = sandbox._EvidenceSink(path, Path(folder), 30)
            active = threading.Event()
            read = sandbox._EvidenceSinkHandler._read

            def read_started(handler, count):
                active.set()
                return read(handler, count)

            with patch.object(sandbox._EvidenceSinkHandler, '_read', read_started):
                listener = threading.Thread(target=sink.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
                listener.start()
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    try:
                        client.settimeout(2)
                        client.connect(str(path))
                        self.assertTrue(active.wait(2))
                        sink.stop_receiving()
                        self.assertEqual(client.recv(1), b'')
                    finally:
                        client.close()
                        sandbox._close_service(sink, listener)
                listener.join(2)
                self.assertFalse(listener.is_alive())

    def test_audit_failure_leaves_output_unpublished(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage, output = root / 'stage', root / 'output'
            stage.mkdir()
            (stage / 'manifest.json').write_text('{"views":{"desktop":{}}}')
            with self.assertRaisesRegex(RuntimeError, 'Could not read complete proxy audit evidence'):
                sandbox._finalize_evidence(stage, output, '{"blocked":"test"}')
            with self.assertRaisesRegex(RuntimeError, 'Could not read complete proxy audit evidence'):
                sandbox._finalize_evidence(stage, output, '{"blocked":"test","extra":"unexpected"}\n')
            self.assertTrue(stage.is_dir())
            self.assertFalse(output.exists())
            sandbox._finalize_evidence(stage, output, '{"blocked":"test"}\n')
            from core import integrity
            self.assertTrue(integrity(output))
            view = json.loads((output / 'manifest.json').read_text())['views']['desktop']
            self.assertEqual(view['proxy_failures'], [{'blocked': 'test'}])

    @staticmethod
    def receiver(folder):
        return SimpleNamespace(stage=Path(folder), attempted=False, error='', received=threading.Event(),
                               transfer_timeout=30)

    @staticmethod
    def transfer(server, entry, data, *, terminal=False):
        header = json.dumps(entry).encode()
        stream = io.BytesIO(sandbox.EVIDENCE_MAGIC + struct.pack('!I', len(header)) + header + data
                            + (struct.pack('!I', 0) if terminal else b''))
        request = Mock()
        request.recv.side_effect = stream.read
        sandbox._EvidenceSinkHandler(request, None, server)
        return request


class RuntimeTests(unittest.TestCase):
    def test_chromium_seccomp_keeps_default_deny_and_sandbox_namespace_syscalls(self):
        profile = json.loads((sandbox.ENGINE / 'seccomp-chromium.json').read_text())
        self.assertEqual(profile['defaultAction'], 'SCMP_ACT_ERRNO')
        self.assertEqual(profile['defaultErrnoRet'], 38)
        rules = profile['syscalls']
        allow = [rule for rule in rules if rule['action'] == 'SCMP_ACT_ALLOW']
        chroot_rules = [rule for rule in allow if 'chroot' in rule['names']]
        self.assertEqual(len(chroot_rules), 1)
        self.assertEqual(chroot_rules[0].get('includes'), {})

        other_namespaces = 0x00020000 | 0x02000000 | 0x04000000 | 0x08000000
        clone_rules = [rule for rule in allow if 'clone' in rule['names']]
        self.assertEqual(len(clone_rules), 2)
        s390 = {'arches': ['s390', 's390x']}
        for index, rule in enumerate(sorted(clone_rules, key=lambda row: row['args'][0]['index'])):
            self.assertEqual(rule['args'], [
                {'index': index, 'value': other_namespaces, 'valueTwo': 0, 'op': 'SCMP_CMP_MASKED_EQ'},
            ])
            self.assertEqual(rule['includes'], s390 if index else {})
            self.assertEqual(rule['excludes'], {} if index else s390)

        unshare_rules = [rule['args'] for rule in allow if 'unshare' in rule['names']]
        self.assertEqual(unshare_rules, [[
            {'index': 0, 'value': 0x10000000, 'valueTwo': 0, 'op': 'SCMP_CMP_EQ'},
        ]])
        clone3_rules = [rule for rule in rules if 'clone3' in rule['names']]
        self.assertEqual([(rule['action'], rule['errnoRet']) for rule in clone3_rules],
                         [('SCMP_ACT_ERRNO', 38)])

    def test_chromium_seccomp_denies_unneeded_namespace_and_process_operations(self):
        profile = json.loads((sandbox.ENGINE / 'seccomp-chromium.json').read_text())
        allowed = [rule for rule in profile['syscalls'] if rule['action'] == 'SCMP_ACT_ALLOW']
        names = {name for rule in allowed for name in rule['names']}
        denied = {'mount', 'umount', 'umount2', 'pivot_root', 'fsopen', 'fsconfig', 'fsmount', 'fspick',
                  'mount_setattr', 'open_tree', 'move_mount', 'ptrace', 'process_vm_readv',
                  'process_vm_writev', 'pidfd_getfd', 'reboot', 'syslog'}
        self.assertTrue(denied.isdisjoint(names), denied & names)
        setns_rules = [rule for rule in allowed if 'setns' in rule['names']]
        self.assertEqual([rule['includes'] for rule in setns_rules], [{'caps': ['CAP_SYS_ADMIN']}])

    def test_seccomp_inspection_accepts_docker_inline_json_and_podman_path_only(self):
        profile = json.loads((sandbox.ENGINE / 'seccomp-chromium.json').read_text())
        docker_option = 'seccomp=' + json.dumps(profile, separators=(',', ':'))
        podman_option = 'seccomp=' + str(sandbox.ENGINE / 'seccomp-chromium.json')
        self.assertTrue(sandbox._seccomp_profile_matches('docker', docker_option))
        self.assertTrue(sandbox._seccomp_profile_matches('podman', podman_option))
        self.assertFalse(sandbox._seccomp_profile_matches('podman', docker_option))
        self.assertFalse(sandbox._seccomp_profile_matches('docker', 'seccomp=unconfined'))

    def test_unsupported_platforms_stop_before_runtime_contact(self):
        for system in ('Darwin', 'Windows'):
            with self.subTest(system=system), patch.object(sandbox.platform, 'system', return_value=system), \
                    patch.object(sandbox, '_run') as run:
                report = sandbox._runtime_info('docker')
                self.assertFalse(report['eligible'])
                self.assertEqual(report['mode'], 'unsupported-platform')
                selected, automatic = sandbox._choose_runtime()
                self.assertIsNone(selected)
                self.assertEqual(automatic['mode'], 'unsupported-platform')
                self.assertFalse(automatic['eligible'])
                run.assert_not_called()

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    @patch.object(sandbox, 'UID', 1000)
    @patch.dict(os.environ, {}, clear=True)
    def test_docker_requires_local_engine_seccomp_lsm_and_cgroup_v2(self):
        info = {
            'SecurityOptions': ['name=seccomp,profile=default', 'name=apparmor'],
            'CgroupVersion': '2',
            'ID': 'local-test-daemon',
        }

        def run(runtime, args, **kwargs):
            command = args[0]
            if command == 'info':
                return subprocess.CompletedProcess([], 0, json.dumps(info), '')
            if command == 'version':
                return subprocess.CompletedProcess([], 0, '29.1.0', '')
            if command == 'context':
                return subprocess.CompletedProcess([], 0, '"unix:///var/run/docker.sock"', '')
            self.fail(f'unexpected runtime command: {command}')

        with patch.object(sandbox, '_run', side_effect=run), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/docker'):
            report = sandbox._runtime_info('docker')

        self.assertTrue(report['eligible'])
        self.assertEqual(report['mode'], 'docker-rootful')
        self.assertFalse(report['rootless'])

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    @patch.object(sandbox, 'UID', 1000)
    @patch.dict(os.environ, {}, clear=True)
    def test_remote_docker_context_is_not_eligible(self):
        info = {'SecurityOptions': ['name=seccomp,profile=default', 'name=apparmor'], 'CgroupVersion': '2'}

        def run(runtime, args, **kwargs):
            if args[0] == 'info':
                return subprocess.CompletedProcess([], 0, json.dumps(info), '')
            if args[0] == 'version':
                return subprocess.CompletedProcess([], 0, '29.1.0', '')
            return subprocess.CompletedProcess([], 0, '"tcp://remote.example:2376"', '')

        with patch.object(sandbox, '_run', side_effect=run), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/docker'):
            report = sandbox._runtime_info('docker')

        self.assertFalse(report['eligible'])
        self.assertIn('Remote Docker contexts', report['reason'])

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    @patch.object(sandbox, 'UID', 1000)
    @patch.dict(os.environ, {}, clear=True)
    def test_root_user_cannot_manage_capture_runtime(self):
        with patch.object(sandbox, 'UID', 0), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/docker'):
            report = sandbox._runtime_info('docker')

        self.assertFalse(report['eligible'])
        self.assertEqual(report['mode'], 'root-user')

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    @patch.object(sandbox, 'UID', 1000)
    @patch.dict(os.environ, {}, clear=True)
    def test_remote_docker_host_override_is_rejected_before_runtime_contact(self):
        with patch.dict(os.environ, {'DOCKER_HOST': 'tcp://remote.example:2376'}, clear=True), \
                patch.object(sandbox.shutil, 'which', return_value='/usr/bin/docker'), \
                patch.object(sandbox, '_run') as run:
            report = sandbox._runtime_info('docker')
        self.assertFalse(report['eligible'])
        self.assertIn('Remote Docker contexts', report['reason'])
        run.assert_not_called()

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    def test_auto_selection_uses_eligible_docker_profile(self):
        path = {'podman': Path('/missing/podman-profile'), 'docker': Path('/locked/docker-profile')}
        with patch.object(sandbox.shutil, 'which', return_value='/usr/bin/runtime'), \
                patch.object(sandbox, '_runtime_info', side_effect=lambda name: {
                    'runtime': name, 'eligible': name == 'docker', 'mode': f'{name}-mode'}), \
                patch.object(sandbox, '_profile_path', side_effect=lambda name: path[name]):
            runtime, info = sandbox._choose_runtime()

        self.assertEqual(runtime, 'docker')
        self.assertTrue(info['eligible'])

    @patch.object(sandbox.platform, 'system', lambda: 'Linux')
    @patch.object(sandbox, 'UID', 1000)
    @patch.dict(os.environ, {}, clear=True)
    def test_podman_remains_blocked_without_verified_shared_storage(self):
        info = {'host': {'security': {'rootless': True, 'seccompEnabled': True, 'apparmorEnabled': True},
                         'cgroupVersion': 'v2'}}

        def run(runtime, args, **kwargs):
            if args[0] == 'info':
                return subprocess.CompletedProcess([], 0, json.dumps(info), '')
            return subprocess.CompletedProcess([], 0, '5.0.0', '')

        with patch.object(sandbox, '_run', side_effect=run), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/podman'):
            report = sandbox._runtime_info('podman')

        self.assertFalse(report['eligible'])
        self.assertEqual(report['mode'], 'podman-rootless')
        self.assertIn('Verified proxy storage quotas', report['reason'])

    def test_container_args_apply_hardening_and_do_not_copy_host_environment(self):
        env = {'HOME': '/tmp/forge-home', 'FORGE_SANDBOX_WORKER': '1'}
        with patch.dict(os.environ, {'AWS_SECRET_ACCESS_KEY': 'never-copy'}, clear=False):
            args = sandbox._create_args('docker', 'test-run', 'browser', 'sha256:' + 'a' * 64,
                                        'none', 2500, 2, 256, [(sandbox.ENGINE, '/opt/forge/engine', True)],
                                        env, ['python3', 'forge.py'], evidence_tmpfs=True)

        for value in ('--network', 'none', '--read-only', '--cap-drop', 'ALL',
                      '--security-opt', 'no-new-privileges:true', '--memory', '2500m',
                      '--cpus', '2', '--pids-limit', '256', '--user', f'{sandbox.UID}:{sandbox.GID}',
                      'nr_inodes=8192', 'nr_inodes=24000', 'readonly', 'max-size=1m', 'max-file=2'):
            self.assertTrue(any(value in arg for arg in args), value)
        self.assertFalse(any('AWS_SECRET_ACCESS_KEY' in value for value in args))
        mounts = [args[index + 1] for index, value in enumerate(args[:-1]) if value == '--mount']
        self.assertEqual(mounts, [f'type=bind,source={sandbox.ENGINE},target=/opt/forge/engine,readonly'])
        self.assertFalse(any('docker.sock' in value for value in args))
        self.assertEqual(args[-7:], ['--entrypoint', '/usr/bin/timeout', 'sha256:' + 'a' * 64,
                                     '--signal=KILL', '90', 'python3', 'forge.py'])

    def test_podman_args_use_supported_tmpfs_flags_and_locked_chromium_seccomp(self):
        args = sandbox._create_args('podman', 'test-run', 'browser', 'sha256:' + 'a' * 64,
                                    'none', 2500, 2, 256, [], {'HOME': '/tmp/forge-home'}, ['python3'],
                                    evidence_tmpfs=True)
        tmpfs = [args[index + 1] for index, value in enumerate(args[:-1]) if value == '--tmpfs']
        self.assertEqual(tmpfs, [
            '/tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777',
            f'/run/forge-evidence:rw,nosuid,nodev,noexec,size={sandbox.EVIDENCE_LIMIT_MIB}m,mode=1777',
        ])
        self.assertFalse(any(flag in option for option in tmpfs for flag in ('nr_inodes=', 'uid=', 'gid=')))
        self.assertIn('seccomp=' + str(sandbox.ENGINE / 'seccomp-chromium.json'), args)
        self.assertIn('--userns', args)
        self.assertIn('keep-id', args)

    def test_image_lock_binds_runtime_image_id_requirements_and_base_digest(self):
        image_id = 'sha256:' + 'b' * 64
        base_digest = 'mcr.microsoft.com/playwright/python@sha256:' + 'c' * 64
        labels = {sandbox.PROFILE_LABEL: sandbox.PROFILE_VALUE,
                  'io.forge.design.requirements-sha256': sandbox._sha(sandbox.ENGINE / 'requirements.txt')}
        image = {'Id': image_id, 'Config': {'Labels': labels}}

        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}), \
                patch.object(sandbox, '_image_inspect', return_value=image):
            record = {'image_id': image_id, 'base_image': base_digest, 'base_digest': base_digest,
                      'requirements_sha256': labels['io.forge.design.requirements-sha256'],
                      'source_sha256': sandbox._source_hash(base_digest)}
            sandbox._write_json(sandbox._profile_path('docker'), record)
            profile, checks = sandbox._profile('docker')

        self.assertIsNotNone(profile)
        self.assertTrue(all(checks.values()))
        self.assertNotEqual(sandbox._source_hash(base_digest),
                            sandbox._source_hash('mcr.microsoft.com/playwright/python@sha256:' + 'd' * 64))

    def test_successful_doctor_attestation_is_bound_to_runtime_kernel_and_image(self):
        info = {'mode': 'docker-rootful', 'version': '29.1.0'}
        profile = {'runtime': 'docker', 'image_id': 'sha256:' + 'a' * 64,
                   'base_digest': 'mcr.microsoft.com/playwright/python@sha256:' + 'b' * 64}

        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            sandbox._record_verification('docker', profile, info, True)
            saved = sandbox._read_json(sandbox._profile_path('docker'))
            self.assertTrue(sandbox._verification_current(saved, info))
            with patch.object(sandbox, '_engine_hash', return_value='different-engine'):
                self.assertFalse(sandbox._verification_current(saved, info))
            self.assertFalse(sandbox._verification_current(saved, {**info, 'version': '29.1.1'}))
            sandbox._record_verification('docker', saved, info, False)
            self.assertFalse(sandbox._verification_current(
                sandbox._read_json(sandbox._profile_path('docker')), info))

    def test_worker_deadline_bounds_and_normal_exit(self):
        short = sandbox._bounded_command(['/usr/bin/true'], 1)
        slow = sandbox._bounded_command([sys.executable, '-c', 'import time; time.sleep(10)'], 1)
        self.assertEqual(subprocess.run(short, timeout=4, check=False).returncode, 0)
        self.assertEqual(subprocess.run(slow, timeout=4, check=False).returncode, -signal.SIGKILL)
        for seconds in (0, True, 7200 + sandbox.PROXY_STARTUP_GRACE + 1):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                sandbox._bounded_command(['true'], seconds)

    def test_state_directory_rejects_a_symlink_in_the_forge_path(self):
        with tempfile.TemporaryDirectory() as state, tempfile.TemporaryDirectory() as target, \
                patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            forge = Path(state) / 'forge-design'
            forge.mkdir()
            (forge / 'website-replication').symlink_to(target, target_is_directory=True)
            with self.assertRaises(PermissionError):
                sandbox._state_dir()

    def test_new_run_creates_and_cleans_its_workspace_on_a_fresh_install(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            run_id, work = sandbox._new_run('docker', 'unit-')
            root = sandbox._state_dir()
            record = root / 'runs' / f'{run_id}.json'
            try:
                self.assertEqual(work, root / 'work' / run_id)
                self.assertTrue(work.is_dir())
                run = sandbox._read_json(record)
                self.assertEqual(run['run_id'], run_id)
                self.assertTrue(Path(run['short_dir']).is_dir())
            finally:
                sandbox._remove_run_files(run_id)
            self.assertFalse(record.exists())
            self.assertFalse(work.exists())
            self.assertTrue((root / 'runs').is_dir())
            self.assertTrue((root / 'work').is_dir())

    def test_run_cleanup_removes_the_recorded_evidence_stage_only(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_STATE_HOME': folder}):
            parent = Path(folder).resolve() / 'project'
            parent.mkdir()
            run_id, work = sandbox._new_run('docker', 'unit-', evidence_parent=parent)
            try:
                stage = sandbox._stage_path(parent, run_id)
                stage.mkdir(mode=0o700)
                (stage / 'manifest.json').write_text('{}')
                output = parent / 'finished-capture'
                output.mkdir()
            finally:
                sandbox._remove_run_files(run_id)
            self.assertFalse(stage.exists())
            self.assertFalse(work.exists())
            self.assertTrue(output.is_dir())

    def test_run_cleanup_preserves_non_stage_data_and_keeps_the_recovery_record_on_failure(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_STATE_HOME': folder}):
            parent = Path(folder).resolve()
            run_id, work = sandbox._new_run('docker', 'unit-', evidence_parent=parent)
            stage = sandbox._stage_path(parent, run_id)
            record = sandbox._state_dir() / 'runs' / f'{run_id}.json'
            short_dir = Path(sandbox._read_json(record)['short_dir'])
            output = parent / 'finished-capture'
            output.mkdir()
            try:
                stage.symlink_to(output, target_is_directory=True)
                with self.assertRaisesRegex(RuntimeError, 'unsafe Forge directory'):
                    sandbox._remove_run_files(run_id)
                self.assertTrue(record.exists())
                self.assertTrue(output.is_dir())
                self.assertFalse(short_dir.exists())
                self.assertFalse(work.exists())
            finally:
                stage.unlink(missing_ok=True)
                sandbox._remove_run_files(run_id)

    def test_capture_requires_successful_doctor_before_creating_run(self):
        info = {'eligible': True, 'mode': 'docker-rootful', 'version': '29.1.0'}
        profile = {'runtime': 'docker', 'image_id': 'sha256:' + 'a' * 64,
                   'base_digest': 'mcr.microsoft.com/playwright/python@sha256:' + 'b' * 64}
        args = SimpleNamespace(fixture=None, side='source', url='https://example.com/',
                               spec=None, out='unused', memory_mib=2500, deadline=10)

        with patch.object(sandbox, '_recover_orphans'), \
                patch.object(sandbox, '_choose_runtime', return_value=('docker', info)), \
                patch.object(sandbox, '_profile', return_value=(profile, {'image': True})), \
                patch.object(sandbox, '_new_run') as new_run:
            with self.assertRaisesRegex(RuntimeError, 'successful `doctor` record'):
                sandbox._capture_run(args)

        new_run.assert_not_called()

    def test_live_source_without_independent_egress_stays_blocked(self):
        args = SimpleNamespace(fixture=None, side='source', url='https://docs.example/',
                               allow_origin=['https://cdn.example'])
        with patch.object(sandbox, '_recover_orphans'), \
                patch.object(sandbox, '_choose_runtime', return_value=('docker', {'eligible': True})), \
                patch.object(sandbox, '_profile', return_value=({'image_id': 'locked'}, {'image': True})), \
                patch.object(sandbox, '_verification_current', return_value=True), \
                patch.object(sandbox, '_new_run') as new_run:
            with self.assertRaisesRegex(RuntimeError, 'independently enforced'):
                sandbox._capture_run(args)
            new_run.assert_not_called()

    def test_source_proxy_uses_no_network_and_a_read_only_broker_socket_mount(self):
        allowed = ('https://docs.example', 'https://cdn.example')
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(sandbox, '_create', return_value=('fixture', {})) as create, \
                patch.object(sandbox, '_start', return_value=subprocess.CompletedProcess([], 0)), \
                patch.object(sandbox, '_create_proxy_volume', return_value=sandbox._proxy_volume_name('fixture')), \
                patch.object(sandbox, '_run', return_value=subprocess.CompletedProcess([], 0)):
            work = Path(folder)
            broker = work / 'broker'
            broker.mkdir()
            sandbox._start_proxy('docker', 'fixture', work, {}, 'source',
                                 allowed_origins=allowed, broker_dir=broker)
        call = create.call_args.args
        self.assertEqual(call[2:5], ('proxy', {}, 'none'))
        self.assertIn((broker, '/run/forge-source-broker', True), call[8])
        self.assertTrue(all(readonly for _, _, readonly in call[8]))
        self.assertEqual(create.call_args.kwargs['proxy_volume'], sandbox._proxy_volume_name('fixture'))
        self.assertEqual(call[10][-6:], [
            '--broker-socket', '/run/forge-source-broker/egress.sock',
            '--source-origin', allowed[0], '--source-origin', allowed[1],
        ])

    def test_doctor_cannot_attest_source_without_namespace_and_broker_proof(self):
        info = {'eligible': True, 'mode': 'docker-rootful', 'version': '29.1.0'}
        profile = {'runtime': 'docker', 'image_id': 'fixture'}
        with patch.object(sandbox, '_recover_orphans'), \
                patch.object(sandbox, '_choose_runtime', return_value=('docker', info)), \
                patch.object(sandbox, '_profile', return_value=(profile, {'image': True})), \
                patch.object(sandbox, '_run_doctor', return_value={'checks': {'browser': True}}), \
                patch.object(sandbox, '_record_verification') as attest:
            report = sandbox.doctor('docker')
        self.assertEqual(report['status'], 'BLOCKED')
        self.assertFalse(report['source_capture']['supported'])
        self.assertFalse(report['checks']['proxy.source_broker_scope'])
        self.assertFalse(attest.call_args.args[3])

    def test_observation_spec_stays_inside_project_and_rejects_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            project, home = root / 'project', root / 'home'
            project.mkdir()
            home.mkdir()
            spec = project / 'spec.json'
            spec.write_text('{"cases":[]}', encoding='utf-8')
            outside = home / 'secrets.json'
            outside.write_text('{}', encoding='utf-8')
            symlink = project / 'linked.json'
            hardlink = project / 'hardlinked.json'
            with patch.object(Path, 'cwd', return_value=project), patch.object(Path, 'home', return_value=home):
                self.assertEqual(sandbox._project_spec(str(spec)), spec)
                with self.assertRaisesRegex(ValueError, 'inside the current project'):
                    sandbox._project_spec(str(outside))
                symlink.symlink_to(outside)
                with self.assertRaisesRegex(ValueError, 'symlinks'):
                    sandbox._project_spec(str(symlink))
                symlink.unlink()
                os.link(spec, hardlink)
                with self.assertRaisesRegex(ValueError, 'single-link'):
                    sandbox._project_spec(str(hardlink))

    def test_probe_failure_preserves_real_check_details_instead_of_hiding_them(self):
        result = subprocess.CompletedProcess([], 2, '{"checks":{"chromium_sandbox_works":false}}\n', '')
        report = sandbox._probe_output(result)
        self.assertFalse(report['checks']['chromium_sandbox_works'])
        self.assertEqual(report['exit_code'], 2)

    def test_probe_requires_successful_exit_and_every_explicit_boolean(self):
        self.assertTrue(sandbox._probe_passed({'exit_code': 0, 'checks': {'one': True}}, 'one'))
        self.assertFalse(sandbox._probe_passed({'exit_code': 0, 'checks': {'one': True}}, 'one', 'two'))
        self.assertFalse(sandbox._probe_passed({'exit_code': 2, 'checks': {'one': True}}, 'one'))
        self.assertFalse(sandbox._probe_passed({'exit_code': 0, 'checks': {'one': 1}}, 'one'))

    def test_capture_failure_reports_only_bounded_worker_errors(self):
        logs = subprocess.CompletedProcess([], 0, 'unrelated output\n',
            'Forge capture error desktop: navigation to https://fixture.invalid/?private=fixture failed\n'
            'Forge capture error mobile: Navigation failed: 403\n')
        with patch.object(sandbox, '_run', return_value=logs):
            error = sandbox._worker_error('docker', 'fixture', 2)
        self.assertIn('Browser sandbox exited with status 2', error)
        self.assertIn('navigation to <url> failed', error)
        self.assertIn('Navigation failed: 403', error)
        self.assertNotIn('private=fixture', error)
        self.assertNotIn('unrelated output', error)

    def test_host_rejects_evidence_over_the_size_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'capture'
            root.mkdir()
            (root / 'manifest.json').write_text('{}')
            (root / 'large.bin').write_bytes(b'\0' * (1024 * 1024 + 1))
            with patch.object(sandbox, 'EVIDENCE_LIMIT_MIB', 1), \
                    self.assertRaisesRegex(ValueError, 'Evidence exceeded'):
                sandbox._validate_evidence(root)

    def test_ipv6_route_probe_allows_loopback_but_rejects_external_routes(self):
        reject_default = '0' * 32 + ' 00 ' + '0' * 32 + ' 00 ' + '0' * 32 + ' ffffffff 00000001 00000000 00200200 lo'
        loopback = '0' * 31 + '1' + ' 80 ' + '0' * 32 + ' 00 ' + '0' * 32 + ' 00000000 00000002 00000000 80200001 lo'
        external_default = '0' * 32 + ' 00 ' + '0' * 32 + ' 00 ' + '0' * 32 + ' 00000000 00000000 00000000 00000000 eth0'
        self.assertTrue(sandbox_probe.no_external_ipv6_routes(f'{reject_default}\n{loopback}'))
        self.assertFalse(sandbox_probe.no_external_ipv6_routes(external_default))
        self.assertFalse(sandbox_probe.no_external_ipv6_routes('malformed'))

    @patch('sandbox.subprocess.run')
    def test_cleanup_requires_one_explicit_safe_run_id(self, run):
        report = sandbox.cleanup('docker')
        self.assertEqual(report['status'], 'BLOCKED')
        run.assert_not_called()

    def test_child_environment_is_allowlisted(self):
        with patch.dict(os.environ, {'PATH': '/usr/bin', 'LANG': 'en_US.UTF-8',
                                     'TMPDIR': '/tmp', 'AWS_SECRET_ACCESS_KEY': 'secret',
                                     'GITHUB_TOKEN': 'token', 'HOME': '/home/test'}, clear=True):
            self.assertEqual(sandbox.child_environment(), {'PATH': '/usr/bin', 'LANG': 'en_US.UTF-8', 'TMPDIR': '/tmp'})


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.container_id = 'a' * 64
        self.run_id = 'unit-test-01'
        self.labels = {sandbox.MANAGED_LABEL: sandbox.MANAGED_VALUE,
                       sandbox.PROFILE_LABEL: sandbox.PROFILE_VALUE,
                       sandbox.RUN_LABEL: self.run_id,
                       sandbox.COMPONENT_LABEL: 'browser'}

    def _fake_runtime(self, labels=None):
        labels = self.labels if labels is None else labels

        def run(argv, **kwargs):
            if argv[1] == 'context':
                return subprocess.CompletedProcess([], 0, '"unix:///var/run/docker.sock"', '')
            if argv[1] == 'ps':
                return subprocess.CompletedProcess([], 0, self.container_id + '\n', '')
            if argv[1] == 'inspect':
                return subprocess.CompletedProcess([], 0, json.dumps([{
                    'Id': self.container_id, 'Name': f'/forge-v51-{self.run_id}-browser',
                    'Config': {'Labels': labels}, 'State': {'Status': 'exited'},
                }]), '')
            if argv[1] == 'rm':
                return subprocess.CompletedProcess([], 0, self.container_id + '\n', '')
            if argv[1:3] == ['volume', 'ls']:
                return subprocess.CompletedProcess([], 0, '', '')
            self.fail(f'unexpected runtime command: {argv}')

        return run

    @patch('sandbox.shutil.which', return_value='/usr/bin/docker')
    @patch('sandbox.subprocess.run')
    def test_cleanup_removes_only_forge_labelled_run_resources(self, run, _which):
        run.side_effect = self._fake_runtime()
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            report = sandbox.cleanup('docker', self.run_id)

        self.assertEqual(report['status'], 'CLEANED')
        self.assertEqual(report['removed'], [self.container_id])
        commands = [call.args[0] for call in run.call_args_list]
        ps = next(args for args in commands if args[1] == 'ps')
        self.assertIn(f'label={sandbox.MANAGED_LABEL}={sandbox.MANAGED_VALUE}', ps)
        self.assertIn(f'label={sandbox.PROFILE_LABEL}={sandbox.PROFILE_VALUE}', ps)
        self.assertIn(f'label={sandbox.RUN_LABEL}={self.run_id}', ps)
        self.assertEqual([args for args in commands if args[1] == 'rm'],
                         [['/usr/bin/docker', 'rm', self.container_id]])
        self.assertFalse(any('prune' in args for args in commands))

    @patch('sandbox.shutil.which', return_value='/usr/bin/docker')
    @patch('sandbox.subprocess.run')
    def test_cleanup_checks_volume_ownership_before_removing(self, run, _which):
        name = sandbox._proxy_volume_name(self.run_id)
        volume_labels = sandbox._proxy_volume_labels(self.run_id)
        data = {'Name': name, 'Driver': 'local', 'Scope': 'local', 'Labels': volume_labels}
        fallback = self._fake_runtime()

        def runtime(argv, **kwargs):
            if argv[1:3] == ['volume', 'ls']:
                return subprocess.CompletedProcess([], 0, f'unrelated-volume\n{name}\n', '')
            if argv[1:3] == ['volume', 'inspect']:
                return subprocess.CompletedProcess([], 0, json.dumps(data), '')
            if argv[1:3] == ['volume', 'rm']:
                return subprocess.CompletedProcess([], 0, name + '\n', '')
            return fallback(argv, **kwargs)

        run.side_effect = runtime
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            data['Labels'] = {**volume_labels, sandbox.COMPONENT_LABEL: 'foreign'}
            report = sandbox.cleanup('docker', self.run_id)
            self.assertEqual(report['status'], 'BLOCKED')
            self.assertFalse(any(call.args[0][1:3] == ['volume', 'rm'] for call in run.call_args_list))

            run.reset_mock()
            data['Labels'] = volume_labels
            report = sandbox.cleanup('docker', self.run_id)
            self.assertEqual(report['removed'], [self.container_id, name])
            deletes = [call.args[0][1:] for call in run.call_args_list
                       if 'rm' in call.args[0]]
            self.assertEqual(deletes, [['rm', self.container_id], ['volume', 'rm', name]])

    @patch('sandbox.shutil.which', return_value='/usr/bin/docker')
    @patch('sandbox.subprocess.run')
    def test_cleanup_keeps_resources_with_foreign_labels(self, run, _which):
        labels = {**self.labels, sandbox.MANAGED_LABEL: 'other-project'}
        run.side_effect = self._fake_runtime(labels)
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            report = sandbox.cleanup('docker', self.run_id)

        self.assertEqual(report['status'], 'NOOP')
        self.assertEqual(report['removed'], [])
        self.assertFalse(any(call.args[0][1] == 'rm' for call in run.call_args_list))

    @patch('sandbox.shutil.which', return_value='/usr/bin/docker')
    @patch('sandbox.subprocess.run')
    def test_invalid_run_id_never_reaches_runtime(self, run, _which):
        report = sandbox.cleanup('docker', '../all')
        self.assertEqual(report['status'], 'BLOCKED')
        run.assert_not_called()

    @patch('sandbox.subprocess.run')
    def test_cleanup_refuses_a_runtime_different_from_the_recorded_owner(self, run):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            sandbox._write_json(sandbox._state_dir() / 'runs' / f'{self.run_id}.json',
                                {'run_id': self.run_id, 'runtime': 'docker'})
            report = sandbox.cleanup('podman', self.run_id)

        self.assertEqual(report['status'], 'BLOCKED')
        self.assertIn('belongs to docker', report['reason'])
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
