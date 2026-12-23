# Forge Sandbox installation and use

The sandbox is managed by the Website Replication CLI. It requires Linux, Python 3.10+, a local rootful Docker Engine managed by a non-root user, cgroup v2, seccomp, and AppArmor or SELinux. No runtime is installed automatically, and setup never invokes `sudo` or changes host firewall settings. See [runtime compatibility](RUNTIME-COMPATIBILITY.md) for which profiles are homologated.

## Install the image profile

```sh
# From the directory containing the website-replication SKILL.md
python engine/forge.py sandbox doctor
python engine/forge.py sandbox setup
python engine/forge.py sandbox doctor
```

`setup` checks the current runtime, pulls the Playwright base image only when no immutable base lock exists, pins the registry digest, builds a local image with the current requirements, records the image ID and hashes in `${XDG_STATE_HOME:-~/.local/state}/forge-design/website-replication/sandbox/`, and runs disposable network/container probes. It does not modify host Python packages or install the container runtime. A final `doctor` must report `status: OK` and `supported: true`; otherwise capture remains blocked.

The base image pull/build needs registry and package-index access. Captures do not share the setup-time registry credentials or host environment. To rebuild after changes to `Dockerfile.sandbox` or `requirements.txt`, run `setup` again. The base is kept pinned in the local profile for repeatability; changing it requires a deliberate profile refresh and a new test report.

## Run capture

The capture command creates and checks its per-run resources. Live source capture also requires `source_capture.supported: true` in the current doctor output. The source proxy has the same network mode as the browser. It reaches the host broker through only its run's Unix socket.

```sh
python engine/forge.py capture http://127.0.0.1:4173/ \
  --side replica --strategy import --authorized --sandbox required \
  --out .forge-replication/replica
```

Use actual authorized URLs. Bind the local preview server to `127.0.0.1` or `::1`. The host relay forwards only to that exact HTTP origin; it cannot select another host or port. The browser has no network interface. Source requests go through the separately constrained proxy. See [security](SECURITY.md) for CONNECT and residual-risk limits.

Fixtures under `tests/fixtures/` also run in the sandbox with no network. The compatibility flag `--allow-unsandboxed` is accepted only with a trusted fixture and does not turn off Chromium Sandbox. `--isolated-network` is deprecated and ignored; it cannot authorize an unsandboxed capture.

## Inspect and recover

The capture output contains a run ID. The management commands accept only exact run IDs and remove only the matching Forge resources:

```sh
python engine/forge.py sandbox inspect
python engine/forge.py sandbox inspect --run-id RUN_ID
python engine/forge.py sandbox cleanup --run-id RUN_ID
```

Cleanup uses the runtime recorded for that ID; supplying a different runtime is refused. On ordinary completion and SIGINT/SIGTERM, the supervisor removes the browser/proxy containers and temporary sockets. A later `doctor`, `setup`, or capture removes abandoned resources after SIGKILL or supervisor failure. No command runs a global prune.

The exact host compatibility result and test commands are in [the v5.1 test report](TEST-REPORT-v5.1.md) and [runtime matrix](RUNTIME-COMPATIBILITY.md). Runtime integration tests skipped due to missing setup are `NOT RUN`, not passed.
