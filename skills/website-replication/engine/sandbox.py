"""Per-run container isolation for Website Replication captures."""
from __future__ import annotations

import ctypes
import hashlib
import http.server
import json
import os
import platform
import re
import shutil
import signal
import socket
import socketserver
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from preview_relay import PreviewRelay
from sandbox_probe import ISOLATION_CHECKS

MANAGED_LABEL = 'io.forge.design.managed'
MANAGED_VALUE = 'true'
PROFILE_LABEL = 'io.forge.design.profile'
PROFILE_VALUE = 'v5.1'
RUN_LABEL = 'io.forge.design.run-id'
COMPONENT_LABEL = 'io.forge.design.component'
RUNTIMES = ('podman', 'docker')
BASE_IMAGE = 'mcr.microsoft.com/playwright/python:v1.57.0-noble'
IMAGE_TAG = 'forge-design/website-replication:v5.1'
ENGINE = Path(__file__).resolve().parent
UID = os.getuid() if hasattr(os, 'getuid') else 1000
GID = os.getgid() if hasattr(os, 'getgid') else 1000
MEMORY_MAX_MIB = 8192
CPU_LIMIT = 2
PID_LIMIT = 256
EVIDENCE_LIMIT_MIB = 768
EVIDENCE_LIMIT_BYTES = EVIDENCE_LIMIT_MIB * 1024**2
EVIDENCE_MAX_FILES = 20_000
EVIDENCE_MAX_ENTRIES = 24_000
EVIDENCE_MAX_DEPTH = 32
EVIDENCE_MAGIC = b'FORGE-EVIDENCE/1\n'
# Darwin aliases /tmp to /private/tmp. Keep the strict no-symlinks check
# on cleanup by creating the offline test workspaces at the canonical path.
SHORT_ROOT = Path('/private/tmp') if sys.platform == 'darwin' else Path('/tmp')
AT_FDCWD = -100
RENAME_NOREPLACE = 1
MAX_SPEC_BYTES = 1024 * 1024
PROBE_DEADLINE = 90
PROXY_STARTUP_GRACE = 90
PROXY_SOCKET_MOUNT = '/run/forge-proxy'
PROXY_SOCKET_PATH = PROXY_SOCKET_MOUNT + '/proxy.sock'
PROXY_SOCKET_BYTES = 2 * 1024**2
PROXY_SOCKET_INODES = 32
PROXY_STORAGE_CHECKS = ('proxy.replica_storage_quota', 'proxy.source_storage_quota',
                        'proxy.replica_socket_read_only', 'proxy.source_socket_read_only',
                        'proxy.replica_audit_read', 'proxy.source_audit_read')
SOURCE_EGRESS_BLOCKED = 'No independently enforced and verified egress boundary for the source proxy.'
SOURCE_EGRESS_PROFILE = 'networkless-proxy-and-scoped-broker-v1'
SOURCE_PROBE_ORIGIN = 'https://www.iana.org'
SOURCE_PROBE_URL = SOURCE_PROBE_ORIGIN + '/help/example-domains'
SOURCE_EGRESS_CHECKS = ('proxy.source_namespace', 'proxy.source_broker_scope', 'proxy.authorized_public_https',
                        'proxy.browser_direct_egress_blocked', 'proxy.forbidden_destinations_blocked')
_RESOURCE_ID = re.compile(r'[0-9a-fA-F]{12,64}', re.ASCII)
_RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', re.ASCII)
_CHILD_ENV = ('PATH', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TMPDIR', 'TMP', 'TEMP', 'PLAYWRIGHT_BROWSERS_PATH')


def child_environment() -> dict[str, str]:
    """Retained for callers; capture containers use a stricter fixed environment."""
    return {key: os.environ[key] for key in _CHILD_ENV if key in os.environ}


def _state_dir() -> Path:
    base = Path(os.environ.get('XDG_STATE_HOME') or (Path.home() / '.local' / 'state'))
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = base.resolve(strict=True)
    forge = base / 'forge-design'
    replication = forge / 'website-replication'
    root = replication / 'sandbox'
    for directory in (forge, replication, root, root / 'runs', root / 'work'):
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != UID:
            raise PermissionError('Forge sandbox state directory must be a real directory owned by this user')
        if info.st_mode & 0o077:
            directory.chmod(0o700)
    return root


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + os.urandom(6).hex() + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _read_json(path: Path) -> dict:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != UID or info.st_mode & 0o077:
        raise ValueError(f'Unsafe Forge sandbox state file: {path.name}')
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError(f'Invalid Forge sandbox state file: {path.name}')
    return value


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _source_hash(base_digest: str) -> str:
    h = hashlib.sha256()
    for path in (ENGINE / 'Dockerfile.sandbox', ENGINE / 'requirements.txt', ENGINE / 'seccomp-chromium.json'):
        h.update(path.name.encode())
        h.update(b'\0')
        h.update(path.read_bytes())
        h.update(b'\0')
    h.update(base_digest.encode())
    return h.hexdigest()


def _profile_path(runtime: str) -> Path:
    return _state_dir() / f'profile-{runtime}.json'


def _run(runtime: str, args: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    executable = shutil.which(runtime)
    if not executable:
        raise FileNotFoundError(f'{runtime} is not installed')
    return subprocess.run([executable, *args], capture_output=True, text=True, timeout=timeout, check=False)


def _local_runtime_endpoint(runtime: str) -> str:
    if runtime == 'podman':
        if os.environ.get('CONTAINER_HOST') or os.environ.get('CONTAINER_CONNECTION'):
            raise ValueError('Remote Podman connections are not supported.')
        return 'local'
    endpoint = None if os.environ.get('DOCKER_CONTEXT') else os.environ.get('DOCKER_HOST')
    if not endpoint:
        context = _run(runtime, ['context', 'inspect', '--format', '{{json .Endpoints.docker.Host}}'])
        if context.returncode:
            raise ValueError('Docker context is unavailable.')
        endpoint = json.loads(context.stdout.strip())
    if not isinstance(endpoint, str) or not endpoint.startswith('unix:///'):
        raise ValueError('Remote Docker contexts are not supported.')
    return endpoint


def _runtime_info(runtime: str) -> dict:
    if platform.system() != 'Linux':
        return {'runtime': runtime, 'mode': 'unsupported-platform', 'eligible': False,
                'reason': 'Only Linux is currently eligible; macOS and Windows are not homologated.'}
    if UID == 0:
        return {'runtime': runtime, 'mode': 'root-user', 'eligible': False,
                'reason': 'Forge Sandbox must be managed by a non-root user.'}
    if not shutil.which(runtime):
        return {'runtime': runtime, 'mode': 'unavailable', 'eligible': False, 'reason': f'{runtime} is not installed.'}
    try:
        endpoint = _local_runtime_endpoint(runtime)
        if runtime == 'docker':
            info = _run(runtime, ['info', '--format', '{{json .}}'])
            version = _run(runtime, ['version', '--format', '{{.Server.Version}}'])
            if info.returncode or version.returncode:
                return {'runtime': runtime, 'mode': 'unreachable', 'eligible': False,
                        'reason': 'Docker daemon or local context is unavailable.'}
            data = json.loads(info.stdout)
            security = data.get('SecurityOptions') or []
            rootless = any('rootless' in str(item).lower() for item in security)
            seccomp = any('seccomp' in str(item).lower() and 'unconfined' not in str(item).lower() for item in security)
            lsm = any(('apparmor' in str(item).lower() or 'selinux' in str(item).lower()) for item in security)
            cgroup_v2 = str(data.get('CgroupVersion', '')) == '2'
            daemon_id = data.get('ID')
            reasons = []
            if rootless:
                reasons.append('Rootless Docker is not homologated for socket ownership and quotas; use a validated local rootful Docker profile.')
            if not seccomp:
                reasons.append('Docker default seccomp is unavailable or disabled.')
            if not lsm:
                reasons.append('No active AppArmor or SELinux profile was reported.')
            if not cgroup_v2:
                reasons.append('cgroup v2 is required for verified hard resource limits.')
            if not daemon_id:
                reasons.append('Docker daemon identity was not reported.')
            return {'runtime': runtime, 'mode': 'docker-rootless' if rootless else 'docker-rootful',
                    'version': version.stdout.strip(), 'rootless': rootless, 'seccomp': seccomp,
                    'lsm': lsm, 'cgroup_v2': cgroup_v2, 'local_endpoint': True,
                    'endpoint': endpoint, 'runtime_identity': daemon_id,
                    'eligible': not reasons, 'reason': '; '.join(reasons) if reasons else ''}
        info = _run(runtime, ['info', '--format', 'json'])
        version = _run(runtime, ['version', '--format', '{{.Client.Version}}'])
        if info.returncode or version.returncode:
            return {'runtime': runtime, 'mode': 'unreachable', 'eligible': False,
                    'reason': 'Podman service is unavailable.'}
        data = json.loads(info.stdout)
        host = data.get('host') or {}
        security = host.get('security') or {}
        rootless = security.get('rootless') is True
        seccomp = security.get('seccompEnabled') is True
        cgroup_v2 = str(host.get('cgroupVersion', '')) == 'v2'
        lsm = bool(security.get('apparmorEnabled') or security.get('selinuxEnabled'))
        reasons = ['Verified proxy storage quotas require a local Docker tmpfs volume.']
        if not rootless:
            reasons.append('Podman must run rootless.')
        if not seccomp:
            reasons.append('Podman seccomp is unavailable or disabled.')
        if not cgroup_v2:
            reasons.append('cgroup v2 is required for verified hard resource limits.')
        if not lsm:
            reasons.append('No active AppArmor or SELinux profile was reported.')
        if host.get('serviceIsRemote') is True:
            reasons.append('Remote Podman connections are not supported.')
        return {'runtime': runtime, 'mode': 'podman-rootless' if rootless else 'podman-rootful',
                'version': version.stdout.strip(), 'rootless': rootless, 'seccomp': seccomp,
                'lsm': lsm, 'cgroup_v2': cgroup_v2, 'local_endpoint': host.get('serviceIsRemote') is not True,
                'endpoint': endpoint, 'runtime_identity': (data.get('store') or {}).get('graphRoot'),
                'eligible': not reasons, 'reason': '; '.join(reasons) if reasons else ''}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, TypeError, ValueError, KeyError) as exc:
        return {'runtime': runtime, 'mode': 'unknown', 'eligible': False, 'reason': str(exc)[:300]}


def _choose_runtime(requested: str | None = None) -> tuple[str | None, dict]:
    if requested is not None:
        if requested not in RUNTIMES:
            raise ValueError('Runtime must be podman or docker')
        return requested, _runtime_info(requested)
    if platform.system() != 'Linux':
        return None, _runtime_info('none')
    unavailable = []
    for runtime in RUNTIMES:
        if not shutil.which(runtime):
            continue
        info = _runtime_info(runtime)
        if info.get('eligible'):
            return runtime, info
        unavailable.append((runtime, info))
    for runtime, info in unavailable:
        if _profile_path(runtime).is_file():
            return runtime, info
    return None, {'runtime': 'none', 'mode': 'no-eligible-runtime', 'eligible': False,
                  'reason': 'No eligible local Linux container runtime was found.'}


def _image_inspect(runtime: str, image: str) -> dict:
    result = _run(runtime, ['image', 'inspect', '--format', '{{json .}}', image])
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or 'Sandbox image is unavailable')
    value = json.loads(result.stdout)
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    if not isinstance(value, dict):
        raise ValueError('Runtime returned invalid image inspection data')
    return value


