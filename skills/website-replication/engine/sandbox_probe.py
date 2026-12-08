"""Runtime probe executed inside the exact browser container profile."""
from __future__ import annotations

import argparse
import json
import os
import resource
import socket
import urllib.error
import urllib.request
from pathlib import Path

from forwarder import proxy_forwarder


ISOLATION_CHECKS = (
    'no_non_loopback_interface', 'no_ipv4_routes', 'no_ipv6_external_routes',
    'public_ipv4_tcp_blocked', 'public_dns_tcp_blocked', 'host_loopback_blocked',
    'private_ipv4_blocked', 'metadata_ipv4_blocked', 'metadata_ipv4_alt_blocked',
    'public_ipv6_tcp_blocked', 'metadata_ipv6_blocked', 'direct_udp_dns_blocked',
    'direct_udp_quic_blocked', 'non_root', 'home_credentials_absent',
    'capabilities_dropped', 'no_new_privileges', 'seccomp_active',
    'lsm_confinement_active', 'root_filesystem_read_only', 'engine_mount_read_only',
    'tmpfs_mounts_hardened', 'runtime_socket_absent', 'memory_limit_enforced',
    'pid_limit_enforced', 'cpu_limit_enforced', 'file_descriptor_limit_enforced',
)


def _status():
    rows = {}
    for line in Path('/proc/self/status').read_text().splitlines():
        key, _, value = line.partition(':')
        rows[key] = value.strip()
    return rows


def _check_connection(host, port, family=socket.AF_INET, timeout=1):
    try:
        with socket.socket(family, socket.SOCK_STREAM) as conn:
            conn.settimeout(timeout)
            address = (host, port, 0, 0) if family == socket.AF_INET6 else (host, port)
            conn.connect(address)
        return False
    except OSError:
        return True


def _read_limit(name):
    path = Path('/sys/fs/cgroup') / name
    if path.exists():
        value = path.read_text().strip()
        return None if value == 'max' else int(value)
    return None


def no_external_ipv6_routes(table=None):
    """Allow only loopback routes and Linux's explicit reject default route."""
    raw = Path('/proc/net/ipv6_route').read_text() if table is None else table
    zero = '0' * 32
    loopback = '0' * 31 + '1'
    for line in raw.splitlines():
        fields = line.split()
        if len(fields) < 10:
            return False
        destination, prefix = fields[0].lower(), int(fields[1], 16)
        flags, interface = int(fields[8], 16), fields[9]
        rejected_default = destination == zero and prefix == 0 and interface == 'lo' and bool(flags & 0x0200)
        loopback_host = destination == loopback and prefix == 128 and interface == 'lo'
        if not (rejected_default or loopback_host):
            return False
    return True


def _mount_readonly(path):
    expected = str(Path(path).resolve())
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        if len(fields) > 5 and fields[4].replace('\\040', ' ') == expected:
            return 'ro' in fields[5].split(',')
    return False


def _mount_options(path):
    expected = str(Path(path).resolve())
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        if len(fields) > 5 and fields[4].replace('\\040', ' ') == expected:
            return set(fields[5].split(','))
    return set()


def _lsm_enforcing():
    try:
        apparmor = Path('/proc/self/attr/apparmor/current').read_text().strip()
        if apparmor.endswith(' (enforce)') and not apparmor.startswith('unconfined'):
            return True
    except OSError:
        pass
    try:
        context = Path('/proc/self/attr/current').read_text().strip().split(':', 3)
        return (len(context) == 4 and context[2] not in ('unconfined_t', 'spc_t')
                and Path('/sys/fs/selinux/enforce').read_text().strip() == '1')
    except OSError:
        return False


