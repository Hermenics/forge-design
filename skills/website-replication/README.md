# Forge Website Replication v5.1

Website Replication v5.1 keeps the v5 capture, import, observation, and comparison engine. The capture supervisor now creates a disposable Linux container profile for each run and refuses live or fixture capture unless the installed profile passes `sandbox doctor`.

## Quick start

From the directory containing this README, check eligibility first. Only run setup for a missing image on an eligible host.

```sh
python engine/forge.py sandbox doctor
python engine/forge.py sandbox setup
python engine/forge.py sandbox doctor
```

`setup` builds the browser image in the existing container runtime. It does not install Docker/Podman on the host, invoke `sudo`, or open host ports. The image base is pulled by tag once, pinned by its immutable registry digest, then recorded with the built image ID and dependency hash. The second `doctor` must return `"status": "OK"` before capture is available.

After `doctor` passes, capture a local replica preview into a fresh directory. For live source capture, require `source_capture.supported: true` and add only separately reviewed external origins with `--allow-origin`.

```sh
python engine/forge.py capture https://authorized.example/ \
  --side source --strategy import --authorized --sandbox required \
  --allow-origin https://reviewed-cdn.example \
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

For an owned reference you serve locally, pass `--side source --reference-preview` and an explicit loopback HTTP URL. This uses the same exact-origin relay as replica capture and supports real navigation between local pages. The verifier labels the comparison as a loopback reference, and an aggregate plan must explicitly set `"reference_preview": true` for those reports.

## Supported environment

Capture requires local rootful Docker Engine on Linux. The security profile, cgroup v2, no-egress browser network, proxy, preview relay, resource limits and cleanup must all pass `doctor`. Podman capture stays blocked pending a verified shared socket-volume quota. Docker Desktop, macOS, Windows, rootless Docker and remote Docker contexts are not homologated. The current per-runtime result is recorded in [runtime compatibility](engine/RUNTIME-COMPATIBILITY.md).

The browser and proxy containers use `--network none`. Source connections reach a separate host broker over a run-specific Unix socket. The broker connects only to validated numeric addresses for reviewed origins. Replica capture uses its own host relay for one HTTP loopback origin. See [security boundary and limitations](engine/SECURITY.md).

## Tests and reports

For offline unit checks on Linux or macOS, use Python 3.10+ with the pinned
requirements, a local `/usr/bin/timeout` supporting `--signal=KILL` and a POSIX
filesystem. The runtime policy tests use mock Linux inputs. The host platform
gate and filesystem operations are tested separately. These results do not
establish browser isolation, successful network capture or live fidelity.

```sh
(cd tests && python -m unittest -v test_engine test_preview_relay test_proxy_policy test_sandbox test_source_broker)
```

For the full run including real resource and integration probes, use the
validated Linux profile and check for skipped classes separately.

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
```

Run `tests/test_sandbox_integration.py` on the host with the runtime client and a passing locked profile. It exercises a replica through the real relay, WebSocket close, SIGINT/SIGTERM cleanup, worker expiry and SIGKILL recovery. A skipped runtime test reports `NOT RUN`. See the [runtime audit checkpoint](../../evaluations/website-replication/004-runtime-verification.md) and the [historical v5.1 test report](engine/TEST-REPORT-v5.1.md).

`captured` means evidence collection completed; it is not a fidelity verdict. Preserve v5 evidence/report formats and read the [evidence contract](engine/CONTRACT.md) for scope, limits, and verification gates.
