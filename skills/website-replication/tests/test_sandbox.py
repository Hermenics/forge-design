import json
import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import sandbox
import sandbox_probe


class RuntimeTests(unittest.TestCase):
    def test_chromium_seccomp_keeps_default_deny_and_sandbox_namespace_syscalls(self):
        profile = json.loads((sandbox.ENGINE / 'seccomp-chromium.json').read_text())
        self.assertEqual(profile['defaultAction'], 'SCMP_ACT_ERRNO')
        chroot_rules = [rule for rule in profile['syscalls'] if 'chroot' in rule.get('names', [])]
        self.assertEqual(len(chroot_rules), 1)
        self.assertEqual(chroot_rules[0]['action'], 'SCMP_ACT_ALLOW')
        self.assertEqual(chroot_rules[0].get('includes'), {})
        self.assertTrue(any('unshare' in rule.get('names', []) and rule['action'] == 'SCMP_ACT_ALLOW'
                            for rule in profile['syscalls']))
        self.assertTrue(any({'clone', 'clone3', 'unshare'} <= set(rule.get('names', []))
                            and rule['action'] == 'SCMP_ACT_ALLOW'
                            for rule in profile['syscalls']))

    def test_seccomp_inspection_accepts_docker_inline_json_and_podman_path_only(self):
        profile = json.loads((sandbox.ENGINE / 'seccomp-chromium.json').read_text())
        docker_option = 'seccomp=' + json.dumps(profile, separators=(',', ':'))
        podman_option = 'seccomp=' + str(sandbox.ENGINE / 'seccomp-chromium.json')
        self.assertTrue(sandbox._seccomp_profile_matches('docker', docker_option))
        self.assertTrue(sandbox._seccomp_profile_matches('podman', podman_option))
        self.assertFalse(sandbox._seccomp_profile_matches('podman', docker_option))
        self.assertFalse(sandbox._seccomp_profile_matches('docker', 'seccomp=unconfined'))

    def test_docker_requires_local_engine_seccomp_lsm_and_cgroup_v2(self):
        info = {
            'SecurityOptions': ['name=seccomp,profile=default', 'name=apparmor'],
            'CgroupVersion': '2',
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

    def test_root_user_cannot_manage_capture_runtime(self):
        with patch.object(sandbox, 'UID', 0), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/docker'):
            report = sandbox._runtime_info('docker')

        self.assertFalse(report['eligible'])
        self.assertEqual(report['mode'], 'root-user')

    def test_eligible_rootless_podman_precedes_an_existing_docker_profile(self):
        path = {'podman': Path('/missing/podman-profile'), 'docker': Path('/locked/docker-profile')}
        with patch.object(sandbox.shutil, 'which', return_value='/usr/bin/runtime'), \
                patch.object(sandbox, '_runtime_info', side_effect=lambda name: {
                    'runtime': name, 'eligible': name == 'podman', 'mode': f'{name}-mode'}), \
                patch.object(sandbox, '_profile_path', side_effect=lambda name: path[name]):
            runtime, info = sandbox._choose_runtime()

        self.assertEqual(runtime, 'podman')
        self.assertTrue(info['eligible'])

    def test_podman_must_be_rootless_with_required_kernel_controls(self):
        info = {'host': {'security': {'rootless': True, 'seccompEnabled': True, 'apparmorEnabled': True},
                         'cgroupVersion': 'v2'}}

        def run(runtime, args, **kwargs):
            if args[0] == 'info':
                return subprocess.CompletedProcess([], 0, json.dumps(info), '')
            return subprocess.CompletedProcess([], 0, '5.0.0', '')

        with patch.object(sandbox, '_run', side_effect=run), patch.object(sandbox.shutil, 'which', return_value='/usr/bin/podman'):
            report = sandbox._runtime_info('podman')

        self.assertTrue(report['eligible'])
        self.assertEqual(report['mode'], 'podman-rootless')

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
            self.assertFalse(sandbox._verification_current(saved, {**info, 'version': '29.1.1'}))
            sandbox._record_verification('docker', saved, info, False)
            self.assertFalse(sandbox._verification_current(
                sandbox._read_json(sandbox._profile_path('docker')), info))

    def test_state_directory_rejects_a_symlink_in_the_forge_path(self):
        with tempfile.TemporaryDirectory() as state, tempfile.TemporaryDirectory() as target, \
                patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            forge = Path(state) / 'forge-design'
            forge.mkdir()
            (forge / 'website-replication').symlink_to(target, target_is_directory=True)
            with self.assertRaises(PermissionError):
                sandbox._state_dir()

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

    def test_observation_spec_stays_inside_project_and_rejects_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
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
            if argv[1] == 'ps':
                return subprocess.CompletedProcess([], 0, self.container_id + '\n', '')
            if argv[1] == 'inspect':
                return subprocess.CompletedProcess([], 0, json.dumps([{
                    'Id': self.container_id, 'Name': f'/forge-v51-{self.run_id}-browser',
                    'Config': {'Labels': labels}, 'State': {'Status': 'exited'},
                }]), '')
            if argv[1] == 'rm':
                return subprocess.CompletedProcess([], 0, self.container_id + '\n', '')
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
