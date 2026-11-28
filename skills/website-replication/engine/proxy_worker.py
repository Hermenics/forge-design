"""Disposable sandbox egress proxy entry point."""
from __future__ import annotations

import argparse
import ipaddress
import os
from urllib.parse import urlsplit

from egress import ProxyServer


def local_origin(value):
    parsed = urlsplit(value)
    if parsed.scheme != 'http' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Replica origin must be plain HTTP loopback')
    if parsed.path not in ('', '/') or parsed.query or parsed.fragment:
        raise ValueError('Replica origin must not include a path, query, or fragment')
    host = parsed.hostname.rstrip('.').lower()
    if '%' in host:
        raise ValueError('IPv6 zone identifiers are not accepted for the preview')
    if host != 'localhost':
        try:
            if not ipaddress.ip_address(host).is_loopback:
                raise ValueError('Replica origin must be loopback')
        except ValueError as exc:
            raise ValueError('Replica origin must be loopback') from exc
    port = parsed.port if parsed.port is not None else 80
    if not 1 <= port <= 65535:
        raise ValueError('Invalid replica preview port')
    return ('http', host, port)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--socket', required=True)
    parser.add_argument('--audit', required=True)
    parser.add_argument('--policy', choices=('source', 'replica'), required=True)
    parser.add_argument('--origin')
    parser.add_argument('--preview-socket')
    args = parser.parse_args()
    replica = args.policy == 'replica'
    if replica and (not args.origin or not args.preview_socket):
        parser.error('replica policy requires an exact origin and preview relay socket')
    if not replica and (args.origin or args.preview_socket):
        parser.error('source policy cannot use a local preview relay')
    local = local_origin(args.origin) if replica else None
    server = ProxyServer(local, replica, args.socket, args.preview_socket, args.audit)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
