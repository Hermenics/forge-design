# Website Replication v5.1 · audit checkpoint 001

For the follow-up implementation and its verification status, see [source egress checkpoint 002](002-source-egress.md).

The audit candidate is ready for review on an eligible Linux test host. Phase 1 is still open. The verified starting point was `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`, the only remote branch head at the time of inspection. The candidate has no remote release. The historical 62 passes, six real-container cases and public capture apply to that commit and the Linux Mint Docker host recorded in `engine/TEST-REPORT-v5.1.md`.

## Findings

| ID | Priority | Cause and disposition |
| --- | --- | --- |
| WR-051-01 | High | The pinned seccomp filter allows `clone`, `clone3`, `unshare`, `setns`, `mount`, `umount`, `umount2`, `pivot_root`, `ptrace`, and `process_vm_*` in an unconditional group. The conditional duplicate `setns` rules do not narrow that group. Moby's reference filters ordinary `clone` by architecture and argument mask, handles `clone3` without `CAP_SYS_ADMIN` with `ENOSYS`, gates mount and namespace operations on `CAP_SYS_ADMIN`, and conditions tracing on kernel version or capabilities. The upstream reference is a comparison point rather than proof of the Docker 29.10.1 filter installed on the historical host. No change to the filter was made. Test Chromium's required namespace creation and remove unnecessary permissions incrementally on the actual runtime. |
| WR-051-02 | High | The source proxy has bridge connectivity. Its Python checks do not constrain the same process if it is compromised. The candidate blocks ordinary live source capture, including with a valid browser doctor record. Fixture and replica modes continue to depend on their verified networkless runtime and exact preview relay. The fixed doctor probe can check a HEAD through the application proxy. |
| WR-051-03 | High | In the baseline every otherwise public destination was eligible for DNS and numeric pinning. The candidate requires exact origins in the production Unix-socket source proxy. It checks the HTTP URL or CONNECT authority before resolution and uses the same scope in the browser source worker. The explicit seed and repeatable reviewed origins use default scheme ports. IP and DNS checks still apply after authorization. |
| WR-051-04 | High | The host waiting on an attached browser provided the deadline, while SIGKILL orphan recovery depended on a later run. Both workers now start under GNU `timeout` inside their containers. The browser has the requested deadline and the preview proxy has the requested deadline plus 90 seconds, measured from their own starts. The host still handles resource removal. Host execution of the wrapper passed. Docker proof of expiry after supervisor loss is pending. |
| WR-051-05 | Medium | The synchronous WebSocket close path can deadlock the routing callback. Playwright's public asynchronous close method is available in its async API, but this engine uses the synchronous lifecycle and the pinned 1.57.0 private bridge. The candidate records callback and task failures, keeps the route disconnected from the origin server and records the origin of the denied connection. Real Chromium regression is pending. |
| WR-051-06 | Medium | Previous doctor records were tied to kernel, runtime, and image. Engine code is mounted separately and could change without invalidating the record. The candidate checks an engine digest before and after doctor, records it with the attestation and requires it at capture entry. |
| WR-051-07 | Medium | A non-object evidence entry escaped the structured rejection branch. The sink now validates the entry type, accepts one transfer attempt, and marks completion after acknowledging the sender. Bounded stream tests cover normal completion, truncated input and digest failure. |

The seccomp comparison used the [Moby reference profile](https://raw.githubusercontent.com/moby/profiles/main/seccomp/default.json) and [Docker seccomp documentation](https://docs.docker.com/engine/security/seccomp/). See the [Playwright Docker guidance](https://playwright.dev/python/docs/docker) and [WebSocket API](https://playwright.dev/python/docs/api/class-websocketroute) for their documented controls.

## Verification

Compare the same host and requirements. A TCP proxy test may use a controlled connector for the upstream so it can assert which requests reach DNS or a connection without contacting a public site. That check establishes application behavior. Real-container and browser checks require their corresponding runtime and cannot be substituted with the host suite.

| Suite | Baseline | Candidate |
| --- | --- | --- |
| Engine and sandbox discovery | 53 passed. The relay reported three AF_UNIX permission errors. Docker integration did not start. | 61 passed. The relay reported the same three AF_UNIX permission errors. Docker integration did not start. |
| Legacy regression and motion helpers with the FFmpeg fixture | 13 passed. Six Chromium-dependent cases skipped. | 13 passed. Six Chromium-dependent cases skipped. |
| Host preparation | Pinned Python dependencies installed. | Docker and Podman both reported `BLOCKED`. Chromium installation returned HTTP errors from the allowed download path. |

One sequential run took 3.35 s and 4.79 s for baseline and candidate engine discovery, respectively. This includes a deliberately one-second worker-deadline test in the candidate. The legacy suites took 1.58 s and 1.38 s. These timings describe host tests. No browser resource or agent token measurements were possible.

The source-scope tests cover exact scheme and host matching, rejection before DNS, default ports and scope validation at the Unix proxy entry point. Existing DNS and byte-budget tests still run. Chromium launch, real relay traffic, memory/PID/inode exhaustion, concurrent runs, resource cleanup timing, and the browser-side WebSocket event remain unverified here. No screenshot or live website benchmark was produced. Historical screen captures or test counts are not current evidence.

## Reproduce

Run from `skills/website-replication` on a supported Linux host with a local runtime and disposable containers. Use the pinned Python requirements in a virtual environment.

```sh
python -m pip install -r engine/requirements.txt
python -m unittest discover -s tests -p 'test_*.py' -v
RUN_VIDEO_TESTS=1 python -m unittest discover -s scripts -p 'test_*.py' -v
python engine/forge.py sandbox setup --runtime docker
python engine/forge.py sandbox doctor --runtime docker
FORGE_TEST_RUNTIME=docker python -m unittest discover -s tests -p 'test_*.py' -v
```

Retain the complete doctor result and match the engine hash. The real SIGKILL case asserts that both benign container workers exit before running orphan recovery. A stopped container and its registry files may still exist until cleanup. Preserve the separate SIGTERM and replica relay cases.

## Required next iteration

1. Validate the candidate's fixture and preview controls, worker deadlines and evidence transfer on the actual disposable Linux profile. Repeat under SIGINT, SIGTERM and SIGKILL. Use bounded disposable jobs for memory, PIDs, bytes and inodes.
2. Prototype a runtime-enforced isolation boundary for the source proxy. A networkless proxy with a narrowly scoped broker on a separate Unix socket keeps direct egress outside the proxy's address space. An operator-managed dedicated runtime network with deny-by-default egress is another viable design. Either option needs independent policy enforcement over both IPv4 and IPv6, DNS handling and verified denial beyond the reviewed run scope. A broad bridge, extra capabilities or an application-only assertion are insufficient. Do not make global firewall changes to the user's host.
3. Narrow the seccomp filter against the installed runtime's exact reference and repeat the real Chromium launch and fidelity regressions after each meaningful change. Document any irreducible allowance by syscall, architecture and relevant arguments.
4. After the source gate and runtime checks pass, run independent authorized reconstruction, source-assisted and import benchmarks. Pre-register route/viewport scope, literal copy and asset identity, navigation, screenshots and absolute motion samples. Require supported control/state coverage and a negative pair before reporting fidelity. Use separate held-out websites or licensed fixtures for generalization.
5. Publish only a verified batch and confirm the remote head. The connector's tree-write permission probe returned GitHub 403 even though metadata advertised push access. HTTPS Git could clone the repository but requested credentials for push. The CLI/TUI and autonomous-agent frontend phases remain pending the Phase 1 gate.