def _image_id(data: dict) -> str:
    value = data.get('Id') or data.get('ID')
    if not isinstance(value, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', value):
        raise ValueError('Runtime returned an invalid sandbox image ID')
    return value


def _profile(runtime: str) -> tuple[dict | None, dict]:
    try:
        profile = _read_json(_profile_path(runtime))
        image = _image_inspect(runtime, profile['image_id'])
        labels = (image.get('Config') or {}).get('Labels') or image.get('Labels') or {}
        image_id = _image_id(image)
        requirements_hash = _sha(ENGINE / 'requirements.txt')
        base_digest = profile.get('base_digest', '')
        base_image = profile.get('base_image', '')
        if not re.fullmatch(r'mcr\.microsoft\.com/playwright/python@sha256:[0-9a-f]{64}', base_digest):
            raise ValueError('Sandbox profile has no immutable Playwright base digest')
        source_hash = _source_hash(base_digest)
        checks = {
            'image_id_matches_lock': image_id == profile.get('image_id'),
            'profile_label': labels.get(PROFILE_LABEL) == PROFILE_VALUE,
            'requirements_hash': labels.get('io.forge.design.requirements-sha256') == requirements_hash == profile.get('requirements_sha256'),
            'build_inputs_match': source_hash == profile.get('source_sha256'),
            'base_digest_recorded': base_image == base_digest and bool(re.fullmatch(r'mcr\.microsoft\.com/playwright/python@sha256:[0-9a-f]{64}', base_digest)),
        }
        return profile, checks
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return None, {'image_integrity': False, 'reason': str(exc)[:300]}


def _engine_hash() -> str:
    files = sorted((*ENGINE.glob('*.py'), *ENGINE.glob('*.js'), ENGINE / 'seccomp-chromium.json'))
    digest = hashlib.sha256()
    for path in files:
        digest.update(f'{path.name}\0{_sha(path)}\0'.encode())
    return digest.hexdigest()


def _verification(runtime: str, profile: dict, info: dict) -> dict:
    return {'runtime': runtime, 'mode': info.get('mode'), 'version': info.get('version'),
            'endpoint': info.get('endpoint'), 'runtime_identity': info.get('runtime_identity'),
            'kernel': platform.release(), 'image_id': profile.get('image_id'),
            'base_digest': profile.get('base_digest'), 'engine_sha256': _engine_hash(),
            'source_egress': SOURCE_EGRESS_PROFILE, 'proxy_storage': 'docker-tmpfs-v1'}


def _verification_current(profile: dict, info: dict) -> bool:
    return (profile.get('verified') is True
            and profile.get('verification') == _verification(profile.get('runtime'), profile, info))


def _record_verification(runtime: str, profile: dict, info: dict, verified: bool,
                         observation: dict | None = None) -> None:
    record = dict(profile)
    record['verified'] = bool(verified)
    record['verification'] = (observation or _verification(runtime, profile, info)) if verified else {}
    _write_json(_profile_path(runtime), record)


def _container_inspect(runtime: str, resource_id: str) -> dict:
    result = _run(runtime, ['inspect', '--format', '{{json .}}', resource_id])
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or 'Container inspect failed')
    value = json.loads(result.stdout)
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    if not isinstance(value, dict):
        raise ValueError('Runtime returned invalid container inspection data')
    return value


def _mount(source: Path, target: str, readonly: bool) -> list[str]:
    path = str(source.resolve(strict=True))
    if ',' in path:
        raise ValueError('Sandbox mount paths cannot contain commas')
    value = f'type=bind,source={path},target={target}' + (',readonly' if readonly else '')
    return ['--mount', value]


def _seccomp_profile_matches(runtime: str, option: str) -> bool:
    prefix, separator, value = option.partition('=')
    if prefix.lower() != 'seccomp' or not separator:
        return False
    path = ENGINE / 'seccomp-chromium.json'
    if value == str(path.resolve()):
        return True
    if runtime != 'docker':
        return False
    try:
        return json.loads(value) == json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return False


def _bounded_command(command: list[str], deadline: int) -> list[str]:
    if type(deadline) is not int or not 1 <= deadline <= 7200 + PROXY_STARTUP_GRACE:
        raise ValueError('Invalid in-container deadline')
    return ['/usr/bin/timeout', '--signal=KILL', str(deadline), *command]


def _create_args(runtime: str, run_id: str, component: str, image: str, network: str,
                 memory_mib: int, cpus: int, pids: int, mounts: list[tuple[Path, str, bool]],
                 env: dict[str, str], command: list[str], evidence_tmpfs: bool = False,
                 deadline: int = PROBE_DEADLINE, proxy_volume: str | None = None) -> list[str]:
    name = f'forge-v51-{run_id}-{component}'
    args = ['create', '--name', name,
            '--label', f'{MANAGED_LABEL}={MANAGED_VALUE}',
            '--label', f'{PROFILE_LABEL}={PROFILE_VALUE}',
            '--label', f'{RUN_LABEL}={run_id}',
            '--label', f'{COMPONENT_LABEL}={component}',
            '--network', network,
            '--user', f'{UID}:{GID}',
            '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges:true',
            '--memory', f'{memory_mib}m', '--cpus', str(cpus), '--pids-limit', str(pids),
            '--shm-size', '256m', '--ipc', 'private', '--init',
            '--ulimit', 'nofile=256:256']
    if runtime == 'docker':
        args.extend(['--log-driver', 'local', '--log-opt', 'max-size=1m', '--log-opt', 'max-file=2'])
    else:
        args.extend(['--log-driver', 'k8s-file', '--log-opt', 'max-size=1m'])
    if runtime == 'podman':
        args.extend(['--userns', 'keep-id'])
    tmpfs = (f'/tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777' if runtime == 'podman'
             else f'/tmp:rw,nosuid,nodev,noexec,size=256m,nr_inodes=8192,uid={UID},gid={GID},mode=700')
    args.extend(['--tmpfs', tmpfs])
    if evidence_tmpfs:
        evidence = (f'/run/forge-evidence:rw,nosuid,nodev,noexec,size={EVIDENCE_LIMIT_MIB}m,mode=1777'
                    if runtime == 'podman' else
                    f'/run/forge-evidence:rw,nosuid,nodev,noexec,size={EVIDENCE_LIMIT_MIB}m,nr_inodes=24000,uid={UID},gid={GID},mode=700')
        args.extend(['--tmpfs', evidence])
    if component == 'browser':
        seccomp = str((ENGINE / 'seccomp-chromium.json').resolve(strict=True))
        args.extend(['--security-opt', f'seccomp={seccomp}'])
    for source, target, readonly in mounts:
        args.extend(_mount(source, target, readonly))
    if proxy_volume is not None:
        if runtime != 'docker' or proxy_volume != _proxy_volume_name(run_id):
            raise ValueError('Proxy storage requires the labelled per-run Docker volume')
        volume = f'type=volume,source={proxy_volume},target={PROXY_SOCKET_MOUNT},volume-nocopy'
        args.extend(['--mount', volume + (',readonly' if component == 'browser' else '')])
    for key, value in env.items():
        args.extend(['--env', f'{key}={value}'])
    executable, *argv = _bounded_command(command, deadline)
    args.extend(['--entrypoint', executable, image, *argv])
    return args


