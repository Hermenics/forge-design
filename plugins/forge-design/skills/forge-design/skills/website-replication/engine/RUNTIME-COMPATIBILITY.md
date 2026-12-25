# Runtime compatibility and acceptance

The baseline matrix records historical v5.1 validation at `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`. The current engine requires a fresh doctor attestation tied to the engine hash and local runtime identity. Its source checks cover the proxy namespace, broker policy and authorized HTTPS through both. The [runtime audit checkpoint](../../../evaluations/website-replication/004-runtime-verification.md) records current runs separately.

Capture requires a local rootful Docker Engine on Linux and a quota-enforced socket volume. A runtime is available for capture only when its exact local configuration passes `sandbox doctor`; merely having a runtime binary or daemon is not support. A profile with any skipped/failed real check is not homologated.

## Runtime matrix

| Runtime/profile | Eligibility | Homologation |
| --- | --- | --- |
| Docker Engine 29.10.1 rootful, local Unix-socket context, cgroup v2, default seccomp plus the pinned `seccomp-chromium.json`, AppArmor enforcing, Linux Mint 22.3 / kernel 7.0.0-44 | `doctor` OK and the full real-container integration module passed | **HOMOLOGATED on this host only:** browser Chromium Sandbox, no-egress network, proxy, relay, limits and cleanup verified with real containers |
| Rootless Podman 4.9.3 on the same host | Probed: Chromium launches with its sandbox enabled, seccomp/`no-new-privileges` active, network probes pass | **BLOCKED / NOT HOMOLOGATED:** current profile requires Docker shared tmpfs storage. Historical 4.9.3 probes also found an unconfined LSM and rejected tmpfs inode quotas |
| Rootless Docker | Bind-mounted Unix-socket ownership and network behavior are not independently validated | Not homologated |
| Docker Desktop, macOS, Windows, remote Docker context | Not tested or eligible in this release | Not homologated |

The test report names actual versions and outcomes for the machine used to validate this revision. It must not be generalized to a different kernel, runtime version, host security profile or platform.

## Commands

```sh
python engine/forge.py sandbox doctor
python engine/forge.py sandbox setup
python engine/forge.py sandbox inspect --run-id RUN_ID
python engine/forge.py sandbox cleanup --run-id RUN_ID
```

`doctor` checks runtime features and performs disposable probes for network isolation, resource cgroups, container configuration, the Chromium Sandbox, the preview relay, source broker policy and public HTTPS. Both proxy modes must verify a 2 MiB, 32-inode socket volume, a bounded private audit filesystem and successful audit export. Cleanup checks for removal of the exact run volume. The positive check sends a credential-free `HEAD https://www.iana.org/help/example-domains`. If the diagnostic endpoint is unavailable, the profile stays blocked.

`setup` builds the pinned browser image and runs `doctor`. It never installs a host runtime or elevates privileges. Setup success does not clear a failed integration gate. Capture rechecks runtime/image locks, actual container configuration, starts the per-run services, and fails closed if any required object cannot start or verify.

## Acceptance details

The browser container uses `--network none`, so there is no default route, non-loopback interface, host gateway, direct DNS, IPv4/IPv6/UDP or alternate proxy route. `doctor` also tries a TCP listener bound to the runtime bridge gateway from that network namespace. Source proxy checks use a credential-free public HTTPS HEAD and attempt private/loopback/metadata destinations through the real proxy container. Replica proxy checks use a local controlled HTTP server through the fixed relay and reject a different loopback port. The exact `none` network mode and runtime resource configuration are inspected after container creation.

The browser runtime is non-root, must use Chromium Sandbox, and is checked for read-only rootfs, dropped capabilities, `no-new-privileges`, active seccomp/LSM, cgroup memory/CPU/PID ceilings, `/dev/shm`, tmpfs byte/inode limits and nofile. In the validated Docker profile, those controls, Chromium Sandbox startup, and all tested egress/proxy checks pass. The integration module now includes a real replica capture that proves the preview relay rejects a cross-port redirect, a cross-port image request and an HTTPS WebSocket attempt while the decoy server receives nothing, plus supervisor SIGTERM cleanup and SIGKILL orphan recovery. The exact combination of mount options and read-only access is confirmed at container creation.

## Not homologated by implication

Passing Docker does not approve Podman or Docker Desktop. A local profile's successful `setup` or one positive proxy request does not override a negative/unknown check. Unit tests, mocks, static inspection, fixtures, and a container starting are not runtime network proof. See [security review](SECURITY-REVIEW.md) for the exact test run and residual risks, and [troubleshooting](TROUBLESHOOTING.md) for blocked profiles.