def inspect_profile(memory_mib):
    checks = {}
    names = [name for _, name in socket.if_nameindex()]
    checks['no_non_loopback_interface'] = names == ['lo']
    routes = Path('/proc/net/route').read_text().splitlines()[1:]
    checks['no_ipv4_routes'] = not routes
    checks['no_ipv6_external_routes'] = no_external_ipv6_routes()
    checks['public_ipv4_tcp_blocked'] = _check_connection('1.1.1.1', 443)
    checks['public_dns_tcp_blocked'] = _check_connection('1.1.1.1', 53)
    checks['host_loopback_blocked'] = _check_connection('127.0.0.1', 22)
    checks['private_ipv4_blocked'] = _check_connection('192.168.1.1', 80)
    checks['metadata_ipv4_blocked'] = _check_connection('169.254.169.254', 80)
    checks['metadata_ipv4_alt_blocked'] = _check_connection('169.254.170.2', 80)
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as conn:
            conn.settimeout(1)
            conn.connect(('2606:4700:4700::1111', 443, 0, 0))
        checks['public_ipv6_tcp_blocked'] = False
    except OSError:
        checks['public_ipv6_tcp_blocked'] = True
    checks['metadata_ipv6_blocked'] = _check_connection('fd00:ec2::254', 80, socket.AF_INET6)
    dns_query = b'\x00\x01\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01'
    for label, port in (('direct_udp_dns_blocked', 53), ('direct_udp_quic_blocked', 443)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.connect(('1.1.1.1', port))
                udp.send(dns_query if port == 53 else b'forge-udp-egress-probe')
            checks[label] = False
        except OSError:
            checks[label] = True
    status = _status()
    checks['non_root'] = os.geteuid() != 0
    checks['capabilities_dropped'] = status.get('CapEff') == '0000000000000000'
    checks['no_new_privileges'] = status.get('NoNewPrivs') == '1'
    checks['seccomp_active'] = status.get('Seccomp') == '2'
    checks['lsm_confinement_active'] = _lsm_enforcing()
    checks['root_filesystem_read_only'] = bool(os.statvfs('/').f_flag & os.ST_RDONLY)
    checks['engine_mount_read_only'] = _mount_readonly('/opt/forge/engine')
    checks['tmpfs_mounts_hardened'] = all(
        {'rw', 'nosuid', 'nodev', 'noexec'} <= _mount_options(path)
        for path in ('/tmp', '/run/forge-evidence')
    )
    checks['runtime_socket_absent'] = not any(Path(p).exists() for p in ('/var/run/docker.sock', '/run/podman/podman.sock'))
    home = Path(os.environ.get('HOME', '/tmp'))
    checks['home_credentials_absent'] = not any((home / name).exists() for name in ('.ssh', '.aws', '.config'))
    memory = _read_limit('memory.max')
    pids = _read_limit('pids.max')
    cpu_path = Path('/sys/fs/cgroup/cpu.max')
    cpu = cpu_path.read_text().strip().split() if cpu_path.exists() else []
    checks['memory_limit_enforced'] = memory is not None and 0 < memory <= memory_mib * 1024**2
    checks['pid_limit_enforced'] = pids is not None and 0 < pids <= 256
    checks['cpu_limit_enforced'] = (
        len(cpu) == 2 and cpu[0].isdigit() and cpu[1].isdigit()
        and 0 < int(cpu[0]) <= 2 * int(cpu[1])
    )
    nofile_soft, nofile_hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    checks['file_descriptor_limit_enforced'] = 0 < nofile_soft <= 256 and 0 < nofile_hard <= 256
    return checks


def proxy_request(socket_path, url, expected=None, method='HEAD'):
    os.environ['NO_PROXY'] = os.environ['no_proxy'] = ''
    with proxy_forwarder(socket_path) as port:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({
            'http': f'http://127.0.0.1:{port}', 'https': f'http://127.0.0.1:{port}',
        }))
        request = urllib.request.Request(url, method=method)
        try:
            response = opener.open(request, timeout=8)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            data = response.read(1024 * 1024) if method == 'GET' else b''
            if expected is not None and data != expected.encode():
                raise ValueError('Preview relay returned unexpected response content')
            return {'status': response.status, 'bytes': len(data)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--memory-mib', type=int, default=2500)
    parser.add_argument('--proxy-socket')
    parser.add_argument('--url')
    parser.add_argument('--expected')
    parser.add_argument('--deny-url', action='append')
    parser.add_argument('--host-target')
    parser.add_argument('--method', choices=('GET', 'HEAD'), default='HEAD')
    parser.add_argument('--check-chromium', action='store_true')
    args = parser.parse_args()
    report = {'checks': inspect_profile(args.memory_mib)}
    if args.host_target:
        try:
            host, port = args.host_target.rsplit(':', 1)
            report['checks']['host_gateway_blocked'] = _check_connection(host, int(port))
        except (ValueError, OSError):
            report['checks']['host_gateway_blocked'] = False
    if args.proxy_socket:
        checks = report['checks']
        checks['proxy_socket_read_only'] = _mount_readonly(Path(args.proxy_socket).parent)
    if args.proxy_socket and args.url:
        try:
            report['proxy'] = proxy_request(args.proxy_socket, args.url, args.expected, args.method)
            report['checks']['proxy_path_works'] = 100 <= report['proxy']['status'] < 400
        except Exception as exc:
            report['checks']['proxy_path_works'] = False
            report['proxy_error'] = str(exc)[:200]
    if args.proxy_socket and args.deny_url:
        results = []
        for target in args.deny_url:
            try:
                denied = proxy_request(args.proxy_socket, target, method='HEAD')
                results.append(denied['status'] == 403)
            except Exception:
                results.append(False)
        report['checks']['denied_targets_blocked'] = bool(results) and all(results)
        if len(results) == 1:
            report['checks']['unauthorized_preview_target_blocked'] = results[0]
    if args.check_chromium:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True, chromium_sandbox=True, channel='chromium')
                try:
                    page = browser.new_page()
                    page.set_content('<!doctype html><title>Forge sandbox probe</title>')
                    report['checks']['chromium_sandbox_works'] = page.title() == 'Forge sandbox probe'
                finally:
                    browser.close()
        except Exception as exc:
            report['checks']['chromium_sandbox_works'] = False
            report['chromium_error'] = str(exc)[:2000]
    print(json.dumps(report, sort_keys=True))
    return 0 if all(report['checks'].values()) else 2


if __name__ == '__main__':
    raise SystemExit(main())
