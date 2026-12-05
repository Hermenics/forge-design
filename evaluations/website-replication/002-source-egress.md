# Website Replication v5.1 · source egress checkpoint 002

This checkpoint continues WR-051-02 and WR-051-03 from [checkpoint 001](001-v51-audit.md), starting at local commit `45553836cfc08d514507c856cadb6f2fb7c36be7`. The remote baseline is still `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`. Phase 1 remains open pending Linux runtime verification.

## Architecture

The source HTTP proxy runs with `--network none`, the same network mode as the browser. The browser reaches its HTTP proxy over the existing Unix socket. A separate read-only mount gives only the source proxy access to the host broker's private Unix socket. The supervisor starts the broker as a separate process with a minimal environment and explicit origin scope. The replica preview continues through the separate loopback relay.

The broker accepts one bounded origin record per connection. Unknown origins are rejected before resolution. It checks the complete DNS result, dials a validated numeric address, and enforces independent byte, connection and duration limits. The process receives a deadline on startup. Normal capture cleanup stops the broker and removes the run directory. Deadline expiry can close sockets independently of the supervisor. Removing a leftover socket path remains part of orphan recovery.

The destination guarantee applies to numeric address and port after exact-origin dispatch. The broker treats the stream as opaque. It relies on host DNS and route configuration, and it runs as the same unprivileged user who runs Forge. A shared address may host multiple services. Browser and HTTP proxy controls still apply to intended captures. A compromise of the host broker is outside the scope of the container namespace protection.

## Attestation and local tests

`doctor` now checks the source proxy namespace, verifies that the separate broker denies an unlisted origin and runs the authorized HTTPS probe through the browser's proxy. A missing result fails the source gate. The recorded attestation binds these checks to the exact engine and runtime as well as the existing image and kernel checks.

| Check | Result in this environment |
| --- | --- |
| Broker protocol and origin scope | Real Unix socketpairs carried bytes in both directions and returned denial for an unlisted origin. The public upstream was represented by a test socketpair. |
| DNS and numeric routing | Tests confirmed that unlisted origins never call the resolver, a mixed public/private result cannot reach the connector and an allowed origin dials only the approved numeric address. |
| Limits and launch configuration | Tests covered byte budgets at the broker, the networkless launch arguments, read-only broker mount and denial of attestation with missing probes. |
| Engine discovery | 69 passed, eight more than checkpoint 001. Three preview-relay tests hit the same named Unix socket permission error as the baseline. The Docker integration class did not run. |
| Legacy and motion discovery | 13 passed with the FFmpeg fixture enabled. Six tests requiring Chromium were skipped. |
| Docker, Podman, and direct namespace test | Both runtimes were absent. The execution host denied named AF_UNIX listener creation. Later direct checks confirmed that user and network namespace creation succeeded. No real-container or public capture was approved. |

## Remaining release work

1. On a supported Linux Docker host, run the pinned requirements, `sandbox setup`, `sandbox doctor`, and the integration suite. Verify the configured socket mounts and source proxy interface and route checks. Repeat the positive HTTPS and negative origin probes, real replica and evidence transfer, and supervisor interruption tests.
2. Repeat Chromium Sandbox startup with a narrowed seccomp profile. Confirm the exact allowances with the installed runtime and keep the historical permissions separate from the new results.
3. Run an authorized live source capture and then the regression and held-out visual benchmarks. Keep source-assisted, import and independent reconstruction results separate.
4. Publish only after the runtime and regression gates pass. The HTTPS push preflight still requests authentication, and the previous connector write probe was denied with GitHub 403.

References for runtime isolation and Unix socket behavior are in the [Docker network driver documentation](https://docs.docker.com/engine/network/drivers/none/) and [Linux unix(7)](https://www.man7.org/linux/man-pages/man7/unix.7.html).