def _verify_container(runtime: str, resource_id: str, component: str, network: str,
                      image_id: str, memory_mib: int, cpus: int, pids: int,
                      mounts: list[tuple[Path, str, bool]], env: dict[str, str],
                      proxy_volume: str | None = None) -> dict:
    data = _container_inspect(runtime, resource_id)
    config = data.get('Config') or {}
    host = data.get('HostConfig') or {}
    log_config = host.get('LogConfig') or {}
    state = data.get('State') or {}
    labels = config.get('Labels') or {}
    expected_mounts = {(str(source.resolve()), target, readonly) for source, target, readonly in mounts}
    actual_mounts = set()
    volume_mounts = []
    for row in data.get('Mounts') or []:
        if row.get('Type') == 'tmpfs':
            continue
        if row.get('Type') != 'bind':
            volume_mounts.append(row)
            continue
        actual_mounts.add((row.get('Source'), row.get('Destination'), not row.get('RW', True)))
    env_rows = config.get('Env') or []
    env_map = dict(row.split('=', 1) for row in env_rows if '=' in row)
    security_opts = [str(value).lower() for value in (host.get('SecurityOpt') or [])]
    dropped_caps = [str(value).lower() for value in (host.get('CapDrop') or [])]
    actual_image = data.get('Image') or config.get('Image') or ''
    if re.fullmatch(r'[0-9a-f]{64}', str(actual_image), re.ASCII):
        actual_image = 'sha256:' + str(actual_image)
    limits = []
    for row in host.get('Ulimits') or []:
        name = str(row.get('Name', '')).lower().removeprefix('rlimit_')
        if name == 'nofile':
            limits.append(row)
    log_size = str(log_config.get('Size') or '').lower()
    checks = {
        'labels': labels.get(MANAGED_LABEL) == MANAGED_VALUE and labels.get(PROFILE_LABEL) == PROFILE_VALUE,
        'component_label': labels.get(COMPONENT_LABEL) == component,
        'image_id': actual_image == image_id,
        'non_root_user': config.get('User') == f'{UID}:{GID}',
        'network_mode': host.get('NetworkMode') == network,
        'no_published_ports': not host.get('PortBindings'),
        'read_only_root': host.get('ReadonlyRootfs') is True,
        'capabilities_dropped': (not host.get('CapAdd') and
                                 (any(value == 'all' for value in dropped_caps) if runtime == 'docker'
                                  else bool(dropped_caps))),
        'no_new_privileges': any(value in ('no-new-privileges', 'no-new-privileges:true') for value in security_opts),
        'chromium_seccomp': (any(_seccomp_profile_matches(runtime, str(value))
                                 for value in (host.get('SecurityOpt') or []))
                             if component == 'browser' else True),
        'not_privileged': host.get('Privileged') is False,
        'memory_limit': int(host.get('Memory') or 0) <= memory_mib * 1024**2 and int(host.get('Memory') or 0) > 0,
        'cpu_limit': int(host.get('NanoCpus') or 0) <= cpus * 1_000_000_000 and int(host.get('NanoCpus') or 0) > 0,
        'pid_limit': int(host.get('PidsLimit') or 0) <= pids and int(host.get('PidsLimit') or 0) > 0,
        'private_ipc': host.get('IpcMode') == 'private',
        'limited_shm': 0 < int(host.get('ShmSize') or 0) <= 256 * 1024**2,
        'file_descriptor_limit': any(row.get('Soft') == 256 and row.get('Hard') == 256 for row in limits),
        'bounded_logs': (log_config.get('Type') == 'local'
                         and (log_config.get('Config') or {}).get('max-size') == '1m'
                         and (log_config.get('Config') or {}).get('max-file') == '2') if runtime == 'docker'
                        else (log_config.get('Type') == 'k8s-file'
                              and ((log_config.get('Config') or {}).get('max-size') == '1m'
                                   or log_size in ('1mb', '1048576'))),
        'expected_mounts_only': actual_mounts == expected_mounts,
        'no_host_home_or_socket_mount': not any(
            dest in ('/home', '/root', '/var/run/docker.sock', '/run/podman/podman.sock')
            or source in ('/var/run/docker.sock', '/run/podman/podman.sock')
            for source, dest, _ in actual_mounts
        ),
        'fixed_environment': all(env_map.get(key) == value for key, value in env.items())
                             and not any(re.match(r'^(AWS_|GITHUB_|GH_|SSH_|DOCKER_|KUBECONFIG)', key) for key in env_map),
    }
    if proxy_volume is not None:
        readonly = component == 'browser'
        volume_config = [row for row in (host.get('Mounts') or []) if row.get('Type') == 'volume']
        checks['expected_proxy_volume'] = (
            len(volume_mounts) == len(volume_config) == 1
            and volume_mounts[0].get('Type') == 'volume'
            and volume_mounts[0].get('Name') == proxy_volume
            and volume_mounts[0].get('Driver') == 'local'
            and volume_mounts[0].get('Destination') == PROXY_SOCKET_MOUNT
            and volume_mounts[0].get('RW') is (not readonly)
            and volume_config[0].get('Source') == proxy_volume
            and volume_config[0].get('Target') == PROXY_SOCKET_MOUNT
            and bool(volume_config[0].get('ReadOnly')) is readonly
            and (volume_config[0].get('VolumeOptions') or {}).get('NoCopy') is True
        )
    else:
        checks['no_volume_mounts'] = not volume_mounts
    tmpfs = host.get('Tmpfs') or {}
    if component == 'proxy':
        checks['proxy_writable_storage'] = (
            runtime == 'docker' and proxy_volume is not None
            and all(readonly for _, _, readonly in actual_mounts)
            and tmpfs == {'/tmp': f'rw,nosuid,nodev,noexec,size=256m,nr_inodes=8192,uid={UID},gid={GID},mode=700'}
        )
    if component == 'browser':
        if runtime == 'podman':
            checks['bounded_tmpfs'] = all(
                path in tmpfs and all(flag in tmpfs[path] for flag in flags)
                for path, flags in (
                    ('/tmp', ('rw', 'nosuid', 'nodev', 'noexec', 'size=256m', 'mode=1777')),
                    ('/run/forge-evidence', ('rw', 'nosuid', 'nodev', 'noexec', f'size={EVIDENCE_LIMIT_MIB}m', 'mode=1777')),
                )
            )
            # Podman 4.9.3 rejects tmpfs nr_inodes, so this runtime cannot meet the evidence inode quota.
            checks['tmp_inode_quota'] = False
            checks['evidence_inode_quota'] = False
        else:
            checks['bounded_tmpfs'] = all(
                path in tmpfs and all(flag in tmpfs[path] for flag in flags)
                for path, flags in (
                    ('/tmp', ('rw', 'nosuid', 'nodev', 'noexec', 'size=256m', 'nr_inodes=8192', f'uid={UID}', f'gid={GID}', 'mode=700')),
                    ('/run/forge-evidence', ('rw', 'nosuid', 'nodev', 'noexec', f'size={EVIDENCE_LIMIT_MIB}m', 'nr_inodes=24000', f'uid={UID}', f'gid={GID}', 'mode=700')),
                )
            )
            checks['tmp_inode_quota'] = 'nr_inodes=8192' in tmpfs.get('/tmp', '')
            checks['evidence_inode_quota'] = 'nr_inodes=24000' in tmpfs.get('/run/forge-evidence', '')
        checks['evidence_tmpfs_quota'] = (f'size={EVIDENCE_LIMIT_MIB}m' in tmpfs.get('/run/forge-evidence', '')
                                          and all(flag in tmpfs.get('/run/forge-evidence', '')
                                                  for flag in ('nosuid', 'nodev', 'noexec')))
    return {'checks': checks, 'state': state.get('Status'), 'config': data}


def _container_id(output: str) -> str:
    value = output.strip().splitlines()[-1] if output.strip() else ''
    if not _RESOURCE_ID.fullmatch(value):
        raise RuntimeError('Container runtime returned an invalid container ID')
    return value


def _create(runtime: str, run_id: str, component: str, profile: dict, network: str,
            memory_mib: int, cpus: int, pids: int, mounts: list[tuple[Path, str, bool]],
            env: dict[str, str], command: list[str], evidence_tmpfs: bool = False,
            deadline: int = PROBE_DEADLINE, proxy_volume: str | None = None) -> tuple[str, dict]:
    args = _create_args(runtime, run_id, component, profile['image_id'], network, memory_mib,
                        cpus, pids, mounts, env, command, evidence_tmpfs, deadline, proxy_volume)
    result = _run(runtime, args, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:500] or f'{runtime} create failed')
    resource_id = _container_id(result.stdout)
    try:
        verified = _verify_container(runtime, resource_id, component, network, profile['image_id'],
                                     memory_mib, cpus, pids, mounts, env, proxy_volume)
        actual = verified['config'].get('Config') or {}
        entrypoint = actual.get('Entrypoint')
        executable, *argv = _bounded_command(command, deadline)
        verified['checks']['deadline_command'] = (entrypoint in ([executable], executable)
                                                  and actual.get('Cmd') == argv)
        host = verified['config'].get('HostConfig') or {}
        verified['checks']['private_pid_namespace'] = host.get('PidMode') in (None, '', 'private')
    except Exception:
        _run(runtime, ['rm', resource_id], timeout=20)
        raise
    if not all(verified['checks'].values()):
        _run(runtime, ['rm', resource_id], timeout=20)
        failed = ', '.join(key for key, ok in verified['checks'].items() if not ok)
        raise RuntimeError(f'Container profile failed runtime inspection: {failed}')
    return resource_id, verified


def _start(runtime: str, resource_id: str, attach: bool = False, timeout: int = 20) -> subprocess.CompletedProcess:
    args = ['start'] + (['--attach'] if attach else []) + [resource_id]
    return _run(runtime, args, timeout=timeout)


def _probe_output(result: subprocess.CompletedProcess) -> dict:
    rows = [line for line in result.stdout.splitlines() if line.strip().startswith('{')]
    if not rows:
        detail = (result.stderr or result.stdout or 'Container probe returned no JSON result').strip()[-500:]
        raise RuntimeError(detail)
    value = json.loads(rows[-1])
    if not isinstance(value, dict) or not isinstance(value.get('checks'), dict):
        raise ValueError('Container probe returned an invalid result')
    value['exit_code'] = result.returncode
    return value


def _probe_passed(report: dict, *required: str) -> bool:
    return report.get('exit_code') == 0 and all(report['checks'].get(key) is True for key in required)


def _resource_labels(run_id: str | None = None) -> list[str]:
    filters = [f'label={MANAGED_LABEL}={MANAGED_VALUE}', f'label={PROFILE_LABEL}={PROFILE_VALUE}']
    if run_id:
        filters.append(f'label={RUN_LABEL}={run_id}')
    return [item for value in filters for item in ('--filter', value)]


def _proxy_volume_name(run_id: str) -> str:
    return f'forge-v51-{run_id}-proxy-storage'


def _proxy_volume_labels(run_id: str) -> dict:
    return {MANAGED_LABEL: MANAGED_VALUE, PROFILE_LABEL: PROFILE_VALUE,
            RUN_LABEL: run_id, COMPONENT_LABEL: 'proxy-storage'}


def _proxy_volume_inspect(runtime: str, name: str) -> dict:
    result = _run(runtime, ['volume', 'inspect', '--format', '{{json .}}', name])
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or 'Proxy volume inspection failed')
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise ValueError('Invalid proxy volume inspection')
    return data


def _proxy_volume_owned(data: dict, run_id: str) -> bool:
    labels = data.get('Labels') or {}
    return (data.get('Name') == _proxy_volume_name(run_id)
            and data.get('Driver') == data.get('Scope') == 'local'
            and all(labels.get(key) == value for key, value in _proxy_volume_labels(run_id).items()))


def _create_proxy_volume(runtime: str, run_id: str) -> str:
    if runtime != 'docker':
        raise RuntimeError('Verified proxy storage quotas require a local Docker tmpfs volume')
    name = _proxy_volume_name(run_id)
    flags = (f'rw,nosuid,nodev,noexec,size={PROXY_SOCKET_BYTES},nr_inodes={PROXY_SOCKET_INODES},'
             f'uid={UID},gid={GID},mode=700')
    options = {'type': 'tmpfs', 'device': 'tmpfs', 'o': flags}
    args = ['volume', 'create', '--driver', 'local']
    for key, value in _proxy_volume_labels(run_id).items():
        args.extend(['--label', f'{key}={value}'])
    for key, value in options.items():
        args.extend(['--opt', f'{key}={value}'])
    result = _run(runtime, [*args, name])
    if result.returncode or result.stdout.strip() != name:
        raise RuntimeError(result.stderr.strip()[:300] or 'Proxy volume creation failed')
    data = _proxy_volume_inspect(runtime, name)
    if not _proxy_volume_owned(data, run_id) or data.get('Options') != options:
        raise RuntimeError('Proxy volume ownership or storage settings differ from the run profile')
    return name


def _remove_proxy_volume(runtime: str, run_id: str) -> str | None:
    if runtime != 'docker':
        return None
    name = _proxy_volume_name(run_id)
    listed = _run(runtime, ['volume', 'ls', *_resource_labels(run_id), '--format', '{{.Name}}'])
    if listed.returncode:
        raise RuntimeError(listed.stderr.strip()[:300] or 'Proxy volume inventory failed')
    if name not in listed.stdout.splitlines():
        return None
    if not _proxy_volume_owned(_proxy_volume_inspect(runtime, name), run_id):
        raise RuntimeError('Refusing to remove a proxy volume with unexpected owner labels')
    removed = _run(runtime, ['volume', 'rm', name])
    if removed.returncode:
        raise RuntimeError(removed.stderr.strip()[:300] or 'Proxy volume removal failed')
    return name


