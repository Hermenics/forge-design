# Forge Sandbox v5.1 security review

This report describes the historical validation at `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`. See the [source egress checkpoint](../../../evaluations/website-replication/002-source-egress.md) for the current controls and outstanding work.

## Decision

**Live and fixture captures are enabled on the validated Linux Docker Engine profile, and remain blocked everywhere else.** With the pinned default-deny `seccomp-chromium.json`, Chromium starts with its sandbox enabled inside the hardened container, so the browser-based checks that were previously unrun (cross-port redirect, cross-port image, HTTPS WebSocket, SIGTERM cleanup) now execute and pass. Rootless Podman was installed and probed on this host and is deliberately blocked by `doctor` because its container reports an unconfined LSM and its CLI rejects the tmpfs inode quota. Docker Desktop, macOS, Windows, rootless Docker and remote contexts remain not homologated.

This review covers the v5.1 sandbox supervisor, browser/proxy topology, egress policy, preview relay, CLI integration, and tests in this skill. It does not certify a website, a different host/runtime, the upstream image publisher, or the shared host kernel.

## Findings and controls

| Priority | Finding | Current disposition |
| --- | --- | --- |
| Blocker | Chromium user-namespace sandbox startup failed under the runtime's default seccomp filter. | The historical pinned default-deny Chromium profile enabled startup and allowed several other namespace, mount and tracing calls. The current profile narrows those allowances and retains Chromium Sandbox. Its hash is part of the image lock. |
| Residual | Source proxy has public bridge networking; its Python destination policy is the restriction on proxy egress. A compromised proxy process could bypass that application policy. | Browser has no network interface and reaches only a run-scoped Unix socket; proxy is isolated from replica relay mode and runs non-root with resource limits. |
| Residual | HTTPS `CONNECT` is an opaque TCP tunnel to validated public port 443. | No claim of encrypted-method, cookie, path, redirect, or WebSocket inspection; browser-side request routing remains an additional policy layer. |
| Residual | Containers share the host kernel; rootful Docker's daemon has host-root authority. | No privileged container or runtime socket is mounted in the browser; this is not VM isolation. |
| Residual | A public GET or a same-origin preview GET can mutate state. | Authorization is required; no forms, account changes, payments, authenticated requests, or destructive flows. |
| Residual | Image digest and local image ID are pinned, but registry signatures/provenance are not verified. | Integrity checks detect local image/build-input drift; upstream trust remains external. |

## Implemented boundary

The browser runs in a disposable runtime `none` network namespace with only loopback, no published ports, no external routes, and no runtime socket or home-directory mounts. Its local TCP forwarder can reach only a run-scoped Unix socket. Source runs use a separate non-root proxy container with bridge networking; replica runs use a networkless proxy and a host relay fixed to one explicit HTTP loopback host and port. The relay allows GET/HEAD without a body or credentials, caps headers, connections, response bytes and run bytes, and shuts active sockets down during cleanup.

Both containers use a read-only root filesystem, non-root UID/GID, dropped capabilities, `no-new-privileges`, active AppArmor/SELinux, private IPC, bounded shared memory, memory/CPU/PID/file-descriptor limits, bounded logs and hardened tmpfs. The browser uses the pinned seccomp profile. The proxy inherits the runtime default. Browser evidence has byte and inode quotas and is revalidated on the host before copy. Per-run labels and generated names scope cleanup. The historical SIGKILL test exercised orphan recovery on a disposable container.

The proxy validates every DNS answer before connecting to a numeric address. It rejects private, reserved, loopback, link-local, multicast, mapped-private IPv4, scoped IPv6, mixed public/private answers, and additional protocol special-use ranges. External destinations are limited to ports 80/443, with HTTPS CONNECT restricted to 443. Plain HTTP is GET/HEAD only, with credentials, request bodies, ambiguous framing, and `Referer` forwarding rejected. Blocked-target audit entries are bounded and omit paths and queries; malformed CONNECT authorities are replaced with `<invalid-target>`. A real-request regression test verifies that query-like strings and userinfo in malformed CONNECT authorities are not logged.

## Validation evidence

On Linux Mint 22.3, kernel 7.0.0-44-generic, Docker Engine 29.10.1 (rootful, local Unix endpoint, cgroup v2, AppArmor enforcing, pinned Chromium seccomp profile), real container probes passed for no direct IPv4/IPv6/TCP/UDP/QUIC/DNS egress, private and metadata endpoints, the host-gateway probe from the browser namespace, the preview relay path, public HTTPS via the proxy, forbidden proxy targets, actual mixed DNS answers, resource configuration/readback, image lock, Chromium Sandbox startup, a live `source` capture of a neutral public page, and SIGKILL orphan recovery. A real replica capture confirmed that a cross-port redirect, a cross-port image request and an HTTPS WebSocket attempt are all recorded as blocked with zero requests reaching the decoy server, and supervisor SIGTERM removed all run resources.

One defect found here is security-relevant and now fixed: the synchronous `WebSocketRoute.close()` call inside a WebSocket route handler deadlocked the Playwright event loop, so a page containing a WebSocket could stall the run until its deadline instead of being blocked promptly. The handler now records the attempt and closes the socket through the event loop. The isolation gate was also moved ahead of the Playwright import so a direct call without the supervisor fails with the intended `BLOCKED` error rather than an import error.

The exact commands, counts, versions and unrun checks are in [the v5.1 test report](TEST-REPORT-v5.1.md) and [runtime matrix](RUNTIME-COMPATIBILITY.md). Only that Docker profile is homologated. Rootless Podman (LSM unconfined, no inode quota), Docker Desktop, macOS, Windows, rootless Docker and remote Docker contexts are **not homologated**.

## Limits

Playwright routing does not replace the network boundary. It enforces GET/HEAD and blocks browser-level credentials/WebSockets for the intended capture process, but the proxy does not decrypt HTTPS CONNECT. The proxy also has no reviewed per-run hostname allowlist. Runtime/kernel vulnerabilities, malicious public responses, a compromised proxy, local preview behavior, mutable remote GET side effects, and upstream image supply-chain risks remain relevant. Stop when any required check is failed, skipped, stale, or unknown; never use an unsandboxed fallback to obtain a capture.
