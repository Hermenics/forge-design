# Forge Website Replication v5.1

Website Replication v5.1 keeps the v5 capture, import, observation, and comparison engine. The capture supervisor now creates a disposable Linux container profile for each run and refuses live or fixture capture unless the installed profile passes `sandbox doctor`.

## Quick start

From `~/forge-design/skills/website-replication`:

```sh
python engine/forge.py sandbox doctor
python engine/forge.py sandbox setup
python engine/forge.py sandbox doctor
```

`setup` builds the browser image in the existing container runtime. It does not install Docker/Podman on the host, invoke `sudo`, or open host ports. The image base is pulled by tag once, pinned by its immutable registry digest, then recorded with the built image ID and dependency hash. The second `doctor` must return `"status": "OK"` before capture is available.

Capture an authorized source page and a local replica preview into fresh output directories:

```sh
python engine/forge.py capture https://authorized.example/ \
  --side source --strategy import --authorized --sandbox required \
  --out .forge-replication/source

python engine/forge.py capture http://127.0.0.1:4173/ \
  --side replica --strategy import --authorized --sandbox required \
  --out .forge-replication/replica
```

The URL examples are placeholders. Confirm permission to observe the source and, separately, to reuse its code/assets before capture or import. Run the replica preview bound to loopback. The relay reaches only that exact HTTP host and port. Capture prints a `run_id`; if cleanup ever reports `BLOCKED`, use that ID with `sandbox cleanup`.

```sh
python engine/forge.py sandbox inspect
python engine/forge.py sandbox cleanup --run-id RUN_ID
```

The capture command requires the sandbox automatically. `--isolated-network` is deprecated and never proves isolation. The legacy `--allow-unsandboxed` option is accepted only for a trusted offline fixture and does not disable Chromium's own sandbox.

## Supported environment

Linux is the reference platform. Rootless Podman is preferred when its profile is enforceable. A local Docker Engine can be used only when its security profile, cgroup v2, real no-egress browser network, proxy path, preview relay, resource limits, and cleanup all pass `doctor`. In this revision the validated Docker Engine profile is homologated and capture is enabled there; rootless Podman 4.9.3 on the same host is blocked (unconfined LSM, no tmpfs inode quota), and Docker Desktop, macOS, Windows, rootless Docker and remote Docker contexts are not homologated. The current per-runtime result is recorded in [runtime compatibility](engine/RUNTIME-COMPATIBILITY.md).

The browser container has `--network none`; all source-site requests cross a run-scoped Unix-socket proxy. The source proxy runs separately with public network access and accepts only validated public destinations on ports 80/443. Replica capture uses a networkless proxy connected only to a host relay socket for the exact loopback preview origin. Neither container publishes a port. See [security boundary and limitations](engine/SECURITY.md) before using the feature.

## Tests and reports

Run the local unit suite from this directory in an environment with the pinned Python requirements:

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
```

Run `tests/test_sandbox_integration.py` on the host with the runtime client and a passing locked profile and it executes the real probes, including a live replica capture with cross-port redirect, cross-port image and WebSocket attempts plus SIGTERM/SIGKILL cleanup. If the runtime or image is unavailable or `doctor` does not pass, the module skips as `NOT RUN` — a skip is never a pass. The package's [v5.1 test report](engine/TEST-REPORT-v5.1.md) records the actual runtime and commands tested for this revision.

`captured` means evidence collection completed; it is not a fidelity verdict. Preserve v5 evidence/report formats and read the [evidence contract](engine/CONTRACT.md) for scope, limits, and verification gates.
