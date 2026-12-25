# Bounded proxy storage and publication checkpoint

**WR-051-13 · High · Resolved for the supported Docker profile.** The audited
`07197ba` run bound the proxy socket and its audit directory from the host
with write access. Browser request budgets and audit writer limits constrained
normal operation. The host filesystem limits still depended on the behavior of
the proxy code.

The supervisor now creates an exact-run Docker local volume backed by a
2 MiB, 32-inode tmpfs for the proxy socket. The browser mounts it read-only.
The proxy has read-only host binds and writes the audit to its own 256 MiB,
8,192-inode tmpfs. The runtime inspects mount access and probes mount type,
flags, byte and inode quotas, socket readiness and cgroup limits in both
proxy modes. The audit exporter checks file type, ownership, links, bytes and
record shape before the host publishes evidence. The supervisor stops the
proxy after taking the snapshot. Events after the snapshot are outside its
coverage. Both service namespaces and scoped destinations remain in force.

Only local rootful Docker on Linux is eligible for the current storage profile.
Podman stays blocked until it can meet the shared-volume constraints.
Cleanup by exact run ID verifies ownership of the volume as well as containers.
If termination happens while Docker is creating a resource, the same scoped
cleanup can be repeated after the daemon finishes.

## Measured on Linux Mint 22.3

- Docker Engine 29.10.1, Linux 7.0.0-44, cgroup v2 and enforcing AppArmor.
  Image ID `sha256:4de54451f1d376d85e5086d1897808c057106fbb2ab9e001a5aa330ba6f1e1de`.
  The six storage, browser access and audit checks passed in the fresh doctor.
- **103 engine tests passed** in 59.479 s, including ten real sandbox
  integration tests and three disposable resource exhaustion tests.
  The SIGINT/SIGTERM cases removed resources and the SIGKILL case verified
  deadline expiry and exact-run recovery. No required test was skipped.
- Chromium smoke preserved the identity `PASS` (303 checks), rejected
  the deliberately broken control as `PARTIAL`, and passed the static import
  check. **19 auxiliary Chromium/FFmpeg tests passed** in 25.979 s.
- A new authorized example.com capture returned the neutral page through the
  scoped source broker at desktop and mobile, with 31 evidence files and
  608,022 bytes. This measures live capture and says nothing about replica
  fidelity.

## Reproduce

From `skills/website-replication`, create a fresh state directory with
`XDG_STATE_HOME`, install `engine/requirements.txt` in a virtual environment,
and run `python engine/forge.py sandbox setup --runtime docker`.
Run `FORGE_TEST_RUNTIME=docker python -m unittest discover -s tests -v` and
`python tests/smoke.py --out /path/to/fresh/smoke`. The CI workflow builds and
probes from the checked-out tree. Run the auxiliary controls with
`RUN_BROWSER_TESTS=1 RUN_VIDEO_TESTS=1 python -m unittest discover -s scripts -p 'test_*.py' -v`
and an installed matching Chromium/Playwright runtime and FFmpeg.

The [previous benchmark iteration](005-benchmark-iteration.md) preserves the
independent, source-assisted and archive/import outcomes, including the
PARTIAL verdicts. A new multi-surface holdout is in progress. Canvas/WebGL
remain individually blocked by the engine gate pending specialized evidence.
The CLI Frontend and autonomous-agent frontend phases are open.
