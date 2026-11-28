# Forge Sandbox troubleshooting

Always leave capture blocked when `sandbox doctor` reports a failed or unknown check. Do not retry live capture with `--isolated-network`, disable Chromium Sandbox, expose a port, mount a runtime socket, or remove a control.

| Symptom | What to check |
| --- | --- |
| `doctor` says the image profile is absent | Run `python engine/forge.py sandbox setup`, then run `doctor` again. Setup needs access to the container registry and Python package index. |
| Setup cannot pull the image or install requirements | Check registry/package-index access for the existing container runtime. Setup does not install a runtime or use `sudo`; if a pull/build fails, capture remains blocked. |
| Docker says remote context or security option is missing | Select a local Docker Engine context with cgroup v2, seccomp, and AppArmor/SELinux. A remote context, Docker Desktop, or an unconfined profile is unsupported. |
| Rootless Docker is rejected | Use rootless Podman when available or a validated local Docker Engine profile. Rootless Docker needs separate bind-mounted socket-ownership validation. |
| Chromium Sandbox probe fails | Keep `chromium_sandbox=True`; never add `--no-sandbox`. Confirm the browser container uses the pinned `engine/seccomp-chromium.json` (the runtime default filter blocks Chromium's user-namespace setup) and that the kernel allows unprivileged user namespaces inside a container. If it still fails, capture stays blocked; use a separately validated runtime/security profile and rerun `doctor`. |
| Podman reports an unconfined LSM or a missing inode quota | Rootless Podman profiles that cannot apply AppArmor/SELinux confinement or enforce the tmpfs inode cap are blocked by design. Use a runtime/profile where `doctor` passes; do not drop the check. |
| Capture stops at the `--deadline` | The browser worker did not finish in time. Check the run's page network metadata, blocked requests, and `sandbox doctor`; raise `--deadline` only for genuinely slow authorized pages. A hung WebSocket route was a real v5.1 bug and is fixed; report a recurrence with the page URL. |
| Public HTTPS proxy check fails | The profile remains blocked. Check host egress and DNS for the proxy container; the probe uses a credential-free `HEAD https://example.com/`. |
| Preview relay check fails | Serve the preview on an explicit `http://127.0.0.1:PORT` or `[::1]` origin, ensure it responds to GET/HEAD, and avoid binding it to LAN interfaces. The relay only reaches the supplied host and port. |
| Capture output says directory already exists | Choose a fresh output directory. Existing evidence is never overwritten. |
| Cleanup reports a run ID | Retry `python engine/forge.py sandbox cleanup --run-id RUN_ID`. The stored runtime is authoritative; cleanup refuses a different runtime. If the supervisor was killed abruptly, `doctor`, `setup`, and capture attempt orphan recovery. |
| `--isolated-network` appears in an old command | Remove it. The flag is deprecated, has no enforcement effect, and is not accepted as proof. Capture always requires the managed sandbox. |
| A capture is marked `captured` but comparison is incomplete | `captured` only reports evidence acquisition. Check `manifest.json`, blocked requests, missing assets, the verification report and the security test report separately. |

## Re-run checks

```sh
cd ~/forge-design/skills/website-replication
python engine/forge.py sandbox inspect
python engine/forge.py sandbox doctor
python -m unittest discover -s tests -p 'test_*.py' -v
python -m unittest tests.test_sandbox_integration -v
```

The real-container test module must run on the host with the runtime client and a passing setup profile. It skips with `NOT RUN` when the runtime/profile is unavailable; a skip is not a pass. Test limitations are recorded in [the report](TEST-REPORT-v5.1.md).