def _is_run_resource(data: dict, run_id: str) -> bool:
    config = data.get('Config') or {}
    labels = config.get('Labels') or {}
    component = labels.get(COMPONENT_LABEL)
    name = data.get('Name') or data.get('Names')
    if isinstance(name, list):
        name = name[0] if name else ''
    return (labels.get(MANAGED_LABEL) == MANAGED_VALUE
            and labels.get(PROFILE_LABEL) == PROFILE_VALUE
            and labels.get(RUN_LABEL) == run_id
            and component in ('browser', 'proxy')
            and isinstance(name, str)
            and name.lstrip('/') == f'forge-v51-{run_id}-{component}')


def _resources(runtime: str | None = None, run_id: str | None = None) -> tuple[str, list[dict]]:
    if run_id is not None and (not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id)):
        raise ValueError('Invalid Forge run ID')
    if runtime is None:
        state = _state_dir() / 'runs' / f'{run_id}.json' if run_id else None
        if state and state.exists():
            try:
                recorded = _read_json(state).get('runtime')
                runtime = recorded if recorded in RUNTIMES else None
            except (OSError, ValueError, json.JSONDecodeError):
                runtime = None
        if runtime is None:
            runtime = next((name for name in RUNTIMES if _profile_path(name).is_file()), None)
        if runtime is None:
            runtime = next((name for name in RUNTIMES if shutil.which(name)), None)
    if runtime not in RUNTIMES or not shutil.which(runtime):
        raise RuntimeError('Container runtime is unavailable')
    _local_runtime_endpoint(runtime)
    result = _run(runtime, ['ps', '-a', '--no-trunc', *_resource_labels(run_id), '--format', '{{.ID}}'])
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or f'{runtime} ps exited {result.returncode}')
    ids = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(ids) > 128 or len(ids) != len(set(ids)) or any(not _RESOURCE_ID.fullmatch(value) for value in ids):
        raise ValueError('Runtime returned an invalid or excessive resource ID list')
    rows = []
    for resource_id in ids:
        data = _container_inspect(runtime, resource_id)
        config, state_data = data.get('Config') or {}, data.get('State') or {}
        labels = config.get('Labels') or {}
        state = state_data.get('Status')
        actual_run = labels.get(RUN_LABEL)
        if labels.get(MANAGED_LABEL) != MANAGED_VALUE or labels.get(PROFILE_LABEL) != PROFILE_VALUE:
            continue
        if not isinstance(actual_run, str) or not _RUN_ID.fullmatch(actual_run) or (run_id and actual_run != run_id):
            continue
        if not _is_run_resource(data, actual_run):
            raise ValueError('Forge-labelled resource has an unexpected name or component; refusing cleanup')
        name = data.get('Name') or data.get('Names')
        if isinstance(name, list):
            name = name[0] if name else ''
        if not isinstance(name, str) or not isinstance(state, str):
            raise ValueError('Runtime returned invalid resource name or state')
        rows.append({'id': resource_id, 'name': name.lstrip('/')[:128], 'state': state[:40], 'run_id': actual_run,
                     'component': labels.get(COMPONENT_LABEL, 'unknown')})
    return runtime, rows


def inspect(runtime: str | None = None, run_id: str | None = None) -> dict:
    try:
        runtime, resources = _resources(runtime, run_id)
        return {'status': 'OK', 'runtime': runtime, 'containers': resources,
                'reason': 'Only individually labelled Forge v5.1 resources are listed; this inventory is not an isolation proof.'}
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {'status': 'BLOCKED', 'runtime': runtime, 'containers': [], 'reason': str(exc)[:300]}


def inspect_resources(runtime: str, run_id: str) -> dict:
    report = inspect(runtime, run_id)
    return {'status': report['status'], 'runtime': report['runtime'], 'run_id': run_id,
            'resources': report['containers'], 'reason': report['reason']}


def _owner_start(pid: int) -> str | None:
    try:
        raw = Path(f'/proc/{pid}/stat').read_text()
        return raw[raw.rfind(')') + 2:].split()[19]
    except (OSError, IndexError):
        return None


def _owner_alive(record: dict) -> bool:
    try:
        pid = int(record['owner_pid'])
        os.kill(pid, 0)
        return _owner_start(pid) == str(record['owner_start'])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _stage_path(parent: Path, run_id: str) -> Path:
    return parent / f'.forge-replication-{run_id}'


def _remove_run_files(run_id: str) -> None:
    root = _state_dir()
    state = root / 'runs' / f'{run_id}.json'
    directories = [root / 'work' / run_id]
    errors = []
    if state.exists() or state.is_symlink():
        record = _read_json(state)
        short_dir = SHORT_ROOT / f'forge-v51-{run_id}'
        if Path(record.get('short_dir', '')) != short_dir:
            errors.append('Unexpected Forge temporary directory')
        else:
            directories.append(short_dir)
        if 'evidence_parent' in record:
            parent = record['evidence_parent']
            if not isinstance(parent, str) or not Path(parent).is_absolute() or record.get('run_id') != run_id:
                errors.append('Invalid Forge evidence parent or run ID')
            else:
                directories.append(_stage_path(Path(parent), run_id))
    for directory in directories:
        try:
            info = directory.lstat()
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid != UID or info.st_mode & 0o077
                    or directory.resolve() != directory):
                raise ValueError('Refusing to remove an unsafe Forge directory')
            shutil.rmtree(directory)
        except FileNotFoundError:
            continue
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f'{directory.name}: {exc}')
    if errors:
        raise RuntimeError('; '.join(errors))
    state.unlink(missing_ok=True)


def cleanup(runtime: str | None = None, run_id: str | None = None) -> dict:
    """Stop and remove only individually verified resources from one explicit run."""
    try:
        if run_id is None or not _RUN_ID.fullmatch(run_id):
            raise ValueError('A valid explicit Forge run ID is required for cleanup')
        state_path = _state_dir() / 'runs' / f'{run_id}.json'
        if state_path.exists():
            recorded_runtime = _read_json(state_path).get('runtime')
            if recorded_runtime not in RUNTIMES:
                raise ValueError('Forge run record has an invalid runtime')
            if runtime and runtime != recorded_runtime:
                raise ValueError(f'Run {run_id} belongs to {recorded_runtime}; refusing cleanup via {runtime}')
            runtime = recorded_runtime
        runtime, resources = _resources(runtime, run_id)
        removed, skipped, failures = [], [], []
        for resource in resources:
            try:
                current = _container_inspect(runtime, resource['id'])
                if not _is_run_resource(current, run_id):
                    skipped.append(resource['id'])
                    continue
                state = ((current.get('State') or {}).get('Status') or '').lower()
                if state not in ('exited', 'stopped', 'created', 'configured', 'dead', 'removing'):
                    stopped = _run(runtime, ['stop', '--time', '3', resource['id']], timeout=12)
                    if stopped.returncode:
                        _run(runtime, ['kill', resource['id']], timeout=8)
                final = _container_inspect(runtime, resource['id'])
                if not _is_run_resource(final, run_id):
                    failures.append({'id': resource['id'], 'error': 'Forge ownership labels changed during cleanup'})
                    continue
                result = _run(runtime, ['rm', resource['id']], timeout=15)
                if result.returncode:
                    failures.append({'id': resource['id'], 'error': (result.stderr.strip() or 'remove failed')[:200]})
                else:
                    removed.append(resource['id'])
            except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as exc:
                failures.append({'id': resource['id'], 'error': str(exc)[:200]})
        if not failures:
            try:
                removed_volume = _remove_proxy_volume(runtime, run_id)
                if removed_volume:
                    removed.append(removed_volume)
                _remove_run_files(run_id)
            except (OSError, RuntimeError, ValueError) as exc:
                failures.append({'error': str(exc)[:200]})
        return {'status': 'BLOCKED' if failures else 'CLEANED' if removed else 'NOOP',
                'runtime': runtime, 'run_id': run_id, 'removed': removed, 'skipped': skipped, 'failures': failures}
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {'status': 'BLOCKED', 'runtime': runtime, 'run_id': run_id, 'removed': [], 'skipped': [],
                'failures': [], 'reason': str(exc)[:300]}


def cleanup_resources(runtime: str, run_id: str) -> dict:
    return cleanup(runtime, run_id)


def _recover_orphans(runtime: str | None = None) -> list[dict]:
    root = _state_dir()
    recovered = []
    for state in (root / 'runs').glob('*.json'):
        try:
            record = _read_json(state)
            run_id = record.get('run_id')
            if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id) or _owner_alive(record):
                continue
            recorded_runtime = record.get('runtime')
            if runtime and recorded_runtime != runtime:
                continue
            result = cleanup(recorded_runtime, run_id)
            recovered.append({'run_id': run_id, 'status': result['status']})
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError):
            continue
    return recovered


def _new_run(runtime: str, prefix: str = '', *, evidence_parent: Path | None = None) -> tuple[str, Path]:
    root = _state_dir()
    run_id = (prefix + os.urandom(10).hex())[:64]
    work = root / 'work' / run_id
    short_dir = SHORT_ROOT / f'forge-v51-{run_id}'
    record = {'run_id': run_id, 'runtime': runtime, 'owner_pid': os.getpid(),
              'owner_start': _owner_start(os.getpid()), 'created': int(time.time()), 'short_dir': str(short_dir)}
    if evidence_parent is not None:
        record['evidence_parent'] = str(evidence_parent)
    _write_json(root / 'runs' / f'{run_id}.json', record)
    try:
        work.mkdir(mode=0o700)
        short_dir.mkdir(mode=0o700)
    except Exception:
        _remove_run_files(run_id)
        raise
    return run_id, work


def _wait_socket(path: Path, timeout: float = 10, process: subprocess.Popen | None = None) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if process is not None and process.poll() is not None:
            raise RuntimeError(f'Sandbox service exited before creating {path.name}')
        try:
            if stat.S_ISSOCK(path.lstat().st_mode):
                return
        except OSError:
            pass
        time.sleep(0.1)
    raise TimeoutError(f'Sandbox service did not create its Unix socket: {path.name}')


