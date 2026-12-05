# Website Replication v5.1 · seccomp and runtime checkpoint 003

This checkpoint continues WR-051-01 and WR-051-07 from the earlier audit. The previous local candidate is `bf2d01084ce65f1ba0973d13b0cdce2b5b605b62`. The official main branch was last verified at `299cf44107acd1adc0c99b977ecc86fbadb8fdeb`.

## Candidate filter

The comparison uses the pinned Playwright 1.57.0 profile, Chromium 143.0.7499.4 namespace and credential code, and the Moby reference. The exact Docker filter from the historical 29.10.1 host was unavailable for direct comparison.

| Syscall family | Candidate behavior |
| --- | --- |
| Legacy clone | Allows ordinary fork/thread flags and Chromium's user, PID and network namespace flags. Masks mount, cgroup, UTS and IPC namespace flags. Uses argument one on s390 and argument zero on the other architectures covered by the profile. |
| clone3 | Returns ENOSYS to preserve libc fallback to the filtered legacy clone. |
| unshare | Allows only the exact CLONE_NEWUSER value used by Chromium's credential path. |
| chroot and setns | Chromium's chroot path remains subject to the kernel capability check. The remaining setns allow rule requires CAP_SYS_ADMIN in the container's initial capability set, which Forge drops. |
| Mount, tracing, and cross-process memory | Removes unconditional legacy and modern mount, pivot_root, ptrace, process_vm_readv, process_vm_writev and pidfd_getfd. Also removes unconditional reboot and syslog. |

Sources are [Playwright's v1.57.0 profile](https://github.com/microsoft/playwright/blob/v1.57.0/utils/docker/seccomp_profile.json), [Chromium's namespace startup](https://github.com/chromium/chromium/blob/143.0.7499.4/sandbox/linux/services/namespace_sandbox.cc), [Chromium's credentials implementation](https://github.com/chromium/chromium/blob/143.0.7499.4/sandbox/linux/services/credentials.cc), and [Moby's comparison profile](https://github.com/moby/profiles/blob/main/seccomp/default.json).

## Evidence

- The default-deny and argument regression tests pass. The native amd64 rule selection compiled through libseccomp 2.6.0 as 335 explicit rules and a 2,960-byte BPF program. The compiler exercise verifies native rule construction. Full runtime interpretation and browser compatibility still require container tests.
- The engine suite has 71 passing host cases. The existing three preview-relay cases fail in this environment when it refuses named AF_UNIX sockets. The container integration class is skipped for missing Docker.
- The FFmpeg-enabled auxiliary suite has 13 passing cases. Six Chromium-dependent cases were skipped.
- Chrome for Testing 143.0.7499.4 launched with Chromium Sandbox requested in a local user and network namespace. The network namespace contained only loopback. Chromium aborted during process singleton initialization when the host refused its Unix socket. This is an environmental failure before a representative Chromium sandbox launch. It does not establish compatibility with either profile.
- The negative and static import smoke fixtures now use single-link temporary files under `tests/fixtures`, as required by the actual capture supervisor. The import comparison uses sandbox-captured screenshots. A host regression verifies that fixture creation complies with the confinement check and cleans up after a capture failure.

## Validation runner

A GitHub Actions workflow is prepared for a temporary branch of the public repository. It uses standard Ubuntu runners, a read-only workflow token, the exact reviewed patch and the source SHA. Its configuration checks Docker and Chromium with the production sandbox, runs engine and real-container tests and captures the test fixture and authorized neutral source. The connector returned 403 when creating the temporary branch. The authenticated GitHub web editor has the workflow prepared. The remaining authorization concerns the author email GitHub would make public when committing the temporary workflow. No server run was observed.

The first remote run should compare the previous broker candidate and the tighter profile and record whether each runtime can launch Chromium without policy changes. After a passing result, perform the positive, negative and import fixture checks and preserve the actual visual evidence. Advance to independent authorized website benchmarks after the runtime is verified.
