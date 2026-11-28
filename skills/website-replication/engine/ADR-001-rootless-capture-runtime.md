# ADR-001: Forge Sandbox isolation boundary

- **Status:** Accepted and homologated for the validated Linux Docker Engine profile (see the v5.1 test report); every other runtime profile stays blocked until `doctor` passes on that host.
- **Date:** 2026-11-28
- **Decision scope:** Isolated execution for authorized Website Replication captures.

## Context

The v5 engine ran Playwright and its local proxy as host processes. The `--isolated-network` flag represented an operator claim; it did not establish OS-level network isolation. Live and fixture capture needed a disposable runtime, a no-egress browser, hard resource limits, a constrained way to reach the proxy and exact local preview access.

## Decision

Use a per-run browser container with the runtime's `none` network mode. The browser reaches the source proxy only through a loopback TCP forwarder that connects to a mounted Unix socket. For source capture, a separate hardened proxy container runs on the runtime's bridge and can reach public networks. For replica capture, the proxy also uses `none` networking and connects through a separate Unix socket to a host relay. That relay is configured once for one exact HTTP loopback host/port, accepts only GET/HEAD, and does not allow the browser to choose an upstream.

No host or internal bridge is shared with the browser. The design avoids published ports, host networking, privileged containers, runtime sockets, host-home mounts, persistent profiles and credentials. Container configuration is inspected after creation, and `doctor` probes the network behavior from the actual browser container. Containers, sockets and state are labeled/scoped to one run and cleaned by ID.

Prefer rootless Podman when its profile passes. A local Docker Engine can be eligible when the server uses a local context, cgroup v2, seccomp, AppArmor/SELinux, and the actual runtime probes pass. The rootful Docker daemon remains host-root authority. Rootless Docker is not enabled until bind-mounted Unix-socket ownership is validated. Docker Desktop, macOS and Windows are not homologated.

## Consequences and limits

The browser cannot route packets directly to the host, DNS, IPv4/IPv6 internet, UDP or arbitrary host ports. Its pinned default-deny seccomp profile permits the user-namespace operations Chromium needs; a real Chromium launch test passed with zero effective capabilities, `no-new-privileges`, seccomp mode 2 and Docker's enforcing AppArmor profile. The proxy applies DNS all-answer checks, numeric pinning, public-address validation, destination port limits, byte/time/concurrency bounds and a bounded audit log. The relay limits requests to one exact loopback origin. Resource limits use cgroups and tmpfs byte caps rather than relying only on Python RSS polling. Docker additionally enforces tmpfs inode limits; Podman 4.9.3's CLI rejects `nr_inodes` and remains ineligible until that quota is enforceable.

The proxy's source container has bridge networking; its own destination policy is enforced by application code, not a separate host firewall. A proxy compromise could bypass that code policy. HTTPS CONNECT is opaque and can carry arbitrary TLS traffic to public port 443. Browser-side Playwright blocks non-GET/HEAD requests and WebSockets, but the proxy does not inspect encrypted HTTP methods or content. The proxy does not enforce a hostname allowlist. A Docker/container/kernel vulnerability remains in scope because containers share the host kernel. This is weaker than VM or separate-kernel isolation.

The image base is resolved by immutable digest and the final image ID is locked locally, but publisher signature/provenance is not verified. `doctor` is the runtime gate; daemon availability or image build alone does not enable capture. Unsupported or untested profiles fail closed.

## Rejected alternatives

- The `--isolated-network` boolean as a substitute for enforcement.
- Browser container on bridge/host networking and public proxy port.
- Arbitrary host port forwarding or generic localhost proxy for replica preview.
- Privileged containers, runtime socket mounts, home/profile mounts, or disabling Chromium Sandbox.
- Broad resource prune or cleanup without an exact run ID.
- Claims of TLS method inspection without TLS termination and implementation.