def _stop_process(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


def _worker_error(runtime: str, resource_id: str, returncode: int) -> str:
    message = f'Browser sandbox exited with status {returncode}'
    try:
        logs = _run(runtime, ['logs', '--tail', '20', resource_id], timeout=6)
    except (OSError, subprocess.TimeoutExpired):
        return message
    prefixes = ('Forge capture error ', 'Forge evidence transfer:', 'Forge:')
    details = []
    for line in (logs.stdout + '\n' + logs.stderr).splitlines():
        if line.startswith(prefixes):
            safe = ''.join(char for char in line if char.isprintable())
            details.append(re.sub(r'(?:https?|wss?)://\S+', '<url>', safe)[:220])
    return f'{message}. ' + ' / '.join(details[:3]) if details else message


def _start_source_broker(run_id: str, origins: tuple[str, ...], deadline: int) -> tuple[subprocess.Popen, Path]:
    directory = SHORT_ROOT / f'forge-v51-{run_id}' / 'source-broker'
    directory.mkdir(mode=0o700)
    path = directory / 'egress.sock'
    command = [sys.executable, '-E', '-s', '-B', str(ENGINE / 'source_broker.py'),
               '--socket', str(path), '--deadline', str(deadline)]
    for origin in origins:
        command.extend(['--origin', origin])
    process = subprocess.Popen(command, env={'LANG': 'C.UTF-8'}, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        _wait_socket(path, process=process)
    except BaseException:
        _stop_process(process)
        raise
    return process, directory


def _start_proxy(runtime: str, run_id: str, work: Path, profile: dict, policy: str,
                 local_origin: str | None = None, preview_socket_dir: Path | None = None, *,
                 allowed_origins: tuple[str, ...] = (),
                 broker_dir: Path | None = None,
                 deadline: int = PROBE_DEADLINE) -> tuple[str, str]:
    proxy_code = work / 'proxy-code'
    proxy_code.mkdir(mode=0o700)
    for name in ('egress.py', 'proxy_worker.py'):
        destination = proxy_code / name
        shutil.copyfile(ENGINE / name, destination)
        destination.chmod(0o400)
    mounts = [(proxy_code, '/opt/forge/engine', True)]
    command = ['python3', '/opt/forge/engine/proxy_worker.py', '--socket', PROXY_SOCKET_PATH,
               '--policy', policy]
    if policy == 'replica':
        if not local_origin or not preview_socket_dir:
            raise ValueError('Replica capture needs a fixed-origin preview relay')
        mounts.append((preview_socket_dir, '/run/forge-preview', True))
        command.extend(['--origin', local_origin, '--preview-socket', '/run/forge-preview/relay.sock'])
    else:
        if not allowed_origins or broker_dir is None:
            raise ValueError('Source proxy requires reviewed origins and a separate broker socket')
        mounts.append((broker_dir, '/run/forge-source-broker', True))
        command.extend(['--broker-socket', '/run/forge-source-broker/egress.sock'])
        for origin in allowed_origins:
            command.extend(['--source-origin', origin])
    memory, cpus, pids = (512, 1, 128) if policy == 'replica' else (768, 1, 128)
    env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'NO_PROXY': '', 'no_proxy': ''}
    proxy_volume = _create_proxy_volume(runtime, run_id)
    resource_id, _ = _create(runtime, run_id, 'proxy', profile, 'none', memory, cpus, pids,
                             mounts, env, command, deadline=deadline, proxy_volume=proxy_volume)
    result = _start(runtime, resource_id)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or 'Egress proxy failed to start')
    probe = _run(runtime, ['exec', resource_id, 'python3', '-c',
                           'from proxy_worker import verify_storage; verify_storage()',
                           PROXY_SOCKET_PATH, str(PROXY_SOCKET_BYTES), str(PROXY_SOCKET_INODES),
                           str(memory), str(cpus), str(pids)], timeout=12)
    if probe.returncode:
        raise RuntimeError('Proxy storage quota or socket readiness could not be verified')
    return resource_id, proxy_volume


def _parse_preview_origin(url: str) -> tuple[str, tuple[str, str, int]]:
    from urllib.parse import urlsplit
    from core import loopback_origin
    origin = loopback_origin(url)
    if not origin or origin[0] != 'http':
        raise ValueError('Preview must be an explicit plain HTTP loopback URL')
    return f'http://{urlsplit(url).netloc}', origin


def _capture_command(args, fixture: Path | None, spec: Path | None) -> list[str]:
    if args.chromium:
        raise ValueError('--chromium cannot mount a host executable; use the pinned Forge browser image')
    if args.allow_unsandboxed and not fixture:
        raise ValueError('--allow-unsandboxed is permitted only for a trusted local fixture')
    command = ['python3', '/opt/forge/engine/forge.py', 'capture', args.url,
               '--side', args.side, '--strategy', args.strategy, '--authorized',
               '--sandbox', 'required', '--out', '/run/forge-evidence/capture',
               '--views', args.views, '--deadline', str(args.deadline), '--memory-mib', str(args.memory_mib),
               '--theme', args.theme, '--reduced-motion', args.reduced_motion]
    if fixture:
        command.extend(['--fixture', '/run/forge-input/fixture.html'])
    if spec:
        command.extend(['--spec', '/run/forge-input/spec.json'])
    if args.allow_unsandboxed:
        command.append('--allow-unsandboxed')
    if getattr(args, 'reference_preview', False):
        command.append('--reference-preview')
    for origin in args.allow_origin:
        command.extend(['--allow-origin', origin])
    return command


def _validate_evidence(root: Path) -> tuple[int, int]:
    total = count = 0
    for entries, path in enumerate(root.rglob('*'), start=1):
        if entries > EVIDENCE_MAX_ENTRIES:
            raise ValueError('Evidence exceeded the sandbox filesystem quota')
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise ValueError('Container emitted an unsafe evidence file type')
        if stat.S_ISREG(info.st_mode):
            if info.st_nlink != 1 or info.st_mode & (stat.S_ISUID | stat.S_ISGID):
                raise ValueError('Container emitted a linked or privileged evidence file')
            count += 1
            total += info.st_size
            if count > EVIDENCE_MAX_FILES or total > EVIDENCE_LIMIT_MIB * 1024**2:
                raise ValueError('Evidence exceeded the sandbox filesystem quota')
    if not (root / 'manifest.json').is_file():
        raise ValueError('Capture did not produce a manifest')
    for path in sorted((p for p in root.rglob('*') if p.is_dir()), reverse=True):
        path.chmod(0o700)
    for path in (p for p in root.rglob('*') if p.is_file()):
        path.chmod(0o600)
    return count, total


class _EvidenceSinkHandler(socketserver.BaseRequestHandler):
    def _set_timeout(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Evidence transfer exceeded its deadline')
        self.request.settimeout(min(30, remaining))

    def _read(self, count: int) -> bytes:
        result = bytearray()
        while len(result) < count:
            self._set_timeout()
            chunk = self.request.recv(count - len(result))
            if not chunk:
                raise ValueError('Evidence stream ended unexpectedly')
            result.extend(chunk)
        return bytes(result)

    def handle(self):
        stage = self.server.stage
        if self.server.attempted:
            return
        self.server.attempted = True
        self.deadline = time.monotonic() + self.server.transfer_timeout
        try:
            if self._read(len(EVIDENCE_MAGIC)) != EVIDENCE_MAGIC:
                raise ValueError('Invalid evidence stream version')
            seen = set()
            directories = set()
            count = total = 0
            while True:
                size = struct.unpack('!I', self._read(4))[0]
                if size == 0:
                    break
                if size > 4096:
                    raise ValueError('Evidence path header exceeds limit')
                row = json.loads(self._read(size))
                if not isinstance(row, dict):
                    raise ValueError('Evidence file entry must be an object')
                name, length, digest = row.get('path'), row.get('size'), row.get('sha256')
                parts = name.split('/') if isinstance(name, str) else ()
                if (not parts or len(name) > 512 or len(parts) > EVIDENCE_MAX_DEPTH
                        or any(part in ('', '.', '..') or '\\' in part or '\0' in part for part in parts)
                        or type(length) is not int or not 0 <= length <= EVIDENCE_LIMIT_BYTES
                        or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest)
                        or name in seen):
                    raise ValueError('Invalid evidence file entry')
                seen.add(name)
                count += 1
                total += length
                if (count > EVIDENCE_MAX_FILES or total > EVIDENCE_LIMIT_BYTES
                        or count + len(directories) > EVIDENCE_MAX_ENTRIES):
                    raise ValueError('Evidence stream exceeded sandbox limits')
                destination = stage
                for part in parts[:-1]:
                    destination /= part
                    if destination not in directories:
                        if count + len(directories) >= EVIDENCE_MAX_ENTRIES:
                            raise ValueError('Evidence stream exceeded sandbox limits')
                        destination.mkdir(mode=0o700)
                        directories.add(destination)
                destination /= parts[-1]
                fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0), 0o600)
                hasher = hashlib.sha256()
                remaining = length
                with os.fdopen(fd, 'wb') as output:
                    while remaining:
                        block = self._read(min(1024 * 1024, remaining))
                        output.write(block)
                        hasher.update(block)
                        remaining -= len(block)
                if hasher.hexdigest() != digest:
                    raise ValueError('Evidence file digest mismatch')
            if count == 0 or not (stage / 'manifest.json').is_file():
                raise ValueError('Evidence stream did not include its manifest')
            self._set_timeout()
            self.request.sendall(b'\x00')
            self.server.count, self.server.total = count, total
            self.server.received.set()
        except (OSError, ValueError, TypeError, json.JSONDecodeError, struct.error) as exc:
            self.server.error = str(exc)[:300]
            try:
                self.request.settimeout(1)
                self.request.sendall(b'\x01')
            except OSError:
                pass


class _EvidenceSink(socketserver.UnixStreamServer):
    request_queue_size = 1

    def __init__(self, path: Path, stage: Path, transfer_timeout: int):
        self.stage = stage
        self.transfer_timeout = transfer_timeout
        self._lock = threading.Lock()
        self._connection = None
        self._stopping = False
        self.attempted = False
        self.received = threading.Event()
        self.count = self.total = 0
        self.error = ''
        old_umask = os.umask(0o177)
        try:
            super().__init__(str(path), _EvidenceSinkHandler)
        finally:
            os.umask(old_umask)
        os.chmod(path, 0o600)

    def process_request(self, request, client_address):
        with self._lock:
            if self._stopping:
                self.shutdown_request(request)
                return
            self._connection = request
        try:
            super().process_request(request, client_address)
        finally:
            with self._lock:
                self._connection = None

    def stop_receiving(self):
        with self._lock:
            self._stopping = True
            if self._connection is not None:
                try:
                    self._connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


def _close_service(service, thread: threading.Thread | None) -> None:
    try:
        if thread is not None and thread.is_alive():
            service.shutdown()
    finally:
        service.server_close()


def _finalize_evidence(stage: Path, output: Path, audit: str = '') -> tuple[int, int]:
    count, total = _validate_evidence(stage)
    rows = _audit_rows(audit)
    if rows:
        _merge_audit(stage, rows)
        count, total = _validate_evidence(stage)
    _publish_evidence(stage, output)
    return count, total


