# Changelog

## v5.1 observation and import fixes

- Require specialized evidence for unsupported surfaces first observed after scroll or interaction. Disable outbound Chromium Autofill predictions while preserving page-origin denials.
- Replace writable proxy host binds with a quota-verified socket volume and private audit tmpfs. Validate the audit snapshot before publishing and recover volumes by exact run ID. This profile requires local rootful Docker on Linux.

- Add a loopback reference mode for authorized local multi-route benchmarks, with an explicit evidence scope.
- Preserve anchor scroll on return, reset through a blank document between cases, and sample visible or hidden checkpoints after CSS transitions settle.
- Scope Chromium's proxy to the capture context and disable its address-bar AI eligibility probe while retaining Playwright's defaults.
- Keep an intentional empty data favicon without reporting a missing asset.

## v5.1 hardening

- Added an exact origin scope to the browser, proxy and a separate host egress broker. The source proxy now runs with runtime `none` networking.
- Require `doctor` to verify the proxy namespace, broker denial of an unlisted origin and the permitted HTTPS path before a source profile can be attested.
- Narrowed the candidate Chromium syscall filter to the observed user-namespace startup requirements. Chromium integration on the exact profile remains a release gate.
- Added worker deadlines inside containers and bound saved doctor results to the engine files and local runtime identity. Missing, failed or unverified checks block attestation.
- Recover the private evidence stage after supervisor loss. Bound host transfer time and path entries, and seal proxy audit evidence before publishing.
- Record WebSocket close failures and limit blocked-request URL evidence to origin data. Use real Chromium coverage for the disconnected socket close.
- Verify computed transforms at absolute motion samples and run CI directly from the published Git tree.

## v5.1 — Forge Sandbox

- Added per-run hardened Linux browser and proxy containers with automatic cleanup and orphan recovery.
- Added `sandbox doctor`, `setup`, `inspect`, and run-scoped `cleanup` commands. Capture always requires the managed sandbox; `--isolated-network` is deprecated and never used as proof.
- Removed browser network interfaces/routes using runtime `none` networking. Added a UDS-only proxy path for source capture and a separate exact-origin loopback preview relay for replica capture.
- Strengthened DNS validation, public IP checks, numeric address pinning, request framing/method/credential policy, WebSocket routing, byte/time/concurrency caps, and bounded audit output.
- Added hard container/cgroup/tmpfs/inode limits, read-only engine/fixture/spec mounts, non-root execution, seccomp/LSM checks, no-new-privileges and Chromium Sandbox validation.
- Added real runtime/network integration tests, compatibility matrix, sandbox install guide, ADR, security review and troubleshooting guide.
- Fixed IPv4/loopback and explicit-port edge cases, DNS rebinding/mixed-answer handling, unsafe proxy audit details, state-directory symlink handling, runtime selection, and stale profile attestation.
- Added a pinned default-deny `seccomp-chromium.json` so Chromium starts with its own sandbox enabled under Docker; the profile hash is part of the image lock.
- Fixed a critical WebSocket deadlock: the synchronous route `close()` blocked the Playwright event loop, hanging any page with a WebSocket until the run deadline. Attempts are now recorded and closed through the event loop.
- Fixed isolation-gate ordering so a direct `browser_session` call without the supervisor fails with the intended `BLOCKED` error instead of an import error.
- Verified end to end on Docker Engine 29.10.1 / Linux Mint 22.3: `doctor` OK, six real-container integration tests passing, and a live authorized `source` capture through the Unix-socket egress proxy. Rootless Podman 4.9.3 remains blocked (unconfined LSM, no inode quota); Docker Desktop, macOS, Windows, rootless and remote Docker are not homologated.
- Kept the v5 report/evidence formats, importer, comparators, and v4 helper scripts.

## v5

- Evidence-led website capture/import/verification engine with spatial, textual, responsive, temporal, and route aggregation checks.
