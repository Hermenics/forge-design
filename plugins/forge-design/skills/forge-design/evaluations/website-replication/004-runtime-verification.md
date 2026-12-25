# Website Replication v5.1 runtime verification

Phase 1 is open. This checkpoint records the runtime hardening batch. The design benchmarks still have independent acceptance work.

## Baseline and prior evidence

The published baseline was `09fe9024ab893b0b9efb18161d21cfddc34c27be`. Its engine matched `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`. A fresh state directory exposed a setup defect. The baseline created `sandbox/runs/work` and later tried to create runs under the missing `sandbox/work`. With the historical state layout in place, the baseline passed 62 tests in 33.9 seconds on the same Docker host.

The experimental branch published validation workflows with temporary engine patches. The verified patch digests are recorded in [the experimental workflow](https://github.com/Hermenics/forge-design/blob/fd5306440a3348436b621b7aa5634f1f36cd9d61/.github/workflows/forge-v51-validation.yml). The fixes now live in the engine and tests. CI checks out the commit under test and archives its commit, tree, profile digests, setup, regression logs and smoke artifacts.

| Existing comparison | Observed result |
| --- | --- |
| Synthetic positive and deliberate mutation | The reference pair passed 303 checks. The mutation returned `PARTIAL` with 74 failures. [Previous CI](https://github.com/Hermenics/forge-design/actions/runs/47538660780) |
| Live Bootstrap Album with archive/import | The static import kept 19 assets and listed 3 missing. The pair had 151 passes and 8 failures, including the missing interactive navigation. [Previous CI](https://github.com/Hermenics/forge-design/actions/runs/47540664365) |
| Attic, independent reconstruction | 368 passes and 101 failures. Initial desktop delta was 2.6773% changed pixels, MAE 1.9342. [Run](https://github.com/Hermenics/forge-design/actions/runs/47541636212) |
| Attic, independent reconstruction with authorized original artwork | Same reference and spec. Swapping the mark and three SVG posters lowered initial desktop delta to 2.1358%, MAE 1.8098. Mobile was 5.7024%, MAE 4.7437. The pair remained `PARTIAL` at 368 passes and 101 failures. [Run](https://github.com/Hermenics/forge-design/actions/runs/47542216809) |

The Attic archive contains real paired desktop and mobile action states, absolute motion samples and heatmaps. All five interaction cases passed per side and viewport. Remaining failures include 49 pixel checks, 44 literal-text checks, six document-height checks and two section checks. Five of the failed checks concern motion. The two Attic runs are an artwork ablation of one case. The workflow accepted `verify` exit 3 to archive a measured `PARTIAL`. Its reported build check compiled the Python engine. The complete benchmark needs an explicit build or startup check for the replica.

## Changes and verification

| Finding | Implementation and evidence |
| --- | --- |
| WR-051-01 · High | Narrowed the browser seccomp profile. Mount and tracing allowances were removed. Legacy `clone` has argument masks, `unshare` allows the observed user-namespace flag and `clone3` returns ENOSYS. Real Chromium Sandbox startup passed. [Profile rationale](003-seccomp-candidate.md) · [Docker 29.10.1 dependency](https://github.com/moby/moby/blob/docker-v29.10.1/go.mod) · [Moby seccomp v0.3.0](https://github.com/moby/profiles/blob/seccomp/v0.3.0/seccomp/default.json) |
| WR-051-02/03 · High | Browser and source proxy run without network interfaces beyond loopback. A per-run host broker validates the reviewed origin, resolves all answers, rejects non-public results and dials a numeric address. Tests cover pre-DNS denial, DNS mixed answers, broker timing and credential-free HTTPS through the topology. Opaque CONNECT is scoped to the declared authority and destination socket. The unprivileged host broker remains trusted. |
| WR-051-04 · High | Browser, proxy and broker have deadlines independent of the supervisor. Real tests distinguish process expiry from later cleanup of container objects, sockets, state and staging. SIGINT and SIGTERM clean the active capture. SIGKILL recovery also exercised an active two-container CLI run. |
| WR-051-05 · Medium | Playwright 1.57.0 remains pinned. The synchronous capture lifecycle schedules close with the compatible private coroutine and records failures. The real local page receives disconnect code 1008. Separate cross-port image and redirect decoys receive no requests. [Playwright WebSocketRoute](https://playwright.dev/python/docs/api/class-websocketroute) |
| WR-051-06 · High | Docker's effective endpoint and daemon identity are checked, along with the engine hash, profile and image. Doctor requires sandbox probes to report explicit booleans and exit successfully. The host-gateway listener has a positive control. Replica/source probes, worker checks and cleanup contribute to the attestation. |
| WR-051-07 · Medium | Evidence transfer checks entry count, paths, bytes, digest and deadline. Interrupted receivers close the active socket. Staging is tied to the run record, audit bytes are checked and sealed before publication, and the atomic Linux rename refuses an existing destination. Tests cover damaged evidence, deadline, path caps, interrupted sockets, unsafe recovery paths and an existing empty output directory. |
| WR-051-08 · Medium | The motion comparator now normalizes computed transforms and compares basis, translation and perspective at absolute timestamps. The negative fixture still fails the motion checks. |

Two independent reviewers audited confinement and lifecycle using GPT-6.2 Sol, medium reasoning. The integration checks and smoke runs use Linux Mint 22.3, kernel `7.0.0-44-generic`, Docker 29.10.1, cgroup v2, enforcing AppArmor and Playwright 1.57.0. The seccomp digest is `b98bcbfa84e451041df52f27dce976c27f4abd6b7181d177fb9c6b20d6b3bd3f`. The Docker image was built under a separate local tag and the attestation under a separate state directory.

The hardened tree passed 99 tests in 52.6 seconds with the pinned host dependencies, including nine real sandbox integration tests and three additional bounded resource probes. A child triggered one cgroup OOM kill under 48 MiB with swap disabled. The kernel refused another fork at eight PIDs. A separate 64 KiB/eight-inode tmpfs reported ENOSPC at both limits. These deliberately small ceilings verify kernel enforcement in disposable containers.

The synthetic positive, negative and import smoke ran on actual Chromium. The imported static initial state had 0% changed pixels and MAE 0 at 1440×900 and 390×844, with four assets and zero absent. The neutral live page capture opened the expected title in both viewports and produced 31 evidence files. It established live capture only. The auxiliary suite passed all 19 cases in 32.2 seconds, including its Chromium and FFmpeg cases.

## Next phase gate

Rerun the full suite on the published tree and keep results tied to that tree. Podman and other profiles remain outside the validated scope. Audit records are bounded, and a writer-side storage error can still lose an event. The proxy's writable socket and audit bind mounts use host storage. A kernel-enforced byte/inode quota for those binds is still open if the threat model assumes a compromised proxy. The resource probes validate container cgroups and tmpfs. The browser has unsupported rendering surfaces and WebSocket-dependent behavior remains limited.

Run positive and negative controls, then new authorized benchmark pairs under independent, source-assisted and archive/import conditions. Freeze observation specs and thresholds before giving the executors their briefs. A fresh third-party public page can establish capture, but full replication evidence requires authorization to reuse the parts actually reused. The Attic and Bootstrap comparisons remain regression evidence, with their original verdicts. CLI Frontend and the autonomous-agent frontend phases remain pending.