def _publish_evidence(stage: Path, output: Path) -> None:
    # Offline evidence tests exercise native atomic no-replace on both hosts.
    # The Linux-only capture eligibility check remains independent of this helper.
    if sys.platform == 'darwin':
        rename_excl = 0x00000004  # RENAME_EXCL in Darwin sys/stdio.h
        rename = ctypes.CDLL(None, use_errno=True).renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(os.fsencode(stage), os.fsencode(output), rename_excl):
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(output))
        return

    # Linux rename without replacement keeps publication atomic even for an empty destination.
    try:
        rename = ctypes.CDLL(None, use_errno=True).renameat2
    except AttributeError as exc:
        raise RuntimeError('This Linux runtime cannot publish evidence without overwriting.') from exc
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(AT_FDCWD, os.fsencode(stage), AT_FDCWD, os.fsencode(output), RENAME_NOREPLACE):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(output))


def _audit_rows(data: str) -> list[dict]:
    try:
        lines = data.split('\n')[:-1]
        if len(data.encode()) > 1024**2 or len(lines) > 3000 or (data and not data.endswith('\n')):
            raise ValueError('Incomplete or oversized proxy audit file')
        rows = [json.loads(line) for line in lines]
        if any(not isinstance(row, dict) or set(row) != {'blocked'}
               or not isinstance(row['blocked'], str) or len(row['blocked']) > 300
               for row in rows):
            raise ValueError('Invalid proxy audit entry')
        return rows
    except ValueError as exc:
        raise RuntimeError('Could not read complete proxy audit evidence') from exc


def _proxy_audit(runtime: str, proxy_id: str) -> str:
    result = _run(runtime, ['exec', proxy_id, 'python3', '-c',
                            'from proxy_worker import export_audit; export_audit()'], timeout=10)
    if result.returncode:
        raise RuntimeError('Could not read complete proxy audit evidence')
    return result.stdout


def _merge_audit(root: Path, rows: list[dict]) -> None:
    if not rows:
        return
    manifest_path = root / 'manifest.json'
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for view in (manifest.get('views') or {}).values():
            current = view.setdefault('proxy_failures', [])
            current.extend(rows[:max(0, 3000 - len(current))])
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        from core import seal
        seal(root)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        raise RuntimeError('Could not attach bounded proxy audit evidence')


def _output_path(value: str) -> Path:
    path = Path(value).expanduser()
    parent = path.parent.resolve(strict=False)
    out = parent / path.name
    if out.exists() or out.is_symlink():
        raise FileExistsError(f'Use an unused output directory: {out}')
    return out


def _project_spec(value: str) -> Path:
    project = Path.cwd().resolve(strict=True)
    home = Path.home().resolve(strict=True)
    if home.is_relative_to(project):
        raise ValueError('Run Forge from the project directory, not a home or parent directory')
    candidate = Path(os.path.abspath(Path(value).expanduser()))
    try:
        parts = candidate.relative_to(project).parts
    except ValueError as exc:
        raise ValueError('Observation spec must be inside the current project directory') from exc
    current = project
    for part in parts:
        current /= part
        if current.is_symlink():
            raise ValueError('Observation spec must not use symlinks')
    try:
        resolved = candidate.resolve(strict=True)
        info = resolved.stat()
    except OSError as exc:
        raise ValueError('Observation spec must be a readable regular file') from exc
    if (not resolved.is_relative_to(project) or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1 or info.st_size > MAX_SPEC_BYTES):
        raise ValueError('Observation spec must be a single-link regular file inside the project, at most 1 MiB')
    return resolved


def _capture_run(args) -> dict:
    """Run capture only after the exact container profile and image are verified."""
    runtime = None
    run_id = None
    work = None
    relay = None
    relay_thread = None
    attached = None
    broker = None
    sink = None
    sink_thread = None
    try:
        _recover_orphans()
        runtime, info = _choose_runtime()
        if not runtime or not info.get('eligible'):
            raise RuntimeError(info.get('reason') or 'No eligible container runtime')
        profile, image_checks = _profile(runtime)
        if not profile or not all(image_checks.values()):
            raise RuntimeError('sandbox setup/profile integrity is missing or changed; run `python engine/forge.py sandbox setup`')
        if not _verification_current(profile, info):
            raise RuntimeError('BLOCKED: sandbox profile has no current successful `doctor` record; run `python engine/forge.py sandbox doctor`')
        fixture = None
        if args.fixture:
            from core import fixture_path
            fixture = fixture_path(args.fixture)
        local_origin, local_tuple, allowed_origins = '', None, ()
        reference_preview = getattr(args, 'reference_preview', False)
        if reference_preview and (fixture or args.side != 'source'):
            raise ValueError('--reference-preview requires --side source and a loopback HTTP URL')
        if args.allow_origin and (fixture or args.side != 'source' or reference_preview):
            raise ValueError('--allow-origin applies only to live source capture')
        if not fixture:
            if args.side == 'source' and not reference_preview:
                from egress import source_scope
                if (profile.get('verification') or {}).get('source_egress') != SOURCE_EGRESS_PROFILE:
                    raise RuntimeError(f'BLOCKED: {SOURCE_EGRESS_BLOCKED}')
                allowed_origins = source_scope(args.url, args.allow_origin)
            else:
                local_origin, local_tuple = _parse_preview_origin(args.url)
        spec_path = Path(args.spec).expanduser() if args.spec else None
        spec = _project_spec(str(spec_path)) if spec_path else None
        output = _output_path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        run_id, work = _new_run(runtime, evidence_parent=output.parent)
        preview_dir = None
        if local_tuple:
            preview_dir = SHORT_ROOT / f'forge-v51-{run_id}' / 'preview'
            preview_dir.mkdir(mode=0o700)
            relay = PreviewRelay(str(preview_dir / 'relay.sock'), local_origin)
            relay_thread = threading.Thread(target=relay.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True)
            relay_thread.start()
        proxy_id = proxy_volume = None
        if local_tuple:
            proxy_id, proxy_volume = _start_proxy(runtime, run_id, work, profile, 'replica',
                                                              local_origin, preview_dir,
                                                              deadline=args.deadline + PROXY_STARTUP_GRACE)
        elif allowed_origins:
            broker, broker_dir = _start_source_broker(run_id, allowed_origins, args.deadline + PROXY_STARTUP_GRACE)
            proxy_id, proxy_volume = _start_proxy(runtime, run_id, work, profile, 'source',
                                                              allowed_origins=allowed_origins, broker_dir=broker_dir,
                                                              deadline=args.deadline + PROXY_STARTUP_GRACE)
        mounts = [(ENGINE, '/opt/forge/engine', True)]
        env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'XDG_CONFIG_HOME': '/tmp/forge-browser-config',
               'NO_PROXY': '', 'no_proxy': '', 'FORGE_SANDBOX_WORKER': '1',
               'FORGE_MEMORY_MIB': str(args.memory_mib)}
        if fixture:
            env['FORGE_CAPTURE_FIXTURE'] = '1'
            mounts.append((fixture, '/run/forge-input/fixture.html', True))
        if spec:
            mounts.append((spec, '/run/forge-input/spec.json', True))
        if proxy_volume:
            env['FORGE_PROXY_SOCKET'] = PROXY_SOCKET_PATH
        capture_args = _capture_command(args, fixture, spec)
        sink_dir = SHORT_ROOT / f'forge-v51-{run_id}' / 'evidence-sink'
        sink_dir.mkdir(mode=0o700)
        if output.exists() or output.is_symlink():
            raise FileExistsError(f'Use an unused output directory: {output}')
        stage = _stage_path(output.parent, run_id)
        stage.mkdir(mode=0o700)
        sink = _EvidenceSink(sink_dir / 'evidence.sock', stage, args.deadline)
        sink_thread = threading.Thread(target=sink.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True)
        sink_thread.start()
        mounts.append((sink_dir, '/run/forge-evidence-sink', True))
        command = ['python3', '/opt/forge/engine/sandbox_capture_worker.py', *capture_args[2:],
                   '--sink', '/run/forge-evidence-sink/evidence.sock']
        browser_id, verified = _create(runtime, run_id, 'browser', profile, 'none', args.memory_mib,
                                       CPU_LIMIT, PID_LIMIT, mounts, env, command, evidence_tmpfs=True,
                                       deadline=args.deadline, proxy_volume=proxy_volume)
        start = time.monotonic()
        with _signal_cleanup():
            attached = subprocess.Popen([shutil.which(runtime), 'start', '--attach', browser_id],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                attached.wait(timeout=args.deadline)
            except subprocess.TimeoutExpired:
                _run(runtime, ['stop', '--time', '2', browser_id], timeout=8)
                attached.wait(timeout=10)
                raise TimeoutError(f'Capture exceeded the {args.deadline}-second deadline')
        if attached.returncode:
            raise RuntimeError(_worker_error(runtime, browser_id, attached.returncode))
        if not sink.received.wait(timeout=2) or sink.error:
            raise RuntimeError(sink.error or 'Browser did not transfer validated evidence')
        # The audit is only available while the proxy's private tmpfs is mounted.
        audit = _proxy_audit(runtime, proxy_id) if proxy_id else ''
        if proxy_id and _run(runtime, ['stop', '--time', '3', proxy_id], timeout=12).returncode:
            raise RuntimeError('Could not stop the proxy before publishing evidence')
        count, bytes_written = _finalize_evidence(stage, output, audit)
        return {'status': 'captured', 'runtime': runtime, 'run_id': run_id,
                'elapsed_seconds': round(time.monotonic() - start, 2),
                'evidence_files': count, 'evidence_bytes': bytes_written, 'out': str(output)}
    finally:
        primary_error = sys.exc_info()[1]
        actions = []
        if sink:
            actions.extend((('evidence connection', sink.stop_receiving),
                            ('evidence listener', lambda: _close_service(sink, sink_thread))))
        if attached:
            actions.append(('runtime client', lambda: _stop_process(attached)))
        if broker:
            actions.append(('source broker', lambda: _stop_process(broker)))
        if relay:
            actions.append(('preview relay', lambda: _close_service(relay, relay_thread)))
        failures = []
        for name, action in actions:
            try:
                action()
            except Exception as exc:
                failures.append(f'{name}: {exc}')
        if run_id and runtime:
            result = cleanup(runtime, run_id)
            if result['status'] == 'BLOCKED':
                failures.append(f'run {run_id}; recover with `python engine/forge.py sandbox cleanup --runtime {runtime} --run-id {run_id}`')
        if failures:
            reason = 'Sandbox cleanup failed: ' + '; '.join(failures)
            if primary_error is not None:
                raise RuntimeError(f'{primary_error}; {reason}') from primary_error
            raise RuntimeError(reason)


@contextmanager
def _signal_cleanup():
    old_term = signal.getsignal(signal.SIGTERM)
    old_int = signal.getsignal(signal.SIGINT)
    def interrupted(signum, _frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, old_term)
        signal.signal(signal.SIGINT, old_int)


def capture(args) -> dict:
    with _signal_cleanup():
        return _capture_run(args)


def _probe_container(runtime: str, run_id: str, work: Path, profile: dict,
                     command: list[str], mounts: list[tuple[Path, str, bool]],
                     network: str = 'none', env: dict[str, str] | None = None,
                     memory_mib: int = 2500, browser: bool = True) -> tuple[dict, dict]:
    full_env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'NO_PROXY': '', 'no_proxy': ''}
    full_env.update(env or {})
    resource_id, inspected = _create(runtime, run_id, 'browser', profile, network, memory_mib,
                                     CPU_LIMIT, PID_LIMIT, mounts, full_env, command,
                                     evidence_tmpfs=browser)
    result = _run(runtime, ['start', '--attach', resource_id], timeout=40)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or 'Browser isolation probe failed').strip()[-500:])
    return _probe_output(result), inspected


