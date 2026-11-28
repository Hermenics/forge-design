# Website Replication v5.1 test report

**Overall: COMPLETE for the Docker Engine profile on the validation host.** `doctor` returns `status: OK`, the real-container integration module passes, a live authorized capture completed end to end through the sandbox, and the v5 regression suite is green. Rootless Podman, Docker Desktop, macOS, Windows and rootless/remote Docker remain **NOT HOMOLOGATED**, and this report says so explicitly.

## Validation host

| Item | Observed value |
| --- | --- |
| OS / kernel | Linux Mint 22.3 (Ubuntu 24.04 base) / Linux 7.0.0-44-generic |
| Container runtime | Docker Engine 29.10.1, rootful local Unix-socket context, cgroup v2 |
| Runtime controls | seccomp mode 2, AppArmor enforcing (`docker-default (enforce)`) |
| Podman | 4.9.3 rootless installed and probed; **BLOCKED** (see matrix) |
| Browser image | `sha256:fe21144204121576ff2dc8e18bae6618e622b313095f115345b8aa068afc1c61` |
| Pinned Playwright base | `mcr.microsoft.com/playwright/python@sha256:3de745b23fc4b33fccbcb3f592ee52dd5c80ce79f19f839c825ce23364e403c1` |
| Chromium seccomp profile | `engine/seccomp-chromium.json` (default-deny, hashed into the profile lock) |

## Results

| Command / probe | Result |
| --- | --- |
| `python engine/forge.py sandbox setup --runtime docker` | **OK**; image built, digest/image ID/build-input hash locked, disposable probes executed. |
| `python engine/forge.py sandbox doctor --runtime docker` | **OK, `supported: true`** — "All disposable container checks passed." |
| `python engine/forge.py sandbox doctor --runtime podman` | **BLOCKED**; `No active AppArmor or SELinux profile was reported.` |
| Host suite, `python -m unittest discover -s tests -p 'test_*.py'` (with `FORGE_TEST_RUNTIME=docker`) | **62 passed, 0 failed** in ~31 s, including the six real-container integration tests. |
| Locked image, `--network none`, `--read-only`, non-root, `cap-drop ALL` | **56 passed, 1 skipped**; the skip is the runtime integration class because Docker is intentionally unavailable inside that container. |
| Live source capture of `https://example.com/` through the sandbox | **captured**; 15 evidence files, 246,092 bytes, 2.62 s, `transport: unix-egress-proxy`, 2 network metadata records, 0 blocked, 0 page errors. |
| `python engine/forge.py sandbox inspect --runtime docker` after runs | **OK**; zero Forge containers or networks left behind. |
| Capture gate with the legacy flags | **Blocked as intended**; no output directory created, `--isolated-network` had no effect. |
| Python syntax compilation of all engine/test modules | **Passed**. |

### Real isolation checks that pass

Inside the actual browser container: only its loopback interface; no IPv4 route and no external IPv6 route (only loopback plus Linux's explicit reject route); direct public IPv4/IPv6 TCP, DNS over TCP and UDP, and QUIC-like UDP all fail; private, reserved, host-loopback, host-gateway and cloud-metadata targets fail; no runtime socket and no host home/credential files; seccomp mode 2, `NoNewPrivs:1`, `CapEff=0` and an enforcing AppArmor profile; read-only root, tmpfs flags/inode limits, `nofile`, memory/CPU/PID cgroup ceilings and the image lock all match the requested configuration; Chromium starts with `chromium_sandbox=True` and renders a page.

Through the proxy: a credential-free `HEAD https://example.com/` succeeds; private, loopback and metadata destinations are rejected; a real mixed public/private DNS answer is rejected as a whole; malformed CONNECT authorities are logged as `<invalid-target>`; the replica preview is reachable only through the fixed relay.

### Capture-behavior checks (real browser, real containers)

| Scenario | Result |
| --- | --- |
| Replica capture with a cross-port image request, a redirect to another loopback port, and an HTTPS WebSocket attempt | **Passed**: the capture completed and recorded the WebSocket and the forbidden cross-port URL as blocked; the decoy server on the other loopback port received **zero** requests. |
| Supervisor SIGTERM during an active capture | **Passed**: exit code 143, no Forge containers or run state left. |
| Supervisor SIGKILL (orphan recovery) | **Passed**: the next recovery pass removed the labelled container and run state. |
| Evidence transfer | **Passed**: bounded files are streamed over a one-run Unix socket, revalidated on the host, then written to the fresh output directory. |

### Defects found and fixed during this validation

- **WebSocket route deadlock (critical).** Calling the synchronous `WebSocketRoute.close()` inside a WebSocket route handler blocks the Playwright event loop, so any page containing a WebSocket hung until the run deadline. The handler now records the attempt and closes the socket through the event loop; the regression is covered by the real integration test above.
- **Isolation gate ordering.** `browser_session` imported Playwright before checking the supervisor gate, so a direct call on a host without Playwright raised `ModuleNotFoundError` instead of the required `BLOCKED` error.
- **Chromium sandbox under the runtime's default seccomp.** The default profile blocks Chromium's user-namespace sandbox setup; a pinned default-deny `seccomp-chromium.json` now permits exactly the sandbox's namespace/`chroot` syscalls while capabilities stay empty.
- Image/build-input lock now includes the seccomp profile; Podman-specific inspection (log driver, capability and ulimit formats) and `nr_inodes` rejection are handled without being silently treated as success.

## Reproduction

From `~/forge-design/skills/website-replication`:

```sh
python engine/forge.py sandbox setup --runtime docker
python engine/forge.py sandbox doctor --runtime docker
FORGE_TEST_RUNTIME=docker python -m unittest discover -s tests -p 'test_*.py' -v
python engine/forge.py capture https://example.com/ --side source --strategy import \
  --authorized --sandbox required --views desktop --out /tmp/forge-e2e-source
python engine/forge.py sandbox inspect --runtime docker
```

Networkless regression run inside the exact image:

```sh
docker run --rm --network none --user 1000:1000 --read-only \
  --cap-drop ALL --security-opt no-new-privileges:true \
  --env HOME=/tmp/forge-home --env TMPDIR=/tmp \
  --env PYTHONPATH=/opt/forge/engine:/opt/forge/scripts \
  --tmpfs /tmp:rw,size=256m,mode=1777 \
  --mount type=bind,source="$PWD",target=/opt/forge,readonly --workdir /opt/forge \
  sha256:fe21144204121576ff2dc8e18bae6618e622b313095f115345b8aa068afc1c61 \
  python3 -m unittest discover -s tests -p 'test_*.py'
```

## Not run / material limits

Rootless Podman, Docker Desktop, rootless Docker, remote Docker contexts, macOS and Windows were not homologated. Podman 4.9.3 was probed: Chromium starts with its sandbox enabled and the network probes pass, but the container reports an unconfined LSM and the CLI rejects the tmpfs inode quota, so `doctor` blocks it. Resource limits were read back from real containers; destructive exhaustion tests (OOM, PID exhaustion, byte-cap overflow by a hostile page) were not run. SIGINT was not exercised end to end (SIGTERM and SIGKILL were). HTTPS CONNECT remains opaque, the source proxy has no per-run hostname allowlist, containers share the host kernel, and rootful Docker's daemon keeps host-root authority. The live capture used a neutral public page; no third-party site content was redistributed. See [security review](SECURITY-REVIEW.md) and [runtime compatibility](RUNTIME-COMPATIBILITY.md).
