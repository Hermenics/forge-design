# Install Website Replication v5.1

This update is scoped to `skills/website-replication/`; keep the matching engine, docs, and tests together. It does not change Forge Design's top-level routing or any other subskill.

## Requirements

- Linux with Python 3.10 or newer.
- A local rootful Docker Engine accessible to the current user, with support for a Docker `local` volume backed by quota-enforced tmpfs. No runtime is installed automatically and no command uses `sudo`.
- cgroup v2, the runtime's default seccomp filter, and AppArmor or SELinux enabled. The runtime must enforce non-root containers and hard memory/CPU/PID limits.
- Network access during `sandbox setup` to fetch the pinned Playwright base image and Python dependencies. Capture itself still requires a passing profile and follows the sandbox policy.
- The browser container runs with the pinned, default-deny `engine/seccomp-chromium.json`. Read the [security review](engine/SECURITY.md) for the allowed syscall arguments and sandbox assumptions. A runtime that rejects an explicit seccomp profile, or a kernel that forbids unprivileged user namespaces inside containers, will fail `doctor` and keep capture blocked.

Docker Desktop, macOS, Windows, remote Docker contexts, and rootless Docker are not homologated by this release. A runtime being installed is not sufficient; `doctor` must pass on that machine.

## Prepare the sandbox

```sh
cd ~/forge-design/skills/website-replication
python engine/forge.py sandbox doctor
python engine/forge.py sandbox setup
python engine/forge.py sandbox doctor
```

The first `doctor` can report `BLOCKED` when no image profile is present. `setup` then builds the isolated browser image locally, records the immutable base digest and resulting image ID under `${XDG_STATE_HOME:-~/.local/state}/forge-design/website-replication/sandbox/`, and runs the disposable integration probes. Proceed only if the last command returns `"status": "OK"` and `"supported": true`. Otherwise use [troubleshooting](engine/TROUBLESHOOTING.md); do not remove controls or run live capture as a fallback.

No daemon setting, host firewall rule, runtime socket mount, privileged container, or host package install is created by the skill. Docker Engine itself may use a root-owned daemon; Docker users are already trusted with that daemon, while the browser container receives no daemon socket. Containers share the host kernel, so this is not VM isolation.

## Capture

For a local replica, start the preview server bound to `127.0.0.1` and use a fresh directory:

```sh
python engine/forge.py capture http://127.0.0.1:4173/ \
  --side replica --strategy import --authorized --sandbox required \
  --out .forge-replication/replica
```

Use `source-assisted`, `import`, or `independent` only as defined in the v5 contract. Local preview access is relayed to the exact loopback host and port supplied in the replica URL. HTTPS CONNECT is available for public source requests, but it is opaque to the proxy; see [security limitations](engine/SECURITY.md).

For a live source, require `source_capture.supported: true` in the current doctor output. Use an authorized URL with `--side source` and pass each reviewed dependency with `--allow-origin https://assets.example`. The URL's own origin is included automatically.

For a trusted repository fixture, pass `--fixture tests/fixtures/site.html`. Fixture capture stays in a `--network none` container and blocks all HTTP(S) requests. `--allow-unsandboxed` is a deprecated fixture-only compatibility option; Chromium Sandbox stays enabled and the Forge container is still mandatory.

## Inspect, clean, and test

The supervisor normally removes the run's containers and temporary files before returning. The CLI prints a `run_id` for recovery and audit:

```sh
python engine/forge.py sandbox inspect --run-id RUN_ID
python engine/forge.py sandbox cleanup --run-id RUN_ID
```

Cleanup requires the recorded runtime and exact run ID and removes only containers and the socket volume with matching Forge labels and names. A later `doctor`, `setup`, or capture recovers state left by an abrupt process death. Never use a broad container prune to clean a Forge run.

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
python -m unittest tests.test_sandbox_integration -v
```

The integration module must run on the host with the runtime client and a locked image whose `doctor` passes; it then exercises the real no-egress probes, a replica capture through the preview relay, and SIGTERM/SIGKILL cleanup. If the runtime, image or profile is unavailable it reports `NOT RUN`, which is not a pass. Review [the test report](engine/TEST-REPORT-v5.1.md), [runtime matrix](engine/RUNTIME-COMPATIBILITY.md), and [troubleshooting](engine/TROUBLESHOOTING.md).