class _ProbeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'forge-controlled-preview'
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        body = b'forge-controlled-preview'
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()

    def log_message(self, *_args):
        pass


class _ProbeTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _probe_proxy_paths(runtime: str, profile: dict) -> dict:
    run_id, work = _new_run(runtime, 'doctor-')
    server = None
    relay = None
    relay_thread = None
    report = {}
    try:
        server = _ProbeTCPServer(('127.0.0.1', 0), _ProbeHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        origin = f'http://127.0.0.1:{server.server_port}'
        preview_dir = SHORT_ROOT / f'forge-v51-{run_id}' / 'preview'
        preview_dir.mkdir(mode=0o700)
        relay = PreviewRelay(str(preview_dir / 'relay.sock'), origin)
        relay_thread = threading.Thread(target=relay.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True)
        relay_thread.start()
        proxy_id, proxy_volume = _start_proxy(runtime, run_id, work, profile, 'replica', origin, preview_dir)
        mounts = [(ENGINE, '/opt/forge/engine', True)]
        env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'NO_PROXY': '', 'no_proxy': '',
               'FORGE_PROXY_SOCKET': PROXY_SOCKET_PATH}
        probe_id, _ = _create(runtime, run_id, 'browser', profile, 'none', 2500, CPU_LIMIT, PID_LIMIT,
                              mounts, env,
                              ['python3', '/opt/forge/engine/sandbox_probe.py', '--proxy-socket', env['FORGE_PROXY_SOCKET'],
                               '--url', origin + '/ready', '--expected', 'forge-controlled-preview', '--method', 'GET',
                               '--deny-url', 'http://127.0.0.1:1/'], evidence_tmpfs=True, proxy_volume=proxy_volume)
        result = _run(runtime, ['start', '--attach', probe_id], timeout=40)
        report = _probe_output(result)
        report['container_profile'] = all(_verify_container(runtime, probe_id, 'browser', 'none', profile['image_id'],
                                                              2500, CPU_LIMIT, PID_LIMIT, mounts, env,
                                                              proxy_volume)['checks'].values())
        report['storage_quota'] = True
        report['audit_read'] = bool(_audit_rows(_proxy_audit(runtime, proxy_id)))
        return report
    finally:
        try:
            if relay:
                relay.shutdown(); relay.server_close()
            if relay_thread:
                relay_thread.join(timeout=2)
            if server:
                server.shutdown(); server.server_close()
        finally:
            report['cleanup'] = cleanup(runtime, run_id)['status'] in ('CLEANED', 'NOOP')


def _gateway(runtime: str) -> str | None:
    try:
        if runtime == 'docker':
            result = _run(runtime, ['network', 'inspect', 'bridge', '--format', '{{json .IPAM.Config}}'])
            data = json.loads(result.stdout) if result.returncode == 0 else []
            return data[0].get('Gateway') if data else None
        result = _run(runtime, ['network', 'inspect', 'podman', '--format', '{{json .}}'])
        data = json.loads(result.stdout) if result.returncode == 0 else {}
        return data.get('subnets', [{}])[0].get('gateway') if data.get('subnets') else None
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def _probe_deadline(runtime: str, profile: dict) -> bool:
    run_id, _ = _new_run(runtime, 'deadline-')
    try:
        resource_id, _ = _create(runtime, run_id, 'browser', profile, 'none', 256, 1, 64, [], {},
                                 ['/usr/bin/sleep', '30'], evidence_tmpfs=True, deadline=2)
        started = _start(runtime, resource_id)
        if started.returncode:
            return False
        expired = _run(runtime, ['wait', resource_id], timeout=10)
        state = _container_inspect(runtime, resource_id).get('State') or {}
        return expired.returncode == 0 and expired.stdout.strip() == '137' and state.get('Running') is False
    finally:
        result = cleanup(runtime, run_id)
        if result['status'] == 'BLOCKED':
            raise RuntimeError(f'Could not clean up deadline probe {run_id}')


def _probe_source_broker_scope(directory: Path) -> bool:
    from egress import BROKER_DENIED
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
        stream.settimeout(3)
        stream.connect(str(directory / 'egress.sock'))
        stream.sendall(b'https://unlisted.example\n')
        return stream.recv(1) == BROKER_DENIED


def _probe_source_namespace(runtime: str, proxy_id: str) -> bool:
    script = ("from pathlib import Path; "
              "loopback = {p.name for p in Path('/sys/class/net').iterdir()} == {'lo'}; "
              "ipv4 = len(Path('/proc/net/route').read_text().splitlines()) == 1; "
              "ipv6 = all(row.split()[-1] == 'lo' for row in Path('/proc/net/ipv6_route').read_text().splitlines()); "
              "raise SystemExit(0 if loopback and ipv4 and ipv6 else 1)")
    return _run(runtime, ['exec', proxy_id, 'python3', '-c', script], timeout=10).returncode == 0


def _run_doctor(runtime: str, info: dict, profile: dict) -> dict:
    run_id, work = _new_run(runtime, 'doctor-')
    mounts = [(ENGINE, '/opt/forge/engine', True)]
    checks = {}
    diagnostics = []
    broker = None
    try:
        checks['container.worker_deadline'] = _probe_deadline(runtime, profile)
        command = ['python3', '/opt/forge/engine/sandbox_probe.py', '--memory-mib', '2500', '--check-chromium']
        # A local service bound to the runtime bridge gateway proves the browser cannot reach host services.
        gateway = _gateway(runtime)
        probe_server = None
        probe_thread = None
        probe_url = None
        if gateway:
            try:
                probe_server = _ProbeTCPServer((gateway, 0), _ProbeHandler)
                with socket.create_connection(probe_server.server_address, timeout=2):
                    pass
                probe_thread = threading.Thread(target=probe_server.serve_forever, daemon=True)
                probe_thread.start()
                probe_url = f'{gateway}:{probe_server.server_port}'
                command.extend(['--host-target', probe_url])
            except OSError:
                if probe_server:
                    probe_server.server_close()
                probe_server = None
        try:
            env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'NO_PROXY': '', 'no_proxy': ''}
            browser_id, container = _create(runtime, run_id, 'browser', profile, 'none', 2500, CPU_LIMIT,
                                            PID_LIMIT, mounts, env, command, evidence_tmpfs=True)
            checks.update({'container.' + key: value for key, value in container['checks'].items()})
            started = _run(runtime, ['start', '--attach', browser_id], timeout=40)
            probe = _probe_output(started)
            checks.update({'network.' + key: probe['checks'].get(key) is True for key in ISOLATION_CHECKS})
            checks['network.probe_exit'] = probe['exit_code'] == 0
            checks['network.host_gateway_probe'] = bool(probe_url and probe['checks'].get('host_gateway_blocked') is True)
            checks['network.chromium_sandbox'] = probe['checks'].get('chromium_sandbox_works') is True
            if not checks['network.chromium_sandbox']:
                error = str(probe.get('chromium_error', '')).lower()
                if 'sandboxing failed' in error or 'no usable sandbox' in error:
                    diagnostics.append('Chromium could not start its required user-namespace sandbox under this runtime profile; keep Chromium Sandbox enabled and change the runtime/kernel policy before retrying.')
                else:
                    diagnostics.append('Chromium Sandbox startup could not be verified under this runtime profile.')
            removed = _run(runtime, ['rm', browser_id], timeout=15)
            if removed.returncode:
                raise RuntimeError('Could not remove the browser isolation probe before starting the source probe.')
        finally:
            if probe_server:
                probe_server.shutdown(); probe_server.server_close()
            if probe_thread:
                probe_thread.join(timeout=2)
        path_report = _probe_proxy_paths(runtime, profile)
        checks['proxy.replica_preview_path'] = _probe_passed(path_report, 'proxy_path_works')
        checks['proxy.direct_network_still_blocked'] = _probe_passed(
            path_report, *ISOLATION_CHECKS, 'denied_targets_blocked', 'unauthorized_preview_target_blocked'
        )
        checks['proxy.replica_container_config'] = path_report.get('container_profile', False)
        checks['proxy.replica_cleanup'] = path_report.get('cleanup') is True
        checks['proxy.replica_storage_quota'] = path_report.get('storage_quota') is True
        checks['proxy.replica_socket_read_only'] = _probe_passed(path_report, 'proxy_socket_read_only')
        checks['proxy.replica_audit_read'] = path_report.get('audit_read') is True
        # External connectivity is exercised only through the controlled proxy and uses a credential-free HEAD.
        try:
            allowed_origins = (SOURCE_PROBE_ORIGIN,)
            broker, broker_dir = _start_source_broker(run_id, allowed_origins, PROBE_DEADLINE)
            proxy_id, proxy_volume = _start_proxy(runtime, run_id, work, profile, 'source',
                                                            allowed_origins=allowed_origins, broker_dir=broker_dir)
            checks['proxy.source_storage_quota'] = True
            checks['proxy.source_namespace'] = _probe_source_namespace(runtime, proxy_id)
            checks['proxy.source_broker_scope'] = _probe_source_broker_scope(broker_dir)
            pub_mounts = [(ENGINE, '/opt/forge/engine', True)]
            pub_env = {'HOME': '/tmp/forge-home', 'TMPDIR': '/tmp', 'NO_PROXY': '', 'no_proxy': '',
                       'FORGE_PROXY_SOCKET': PROXY_SOCKET_PATH}
            pub_id, _ = _create(runtime, run_id, 'browser', profile, 'none', 2500, CPU_LIMIT, PID_LIMIT,
                                pub_mounts, pub_env,
                                ['python3', '/opt/forge/engine/sandbox_probe.py', '--proxy-socket', pub_env['FORGE_PROXY_SOCKET'],
                                 '--url', SOURCE_PROBE_URL, '--method', 'HEAD',
                                 '--deny-url', 'http://127.0.0.1:80/',
                                 '--deny-url', 'http://192.168.1.1:80/',
                                 '--deny-url', 'http://169.254.169.254:80/',
                                 '--deny-url', 'http://[fd00:ec2::254]:80/',
                                 '--deny-url', 'http://localhost:80/'], evidence_tmpfs=True, proxy_volume=proxy_volume)
            public_result = _run(runtime, ['start', '--attach', pub_id], timeout=30)
            public_report = _probe_output(public_result)
            checks['proxy.source_socket_read_only'] = public_report['checks'].get('proxy_socket_read_only') is True
            checks['proxy.authorized_public_https'] = _probe_passed(public_report, 'proxy_path_works')
            checks['proxy.browser_direct_egress_blocked'] = _probe_passed(public_report, *ISOLATION_CHECKS)
            checks['proxy.forbidden_destinations_blocked'] = _probe_passed(public_report, 'denied_targets_blocked')
            source_audit = _audit_rows(_proxy_audit(runtime, proxy_id))
            checks['proxy.source_audit_read'] = bool(source_audit)
            if not checks['proxy.authorized_public_https']:
                status = (public_report.get('proxy') or {}).get('status')
                detail = public_report.get('proxy_error') or f'HTTP status {status}'
                diagnostics.append(f'Source HTTPS probe: {str(detail)[:200]}')
                authority = SOURCE_PROBE_ORIGIN.removeprefix('https://') + ':443'
                for entry in source_audit:
                    denial = entry.get('blocked', '')
                    if denial.startswith(f'CONNECT {authority}: '):
                        diagnostics.append(f'Source proxy audit: {denial}')
                        break
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            diagnostics.append(f'Source egress probe: {exc}')
        return {'checks': checks, 'diagnostics': diagnostics, 'runtime': info, 'image': profile.get('image_id'),
                'public_probe': f'HEAD {SOURCE_PROBE_URL} via proxy; no cookies or request body'}
    finally:
        try:
            if broker:
                _stop_process(broker)
        finally:
            checks['container.probe_cleanup'] = cleanup(runtime, run_id)['status'] in ('CLEANED', 'NOOP')


def doctor(runtime: str | None = None) -> dict:
    """Exercise a disposable, hardened profile and report every unverified gate."""
    _recover_orphans(runtime)
    selected = None
    profile = None
    try:
        selected, info = _choose_runtime(runtime)
        if not selected or not info.get('eligible'):
            return {'status': 'BLOCKED', 'runtime': selected or 'none', 'mode': info.get('mode'),
                    'supported': False, 'profile': {'verified': False}, 'checks': info,
                    'reason': info.get('reason') or 'No eligible container runtime.'}
        profile, image_checks = _profile(selected)
        if not profile:
            return {'status': 'BLOCKED', 'runtime': selected, 'mode': info['mode'], 'supported': False,
                    'profile': {'verified': False}, 'checks': {'runtime': info, 'image': image_checks},
                    'reason': 'Run `python engine/forge.py sandbox setup` to build and lock the isolated browser image.'}
        if not all(image_checks.values()):
            _record_verification(selected, profile, info, False)
            return {'status': 'BLOCKED', 'runtime': selected, 'mode': info['mode'], 'supported': False,
                    'profile': {'verified': False}, 'checks': {'runtime': info, 'image': image_checks},
                    'reason': 'Sandbox image or build inputs differ from the recorded lock.'}
        observation = _verification(selected, profile, info)
        results = _run_doctor(selected, info, profile)
        for check in (*SOURCE_EGRESS_CHECKS, *PROXY_STORAGE_CHECKS):
            results['checks'].setdefault(check, False)
        latest = _runtime_info(selected)
        results['checks']['engine.inputs_stable'] = observation == _verification(selected, profile, info)
        results['checks']['runtime.identity_stable'] = latest.get('eligible') is True and all(
            latest.get(key) == info.get(key) for key in ('mode', 'version', 'endpoint', 'runtime_identity')
        )
        checks = {'runtime': info, 'image': image_checks, **results['checks']}
        supported = all(value is True for value in results['checks'].values()) and all(image_checks.values())
        _record_verification(selected, profile, info, supported, observation)
        failed = [key for key, value in results['checks'].items() if value is not True]
        reason = 'All disposable container checks passed.' if supported else 'Failed checks: ' + ', '.join(failed)
        if results.get('diagnostics'):
            reason += '. ' + results['diagnostics'][0]
        elif not supported:
            reason += '; capture remains blocked.'
        return {'status': 'OK' if supported else 'BLOCKED', 'runtime': selected, 'mode': info['mode'],
                'version': info.get('version'), 'supported': supported,
                'source_capture': {'supported': supported, 'reason': None if supported else SOURCE_EGRESS_BLOCKED},
                'profile': {'verified': supported, 'image_id': profile['image_id'],
                            'base_digest': profile.get('base_digest')},
                'checks': checks,
                'diagnostics': results.get('diagnostics', []), 'reason': reason}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        if selected in RUNTIMES and profile:
            try:
                _record_verification(selected, profile, {}, False)
            except OSError:
                pass
        return {'status': 'BLOCKED', 'runtime': runtime or 'unknown', 'supported': False,
                'profile': {'verified': False}, 'checks': {}, 'reason': str(exc)[:500]}


def setup(runtime: str | None = None) -> dict:
    """Build and lock the disposable browser image; never install a runtime or elevate privileges."""
    try:
        selected, info = _choose_runtime(runtime)
        if not selected or not info.get('eligible'):
            return {'status': 'BLOCKED', 'runtime': selected or 'none', 'changed': False,
                    'profile': {'verified': False}, 'reason': info.get('reason') or 'No eligible container runtime.'}
        requirements_hash = _sha(ENGINE / 'requirements.txt')
        existing, checks = _profile(selected)
        base_digest = existing.get('base_digest', '') if existing else ''
        if not re.fullmatch(r'mcr\.microsoft\.com/playwright/python@sha256:[0-9a-f]{64}', base_digest):
            pulled = _run(selected, ['pull', BASE_IMAGE], timeout=900)
            if pulled.returncode:
                return {'status': 'BLOCKED', 'runtime': selected, 'changed': False,
                        'profile': {'verified': False}, 'reason': (pulled.stderr or pulled.stdout or 'Could not pull Playwright base image').strip()[-700:]}
            base = _image_inspect(selected, BASE_IMAGE)
            base_digest = next((value for value in (base.get('RepoDigests') or [])
                                if re.fullmatch(r'mcr\.microsoft\.com/playwright/python@sha256:[0-9a-f]{64}', value)), '')
            if not base_digest:
                return {'status': 'BLOCKED', 'runtime': selected, 'changed': False,
                        'profile': {'verified': False},
                        'reason': 'The runtime did not report an immutable digest for the Playwright base image.'}
            existing, checks = None, {}
        source_hash = _source_hash(base_digest)
        changed = not existing or not all(checks.values()) or existing.get('source_sha256') != source_hash
        if changed:
            pulled = _run(selected, ['pull', base_digest], timeout=900)
            if pulled.returncode:
                return {'status': 'BLOCKED', 'runtime': selected, 'changed': False,
                        'profile': {'verified': False}, 'reason': (pulled.stderr or pulled.stdout or 'Could not pull locked Playwright base image').strip()[-700:]}
            with tempfile.TemporaryDirectory(prefix='forge-sandbox-build-') as build:
                context = Path(build)
                shutil.copyfile(ENGINE / 'Dockerfile.sandbox', context / 'Dockerfile')
                shutil.copyfile(ENGINE / 'requirements.txt', context / 'requirements.txt')
                result = _run(selected, ['build', '--pull', '--tag', IMAGE_TAG,
                                         '--build-arg', f'FORGE_BASE_IMAGE={base_digest}',
                                         '--build-arg', f'FORGE_UID={UID}', '--build-arg', f'FORGE_GID={GID}',
                                         '--build-arg', f'REQUIREMENTS_SHA256={requirements_hash}',
                                         '--file', str(context / 'Dockerfile'), str(context)], timeout=1800)
            if result.returncode:
                return {'status': 'BLOCKED', 'runtime': selected, 'changed': False,
                        'profile': {'verified': False},
                        'reason': (result.stderr or result.stdout or 'Sandbox image build failed').strip()[-700:]}
            image = _image_inspect(selected, IMAGE_TAG)
            record = {'runtime': selected, 'runtime_mode': info['mode'], 'image_tag': IMAGE_TAG,
                      'image_id': _image_id(image), 'base_image': base_digest,
                      'base_tag': BASE_IMAGE, 'base_digest': base_digest,
                      'requirements_sha256': requirements_hash, 'source_sha256': source_hash,
                      'created': int(time.time()), 'verified': False}
            _write_json(_profile_path(selected), record)
        result = doctor(selected)
        return {'status': result['status'], 'runtime': selected, 'changed': changed,
                'profile': result.get('profile', {'verified': False}),
                'checks': result.get('checks', {}), 'diagnostics': result.get('diagnostics', []),
                'reason': result.get('reason', 'Sandbox setup completed.')}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {'status': 'BLOCKED', 'runtime': runtime or 'unknown', 'changed': False,
                'profile': {'verified': False}, 'reason': str(exc)[:500]}


def live_capture_status() -> dict:
    result = doctor()
    supported = result.get('source_capture', {}).get('supported') is True
    return {'status': 'OK' if supported else 'BLOCKED', 'runtime': result.get('runtime'), 'supported': supported,
            'profile': result.get('profile', {'verified': False}),
            'reason': result.get('reason', 'Sandbox unavailable.')}


def fixture_capture_status() -> dict:
    result = doctor()
    return {'status': result['status'], 'runtime': result.get('runtime'), 'supported': result.get('supported', False),
            'profile': result.get('profile', {'verified': False}), 'reason': result.get('reason', 'Sandbox unavailable.')}


def require_live_capture(isolated_network: bool = False) -> None:
    if os.environ.get('FORGE_SANDBOX_WORKER') != '1':
        raise ValueError('BLOCKED: live capture must be started by the verified Forge sandbox supervisor.')
    assert_worker_isolation()


def require_fixture_capture() -> None:
    if os.environ.get('FORGE_SANDBOX_WORKER') != '1':
        raise ValueError('BLOCKED: fixture capture must be started by the verified Forge no-egress supervisor.')
    assert_worker_isolation()


def assert_worker_isolation() -> None:
    """Check independent kernel evidence; an environment flag alone is never clearance."""
    from sandbox_probe import inspect_profile
    if os.environ.get('FORGE_SANDBOX_WORKER') != '1' or os.geteuid() == 0:
        raise ValueError('BLOCKED: capture is outside a non-root Forge sandbox worker.')
    try:
        memory_mib = int(os.environ.get('FORGE_MEMORY_MIB', '2500'))
    except ValueError as exc:
        raise ValueError('BLOCKED: invalid sandbox memory limit') from exc
    checks = inspect_profile(memory_mib)
    missing = ', '.join(key for key in ISOLATION_CHECKS if checks.get(key) is not True)
    if missing:
        raise ValueError(f'BLOCKED: sandbox worker failed kernel isolation checks: {missing}')
    if not os.environ.get('FORGE_PROXY_SOCKET') and os.environ.get('FORGE_CAPTURE_FIXTURE') != '1':
        raise ValueError('BLOCKED: live sandbox worker has no controlled proxy socket.')

